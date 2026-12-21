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
        self.assertEqual(len(MODULE.METHOD_ROWS), 13)

    def test_deleted_offer_page_poster_and_qr_paths_are_checked(self):
        observed = set((path, method, expected) for path, method, expected, _ in MODULE.route_rows())
        slug = "a" * 32
        for suffix in ("", "/poster.svg", "/qr.svg"):
            self.assertIn(("/o/" + slug + suffix, "GET", 404), observed)
            self.assertIn(("/o/" + slug + suffix + "/", "GET", "307|308"), observed)
            self.assertIn(("/o/" + slug + suffix, "POST", 405), observed)

    def test_all_api_routes_have_trailing_slash_checks(self):
        observed = set((path, method, expected) for path, method, expected, _ in MODULE.route_rows())
        for path, methods in MODULE.METHOD_ROWS:
            sample = path.replace("{slug}", "a" * 32).replace("{payment_ref}", "MDS-" + "A" * 24)
            sample = sample.replace("{action}", "verify").replace("{offer_action}", "disable")
            self.assertIn((sample + "/", "GET", "307|308"), observed)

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

    def test_homepage_and_owner_html_aliases_accept_only_same_origin_clean_redirects(self):
        base = "https://studio.example.pages.dev"
        self.assertTrue(MODULE.canonical_alias_redirect_ok(base, "/index.html", 308, "/"))
        self.assertTrue(MODULE.canonical_alias_redirect_ok(base, "/owner.html", 307, "https://studio.example.pages.dev/owner"))
        self.assertTrue(MODULE.canonical_alias_redirect_ok(base, "/index.html", 200, ""))
        self.assertFalse(MODULE.canonical_alias_redirect_ok(base, "/index.html", 308, "https://evil.example/"))
        self.assertFalse(MODULE.canonical_alias_redirect_ok(base, "/owner.html", 307, "/"))
        self.assertFalse(MODULE.canonical_alias_redirect_ok(base, "/index.html", 301, "/"))

    def test_404_html_alias_uses_clean_404_path(self):
        self.assertTrue(MODULE.canonical_alias_redirect_ok(
            "https://studio.example.pages.dev", "/404.html", 308, "/404"
        ))
        self.assertFalse(MODULE.canonical_alias_redirect_ok(
            "https://studio.example.pages.dev", "/404.html", 308, "/"
        ))

    def test_canonical_content_pages_and_html_aliases_are_both_audited(self):
        rows = set((path, method, expected) for path, method, expected, _ in MODULE.route_rows())
        for clean_path in ("/pdf-tools", "/posters", "/guides", "/about", "/privacy", "/terms", "/guides/local-business-poster", "/guides/kirana-offer-poster", "/guides/hotel-tiffin-poster", "/guides/salon-beauty-poster", "/guides/festival-suvichar-cards", "/guides/marathi-wedding-biodata", "/guides/invitation-card", "/guides/whatsapp-hd-poster-download"):
            self.assertIn((clean_path, "GET", 200), rows)
        for alias in ("/pdf-tools.html", "/posters.html", "/guides.html", "/about.html", "/privacy.html", "/terms.html"):
            self.assertIn((alias, "GET", "200|307|308"), rows)

    def test_content_html_alias_redirects_are_exact_and_same_origin(self):
        base = "https://studio.example.pages.dev"
        for alias, target in (
            ("/pdf-tools.html", "/pdf-tools"),
            ("/posters.html", "/posters"),
            ("/guides.html", "/guides"),
            ("/guides/local-business-poster.html", "/guides/local-business-poster"),
            ("/guides/kirana-offer-poster.html", "/guides/kirana-offer-poster"),
            ("/guides/hotel-tiffin-poster.html", "/guides/hotel-tiffin-poster"),
            ("/guides/salon-beauty-poster.html", "/guides/salon-beauty-poster"),
            ("/guides/festival-suvichar-cards.html", "/guides/festival-suvichar-cards"),
            ("/guides/marathi-wedding-biodata.html", "/guides/marathi-wedding-biodata"),
            ("/guides/invitation-card.html", "/guides/invitation-card"),
            ("/guides/whatsapp-hd-poster-download.html", "/guides/whatsapp-hd-poster-download"),
            ("/about.html", "/about"),
            ("/privacy.html", "/privacy"),
            ("/terms.html", "/terms"),
        ):
            self.assertTrue(MODULE.canonical_alias_redirect_ok(base, alias, 307, target))
            self.assertTrue(MODULE.canonical_alias_redirect_ok(base, alias, 308, target))
            self.assertTrue(MODULE.canonical_alias_redirect_ok(base, alias, 308, "https://studio.example.pages.dev" + target))
            self.assertFalse(MODULE.canonical_alias_redirect_ok(base, alias, 308, "https://evil.example" + target))
            self.assertFalse(MODULE.canonical_alias_redirect_ok(base, alias, 308, "/"))
            self.assertFalse(MODULE.canonical_alias_redirect_ok(base, alias, 301, target))


    def test_trailing_slash_redirects_are_exact_and_same_origin(self):
        base = "https://studio.example.pages.dev"
        self.assertTrue(MODULE.canonical_trailing_slash_redirect_ok(base, "/owner/", 307, "/owner"))
        self.assertTrue(MODULE.canonical_trailing_slash_redirect_ok(base, "/api/health/", 308, "/api/health"))
        slug = "a" * 32
        self.assertTrue(MODULE.canonical_trailing_slash_redirect_ok(base, "/o/" + slug + "/", 307, "/o/" + slug))
        self.assertFalse(MODULE.canonical_trailing_slash_redirect_ok(base, "/owner/", 307, "https://evil.example/owner"))
        self.assertFalse(MODULE.canonical_trailing_slash_redirect_ok(base, "/owner/", 307, "/"))
        self.assertFalse(MODULE.canonical_trailing_slash_redirect_ok(base, "/owner/", 301, "/owner"))
        self.assertFalse(MODULE.canonical_trailing_slash_redirect_ok(base, "/owner/", 308, "/owner?x=1"))

    def test_pdf_tools_page_and_vendor_are_allowlisted_as_static_assets(self):
        assets = MODULE.static_assets()
        self.assertIn("pdf-tools.html", assets)
        self.assertIn("vendor/pdf-lib.min.js", assets)

    def test_404_document_is_allowlisted_as_a_static_asset(self):
        self.assertIn("404.html", MODULE.static_assets())
        self.assertIn(("/__route_audit_unknown__", "GET", 404, "unknown static path"), MODULE.route_rows())


if __name__ == "__main__":
    unittest.main()
