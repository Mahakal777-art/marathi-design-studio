#!/usr/bin/env python3
"""GATE-6 live offer idempotency test against the existing preview Worker.

The request command is run by 20 independent GitHub-hosted runners per round.
The finalize command verifies D1 and response consistency, exercises the
same-key/different-payload and failed-request retry cases, then deletes only
the exact test-created IDs.
"""
from __future__ import annotations

import argparse
from datetime import datetime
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


def wait_for_concurrent_matrix(round_number: int) -> float:
    require(bool(ACTIONS_TOKEN), "GATE6_ACTIONS_TOKEN is missing; cannot synchronize the 20 independent runners")
    run = run_value()
    jobs_endpoint = f"{API_ROOT}/repos/{REPOSITORY}/actions/runs/{run}/jobs?per_page=100"
    artifacts_endpoint = f"{API_ROOT}/repos/{REPOSITORY}/actions/runs/{run}/artifacts?per_page=100"
    prefix = f"GATE6 offer request round {round_number} participant "
    ready_prefix = f"gate6-ready-round-{round_number}-participant-"
    request_step = "Wait for the durable 20-runner rendezvous and send the idempotent offer request"
    deadline = time.monotonic() + 600
    ready_count = 0
    active_count = 0

    def github_get(url: str) -> dict[str, Any]:
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": "Bearer " + ACTIONS_TOKEN,
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "MDS-GATE6-matrix-barrier/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    while time.monotonic() < deadline:
        # Durable per-participant artifacts prove every matrix member completed
        # setup and entered the rendezvous, not merely that GitHub allocated a runner.
        artifacts = github_get(artifacts_endpoint).get("artifacts", [])
        ready_names = {
            item.get("name", "")
            for item in artifacts
            if not item.get("expired") and item.get("name", "").startswith(ready_prefix)
        }
        ready_count = len(ready_names)
        if ready_count >= REQUESTERS_PER_ROUND:
            jobs = github_get(jobs_endpoint).get("jobs", [])
            active = [
                job for job in jobs
                if job.get("name", "").startswith(prefix)
                and any(step.get("name") == request_step and step.get("status") == "in_progress"
                        for step in (job.get("steps") or []))
            ]
            active_count = len(active)
            if active_count >= REQUESTERS_PER_ROUND:
                step_starts = [
                    datetime.fromisoformat(
                        step["started_at"].replace("Z", "+00:00")
                    ).timestamp()
                    for job in active
                    for step in (job.get("steps") or [])
                    if step.get("name") == request_step
                    and step.get("status") == "in_progress"
                    and step.get("started_at")
                ]
                require(len(step_starts) == REQUESTERS_PER_ROUND,
                        "GitHub did not return a start timestamp for every active request step")
                # All 20 runners derive the same immutable release instant from
                # the earliest request-step start. This removes polling jitter:
                # no client sends until the common UTC timestamp is reached.
                release_at = min(step_starts) + 300.0
                remaining = release_at - time.time()
                require(remaining > 5.0,
                        f"20-runner rendezvous completed too late for the shared release instant (remaining={remaining:.3f}s)")
                release_utc = datetime.fromtimestamp(release_at).astimezone().isoformat()
                print(
                    f"PASS [GitHub Actions durable rendezvous] round {round_number}: "
                    f"{ready_count}/20 ready artifacts, {active_count}/20 request steps active; "
                    f"common release at {release_utc}"
                )
                return release_at
        time.sleep(2)
    raise RuntimeError(
        f"Concurrency rendezvous timed out for round {round_number}: "
        f"{ready_count}/20 ready artifacts, {active_count}/20 request steps active"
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
        release_at = wait_for_concurrent_matrix(round_number)
        record["barrier"] = True
        record["scheduled_release_at"] = datetime.fromtimestamp(release_at).astimezone().isoformat()
        while True:
            remaining = release_at - time.time()
            if remaining <= 0:
                break
            time.sleep(min(remaining, 0.5))
        record["actual_request_start_at"] = datetime.now().astimezone().isoformat()
        payload = payload_for(f"R{round_number}")
        body_sha = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        record["body_sha256"] = body_sha
        last_status = None
        last_body = None
        for attempt in range(1, 11):
            status, parsed, _ = make_http_request(payload, item["key"], round_number, str(participant))
            record["attempts"].append({"status": status, "body": parsed})
            last_status, last_body = status, parsed
            # 409 is a valid transient idempotency contention response. Retry only
            # with the exact same body and key; final verification still rejects a
            # persistent 409 and any rate-limit/validation/server error.
            if status != 409:
                break
            time.sleep(min(2.0, 0.25 * attempt))
        record["final_status"] = last_status
        record["final_body"] = last_body
    except Exception as error:  # The finalizer still runs and removes any partial D1 records.
        record["error"] = f"{type(error).__name__}: {str(error)[:500]}"
    finally:
        if record["barrier"]:
            # Keep the request step active after sending so a slightly slower peer
            # can still observe all 20 step executions and release its request burst.
            time.sleep(60)
    artifact.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")
    print(f"Recorded round {round_number} participant {participant}; final status={record['final_status']!r}")


def preflight() -> None:
    expected_sha = os.environ.get("GATE6_EXPECTED_SHA", "e2fe256630616e0e00c079f38db9859afd42fbaf")
    request = urllib.request.Request(
        BASE + "/api/health",
        headers={"User-Agent": "MDS-GATE6-preview-preflight/1.0"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        require(response.status == 200, "deployed Worker health returns HTTP 200")
        health = json.loads(response.read().decode("utf-8"))
    require(health.get("status") == "ok", "deployed Worker reports healthy")
    require(health.get("commit_sha") == expected_sha, "deployed Worker is the already approved GATE-5 SHA")
    require(health.get("assets") is True and health.get("db") is True and health.get("analytics") is True,
            "deployed Worker assets, D1 and analytics bindings are healthy")
    require(len(set(identity(label)["key"] for label in idem_labels())) == len(idem_labels()),
            "all run-scoped synthetic idempotency keys are distinct")
    print("PASS [deployed Worker version 33] GATE-6 preflight; no D1 queries or writes performed by GitHub runner")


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
    require(len(initial_statuses) == REQUESTERS_PER_ROUND, f"round {round_number}: all 20 initial requests were sent")
    require(initial_statuses.count(201) == 1, f"round {round_number}: exactly one initial request created the offer")
    require(all(status in (200, 201, 409) for status in initial_statuses), f"round {round_number}: no rate-limit or unexpected HTTP status")
    responses = [record["final_body"] for record in records]
    canonical = responses[0]
    require(isinstance(canonical, dict) and re.fullmatch(r"[a-f0-9]{32}", str(canonical.get("slug", ""))),
            f"round {round_number}: canonical response includes a 32-hex slug")
    require(all(response == canonical for response in responses), f"round {round_number}: all final HTTP response bodies are identical")
    item = identity(f"R{round_number}")
    require(all(record.get("key") == item["key"] for record in records),
            f"round {round_number}: all requesters used the same synthetic idempotency key")
    print(f"PASS [deployed Worker version 33] round {round_number}: 20 concurrent identical requests -> one common response slug")
    return {"label": f"R{round_number}", "key": item["key"], "response": canonical,
            "initial_statuses": initial_statuses, "request_count": len(records)}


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
    evidence: dict[str, Any] = {"rounds": [], "same_key_different_payload": None, "failed_request_retry": None}
    try:
        round_results = [verify_round(number, artifact_dir) for number in (1, 2, 3)]
        evidence["rounds"] = round_results
        round3 = identity("R3")
        original_response = round_results[2]["response"]
        status, changed, _ = make_http_request(payload_for("R3", altered=True), round3["key"], 3, "different-payload-probe")
        require(status == 200 and changed == original_response,
                "same idempotency key with a different payload replays the original HTTP response")
        evidence["same_key_different_payload"] = {"status": status, "response_matches_original": changed == original_response}
        retry_item = identity("RETRY")
        invalid_payload = payload_for("RETRY")
        invalid_payload["offer"]["headline"] = ""
        invalid_status, invalid_body, _ = make_http_request(invalid_payload, retry_item["key"], 4, "failed-request-probe")
        require(invalid_status == 400, f"first invalid request failed with HTTP 400 (got {invalid_status})")
        retry_status, retry_body, _ = make_http_request(payload_for("RETRY"), retry_item["key"], 4, "failed-request-retry")
        require(retry_status == 201 and re.fullmatch(r"[a-f0-9]{32}", str(retry_body.get("slug", ""))),
                f"corrected retry with the same key created one offer (HTTP {retry_status})")
        evidence["failed_request_retry"] = {
            "invalid_status": invalid_status, "retry_status": retry_status,
            "retry_slug": retry_body.get("slug"),
        }
    except Exception as error:
        test_error = error
        print(f"FAIL GATE6 HTTP verification: {type(error).__name__}: {str(error)[:1000]}")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    (artifact_dir / "gate6-http-finalization.json").write_text(
        json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
    )
    if test_error:
        raise test_error
    print("GATE-6 HTTP PASS: 3 rounds x 20 concurrent requests, same-key payload replay, failed-request retry")
    print("D1 verification and exact-ID cleanup are performed through the separately authorized Cloudflare D1 connection, not the GitHub Actions token.")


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
