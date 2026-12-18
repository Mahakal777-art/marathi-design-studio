#!/usr/bin/env python3
"""One-off live GATE-6 payload-binding probe; never starts or repeats concurrency rounds."""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, urllib.error, urllib.request
from pathlib import Path
from typing import Any

BASE_URL = os.environ.get("GATE6_BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev").rstrip("/")
RUN_ID = os.environ.get("GITHUB_RUN_ID", "local")
RUN_ATTEMPT = os.environ.get("GITHUB_RUN_ATTEMPT", "1")

def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)

def identity(kind: str) -> dict[str, str]:
    seed = f"marathi-design-studio-gate6-payload-probe:{kind}:{RUN_ID}:{RUN_ATTEMPT}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return {
        "key": hashlib.sha256(("idempotency:" + seed).encode("utf-8")).hexdigest()[:32],
        "owner_token": hashlib.sha256(("owner-token:" + seed).encode("utf-8")).hexdigest(),
        "phone": "9" + "".join(str(int(char, 16) % 10) for char in digest[:9]),
        "business_name": f"MDS-GATE6-{kind}-{RUN_ID}-{RUN_ATTEMPT}",
    }

def payload_for(item: dict[str, str], altered: bool = False) -> dict[str, Any]:
    return {
        "owner_token": item["owner_token"],
        "business": {
            "name": item["business_name"], "owner": "Synthetic GATE6 payload test",
            "phone": item["phone"], "address": "Maharashtra QA test record", "hours": "10:00-18:00",
        },
        "offer": {
            "headline": "GATE6 payload binding baseline" + (" CHANGED" if altered else ""),
            "description": "Synthetic test only. Not a customer offer.",
            "price": "99", "discount": "QA only", "validity": "7 days",
            "template_id": "retail-new-stock",
        },
    }

def post(payload: dict[str, Any], key: str) -> tuple[int, dict[str, Any]]:
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        BASE_URL + "/api/offers", data=body, method="POST",
        headers={
            "Content-Type": "application/json", "Origin": BASE_URL,
            "User-Agent": "MDS-GATE6-payload-binding-probe/1.0", "Idempotency-Key": key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    try:
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            parsed = {"body": parsed}
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = {"body": raw.decode("utf-8", "replace")[:500]}
    return status, parsed

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="artifacts/gate6-payload-probe.json")
    args = parser.parse_args()

    primary = identity("PAYLOAD")
    retry_item = identity("FAILED-RETRY")
    original = payload_for(primary)
    changed = payload_for(primary, altered=True)
    retry_valid = payload_for(retry_item)
    retry_invalid = payload_for(retry_item)
    retry_invalid["offer"]["headline"] = ""

    records = [
        {
            "test": "same-key-different-payload",
            "idempotency_key": primary["key"],
            "business_name": primary["business_name"],
            "phone_e164": "+91" + primary["phone"],
            "slug": None,
        },
        {
            "test": "failed-request-retry",
            "idempotency_key": retry_item["key"],
            "business_name": retry_item["business_name"],
            "phone_e164": "+91" + retry_item["phone"],
            "slug": None,
        },
    ]
    evidence: dict[str, Any] = {
        "result": "IN_PROGRESS",
        "worker_base_url": BASE_URL,
        "github_run_id": RUN_ID,
        "github_run_attempt": RUN_ATTEMPT,
        "records": records,
        "tests": {},
        "cleanup_required": True,
        "note": "A companion exact-ID D1 cleanup runs even when this probe fails.",
    }
    output = Path(args.output)

    def save() -> None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    try:
        # Persist exact identities before the first network request so cleanup
        # evidence still exists if the request fails or its response is lost.
        save()
        first_status, first_body = post(original, primary["key"])
        evidence["tests"]["baseline"] = {"status": first_status, "response": first_body}
        if first_status in (200, 201) and re.fullmatch(r"[a-f0-9]{32}", str(first_body.get("slug", ""))):
            records[0]["slug"] = first_body["slug"]
        save()
        require(first_status == 201, f"baseline request must create one offer with HTTP 201; got {first_status}: {first_body}")

        replay_status, replay_body = post(original, primary["key"])
        evidence["tests"]["same_payload_replay"] = {
            "status": replay_status,
            "response_identical": replay_body == first_body,
        }
        save()
        require(replay_status == 200 and replay_body == first_body, f"same-payload retry must replay identically with HTTP 200; got {replay_status}")

        mismatch_status, mismatch_body = post(changed, primary["key"])
        evidence["tests"]["changed_payload_same_key"] = {
            "status": mismatch_status,
            "response": mismatch_body,
        }
        save()
        require(mismatch_status in (409, 422), f"changed payload with the same key must return HTTP 409 or 422; got {mismatch_status}: {mismatch_body}")

        final_status, final_body = post(original, primary["key"])
        evidence["tests"]["original_replay_after_mismatch"] = {
            "status": final_status,
            "response_identical": final_body == first_body,
        }
        save()
        require(final_status == 200 and final_body == first_body, "changed-payload rejection must leave original cached response unchanged")

        invalid_status, invalid_body = post(retry_invalid, retry_item["key"])
        evidence["tests"]["invalid_first_request"] = {
            "status": invalid_status,
            "response": invalid_body,
        }
        save()
        require(invalid_status == 400, f"invalid request must fail with HTTP 400 before reserving the key; got {invalid_status}: {invalid_body}")

        retry_status, retry_body = post(retry_valid, retry_item["key"])
        evidence["tests"]["valid_retry_after_400"] = {
            "status": retry_status,
            "response": retry_body,
        }
        if retry_status in (200, 201) and re.fullmatch(r"[a-f0-9]{32}", str(retry_body.get("slug", ""))):
            records[1]["slug"] = retry_body["slug"]
        save()
        require(retry_status == 201, f"corrected request with the same key must create one offer with HTTP 201; got {retry_status}: {retry_body}")

        retry_replay_status, retry_replay_body = post(retry_valid, retry_item["key"])
        evidence["tests"]["same_payload_replay_after_retry"] = {
            "status": retry_replay_status,
            "response_identical": retry_replay_body == retry_body,
        }
        save()
        require(retry_replay_status == 200 and retry_replay_body == retry_body, "successful corrected request must subsequently replay identically with HTTP 200")

        evidence["result"] = "PASS"
        save()
        print(json.dumps(evidence, ensure_ascii=False, indent=2))
        return 0
    except Exception as error:
        evidence["result"] = "FAIL"
        evidence["error"] = f"{type(error).__name__}: {str(error)[:1000]}"
        save()
        raise


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FAIL GATE6 live payload/retry probe: {type(error).__name__}: {str(error)[:1000]}", file=sys.stderr)
        raise SystemExit(1)
