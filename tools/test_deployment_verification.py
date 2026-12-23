#!/usr/bin/env python3
"""Regression tests for Pages HTML document alias verification."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "mds_deployment_verification", ROOT / "tools/deployment-verification.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class DeploymentVerificationTests(unittest.TestCase):
    def test_ads_txt_requires_exact_plain_text_root_record(self):
        expected = b"google.com, pub-4183895966428727, DIRECT, f08c47fec0942fa0\n"
        self.assertTrue(MODULE.ads_txt_response_valid("/ads.txt", "text/plain; charset=utf-8", expected))
        for path, content_type, body in (
            ("/nested/ads.txt", "text/plain", expected),
            ("/ads.txt", "text/html", expected),
            ("/ads.txt", "text/plain", expected.rstrip(b"\n")),
            ("/ads.txt", "text/plain", expected + b"extra\n"),
            ("/ads.txt", "text/plain", b"google.com, ca-pub-4183895966428727, DIRECT, f08c47fec0942fa0\n"),
        ):
            with self.subTest(path=path, content_type=content_type, body=body):
                self.assertFalse(MODULE.ads_txt_response_valid(path, content_type, body))

    def test_every_runtime_html_alias_has_an_exact_clean_target(self):
        base = "https://studio.example.pages.dev"
        aliases = {
            "/index.html": "/",
            "/posters.html": "/posters",
            "/guides.html": "/guides",
            "/guides/local-business-poster.html": "/guides/local-business-poster",
            "/guides/kirana-offer-poster.html": "/guides/kirana-offer-poster",
            "/guides/hotel-tiffin-poster.html": "/guides/hotel-tiffin-poster",
            "/guides/salon-beauty-poster.html": "/guides/salon-beauty-poster",
            "/guides/festival-suvichar-cards.html": "/guides/festival-suvichar-cards",
            "/guides/marathi-wedding-biodata.html": "/guides/marathi-wedding-biodata",
            "/guides/invitation-card.html": "/guides/invitation-card",
            "/guides/whatsapp-hd-poster-download.html": "/guides/whatsapp-hd-poster-download",
            "/about.html": "/about",
            "/privacy.html": "/privacy",
            "/terms.html": "/terms",
        }
        for alias, target in aliases.items():
            with self.subTest(alias=alias):
                self.assertEqual(MODULE.CANONICAL_HTML_ALIASES[alias], target)
                self.assertTrue(MODULE.canonical_alias_redirect_ok(base, alias, 307, target))
                self.assertTrue(MODULE.canonical_alias_redirect_ok(base, alias, 308, target))
                self.assertTrue(
                    MODULE.canonical_alias_redirect_ok(
                        base, alias, 308, "https://studio.example.pages.dev" + target
                    )
                )

    def test_production_canonical_origin_is_derived_from_the_supplied_deployment_url(self):
        base = "https://candidate-abc123.pages.dev"
        root = b'<link rel="canonical" href="https://candidate-abc123.pages.dev/">'
        origin = MODULE.canonical_origin_for_deployment(base, "production", root)
        self.assertEqual(origin, "https://candidate-abc123.pages.dev")
        self.assertEqual(
            MODULE.canonical_urls_for_origin(origin)["/"],
            "https://candidate-abc123.pages.dev/",
        )

    def test_preview_keeps_the_production_canonical_origin_declared_by_homepage(self):
        preview = "https://preview-abc123.pages.dev"
        root = b'<link rel="canonical" href="https://canonical.example.pages.dev/">'
        origin = MODULE.canonical_origin_for_deployment(preview, "preview", root)
        self.assertEqual(origin, "https://canonical.example.pages.dev")
        self.assertNotEqual(origin, preview)

    def test_missing_or_invalid_homepage_canonical_is_rejected_for_preview(self):
        self.assertIsNone(
            MODULE.canonical_origin_for_deployment(
                "https://preview-abc123.pages.dev", "preview", b"<html><head></head></html>"
            )
        )
        self.assertIsNone(
            MODULE.canonical_origin_for_deployment(
                "https://preview-abc123.pages.dev",
                "preview",
                b'<link rel="canonical" href="/relative-only">',
            )
        )

    def test_production_base_url_must_be_a_valid_origin(self):
        for base in ("", "not-a-url", "https://example.test/path", "https://example.test/?q=1"):
            with self.subTest(base=base):
                self.assertIsNone(
                    MODULE.canonical_origin_for_deployment(base, "production", b"")
                )

    def test_direct_html_response_is_supported(self):
        base = "https://studio.example.pages.dev"
        self.assertTrue(MODULE.canonical_alias_redirect_ok(base, "/guides.html", 200, ""))

    def test_redirect_must_be_same_origin_and_exact_canonical_path(self):
        base = "https://studio.example.pages.dev"
        invalid_locations = (
            "https://evil.example/guides",
            "https://studio.example.pages.dev/about",
            "/guides?source=redirect",
            "/guides#section",
            "/",
        )
        for location in invalid_locations:
            with self.subTest(location=location):
                self.assertFalse(
                    MODULE.canonical_alias_redirect_ok(base, "/guides.html", 308, location)
                )

    def test_only_307_308_redirects_are_accepted(self):
        base = "https://studio.example.pages.dev"
        for status in (301, 302, 303, 404, 500):
            with self.subTest(status=status):
                self.assertFalse(
                    MODULE.canonical_alias_redirect_ok(base, "/guides.html", status, "/guides")
                )

    def test_extensionless_content_route_is_independently_checked(self):
        self.assertIn("/guides", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/local-business-poster", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/local-business-poster.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/kirana-offer-poster", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/kirana-offer-poster.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/hotel-tiffin-poster", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/hotel-tiffin-poster.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/salon-beauty-poster", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/salon-beauty-poster.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/festival-suvichar-cards", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/festival-suvichar-cards.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/marathi-wedding-biodata", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/marathi-wedding-biodata.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/invitation-card", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/invitation-card.html", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/whatsapp-hd-poster-download", MODULE.RUNTIME_PATHS)
        self.assertIn("/guides/whatsapp-hd-poster-download.html", MODULE.RUNTIME_PATHS)

    def test_guides_route_uses_bounded_edge_propagation_retry(self):
        base = "https://studio.example.pages.dev"
        expected = {"status": 200, "bytes": 100, "body": b"valid page"}
        with patch.object(MODULE, "fetch_when_ready", return_value=expected) as retry:
            with patch.object(MODULE, "fetch") as direct:
                self.assertEqual(MODULE.fetch_runtime_path(base, "/guides"), expected)
                retry.assert_called_once_with(base, "/guides")
                direct.assert_not_called()

    def test_guides_retry_keeps_404_failure_until_a_200_is_available(self):
        base = "https://studio.example.pages.dev"
        not_ready = {"status": 404, "bytes": 16140}
        ready = {"status": 200, "bytes": 16852}
        with patch.object(MODULE, "fetch", side_effect=[not_ready, ready]) as request:
            with patch.object(MODULE.time, "sleep") as sleep:
                result = MODULE.fetch_when_ready(
                    base, "/guides", attempts=3, delay_seconds=0
                )
        self.assertEqual(result["status"], 200)
        self.assertEqual(request.call_count, 2)
        request.assert_any_call(base, "/guides")
        sleep.assert_called_once_with(0)

    def test_guides_retry_still_fails_after_bounded_attempts(self):
        base = "https://studio.example.pages.dev"
        not_ready = {"status": 404, "bytes": 16140}
        with patch.object(MODULE, "fetch", return_value=not_ready) as request:
            with patch.object(MODULE.time, "sleep"):
                result = MODULE.fetch_when_ready(
                    base, "/guides", attempts=3, delay_seconds=0
                )
        self.assertEqual(result["status"], 404)
        self.assertEqual(request.call_count, 3)

    def test_build_info_waits_for_the_new_deployment_sha(self):
        base = "https://studio.example.pages.dev"
        commit = "a" * 40
        stale = {
            "status": 200,
            "body": b'{"mode": "production", "commit_sha": "' + b"b" * 40 + b'"}',
        }
        fresh = {
            "status": 200,
            "body": b'{"mode": "production", "commit_sha": "' + commit.encode() + b'"}',
        }
        with patch.object(MODULE, "fetch", side_effect=[stale, fresh]) as request:
            with patch.object(MODULE.time, "sleep") as sleep:
                result = MODULE.fetch_build_info(
                    base, "production", commit, attempts=3, delay_seconds=0
                )
        self.assertEqual(result, fresh)
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(0)

    def test_build_info_keeps_a_real_mismatch_after_bounded_attempts(self):
        base = "https://studio.example.pages.dev"
        commit = "a" * 40
        stale = {
            "status": 200,
            "body": b'{"mode": "production", "commit_sha": "' + b"b" * 40 + b'"}',
        }
        with patch.object(MODULE, "fetch", return_value=stale) as request:
            with patch.object(MODULE.time, "sleep"):
                result = MODULE.fetch_build_info(
                    base, "production", commit, attempts=3, delay_seconds=0
                )
        self.assertEqual(result, stale)
        self.assertEqual(request.call_count, 3)
        self.assertFalse(MODULE.build_info_matches(result["body"], "production", commit))

    def test_build_info_retry_rejects_invalid_json_and_wrong_mode(self):
        commit = "a" * 40
        self.assertFalse(MODULE.build_info_matches(b"not json", "production", commit))
        self.assertFalse(
            MODULE.build_info_matches(
                b'{"mode": "preview", "commit_sha": "' + commit.encode() + b'"}',
                "production",
                commit,
            )
        )

    def test_html_aliases_keep_redirect_validation(self):
        base = "https://studio.example.pages.dev"
        response = {"status": 308, "headers": {"location": "/guides"}}
        with patch.object(MODULE, "fetch", return_value=response) as direct:
            with patch.object(MODULE, "fetch_when_ready") as retry:
                self.assertEqual(MODULE.fetch_runtime_path(base, "/guides.html"), response)
                direct.assert_called_once_with(
                    base, "/guides.html", follow_redirects=False
                )
                retry.assert_not_called()


if __name__ == "__main__":
    unittest.main()
