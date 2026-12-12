#!/usr/bin/env python3
"""One-time live Model #3 CRUD and UPI-pending-flow smoke against preview Worker.

Creates one synthetic offer/payment, verifies public artifacts and UTR handling,
then disables and deletes the offer. The pending payment is intentionally NOT
verified; the caller removes that synthetic payment row from preview D1 after
the run so no fake bank credit can activate an entitlement.
"""
from __future__ import annotations
import json
import os
from concurrent.futures import ThreadPoolExecutor
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = os.environ.get("LIVE_BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev/").rstrip("/") + "/"
ORIGIN = BASE.rstrip("/")
OWNER_TOKEN = secrets.token_hex(32)
SLUG = None
SLUGS = set()
PAYMENT_REF = None
IDEMPOTENCY_KEY = None

def request(method: str, path: str, body=None, extra_headers=None):
    headers = {"User-Agent": "MDS-one-time-e2e/1.0"}
    headers.update(extra_headers or {})
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    if body is not None:
        headers.setdefault("Content-Type", "application/json")
        headers.setdefault("Origin", ORIGIN)
    req = urllib.request.Request(BASE + path.lstrip("/"), data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()

def require(condition: bool, message: str):
    if not condition:
        raise AssertionError(message)
    print("PASS", message)

def decode_json(response_body: bytes):
    return json.loads(response_body.decode("utf-8"))

def owner_headers():
    return {"Origin": ORIGIN, "Content-Type": "application/json", "X-Offer-Edit-Token": OWNER_TOKEN}

payload = {
    "owner_token": OWNER_TOKEN,
    "business": {
        "name": "Temporary CI QA Merchant",
        "owner": "Automated Test",
        "phone": "9999999999",
        "address": "Pune, Maharashtra",
        "hours": "10:00-20:00",
    },
    "offer": {
        "headline": "Temporary CI smoke offer",
        "description": "Synthetic QA record. Not a customer offer.",
        "price": "₹99",
        "discount": "QA only",
        "validity": "7 days",
        "template_id": "retail-new-stock",
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat().replace("+00:00", "Z"),
    },
}

try:
    # Concurrent retries exercise D1 uniqueness and transactional reservation.
    IDEMPOTENCY_KEY = secrets.token_hex(16)
    def create_same_offer():
        return request("POST", "/api/offers", payload, {"Idempotency-Key": IDEMPOTENCY_KEY})
    with ThreadPoolExecutor(max_workers=4) as pool:
        create_results = list(pool.map(lambda _: create_same_offer(), range(4)))
    create_statuses = [item[0] for item in create_results]
    successful = [(code, decode_json(body)) for code, _, body in create_results if code in (200, 201)]
    SLUGS.update(item.get("slug") for _, item in successful if item.get("slug"))
    require(all(code in (200, 201, 409) for code in create_statuses), f"concurrent retries return only 200/201/409 (got {create_statuses})")
    require(create_statuses.count(201) == 1, f"exactly one concurrent request creates the offer (got {create_statuses.count(201)})")
    # A request arriving during the atomic reservation may receive 409; retry after the batch settles.
    status, headers, body = request("POST", "/api/offers", payload, {"Idempotency-Key": IDEMPOTENCY_KEY})
    require(status == 200, f"post-reservation retry returns cached HTTP 200 (got {status}: {body[:160]!r})")
    created = decode_json(body)
    SLUG = created["slug"]
    SLUGS.add(SLUG)
    create_slugs = {item.get("slug") for _, item in successful}
    create_slugs.add(SLUG)
    require(len(create_slugs) == 1 and None not in create_slugs, "concurrent idempotent retries resolve to exactly one offer slug")
    require(len(SLUG) == 32 and all(c in "0123456789abcdef" for c in SLUG), "offer has a valid public slug")

    status, headers, body = request("GET", f"/o/{SLUG}")
    require(status == 200, "published offer page is publicly readable")
    require(b"Temporary CI smoke offer" in body, "public offer page renders the created offer")

    for suffix, label in [("/poster.svg", "downloadable poster"), ("/qr.svg", "public offer QR")]:
        status, headers, body = request("GET", f"/o/{SLUG}{suffix}")
        require(status == 200, f"{label} returns HTTP 200")
        require("image/svg+xml" in headers.get("Content-Type", "").lower() and b"<svg" in body[:500], f"{label} is valid SVG")

    payload["offer"]["headline"] = "Temporary CI edited offer"
    status, headers, body = request("PUT", f"/api/offers/{SLUG}", payload, owner_headers())
    require(status == 200, f"owner-token edit returns HTTP 200 (got {status}: {body[:160]!r})")
    require(decode_json(body).get("state") == "published", "edited offer remains published")
    status, headers, body = request("GET", f"/o/{SLUG}")
    require(status == 200 and b"Temporary CI edited offer" in body, "public page reflects the edited offer")

    if os.environ.get("LIVE_SKIP_PAYMENT") != "1":
        status, headers, body = request("POST", f"/api/offers/{SLUG}/payments", {"plan_code": "pro_monthly"}, owner_headers())
        require(status == 201, f"live UPI payment order creation returns HTTP 201 (got {status}: {body[:160]!r})")
        payment = decode_json(body)
        PAYMENT_REF = payment["payment_ref"]
        require(payment.get("status") == "pending" and payment.get("amount_paise") == 9900, "new UPI order starts pending with expected amount")
        require(payment.get("upi_vpa") and payment.get("upi_uri", "").startswith("upi://pay?"), "UPI intent contains configured payee details")
        uri = urllib.parse.urlparse(payment["upi_uri"])
        params = urllib.parse.parse_qs(uri.query)
        require(params.get("tr", [None])[0] == PAYMENT_REF and params.get("am", [None])[0] == "99.00", "UPI intent reference and amount match the order")
        require("+" not in payment["upi_uri"], "UPI intent encodes spaces without plus signs")
    
        status, headers, body = request("GET", f"/api/payments/{PAYMENT_REF}/qr.svg")
        require(status == 200, "payment UPI QR endpoint returns HTTP 200")
        require("image/svg+xml" in headers.get("Content-Type", "").lower() and b"<svg" in body[:500], "payment QR is valid SVG")
    
        utr = "QA" + secrets.token_hex(8).upper()
        status, headers, body = request("POST", f"/api/payments/{PAYMENT_REF}/utr", {"utr": utr})
        require(status == 202, f"synthetic UTR submission is accepted as pending (got {status}: {body[:160]!r})")
        require(decode_json(body).get("status") == "pending", "UTR submission does not auto-confirm payment")
        status, headers, body = request("POST", f"/api/payments/{PAYMENT_REF}/utr", {"utr": utr})
        require(status == 409, "duplicate UTR submission is rejected")

    status, headers, body = request("POST", f"/api/offers/{SLUG}/disable", {}, owner_headers())
    require(status == 200 and decode_json(body).get("state") == "disabled", "owner can disable the offer")
    status, headers, body = request("GET", f"/o/{SLUG}")
    require(status == 200 and "ऑफर उपलब्ध नाही".encode("utf-8") in body and b"Temporary CI edited offer" not in body, "disabled offer shows only the unavailable page")
    require(headers.get("X-Robots-Tag", "").lower() == "noindex, nofollow", "disabled offer is excluded from indexing")

    status, headers, body = request("POST", f"/api/offers/{SLUG}/delete", {}, owner_headers())
    require(status == 200 and decode_json(body).get("state") == "deleted", "owner can delete the synthetic offer")
    status, headers, body = request("GET", f"/o/{SLUG}")
    require(status == 404, "deleted offer is no longer publicly available")

    print("LIVE MODEL3 CRUD + UPI-PENDING SMOKE PASSED")
finally:
    if not SLUG and IDEMPOTENCY_KEY:
        try:
            status, _, body = request("POST", "/api/offers", payload, {"Idempotency-Key": IDEMPOTENCY_KEY})
            if status in (200, 201):
                SLUG = decode_json(body).get("slug")
        except Exception as error:
            print("CLEANUP RECOVERY WARNING:", type(error).__name__)
    for cleanup_slug in sorted(SLUGS | ({SLUG} if SLUG else set())):
        status, _, body = request("POST", f"/api/offers/{cleanup_slug}/delete", {}, owner_headers())
        if status not in (200, 404):
            print("CLEANUP WARNING: offer delete returned", cleanup_slug, status, body[:160])
    if SLUG:
        print("QA_OFFER_SLUG_FOR_D1_CLEANUP=" + SLUG)
    if PAYMENT_REF:
        print("QA_PAYMENT_REF_FOR_D1_CLEANUP=" + PAYMENT_REF)
