#!/usr/bin/env python3
"""Exact-marker cleanup for synthetic Model 3 preview E2E data; preserves audit history."""
from __future__ import annotations
import argparse, json, os, re, sys, urllib.request, urllib.error
from pathlib import Path

DB_ID = os.environ.get("MDS_D1_DATABASE_ID", "ad838324-4b62-46b8-af81-d500471cd72a")
ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")

class CleanupError(RuntimeError):
    pass

def query(sql: str, params=()):
    if not re.fullmatch(r"[a-f0-9]{32}", ACCOUNT_ID) or not API_TOKEN:
        raise CleanupError("Cloudflare D1 cleanup credentials are unavailable.")
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/d1/database/{DB_ID}/query"
    body = json.dumps({"sql": sql, "params": [str(value) for value in params]}).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "MDS-synthetic-preview-cleanup/1.0",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            envelope = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise CleanupError(f"D1 cleanup query returned HTTP {error.code}.") from None
    if envelope.get("success") is not True:
        raise CleanupError("D1 cleanup query was rejected by Cloudflare.")
    results = envelope.get("result") or []
    return results[0] if results else {"results": [], "meta": {"changes": 0}}

def rows(sql: str, params=()):
    return list(query(sql, params).get("results") or [])

def delete_one(sql: str, params=()) -> int:
    return int((query(sql, params).get("meta") or {}).get("changes", 0))

def audit_snapshot(entity_type: str, entity_id: str):
    return rows(
        "SELECT id,actor,action,entity_type,entity_id,details_json,created_at FROM audit_events WHERE entity_type=? AND entity_id=? ORDER BY id",
        (entity_type, entity_id),
    )

def save_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default="artifacts/model3-preview-e2e-state.json")
    parser.add_argument("--output", default="artifacts/model3-preview-e2e-cleanup.json")
    args = parser.parse_args()
    state_path, output_path = Path(args.state), Path(args.output)

    if not state_path.exists():
        report = {"result": "SKIPPED", "reason": "E2E state file was not created; no synthetic test records were recorded."}
        save_report(output_path, report)
        print(json.dumps(report, indent=2))
        return 0

    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CleanupError(f"Cannot read E2E cleanup state: {type(error).__name__}.") from None

    if state.get("cleanup_allowed") is not True:
        report = {"result": "SKIPPED", "reason": "The synthetic-marker collision preflight did not complete successfully; no records may be deleted."}
        save_report(output_path, report)
        print(json.dumps(report, indent=2))
        return 0

    marker = str(state.get("run_marker", ""))
    business_name = str(state.get("business_name", ""))
    phone = str(state.get("phone_e164", ""))
    idem_key = str(state.get("idempotency_key", ""))
    slug = str(state.get("slug") or "")
    state_business_id = str(state.get("business_id") or "")
    state_offer_id = str(state.get("offer_id") or "")
    expected_utr = str(state.get("utr") or "")
    payment_refs = [str(value) for value in state.get("payment_refs", [])]

    if state.get("schema_version") != 1 or not re.fullmatch(r"[a-f0-9]{12}", marker):
        raise CleanupError("Refusing cleanup: synthetic run marker/schema is invalid.")
    if business_name != f"MDS QA E2E {marker}" or not re.fullmatch(r"\+91[6-9][0-9]{9}", phone):
        raise CleanupError("Refusing cleanup: business name or phone is outside the synthetic namespace.")
    if not re.fullmatch(r"[a-f0-9]{32}", idem_key):
        raise CleanupError("Refusing cleanup: offer-create idempotency key is invalid.")
    if slug and not re.fullmatch(r"[a-f0-9]{32}", slug):
        raise CleanupError("Refusing cleanup: offer slug is invalid.")
    if state_business_id and not re.fullmatch(r"[a-f0-9]{32}", state_business_id):
        raise CleanupError("Refusing cleanup: business ID is invalid.")
    if state_offer_id and not re.fullmatch(r"[a-f0-9]{32}", state_offer_id):
        raise CleanupError("Refusing cleanup: offer ID is invalid.")
    if expected_utr and not re.fullmatch(r"QA[A-F0-9]{16}", expected_utr):
        raise CleanupError("Refusing cleanup: UTR does not match the synthetic QA marker.")
    if len(payment_refs) > 2 or any(not re.fullmatch(r"MDS-[A-F0-9]{24}", value) for value in payment_refs):
        raise CleanupError("Refusing cleanup: payment references do not match the synthetic format.")
    if state_offer_id and state.get("idempotency_key") and not re.fullmatch(r"[a-f0-9]{32}", state_offer_id):
        raise CleanupError("Refusing cleanup: offer ID is invalid.")

    idem_rows = rows(
        "SELECT scope,idempotency_key,resource_id,response_json FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
        (idem_key,),
    )
    if len(idem_rows) > 1:
        raise CleanupError("Refusing cleanup: duplicate offer-create idempotency rows exist.")
    idem_resource_id = str(idem_rows[0]["resource_id"]) if idem_rows else ""
    if idem_resource_id and not re.fullmatch(r"[a-f0-9]{32}", idem_resource_id):
        raise CleanupError("Refusing cleanup: idempotency resource ID is invalid.")
    if state_offer_id and idem_resource_id and state_offer_id != idem_resource_id:
        raise CleanupError("Refusing cleanup: state offer ID and idempotency resource ID disagree.")

    business_rows = rows(
        "SELECT id,name,phone_e164 FROM businesses WHERE name=? AND phone_e164=?",
        (business_name, phone),
    )
    if len(business_rows) > 1:
        raise CleanupError("Refusing cleanup: multiple exact synthetic business rows exist.")
    business_ids = set()
    for value in (state_business_id, str(business_rows[0]["id"]) if business_rows else ""):
        if value:
            business_ids.add(value)

    offer_ids = {value for value in (state_offer_id, idem_resource_id) if value}
    if slug:
        slug_rows = rows("SELECT id,business_id,slug FROM offers WHERE slug=?", (slug,))
        offer_ids.update(str(row["id"]) for row in slug_rows)
    offer_rows = []
    for offer_id in sorted(offer_ids):
        offer_rows.extend(rows("SELECT id,business_id,slug FROM offers WHERE id=?", (offer_id,)))
    unique_offers = {str(row["id"]): row for row in offer_rows}
    if len(unique_offers) > 1:
        raise CleanupError("Refusing cleanup: multiple offer IDs are linked to this synthetic marker.")
    offer = next(iter(unique_offers.values()), None)
    if offer:
        if slug and str(offer["slug"]) != slug:
            raise CleanupError("Refusing cleanup: offer slug differs from the recorded synthetic slug.")
        business_ids.add(str(offer["business_id"]))
        if state_business_id and str(offer["business_id"]) != state_business_id:
            raise CleanupError("Refusing cleanup: offer belongs to a different business ID.")

    if len(business_ids) > 1:
        raise CleanupError("Refusing cleanup: business IDs derived from synthetic markers disagree.")
    business_id = next(iter(business_ids), "")
    if business_id and not re.fullmatch(r"[a-f0-9]{32}", business_id):
        raise CleanupError("Refusing cleanup: resolved business ID is invalid.")
    if business_rows and business_id and str(business_rows[0]["id"]) != business_id:
        raise CleanupError("Refusing cleanup: exact business row does not match resolved ID.")

    if business_id:
        associated_offers = rows("SELECT id,business_id,slug FROM offers WHERE business_id=?", (business_id,))
        if len(associated_offers) > 1:
            raise CleanupError("Refusing cleanup: synthetic business has more than one offer.")
        if associated_offers and (offer is None or str(associated_offers[0]["id"]) != str(offer["id"])):
            raise CleanupError("Refusing cleanup: an unrecognized offer is attached to the synthetic business.")

    payment_rows = []
    if business_id:
        payment_rows.extend(rows(
            "SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,utr,utr_normalized,verified_at,verified_by,reversed_at,description FROM payment_orders WHERE business_id=?",
            (business_id,),
        ))
    for payment_ref in payment_refs:
        payment_rows.extend(rows(
            "SELECT id,payment_ref,business_id,offer_id,plan_code,amount_paise,currency,status,utr,utr_normalized,verified_at,verified_by,reversed_at,description FROM payment_orders WHERE payment_ref=?",
            (payment_ref,),
        ))
    unique_payments = {str(row["id"]): row for row in payment_rows}
    if len(unique_payments) > 2:
        raise CleanupError("Refusing cleanup: more than two payment orders exist for the synthetic business.")
    for row in unique_payments.values():
        if business_id and str(row["business_id"]) != business_id:
            raise CleanupError("Refusing cleanup: payment order belongs to a different business.")
        if str(row["plan_code"]) != "pro_monthly" or int(row["amount_paise"]) != 9900 or str(row["currency"]) != "INR":
            raise CleanupError("Refusing cleanup: payment row is not the exact synthetic Pro monthly order.")
        if str(row["description"]) != "Marathi Design Studio Pro monthly":
            raise CleanupError("Refusing cleanup: payment description differs from the synthetic plan.")
        if str(row["status"]) != "pending" or row["verified_at"] is not None or row["verified_by"] is not None or row["reversed_at"] is not None:
            raise CleanupError("Refusing cleanup: payment is not pending/unverified; manual review required.")
        if row["utr"] is not None and (not expected_utr or str(row["utr_normalized"]) != expected_utr
                                      or re.sub(r"\s+", "", str(row["utr"])).upper() != expected_utr):
            raise CleanupError("Refusing cleanup: payment contains an unrecognized UTR.")
        if row["offer_id"] is not None and offer_ids and str(row["offer_id"]) not in offer_ids:
            raise CleanupError("Refusing cleanup: payment points to an unrelated offer.")
        entitlement = rows("SELECT id,status FROM payment_entitlements WHERE payment_order_id=?", (str(row["id"]),))
        if entitlement:
            raise CleanupError("Refusing cleanup: payment has an entitlement; manual review required.")

    audit_before = {}
    for row in unique_payments.values():
        key = "payment_order:" + str(row["payment_ref"])
        audit_before[key] = audit_snapshot("payment_order", str(row["payment_ref"]))
    offer_id = str(offer["id"]) if offer else (state_offer_id or idem_resource_id)
    if offer_id:
        audit_before["offer:" + offer_id] = audit_snapshot("offer", offer_id)

    deleted = {"payment_orders": 0, "offer_assets": 0, "offer_events": 0, "daily_offer_metrics": 0,
               "offers": 0, "businesses": 0, "idempotency_keys": 0}
    preserved_audit = sum(len(values) for values in audit_before.values())

    for row in unique_payments.values():
        # Cloudflare D1 meta.changes includes ON DELETE CASCADE rows such as
        # payment_events. One payment order can therefore report 2+ changes.
        # Verify the exact primary row is absent instead of requiring changes == 1.
        delete_one(
            "DELETE FROM payment_orders WHERE id=? AND payment_ref=? AND business_id=? AND plan_code='pro_monthly' AND amount_paise=9900 AND currency='INR' AND status='pending' AND verified_at IS NULL AND verified_by IS NULL AND reversed_at IS NULL",
            (str(row["id"]), str(row["payment_ref"]), str(row["business_id"])),
        )
        remaining_order = rows(
            "SELECT id FROM payment_orders WHERE id=? AND payment_ref=? AND business_id=?",
            (str(row["id"]), str(row["payment_ref"]), str(row["business_id"])),
        )
        if remaining_order:
            raise CleanupError("Exact pending synthetic payment order remains after guarded delete.")
        deleted["payment_orders"] += 1
        if rows("SELECT id FROM payment_events WHERE payment_order_id=?", (str(row["id"]),)):
            raise CleanupError("Payment event rows remain after deleting their exact synthetic order.")

    if offer:
        target = str(offer["id"])
        for asset in rows("SELECT id FROM offer_assets WHERE offer_id=?", (target,)):
            changed = delete_one("DELETE FROM offer_assets WHERE id=? AND offer_id=?", (str(asset["id"]), target))
            if changed != 1:
                raise CleanupError("Exact synthetic offer asset cleanup did not delete one row.")
            deleted["offer_assets"] += changed
        for event in rows("SELECT event_id FROM offer_events WHERE offer_id=?", (target,)):
            changed = delete_one("DELETE FROM offer_events WHERE event_id=? AND offer_id=?", (str(event["event_id"]), target))
            if changed != 1:
                raise CleanupError("Exact synthetic offer event cleanup did not delete one row.")
            deleted["offer_events"] += changed
        for metric in rows("SELECT event_day FROM daily_offer_metrics WHERE offer_id=?", (target,)):
            changed = delete_one("DELETE FROM daily_offer_metrics WHERE offer_id=? AND event_day=?",
                                 (target, str(metric["event_day"])))
            if changed != 1:
                raise CleanupError("Exact synthetic daily metric cleanup did not delete one row.")
            deleted["daily_offer_metrics"] += changed
        changed = delete_one("DELETE FROM offers WHERE id=? AND business_id=? AND slug=?",
                             (target, str(offer["business_id"]), str(offer["slug"])))
        if changed != 1:
            raise CleanupError("Exact synthetic offer cleanup did not delete exactly one offer.")
        deleted["offers"] += changed

    if business_id and business_rows:
        if rows("SELECT id FROM offers WHERE business_id=?", (business_id,)):
            raise CleanupError("Refusing to delete synthetic merchant while associated offers remain.")
        changed = delete_one("DELETE FROM businesses WHERE id=? AND name=? AND phone_e164=?",
                             (business_id, business_name, phone))
        if changed != 1:
            raise CleanupError("Exact synthetic business cleanup did not delete exactly one business.")
        deleted["businesses"] += changed

    if idem_rows:
        changed = delete_one("DELETE FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND resource_id=?",
                             (idem_key, str(idem_rows[0]["resource_id"])))
        if changed != 1:
            raise CleanupError("Exact synthetic idempotency cleanup did not delete exactly one row.")
        deleted["idempotency_keys"] += changed

    residuals = {
        "business": len(rows("SELECT id FROM businesses WHERE name=? AND phone_e164=?", (business_name, phone))),
        "offers_by_slug": len(rows("SELECT id FROM offers WHERE slug=?", (slug,))) if slug else 0,
        "idempotency_key": len(rows("SELECT idempotency_key FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?", (idem_key,))),
        "payments_by_business": len(rows("SELECT id FROM payment_orders WHERE business_id=?", (business_id,))) if business_id else 0,
    }
    if offer_id:
        residuals["offers_by_id"] = len(rows("SELECT id FROM offers WHERE id=?", (offer_id,)))
        residuals["offer_assets"] = len(rows("SELECT id FROM offer_assets WHERE offer_id=?", (offer_id,)))
        residuals["offer_events"] = len(rows("SELECT event_id FROM offer_events WHERE offer_id=?", (offer_id,)))
        residuals["daily_offer_metrics"] = len(rows("SELECT offer_id FROM daily_offer_metrics WHERE offer_id=?", (offer_id,)))
    for key, expected in audit_before.items():
        entity_type, entity_id = key.split(":", 1)
        if audit_snapshot(entity_type, entity_id) != expected:
            raise CleanupError(f"Audit history changed during cleanup for {key}.")
    if any(residuals.values()):
        raise CleanupError(f"Synthetic residual rows remain: {residuals}")

    report = {
        "result": "PASS",
        "run_marker": marker,
        "business_name": business_name,
        "deleted_counts": deleted,
        "residuals": residuals,
        "preserved_audit_event_count": preserved_audit,
        "note": "Only exact synthetic records were deleted. Pending/unverified payment rows were removed only after checking that no entitlement existed. Matching audit events were preserved unchanged.",
    }
    save_report(output_path, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FAIL exact Model 3 cleanup: {type(error).__name__}: {str(error)[:500]}", file=sys.stderr)
        raise SystemExit(1)
