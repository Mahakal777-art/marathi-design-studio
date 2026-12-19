#!/usr/bin/env python3
"""Unit tests for the MDS production GO and paired rollback-baseline gates."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


GO = load_module("mds_production_go_gate", "production-go-gate.py")
RUNTIME = load_module("mds_production_runtime_preflight", "production-runtime-preflight.py")


def acceptance_text(blocked: tuple[str, ...] = ()) -> str:
    rows = ["| ID | Status |", "|---|---|"]
    for number in range(1, 128):
        criterion = f"A{number:03d}"
        status = "BLOCKED" if criterion in blocked else "PASS"
        rows.append(f"| {criterion} | {status} |")
    return "\n".join(rows)


def owner_text(approved: bool = True, undecided: tuple[str, ...] = (), support_configured: bool = False) -> str:
    status = "APPROVED FOR FREE PUBLIC LAUNCH — commercial payments held." if approved else "NOT APPROVED — decisions pending."
    rows = [
        "# Owner decision sheet",
        f"**Status: {status}**",
        "",
        "| Decision | Current implementation | Required choice | Owner decision |",
        "|---|---|---|---|",
    ]
    for label in (*GO.REQUIRED_DECISIONS, GO.SUPPORT_DECISION):
        if label == GO.SUPPORT_DECISION:
            value = "Official owner support email configured." if support_configured else "UNCONFIGURED — official owner contact not supplied."
        else:
            value = "Not decided." if label in undecided else "Approved: " + label + "."
        rows.append(f"| **{label}** | existing | choose | **{value}** |")
    return "\n".join(rows)

def valid_runtime_snapshot():
    worker_sha = "a" * 40
    current_pages_sha = "b" * 40
    worker_version_id = "11111111-1111-4111-8111-111111111111"
    rollback_pages_id = "22222222-2222-4222-8222-222222222222"
    current_pages_id = "33333333-3333-4333-8333-333333333333"
    return {
        "worker_deployments": {
            "success": True,
            "result": {"deployments": [{
                "id": "44444444-4444-4444-8444-444444444444",
                "versions": [{"version_id": worker_version_id, "percentage": 100}],
            }]},
        },
        "worker_version": {
            "success": True,
            "result": {"resources": {"bindings": [
                {"name": "BUILD_SHA", "type": "plain_text", "text": worker_sha},
                {"name": "ASSETS", "type": "assets"},
                {"name": "DB", "type": "d1", "database_id": "f5c0b6a8-bfa3-446e-8784-1800bb5dd55a"},
                {"name": "ANALYTICS_QUEUE", "type": "queue", "queue_name": "mds-prod-analytics"},
                {"name": "PAYMENTS_ENABLED", "type": "plain_text", "text": "false"},
            ]}},
        },
        "pages_deployments": {
            "success": True,
            "result": [
                {
                    "id": current_pages_id,
                    "created_on": "2026-12-18T00:00:00Z",
                    "environment": "production",
                    "is_skipped": False,
                    "latest_stage": {"status": "success"},
                    "deployment_trigger": {"metadata": {"branch": "main", "commit_hash": current_pages_sha}},
                },
                {
                    "id": rollback_pages_id,
                    "created_on": "2026-12-16T00:00:00Z",
                    "environment": "production",
                    "is_skipped": False,
                    "latest_stage": {"status": "success"},
                    "deployment_trigger": {"metadata": {"branch": "main", "commit_hash": worker_sha}},
                },
            ],
        },
        "worker_health": {"status": "ok", "commit_sha": worker_sha, "assets": True, "db": True, "analytics": True, "payments_enabled": False},
        "pages_build_info": {"mode": "production", "commit_sha": current_pages_sha},
    }


class ProductionGoGateTests(unittest.TestCase):
    def test_current_register_and_owner_sheet_parse_expected_coverage(self):
        # This checks document structure without hard-coding today's release outcome.
        # Future genuine acceptance closure/owner approval must not break the test suite.
        trace = (ROOT / "docs" / "A001-A127-TRACEABILITY.md").read_text(encoding="utf-8")
        owners = (ROOT / "docs" / "OWNER-DECISION-SHEET.md").read_text(encoding="utf-8")
        report = GO.evaluate_readiness(trace, owners)
        self.assertEqual(report["acceptance"]["observed_count"], 127)
        self.assertEqual(report["owner_decisions"]["required_count"], 3)
        self.assertEqual(report["owner_decisions"]["recorded_count"], 3)
        self.assertEqual(report["acceptance"]["owner_accepted_risk_ids"], ["A068", "A115"])
        self.assertEqual(report["owner_decisions"]["support_contact"], "CONFIGURED")
        self.assertTrue(report["owner_decisions"]["status"])

    def test_all_127_pass_and_three_free_launch_decisions_are_go(self):
        report = GO.evaluate_readiness(acceptance_text(), owner_text())
        self.assertEqual(report["status"], "GO")
        self.assertEqual(report["acceptance"]["pass_count"], 127)
        self.assertEqual(report["owner_decisions"]["recorded_count"], 3)
        self.assertEqual(report["commercial_payment_status"], "HOLD")
        self.assertTrue(report["commercial_payment_blockers"])
        self.assertEqual(report["blockers"], [])

    def test_owner_accepted_android_ios_risk_allows_free_go_without_claiming_pass(self):
        rows = acceptance_text().splitlines()
        rows = [line.replace("| A068 | PASS |", "| A068 | OWNER-ACCEPTED RISK |")
                .replace("| A115 | PASS |", "| A115 | OWNER-ACCEPTED RISK |") for line in rows]
        report = GO.evaluate_readiness("\n".join(rows), owner_text())
        self.assertEqual(report["status"], "GO")
        self.assertEqual(report["acceptance"]["pass_count"], 125)
        self.assertEqual(report["acceptance"]["owner_accepted_risk_ids"], ["A068", "A115"])
        self.assertEqual(report["acceptance"]["not_pass_ids"], [])

    def test_owner_accepted_risk_is_not_allowed_for_other_criteria(self):
        rows = acceptance_text().replace("| A050 | PASS |", "| A050 | OWNER-ACCEPTED RISK |")
        report = GO.evaluate_readiness(rows, owner_text())
        self.assertEqual(report["status"], "NO-GO")
        self.assertIn("A050", report["acceptance"]["not_pass_ids"])

    def test_unaccepted_physical_device_blockers_prevent_go(self):
        report = GO.evaluate_readiness(acceptance_text(("A068", "A115")), owner_text())
        self.assertEqual(report["status"], "NO-GO")
        self.assertIn("A068", report["acceptance"]["not_pass_ids"])
        self.assertIn("A115", report["acceptance"]["not_pass_ids"])

    def test_owner_not_approved_prevents_go_even_when_all_tests_pass(self):
        report = GO.evaluate_readiness(acceptance_text(), owner_text(approved=False))
        self.assertEqual(report["status"], "NO-GO")
        self.assertTrue(any("Owner decision sheet does not approve" in item for item in report["blockers"]))

    def test_any_undecided_owner_choice_prevents_go(self):
        report = GO.evaluate_readiness(
            acceptance_text(),
            owner_text(undecided=("Refund / reversal",)),
        )
        self.assertEqual(report["status"], "NO-GO")
        self.assertIn("Refund / reversal", report["owner_decisions"]["undecided"])

    def test_missing_and_duplicate_acceptance_ids_prevent_go(self):
        rows = acceptance_text().splitlines()
        missing = "\n".join(rows[:-1])
        duplicate = acceptance_text() + "\n| A001 | PASS |"
        self.assertEqual(GO.evaluate_readiness(missing, owner_text())["status"], "NO-GO")
        self.assertTrue(GO.evaluate_readiness(duplicate, owner_text())["acceptance"]["duplicate_ids"])

    def test_production_workflow_has_manual_typed_sha_gate_and_environment(self):
        workflow = (ROOT / ".github" / "workflows" / "production-release.yml").read_text(encoding="utf-8")
        self.assertIn("authorize_production_deploy:", workflow)
        self.assertIn("  pull_request:\n    branches:\n      - main", workflow)
        self.assertIn("production_confirmation:", workflow)
        self.assertIn('test "$CONFIRMATION" = "DEPLOY $BUILD_SHA"', workflow)
        self.assertIn("needs: [ci, security, production-authorization]", workflow)
        self.assertIn("if: github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'", workflow)
        self.assertIn("environment:\n      name: production", workflow)
        self.assertIn("python tools/production-go-gate.py", workflow)
        self.assertIn("python tools/production-runtime-preflight.py", workflow)
        self.assertIn("default: false", workflow)


class ProductionRuntimePreflightTests(unittest.TestCase):
    def test_mismatched_live_pair_uses_only_a_successful_matching_rollback_pair(self):
        result = RUNTIME.verify_runtime_snapshot(valid_runtime_snapshot())
        self.assertEqual(result["baseline_sha"], "a" * 40)
        self.assertEqual(result["worker_version_id"], "11111111-1111-4111-8111-111111111111")
        self.assertEqual(result["pages_deployment_id"], "22222222-2222-4222-8222-222222222222")
        self.assertEqual(result["current_pages_deployment_id"], "33333333-3333-4333-8333-333333333333")
        self.assertEqual(result["current_pages_sha"], "b" * 40)
        self.assertEqual(result["current_pair_status"], "MISMATCH_WITH_VERIFIED_PAIRED_ROLLBACK")
        self.assertFalse(result["payments_enabled"])

    def test_current_pair_is_marked_match_when_live_sha_agrees(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_deployments"]["result"][0]["deployment_trigger"]["metadata"]["commit_hash"] = "a" * 40
        snapshot["pages_build_info"]["commit_sha"] = "a" * 40
        result = RUNTIME.verify_runtime_snapshot(snapshot)
        self.assertEqual(result["current_pair_status"], "MATCH")
        self.assertEqual(result["pages_deployment_id"], "33333333-3333-4333-8333-333333333333")

    def test_legacy_matching_build_info_without_mode_is_accepted_for_paired_baseline(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_build_info"] = {"commit_sha": "a" * 40}
        for deployment in snapshot["pages_deployments"]["result"]:
            deployment["deployment_trigger"]["metadata"]["commit_hash"] = "a" * 40
        result = RUNTIME.verify_runtime_snapshot(snapshot)
        self.assertEqual(result["baseline_sha"], "a" * 40)
        self.assertEqual(result["current_pair_status"], "MATCH")

    def test_legacy_build_info_without_mode_fails_when_pair_mismatches(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_build_info"] = {"commit_sha": "b" * 40}
        with self.assertRaisesRegex(RUNTIME.PreflightError, "mode is not production"):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_preview_mode_build_info_fails_closed(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_build_info"]["mode"] = "preview"
        with self.assertRaisesRegex(RUNTIME.PreflightError, "mode is not production"):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_worker_pages_mismatch_without_matching_rollback_target_fails_closed(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_deployments"]["result"] = snapshot["pages_deployments"]["result"][:1]
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_live_pages_sha_must_match_latest_successful_deployment_record(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_build_info"]["commit_sha"] = "c" * 40
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_non_healthy_worker_binding_fails_closed(self):
        snapshot = valid_runtime_snapshot()
        snapshot["worker_health"]["analytics"] = False
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_worker_traffic_split_fails_closed(self):
        snapshot = valid_runtime_snapshot()
        snapshot["worker_deployments"]["result"]["deployments"][0]["versions"].append({
            "version_id": "55555555-5555-4555-8555-555555555555",
            "percentage": 0.01,
        })
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_worker_must_use_the_dedicated_production_d1(self):
        snapshot = valid_runtime_snapshot()
        bindings = snapshot["worker_version"]["result"]["resources"]["bindings"]
        next(item for item in bindings if item["name"] == "DB")["database_id"] = "ad838324-4b62-46b8-af81-d500471cd72a"
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_production_payments_must_remain_disabled(self):
        snapshot = valid_runtime_snapshot()
        bindings = snapshot["worker_version"]["result"]["resources"]["bindings"]
        next(item for item in bindings if item["name"] == "PAYMENTS_ENABLED")["text"] = "true"
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)

    def test_pages_must_be_a_successful_main_deployment(self):
        snapshot = valid_runtime_snapshot()
        snapshot["pages_deployments"]["result"][0]["deployment_trigger"]["metadata"]["branch"] = "release/test"
        with self.assertRaises(RUNTIME.PreflightError):
            RUNTIME.verify_runtime_snapshot(snapshot)


if __name__ == "__main__":
    unittest.main()
