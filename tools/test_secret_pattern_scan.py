#!/usr/bin/env python3
"""Unit tests for tools/secret-pattern-scan.py."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("secret_pattern_scan", ROOT / "tools" / "secret-pattern-scan.py")
SCAN = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(SCAN)


class SecretPatternScanTests(unittest.TestCase):
    def test_detects_vpa_token(self):
        fake_vpa = "synthetic" + "@" + "ok" + "axis"
        findings = SCAN.scan_text("worker/src/example.mjs", f'const x="{fake_vpa}";', {}, built=False)
        self.assertEqual([(f["kind"], f["match"]) for f in findings], [("vpa", fake_vpa)])

    def test_detects_ten_digit_number(self):
        number = "98765" + "43210"
        findings = SCAN.scan_text("index.html", f"<p>{number}</p>", {}, built=False)
        self.assertEqual([(f["kind"], f["match"]) for f in findings], [("phone10", number)])

    def test_ignores_versions_and_emails(self):
        text = "uses: actions/checkout@v4\nnpx wrangler@4.135.0\nuser@domain.in\n"
        self.assertEqual(SCAN.scan_text("README.md", text, {}, built=False), [])

    def test_allowlist_applies_to_tracked_files_only(self):
        number = "98765" + "43210"
        allow = {("tools/fixture.py", "phone10", SCAN.allow_digest("tools/fixture.py", "phone10", number)): "synthetic"}
        self.assertEqual(SCAN.scan_text("tools/fixture.py", number, allow, built=False), [])
        built_findings = SCAN.scan_text("dist-full/index.html", number, allow, built=True)
        self.assertEqual(len(built_findings), 1)
        self.assertTrue(built_findings[0]["built"])

    def test_longer_numbers_are_not_ten_digit_findings(self):
        self.assertEqual(SCAN.scan_text("x.js", "919876543210", {}, built=False), [])

    def test_allowlist_stores_no_raw_matches_and_scanner_is_self_clean(self):
        allowlist = (ROOT / "tools" / "secret-pattern-allowlist.json").read_text(encoding="utf-8")
        self.assertNotIn("92847" + "69061", allowlist)
        self.assertNotIn("98765" + "43210", allowlist)
        allow = SCAN.load_allowlist()
        self.assertEqual(SCAN.scan_file("tools/secret-pattern-scan.py", allow), [])
        self.assertEqual(SCAN.scan_file("tools/secret-pattern-allowlist.json", allow), [])


if __name__ == "__main__":
    unittest.main()
