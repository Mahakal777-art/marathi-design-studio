#!/usr/bin/env python3
"""Regression tests for the source-derived Worker/Pages route auditor."""
from __future__ import annotations
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("mds_route_audit", ROOT / "tools/route-audit.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class RouteAuditTests(unittest.TestCase):
    def test_source_api_inventory_is_complete(self):
        self.assertEqual(len(MODULE.METHOD_ROWS), 12)

    def test_deleted_offer_page_poster_and_qr_paths_are_checked(self):
        observed = set((path, method, expected) for path, method, expected, _ in MODULE.route_rows())
        slug = "a" * 32
        for suffix in ("", "/poster.svg", "/qr.svg"):
            self.assertIn(("/o/" + slug + suffix, "GET", 404), observed)
            self.assertIn(("/o/" + slug + suffix + "/", "GET", 308), observed)
            self.assertIn(("/o/" + slug + suffix, "POST", 405), observed)

    def test_all_api_routes_have_trailing_slash_checks(self):
        observed = set((path, method, expected) for path, method, expected, _ in MODULE.route_rows())
        for path, methods in MODULE.METHOD_ROWS:
            sample = path.replace("{slug}", "a" * 32).replace("{payment_ref}", "MDS-" + "A" * 24)
            sample = sample.replace("{action}", "verify").replace("{offer_action}", "disable")
            self.assertIn((sample + "/", "GET", 308), observed)

    def test_pages_edge_403_is_blocked_and_worker_mismatch_is_fail(self):
        result, _ = MODULE.classify_result("pages-preview", 200, 403, "text/html", b"Access denied")
        self.assertEqual(result, "BLOCKED")
        result, _ = MODULE.classify_result("worker", 200, 403, "application/json", b'{"error":"denied"}')
        self.assertEqual(result, "FAIL")

    def test_expected_application_authorization_403_can_pass(self):
        result, _ = MODULE.classify_result("pages-preview", 403, 403, "application/json", b'{"error":"Owner authorization required."}')
        self.assertEqual(result, "PASS")

    def test_unreachable_pages_is_blocked_not_pass(self):
        result, _ = MODULE.classify_result("pages-preview", 200, 0, "", b"timeout")
        self.assertEqual(result, "BLOCKED")


if __name__ == "__main__":
    unittest.main()
