#!/usr/bin/env python3
"""Controlled real-time check of the 15-minute owner session.

Phase A signs in through /api/admin/session against a local `wrangler dev --local`,
records the returned session token and its expiry, and proves the token works.
Phase B runs after the 15-minute window and proves the same token is now rejected.

The token is a local fake-only value from worker/.dev.vars; it is written to
test-results/ (git-ignored) and never printed.

Usage:
  py -3 tools/session-expiry-test.py a
  py -3 tools/session-expiry-test.py b
"""
from __future__ import annotations

import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8787"
STATE = Path("test-results/session-expiry.json")


def env_token():
    for line in Path("worker/.dev.vars").read_text(encoding="utf-8").splitlines():
        if line.startswith("ADMIN_VERIFICATION_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("no local admin token in worker/.dev.vars")


def call(method, path, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def phase_a():
    status, body = call("POST", "/api/admin/session", env_token())
    if status != 201:
        raise SystemExit(f"login failed: {status} {body[:160]}")
    data = json.loads(body)
    token, expires_at = data["session_token"], data["expires_at"]
    ttl = expires_at - int(time.time() * 1000)
    print(f"login status {status}; session expires in {ttl} ms (expected ~900000)")
    assert 880000 <= ttl <= 900000, f"unexpected session TTL: {ttl} ms"

    list_status, _ = call("GET", "/api/admin/payments?status=pending", token)
    print("owner list with fresh session:", list_status)
    assert list_status == 200, list_status

    tampered = secrets.token_hex(32)
    bad_status, _ = call("GET", "/api/admin/payments?status=pending", tampered)
    print("owner list with a made-up session token:", bad_status)
    assert bad_status == 403, bad_status

    raw_status, _ = call("GET", "/api/admin/payments?status=pending", env_token())
    print("owner list with the raw admin token instead of a session:", raw_status)
    assert raw_status == 403, raw_status

    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"session_token": token, "expires_at": expires_at,
                                 "created_at": int(time.time() * 1000)}), encoding="utf-8")
    print("phase A PASS; waiting for the real 15-minute expiry before phase B")


def phase_b():
    state = json.loads(STATE.read_text(encoding="utf-8"))
    waited = int(time.time() * 1000) - state["created_at"]
    status, body = call("GET", "/api/admin/payments?status=pending", state["session_token"])
    print(f"after {waited / 60000:.1f} minutes the same session returns: {status} {body[:120]}")
    assert status == 403, f"expired session was still accepted: {status}"
    print("phase B PASS: the session was rejected after real-time expiry")
    STATE.unlink(missing_ok=True)


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "a"
    phase_a() if phase == "a" else phase_b()
