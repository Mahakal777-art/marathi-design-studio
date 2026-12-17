#!/usr/bin/env python3
"""Validate the isolated MDS V2 preview Worker configuration."""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

CONFIG = Path("worker/wrangler.v2-preview.toml")
EXPECTED_DB_ID = "bc7d709b-330f-4b95-8309-793d9ee89e0a"


def main() -> int:
    try:
        data = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        print(f"BLOCKED: cannot parse {CONFIG}: {exc}")
        return 1

    errors: list[str] = []
    if data.get("name") != "marathi-design-studio-platform-v2":
        errors.append("Worker name is not the isolated V2 preview name")
    assets = data.get("assets", {})
    if assets.get("binding") != "ASSETS" or assets.get("directory") != "../":
        errors.append("ASSETS binding must serve the repository root")
    databases = data.get("d1_databases", [])
    if len(databases) != 1:
        errors.append("Exactly one D1 binding is required")
    elif (
        databases[0].get("binding") != "DB"
        or databases[0].get("database_name") != "mds-v2-preview"
        or databases[0].get("database_id") != EXPECTED_DB_ID
    ):
        errors.append("D1 binding does not point to the dedicated V2 preview database")
    producers = data.get("queues", {}).get("producers", [])
    consumers = data.get("queues", {}).get("consumers", [])
    if len(producers) != 1 or producers[0].get("queue") != "mds-v2-analytics":
        errors.append("Analytics producer must use mds-v2-analytics")
    if len(consumers) != 1 or consumers[0].get("queue") != "mds-v2-analytics":
        errors.append("Analytics consumer must use mds-v2-analytics")
    elif consumers[0].get("dead_letter_queue") != "mds-v2-analytics-dlq":
        errors.append("Analytics consumer must use the dedicated V2 dead-letter queue")
    if data.get("vars", {}).get("PAYMENTS_ENABLED") != "false":
        errors.append("Payments must remain disabled in V2 preview")
    if "env" in data:
        errors.append("V2 preview config must not define inherited production environments")

    if errors:
        for error in errors:
            print("BLOCKED:", error)
        return 1
    print("PASS: V2 Worker, ASSETS, D1, queues and disabled payments are isolated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
