#!/usr/bin/env python3
"""Idempotent provisioning for the isolated production-candidate stack.

Creates only the authorized resources if missing:
  D1 database   mds-prod
  Queues        mds-prod-analytics, mds-prod-analytics-dlq
  Pages project marathi-design-studio-full (service binding MDS_PLATFORM -> prod Worker)

Never touches preview or live V1 resources, DNS, or custom domains.
"""
from __future__ import annotations
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ACCOUNT_ID = os.environ["CLOUDFLARE_ACCOUNT_ID"]
TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]
API = "https://api.cloudflare.com/client/v4"

D1_NAME = "mds-prod"
QUEUES = ["mds-prod-analytics", "mds-prod-analytics-dlq"]
PAGES_PROJECT = "marathi-design-studio-full"
WORKER_NAME = "marathi-design-studio-platform-prod"


def call(method: str, path: str, body: dict | None = None, allow_status: tuple[int, ...] = ()):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        payload = error.read()
        if error.code in allow_status:
            return error.code, json.loads(payload or b"{}")
        raise RuntimeError(f"Cloudflare API {method} {path} failed with HTTP {error.code}") from None


def ensure_d1() -> str:
    status, payload = call("GET", f"/accounts/{ACCOUNT_ID}/d1/database")
    if status != 200 or payload.get("success") is not True:
        raise RuntimeError("Could not list D1 databases.")
    for item in payload.get("result") or []:
        if item.get("name") == D1_NAME:
            print(f"D1 database {D1_NAME} already exists.")
            return item["uuid"]
    status, payload = call("POST", f"/accounts/{ACCOUNT_ID}/d1/database", {"name": D1_NAME})
    result = payload.get("result") or {}
    uuid = result.get("uuid")
    if payload.get("success") is not True or not uuid:
        raise RuntimeError("Could not create D1 database " + D1_NAME)
    print(f"Created D1 database {D1_NAME}.")
    return uuid


def list_queues() -> set[str]:
    status, payload = call("GET", f"/accounts/{ACCOUNT_ID}/queues")
    if status != 200 or payload.get("success") is not True:
        raise RuntimeError("Could not list queues.")
    result = payload.get("result")
    if isinstance(result, dict):
        result = result.get("queues") or []
    return {item.get("queue_name") for item in (result or []) if isinstance(item, dict)}


def ensure_queues() -> None:
    existing = list_queues()
    for name in QUEUES:
        if name in existing:
            print(f"Queue {name} already exists.")
            continue
        status, payload = call("POST", f"/accounts/{ACCOUNT_ID}/queues", {"queue_name": name})
        if payload.get("success") is not True:
            raise RuntimeError("Could not create queue " + name)
        print(f"Created queue {name}.")


def ensure_pages_project() -> None:
    binding = {"production": {"services": {"MDS_PLATFORM": {"service": WORKER_NAME, "environment": "production"}}}}
    status, payload = call(
        "GET",
        f"/accounts/{ACCOUNT_ID}/pages/projects/{PAGES_PROJECT}",
        allow_status=(404,),
    )
    if status != 200:
        body = {
            "name": PAGES_PROJECT,
            "production_branch": "main",
            "deployment_configs": binding,
        }
        _, created = call("POST", f"/accounts/{ACCOUNT_ID}/pages/projects", body)
        if created.get("success") is not True:
            raise RuntimeError("Could not create Pages project " + PAGES_PROJECT)
        print(f"Created Pages project {PAGES_PROJECT} with MDS_PLATFORM service binding.")
        return
    print(f"Pages project {PAGES_PROJECT} already exists; ensuring service binding.")
    _, patched = call(
        "PATCH",
        f"/accounts/{ACCOUNT_ID}/pages/projects/{PAGES_PROJECT}",
        {"deployment_configs": binding},
    )
    if patched.get("success") is not True:
        raise RuntimeError("Could not set MDS_PLATFORM service binding on Pages project.")


def patch_wrangler(d1_id: str) -> None:
    path = Path("worker/wrangler.toml")
    text = path.read_text(encoding="utf-8")
    if "PROD_D1_DATABASE_ID" in text:
        path.write_text(text.replace("PROD_D1_DATABASE_ID", d1_id), encoding="utf-8")
        print("Wrote prod D1 database ID into worker/wrangler.toml.")
    elif d1_id not in text:
        raise RuntimeError("Could not resolve the prod D1 database ID in wrangler.toml.")


def main() -> int:
    d1_id = ensure_d1()
    ensure_queues()
    ensure_pages_project()
    patch_wrangler(d1_id)
    Path("artifacts").mkdir(exist_ok=True)
    Path("artifacts/prod-resources.json").write_text(
        json.dumps({"d1_name": D1_NAME, "d1_id": d1_id, "queues": QUEUES, "pages_project": PAGES_PROJECT, "worker": WORKER_NAME}, indent=2) + "\n",
        encoding="utf-8",
    )
    github_env = os.environ.get("GITHUB_ENV")
    if github_env:
        with open(github_env, "a", encoding="utf-8") as handle:
            handle.write(f"PROD_D1_DATABASE_ID={d1_id}\n")
    print("Production-candidate provisioning complete (names only; no secret values logged).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
