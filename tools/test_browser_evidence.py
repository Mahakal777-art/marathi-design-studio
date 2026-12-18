import tempfile
import unittest
from pathlib import Path

from browser_evidence import build_report, write_report


class BrowserEvidenceTests(unittest.TestCase):
    def test_report_counts_pass_fail_and_blocked_without_relabeling(self):
        report = build_report(
            "http://127.0.0.1:8765/",
            [
                {"name": "shell", "status": "PASS", "duration_ms": 12},
                {"name": "export", "status": "FAIL", "error": "download missing"},
                {"name": "navigation", "status": "BLOCKED", "error": "policy"},
            ],
            "2026-12-11T10:00:00Z",
            "2026-12-11T10:00:01Z",
        )
        self.assertEqual(report["counts"], {"PASS": 1, "FAIL": 1, "BLOCKED": 1, "NOT RUN": 0})
        self.assertFalse(report["acceptance_certification"])
        self.assertEqual([item["status"] for item in report["tests"]], ["PASS", "FAIL", "BLOCKED"])

    def test_writer_creates_machine_readable_json_and_html(self):
        report = build_report("https://example.invalid/", [], "start", "end")
        with tempfile.TemporaryDirectory() as directory:
            json_path, html_path = write_report(directory, report)
            self.assertTrue(Path(json_path).is_file())
            self.assertTrue(Path(html_path).is_file())
            self.assertIn("OPEN — NOT CERTIFIED", Path(html_path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
