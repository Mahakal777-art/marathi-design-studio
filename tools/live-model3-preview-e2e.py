#!/usr/bin/env python3
"""Synthetic-only Model 3 preview E2E for offer CRUD, queue analytics and pending UPI."""
from __future__ import annotations
import argparse, json, os, re, secrets, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_ID = os.environ.get("MDS_D1_DATABASE_ID", "ad838324-4b62-46b8-af81-d500471cd72a")
BASE = os.environ.get("LIVE_BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev").rstrip("/")
ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")
EXPECTED_SHA = os.environ.get("BUILD_SHA", "")
STATE_PATH = Path("artifacts/model3-preview-e2e-state.json")
STATE: dict = {}
OWNER_TOKEN = secrets.token_hex(32)

def save_state() -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(STATE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(STATE_PATH)

def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print("PASS", message, flush=True)

def http(method: str, path: str, body=None, headers=None):
    supplied = {"User-Agent": "MDS-synthetic-preview-e2e/1.0"}
    supplied.update(headers or {})
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    if body is not None:
        supplied.setdefault("Content-Type", "application/json")
        supplied.setdefault("Origin", BASE)
    request = urllib.request.Request(BASE + path, data=data, method=method, headers=supplied)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()

def api_json(method: str, path: str, body=None, headers=None):
    status, response_headers, raw = http(method, path, body, headers)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        payload = {}
    return status, response_headers, payload, raw

def d1(sql: str, params=()):
    if not re.fullmatch(r"[a-f0-9]{32}", ACCOUNT_ID) or not API_TOKEN:
        raise RuntimeError("Cloudflare D1 read access is not configured for the synthetic E2E job.")
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/d1/database/{DB_ID}/query"
    body = json.dumps({"sql": sql, "params": [str(value) for value in params]}).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "MDS-synthetic-preview-e2e/1.0",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            envelope = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"D1 read failed with HTTP {error.code}.") from None
    if envelope.get("success") is not True:
        raise RuntimeError("D1 read query failed; protected workflow logs contain the provider response.")
    results = envelope.get("result") or []
    return results[0].get("results", []) if results else []

def d1_one(sql: str, params=()):
    found = d1(sql, params)
    return found[0] if found else None

def owner_headers():
    return {"Origin": BASE, "Content-Type": "application/json", "X-Offer-Edit-Token": OWNER_TOKEN}

def main() -> None:
    global STATE_PATH, STATE
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default=str(STATE_PATH))
    args = parser.parse_args()
    STATE_PATH = Path(args.state)

    require(bool(re.fullmatch(r"[0-9a-f]{40}", EXPECTED_SHA)), "expected feature build SHA is present")
    status, _, health, _ = api_json("GET", "/api/health")
    require(status == 200 and health.get("status") == "ok", "preview Worker health is HTTP 200")
    require(health.get("commit_sha") == EXPECTED_SHA, "preview Worker serves this exact feature SHA")
    require(health.get("assets") is True and health.get("db") is True and health.get("analytics") is True,
            "ASSETS, D1 and analytics bindings are available")

    marker = secrets.token_hex(6)
    phone = str(6_000_000_000 + secrets.randbelow(4_000_000_000))
    business_name = f"MDS QA E2E {marker}"
    idempotency_key = secrets.token_hex(16)
    expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(timespec="seconds").replace("+00:00", "Z")
    payload = {
        "business": {
            "name": business_name,
            "owner": "Automated synthetic QA",
            "phone": phone,
            "address": "Synthetic QA record; not a real merchant",
            "hours": "10:00-20:00",
        },
        "offer": {
            "headline": f"Synthetic QA offer {marker}",
            "description": "Automated preview E2E. Not a customer offer.",
            "price": "₹99",
            "discount": "QA ONLY",
            "validity": "7 days",
            "template_id": "retail-new-stock",
            "expires_at": expires,
        },
    }
    STATE = {
        "schema_version": 1,
        "run_marker": marker,
        "business_name": business_name,
        "phone_e164": "+91" + phone,
        "idempotency_key": idempotency_key,
        "slug": None,
        "business_id": None,
        "offer_id": None,
        "payment_refs": [],
        "utr": None,
        "cleanup_allowed": False,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "result": "RUNNING",
    }
    save_state()

    collision = d1_one("SELECT COUNT(*) AS count FROM businesses WHERE name=? OR phone_e164=?",
                       (business_name, STATE["phone_e164"]))
    require(int(collision["count"]) == 0, "unique synthetic merchant marker does not collide with preview data")
    prior_key = d1_one("SELECT COUNT(*) AS count FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
                       (idempotency_key,))
    require(int(prior_key["count"]) == 0, "synthetic idempotency key has no prior record")
    # Enable exact-marker cleanup only after both preflight collision checks pass.
    STATE["cleanup_allowed"] = True
    save_state()

    status, _, created, _ = api_json(
        "POST", "/api/offers", {"owner_token": OWNER_TOKEN, **payload},
        {"Idempotency-Key": idempotency_key},
    )
    require(status == 201 and bool(created.get("slug")), f"synthetic offer create returns HTTP 201 (got {status})")
    slug = created["slug"]
    require(bool(re.fullmatch(r"[a-f0-9]{32}", slug)), "published offer has a 32-character hex slug")
    STATE["slug"] = slug
    save_state()

    status, _, replay, _ = api_json(
        "POST", "/api/offers", {"owner_token": OWNER_TOKEN, **payload},
        {"Idempotency-Key": idempotency_key},
    )
    require(status == 200 and replay.get("slug") == slug, "identical create retry returns cached original offer")

    business = d1_one("SELECT id,name,phone_e164 FROM businesses WHERE name=? AND phone_e164=?",
                      (business_name, STATE["phone_e164"]))
    offer = d1_one("SELECT id,business_id,slug,state FROM offers WHERE slug=?", (slug,))
    idem = d1_one("SELECT resource_id,request_fingerprint_hash FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
                  (idempotency_key,))
    require(bool(business and offer and idem), "synthetic business, offer and idempotency rows exist in D1")
    require(offer["business_id"] == business["id"] and idem["resource_id"] == offer["id"],
            "offer/idempotency rows resolve to the exact synthetic business")
    require(bool(idem["request_fingerprint_hash"]), "offer create idempotency row stores the request fingerprint")
    STATE["business_id"] = business["id"]
    STATE["offer_id"] = offer["id"]
    save_state()

    status, _, body = http("GET", f"/o/{slug}")
    require(status == 200 and f"Synthetic QA offer {marker}".encode("utf-8") in body,
            "public offer page displays the new synthetic offer")
    for suffix, label in (("/poster.svg", "public poster SVG"), ("/qr.svg", "public offer QR SVG")):
        status, response_headers, raw = http("GET", f"/o/{slug}{suffix}")
        require(status == 200 and "image/svg+xml" in response_headers.get("Content-Type", "").lower()
                and b"<svg" in raw[:500], f"{label} route returns valid SVG")

    edited = json.loads(json.dumps(payload))
    edited["offer"]["headline"] = f"Synthetic QA edited {marker}"
    status, _, result, _ = api_json("PUT", f"/api/offers/{slug}", edited, owner_headers())
    require(status == 200 and result.get("state") == "published", "owner edit-token update returns HTTP 200")
    status, _, body = http("GET", f"/o/{slug}")
    require(status == 200 and f"Synthetic QA edited {marker}".encode("utf-8") in body,
            "public offer page shows the changed headline")

    event_count = int(d1_one(
        "SELECT COUNT(*) AS count FROM offer_events WHERE offer_id=? AND event_type='page_view'",
        (STATE["offer_id"],),
    )["count"])
    metric_count = int(d1_one(
        "SELECT COALESCE(SUM(page_views),0) AS count FROM daily_offer_metrics WHERE offer_id=?",
        (STATE["offer_id"],),
    )["count"])
    require(event_count == 0 and metric_count == 0, "new synthetic offer has no prior page-view analytics")
    status, _, accepted, _ = api_json(
        "POST", f"/api/offers/{slug}/events", {"event_type": "page_view"},
        {"Origin": BASE, "Content-Type": "application/json"},
    )
    require(status == 202 and accepted.get("accepted") is True, "application analytics producer accepts page_view with HTTP 202")

    deadline = time.monotonic() + 45
    event_count = metric_count = 0
    while time.monotonic() < deadline:
        event_count = int(d1_one(
            "SELECT COUNT(*) AS count FROM offer_events WHERE offer_id=? AND event_type='page_view'",
            (STATE["offer_id"],),
        )["count"])
        metric_count = int(d1_one(
            "SELECT COALESCE(SUM(page_views),0) AS count FROM daily_offer_metrics WHERE offer_id=?",
            (STATE["offer_id"],),
        )["count"])
        if event_count == 1 and metric_count == 1:
            break
        time.sleep(1)
    require(event_count == 1 and metric_count == 1,
            f"valid-offer analytics event reached D1 once (events={event_count}, page_views={metric_count})")

    status, _, payment, _ = api_json(
        "POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_monthly"}, owner_headers()
    )
    require(status == 201, f"synthetic UPI order create returns HTTP 201 (got {status})")
    ref1 = payment.get("payment_ref", "")
    require(bool(re.fullmatch(r"MDS-[A-F0-9]{24}", ref1)), "UPI payment reference has the expected format")
    STATE["payment_refs"].append(ref1)
    save_state()
    require(payment.get("status") == "pending" and payment.get("amount_paise") == 9900
            and payment.get("currency") == "INR", "new Pro monthly order is ₹99 INR and pending")
    require(bool(payment.get("upi_vpa")) and payment.get("upi_uri", "").startswith("upi://pay?"),
            "UPI intent contains a configured receiver and valid URI")
    query = urllib.parse.parse_qs(urllib.parse.urlparse(payment["upi_uri"]).query)
    require(query.get("tr", [None])[0] == ref1 and query.get("am", [None])[0] == "99.00"
            and query.get("cu", [None])[0] == "INR", "UPI intent reference, amount and currency match its order")
    require("+" not in payment["upi_uri"], "UPI intent uses percent-encoding rather than plus signs")

    status, qr_headers, qr_body = http("GET", f"/api/payments/{ref1}/qr.svg")
    require(status == 200 and "image/svg+xml" in qr_headers.get("Content-Type", "").lower()
            and b"<svg" in qr_body[:500], "payment QR endpoint returns valid SVG")
    require("no-store" in qr_headers.get("Cache-Control", "").lower(), "payment QR response is no-store")

    utr = "QA" + secrets.token_hex(8).upper()
    STATE["utr"] = utr
    save_state()
    status, _, utr_result, _ = api_json("POST", f"/api/payments/{ref1}/utr", {"utr": utr})
    require(status == 202 and utr_result.get("status") == "pending", "synthetic UTR is accepted without confirming payment")
    status, _, _, _ = api_json("POST", f"/api/payments/{ref1}/utr", {"utr": utr})
    require(status == 409, "the same UTR cannot be submitted twice on one order")

    status, _, second, _ = api_json(
        "POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_monthly"}, owner_headers()
    )
    require(status == 201, "second synthetic order is created for UTR uniqueness testing")
    ref2 = second.get("payment_ref", "")
    require(bool(re.fullmatch(r"MDS-[A-F0-9]{24}", ref2)), "second payment reference is valid")
    STATE["payment_refs"].append(ref2)
    save_state()
    status, _, _, _ = api_json("POST", f"/api/payments/{ref2}/utr", {"utr": utr})
    require(status == 409, "a synthetic UTR already bound to another order is rejected")

    orders = d1(
        "SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,utr,utr_normalized,verified_at,verified_by,reversed_at FROM payment_orders WHERE business_id=? ORDER BY created_at",
        (STATE["business_id"],),
    )
    require(len(orders) == 2, "exactly two synthetic payment orders exist")
    require(all(row["status"] == "pending" and row["amount_paise"] == 9900
                and row["plan_code"] == "pro_monthly" and row["currency"] == "INR"
                and row["verified_at"] is None and row["reversed_at"] is None
                and row["verified_by"] is None for row in orders),
            "all synthetic payment orders remain pending and unverified")
    entitlement_count = int(d1_one(
        "SELECT COUNT(*) AS count FROM payment_entitlements WHERE payment_order_id IN (?,?)",
        (orders[0]["id"], orders[1]["id"]),
    )["count"])
    require(entitlement_count == 0, "no entitlement was granted by a customer-submitted UTR")

    status, _, disabled, _ = api_json("POST", f"/api/offers/{slug}/disable", {}, owner_headers())
    require(status == 200 and disabled.get("state") == "disabled", "owner can disable the synthetic offer")
    status, response_headers, unavailable = http("GET", f"/o/{slug}")
    require(status == 200 and "ही ऑफर सध्या उपलब्ध नाही".encode("utf-8") in unavailable
            and "noindex, nofollow" in response_headers.get("X-Robots-Tag", "").lower(),
            "disabled offer displays unavailable content and noindex")
    status, _, deleted, _ = api_json("POST", f"/api/offers/{slug}/delete", {}, owner_headers())
    require(status == 200 and deleted.get("state") == "deleted", "owner can delete the synthetic offer")
    status, _, _, _ = api_json("GET", f"/o/{slug}")
    require(status == 404, "deleted synthetic offer returns HTTP 404")

    remaining = d1(
        "SELECT payment_ref,business_id,offer_id,status,verified_at,reversed_at FROM payment_orders WHERE business_id=? ORDER BY created_at",
        (STATE["business_id"],),
    )
    require(len(remaining) == 2 and all(row["status"] == "pending" and row["offer_id"] is None
                                        and row["verified_at"] is None and row["reversed_at"] is None
                                        for row in remaining),
            "offer deletion preserves both pending payment rows without granting entitlements")

    STATE["result"] = "PASS"
    STATE["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    save_state()
    print("LIVE MODEL 3 OFFER + ANALYTICS + UPI-PENDING E2E: PASS", flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        STATE["result"] = "FAIL"
        STATE["failure"] = f"{type(error).__name__}: {str(error)[:400]}"
        STATE["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        try:
            save_state()
        except Exception:
            pass
        print(f"FAIL live Model 3 preview E2E: {type(error).__name__}: {str(error)[:400]}", file=sys.stderr)
        raise SystemExit(1)
