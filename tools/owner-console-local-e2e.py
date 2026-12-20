#!/usr/bin/env python3
"""Exercise authenticated MDS owner-console payment actions against a disposable local D1."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qs, urlparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "worker"
DATABASE = "mds-model3-preview"
WRANGLER = ["npx", "--yes", "wrangler@4.175.0"]
DEV_VARS = WORKER / ".dev.vars"
ARTIFACTS = ROOT / "artifacts"
REPORT_PATH = ARTIFACTS / "owner-console-local-e2e.json"
SCREENSHOT_PATH = ARTIFACTS / "owner-console-local-e2e.png"

# Every identifier and credential in this test is synthetic and local-only.
BUSINESS_ID = "b" * 32
OFFER_ID = "a" * 32
OFFER_SLUG = "c" * 32
REJECT_ORDER_ID = "d" * 32
VERIFY_ORDER_ID = "e" * 32
LATE_ORDER_ID = "f" * 32
LATE_ORDER_REF = "MDS-" + "C" * 24


def require(condition: bool, message: str, checks: list[str]) -> None:
    if not condition:
        raise AssertionError(message)
    checks.append(message)
    print("PASS", message, flush=True)


def command(args: list[str], *, cwd: Path = WORKER, allow_failure: bool = False) -> str:
    if args and args[0] == "npx" and os.name == "nt":
        invocation = ["cmd.exe", "/d", "/c", "npx.cmd", *args[1:]]
    else:
        invocation = args
    result = subprocess.run(
        invocation,
        cwd=cwd,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.returncode and not allow_failure:
        raise RuntimeError(
            f"Local Wrangler command failed ({result.returncode}); "
            f"command={args[:5]!r}; output tail={result.stdout[-3000:]!r}"
        )
    return result.stdout


def parse_json_results(output: str) -> list[dict]:
    start, end = output.find("["), output.rfind("]")
    if start < 0 or end < start:
        raise RuntimeError("Wrangler did not return a JSON result array.")
    data = json.loads(output[start : end + 1])
    if not data:
        return []
    return list(data[0].get("results") or [])


def d1_command(persist: Path, *args: str) -> str:
    return command(
        WRANGLER
        + ["d1", "execute", DATABASE, "--local", "--persist-to", str(persist),
           "--config", "wrangler.toml", *args]
    )


def d1_rows(persist: Path, sql: str) -> list[dict]:
    return parse_json_results(d1_command(persist, "--command", sql, "--json"))


def d1_scalar(persist: Path, sql: str) -> str:
    rows = d1_rows(persist, sql)
    if len(rows) != 1 or "value" not in rows[0]:
        raise AssertionError("Expected one scalar result from disposable local D1.")
    return str(rows[0]["value"])


def local_json_post(base_url: str, path: str, payload: dict, headers: dict) -> tuple[int, dict]:
    request = urllib.request.Request(
        base_url + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Origin": base_url, **headers},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def reserve_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_worker(process: subprocess.Popen, base_url: str, log_path: Path) -> dict:
    last_error = "Worker did not become ready."
    for _ in range(60):
        if process.poll() is not None:
            last_error = f"Wrangler dev exited with code {process.returncode}."
            break
        try:
            with urllib.request.urlopen(base_url + "/api/health", timeout=2) as response:
                if response.status == 200:
                    return json.loads(response.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, json.JSONDecodeError) as error:
            last_error = f"{type(error).__name__}: {error}"
        time.sleep(0.5)
    tail = log_path.read_text(encoding="utf-8", errors="replace")[-5000:] if log_path.exists() else ""
    raise RuntimeError(f"Local Worker failed readiness: {last_error}\nWrangler log tail:\n{tail}")


def seed_sql(now: int, reject_utr: str, verify_utr: str, owner_token_hash: str, late_utr: str) -> str:
    return f"""
INSERT INTO businesses(id,name,owner_name,phone_e164,address,operating_hours,created_at,updated_at)
VALUES('{BUSINESS_ID}','MDS Local QA Merchant','Synthetic QA','+919876543210','','',1,1);
INSERT INTO offers(id,business_id,slug,state,headline,description,price_text,discount_text,validity_text,
 template_id,template_version,schema_version,content_json,edit_token_hash,expires_at,published_at,updated_at,version)
VALUES('{OFFER_ID}','{BUSINESS_ID}','{OFFER_SLUG}','published','Local QA offer','','','','',
 'retail-new-stock',1,1,'{{}}','{owner_token_hash}',4102444800000,1,1,1);
INSERT INTO payment_orders(id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,
 utr,utr_normalized,description,validity_days,created_at,utr_submitted_at)
VALUES('{REJECT_ORDER_ID}','MDS-{'A' * 24}','{BUSINESS_ID}','{OFFER_ID}','pro_monthly',9900,'INR','pending',
 '{reject_utr}','{reject_utr}','QA reject order',30,{now},{now});
INSERT INTO payment_orders(id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,
 utr,utr_normalized,description,validity_days,created_at,utr_submitted_at)
VALUES('{VERIFY_ORDER_ID}','MDS-{'B' * 24}','{BUSINESS_ID}','{OFFER_ID}','pro_monthly',9900,'INR','pending',
 '{verify_utr}','{verify_utr}','QA verify order',30,{now},{now});
INSERT INTO payment_orders(id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,
 utr,utr_normalized,description,validity_days,created_at,utr_submitted_at,expires_at)
VALUES('{LATE_ORDER_ID}','{LATE_ORDER_REF}','{BUSINESS_ID}','{OFFER_ID}','pro_monthly',9903,'INR','pending',
 '{late_utr}','{late_utr}','QA late order',30,{now - 3 * 86400000},{now - 7200000},{now - 3600000});
INSERT INTO payment_events(id,payment_order_id,event_type,actor,note,created_at)
VALUES('1' || substr('{REJECT_ORDER_ID}',2),'{REJECT_ORDER_ID}','created','merchant','Synthetic QA order',1),
       ('2' || substr('{REJECT_ORDER_ID}',2),'{REJECT_ORDER_ID}','utr_submitted','merchant','Synthetic UTR',1),
       ('3' || substr('{VERIFY_ORDER_ID}',2),'{VERIFY_ORDER_ID}','created','merchant','Synthetic QA order',1),
       ('4' || substr('{VERIFY_ORDER_ID}',2),'{VERIFY_ORDER_ID}','utr_submitted','merchant','Synthetic UTR',1),
       ('5' || substr('{LATE_ORDER_ID}',2),'{LATE_ORDER_ID}','created','merchant','Synthetic QA late order',1),
       ('6' || substr('{LATE_ORDER_ID}',2),'{LATE_ORDER_ID}','utr_submitted','merchant','Synthetic late UTR',1);
"""


def stop_process(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def main() -> int:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    if DEV_VARS.exists():
        raise RuntimeError(
            "Refusing to overwrite worker/.dev.vars. Move your existing local dev secrets "
            "before running this isolated owner-console test."
        )

    admin_token = secrets.token_hex(32)
    rate_salt = secrets.token_hex(32)
    offer_owner_token = secrets.token_hex(32)
    offer_owner_hash = hashlib.sha256(offer_owner_token.encode("utf-8")).hexdigest()
    reject_utr = "QA" + secrets.token_hex(8).upper()
    verify_utr = "QB" + secrets.token_hex(8).upper()
    late_utr = "QC" + secrets.token_hex(8).upper()
    reject_ref = "MDS-" + "A" * 24
    verify_ref = "MDS-" + "B" * 24
    now = int(time.time() * 1000)
    port = reserve_port()
    base_url = f"http://127.0.0.1:{port}"
    report: dict = {
        "status": "FAIL",
        "scope": "Wrangler-local D1 only",
        "base_url": base_url,
        "payment_refs": [reject_ref, verify_ref],
        "checks": [],
        "page_errors": [],
        "console_errors": [],
        "screenshots": [str(SCREENSHOT_PATH.relative_to(ROOT))],
        "production_or_preview_touched": False,
        "checkout_plan_refs": {},
    }
    checks: list[str] = report["checks"]
    process: subprocess.Popen | None = None
    log_handle = None
    dev_vars_created = False

    try:
        with tempfile.TemporaryDirectory(prefix="mds-owner-console-local-") as temporary:
            persist = Path(temporary) / "d1-state"
            persist.mkdir(parents=True, exist_ok=True)
            seed_path = Path(temporary) / "seed-owner-qa.sql"
            seed_path.write_text(seed_sql(now, reject_utr, verify_utr, offer_owner_hash, late_utr), encoding="utf-8")

            # Apply only local migrations. No --remote argument is constructed anywhere.
            command(
                WRANGLER
                + ["d1", "migrations", "apply", DATABASE, "--local", "--persist-to",
                   str(persist), "--config", "wrangler.toml"]
            )
            d1_command(persist, "--file", str(seed_path))
            require(
                d1_scalar(persist, "SELECT COUNT(*) AS value FROM payment_orders") == "3",
                "three synthetic pending payment orders seeded in disposable local D1",
                checks,
            )

            DEV_VARS.write_text(
                f"ADMIN_VERIFICATION_TOKEN={admin_token}\nRATE_LIMIT_SALT={rate_salt}\n"
                "UPI_VPA=merchant@example\nUPI_PAYEE_NAME=MDS Local QA\nPAYMENTS_ENABLED=true\n",
                encoding="utf-8",
            )
            dev_vars_created = True
            if os.name != "nt":
                DEV_VARS.chmod(0o600)

            log_path = Path(temporary) / "wrangler-dev.log"
            log_handle = log_path.open("w", encoding="utf-8")
            process = subprocess.Popen(
                WRANGLER
                + ["dev", "--local", "--persist-to", str(persist), "--config", "wrangler.toml",
                   "--ip", "127.0.0.1", "--port", str(port), "--log-level", "error"],
                cwd=WORKER,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                text=True,
            )
            health = wait_for_worker(process, base_url, log_path)
            require(health.get("status") == "ok", "local Worker health endpoint is ready", checks)
            require(
                health.get("assets") is True and health.get("db") is True,
                "local ASSETS and disposable D1 bindings are available",
                checks,
            )

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                context = browser.new_context(viewport={"width": 1280, "height": 900})
                page = context.new_page()
                page_errors: list[str] = []
                console_errors: list[str] = []
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                page.on(
                    "console",
                    lambda message: console_errors.append(message.text)
                    if message.type == "error" else None,
                )

                response = page.goto(base_url + "/owner", wait_until="networkidle", timeout=20000)
                require(response is not None and response.status == 200, "local GET /owner returns HTTP 200", checks)
                owner_page_source = page.content().lower()
                require(
                    "it does not refund money" in owner_page_source
                    and "separately outside the app" in owner_page_source
                    and "bank/upi transfer" in owner_page_source,
                    "local /owner HTML includes the active inline script's manual-refund distinction",
                    checks,
                )
                require(page.locator("#loginForm").count() == 1, "owner login form rendered", checks)
                require(page.locator("#dashboard").is_hidden(), "payment dashboard is hidden before login", checks)

                page.locator("#token").fill(admin_token)
                page.locator("#loginButton").click()
                expect(page.locator("#dashboard")).to_be_visible(timeout=10000)
                expect(page.locator("#list article")).to_have_count(3, timeout=10000)
                require(
                    page.locator("#list").inner_text().count("MDS-") >= 3,
                    "authenticated owner session loads all pending payment records",
                    checks,
                )
                session_token = page.evaluate("sessionStorage.getItem('mds_owner_session_token')")
                require(
                    isinstance(session_token, str) and len(session_token) == 64,
                    "login stores a short-lived session token in this browser tab",
                    checks,
                )
                stored_admin = page.evaluate("sessionStorage.getItem('mds_owner_admin_token')")
                require(stored_admin is None, "raw admin token is not stored in sessionStorage", checks)

                reject_card = page.locator("#list article").filter(has_text=reject_ref)
                expect(reject_card).to_have_count(1)
                # Handle the synchronous JavaScript prompt before clicking; otherwise the
                # modal dialog blocks the click promise and causes a 30-second test timeout.
                page.once("dialog", lambda dialog: dialog.accept("Synthetic QA rejection: UTR did not match"))
                reject_card.get_by_role("button", name="Reject").click()
                expect(page.locator("#list article").filter(has_text=reject_ref)).to_have_count(0, timeout=10000)
                expect(page.locator("#list article")).to_have_count(2, timeout=10000)
                require(True, "owner Reject action updates the pending row and refreshes the list", checks)

                # Keep the Pending filter active while verifying: the action is
                # available only on pending rows, and a successful transition makes
                # that row disappear from this filter after the automatic reload.
                verify_card = page.locator("#list article").filter(has_text=verify_ref)
                expect(verify_card).to_have_count(1, timeout=10000)
                page.once("dialog", lambda dialog: dialog.accept())
                verify_card.get_by_role("button", name="Verify bank credit").click()
                expect(page.locator("#list article").filter(has_text=verify_ref)).to_have_count(0, timeout=10000)
                expect(page.locator("#status")).to_contain_text("1 record(s) loaded.", timeout=10000)
                require(True, "owner Verify bank credit action transitions the pending UTR and refreshes the Pending filter", checks)

                late_card = page.locator("#list article").filter(has_text=LATE_ORDER_REF)
                expect(late_card).to_have_count(1, timeout=10000)
                expect(late_card).to_contain_text("EXPIRED, UTR submitted")
                late_prompts: list[str] = []

                def accept_late_dialog(dialog) -> None:
                    late_prompts.append(dialog.message)
                    dialog.accept()

                page.once("dialog", accept_late_dialog)
                late_card.get_by_role("button", name="Approve late payment").click()
                expect(page.locator("#list article").filter(has_text=LATE_ORDER_REF)).to_have_count(0, timeout=10000)
                expect(page.locator("#status")).to_contain_text("0 record(s) loaded.", timeout=10000)
                require(
                    len(late_prompts) == 1 and "independently checked the exact credit" in late_prompts[0],
                    "owner Approve late payment clearly asks for independent bank-credit verification",
                    checks,
                )

                # Only after verification should the Verified filter contain this
                # payment and expose the Reverse / revoke action.
                page.locator('#filters button[data-filter="verified"]').click()
                expect(page.locator("#status")).to_contain_text("2 record(s) loaded.", timeout=10000)
                verified_card = page.locator("#list article").filter(has_text=verify_ref)
                expect(verified_card).to_have_count(1, timeout=10000)
                reversal_dialog_messages: list[str] = []

                def accept_reversal_dialog(dialog) -> None:
                    reversal_dialog_messages.append(dialog.message)
                    dialog.accept("Synthetic QA reversal reference LOCAL-ONLY-1")

                page.once("dialog", accept_reversal_dialog)
                verified_card.get_by_role("button", name="Reverse / revoke").click()
                require(
                    len(reversal_dialog_messages) == 1
                    and "does not refund money" in reversal_dialog_messages[0].lower()
                    and "separately outside the app" in reversal_dialog_messages[0].lower()
                    and "bank/upi transfer" in reversal_dialog_messages[0].lower(),
                    "owner Reverse / revoke confirmation clearly separates entitlement revocation from manual money refund; observed prompt: " + repr(reversal_dialog_messages),
                    checks,
                )
                expect(page.locator("#list article").filter(has_text=verify_ref)).to_have_count(0, timeout=10000)
                expect(page.locator("#status")).to_contain_text("1 record(s) loaded.", timeout=10000)
                require(True, "owner Reverse / revoke action transitions the verified payment and refreshes the Verified filter", checks)

                page.locator('#filters button[data-filter="rejected"]').click()
                expect(page.locator("#list article").filter(has_text=reject_ref)).to_have_count(1, timeout=10000)
                require(True, "Rejected filter returns the rejected synthetic payment", checks)

                page.locator('#filters button[data-filter="reversed"]').click()
                expect(page.locator("#list article").filter(has_text=verify_ref)).to_have_count(1, timeout=10000)
                require(True, "Reversed filter returns the reversed synthetic payment", checks)

                page.locator('#filters button[data-filter="all"]').click()
                expect(page.locator("#list article")).to_have_count(3, timeout=10000)
                require(True, "All filter returns all final payment records", checks)
                page.screenshot(path=str(SCREENSHOT_PATH), full_page=True)

                page.locator("#logout").click()
                expect(page.locator("#login")).to_be_visible(timeout=10000)
                expect(page.locator("#dashboard")).to_be_hidden(timeout=10000)
                require(True, "owner logout returns the browser to the authentication screen", checks)

                revoked = page.request.get(
                    base_url + "/api/admin/payments?status=all",
                    headers={"Authorization": "Bearer " + session_token},
                    timeout=10000,
                )
                require(revoked.status == 403, "logged-out session token is rejected with HTTP 403", checks)
                require(
                    "no-store" in str(revoked.headers.get("cache-control", "")).lower(),
                    "revoked-session payment response is not cached",
                    checks,
                )

                report["page_errors"] = page_errors
                report["console_errors"] = console_errors
                require(not page_errors, "local owner-console browser has no uncaught exceptions", checks)
                require(not console_errors, "local owner-console browser has no console errors", checks)
                browser.close()

            # Exercise both fixed-price checkout plans through the real local Worker and
            # disposable D1. This uses a fake VPA and never initiates or verifies a payment.
            checkout_results: dict[str, dict] = {}
            for plan_code in ("pro_monthly", "pro_yearly"):
                checkout_status, checkout = local_json_post(
                    base_url,
                    f"/api/offers/{OFFER_SLUG}/payments",
                    {"plan_code": plan_code},
                    {"X-Offer-Edit-Token": offer_owner_token},
                )
                require(
                    checkout_status == 201,
                    f"{plan_code} local checkout returns HTTP 201",
                    checks,
                )
                checkout_results[plan_code] = checkout

            monthly = checkout_results["pro_monthly"]
            annual = checkout_results["pro_yearly"]
            require(
                monthly["payment_ref"] != annual["payment_ref"]
                and all(
                    __import__("re").fullmatch(r"MDS-[A-F0-9]{24}", item["payment_ref"])
                    for item in (monthly, annual)
                ),
                "monthly and annual orders receive distinct cryptographic payment references",
                checks,
            )

            for plan_code, item, base_amount, amount, amount_text, days in (
                ("pro_monthly", monthly, 9900, 9901, "99.01", 30),
                ("pro_yearly", annual, 49900, 49901, "499.01", 365),
            ):
                require(
                    item["amount_paise"] == amount
                    and item["base_amount_paise"] == base_amount
                    and item["paise_suffix"] == 1
                    and item["currency"] == "INR"
                    and item["status"] == "pending"
                    and item["validity_days"] == days
                    and item["upi_vpa"] == "merchant@example"
                    and item["payee_name"] == "MDS Local QA",
                    f"{plan_code} order has exact INR amount, unique paise suffix, payee name, validity and pending state",
                    checks,
                )
                uri = item["upi_uri"]
                params = parse_qs(urlparse(uri).query)
                require(
                    uri.startswith("upi://pay?")
                    and "+" not in uri
                    and params.get("pa") == ["merchant@example"]
                    and params.get("pn") == ["MDS Local QA"]
                    and params.get("am") == [amount_text]
                    and params.get("cu") == ["INR"]
                    and params.get("tr") == [item["payment_ref"]],
                    f"{plan_code} UPI intent contains exact VPA, payee name, amount, INR and payment reference",
                    checks,
                )
                qr_request = urllib.request.Request(
                    base_url + f"/api/payments/{item['payment_ref']}/qr.svg",
                    headers={"User-Agent": "MDS-local-payment-plan-e2e/1.0"},
                )
                with urllib.request.urlopen(qr_request, timeout=10) as qr_response:
                    qr_svg = qr_response.read().decode("utf-8")
                    require(
                        qr_response.status == 200
                        and "image/svg+xml" in qr_response.headers.get("content-type", "").lower()
                        and "no-store" in qr_response.headers.get("cache-control", "").lower()
                        and "<svg" in qr_svg,
                        f"{plan_code} payment QR returns a no-store SVG locally",
                        checks,
                    )

            checkout_refs = [monthly["payment_ref"], annual["payment_ref"]]
            report["checkout_plan_refs"] = {
                "pro_monthly": monthly["payment_ref"],
                "pro_yearly": annual["payment_ref"],
            }
            refs_sql = ",".join("'" + value + "'" for value in checkout_refs)
            d1_checkout_rows = d1_rows(
                persist,
                "SELECT payment_ref,plan_code,amount_paise,currency,status,validity_days,utr,verified_at "
                f"FROM payment_orders WHERE payment_ref IN ({refs_sql}) ORDER BY amount_paise",
            )
            require(
                len(d1_checkout_rows) == 2
                and [
                    (row["plan_code"], int(row["amount_paise"]), row["currency"], row["status"], int(row["validity_days"]))
                    for row in d1_checkout_rows
                ] == [
                    ("pro_monthly", 9901, "INR", "pending", 30),
                    ("pro_yearly", 49901, "INR", "pending", 365),
                ]
                and all(row["utr"] is None and row["verified_at"] is None for row in d1_checkout_rows),
                "local D1 independently stores monthly and annual orders with unique paise suffix as pending and unverified",
                checks,
            )
            require(
                d1_scalar(
                    persist,
                    "SELECT COUNT(*) AS value FROM payment_entitlements "
                    f"WHERE payment_order_id IN (SELECT id FROM payment_orders WHERE payment_ref IN ({refs_sql}))",
                ) == "0",
                "monthly and annual checkout creation does not grant entitlements",
                checks,
            )
            require(
                d1_scalar(
                    persist,
                    "SELECT COUNT(*) AS value FROM payment_events e JOIN payment_orders p "
                    f"ON p.id=e.payment_order_id WHERE p.payment_ref IN ({refs_sql}) AND e.event_type='created'",
                ) == "2",
                "each local checkout writes exactly one created payment event",
                checks,
            )
            require(
                d1_scalar(
                    persist,
                    "SELECT COUNT(*) AS value FROM audit_events "
                    f"WHERE entity_type='payment_order' AND entity_id IN ({refs_sql}) AND action='payment.created'",
                ) == "2",
                "each local checkout writes one payment.created audit event",
                checks,
            )

            # Verify final D1 state independently from what the browser displayed.
            require(
                d1_scalar(persist, f"SELECT status AS value FROM payment_orders WHERE payment_ref='{reject_ref}'")
                == "rejected",
                "local D1 records the rejected payment state",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT status AS value FROM payment_orders WHERE payment_ref='{verify_ref}'") == "reversed",
                "local D1 records the reversed payment state",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT status AS value FROM payment_orders WHERE payment_ref='{LATE_ORDER_REF}'") == "verified"
                and d1_scalar(persist, f"SELECT COUNT(*) AS value FROM payment_orders WHERE payment_ref='{LATE_ORDER_REF}' AND late_approved_at IS NOT NULL") == "1",
                "local D1 records explicit late approval with a late_approved_at timestamp",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT COUNT(*) AS value FROM audit_events WHERE entity_type='payment_order' AND entity_id='{LATE_ORDER_REF}' AND action='payment.late_approved'") == "1",
                "late approval writes payment.late_approved audit evidence",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT COUNT(*) AS value FROM payment_entitlements WHERE payment_order_id='{REJECT_ORDER_ID}'")
                == "0",
                "rejected payment never creates an entitlement",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT status AS value FROM payment_entitlements WHERE payment_order_id='{VERIFY_ORDER_ID}'")
                == "revoked",
                "verified entitlement is revoked after owner reversal",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT COUNT(*) AS value FROM payment_events WHERE payment_order_id='{REJECT_ORDER_ID}' AND event_type='rejected'")
                == "1",
                "rejected payment event is recorded exactly once",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT COUNT(*) AS value FROM payment_events WHERE payment_order_id='{VERIFY_ORDER_ID}' AND event_type IN ('verified','reversed')")
                == "2",
                "verified and reversed payment events are recorded",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT COUNT(*) AS value FROM audit_events WHERE entity_type='payment_order' AND entity_id IN ('{reject_ref}','{verify_ref}') AND action IN ('payment.rejected','payment.verified','payment.reversed')")
                == "3",
                "owner reject/verify/reverse audit events are recorded",
                checks,
            )
            require(
                d1_scalar(persist, "SELECT COUNT(*) AS value FROM admin_sessions WHERE revoked_at IS NULL") == "0",
                "owner logout revokes the local admin session",
                checks,
            )
            require(
                d1_scalar(persist, f"SELECT COUNT(*) AS value FROM admin_sessions WHERE session_hash='{session_token}'") == "0",
                "D1 stores a session hash rather than the raw session token",
                checks,
            )

        report["status"] = "PASS"
        print("OWNER CONSOLE LOCAL AUTHENTICATED E2E: PASS", flush=True)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {str(error)[:700]}"
        print(f"FAIL local owner-console E2E: {report['error']}", flush=True)
        raise
    finally:
        stop_process(process)
        if log_handle is not None:
            log_handle.close()
        if dev_vars_created:
            DEV_VARS.unlink(missing_ok=True)
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "status": report["status"],
        "scope": report["scope"],
        "checks": len(checks),
        "payment_refs": report["payment_refs"],
        "checkout_plan_refs": report["checkout_plan_refs"],
        "error": report.get("error"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
