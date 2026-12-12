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

def identity() -> dict[str, str]:
    seed = f"marathi-design-studio-gate6-payload-probe:{RUN_ID}:{RUN_ATTEMPT}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return {
        "key": hashlib.sha256(("idempotency:" + seed).encode("utf-8")).hexdigest()[:32],
        "owner_token": hashlib.sha256(("owner-token:" + seed).encode("utf-8")).hexdigest(),
        "phone": "9" + "".join(str(int(char, 16) % 10) for char in digest[:9]),
        "business_name": f"MDS-GATE6-PAYLOAD-{RUN_ID}-{RUN_ATTEMPT}",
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
    item = identity()
    original, changed = payload_for(item), payload_for(item, altered=True)

    first_status, first_body = post(original, item["key"])
    require(first_status == 201, f"baseline offer must be created once with HTTP 201; got {first_status}: {first_body}")
    replay_status, replay_body = post(original, item["key"])
    require(replay_status == 200 and replay_body == first_body, f"same-payload retry must exactly replay with HTTP 200; got {replay_status}: {replay_body}")
    mismatch_status, mismatch_body = post(changed, item["key"])
    require(mismatch_status in (409, 422), f"changed payload with the same key must return 409 or 422; got {mismatch_status}: {mismatch_body}")
    final_status, final_body = post(original, item["key"])
    require(final_status == 200 and final_body == first_body, "original request must continue to replay unchanged after mismatch")
    require(re.fullmatch(r"[a-f0-9]{32}", str(first_body.get("slug", ""))) is not None, "baseline response must contain a 32-hex offer slug")

    evidence = {
        "result": "PASS", "worker_base_url": BASE_URL, "github_run_id": RUN_ID,
        "github_run_attempt": RUN_ATTEMPT, "idempotency_key": item["key"],
        "business_name": item["business_name"], "phone_e164": "+" + item["phone"],
        "baseline_status": first_status, "same_payload_replay_status": replay_status,
        "same_payload_replay_identical": replay_body == first_body,
        "changed_payload_status": mismatch_status, "changed_payload_response": mismatch_body,
        "original_replay_after_mismatch_status": final_status,
        "original_replay_after_mismatch_identical": final_body == first_body,
        "slug": first_body["slug"], "offer_url": first_body.get("url"),
        "poster_url": first_body.get("poster_url"),
        "note": "Perform read-only D1 verification and exact-ID cleanup separately through the authorized Cloudflare connection.",
    }
    output = Path(args.output); output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FAIL GATE-6 payload-binding probe: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1)
