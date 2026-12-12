#!/usr/bin/env python3
"""Read-only smoke checks against the deployed Model 3 Worker."""
from __future__ import annotations
import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("LIVE_BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev/").rstrip("/") + "/"

def get(path: str):
    request = urllib.request.Request(BASE + path.lstrip("/"), headers={"User-Agent": "MDS-live-smoke/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()

def require(condition: bool, message: str):
    if not condition:
        raise AssertionError(message)
    print("PASS", message)

status, headers, body = get("/api/health")
require(status == 200, "health endpoint returns HTTP 200")
health = json.loads(body)
require(health.get("status") == "ok", "Worker reports healthy status")
require(health.get("assets") is True, "ASSETS binding is available at runtime")
require(health.get("db") is True, "D1 binding is available at runtime")
require(health.get("analytics") is True, "analytics queue binding is available at runtime")

index_status, index_headers, index_body = get("/index.html")
print("INDEX.HTML", index_status, index_headers.get("Content-Type"), index_body[:160].decode("utf-8", "replace"))
require(index_status == 200, f"/index.html returns HTTP 200 (got {index_status})")

root_status, root_headers, root_body = get("/")
print("ROOT", root_status, root_headers.get("Content-Type"), root_body[:160].decode("utf-8", "replace"))
require(root_status == 200, f"/ returns HTTP 200 (got {root_status}; body={root_body[:160]!r})")
require("connect-src 'self' blob:" in root_headers.get("Content-Security-Policy", ""), "root CSP allows editor blob exports")
require(root_headers.get("X-Frame-Options") == "DENY", "root response denies framing")

for path, expected in [
    ("/", "text/html"),
    ("/js/app.mjs", "javascript"),
    ("/css/app.css", "text/css"),
    ("/manifest.webmanifest", "manifest"),
    ("/sw.js", "javascript"),
]:
    status, headers, body = get(path)
    content_type = headers.get("Content-Type", "").lower()
    require(status == 200, f"{path} returns HTTP 200")
    if expected == "javascript":
        require("javascript" in content_type or "ecmascript" in content_type, f"{path} has JavaScript MIME type")
    elif expected == "manifest":
        require("json" in content_type or "manifest" in content_type, f"{path} has manifest MIME type")
    else:
        require(expected in content_type, f"{path} has {expected} MIME type")

status, headers, body = get("/owner")
require(status == 200, "private owner console route returns HTTP 200")
owner_html = body.decode("utf-8", "replace")
require("Owner Console" in owner_html and 'id="token"' in owner_html, "owner console renders token login")
require("noindex,nofollow" in owner_html, "owner console is marked noindex")

status, headers, body = get("/api/admin/payments?status=pending")
require(status == 403, "owner payment list rejects unauthenticated requests")
require("no-store" in headers.get("Cache-Control", "").lower(), "owner payment list is not cached")

print("LIVE WORKER SMOKE PASSED:", BASE)
