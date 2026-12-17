#!/usr/bin/env python3
"""Regression tests for Pages HTML document alias verification."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "mds_deployment_verification", ROOT / "tools/deployment-verification.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class DeploymentVerificationTests(unittest.TestCase):
    def test_every_runtime_html_alias_has_an_exact_clean_target(self):
        base = "https://studio.example.pages.dev"
        aliases = {
            "/index.html": "/",
            "/posters.html": "/posters",
            "/guides.html": "/guides",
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


if __name__ == "__main__":
    unittest.main()
