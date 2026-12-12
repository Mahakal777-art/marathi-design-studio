#!/usr/bin/env python3
"""GATE-6 live offer idempotency test against the existing preview Worker.

The request command is run by 20 independent GitHub-hosted runners per round.
The finalize command verifies D1 and response consistency, exercises the
same-key/different-payload and failed-request retry cases, then deletes only
the exact test-created IDs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE = os.environ.get(
    "GATE6_BASE_URL",
    "https://marathi-design-studio-platform.patilhemantt.workers.dev",
).rstrip("/")
ORIGIN = BASE
DB_ID = "ad838324-4b62-46b8-af81-d500471cd72a"
RUN_ID = os.environ.get("GITHUB_RUN_ID", "")
ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
CF_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")
API_ROOT = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "Mahakal777-art/marathi-design-studio")
ACTIONS_TOKEN = os.environ.get("GATE6_ACTIONS_TOKEN", "")
REQUESTERS_PER_ROUND = 20


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def run_value() -> str:
    require(RUN_ID.isdigit(), "GITHUB_RUN_ID is not available")
    return RUN_ID


def identity(label: str) -> dict[str, str]:
    run = run_value()
    seed = f"marathi-design-studio-gate6:{run}:{label}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    key = hashlib.sha256(("idempotency:" + seed).encode("utf-8")).hexdigest()[:32]
    owner_token = hashlib.sha256(("owner-token:" + seed).encode("utf-8")).hexdigest()
    phone_digits = "9" + "".join(str(int(char, 16) % 10) for char in digest[:9])
    return {
        "label": label,
        "key": key,
        "owner_token": owner_token,
        "phone": phone_digits,
        "business_name": f"MDS-GATE6-{run}-{label}",
        "headline": f"GATE6 {label} synthetic concurrency verification",
    }


def payload_for(label: str, altered: bool = False) -> dict[str, Any]:
    item = identity(label)
    headline = item["headline"] + (" ALTERED" if altered else "")
    return {
        "owner_token": item["owner_token"],
        "business": {
            "name": item["business_name"],
            "owner": "Synthetic GATE6 QA",
            "phone": item["phone"],
            "address": "Maharashtra QA test record",
            "hours": "10:00-18:00",
        },
        "offer": {
            "headline": headline,
            "description": "Synthetic GATE6 concurrency test. Not a customer offer.",
            "price": "99",
            "discount": "QA only",
            "validity": "7 days",
            "template_id": "retail-new-stock",
        },
    }


def idem_labels() -> list[str]:
    return ["R1", "R2", "R3", "RETRY"]


def d1_query(sql: str, params: list[str] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    require(bool(ACCOUNT_ID and CF_TOKEN), "Cloudflare D1 verification credentials are not configured")
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/d1/database/{DB_ID}/query"
    data = json.dumps({"sql": sql, "params": params or []}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": "Bearer " + CF_TOKEN,
            "Content-Type": "application/json",
            "User-Agent": "MDS-GATE6-D1-verifier/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"D1 query returned HTTP {error.code}: {detail}") from error
    result = json.loads(body.decode("utf-8"))
    require(result.get("success") is True, "Cloudflare D1 query failed")
    rows = result.get("result") or []
    require(len(rows) == 1 and rows[0].get("success") is True, "D1 query did not return one successful statement result")
    return rows[0].get("results") or [], rows[0].get("meta") or {}


def make_http_request(payload: dict[str, Any], key: str, round_number: int, participant: str) -> tuple[int, dict[str, Any], str]:
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Origin": ORIGIN,
        "User-Agent": "MDS-GATE6-live-idempotency/1.0",
        "Idempotency-Key": key,
        "X-Gate6-Run-Id": run_value(),
        "X-Gate6-Round": str(round_number),
        "X-Gate6-Participant": participant,
    }
    request = urllib.request.Request(BASE + "/api/offers", data=body, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    parsed: dict[str, Any]
    try:
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            parsed = {"_body": parsed}
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = {"_body": raw.decode("utf-8", "replace")[:500]}
    return status, parsed, hashlib.sha256(body).hexdigest()


def wait_for_concurrent_matrix(round_number: int) -> None:
    require(bool(ACTIONS_TOKEN), "GATE6_ACTIONS_TOKEN is missing; cannot synchronize the 20 independent runners")
    endpoint = f"{API_ROOT}/repos/{REPOSITORY}/actions/runs/{run_value()}/jobs?per_page=100"
    prefix = f"GATE6 offer request round {round_number} participant "
    deadline = time.monotonic() + 300
    last_count = 0
    while time.monotonic() < deadline:
        request = urllib.request.Request(
            endpoint,
            headers={
                "Authorization": "Bearer " + ACTIONS_TOKEN,
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "MDS-GATE6-matrix-barrier/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            jobs = json.loads(response.read().decode("utf-8")).get("jobs", [])
        active = {
            job.get("name", "")
            for job in jobs
            if job.get("name", "").startswith(prefix) and job.get("status") == "in_progress"
        }
        last_count = len(active)
        if last_count >= REQUESTERS_PER_ROUND:
            print(f"PASS [GitHub-hosted independent runners] round {round_number}: all 20 participants reached the barrier")
            return
        time.sleep(2)
    raise RuntimeError(
        f"Concurrency barrier timed out for round {round_number}: only {last_count}/{REQUESTERS_PER_ROUND} participants were active"
    )


def request_round(round_number: int, participant: int) -> None:
    item = identity(f"R{round_number}")
    artifact = Path("artifacts") / f"gate6-round-{round_number}-participant-{participant}.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "round": round_number,
        "participant": participant,
        "key": item["key"],
        "barrier": False,
        "body_sha256": None,
        "attempts": [],
        "final_status": None,
        "final_body": None,
        "error": None,
    }
    try:
        wait_for_concurrent_matrix(round_number)
        record["barrier"] = True
        payload = payload_for(f"R{round_number}")
        body_sha = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        record["body_sha256"] = body_sha
        last_status = None
        last_body = None
        for attempt in range(1, 7):
            status, parsed, _ = make_http_request(payload, item["key"], round_number, str(participant))
            record["attempts"].append({"status": status, "body": parsed})
            last_status, last_body = status, parsed
            if status != 409 or "already in progress" not in str(parsed.get("error", "")).lower():
                break
            time.sleep(0.25 * attempt)
        record["final_status"] = last_status
        record["final_body"] = last_body
    except Exception as error:  # The finalizer still runs and removes any partial D1 records.
        record["error"] = f"{type(error).__name__}: {str(error)[:500]}"
    artifact.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")
    print(f"Recorded round {round_number} participant {participant}; final status={record['final_status']!r}")


def preflight() -> None:
    keys = [identity(label)["key"] for label in idem_labels()]
    names = [identity(label)["business_name"] for label in idem_labels()]
    phones = [identity(label)["phone"] for label in idem_labels()]
    placeholders = ",".join("?" for _ in keys)
    existing_keys, _ = d1_query(
        f"SELECT idempotency_key FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key IN ({placeholders})",
        keys,
    )
    require(not existing_keys, "test idempotency keys already exist; refusing to overwrite existing data")
    existing_businesses, _ = d1_query(
        f"SELECT id,name,phone_e164 FROM businesses WHERE name IN ({placeholders}) OR phone_e164 IN ({placeholders})",
        names + phones,
    )
    require(not existing_businesses, "synthetic business marker or phone already exists; refusing to reuse it")
    rows, meta = d1_query("SELECT 1 AS d1_ready")
    require(rows and rows[0].get("d1_ready") == 1 and int(meta.get("rows_written", 0)) == 0, "preview D1 is readable without writing")
    print("PASS [deployed Worker + remote preview D1] GATE-6 preflight is collision-free; no D1 rows written")


def verify_round(round_number: int, artifact_dir: Path) -> dict[str, Any]:
    files = sorted(artifact_dir.glob(f"gate6-round-{round_number}-participant-*.json"))
    require(len(files) == REQUESTERS_PER_ROUND, f"round {round_number} produced {len(files)}/{REQUESTERS_PER_ROUND} response artifacts")
    records = [json.loads(path.read_text(encoding="utf-8")) for path in files]
    require(all(record.get("barrier") is True for record in records), f"round {round_number}: all 20 participants crossed the concurrency barrier")
    require(all(not record.get("error") for record in records), f"round {round_number}: no runner/network errors")
    require(all(record.get("final_status") in (200, 201) for record in records), f"round {round_number}: every final response was HTTP 200 or 201")
    fingerprints = {record.get("body_sha256") for record in records}
    require(len(fingerprints) == 1 and None not in fingerprints, f"round {round_number}: all 20 POST payloads were byte-identical")
    initial_statuses = [record["attempts"][0]["status"] for record in records if record.get("attempts")]
    require(len(initial_statuses) == 20, f"round {round_number}: all 20 initial requests were sent")
    require(initial_statuses.count(201) == 1, f"round {round_number}: exactly one initial request created the offer")
    require(all(status in (200, 201, 409) for status in initial_statuses), f"round {round_number}: no rate-limit or unexpected HTTP status")
    responses = [record["final_body"] for record in records]
    canonical = responses[0]
    require(isinstance(canonical, dict) and re.fullmatch(r"[a-f0-9]{32}", str(canonical.get("slug", ""))), f"round {round_number}: canonical response includes a 32-hex slug")
    require(all(response == canonical for response in responses), f"round {round_number}: all final response bodies are identical")
    item = identity(f"R{round_number}")
    idem_rows, _ = d1_query(
        "SELECT idempotency_key,resource_id,response_json FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
        [item["key"]],
    )
    require(len(idem_rows) == 1, f"round {round_number}: exactly one D1 idempotency row")
    idem = idem_rows[0]
    require(idem["idempotency_key"] == item["key"], f"round {round_number}: D1 idempotency key matches")
    require(json.loads(idem["response_json"]) == canonical, f"round {round_number}: D1 cached response equals all HTTP responses")
    offer_rows, _ = d1_query(
        "SELECT id,business_id,slug,headline,state FROM offers WHERE id=?",
        [idem["resource_id"]],
    )
    require(len(offer_rows) == 1, f"round {round_number}: exactly one offer row created")
    offer = offer_rows[0]
    require(offer["slug"] == canonical["slug"] and offer["headline"] == item["headline"] and offer["state"] == "published",
            f"round {round_number}: D1 offer matches the successful response and synthetic payload")
    business_rows, _ = d1_query(
        "SELECT id,name,phone_e164 FROM businesses WHERE id=?",
        [offer["business_id"]],
    )
    require(len(business_rows) == 1, f"round {round_number}: exactly one business row created")
    business = business_rows[0]
    require(business["name"] == item["business_name"] and business["phone_e164"] == "+" + item["phone"],
            f"round {round_number}: D1 business matches the synthetic marker")
    by_phone, _ = d1_query("SELECT id FROM businesses WHERE phone_e164=?", ["+" + item["phone"]])
    offers_for_business, _ = d1_query("SELECT id FROM offers WHERE business_id=?", [offer["business_id"]])
    assets, _ = d1_query("SELECT id FROM offer_assets WHERE offer_id=?", [offer["id"]])
    audits, _ = d1_query(
        "SELECT id FROM audit_events WHERE entity_type='offer' AND entity_id=?",
        [offer["id"]],
    )
    require(len(by_phone) == 1 and len(offers_for_business) == 1, f"round {round_number}: D1 confirms exactly one business and one offer for the test identity")
    require(len(assets) == 1 and len(audits) == 1, f"round {round_number}: one generated asset and one publish audit row")
    print(f"PASS [live Worker version 33 + remote mds-model3-preview D1] round {round_number}: 20 concurrent identical requests -> 1 business + 1 offer")
    return {"label": f"R{round_number}", "key": item["key"], "resource_id": idem["resource_id"], "offer_id": offer["id"], "business_id": business["id"], "slug": offer["slug"]}


def delete_exact(sql: str, params: list[str], expected_max: int | None = None) -> int:
    _, meta = d1_query(sql, params)
    changes = int(meta.get("changes", 0))
    if expected_max is not None:
        require(changes <= expected_max, "cleanup changed no more than the exact selected test row count")
    return changes


def cleanup_test_keys(labels: list[str]) -> None:
    errors: list[str] = []
    for label in labels:
        item = identity(label)
        try:
            rows, _ = d1_query(
                "SELECT scope,idempotency_key,resource_id FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
                [item["key"]],
            )
            for idem in rows:
                resource_id = str(idem["resource_id"])
                offers, _ = d1_query("SELECT id,business_id FROM offers WHERE id=?", [resource_id])
                for offer in offers:
                    offer_id, business_id = str(offer["id"]), str(offer["business_id"])
                    businesses, _ = d1_query("SELECT id,name,phone_e164 FROM businesses WHERE id=?", [business_id])
                    require(len(businesses) == 1, f"cleanup {label}: business ID exists")
                    business = businesses[0]
                    require(
                        business["name"] == item["business_name"] and business["phone_e164"] == "+" + item["phone"],
                        f"cleanup {label}: refusing any business not matching this test's exact marker and phone",
                    )
                    assets, _ = d1_query("SELECT id FROM offer_assets WHERE offer_id=?", [offer_id])
                    events, _ = d1_query("SELECT event_id FROM offer_events WHERE offer_id=?", [offer_id])
                    metrics, _ = d1_query("SELECT event_day FROM daily_offer_metrics WHERE offer_id=?", [offer_id])
                    audits, _ = d1_query(
                        "SELECT id FROM audit_events WHERE entity_type='offer' AND entity_id=?",
                        [offer_id],
                    )
                    for row in assets:
                        delete_exact("DELETE FROM offer_assets WHERE id=? AND offer_id=?", [str(row["id"]), offer_id], 1)
                    for row in events:
                        delete_exact("DELETE FROM offer_events WHERE event_id=? AND offer_id=?", [str(row["event_id"]), offer_id], 1)
                    for row in metrics:
                        delete_exact("DELETE FROM daily_offer_metrics WHERE offer_id=? AND event_day=?", [offer_id, str(row["event_day"])], 1)
                    for row in audits:
                        delete_exact(
                            "DELETE FROM audit_events WHERE id=? AND entity_type='offer' AND entity_id=?",
                            [str(row["id"]), offer_id],
                            1,
                        )
                    delete_exact("DELETE FROM offers WHERE id=? AND business_id=?", [offer_id, business_id], 1)
                    delete_exact(
                        "DELETE FROM businesses WHERE id=? AND name=? AND phone_e164=?",
                        [business_id, item["business_name"], "+" + item["phone"]],
                        1,
                    )
                delete_exact(
                    "DELETE FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=? AND resource_id=?",
                    [item["key"], resource_id],
                    1,
                )
        except Exception as error:
            errors.append(f"{label}: {type(error).__name__}: {str(error)[:300]}")
    for label in labels:
        item = identity(label)
        checks = [
            ("SELECT id FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?", [item["key"]]),
            ("SELECT id FROM businesses WHERE name=? AND phone_e164=?", [item["business_name"], "+" + item["phone"]]),
        ]
        for sql, params in checks:
            try:
                rows, _ = d1_query(sql, params)
                require(not rows, f"cleanup verified: no remaining {label} test records")
            except Exception as error:
                errors.append(f"{label} residual check: {type(error).__name__}: {str(error)[:300]}")
    if errors:
        raise RuntimeError("GATE6 cleanup incomplete: " + " | ".join(errors))
    print("PASS [remote preview D1] exact test offer/business/assets/audit/idempotency records removed and absence verified")
    print("NOTE: rate_limit_buckets are short-lived security counters and expire by their configured TTL; they are not deleted without their secret-salted exact keys.")


def finalize(artifact_dir: Path) -> None:
    test_error: Exception | None = None
    verified: list[dict[str, Any]] = []
    try:
        round_results = [verify_round(number, artifact_dir) for number in (1, 2, 3)]
        verified = round_results
        # A different payload with round 3's existing key must replay the original
        # cached response, not create a second business or offer.
        round3 = identity("R3")
        canonical_rows, _ = d1_query(
            "SELECT response_json FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
            [round3["key"]],
        )
        original_response = json.loads(canonical_rows[0]["response_json"])
        status, changed, _ = make_http_request(payload_for("R3", altered=True), round3["key"], 3, "different-payload-probe")
        require(status == 200 and changed == original_response, "same idempotency key with a different payload replays the original response")
        offer_rows, _ = d1_query("SELECT id FROM offers WHERE business_id=?", [round_results[2]["business_id"]])
        business_rows, _ = d1_query("SELECT id FROM businesses WHERE id=?", [round_results[2]["business_id"]])
        require(len(offer_rows) == 1 and len(business_rows) == 1, "different-payload replay created no extra business or offer")

        # A validation failure occurs before an idempotency reservation. Retrying
        # the corrected body with the same key must then succeed exactly once.
        retry_item = identity("RETRY")
        invalid_payload = payload_for("RETRY")
        invalid_payload["offer"]["headline"] = ""
        invalid_status, invalid_body, _ = make_http_request(invalid_payload, retry_item["key"], 4, "failed-request-probe")
        require(invalid_status == 400, f"first invalid request failed with HTTP 400 (got {invalid_status})")
        absent, _ = d1_query(
            "SELECT idempotency_key FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
            [retry_item["key"]],
        )
        require(not absent, "failed validation request did not reserve the idempotency key")
        retry_status, retry_body, _ = make_http_request(payload_for("RETRY"), retry_item["key"], 4, "failed-request-retry")
        require(retry_status == 201 and re.fullmatch(r"[a-f0-9]{32}", str(retry_body.get("slug", ""))),
                f"corrected retry with the same key created one offer (HTTP {retry_status})")
        retry_idem, _ = d1_query(
            "SELECT resource_id,response_json FROM idempotency_keys WHERE scope='offer.create' AND idempotency_key=?",
            [retry_item["key"]],
        )
        require(len(retry_idem) == 1 and json.loads(retry_idem[0]["response_json"]) == retry_body,
                "retry after failed request created exactly one cached D1 idempotency record")
        retry_offer, _ = d1_query("SELECT id,business_id,slug FROM offers WHERE id=?", [retry_idem[0]["resource_id"]])
        require(len(retry_offer) == 1 and retry_offer[0]["slug"] == retry_body["slug"],
                "retry after failure created exactly one offer row")
        retry_business, _ = d1_query("SELECT id,name,phone_e164 FROM businesses WHERE id=?", [retry_offer[0]["business_id"]])
        require(len(retry_business) == 1 and retry_business[0]["name"] == retry_item["business_name"],
                "retry after failure created exactly one synthetic business row")
        verified.append({"label": "RETRY", "key": retry_item["key"], "resource_id": retry_idem[0]["resource_id"]})
    except Exception as error:
        test_error = error
        print(f"FAIL GATE6 live verification: {type(error).__name__}: {str(error)[:1000]}")
    finally:
        try:
            cleanup_test_keys(idem_labels())
        except Exception as cleanup_error:
            if test_error is None:
                test_error = cleanup_error
            print(f"FAIL GATE6 exact cleanup: {type(cleanup_error).__name__}: {str(cleanup_error)[:1000]}")
    if test_error:
        raise test_error
    print("GATE-6 LIVE OFFER IDEMPOTENCY PASS: 3 rounds x 20 concurrent requests, mismatch-payload replay, failed-request retry, exact D1 cleanup")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("preflight")
    request_parser = sub.add_parser("request")
    request_parser.add_argument("--round", type=int, choices=(1, 2, 3), required=True)
    request_parser.add_argument("--participant", type=int, choices=range(1, REQUESTERS_PER_ROUND + 1), required=True)
    finalize_parser = sub.add_parser("finalize")
    finalize_parser.add_argument("--artifact-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "preflight":
        preflight()
    elif args.command == "request":
        request_round(args.round, args.participant)
    elif args.command == "finalize":
        finalize(args.artifact_dir)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"GATE6 ERROR: {type(error).__name__}: {str(error)[:1000]}", file=sys.stderr)
        raise SystemExit(1)
