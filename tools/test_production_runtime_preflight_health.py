#!/usr/bin/env python3
"""Regression tests for production runtime preflight HTTP requests and diagnostics."""
from __future__ import annotations

import importlib.util
import io
import json
import unittest
from contextlib import redirect_stderr
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "mds_production_runtime_preflight_health",
    ROOT / "tools/production-runtime-preflight.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class FakeResponse:
    def __init__(self, status=200, body=b'{"status":"ok"}', headers=None):
        self.status = status
        self.body = body
        self.headers = headers or Message()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]


class ProductionRuntimePreflightHealthTests(unittest.TestCase):
    def test_health_request_uses_an_explicit_application_user_agent(self):
        url = "https://worker.example.workers.dev/api/health"
        expected = {"status": "ok"}
        with patch.object(MODULE, "fetch_json", return_value=expected) as fetch_json:
            result = MODULE.fetch_worker_health(url)

        self.assertIs(result, expected)
        fetch_json.assert_called_once_with(
            url,
            headers={"User-Agent": "MDS-production-runtime-preflight/1.0"},
            diagnostic_event="production_worker_health_http_error",
        )

    def test_pages_build_info_request_uses_the_same_user_agent(self):
        url = "https://pages.example.pages.dev/build-info.json"
        expected = {"commit_sha": "a" * 40}
        with patch.object(MODULE, "fetch_json", return_value=expected) as fetch_json:
            result = MODULE.fetch_pages_build_info(url)

        self.assertIs(result, expected)
        fetch_json.assert_called_once_with(
            url,
            headers={"User-Agent": "MDS-production-runtime-preflight/1.0"},
            diagnostic_event="production_pages_build_info_http_error",
        )

    def test_cloudflare_api_request_uses_the_same_user_agent(self):
        token = "secret-test-token"
        expected = {"success": True, "result": {}}
        with patch.object(MODULE, "fetch_json", return_value=expected) as fetch_json:
            result = MODULE.cloudflare_get("/accounts/example/pages/projects/demo", token)

        self.assertIs(result, expected)
        args, kwargs = fetch_json.call_args
        self.assertEqual(args[0], MODULE.API_BASE + "/accounts/example/pages/projects/demo")
        self.assertEqual(
            args[1]["User-Agent"], "MDS-production-runtime-preflight/1.0"
        )
        self.assertEqual(args[1]["Authorization"], "Bearer " + token)
        self.assertEqual(kwargs["diagnostic_event"], "cloudflare_api_http_error")
        self.assertEqual(kwargs["secrets"], (token,))

    def test_outbound_request_without_user_agent_fails_the_test(self):
        url = "https://pages.example.pages.dev/build-info.json"

        def fake_urlopen(request, timeout):
            self.assertEqual(
                request.get_header("User-agent"),
                "MDS-production-runtime-preflight/1.0",
                "outbound preflight request is missing the required User-Agent",
            )
            return FakeResponse(body=b'{"mode":"production"}')

        with patch.object(MODULE, "urlopen", side_effect=fake_urlopen) as urlopen:
            result = MODULE.fetch_json(url)

        self.assertEqual(result, {"mode": "production"})
        urlopen.assert_called_once()

    def test_health_403_logs_bounded_body_and_edge_headers(self):
        url = "https://worker.example.workers.dev/api/health"
        response_headers = Message()
        response_headers["Server"] = "cloudflare"
        response_headers["CF-Ray"] = "abc123-BOM"
        body = b"blocked " + (b"x" * 300)
        error = HTTPError(
            url,
            403,
            "Forbidden",
            response_headers,
            io.BytesIO(body),
        )
        output = io.StringIO()

        with patch.object(MODULE, "urlopen", side_effect=error):
            with redirect_stderr(output):
                with self.assertRaisesRegex(MODULE.PreflightError, "returned HTTP 403"):
                    MODULE.fetch_worker_health(url)

        diagnostic = json.loads(output.getvalue())
        self.assertEqual(diagnostic["event"], "production_worker_health_http_error")
        self.assertEqual(diagnostic["status"], 403)
        self.assertEqual(diagnostic["body_preview"], body.decode("utf-8")[:200])
        self.assertEqual(len(diagnostic["body_preview"]), 200)
        self.assertEqual(diagnostic["server"], "cloudflare")
        self.assertEqual(diagnostic["cf-ray"], "abc123-BOM")
        self.assertNotIn("Authorization", output.getvalue())
        self.assertNotIn("Bearer", output.getvalue())

    def test_pages_build_info_403_logs_build_info_diagnostic(self):
        url = "https://pages.example.pages.dev/build-info.json"
        response_headers = Message()
        response_headers["Server"] = "cloudflare"
        response_headers["CF-Ray"] = "def456-BOM"
        error = HTTPError(
            url,
            403,
            "Forbidden",
            response_headers,
            io.BytesIO(b"blocked build-info"),
        )
        output = io.StringIO()

        with patch.object(MODULE, "urlopen", side_effect=error):
            with redirect_stderr(output):
                with self.assertRaisesRegex(MODULE.PreflightError, "returned HTTP 403"):
                    MODULE.fetch_pages_build_info(url)

        diagnostic = json.loads(output.getvalue())
        self.assertEqual(diagnostic["event"], "production_pages_build_info_http_error")
        self.assertEqual(diagnostic["status"], 403)
        self.assertEqual(diagnostic["server"], "cloudflare")
        self.assertEqual(diagnostic["cf-ray"], "def456-BOM")

    def test_non_2xx_logs_redacted_diagnostic_for_any_request(self):
        url = "https://api.cloudflare.com/client/v4/example"
        token = "super-secret-token"
        response_headers = Message()
        response_headers["server"] = "cloudflare"
        response_headers["cf-ray"] = "generic789-BOM"
        body = ("denied Bearer " + token + " " + ("x" * 300)).encode("utf-8")
        output = io.StringIO()

        with patch.object(
            MODULE,
            "urlopen",
            return_value=FakeResponse(status=403, body=body, headers=response_headers),
        ):
            with redirect_stderr(output):
                with self.assertRaisesRegex(MODULE.PreflightError, "returned HTTP 403"):
                    MODULE.fetch_json(
                        url,
                        headers={"Authorization": "Bearer " + token},
                        secrets=(token,),
                    )

        diagnostic = json.loads(output.getvalue())
        self.assertEqual(diagnostic["event"], "production_preflight_http_error")
        self.assertEqual(diagnostic["status"], 403)
        self.assertEqual(diagnostic["server"], "cloudflare")
        self.assertEqual(diagnostic["cf-ray"], "generic789-BOM")
        self.assertIn("[redacted]", diagnostic["body_preview"])
        self.assertNotIn(token, output.getvalue())
        self.assertNotIn("Bearer " + token, output.getvalue())

    def test_non_health_403_uses_generic_diagnostic_not_health_event(self):
        url = "https://api.cloudflare.com/client/v4/example"
        response_headers = Message()
        body = b"denied"
        error = HTTPError(
            url,
            403,
            "Forbidden",
            response_headers,
            io.BytesIO(body),
        )
        output = io.StringIO()

        with patch.object(MODULE, "urlopen", side_effect=error):
            with redirect_stderr(output):
                with self.assertRaisesRegex(MODULE.PreflightError, "returned HTTP 403"):
                    MODULE.fetch_json(url)

        diagnostic = json.loads(output.getvalue())
        self.assertEqual(diagnostic["event"], "production_preflight_http_error")
        self.assertNotEqual(diagnostic["event"], "production_worker_health_http_error")
        self.assertEqual(diagnostic["status"], 403)


if __name__ == "__main__":
    unittest.main()
