#!/usr/bin/env python3
"""Synthetic preview-only disabled-offer public-route fixture with exact D1 cleanup."""
from __future__ import annotations
import argparse, hashlib, json, os, re, tomllib, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
CFG = tomllib.loads((ROOT / "worker/wrangler.toml").read_text(encoding="utf-8"))
D1 = next((row for row in CFG.get("d1_databases", []) if row.get("binding") == "DB"), None)
if not D1 or D1.get("database_name") != "mds-model3-preview":
    raise RuntimeError("Refusing to run against a non-preview D1 database.")
BASE = os.environ.get("GATE8_WORKER_BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev").rstrip("/")
ACCOUNT = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")
DB_ID = os.environ.get("CLOUDFLARE_D1_DATABASE_ID", D1["database_id"])
RUN = os.environ.get("GITHUB_RUN_ID", "local")
ATTEMPT = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
OPENER = build_opener(HTTPRedirectHandler())


def d1(sql: str, params: list):
    if not re.fullmatch(r"[a-f0-9]{32}", ACCOUNT) or not TOKEN:
        raise RuntimeError("Cloudflare account credentials are missing.")
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/d1/database/{DB_ID}/query"
    request = urllib.request.Request(
        url, data=json.dumps({"sql": sql, "params": params}).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    if not 200 <= status < 300:
        raise RuntimeError(f"D1 HTTP {status}: {raw.decode('utf-8', 'replace')[:300]}")
    envelope = json.loads(raw.decode("utf-8"))
    if not envelope.get("success"):
        raise RuntimeError("D1 query error: " + json.dumps(envelope.get("errors", []))[:300])
    return (envelope.get("result") or [{}])[0]


def select(sql: str, params: list) -> list[dict]:
    return list(d1(sql, params).get("results") or [])


def delete(sql: str, params: list) -> None:
    d1(sql, params)


def http(url: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None):
    h = {"User-Agent": "MDS-GATE8-route-fixture/1.0", "Accept": "application/json, text/html, image/svg+xml"}
    h.update(headers or {})
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") if payload is not None else None
    if data is not None:
        h["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with OPENER.open(request, timeout=30) as response:
            return response.status, dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        return 0, {}, str(error).encode("utf-8", "replace")


def record(checks, name, url, method, expected, status, headers, passed, reason):
    lowered = {str(k).lower(): str(v) for k, v in headers.items()}
    checks.append({
        "check": name, "url": url, "method": method, "expected": expected, "actual": status,
        "content_type": lowered.get("content-type", ""), "cache_control": lowered.get("cache-control", ""),
        "result": "PASS" if passed else "FAIL", "root_cause": reason,
    })
    if not passed:
        raise RuntimeError(f"{name}: expected {expected}, got {status}; {reason}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/disabled-offer-route-audit.json")
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    seed = f"mds-gate8:{RUN}:{ATTEMPT}"
    digest = hashlib.sha256(seed.encode()).hexdigest()
    key = hashlib.sha256(("key:" + seed).encode()).hexdigest()[:32]
    owner = hashlib.sha256(("owner:" + seed).encode()).hexdigest()
    business_name = f"MDS-GATE8-{RUN}-{ATTEMPT}"
    phone = "9" + "".join(str(int(x, 16) % 10) for x in digest[:9])
    checks = []
    evidence = {
        "result": "IN_PROGRESS", "environment": "preview-worker", "worker_base_url": BASE,
        "run_id": RUN, "run_attempt": ATTEMPT, "fixture": {"business_name": business_name, "idempotency_key": key},
        "checks": checks, "cleanup": {"status": "PENDING"},
    }
    offer_id = business_id = slug = None
    offer_ids, asset_ids, errors = set(), set(), []

    def save():
        output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    try:
        save()
        payload = {
            "owner_token": owner,
            "business": {"name": business_name, "owner": "Synthetic QA", "phone": phone,
                         "address": "Synthetic QA only", "hours": "10:00-18:00"},
            "offer": {"headline": "GATE8 ROUTE FIXTURE", "description": "Synthetic test only",
                      "price": "99", "discount": "QA", "validity": "7 days",
                      "template_id": "retail-new-stock",
                      "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()},
        }
        url = BASE + "/api/offers"
        status, headers, body = http(url, "POST", payload, {"Origin": BASE, "Idempotency-Key": key})
        record(checks, "create synthetic offer", url, "POST", 201, status, headers, status == 201,
               "none" if status == 201 else body.decode("utf-8", "replace")[:160])
        slug = str(json.loads(body.decode("utf-8")).get("slug", ""))
        if not re.fullmatch(r"[a-f0-9]{32}", slug):
            raise RuntimeError("Create response did not contain a valid slug.")
        evidence["fixture"]["slug"] = slug
        found = select(
            "SELECT o.id,o.business_id FROM offers o JOIN businesses b ON b.id=o.business_id "
            "WHERE o.slug=? AND b.name=? AND b.phone_e164=?",
            [slug, business_name, "+" + phone],
        )
        if len(found) != 1:
            raise RuntimeError("Expected exactly one D1 offer linked to the synthetic business.")
        offer_id, business_id = str(found[0]["id"]), str(found[0]["business_id"])
        offer_ids.add(offer_id)
        idem = select("SELECT resource_id FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?", [key])
        if len(idem) != 1 or str(idem[0]["resource_id"]) != offer_id:
            raise RuntimeError("Idempotency key does not reference the synthetic offer.")
        assets = select("SELECT id,asset_type FROM offer_assets WHERE offer_id=?", [offer_id])
        if len(assets) != 1 or assets[0]["asset_type"] != "poster_svg":
            raise RuntimeError("Expected one poster_svg asset.")
        asset_ids.update(str(row["id"]) for row in assets)
        evidence["fixture"].update({"offer_id": offer_id, "business_id": business_id, "asset_ids": sorted(asset_ids)})
        save()

        url = BASE + f"/api/offers/{slug}/disable"
        status, headers, body = http(url, "POST", {}, {"Origin": BASE, "X-Offer-Edit-Token": owner})
        record(checks, "disable synthetic offer", url, "POST", 200, status, headers, status == 200,
               "none" if status == 200 else body.decode("utf-8", "replace")[:160])

        for suffix, label in [("", "disabled offer"), ("/poster.svg", "disabled poster"), ("/qr.svg", "disabled QR")]:
            url = BASE + "/o/" + slug + suffix
            status, headers, body = http(url)
            text = body.decode("utf-8", "replace")
            h = {str(k).lower(): str(v).lower() for k, v in headers.items()}
            ok = (
                status == 200 and "ऑफर उपलब्ध नाही" in text and business_name not in text
                and "GATE8 ROUTE FIXTURE" not in text and h.get("content-type", "").startswith("text/html")
                and h.get("cache-control") == "no-store" and h.get("x-robots-tag") == "noindex, nofollow"
            )
            record(checks, label, url, "GET", 200, status, headers, ok,
                   "none; unavailable HTML hides the offer and is no-store/noindex" if ok else "wrong response or disabled content leaked")

        url = BASE + f"/api/offers/{slug}/delete"
        status, headers, body = http(url, "POST", {}, {"Origin": BASE, "X-Offer-Edit-Token": owner})
        record(checks, "delete disabled offer", url, "POST", 200, status, headers, status == 200,
               "none" if status == 200 else body.decode("utf-8", "replace")[:160])
        for suffix, label in [("", "deleted offer"), ("/poster.svg", "deleted poster"), ("/qr.svg", "deleted QR")]:
            url = BASE + "/o/" + slug + suffix
            status, headers, body = http(url)
            record(checks, label, url, "GET", 404, status, headers, status == 404,
                   "none" if status == 404 else body.decode("utf-8", "replace")[:160])

    except Exception as error:
        errors.append(f"{type(error).__name__}: {str(error)[:800]}")
    finally:
        try:
            businesses = select("SELECT id FROM businesses WHERE name=? AND phone_e164=?", [business_name, "+" + phone])
            business_ids = {str(row["id"]) for row in businesses}
            if business_id:
                business_ids.add(business_id)
            linked = select(
                "SELECT o.id,o.business_id FROM offers o JOIN businesses b ON b.id=o.business_id "
                "WHERE b.name=? AND b.phone_e164=?",
                [business_name, "+" + phone],
            )
            offer_ids.update(str(row["id"]) for row in linked)
            if slug:
                offer_ids.update(str(row["id"]) for row in select("SELECT id FROM offers WHERE slug=?", [slug]))
            for current_offer in sorted(offer_ids):
                link = select("SELECT business_id FROM offers WHERE id=?", [current_offer])
                parent = str(link[0]["business_id"]) if link else business_id
                if not parent:
                    raise RuntimeError("Cleanup cannot establish exact business parent.")
                for row in select("SELECT id FROM offer_assets WHERE offer_id=?", [current_offer]):
                    asset_ids.add(str(row["id"]))
                    delete("DELETE FROM offer_assets WHERE id=? AND offer_id=?", [str(row["id"]), current_offer])
                for row in select("SELECT event_id FROM offer_events WHERE offer_id=?", [current_offer]):
                    delete("DELETE FROM offer_events WHERE event_id=? AND offer_id=?", [str(row["event_id"]), current_offer])
                for row in select("SELECT event_day FROM daily_offer_metrics WHERE offer_id=?", [current_offer]):
                    delete("DELETE FROM daily_offer_metrics WHERE offer_id=? AND event_day=?", [current_offer, str(row["event_day"])])
                delete("DELETE FROM offers WHERE id=? AND business_id=?", [current_offer, parent])
            for current_business in sorted(business_ids):
                delete("DELETE FROM businesses WHERE id=? AND name=? AND phone_e164=?",
                       [current_business, business_name, "+" + phone])
            idem_rows = select("SELECT resource_id FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?", [key])
            for row in idem_rows:
                delete("DELETE FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND resource_id=?",
                       [key, str(row["resource_id"])])
            audits = []
            for current_offer in sorted(offer_ids):
                audits.extend(select(
                    "SELECT id,action FROM audit_events WHERE entity_type='offer' AND entity_id=? ORDER BY created_at,id",
                    [current_offer],
                ))
            residuals = {
                "businesses": len(select("SELECT id FROM businesses WHERE name=? AND phone_e164=?", [business_name, "+" + phone])),
                "offers": sum(len(select("SELECT id FROM offers WHERE id=?", [value])) for value in offer_ids),
                "assets": sum(len(select("SELECT id FROM offer_assets WHERE offer_id=?", [value])) for value in offer_ids),
                "offer_events": sum(len(select("SELECT event_id FROM offer_events WHERE offer_id=?", [value])) for value in offer_ids),
                "daily_offer_metrics": sum(len(select("SELECT offer_id FROM daily_offer_metrics WHERE offer_id=?", [value])) for value in offer_ids),
                "idempotency_keys": len(select("SELECT idempotency_key FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?", [key])),
            }
            if any(residuals.values()):
                raise RuntimeError(f"Exact cleanup left residual rows: {residuals}")
            evidence["cleanup"] = {
                "status": "PASS", "offer_ids": sorted(offer_ids), "business_ids": sorted(business_ids),
                "asset_ids": sorted(asset_ids), "idempotency_key": key,
                "residuals": residuals, "preserved_audit_events": audits,
            }
        except Exception as error:
            errors.append("cleanup: " + f"{type(error).__name__}: {str(error)[:800]}")
            evidence["cleanup"] = {"status": "FAIL", "error": errors[-1]}
        evidence["result"] = "PASS" if not errors and evidence["cleanup"].get("status") == "PASS" else "FAIL"
        if errors:
            evidence["errors"] = errors
        save()
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
    return 0 if evidence["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
