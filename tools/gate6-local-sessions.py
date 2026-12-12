#!/usr/bin/env python3
"""Owner-session end-to-end tests on a disposable Wrangler-local Worker and D1.

The test generates its own synthetic ADMIN_VERIFICATION_TOKEN. It never reads,
requests, changes or rotates the live preview Worker secret.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "worker"
DATABASE = "mds-model3-preview"
WRANGLER = ["npx", "--yes", "wrangler@4.135.0"]
WRANGLER_DEV = ["npx", "--yes", "wrangler@4.173.1"]
BASE = "http://127.0.0.1:8787"


def run_cli(args: list[str], cwd: Path) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
        timeout=180,
    )
    if result.returncode:
        raise RuntimeError(f"Local Wrangler command failed ({result.returncode}): {result.stdout[-2500:]}")
    return result.stdout


def check(condition: bool, label: str) -> None:
    if not condition:
        raise AssertionError(label)
    print("PASS [LOCAL WRANGLER + isolated local D1 + synthetic ADMIN_VERIFICATION_TOKEN]", label)


def request(method: str, path: str, token: str | None = None, body: dict | None = None) -> tuple[int, dict]:
    headers = {"Origin": BASE, "User-Agent": "MDS-GATE6-local-session-test/1.0"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read()
            status = response.status
    except urllib.error.HTTPError as error:
        raw = error.read()
        status = error.code
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = {"body": raw.decode("utf-8", "replace")[:300]}
    return status, parsed if isinstance(parsed, dict) else {"value": parsed}


def main() -> None:
    fake_admin = secrets.token_hex(32)
    fake_rate_salt = secrets.token_hex(32)
    with tempfile.TemporaryDirectory(prefix="mds-gate6-local-d1-") as temp:
        persist = Path(temp) / "persist"
        persist.mkdir()
        log_path = Path(temp) / "wrangler-dev.log"

        # Every D1 operation below is explicitly --local with a temporary persistence path.
        migration_command = WRANGLER + [
            "d1", "migrations", "apply", DATABASE,
            "--local", "--persist-to", str(persist),
            "--config", "wrangler.toml",
        ]
        run_cli(migration_command, WORKER)
        check(True, "all migrations applied to disposable local D1 only")

        with log_path.open("w", encoding="utf-8") as log:
            dev_command = WRANGLER_DEV + [
                "dev", "--local", "--persist-to", str(persist),
                "--config", "wrangler.toml",
                "--ip", "127.0.0.1", "--port", "8787",
                "--var", "BUILD_SHA:GATE6-LOCAL-SESSION-TEST",
                "--var", "ADMIN_VERIFICATION_TOKEN:" + fake_admin,
                "--var", "RATE_LIMIT_SALT:" + fake_rate_salt,
                "--var", "PAYMENT_UPI_VPA:gate6@example.invalid",
            ]
            process = subprocess.Popen(
                dev_command,
                cwd=WORKER,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
            )
            try:
                ready = False
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        details = log_path.read_text(encoding="utf-8", errors="replace")
                        for secret in (fake_admin, fake_rate_salt):
                            details = details.replace(secret, "[redacted]")
                        print("Wrangler dev exited before readiness. Sanitized local log tail:")
                        print(details[-7000:])
                        raise RuntimeError("Wrangler dev exited before local Worker became ready")
                    try:
                        with urllib.request.urlopen(BASE + "/api/health", timeout=3) as response:
                            health = json.loads(response.read().decode("utf-8"))
                            if response.status == 200 and health.get("db") is True:
                                ready = True
                                break
                    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
                        time.sleep(1)
                check(ready, "local Worker started with fresh local D1 and ASSETS binding")
                if not ready:
                    details = log_path.read_text(encoding="utf-8", errors="replace")
                    for secret in (fake_admin, fake_rate_salt):
                        details = details.replace(secret, "[redacted]")
                    print("Wrangler dev readiness timeout. Sanitized local log tail:")
                    print(details[-7000:])
                    raise RuntimeError("Local Worker readiness timeout")

                status, _ = request("GET", "/api/admin/payments?status=pending")
                check(status == 403, "unauthorized request without a session is rejected")

                wrong_admin = "0" * 64 if fake_admin != "0" * 64 else "1" * 64
                status, _ = request("POST", "/api/admin/session", wrong_admin, {})
                check(status == 403, "invalid admin verification credential is rejected")

                status, _ = request("GET", "/api/admin/payments?status=pending", "not-a-session-token")
                check(status == 403, "malformed/invalid session token is rejected")

                status, login = request("POST", "/api/admin/session", fake_admin, {})
                check(status == 201, "synthetic local owner credential creates an authenticated session")
                session = str(login.get("session_token", ""))
                check(len(session) == 64 and all(c in "0123456789abcdef" for c in session),
                      "login returns a 32-byte hexadecimal session token")

                status, payments = request("GET", "/api/admin/payments?status=pending", session)
                check(status == 200 and payments.get("payments") == [],
                      "valid unexpired session authorizes the owner payment list")

                tampered = session[:-1] + ("0" if session[-1] != "0" else "1")
                status, _ = request("GET", "/api/admin/payments?status=pending", tampered)
                check(status == 403, "tampered session token is rejected")

                session_hash = hashlib.sha256(session.encode("utf-8")).hexdigest()
                expire_sql = (
                    "UPDATE admin_sessions SET expires_at=1 "
                    "WHERE session_hash='" + session_hash + "'"
                )
                expire_command = WRANGLER + [
                    "d1", "execute", DATABASE,
                    "--local", "--persist-to", str(persist),
                    "--config", "wrangler.toml",
                    "--command", expire_sql,
                ]
                run_cli(expire_command, WORKER)
                status, _ = request("GET", "/api/admin/payments?status=pending", session)
                check(status == 403, "expired session is rejected after local D1 expiry simulation")

                status, login2 = request("POST", "/api/admin/session", fake_admin, {})
                check(status == 201, "owner can create a fresh session after expiry")
                session2 = str(login2.get("session_token", ""))
                status, logout = request("DELETE", "/api/admin/session", session2, {})
                check(status == 200 and logout.get("status") == "logged_out",
                      "logout revokes the authenticated local session")
                status, _ = request("GET", "/api/admin/payments?status=pending", session2)
                check(status == 403, "logged-out session cannot access the owner payment list")
                print("GATE6 LOCAL SESSION CASES COMPLETE; live owner secret was not read or changed")
            finally:
                process.terminate()
                try:
                    process.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)


if __name__ == "__main__":
    main()
