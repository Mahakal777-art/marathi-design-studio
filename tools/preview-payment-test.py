#!/usr/bin/env python3
"""Synthetic payment-order and UTR check against the deployed preview Worker.

Creates one clearly synthetic business and offer, one UPI payment order, submits a
synthetic UTR and proves a duplicate UTR is refused. No real money moves and no
entitlement is granted: the order stays `pending` until an owner verifies the credit.

The script prints the exact IDs it created so the caller can delete them with
`--cleanup <offer_id> <business_id>` after reviewing the evidence.

Usage:
  BASE_URL=https://preview... py -3 tools/preview-payment-test.py
  BASE_URL=https://preview... py -3 tools/preview-payment-test.py --cleanup offer:ID business:ID
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev").rstrip("/")
STATE = "test-results/preview-payment.json"
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f" — {str(detail)[:200]}" if detail else ""))


def call(method, path, body=None, headers=None, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    request.add_header("User-Agent", "MDS-synthetic-payment-check/1.0")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
            return response.status, payload if raw else payload.decode("utf-8", "replace"), response.headers
    except urllib.error.HTTPError as error:
        payload = error.read()
        return error.code, payload if raw else payload.decode("utf-8", "replace"), error.headers


def owner_token():
    path = "test-results/preview-payment-owner.txt"
    return path


def run():
    stamp = str(int(time.time()))[-6:]
    owner = secrets.token_hex(32)
    business = {
        "name": f"सिंथेटिक पेमेंट चाचणी {stamp}",
        "owner": "चाचणी मालक",
        "phone": f"9876{stamp}",
        "address": "चाचणी पत्ता, पुणे",
        "hours": "10-8",
    }
    offer = {
        "headline": "सिंथेटिक पेमेंट चाचणी ऑफर",
        "description": "ही ऑफर केवळ चाचणीसाठी आहे.",
        "price": "₹99",
        "discount": "चाचणी",
        "validity": "७ दिवस",
        "expires_at": "",
        "template_id": "retail-new-stock",
    }
    status, body, _ = call("POST", "/api/offers",
                           {"owner_token": owner, "business": business, "offer": offer},
                           {"Idempotency-Key": secrets.token_hex(16)})
    check("create synthetic offer", status == 201, status)
    if status != 201:
        print(body[:300])
        return
    created = json.loads(body)
    slug = created["slug"]
    check("offer URL uses a 32-hex slug", len(slug) == 32 and all(c in "0123456789abcdef" for c in slug), slug)

    status, body, _ = call("POST", f"/api/offers/{slug}/payments",
                           {"plan_code": "pro_monthly"}, {"X-Offer-Edit-Token": owner})
    check("create UPI payment order", status == 201, status)
    order = json.loads(body) if status == 201 else {}
    ref = order.get("payment_ref", "")
    check("amount is 9900 paise and currency INR",
          order.get("amount_paise") == 9900 and order.get("currency") == "INR",
          f"{order.get('amount_paise')} {order.get('currency')}")
    check("UPI intent carries a VPA and the amount",
          "upi://pay?" in order.get("upi_uri", "") and order.get("upi_vpa", ""),
          order.get("upi_uri", "")[:90])
    check("order is pending before any UTR", order.get("status") == "pending", order.get("status"))

    qr_status, qr_body, qr_headers = call("GET", f"/api/payments/{ref}/qr.svg", raw=True)
    check("payment QR is an SVG", qr_status == 200 and b"<svg" in qr_body and "svg" in (qr_headers.get("Content-Type") or ""),
          f"{qr_status} {qr_headers.get('Content-Type')}")

    public_status, public_body, _ = call("GET", f"/o/{slug}")
    check("public offer page is live", public_status == 200 and "सिंथेटिक" in public_body, public_status)
    poster_status, poster_body, poster_headers = call("GET", f"/o/{slug}/poster.svg", raw=True)
    check("poster is an SVG", poster_status == 200 and b"<svg" in poster_body, poster_status)

    synthetic_utr = "SN" + secrets.randbelow(10**10).__str__().zfill(10)
    utr_status, utr_body, _ = call("POST", f"/api/payments/{ref}/utr", {"utr": synthetic_utr})
    check("synthetic UTR is accepted as pending", utr_status == 202 and '"pending"' in utr_body, f"{utr_status} {utr_body[:80]}")

    status, body, _ = call("POST", f"/api/offers/{slug}/payments",
                           {"plan_code": "pro_monthly"}, {"X-Offer-Edit-Token": owner})
    second_ref = json.loads(body).get("payment_ref", "") if status == 201 else ""
    dup_status, dup_body, _ = call("POST", f"/api/payments/{second_ref}/utr", {"utr": synthetic_utr})
    check("the same UTR on another order is refused", dup_status == 409, f"{dup_status} {dup_body[:80]}")

    print("CREATED", json.dumps({"slug": slug, "payment_refs": [ref, second_ref]}))

    os.makedirs("test-results", exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as handle:
        json.dump({"slug": slug, "payment_refs": [ref, second_ref], "utr": synthetic_utr,
                   "created_at": int(time.time() * 1000)}, handle)
    with open(owner_token(), "w", encoding="utf-8") as handle:
        handle.write(owner)
    print("FAILED:", len([c for c in checks if not c[1]]))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--cleanup":
        print("Cleanup uses the delete endpoint with the stored owner token:")
        state = json.load(open(STATE, encoding="utf-8"))
        owner = open(owner_token(), encoding="utf-8").read().strip()
        status, body, _ = call("POST", f"/api/offers/{state['slug']}/delete", {},
                               {"X-Offer-Edit-Token": owner})
        print("delete offer:", status, body[:120])
    else:
        run()
