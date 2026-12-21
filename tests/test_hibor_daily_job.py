from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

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

    def test_resuming_preserves_downloaded_reports_within_daily_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = report("old", "2026-12-20 08:00:00")
            new = report("new", "2026-12-20 23:00:00")
            path = root / hibor.filename_for(old)
            path.write_bytes(b"%PDF-1.4\n" + b"x" * 200 + b"\n%%EOF\n")
            saved = [{**hibor.asdict(old), "file": path.name, "ok": True}]
            selected = hibor.bounded_reports([new, old], saved, root, date(2026, 12, 20), 5, 1)
            self.assertEqual([r.key for r in selected], ["old"])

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


if __name__ == "__main__":
    unittest.main()
