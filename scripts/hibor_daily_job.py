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


def select_reports(rows, target: date, min_pages: int, cap: int):
    selected = {}
    for row in rows:
        if row.shared_date == target and row.pages >= min_pages:
            selected.setdefault(row.key, row)
    return sorted(selected.values(), key=lambda r: (r.shared_at, r.key), reverse=True)[:cap]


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


def bounded_reports(discovered, saved, output, target, min_pages, cap):
    completed = []
    for row in saved:
        if row.get("ok") and valid_pdf(output / row["file"]):
            item = Report(**{field: row[field] for field in Report.__dataclass_fields__})
            if item.shared_date == target and item.category in CATEGORIES and item.pages >= min_pages:
                completed.append(item)
    completed = select_reports(completed, target, min_pages, 150)
    keys = {r.key for r in completed}
    available = [r for r in select_reports(discovered, target, min_pages, 1000000) if r.key not in keys]
    return sorted(completed + available[:max(0, cap - len(completed))], key=lambda r: (r.shared_at, r.key), reverse=True)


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
        self.wait_rows(previous=previous if not str(old_category).endswith(name) else None)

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
        if self.current_category != report.category:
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
        fields = ["index", "key", "title", "category", "shared_at", "pages", "file", "ok", "error"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in fields} for row in rows)


def run(args):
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
    reports = bounded_reports(discovered, saved, output, target, args.min_pages, args.top)
    if args.dry_run:
        selection = [asdict(r) for r in reports]
        (output / "selection.json").write_text(json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"date": str(target), "dry_run": True, "matched": len(reports),
                "eligible_before_cap": len(eligible), "output_dir": str(output)}
    rows = [{"index": i, **asdict(report), "file": filename_for(report),
             "ok": valid_pdf(output / filename_for(report)), "error": "pending"}
            for i, report in enumerate(reports, 1)]
    for row in rows:
        if row["ok"]:
            row["error"] = ""
    save_manifest(output, rows)
    stop_reason = ""
    for attempt in range(2):
        for category in CATEGORIES:
            for report, row in zip(reports, rows):
                if report.category != category or row["ok"]:
                    continue
                try:
                    client.download(report, output / row["file"])
                    row["ok"], row["error"] = True, ""
                except Exception as exc:
                    row["error"] = str(exc)
                    if str(exc) in ("download_quota_reached", "captcha_requires_attention"):
                        stop_reason = str(exc)
                save_manifest(output, rows)
                print(f"pass={attempt + 1} index={row['index']} ok={row['ok']} {report.title}", flush=True)
                if stop_reason:
                    break
            if stop_reason:
                break
        if stop_reason:
            break
        # Retrying earlier rows starts again from the category's first page.
        client.current_category = None
    sync_dir = Path("/Volumes/资产-投资研究/研报下载") / output.name
    sync_ok, sync_error = False, "skipped"
    if not args.skip_sync:
        from kanyanbao_search_download import sync_output_dir
        sync_ok, sync_error = sync_output_dir(output, sync_dir)
    result = {"date": str(target), "matched": len(rows), "eligible_before_cap": len(eligible),
              "downloaded_ok": sum(r["ok"] for r in rows),
              "download_failed": sum(not r["ok"] for r in rows),
              "pending_count": sum(r["error"] == "pending" for r in rows),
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
    parser.add_argument("--top", type=int, default=150)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-sync", action="store_true")
    parser.add_argument("--backfill-recent", type=int, default=0,
                        help="enqueue recent dates with no valid local PDFs, newest first")
    args = parser.parse_args()
    if not 1 <= args.top <= 150 or args.min_pages < 1:
        parser.error("--top must be between 1 and 150; --min-pages must be positive")
    explicit_date = args.date is not None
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
        dates = ([args.date] if explicit_date or args.dry_run else
                 sorted(set([args.date, *pending]), reverse=True))
        if not args.dry_run:
            pending = sorted(set([*dates, *pending]), reverse=True)
            # Queue metadata must never create a shadow output tree for an absent disk.
            root = Path(args.output_root)
            if str(root).startswith("/Volumes/") and not Path("/Volumes", root.parts[2]).is_mount():
                raise SystemExit("Local report volume is not mounted")
            save_pending(pending_path, pending)
        failed = False
        try:
            for day in dates:
                args.date = day
                summary = run(args)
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
