#!/usr/bin/env python3
"""Local synthetic test of payment + owner console against `wrangler dev --local`.

Uses only fake local secrets from worker/.dev.vars. No secret value is printed.
Usage: py -3 tools/local-flow-test.py
"""
from __future__ import annotations
import json, re, secrets, sys, urllib.error, urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8787"


def env_token():
    for line in Path("worker/.dev.vars").read_text(encoding="utf-8").splitlines():
        if line.startswith("ADMIN_VERIFICATION_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("no local admin token")


def call(method, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, raw[:200]
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw[:200]


results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), str(detail)[:200]))
    print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)[:160]) if detail else ""))


def main():
    token = env_token()
    owner = secrets.token_hex(32)
    idem = secrets.token_hex(16)

    s, body = call("POST", "/api/offers", {
        "owner_token": owner,
        "business": {"name": "स्थानिक चाचणी दुकान", "owner": "चाचणी", "phone": "9876500042",
                     "address": "पुणे", "hours": "10-8"},
        "offer": {"headline": "चाचणी ऑफर", "description": "वर्णन", "price": "₹९९", "discount": "२०%",
                  "validity": "३१ डिसें", "expires_at": "", "template_id": "retail-new-stock"}}, {"Idempotency-Key": idem})
    check("create offer", s == 201 and body.get("slug"), f"{s}")
    slug = body.get("slug")
    if not slug:
        return

    s, pay = call("POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_monthly"}, {"X-Offer-Edit-Token": owner})
    check("create payment order", s == 201 and pay.get("payment_ref"), f"{s}")
    ref = pay.get("payment_ref")
    check("upi intent has vpa and amount", bool(pay.get("upi_uri")) and pay.get("amount_paise") == 9900, pay.get("upi_vpa"))

    s, qr = call("GET", f"/api/payments/{ref}/qr.svg")
    check("payment QR svg", s == 200 and "svg" in str(qr)[:80], s)

    utr = secrets.token_hex(5).upper()
    s, body2 = call("POST", f"/api/payments/{ref}/utr", {"utr": utr})
    check("submit UTR", s in (200, 201, 202), f"{s} {body2}")
    s, body3 = call("POST", f"/api/payments/{ref}/utr", {"utr": utr})
    s_other, pay_other = call("POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_monthly"}, {"X-Offer-Edit-Token": owner})
    s_dup, body_dup = call("POST", f"/api/payments/{pay_other.get('payment_ref')}/utr", {"utr": utr})
    check("UTR reused on another order rejected", s_dup == 409, f"{s_dup}")
    check("duplicate UTR rejected", s == 409, f"{s}")

    s, unauth = call("GET", "/api/admin/payments")
    check("admin list rejects anonymous", s in (401, 403), s)

    s, login = call("POST", "/api/admin/session", {}, {"Authorization": "Bearer " + token})
    check("owner login", s in (200, 201) and (login.get("session_token") or login.get("session") or login.get("token")), s)
    session = login.get("session_token") or login.get("session") or login.get("token") or ""
    if not session:
        return
    auth = {"Authorization": "Bearer " + session}

    s, listing = call("GET", "/api/admin/payments?status=all", None, auth)
    check("admin list shows order", s == 200 and any(p.get("payment_ref") == ref for p in listing.get("payments", [])), s)

    s, v = call("POST", f"/api/admin/payments/{ref}/verify", {}, auth)
    check("owner verify payment", s == 200, f"{s} {v}")
    s, page = call("GET", f"/o/{slug}")
    check("public offer live after verify", s == 200, s)

    # second order: reject
    s, pay2 = call("POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_yearly"}, {"X-Offer-Edit-Token": owner})
    ref2 = pay2.get("payment_ref")
    s, _ = call("POST", f"/api/payments/{ref2}/utr", {"utr": secrets.token_hex(5).upper()})
    s, r2 = call("POST", f"/api/admin/payments/{ref2}/reject", {"note": "synthetic reject"}, auth)
    check("owner reject payment", s == 200, f"{s} {r2}")

    # third order: verify then reverse
    s, pay3 = call("POST", f"/api/offers/{slug}/payments", {"plan_code": "pro_monthly"}, {"X-Offer-Edit-Token": owner})
    ref3 = pay3.get("payment_ref")
    call("POST", f"/api/payments/{ref3}/utr", {"utr": secrets.token_hex(5).upper()})
    call("POST", f"/api/admin/payments/{ref3}/verify", {}, auth)
    s, r3 = call("POST", f"/api/admin/payments/{ref3}/reverse", {"note": "synthetic reverse"}, auth)
    check("owner reverse payment", s == 200, f"{s} {r3}")

    s, logout = call("DELETE", "/api/admin/session", {}, auth)
    check("owner logout", s in (200, 204), s)
    s, after = call("GET", "/api/admin/payments?status=all", None, auth)
    check("session revoked after logout", s in (401, 403), s)

    # cleanup: delete the synthetic offer through the owner action
    s, _ = call("POST", f"/api/offers/{slug}/delete", {}, {"X-Offer-Edit-Token": owner})
    check("delete synthetic offer", s == 200, s)


if __name__ == "__main__":
    main()
    failed = [r for r in results if not r[1]]
    print(f"\nTOTAL {len(results)} checks, FAILED {len(failed)}")
