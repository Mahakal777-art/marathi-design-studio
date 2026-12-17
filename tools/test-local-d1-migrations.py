#!/usr/bin/env python3
"""Replay every committed D1 migration in a fresh Wrangler-local D1 database."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "worker"
DATABASE = os.environ.get("MDS_LOCAL_D1_DATABASE", "mds-model3-preview")
CONFIG = os.environ.get("MDS_WRANGLER_CONFIG", "wrangler.toml")
WRANGLER = ["npx", "--yes", "wrangler@4.135.0"]


def run(args: list[str]) -> str:
    # Windows exposes npx as a .cmd shim, which CreateProcess cannot launch
    # directly. Route only that fixed tool invocation through cmd.exe; keep
    # the argument vector and SQL values quoted by subprocess.
    command = (
        ["cmd.exe", "/d", "/c", "npx.cmd", *args[1:]]
        if os.name == "nt" and args and args[0] == "npx"
        else args
    )
    result = subprocess.run(
        command,
        cwd=WORKER,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    print("$", " ".join(args))
    print(result.stdout)
    if result.returncode:
        raise SystemExit(f"Local D1 command failed ({result.returncode})")
    return result.stdout


def expect(output: str, value: str, label: str) -> None:
    if value not in output:
        raise SystemExit(f"Local D1 verification failed: {label}; missing {value!r}")
    print("PASS", label)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="mds-fresh-local-d1-") as persist:
        common = [
            "--local",
            "--persist-to",
            persist,
            "--config",
            CONFIG,
        ]

        # Local-only: never pass --remote and never address the remote D1.
        apply_output = run(
            WRANGLER + ["d1", "migrations", "apply", DATABASE] + common
        )
        for migration in (
            "0001_model3.sql",
            "0002_payment_event_idempotency.sql",
            "0003_admin_sessions.sql",
            "0004_idempotency_request_fingerprint.sql",
            "0005_offer_event_daily_metrics_atomic.sql",
        ):
            expect(apply_output, migration, f"{migration} applied to fresh local D1")

        def query(sql: str) -> str:
            return run(
                WRANGLER
                + ["d1", "execute", DATABASE]
                + common
                + ["--command", sql]
            )

        history = query(
            "SELECT version || ':' || name AS migration "
            "FROM schema_migrations ORDER BY version"
        )
        for expected in (
            "1:model3-offers-payments-analytics",
            "2:payment-event-idempotency",
            "3:short-lived-admin-sessions",
            "4:offer-create-request-fingerprint",
            "5:offer-event-daily-metrics-atomic",
        ):
            expect(history, expected, "complete ordered migration history")

        table_count = query(
            "SELECT COUNT(*) AS app_table_count FROM sqlite_master "
            "WHERE type='table' AND name IN ("
            "'schema_migrations','businesses','offers','offer_assets',"
            "'offer_events','daily_offer_metrics','idempotency_keys',"
            "'rate_limit_buckets','payment_orders','payment_events',"
            "'payment_entitlements','audit_events','admin_sessions')"
        )
        expect(table_count, "13", "all 13 application tables present")

        idempotency_columns = query(
            "SELECT name FROM pragma_table_info('idempotency_keys') ORDER BY cid"
        )
        expect(
            idempotency_columns,
            "request_fingerprint_hash",
            "migration 0004 idempotency request fingerprint column",
        )

        admin_columns = query(
            "SELECT name FROM pragma_table_info('admin_sessions') ORDER BY cid"
        )
        for column in ("session_hash", "created_at", "expires_at", "revoked_at"):
            expect(admin_columns, column, "admin_sessions column " + column)

        admin_index = query(
            "SELECT name FROM sqlite_master WHERE type='index' "
            "AND name='idx_admin_sessions_expiry'"
        )
        expect(admin_index, "idx_admin_sessions_expiry", "admin session expiry index")

        payment_unique_index = query(
            "SELECT name FROM sqlite_master WHERE type='index' "
            "AND name='idx_payment_events_order_type'"
        )
        expect(payment_unique_index, "idx_payment_events_order_type", "migration 0002 unique index")

        explicit_indexes = query(
            "SELECT COUNT(*) AS explicit_index_count FROM sqlite_master "
            "WHERE type='index' AND name NOT LIKE 'sqlite_%'"
        )
        expect(explicit_indexes, "13", "all 13 migration-created indexes present")

        event_trigger = query(
            "SELECT name FROM sqlite_master WHERE type='trigger' "
            "AND name='trg_offer_events_daily_metrics'"
        )
        expect(event_trigger, "trg_offer_events_daily_metrics", "migration 0005 atomic event metrics trigger")

        # D1's SQLite compatibility layer intentionally restricts some reporting PRAGMAs
        # (including integrity_check); schema/history checks above are the supported checks.
        print("PASS fresh local D1 migration replay: versions 1, 2, 3, 4, 5; remote D1 untouched")


if __name__ == "__main__":
    main()
