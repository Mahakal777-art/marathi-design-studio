#!/usr/bin/env python3
"""Exact-marker cleanup for the one-off GATE6 preview Worker probe."""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DATABASE_ID = os.environ.get("CLOUDFLARE_D1_DATABASE_ID", "ad838324-4b62-46b8-af81-d500471cd72a")


class CleanupError(RuntimeError):
    pass


def d1(account: str, token: str, sql: str, params: list[Any] | None = None) -> dict[str, Any]:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/d1/database/{DATABASE_ID}/query"
    body = json.dumps({"sql": sql, "params": params or []}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "MDS-GATE6-exact-cleanup/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    if status < 200 or status >= 300:
        raise CleanupError(f"D1 HTTP {status}: {raw.decode('utf-8', 'replace')[:500]}")
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CleanupError(f"D1 returned invalid JSON: {error}") from error
    if not envelope.get("success"):
        raise CleanupError(f"D1 query failed: {json.dumps(envelope.get('errors', []))[:500]}")
    results = envelope.get("result") or []
    return results[0] if results else {"results": [], "meta": {}}


def select(account: str, token: str, sql: str, params: list[Any]) -> list[dict[str, Any]]:
    return list(d1(account, token, sql, params).get("results") or [])


def delete(account: str, token: str, sql: str, params: list[Any]) -> int:
    result = d1(account, token, sql, params)
    return int((result.get("meta") or {}).get("changes", 0))

def delete_exact(account: str, token: str, sql: str, params: list[Any]) -> int:
    changed = delete(account, token, sql, params)
    if changed != 1:
        raise CleanupError(f"Exact-ID deletion expected one changed row, got {changed}: {sql}")
    return changed


def validate(item: dict[str, Any]) -> tuple[str, str, str, str | None]:
    key = str(item.get("idempotency_key", ""))
    name = str(item.get("business_name", ""))
    phone = str(item.get("phone_e164", ""))
    slug = item.get("slug")
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        raise CleanupError("Refusing cleanup: invalid idempotency key.")
    if not re.fullmatch(r"MDS-GATE6-(?:PAYLOAD|FAILED-RETRY)-[0-9A-Za-z-]+", name):
        raise CleanupError("Refusing cleanup: business marker is outside GATE6 namespace.")
    if not re.fullmatch(r"\+919[0-9]{9}", phone):
        raise CleanupError("Refusing cleanup: phone is not the expected synthetic +91/9xxxxxxxxx marker.")
    if slug is not None and not re.fullmatch(r"[a-f0-9]{32}", str(slug)):
        raise CleanupError("Refusing cleanup: invalid offer slug.")
    return key, name, phone, str(slug) if slug else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="artifacts/gate6-payload-probe.json")
    parser.add_argument("--output", default="artifacts/gate6-cleanup.json")
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    source = Path(args.input)
    if not source.exists():
        result = {"result": "SKIPPED", "reason": "No probe evidence file: live probe did not begin."}
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
        return 0

    evidence = json.loads(source.read_text(encoding="utf-8"))
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
    if not re.fullmatch(r"[a-f0-9]{32}", account):
        raise CleanupError("CLOUDFLARE_ACCOUNT_ID is missing or invalid.")
    if not token:
        raise CleanupError("CLOUDFLARE_API_TOKEN is missing.")

    records = [validate(item) for item in evidence.get("records", [])]
    if len(records) != 2 or len({item[0] for item in records}) != 2:
        raise CleanupError("Expected exactly two unique GATE6 synthetic identities.")

    deleted = {
        "offer_assets": 0, "offer_events": 0, "daily_offer_metrics": 0,
        "offers": 0, "businesses": 0, "idempotency_keys": 0,
    }
    summary = []

    for key, name, phone, expected_slug in records:
        idem_rows = select(
            account, token,
            "SELECT scope,idempotency_key,resource_id FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
            [key],
        )
        businesses = select(
            account, token,
            "SELECT id,name,phone_e164 FROM businesses WHERE name=? AND phone_e164=?",
            [name, phone],
        )
        if len(businesses) > 1:
            raise CleanupError(f"Refusing cleanup: multiple exact-marker business rows exist for {name}.")
        business_ids = {str(row["id"]) for row in businesses}
        offer_ids = {str(row["resource_id"]) for row in idem_rows}
        for business_id in business_ids:
            for row in select(account, token, "SELECT id FROM offers WHERE business_id=?", [business_id]):
                offer_ids.add(str(row["id"]))
        if expected_slug:
            for row in select(account, token, "SELECT id FROM offers WHERE slug=?", [expected_slug]):
                offer_ids.add(str(row["id"]))

        if len(offer_ids) > 1:
            raise CleanupError(f"Refusing cleanup: more than one offer is linked to exact marker {name}.")
        preserved_audit_ids: list[str] = []

        for offer_id in sorted(offer_ids):
            linked = select(
                account, token,
                "SELECT o.id,o.business_id,o.slug,b.name,b.phone_e164 FROM offers o JOIN businesses b ON b.id=o.business_id WHERE o.id=?",
                [offer_id],
            )
            if not linked:
                continue
            offer = linked[0]
            if offer["name"] != name or offer["phone_e164"] != phone:
                raise CleanupError(f"Refusing cleanup: offer {offer_id} does not belong to exact marker {name}.")
            if expected_slug and str(offer["slug"]) != expected_slug:
                raise CleanupError(f"Refusing cleanup: offer {offer_id} slug differs from recorded slug.")
            if not re.fullmatch(r"[a-f0-9]{32}", offer_id):
                raise CleanupError("Refusing cleanup: invalid offer identifier.")

            audit_before = select(
                account, token,
                "SELECT id,actor,action,entity_type,entity_id,details_json,created_at FROM audit_events WHERE entity_type='offer' AND entity_id=? ORDER BY id",
                [offer_id],
            )
            preserved_audit_ids.extend(str(row["id"]) for row in audit_before)

            for row in select(account, token, "SELECT id FROM offer_assets WHERE offer_id=?", [offer_id]):
                deleted["offer_assets"] += delete_exact(account, token, "DELETE FROM offer_assets WHERE id=? AND offer_id=?", [str(row["id"]), offer_id])
            for row in select(account, token, "SELECT event_id FROM offer_events WHERE offer_id=?", [offer_id]):
                deleted["offer_events"] += delete_exact(account, token, "DELETE FROM offer_events WHERE event_id=? AND offer_id=?", [str(row["event_id"]), offer_id])
            for row in select(account, token, "SELECT event_day FROM daily_offer_metrics WHERE offer_id=?", [offer_id]):
                deleted["daily_offer_metrics"] += delete_exact(account, token, "DELETE FROM daily_offer_metrics WHERE offer_id=? AND event_day=?", [offer_id, str(row["event_day"])])
            # Audit history is intentionally immutable: preserve and verify it after cleanup.
            deleted["offers"] += delete_exact(account, token, "DELETE FROM offers WHERE id=? AND business_id=?", [offer_id, str(offer["business_id"])])
            audit_after = select(
                account, token,
                "SELECT id,actor,action,entity_type,entity_id,details_json,created_at FROM audit_events WHERE entity_type='offer' AND entity_id=? ORDER BY id",
                [offer_id],
            )
            if audit_after != audit_before:
                raise CleanupError(f"Audit history changed during cleanup for offer {offer_id}.")

        for business_id in business_ids:
            deleted["businesses"] += delete_exact(
                account, token,
                "DELETE FROM businesses WHERE id=? AND name=? AND phone_e164=?",
                [business_id, name, phone],
            )
        for row in idem_rows:
            deleted["idempotency_keys"] += delete_exact(
                account, token,
                "DELETE FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND resource_id=?",
                [key, str(row["resource_id"])],
            )

        residual = {
            "idempotency_keys": len(select(account, token, "SELECT idempotency_key FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?", [key])),
            "businesses": len(select(account, token, "SELECT id FROM businesses WHERE name=? AND phone_e164=?", [name, phone])),
            "offers_by_id": sum(len(select(account, token, "SELECT id FROM offers WHERE id=?", [offer_id])) for offer_id in offer_ids),
            "offers_by_slug": len(select(account, token, "SELECT id FROM offers WHERE slug=?", [expected_slug])) if expected_slug else 0,
            "offer_assets": sum(len(select(account, token, "SELECT id FROM offer_assets WHERE offer_id=?", [offer_id])) for offer_id in offer_ids),
            "offer_events": sum(len(select(account, token, "SELECT event_id FROM offer_events WHERE offer_id=?", [offer_id])) for offer_id in offer_ids),
            "daily_offer_metrics": sum(len(select(account, token, "SELECT offer_id FROM daily_offer_metrics WHERE offer_id=?", [offer_id])) for offer_id in offer_ids),
        }
        if any(residual.values()):
            raise CleanupError(f"Residual rows remain for {name}: {residual}")
        summary.append({
            "business_name": name, "phone_e164": phone,
            "idempotency_key": key, "slug": expected_slug,
            "residuals": residual, "status": "CLEAN",
            "preserved_audit_event_ids": preserved_audit_ids,
        })

    result = {
        "result": "PASS",
        "probe_result": evidence.get("result"),
        "records": summary,
        "deleted_counts": deleted,
        "residual_businesses": 0,
        "residual_offers": 0,
        "residual_idempotency_keys": 0,
        "preserved_audit_event_count": sum(len(item["preserved_audit_event_ids"]) for item in summary),
        "note": "Only exact GATE6 marker businesses, offers, assets, offer events, daily metrics and idempotency keys were deleted. Audit events were preserved and checked unchanged.",
    }
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FAIL exact GATE6 cleanup: {type(error).__name__}: {str(error)[:1000]}", file=sys.stderr)
        raise SystemExit(1)
