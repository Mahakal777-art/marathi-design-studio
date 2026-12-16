#!/usr/bin/env python3
"""Prove migration 0005 makes offer_events persistence and daily metrics atomic.

Runs only against a disposable Wrangler-local D1 database. Never passes --remote.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "worker"
MIGRATIONS = WORKER / "migrations"
DATABASE = "mds-model3-preview"
WRANGLER = ["npx", "--yes", "wrangler@4.135.0"]
OFFER_ID = "off1"
LEGACY_EVENT_ID = "1" * 32
DAY = "2026-12-16"


def run(args: list[str], allow_failure: bool = False) -> tuple[int, str]:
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
    if result.returncode and not allow_failure:
        print(result.stdout)
        raise SystemExit(f"Local D1 command failed ({result.returncode}): {' '.join(args)}")
    return result.returncode, result.stdout


def parse_json(output: str) -> list[dict]:
    start, end = output.find("["), output.rfind("]")
    if start < 0 or end < start:
        raise SystemExit("Could not find JSON results in Wrangler output:\n" + output)
    return json.loads(output[start : end + 1])


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="mds-atomic-events-") as persist:
        common = ["--local", "--persist-to", persist, "--config", "wrangler.toml"]

        def execute(sql: str, allow_failure: bool = False, json_output: bool = False) -> tuple[int, str]:
            extra = ["--json"] if json_output else []
            return run(
                WRANGLER + ["d1", "execute", DATABASE] + common + ["--command", sql] + extra,
                allow_failure=allow_failure,
            )

        def execute_file(path: Path) -> str:
            _, output = run(
                WRANGLER + ["d1", "execute", DATABASE] + common + ["--file", str(path)]
            )
            return output

        def scalar(sql: str) -> str:
            _, output = execute(sql, json_output=True)
            rows = parse_json(output)[0]["results"]
            return str(rows[0]["value"])

        # Apply the pre-existing migrations only, then seed historical rows that
        # must survive migration 0005 unchanged.
        for name in (
            "0001_model3.sql",
            "0002_payment_event_idempotency.sql",
            "0003_admin_sessions.sql",
            "0004_idempotency_request_fingerprint.sql",
        ):
            execute_file(MIGRATIONS / name)
        execute(
            "INSERT INTO businesses(id,name,owner_name,phone_e164,address,operating_hours,created_at,updated_at) "
            "VALUES('biz1','QA Merchant','','+919876543210','','',1,1)"
        )
        execute(
            "INSERT INTO offers(id,business_id,slug,state,headline,description,price_text,discount_text,"
            "validity_text,template_id,template_version,schema_version,content_json,edit_token_hash,"
            "expires_at,published_at,updated_at,version) VALUES('off1','biz1',"
            "'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa','published','QA Offer','','','','','retail-new-stock',"
            "1,1,'{}','hash',4102444800000,1,1,1)"
        )
        execute(
            "INSERT INTO offer_events(event_id,offer_id,event_type,event_day,created_at) "
            f"VALUES('{LEGACY_EVENT_ID}','off1','page_view','2026-12-01',1000)"
        )
        execute(
            "INSERT INTO daily_offer_metrics(offer_id,event_day,page_views,whatsapp_clicks,shares,qr_scans,updated_at) "
            "VALUES('off1','2026-12-01',5,2,1,0,1000)"
        )

        # Apply the additive migration 0005 on top of existing data.
        execute_file(MIGRATIONS / "0005_offer_event_daily_metrics_atomic.sql")
        legacy = scalar(
            "SELECT page_views || ',' || whatsapp_clicks || ',' || shares || ',' || qr_scans AS value "
            "FROM daily_offer_metrics WHERE offer_id='off1' AND event_day='2026-12-01'"
        )
        assert legacy == "5,2,1,0", f"historical metrics changed: {legacy}"
        assert scalar(f"SELECT COUNT(*) AS value FROM offer_events WHERE event_id='{LEGACY_EVENT_ID}'") == "1"
        print("PASS migration 0005 preserves existing offer_events and daily_offer_metrics rows")

        # Re-applying 0005 is idempotent.
        execute_file(MIGRATIONS / "0005_offer_event_daily_metrics_atomic.sql")
        assert scalar(
            "SELECT COUNT(*) AS value FROM sqlite_master WHERE type='trigger' "
            "AND name='trg_offer_events_daily_metrics'"
        ) == "1"
        assert scalar("SELECT COUNT(*) AS value FROM schema_migrations WHERE version=5") == "1"
        print("PASS migration 0005 re-apply is idempotent")

        # Insert each of the four event types twice (duplicate delivery) using the
        # exact statement the Worker queue consumer executes.
        types = ["page_view", "whatsapp_click", "share", "qr_scan"]
        for index, event_type in enumerate(types):
            event_id = str(index + 2) * 32
            sql = (
                "INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) "
                f"SELECT '{event_id}','{OFFER_ID}','{event_type}','{DAY}',2000 "
                f"WHERE EXISTS(SELECT 1 FROM offers WHERE id='{OFFER_ID}')"
            )
            execute(sql)
            execute(sql)
        metrics = scalar(
            "SELECT page_views || ',' || whatsapp_clicks || ',' || shares || ',' || qr_scans AS value "
            f"FROM daily_offer_metrics WHERE offer_id='{OFFER_ID}' AND event_day='{DAY}'"
        )
        assert metrics == "1,1,1,1", f"unexpected metrics after duplicate delivery: {metrics}"
        assert scalar(f"SELECT COUNT(*) AS value FROM offer_events WHERE event_day='{DAY}'") == "4"
        print("PASS all four event types increment once and duplicate delivery is ignored")

        # Unknown offer: the guarded INSERT inserts nothing and creates no metrics row.
        unknown = "f" * 32
        execute(
            "INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) "
            f"SELECT '{'9' * 32}','{unknown}','share','{DAY}',2000 "
            f"WHERE EXISTS(SELECT 1 FROM offers WHERE id='{unknown}')"
        )
        assert scalar(f"SELECT COUNT(*) AS value FROM offer_events WHERE offer_id='{unknown}'") == "0"
        assert scalar(f"SELECT COUNT(*) AS value FROM daily_offer_metrics WHERE offer_id='{unknown}'") == "0"
        print("PASS unknown offer events are ignored without metrics")

        # Atomicity: force the metrics write to fail and prove the event insert rolls back.
        execute(
            "CREATE TRIGGER tmp_fail_metrics BEFORE INSERT ON daily_offer_metrics "
            "WHEN NEW.event_day='2099-01-01' BEGIN SELECT RAISE(ABORT,'simulated metrics failure'); END"
        )
        failed_id = "8" * 32
        code, output = execute(
            "INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) "
            f"SELECT '{failed_id}','{OFFER_ID}','share','2099-01-01',3000 "
            f"WHERE EXISTS(SELECT 1 FROM offers WHERE id='{OFFER_ID}')",
            allow_failure=True,
        )
        assert code != 0, "simulated metrics failure did not abort the event insert"
        assert "simulated metrics failure" in output
        execute("DROP TRIGGER tmp_fail_metrics")
        assert scalar(f"SELECT COUNT(*) AS value FROM offer_events WHERE event_id='{failed_id}'") == "0"
        assert scalar(
            f"SELECT COUNT(*) AS value FROM daily_offer_metrics WHERE offer_id='{OFFER_ID}' "
            "AND event_day='2099-01-01'"
        ) == "0"
        print("PASS failed metrics update rolls back the offer_events insert atomically")

        # A retry after the failure succeeds exactly once.
        execute(
            "INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) "
            f"SELECT '{failed_id}','{OFFER_ID}','share','2099-01-01',3000 "
            f"WHERE EXISTS(SELECT 1 FROM offers WHERE id='{OFFER_ID}')"
        )
        execute(
            "INSERT OR IGNORE INTO offer_events(event_id,offer_id,event_type,event_day,created_at) "
            f"SELECT '{failed_id}','{OFFER_ID}','share','2099-01-01',3000 "
            f"WHERE EXISTS(SELECT 1 FROM offers WHERE id='{OFFER_ID}')"
        )
        assert scalar(
            f"SELECT shares AS value FROM daily_offer_metrics WHERE offer_id='{OFFER_ID}' "
            "AND event_day='2099-01-01'"
        ) == "1"
        print("PASS retry after failure persists once; duplicate retry does not double count")

        print("PASS atomic offer event metrics integration: local D1 only; remote D1 untouched")


if __name__ == "__main__":
    main()
