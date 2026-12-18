#!/usr/bin/env python3
"""Regression tests for production Worker health request diagnostics."""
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

    def test_non_health_403_does_not_emit_health_diagnostics(self):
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

        self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
