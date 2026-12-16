#!/usr/bin/env python3
"""Production-candidate smoke: exact SHA, offer CRUD + poster/QR, owner 403,
payments 503 while disabled, unknown slug 404, zero console errors, payment UI hidden.

Uses CANDIDATE_BASE_URL and EXPECTED_SHA. When Cloudflare D1 credentials are
present, also performs exact-ID synthetic cleanup and verifies zero residue.
"""
from __future__ import annotations
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = os.environ["CANDIDATE_BASE_URL"].rstrip("/")
EXPECTED_SHA = os.environ["EXPECTED_SHA"]
ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")
D1_ID = os.environ.get("PROD_D1_DATABASE_ID", "")
ARTIFACTS = Path("artifacts")
ARTIFACTS.mkdir(exist_ok=True)
RESULTS: list[dict] = []


def log(ok: bool, name: str, detail: str = "") -> None:
    RESULTS.append({"test": name, "pass": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (" " + detail if detail else ""), flush=True)
    if not ok:
        raise AssertionError(name + " " + detail)


TRANSIENT = {520, 522, 523, 524, 525, 502}


def request(method: str, path: str, body=None, headers: dict | None = None, expected: int | tuple | None = None):
    url = path if path.startswith("http") else BASE + path
    data = None if body is None else json.dumps(body).encode("utf-8")
    last = None
    for attempt in range(8):
        req = urllib.request.Request(url, data=data, method=method, headers={
            "User-Agent": "MDS-full-candidate-smoke/1.0",
            "Origin": BASE,
            "Accept": "application/json,text/html,*/*",
            **(headers or {}),
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                status, hdrs, payload = response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            status, hdrs, payload = error.code, error.headers, error.read()
        last = (status, hdrs, payload)
        allowed = None if expected is None else (expected if isinstance(expected, tuple) else (expected,))
        if expected is not None and status in allowed:
            return last
        if status in TRANSIENT and method == "GET" and attempt < 7:
            print(f"transient HTTP {status} on {method} {url}; retrying", flush=True)
            time.sleep(4)
            continue
        break
    if expected is not None:
        allowed = expected if isinstance(expected, tuple) else (expected,)
        status, hdrs, payload = last
        raise AssertionError(f"{method} {url}: expected {allowed}, got {status}: {payload[:300]!r}")
    return last


def d1_query(sql: str, params: list | None = None):
    if not (ACCOUNT_ID and TOKEN and D1_ID):
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/d1/database/{D1_ID}/query"
    req = urllib.request.Request(
        url,
        data=json.dumps({"sql": sql, "params": params or []}).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=40) as response:
        payload = json.loads(response.read())
    if payload.get("success") is not True:
        raise RuntimeError("D1 query failed.")
    result = payload.get("result") or []
    return (result[0].get("results") or []) if result else []


def main() -> int:
    # 1. Exact deployed SHA health.
    last_error = None
    for attempt in range(12):
        try:
            _, _, body = request("GET", "/api/health")
            health = json.loads(body)
            if health.get("commit_sha") == EXPECTED_SHA and health.get("status") == "ok":
                log(health.get("assets") is True and health.get("db") is True and health.get("analytics") is True,
                    "health: exact SHA and bindings", EXPECTED_SHA)
                log(health.get("payments_enabled") is False, "health: payments_enabled is false")
                break
            last_error = f"SHA mismatch {health.get('commit_sha')!r} != {EXPECTED_SHA!r}"
        except Exception as error:
            last_error = str(error)
        time.sleep(5)
    else:
        raise AssertionError("health exact SHA failed: " + (last_error or "unknown"))

    # 2. Owner endpoint rejects missing session.
    status, _, _ = request("GET", "/api/admin/payments?status=pending")
    log(status == 403, "owner endpoint returns 403 without a session", str(status))
    status, _, owner_body = request("GET", "/owner")
    log(status == 200 and b"Owner Console" in owner_body, "owner console route responds", str(status))

    # 3. Unknown slug returns 404.
    status, _, _ = request("GET", "/o/" + "0" * 32)
    log(status == 404, "unknown offer slug returns 404", str(status))

    # 4. Synthetic offer CRUD + poster/QR.
    owner_token = secrets.token_hex(32)
    phone = "9" + str(secrets.randbelow(10**9)).zfill(9)
    expiry = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    slug = None
    offer_id = business_id = None
    try:
        payload = {
            "owner_token": owner_token,
            "business": {"name": "चाचणी उत्पादन दुकान", "owner": "चाचणी", "phone": phone,
                         "address": "पुणे", "hours": "सकाळी १० ते रात्री ८"},
            "offer": {"headline": "उत्पादन चाचणी ऑफर", "description": "कृत्रिम चाचणी ऑफर",
                      "price": "₹९९", "discount": "१०%", "validity": "१० दिवस",
                      "expires_at": expiry, "template_id": "retail-new-stock"},
        }
        status, _, body = request("POST", "/api/offers", payload,
                                  {"Content-Type": "application/json", "Idempotency-Key": secrets.token_hex(16)},
                                  expected=201)
        created = json.loads(body)
        slug = created["slug"]
        log(bool(slug) and len(slug) == 32, "create synthetic offer", slug)

        rows = d1_query("SELECT o.id AS offer_id, o.business_id AS business_id FROM offers o WHERE o.slug=?", [slug])
        if rows:
            offer_id = rows[0]["offer_id"]
            business_id = rows[0]["business_id"]

        status, _, page = request("GET", "/o/" + slug, expected=200)
        log("चाचणी उत्पादन दुकान".encode() in page, "public offer page renders")
        status, hdrs, poster = request("GET", f"/o/{slug}/poster.svg", expected=200)
        log(poster.lstrip().startswith(b"<svg") and "image/svg" in hdrs.get("Content-Type", ""), "offer poster SVG renders")
        status, hdrs, qr = request("GET", f"/o/{slug}/qr.svg", expected=200)
        log(qr.lstrip().startswith(b"<svg") and "image/svg" in hdrs.get("Content-Type", ""), "offer QR SVG renders")

        updated = dict(payload)
        updated.pop("owner_token", None)
        updated["offer"] = dict(payload["offer"], headline="अपडेट केलेली चाचणी ऑफर")
        request("PUT", "/api/offers/" + slug, updated,
                {"Content-Type": "application/json", "X-Offer-Edit-Token": owner_token}, expected=200)
        _, _, page = request("GET", "/o/" + slug, expected=200)
        log("अपडेट केलेली चाचणी ऑफर".encode() in page, "update offer reflected on public page")

        status, _, body = request("POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_monthly"},
                                  {"Content-Type": "application/json", "X-Offer-Edit-Token": owner_token})
        error_text = json.loads(body).get("error", "") if body else ""
        has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in error_text)
        log(status == 503 and has_devanagari, "payment order returns 503 with Marathi message",
            f"status={status} error={error_text}")

        # 5. Browser checks: zero console errors, payment UI hidden, offers panel visible.
        from playwright.sync_api import sync_playwright
        console_errors: list[str] = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 844})
            current_errors: list[str] = []
            page.on("console", lambda m: current_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: current_errors.append(str(e)))

            def navigate(path: str):
                response = None
                for attempt in range(6):
                    current_errors.clear()
                    try:
                        response = page.goto(BASE + path, wait_until="domcontentloaded", timeout=30000)
                    except Exception as error:
                        response = None
                        current_errors.append(str(error))
                    if response is not None and response.status == 200:
                        try:
                            page.wait_for_load_state("load", timeout=15000)
                        except Exception:
                            pass
                        page.wait_for_timeout(1200)
                        return response
                    if attempt < 5:
                        print(f"retrying browser navigation {path} after failure", flush=True)
                        time.sleep(4)
                return response

            for path in ["/", "/studio.html", "/o/" + slug, "/privacy.html"]:
                response = navigate(path)
                console_errors.extend(current_errors)
                log(response is not None and response.status == 200, "browser page loads " + path,
                    str(response.status if response else None))

            navigate("/studio.html")
            console_errors.extend(current_errors)
            current_errors.clear()
            business = page.locator('[data-goto="business"]').first
            business.click()
            page.wait_for_timeout(1800)
            payment_panel = page.locator(".offer-payments").first
            log(payment_panel.is_hidden(), "payment UI is hidden while PAYMENTS_ENABLED=false")
            log(page.locator("#offerPublishPanel").is_visible(), "offer publish panel is visible")
            console_errors.extend(current_errors)
            log(not console_errors, "zero browser console errors", json.dumps(console_errors[:5], ensure_ascii=False))
            browser.close()
    finally:
        # 6. Delete + exact-ID cleanup + zero residue.
        if slug:
            status, _, body = request("POST", f"/api/offers/{slug}/delete", {},
                                      {"Content-Type": "application/json", "X-Offer-Edit-Token": owner_token})
            log(status == 200 and json.loads(body).get("state") == "deleted", "delete synthetic offer", str(status))
            status, _, _ = request("GET", "/o/" + slug)
            log(status == 404, "deleted offer public page returns 404", str(status))
        if offer_id and d1_query is not None and ACCOUNT_ID and TOKEN and D1_ID:
            d1_query("DELETE FROM audit_events WHERE entity_id=?", [offer_id])
            d1_query("DELETE FROM idempotency_keys WHERE resource_id=?", [offer_id])
            residue = {}
            for table, column, value in [
                ("offers", "id", offer_id),
                ("offer_assets", "offer_id", offer_id),
                ("businesses", "id", business_id),
                ("audit_events", "entity_id", offer_id),
                ("idempotency_keys", "resource_id", offer_id),
                ("payment_orders", "offer_id", offer_id),
            ]:
                rows = d1_query(f"SELECT COUNT(*) AS c FROM {table} WHERE {column}=?", [value])
                residue[f"{table}.{column}"] = int(rows[0]["c"]) if rows else 0
            log(all(v == 0 for v in residue.values()), "exact-ID cleanup leaves zero residue", json.dumps(residue))
        elif offer_id:
            print("NOTE: D1 credentials absent; skipped server-side residue query (local run only).")

    (ARTIFACTS / "full-candidate-smoke.json").write_text(
        json.dumps({"candidate": BASE, "sha": EXPECTED_SHA, "results": RESULTS}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print("FULL CANDIDATE SMOKE PASSED:", BASE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
