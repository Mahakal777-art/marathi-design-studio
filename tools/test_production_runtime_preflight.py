#!/usr/bin/env python3
"""Regression tests for production Pages deployment preflight pagination."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import call, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "mds_production_runtime_preflight", ROOT / "tools/production-runtime-preflight.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class ProductionRuntimePreflightPaginationTests(unittest.TestCase):
    @patch.object(MODULE, "cloudflare_get")
    def test_fetches_every_page_with_the_verified_api_page_size(self, cloudflare_get):
        cloudflare_get.side_effect = [
            {
                "success": True,
                "result": [{"id": "deployment-page-1"}],
                "result_info": {"page": 1, "per_page": 25, "total_pages": 2},
            },
            {
                "success": True,
                "result": [{"id": "deployment-page-2"}],
                "result_info": {"page": 2, "per_page": 25, "total_pages": 2},
            },
        ]

        result = MODULE.fetch_pages_deployments("account", "project", "token")

        self.assertEqual(
            [item["id"] for item in result["result"]],
            ["deployment-page-1", "deployment-page-2"],
        )
        self.assertEqual(
            cloudflare_get.call_args_list,
            [
                call(
                    "/accounts/account/pages/projects/project/deployments"
                    "?env=production&page=1&per_page=25",
                    "token",
                ),
                call(
                    "/accounts/account/pages/projects/project/deployments"
                    "?env=production&page=2&per_page=25",
                    "token",
                ),
            ],
        )

    @patch.object(MODULE, "cloudflare_get")
    def test_missing_pagination_metadata_fails_closed(self, cloudflare_get):
        cloudflare_get.return_value = {"success": True, "result": []}

        with self.assertRaisesRegex(
            MODULE.PreflightError, "pagination metadata is missing"
        ):
            MODULE.fetch_pages_deployments("account", "project", "token")

    @patch.object(MODULE, "cloudflare_get")
    def test_changed_total_pages_fails_closed(self, cloudflare_get):
        cloudflare_get.side_effect = [
            {
                "success": True,
                "result": [{"id": "deployment-page-1"}],
                "result_info": {"page": 1, "per_page": 25, "total_pages": 2},
            },
            {
                "success": True,
                "result": [{"id": "deployment-page-2"}],
                "result_info": {"page": 2, "per_page": 25, "total_pages": 3},
            },
        ]

        with self.assertRaisesRegex(
            MODULE.PreflightError, "pagination changed while being read"
        ):
            MODULE.fetch_pages_deployments("account", "project", "token")


if __name__ == "__main__":
    unittest.main()
