from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hibor_daily_job as hibor


def report(key, shared_at, pages=8, category="宏观经济", title="report"):
    return hibor.Report(key, title, category, shared_at, pages)


class HiborSelectionTests(unittest.TestCase):
    def test_uses_share_date_instead_of_title_date(self):
        rows = [report("a", "2026-12-21 10:00:00", title="report-261220"),
                report("b", "2026-12-20 11:00:00", title="report-261219")]
        selected = hibor.select_reports(rows, date(2026, 12, 20), 5, 150)
        self.assertEqual([r.key for r in selected], ["b"])

    def test_global_cap_sorts_categories_before_limiting(self):
        rows = [report("old", "2026-12-20 08:00:00"),
                report("new", "2026-12-20 23:00:00", category="金融工程"),
                report("tiny", "2026-12-20 23:30:00", pages=4),
                report("new", "2026-12-20 23:00:00", category="投资策略")]
        selected = hibor.select_reports(rows, date(2026, 12, 20), 5, 1)
        self.assertEqual([r.key for r in selected], ["new"])

    def test_boundary_page_includes_all_target_rows(self):
        pages = [[report("today", "2026-12-21 10:00:00"),
                  report("a", "2026-12-20 23:00:00")],
                 [report("b", "2026-12-20 08:00:00"),
                  report("older", "2026-12-19 23:00:00")]]
        rows = hibor.collect_pages(iter(pages), date(2026, 12, 20))
        self.assertEqual([r.key for r in rows], ["a", "b"])

    def test_stops_after_boundary_without_fetching_another_page(self):
        def pages():
            yield [report("a", "2026-12-20 10:00:00"),
                   report("old", "2026-12-19 10:00:00")]
            raise AssertionError("Fetched beyond date boundary")
        self.assertEqual(len(hibor.collect_pages(pages(), date(2026, 12, 20))), 1)

    def test_repeated_page_and_non_descending_dates_fail(self):
        rows = [report("a", "2026-12-21 10:00:00")]
        with self.assertRaisesRegex(RuntimeError, "repeat"):
            hibor.collect_pages(iter([rows, rows]), date(2026, 12, 20))
        with self.assertRaisesRegex(RuntimeError, "order"):
            hibor.collect_pages(iter([[report("a", "2026-12-20 10:00:00"),
                                       report("b", "2026-12-21 10:00:00")]]),
                                date(2026, 12, 20))

    def test_invalid_or_missing_share_date_is_not_silently_skipped(self):
        with self.assertRaises(ValueError):
            hibor.select_reports([report("a", "")], date(2026, 12, 20), 5, 150)

    def test_html_with_pdf_extension_is_not_downloaded_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.pdf"
            path.write_bytes(b"<html>login required</html>")
            self.assertFalse(hibor.valid_pdf(path))
            path.write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")
            self.assertTrue(hibor.valid_pdf(path))

    def test_basic_client_daily_limit_is_a_blocker(self):
        self.assertEqual(hibor.blocker_from_text("基础版每日阅读篇数限制为 50 篇，如需要更多，请升级到专业版"),
                         "download_quota_reached")
        self.assertEqual(hibor.blocker_from_text("研报分类信息 下载 收藏"), "")

    def test_all_named_brokers_follow_the_exact_requested_order(self):
        names = ["浙商证券", "华泰证券", "招商证券", "天风证券", "申万宏源", "国泰海通证券",
                 "国信证券", "东吴证券", "国盛证券", "中泰证券", "国联民生证券"]
        rows = [report(str(i), "2026-12-21 12:00:00", title=f"{name}-report", pages=i + 5)
                for i, name in enumerate(reversed(names))]
        selected = hibor.select_reports(rows, date(2026, 12, 21), 5, 50)
        self.assertEqual([r.title.split("-")[0] for r in selected], names)

    def test_other_brokers_fill_remaining_slots_by_pages(self):
        rows = [report("short", "2026-12-21 23:00:00", pages=6, title="其他证券-short"),
                report("long", "2026-12-21 08:00:00", pages=100, title="其他证券-long"),
                report("priority", "2026-12-21 09:00:00", pages=5, title="浙商证券-priority")]
        selected = hibor.select_reports(rows, date(2026, 12, 21), 5, 2)
        self.assertEqual([r.key for r in selected], ["priority", "long"])

    def test_same_priority_broker_keeps_newer_reports_first(self):
        rows = [report("older", "2026-12-21 08:00:00", title="华泰证券-older", pages=80),
                report("newer", "2026-12-21 23:00:00", title="华泰证券-newer", pages=5)]
        selected = hibor.select_reports(rows, date(2026, 12, 21), 5, 50)
        self.assertEqual([r.key for r in selected], ["newer", "older"])

    def test_broker_must_match_the_title_prefix_not_mentions(self):
        rows = [report("mention", "2026-12-21 23:00:00", title="其他证券-引用浙商证券", pages=6),
                report("long", "2026-12-21 08:00:00", title="其他证券-long", pages=100)]
        selected = hibor.select_reports(rows, date(2026, 12, 21), 5, 1)
        self.assertEqual([r.key for r in selected], ["long"])

    def test_existing_nonpriority_files_do_not_displace_new_priority_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = report("old", "2026-12-20 08:00:00", title="其他证券-old")
            new = report("new", "2026-12-20 23:00:00", title="浙商证券-new")
            path = root / hibor.filename_for(old)
            path.write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")
            saved = [{**hibor.asdict(old), "file": path.name, "ok": True}]
            planned = hibor.plan_downloads([new, old], saved, root, date(2026, 12, 20), 5, 1)
            self.assertEqual([r["key"] for r in planned if r["selected"]], ["new"])
            self.assertEqual([r["key"] for r in planned if r["ok"]], ["old"])

    def test_missing_dates_ignore_empty_legacy_and_dry_run_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "kanyanbao-2026-12-18_to_2026-12-18"
            good.mkdir()
            (good / "r.pdf").write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")
            empty = root / "hibor-2026-12-19_to_2026-12-19"
            empty.mkdir()
            (empty / "selection.json").write_text("[]")
            self.assertEqual(hibor.missing_dates(root, date(2026, 12, 20), 3),
                             ["2026-12-20", "2026-12-19"])

    def test_budget_is_shared_between_dates_and_repeated_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "budget.json"
            budget = hibor.DailyBudget(root, path, date(2026, 12, 22), limit=2)
            budget.record_success("yesterday-report")
            again = hibor.DailyBudget(root, path, date(2026, 12, 22), limit=2)
            self.assertEqual(again.remaining, 1)
            again.record_success("older-report")
            self.assertEqual(again.remaining, 0)
            self.assertEqual(hibor.DailyBudget(root, path, date(2026, 12, 23), limit=2).remaining, 2)

    def test_platform_quota_is_remembered_for_the_calendar_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "budget.json"
            budget = hibor.DailyBudget(root, path, date(2026, 12, 22))
            budget.mark_blocked()
            self.assertEqual(hibor.DailyBudget(root, path, date(2026, 12, 22)).remaining, 0)

    def test_actual_download_order_keeps_broker_priority_across_categories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            preferred = report("zhe", "2026-12-21 10:00:00", category="金融工程", title="浙商证券-report")
            lower = report("hua", "2026-12-21 11:00:00", category="宏观经济", title="华泰证券-report")
            events = []

            class Client:
                def pages(self, category):
                    yield [r for r in [lower, preferred] if r.category == category]

                def download(self, item, path):
                    events.append(item.key)
                    path.write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")

            args = SimpleNamespace(date="2026-12-21", output_root=str(root), min_pages=5,
                                   top=50, dry_run=False, skip_sync=True)
            budget = hibor.DailyBudget(root, root / "budget.json", date(2026, 12, 22))
            with patch.object(hibor, "HiborClient", Client):
                result = hibor.run(args, budget)
                again = hibor.run(args, budget)
            self.assertEqual(events, ["zhe", "hua"])
            self.assertEqual(result["downloaded_new"], 2)
            self.assertEqual(again["downloaded_new"], 0)
            self.assertEqual(budget.remaining, 48)

    def test_normal_run_does_not_process_the_historical_backfill_queue(self):
        self.assertEqual(hibor.execution_dates("2026-12-21", ["2026-12-20", "2026-12-19"], False),
                         ["2026-12-21"])
        self.assertEqual(hibor.execution_dates("2026-12-21", ["2026-12-20", "2026-12-19"], True),
                         ["2026-12-21", "2026-12-20", "2026-12-19"])

    def test_exhausted_budget_does_not_start_another_client_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            item = report("new", "2026-12-21 10:00:00", title="浙商证券-report")

            class Client:
                def pages(self, category):
                    yield [item] if category == item.category else []

                def download(self, item, path):
                    raise AssertionError("Download started after the daily quota was exhausted")

            args = SimpleNamespace(date="2026-12-21", output_root=str(root), min_pages=5,
                                   top=50, dry_run=False, skip_sync=True)
            budget = hibor.DailyBudget(root, root / "budget.json", date(2026, 12, 22), limit=1)
            budget.record_success("previous-run")
            with patch.object(hibor, "HiborClient", Client):
                result = hibor.run(args, budget)
            self.assertEqual(result["downloaded_new"], 0)
            self.assertEqual(result["stop_reason"], "daily_budget_exhausted")

    def test_priority_report_retry_happens_before_fallback_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            preferred = report("priority", "2026-12-21 10:00:00", title="浙商证券-priority")
            fallback = report("fallback", "2026-12-21 11:00:00", title="其他证券-fallback", pages=100)
            events = []

            class Client:
                def pages(self, category):
                    yield [fallback, preferred] if category == preferred.category else []

                def download(self, item, path):
                    events.append(item.key)
                    if events == ["priority"]:
                        raise RuntimeError("temporary_failure")
                    path.write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")

            args = SimpleNamespace(date="2026-12-21", output_root=str(root), min_pages=5,
                                   top=50, dry_run=False, skip_sync=True)
            budget = hibor.DailyBudget(root, root / "budget.json", date(2026, 12, 22))
            with patch.object(hibor, "HiborClient", Client):
                hibor.run(args, budget)
            self.assertEqual(events, ["priority", "priority", "fallback"])

    def test_budget_recovers_a_saved_pdf_and_provider_limit_from_a_preledger_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "hibor-2026-12-21_to_2026-12-21"
            directory.mkdir()
            item = report("saved", "2026-12-21 10:00:00")
            pdf = directory / hibor.filename_for(item)
            pdf.write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")
            day = hibor.datetime.fromtimestamp(pdf.stat().st_mtime, hibor.ZoneInfo("Asia/Shanghai")).date()
            (directory / "download_manifest.json").write_text(hibor.json.dumps([
                {**hibor.asdict(item), "file": pdf.name, "ok": True}]))
            (directory / "job_summary.json").write_text(hibor.json.dumps({"stop_reason": "download_quota_reached"}))
            budget = hibor.DailyBudget(root, root / "budget.json", day)
            self.assertEqual(budget.keys, {"saved"})
            self.assertTrue(budget.blocked)
            self.assertEqual(budget.remaining, 0)


if __name__ == "__main__":
    unittest.main()
