#!/usr/bin/env python3
"""Date-based report selection and daily Hibor client job."""

from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import json
import re
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

CATEGORIES = ("宏观经济", "投资策略", "债券研究", "金融工程")
BROKER_PRIORITY = ("浙商证券", "华泰证券", "招商证券", "天风证券", "申万宏源", "国泰海通证券",
                   "国信证券", "东吴证券", "国盛证券", "中泰证券", "国联民生证券")
DAILY_LIMIT = 50


@dataclass
class Report:
    key: str
    title: str
    category: str
    shared_at: str
    pages: int

    @property
    def shared_date(self):
        return datetime.strptime(self.shared_at, "%Y-%m-%d %H:%M:%S").date()

    @property
    def broker(self):
        return self.title.split("-", 1)[0].strip()


def report_priority(report):
    rank = BROKER_PRIORITY.index(report.broker) if report.broker in BROKER_PRIORITY else len(BROKER_PRIORITY)
    share_time = int(re.sub(r"\D", "", report.shared_at))
    return rank, -report.pages if rank == len(BROKER_PRIORITY) else 0, -share_time, report.key


def select_reports(rows, target: date, min_pages: int, cap: int):
    selected = {}
    for row in rows:
        if row.shared_date == target and row.pages >= min_pages:
            selected.setdefault(row.key, row)
    return sorted(selected.values(), key=report_priority)[:cap]


def collect_pages(pages, target: date):
    selected = []
    fingerprints = set()
    last_time = None
    for rows in pages:
        if not rows:
            break
        fingerprint = tuple(r.key for r in rows)
        if fingerprint in fingerprints:
            raise RuntimeError("Pagination repeated a page")
        fingerprints.add(fingerprint)
        crossed = False
        for row in rows:
            shared_date = row.shared_date
            if last_time is not None and row.shared_at > last_time:
                raise RuntimeError("Report order is not descending by share time")
            last_time = row.shared_at
            if shared_date == target:
                selected.append(row)
            if shared_date < target:
                crossed = True
        if crossed:
            break
    return selected


def valid_pdf(path: Path):
    if not path.is_file() or path.stat().st_size < 100:
        return False
    with path.open("rb") as f:
        if not f.read(5) == b"%PDF-":
            return False
        f.seek(max(0, path.stat().st_size - 2048))
        return b"%%EOF" in f.read()


def canonical_title(value):
    return re.sub(r"[^\w]", "", re.sub(r"-\d{6}$", "", value)).casefold()


def filename_for(report):
    title = re.sub(r'[\x00-\x1f/\\:*?"<>|]', "_", report.title)
    while len(title.encode("utf-8")) > 180:
        title = title[:-1]
    return f"{title}_{report.key}.pdf"


def blocker_from_text(text):
    if any(word in text for word in ("1440", "达到最大", "下载上限", "下载次数已", "每日阅读篇数限制")):
        return "download_quota_reached"
    if "验证码" in text:
        return "captcha_requires_attention"
    return ""


def plan_downloads(discovered, saved, output, target, min_pages, cap):
    selected = select_reports(discovered, target, min_pages, cap)
    saved_by_key = {row["key"]: row for row in saved}
    rows = []
    for i, report in enumerate(selected, 1):
        previous = saved_by_key.get(report.key, {})
        filename = previous.get("file", filename_for(report))
        ok = valid_pdf(output / filename)
        rows.append({"index": i, **asdict(report), "broker": report.broker,
                     "file": filename, "selected": True, "ok": ok,
                     "downloaded_at": previous.get("downloaded_at", ""),
                     "error": "" if ok else "pending"})
    selected_keys = {r["key"] for r in rows}
    # Retain successful files from the previous policy without taking selection slots.
    for row in saved:
        if row["key"] not in selected_keys and row.get("ok") and valid_pdf(output / row["file"]):
            kept = dict(row)
            kept.update(index=len(rows) + 1, selected=False, error="")
            rows.append(kept)
    return rows


class DailyBudget:
    def __init__(self, root, path, day, limit=DAILY_LIMIT):
        self.path, self.day, self.limit = Path(path), day, limit
        stored = json.loads(self.path.read_text()) if self.path.exists() else {}
        current = stored if stored.get("date") == str(day) else {}
        self.keys = set(current.get("downloaded_keys", []))
        self.blocked = bool(current.get("platform_blocked", False))
        zone = ZoneInfo("Asia/Shanghai")
        # Recover usage from pre-ledger runs and from a crash after saving a PDF.
        for directory in Path(root).glob("hibor-????-??-??_to_????-??-??"):
            manifest = directory / "download_manifest.json"
            if manifest.exists():
                for row in json.loads(manifest.read_text(encoding="utf-8")):
                    file = directory / row["file"]
                    if row.get("ok") and valid_pdf(file):
                        downloaded = row.get("downloaded_at")
                        saved_day = (datetime.fromisoformat(downloaded).astimezone(zone).date()
                                     if downloaded else datetime.fromtimestamp(file.stat().st_mtime, zone).date())
                        if saved_day == day:
                            self.keys.add(row["key"])
            summary = directory / "job_summary.json"
            if summary.exists():
                data = json.loads(summary.read_text(encoding="utf-8"))
                finished = data.get("finished_at")
                finished_day = (datetime.fromisoformat(finished).astimezone(zone).date()
                                if finished else datetime.fromtimestamp(summary.stat().st_mtime, zone).date())
                if finished_day == day and data.get("stop_reason") == "download_quota_reached":
                    self.blocked = True

    @property
    def remaining(self):
        return 0 if self.blocked else max(0, self.limit - len(self.keys))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"date": str(self.day), "limit": self.limit,
                                        "downloaded_keys": sorted(self.keys),
                                        "platform_blocked": self.blocked}, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def record_success(self, key):
        if key not in self.keys and self.remaining <= 0:
            raise RuntimeError("daily_budget_exhausted")
        self.keys.add(key)
        self.save()

    def mark_blocked(self):
        self.blocked = True
        self.save()


def execution_dates(target, pending, backfill):
    return sorted(set([target, *pending]), reverse=True) if backfill else [target]


def missing_dates(root, end, days):
    result = []
    for offset in range(days):
        day = end - timedelta(days=offset)
        dirs = [root / f"{source}-{day}_to_{day}" for source in ("hibor", "kanyanbao")]
        if not any(valid_pdf(p) for directory in dirs for p in directory.glob("*.pdf")):
            result.append(str(day))
    return result


def save_pending(path, dates):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(sorted(set(dates), reverse=True), indent=2), encoding="utf-8")
    temporary.replace(path)


class HiborClient:
    def __init__(self, downloads=Path.home() / "Downloads", timeout=100):
        from hibor_client_ax import Accessibility

        self.api = Accessibility()
        self.app = self.api.application()
        self.downloads, self.timeout = downloads, timeout
        self.current_category = None

    def window(self):
        for window in self.app.nodes("AXWindows"):
            if window.get("AXSubrole") == "AXStandardWindow":
                return window
        raise RuntimeError("Hibor client window is unavailable")

    def table(self):
        return next((n for n in self.window().walk(prune=("AXTable",)) if n.role == "AXTable"), None)

    def rows(self):
        table = self.table()
        if table is None:
            return []
        result = []
        for row in table.nodes("AXRows"):
            cells = row.nodes()
            if len(cells) != 9:
                continue
            texts = [cell.text() for cell in cells]
            if "分享时间" in texts:
                continue
            timestamp = re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", texts[6])
            pages = re.fullmatch(r"(\d+)页", texts[7])
            if not timestamp or not pages:
                raise RuntimeError("Cannot read report share date or page count")
            title_node = next((n for n in cells[0].walk(limit=100) if n.role == "AXLink"), None)
            title = (title_node.get("AXHelp") or title_node.label) if title_node else texts[0]
            key = hashlib.sha256(f"{title}\n{texts[6]}".encode()).hexdigest()[:16]
            report = Report(key, title, self.current_category or "", texts[6], int(pages[1]))
            download = cells[1].find("AXLink", "下载", prune=())
            if download is None:
                raise RuntimeError("Cannot find the official client download control")
            result.append((report, download))
        return result

    def wait_rows(self, previous=None):
        deadline = time.monotonic() + 45
        stable = None
        while time.monotonic() < deadline:
            try:
                rows = self.rows()
            except RuntimeError:
                rows = []
            signature = tuple(r.key for r, _ in rows)
            if rows and signature == stable and signature != previous:
                return rows
            stable = signature
            time.sleep(0.4)
        raise RuntimeError("Client report list did not load or page did not change")

    def category(self, name):
        window = self.window()
        previous_rows = self.rows()
        previous = tuple(r.key for r, _ in previous_rows)
        old_category = next((n.label for n in window.walk(prune=("AXTable",))
                             if n.role == "AXPopUpButton"), "")
        old_page = next((str(n.get("AXValue")) for n in window.walk(prune=("AXTable",))
                         if n.role == "AXTextField" and str(n.get("AXValue")).isdigit()), "1")
        link = window.find("AXLink", name)
        if link is None:
            tab = window.find("AXButton", "研报与资讯(研报分类信息)")
            if tab is not None:
                tab.press()
            else:
                home = window.find("AXButton", "慧博智能策略终端 2026 V3.02")
                if home is None:
                    home = window.find("AXButton", "主页")
                if home is None:
                    raise RuntimeError("Cannot locate Hibor home; check that the client is logged in")
                home.press()
                time.sleep(0.5)
                categories = self.window().find("AXLink", "研报分类信息")
                if categories is None:
                    raise RuntimeError("Hibor login is required")
                categories.press()
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                link = self.window().find("AXLink", name)
                if link:
                    break
                time.sleep(0.5)
        if link is None:
            raise RuntimeError(f"Cannot find category: {name}")
        link.press()
        self.current_category = name
        time.sleep(0.6)
        self.wait_rows(previous=previous if not str(old_category).endswith(name) or old_page != "1" else None)

    def next_page(self):
        before = tuple(r.key for r, _ in self.rows())
        link = self.window().find("AXLink", "下一页")
        if link is None:
            return False
        link.press()
        self.wait_rows(previous=before)
        return True

    def pages(self, category):
        self.category(category)
        for _ in range(1000):
            yield [r for r, _ in self.rows()]
            if not self.next_page():
                return
        raise RuntimeError("Exceeded pagination safety limit")

    def locate(self, report):
        # Broker/page ranking can return to an earlier list page for the next report.
        self.category(report.category)
        for _ in range(1000):
            rows = self.rows()
            for candidate, button in rows:
                if candidate.key == report.key:
                    return button
            if not rows or rows[-1][0].shared_date < report.shared_date:
                break
            if not self.next_page():
                break
        raise RuntimeError("Selected report not found in its category")

    def check_download_gate(self):
        text = " ".join(str(n.label) for n in self.window().walk(prune=("AXTable",))
                        if n.role == "AXStaticText")
        reason = blocker_from_text(text)
        if reason:
            raise RuntimeError(reason)

    def download(self, report, dest):
        button = self.locate(report)
        before = {p: (p.stat().st_mtime_ns, p.stat().st_size)
                  for p in self.downloads.glob("*.pdf")}
        button.press()
        deadline = time.monotonic() + self.timeout
        expected = canonical_title(report.title)
        while time.monotonic() < deadline:
            self.check_download_gate()
            for path in self.downloads.glob("*.pdf"):
                try:
                    stat = path.stat()
                    if before.get(path) == (stat.st_mtime_ns, stat.st_size):
                        continue
                    actual = canonical_title(re.sub(r"^\d{8}-", "", path.stem))
                    if actual != expected:
                        continue
                    if valid_pdf(path):
                        shutil.move(str(path), dest)
                        return
                except FileNotFoundError:
                    continue
            # Only read modal text, never log signed links or full client pages.
            for window in self.app.nodes("AXWindows"):
                if window.get("AXSubrole") == "AXDialog":
                    text = window.text()
                    reason = blocker_from_text(text)
                    if reason:
                        raise RuntimeError(reason)
            time.sleep(0.5)
        raise RuntimeError("Client download timed out without a matching valid PDF")


def save_manifest(output, rows):
    tmp = output / "download_manifest.json.tmp"
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(output / "download_manifest.json")
    with (output / "download_manifest.csv").open("w", encoding="utf-8", newline="") as stream:
        fields = ["index", "key", "title", "broker", "category", "shared_at", "pages", "file",
                  "selected", "ok", "downloaded_at", "error"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in fields} for row in rows)


def run(args, budget=None):
    target = date.fromisoformat(args.date)
    root = Path(args.output_root)
    if str(root).startswith("/Volumes/") and not Path("/Volumes", root.parts[2]).is_mount():
        raise RuntimeError("Local report volume is not mounted")
    output = root / f"hibor-{target}_to_{target}"
    output.mkdir(parents=True, exist_ok=True)
    client = HiborClient()
    discovered = []
    for category in CATEGORIES:
        rows = collect_pages(client.pages(category), target)
        discovered.extend(rows)
        print(f"{category}: target_date_rows={len(rows)}", flush=True)
    eligible = select_reports(discovered, target, args.min_pages, 1000000)
    manifest = output / "download_manifest.json"
    saved = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
    rows = plan_downloads(discovered, saved, output, target, args.min_pages, args.top)
    selected = [row for row in rows if row["selected"]]
    selection = [{key: row[key] for key in ("key", "title", "broker", "category", "shared_at", "pages")}
                 for row in selected]
    (output / "selection.json").write_text(json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.dry_run:
        return {"date": str(target), "dry_run": True, "matched": len(selected),
                "eligible_before_cap": len(eligible), "output_dir": str(output)}
    if budget is None:
        raise RuntimeError("A calendar-day download budget is required")
    skipped_existing = sum(row["ok"] for row in selected)
    downloaded_new = 0
    save_manifest(output, rows)
    stop_reason = ""
    for row in selected:
        if row["ok"]:
            continue
        report = Report(**{field: row[field] for field in Report.__dataclass_fields__})
        for attempt in range(2):
            if budget.remaining <= 0:
                stop_reason = "download_quota_reached" if budget.blocked else "daily_budget_exhausted"
                row["error"] = stop_reason
                save_manifest(output, rows)
                break
            try:
                client.download(report, output / row["file"])
                row["ok"], row["error"] = True, ""
                row["downloaded_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
                budget.record_success(report.key)
                downloaded_new += 1
            except Exception as exc:
                row["error"] = str(exc)
                if str(exc) in ("download_quota_reached", "captcha_requires_attention", "daily_budget_exhausted"):
                    stop_reason = str(exc)
                if stop_reason == "download_quota_reached":
                    budget.mark_blocked()
            save_manifest(output, rows)
            print(f"pass={attempt + 1} index={row['index']} ok={row['ok']} {report.title}", flush=True)
            if row["ok"] or stop_reason:
                break
        if stop_reason:
            break
    sync_dir = Path("/Volumes/资产-投资研究/研报下载") / output.name
    sync_ok, sync_error = False, "skipped"
    if not args.skip_sync:
        from kanyanbao_search_download import sync_output_dir
        sync_ok, sync_error = sync_output_dir(output, sync_dir)
    result = {"date": str(target), "matched": len(selected), "eligible_before_cap": len(eligible),
              "downloaded_ok": sum(r["ok"] for r in selected),
              "downloaded_total": sum(r["ok"] for r in rows),
              "downloaded_new": downloaded_new, "skipped_existing": skipped_existing,
              "download_failed": sum(not r["ok"] for r in selected),
              "pending_count": sum(r["error"] == "pending" for r in selected),
              "not_selected": len(eligible) - len(selected), "selection_policy": "broker_priority_then_pages",
              "daily_limit": budget.limit, "daily_downloaded": len(budget.keys),
              "daily_remaining": budget.remaining,
              "finished_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
              "output_dir": str(output), "sync_dir": str(sync_dir),
              "sync_ok": sync_ok, "sync_error": sync_error, "stop_reason": stop_reason}
    summary_file = output / "job_summary.json"
    summary_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if sync_ok:
        try:
            shutil.copy2(summary_file, sync_dir / summary_file.name)
        except OSError as exc:
            result["sync_ok"], result["sync_error"] = False, f"summary_sync_failed:{exc.errno}"
            summary_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main():
    yesterday = (datetime.now(ZoneInfo("Asia/Shanghai")) - timedelta(days=1)).date()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date")
    parser.add_argument("--output-root", default="/Volumes/ORICO/KanyanbaoReports")
    parser.add_argument("--min-pages", type=int, default=5)
    parser.add_argument("--top", type=int, default=DAILY_LIMIT)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-sync", action="store_true")
    parser.add_argument("--backfill-recent", type=int, default=0,
                        help="enqueue recent dates with no valid local PDFs, newest first")
    args = parser.parse_args()
    if not 1 <= args.top <= DAILY_LIMIT or args.min_pages < 1:
        parser.error("--top must be between 1 and 50; --min-pages must be positive")
    args.date = args.date or str(yesterday)
    pending_path = Path(args.output_root) / "hibor_pending_dates.json"
    logs = Path.home() / "Library/Logs/Hibor"
    logs.mkdir(parents=True, exist_ok=True)
    with (logs / "daily.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another Hibor job is already running")
        pending = json.loads(pending_path.read_text()) if pending_path.exists() else []
        for day in pending:
            date.fromisoformat(day)
        if args.backfill_recent:
            pending.extend(missing_dates(Path(args.output_root), date.fromisoformat(args.date), args.backfill_recent))
        dates = execution_dates(args.date, pending, bool(args.backfill_recent) and not args.dry_run)
        budget = None
        if not args.dry_run:
            pending = sorted(set([*dates, *pending]), reverse=True)
            # Queue metadata must never create a shadow output tree for an absent disk.
            root = Path(args.output_root)
            if str(root).startswith("/Volumes/") and not Path("/Volumes", root.parts[2]).is_mount():
                raise SystemExit("Local report volume is not mounted")
            save_pending(pending_path, pending)
            budget = DailyBudget(root, logs / "daily_budget.json", datetime.now(ZoneInfo("Asia/Shanghai")).date())
            budget.save()
        failed = False
        try:
            for day in dates:
                args.date = day
                summary = run(args, budget)
                print(json.dumps(summary, ensure_ascii=False), flush=True)
                incomplete = bool(summary.get("download_failed") or
                                  (not args.skip_sync and summary.get("sync_ok") is False and not args.dry_run))
                failed = failed or incomplete
                if not args.dry_run:
                    if not incomplete:
                        pending = [d for d in pending if d != day]
                    save_pending(pending_path, pending)
                if summary.get("stop_reason"):
                    break
            return int(failed)
        except Exception as exc:
            print(json.dumps({"date": args.date, "error": str(exc)}, ensure_ascii=False), file=sys.stderr, flush=True)
            return 1


if __name__ == "__main__":
    sys.exit(main())
