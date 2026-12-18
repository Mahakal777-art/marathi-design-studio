#!/usr/bin/env python3
"""Regression tests for transient navigation handling in the A116 verifier."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "mds_module_load_check", ROOT / "tools" / "module-load-check.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class FakeResponse:
    def __init__(self, status: int, url: str = "https://studio.example.pages.dev/"):
        self.status = status
        self.url = url


class FakePage:
    def __init__(self, responses):
        self.responses = list(responses)
        self.navigation_calls = []
        self.waits = []

    def goto(self, url, *, wait_until, timeout):
        self.navigation_calls.append({
            "url": url,
            "wait_until": wait_until,
            "timeout": timeout,
        })
        return self.responses.pop(0)

    def wait_for_timeout(self, delay_ms):
        self.waits.append(delay_ms)


class ModuleLoadNavigationTests(unittest.TestCase):
    def test_transient_404_retries_and_requires_final_http_200(self):
        page = FakePage([
            FakeResponse(404),
            FakeResponse(200),
        ])

        response, attempts = MODULE.navigate_with_retry(
            page, "https://studio.example.pages.dev"
        )

        self.assertEqual(response.status, 200)
        self.assertEqual([item["status"] for item in attempts], [404, 200])
        self.assertEqual(len(page.navigation_calls), 2)
        self.assertEqual(page.waits, [2000])
        self.assertTrue(all(call["wait_until"] == "networkidle" for call in page.navigation_calls))

    def test_persistent_404_exhausts_bounded_attempts_and_remains_failure(self):
        page = FakePage([
            FakeResponse(404),
            FakeResponse(404),
            FakeResponse(404),
        ])

        response, attempts = MODULE.navigate_with_retry(
            page, "https://studio.example.pages.dev", max_attempts=3
        )

        self.assertEqual(response.status, 404)
        self.assertEqual([item["status"] for item in attempts], [404, 404, 404])
        self.assertEqual(len(page.navigation_calls), 3)
        self.assertEqual(page.waits, [2000, 2000])

    def test_non_transient_403_is_not_retried(self):
        page = FakePage([FakeResponse(403), FakeResponse(200)])

        response, attempts = MODULE.navigate_with_retry(
            page, "https://studio.example.pages.dev"
        )

        self.assertEqual(response.status, 403)
        self.assertEqual([item["status"] for item in attempts], [403])
        self.assertEqual(len(page.navigation_calls), 1)
        self.assertEqual(page.waits, [])

    def test_navigation_retry_arguments_are_validated(self):
        page = FakePage([FakeResponse(200)])

        with self.assertRaises(ValueError):
            MODULE.navigate_with_retry(page, "https://studio.example.pages.dev", max_attempts=0)
        with self.assertRaises(ValueError):
            MODULE.navigate_with_retry(page, "https://studio.example.pages.dev", delay_ms=-1)
        self.assertEqual(page.navigation_calls, [])


if __name__ == "__main__":
    unittest.main()
