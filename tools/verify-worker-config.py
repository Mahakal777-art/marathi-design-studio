#!/usr/bin/env python3
"""Fail closed when the Worker config drifts from the inspected live preview contract."""
from pathlib import Path
import sys
import tomllib

path = Path("worker/wrangler.toml")
config = tomllib.loads(path.read_text(encoding="utf-8"))

def require(condition, message):
    if not condition:
        raise SystemExit("WORKER CONFIG MISMATCH: " + message)
    print("PASS", message)

require(config.get("name") == "marathi-design-studio-platform", "Worker name")
require(config.get("main") == "src/index.mjs", "Worker entry point")
require(config.get("compatibility_date") == "2026-12-12", "compatibility date")
require(config.get("compatibility_flags") == ["nodejs_compat"], "compatibility flags")

assets = config.get("assets", {})
require(assets.get("binding") == "ASSETS" and assets.get("directory") == "../", "ASSETS binding and asset directory")
require(assets.get("run_worker_first") is True, "ASSETS run_worker_first")
databases = config.get("d1_databases", [])
require(len(databases) == 1, "exactly one D1 binding")
db = databases[0]
require(db.get("binding") == "DB" and db.get("database_name") == "mds-model3-preview", "D1 binding and database name")
require(db.get("database_id") == "ad838324-4b62-46b8-af81-d500471cd72a", "D1 database ID")
require(db.get("migrations_dir") == "migrations", "D1 migration directory")

queues = config.get("queues", {})
producers = queues.get("producers", [])
consumers = queues.get("consumers", [])
require(len(producers) == 1 and producers[0] == {"binding": "ANALYTICS_QUEUE", "queue": "mds-analytics"}, "analytics queue producer")
require(len(consumers) == 1, "exactly one analytics queue consumer")
consumer = consumers[0]
require(consumer.get("queue") == "mds-analytics", "analytics queue consumer target")
require(consumer.get("dead_letter_queue") == "mds-analytics-dlq", "analytics DLQ")
require(consumer.get("max_batch_size") == 10 and consumer.get("max_batch_timeout") == 5, "queue batch settings")
require(consumer.get("max_retries") == 5 and consumer.get("max_concurrency") == 10, "queue retry and concurrency settings")

observability = config.get("observability", {})
logs = observability.get("logs", {})
require(observability.get("enabled") is True and observability.get("head_sampling_rate") == 1.0, "observability and sampling")
require(logs.get("enabled") is True and logs.get("invocation_logs") is True, "invocation logs")
require("traces" not in observability or observability["traces"].get("enabled") is False, "traces remain disabled")

variables = config.get("vars", {})
require(set(variables) == {"BUILD_SHA"} and variables["BUILD_SHA"] == "unversioned", "only declared plaintext var is BUILD_SHA fallback")
require(not config.get("routes") and not config.get("custom_domains"), "no undeclared route or custom-domain configuration")
print("Worker Wrangler config contract passed.")
