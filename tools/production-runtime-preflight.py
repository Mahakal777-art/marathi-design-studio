#!/usr/bin/env python3
"""Read-only production parity/rollback preflight; performs no Cloudflare writes."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


API_BASE = "https://api.cloudflare.com/client/v4"
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
USER_AGENT = "MDS-production-runtime-preflight/1.0"
WORKER_HEALTH_USER_AGENT = USER_AGENT
HEALTH_DIAGNOSTIC_EVENT = "production_worker_health_http_error"
BUILD_INFO_DIAGNOSTIC_EVENT = "production_pages_build_info_http_error"
CLOUDFLARE_API_DIAGNOSTIC_EVENT = "cloudflare_api_http_error"
DEFAULT_DIAGNOSTIC_EVENT = "production_preflight_http_error"


class PreflightError(RuntimeError):
    pass


def _response_header(headers, name: str):
    if headers is None:
        return None
    getter = getattr(headers, "get", None)
    if callable(getter):
        value = getter(name)
        if value is not None:
            return value
    for key, value in headers.items():
        if str(key).lower() == name.lower():
            return value
    return None


def _redact_body_preview(body: bytes, secrets: tuple[str, ...] = ()) -> str:
    preview = body.decode("utf-8", errors="replace")[:200]
    for secret in secrets:
        if secret:
            preview = preview.replace(secret, "[redacted]")
    preview = re.sub(r"(?i)(Bearer\s+)[^\s\"']+", r"\1[redacted]", preview)
    preview = re.sub(
        r'(?i)("(?:token|access_token|api_token)"\s*:\s*")[^"]*(")',
        r"\1[redacted]\2",
        preview,
    )
    return preview


def log_http_error_diagnostic(
    event: str,
    status: int,
    headers,
    body: bytes,
    secrets: tuple[str, ...] = (),
) -> None:
    """Emit a bounded, secret-free diagnostic for any non-2xx response."""
    record = {
        "event": event,
        "status": status,
        "body_preview": _redact_body_preview(body, secrets),
        "server": _response_header(headers, "Server"),
        "cf-ray": _response_header(headers, "CF-Ray"),
    }
    print(json.dumps(record, ensure_ascii=False, separators=(",", ":")), file=sys.stderr)


def fetch_json(
    url: str,
    headers: dict[str, str] | None = None,
    diagnostic_event: str | None = None,
    secrets: tuple[str, ...] = (),
) -> dict:
    request_headers = dict(headers or {})
    request_headers["User-Agent"] = USER_AGENT
    request = Request(url, headers=request_headers, method="GET")
    event = diagnostic_event or DEFAULT_DIAGNOSTIC_EVENT
    try:
        with urlopen(request, timeout=30) as response:
            if not 200 <= response.status < 300:
                log_http_error_diagnostic(
                    event, response.status, response.headers, response.read(4096), secrets
                )
                raise PreflightError(f"GET {url} returned HTTP {response.status}.")
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        log_http_error_diagnostic(
            event, error.code, error.headers, error.read(4096), secrets
        )
        raise PreflightError(f"GET {url} returned HTTP {error.code}.") from error
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise PreflightError(f"GET {url} could not be verified: {type(error).__name__}.") from error
    if not isinstance(payload, dict):
        raise PreflightError(f"GET {url} returned a non-object response.")
    return payload


def fetch_worker_health(url: str) -> dict:
    return fetch_json(
        url,
        headers={"User-Agent": USER_AGENT},
        diagnostic_event=HEALTH_DIAGNOSTIC_EVENT,
    )


def fetch_pages_build_info(url: str) -> dict:
    return fetch_json(
        url,
        headers={"User-Agent": USER_AGENT},
        diagnostic_event=BUILD_INFO_DIAGNOSTIC_EVENT,
    )


def cloudflare_get(path: str, token: str) -> dict:
    payload = fetch_json(
        API_BASE + path,
        {
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        diagnostic_event=CLOUDFLARE_API_DIAGNOSTIC_EVENT,
        secrets=(token,),
    )
    if payload.get("success") is not True:
        codes = [str(item.get("code", "unknown")) for item in payload.get("errors", [])]
        raise PreflightError("Cloudflare API read failed; error codes: " + ", ".join(codes))
    return payload


def _result(payload: dict, label: str):
    if payload.get("success") is not True or "result" not in payload:
        raise PreflightError(label + " API response is incomplete.")
    return payload["result"]


def verify_runtime_snapshot(snapshot: dict) -> dict:
    worker_deployments = _result(snapshot["worker_deployments"], "Worker deployments")
    deployments = worker_deployments.get("deployments") or []
    if not deployments:
        raise PreflightError("No active production Worker deployment was returned.")
    # Cloudflare guarantees that the first deployment listed is the latest
    # deployment actively serving production traffic.
    active_deployment = deployments[0]
    versions = active_deployment.get("versions") or []
    if len(versions) != 1 or versions[0].get("percentage") != 100:
        raise PreflightError("Production Worker is not serving exactly one version at 100% traffic.")
    version_id = versions[0].get("version_id", "")
    if not version_id:
        raise PreflightError("Active production Worker version ID is missing.")

    version_result = _result(snapshot["worker_version"], "Worker version")
    bindings = version_result.get("resources", {}).get("bindings") or []
    by_name = {binding.get("name"): binding for binding in bindings}
    build_binding = by_name.get("BUILD_SHA")
    if not build_binding or build_binding.get("type") != "plain_text":
        raise PreflightError("Active production Worker has no readable BUILD_SHA variable.")
    worker_sha = str(build_binding.get("text", ""))
    if not SHA_PATTERN.fullmatch(worker_sha):
        raise PreflightError("Active production Worker BUILD_SHA is not a full Git SHA.")

    required_bindings = {
        "ASSETS": "assets",
        "DB": "d1",
        "ANALYTICS_QUEUE": "queue",
    }
    for name, kind in required_bindings.items():
        if by_name.get(name, {}).get("type") != kind:
            raise PreflightError("Active production Worker binding is missing or has the wrong type: " + name)
    if by_name["DB"].get("database_id") != "f5c0b6a8-bfa3-446e-8784-1800bb5dd55a":
        raise PreflightError("Production DB binding is not the dedicated mds-prod database.")
    if by_name["ANALYTICS_QUEUE"].get("queue_name") != "mds-prod-analytics":
        raise PreflightError("Active production Worker analytics queue is not the dedicated production queue.")

    payment_binding = by_name.get("PAYMENTS_ENABLED")
    if not payment_binding or payment_binding.get("type") != "plain_text" or str(payment_binding.get("text", "")).lower() != "false":
        raise PreflightError("Production PAYMENTS_ENABLED must remain explicitly false until separately approved.")

    health = snapshot["worker_health"]
    if health.get("status") != "ok":
        raise PreflightError("Production Worker health is not ok.")
    if any(health.get(key) is not True for key in ("assets", "db", "analytics")):
        raise PreflightError("Production Worker ASSETS, D1 or analytics health is not true.")
    if health.get("payments_enabled") is True:
        raise PreflightError("Production payment acceptance is unexpectedly enabled.")
    if health.get("commit_sha") != worker_sha:
        raise PreflightError("Production Worker health SHA does not match its active version BUILD_SHA.")

    pages_result = _result(snapshot["pages_deployments"], "Pages deployments")
    if not isinstance(pages_result, list):
        raise PreflightError("Production Pages deployment list is not an array.")
    successful = [
        deployment for deployment in pages_result
        if deployment.get("environment") == "production"
        and deployment.get("is_skipped") is not True
        and deployment.get("latest_stage", {}).get("status") == "success"
        and deployment.get("deployment_trigger", {}).get("metadata", {}).get("branch") == "main"
    ]
    if not successful:
        raise PreflightError("No successful main-branch production Pages deployment is available.")

    pages_project_result = _result(snapshot["pages_project"], "Pages project")
    canonical_deployment = pages_project_result.get("canonical_deployment")
    if not isinstance(canonical_deployment, dict) or not canonical_deployment.get("id"):
        raise PreflightError("Production Pages canonical deployment is missing.")
    current_pages_deployment_id = str(canonical_deployment["id"])
    current_pages_deployment = next(
        (
            deployment for deployment in successful
            if deployment.get("id") == current_pages_deployment_id
        ),
        None,
    )
    if current_pages_deployment is None:
        raise PreflightError(
            "Active production Pages canonical deployment is not a successful main-branch production deployment."
        )
    current_pages_sha = current_pages_deployment.get("deployment_trigger", {}).get("metadata", {}).get("commit_hash", "")
    if not SHA_PATTERN.fullmatch(str(current_pages_sha)):
        raise PreflightError("Active production Pages canonical deployment identity is incomplete.")

    pages_info = snapshot["pages_build_info"]
    pages_sha = pages_info.get("commit_sha")
    pages_mode = pages_info.get("mode")
    legacy_matching_build_info = (
        pages_mode is None
        and set(pages_info) == {"commit_sha"}
        and pages_sha == worker_sha
    )
    if pages_mode != "production" and not legacy_matching_build_info:
        raise PreflightError("Production Pages build-info mode is not production.")
    if not SHA_PATTERN.fullmatch(str(pages_sha or "")):
        raise PreflightError("Production Pages build-info SHA is invalid.")
    if pages_sha != current_pages_sha:
        raise PreflightError("Live Pages build-info SHA does not match the active production Pages canonical deployment.")

    # A live Page/Worker mismatch is recoverable only when the active Worker has
    # a known successful Pages deployment with the same SHA to use for rollback.
    matching_rollback_pages = [
        deployment for deployment in successful
        if deployment.get("deployment_trigger", {}).get("metadata", {}).get("commit_hash") == worker_sha
    ]
    if not matching_rollback_pages:
        raise PreflightError(
            "No successful main-branch Pages deployment matches the active production Worker SHA; "
            "there is no verified paired rollback baseline."
        )
    rollback_pages = max(matching_rollback_pages, key=lambda item: item.get("created_on", ""))
    rollback_pages_id = rollback_pages.get("id", "")
    if not rollback_pages_id:
        raise PreflightError("Paired Pages rollback deployment ID is missing.")

    return {
        "baseline_sha": worker_sha,
        "worker_version_id": version_id,
        "pages_deployment_id": rollback_pages_id,
        "current_pages_deployment_id": current_pages_deployment_id,
        "current_pages_sha": current_pages_sha,
        "current_pair_status": "MATCH" if current_pages_sha == worker_sha else "MISMATCH_WITH_VERIFIED_PAIRED_ROLLBACK",
        "payments_enabled": False,
        "worker_health": "ok",
        "pages_deployment_status": "success",
    }


def fetch_pages_deployments(account: str, pages_project: str, token: str) -> dict:
    """Read every production Pages deployment using the API's verified 25-item page limit."""
    per_page = 25
    page = 1
    expected_total_pages = None
    deployments = []

    while True:
        payload = cloudflare_get(
            f"/accounts/{account}/pages/projects/{pages_project}/deployments"
            f"?env=production&page={page}&per_page={per_page}",
            token,
        )
        rows = _result(payload, "Pages deployments")
        if not isinstance(rows, list):
            raise PreflightError("Production Pages deployment list is not an array.")

        pagination = payload.get("result_info")
        if not isinstance(pagination, dict):
            raise PreflightError("Production Pages deployment pagination metadata is missing.")
        if pagination.get("page") != page or pagination.get("per_page") != per_page:
            raise PreflightError("Production Pages deployment pagination metadata does not match the request.")

        total_pages = pagination.get("total_pages")
        if type(total_pages) is not int or total_pages < page:
            raise PreflightError("Production Pages deployment total_pages metadata is invalid.")
        if expected_total_pages is None:
            expected_total_pages = total_pages
        elif total_pages != expected_total_pages:
            raise PreflightError("Production Pages deployment pagination changed while being read.")

        deployments.extend(rows)
        if page == expected_total_pages:
            break
        page += 1

    return {"success": True, "result": deployments}


def perform_preflight(args) -> dict:
    if not args.account_id or not args.token:
        raise PreflightError("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required.")
    account = quote(args.account_id, safe="")
    worker = quote(args.worker_name, safe="")
    pages_project = quote(args.pages_project, safe="")

    worker_deployments = cloudflare_get(
        f"/accounts/{account}/workers/scripts/{worker}/deployments?page=1&per_page=10",
        args.token,
    )
    deployment_rows = _result(worker_deployments, "Worker deployments").get("deployments") or []
    if not deployment_rows or not deployment_rows[0].get("versions"):
        raise PreflightError("No active Worker deployment version was returned.")
    active_versions = deployment_rows[0]["versions"]
    if len(active_versions) != 1 or active_versions[0].get("percentage") != 100:
        raise PreflightError("Production Worker is not serving a single 100% version.")
    version_id = quote(active_versions[0].get("version_id", ""), safe="")
    worker_version = cloudflare_get(
        f"/accounts/{account}/workers/scripts/{worker}/versions/{version_id}",
        args.token,
    )
    pages_project_result = cloudflare_get(
        f"/accounts/{account}/pages/projects/{pages_project}",
        args.token,
    )
    pages_deployments = fetch_pages_deployments(account, pages_project, args.token)
    worker_health = fetch_worker_health(args.worker_url.rstrip("/") + "/api/health")
    pages_build_info = fetch_pages_build_info(args.pages_url.rstrip("/") + "/build-info.json")

    snapshot = {
        "worker_deployments": worker_deployments,
        "worker_version": worker_version,
        "pages_project": pages_project_result,
        "pages_deployments": pages_deployments,
        "worker_health": worker_health,
        "pages_build_info": pages_build_info,
    }
    result = verify_runtime_snapshot(snapshot)
    result["status"] = "PASS"
    result["worker_url"] = args.worker_url
    result["pages_url"] = args.pages_url
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="artifacts/production-runtime-preflight.json")
    parser.add_argument("--account-id", default=os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""))
    parser.add_argument("--token", default=os.environ.get("CLOUDFLARE_API_TOKEN", ""))
    parser.add_argument("--worker-name", default=os.environ.get("WORKER_NAME", "marathi-design-studio-platform-prod"))
    parser.add_argument("--pages-project", default=os.environ.get("PAGES_PROJECT", "marathi-design-studio-full"))
    parser.add_argument("--worker-url", default=os.environ.get("WORKER_BASE_URL", "https://marathi-design-studio-platform-prod.patilhemantt.workers.dev"))
    parser.add_argument("--pages-url", default=os.environ.get("PAGES_BASE_URL", "https://marathi-design-studio-full.pages.dev"))
    args = parser.parse_args()

    report = {"status": "FAIL"}
    try:
        report = perform_preflight(args)
    except Exception as error:
        report["error"] = str(error)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report.get("status") != "PASS":
        return 1

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as stream:
            stream.write("worker_version_id=" + report["worker_version_id"] + "\n")
            stream.write("pages_deployment_id=" + report["pages_deployment_id"] + "\n")
            stream.write("baseline_sha=" + report["baseline_sha"] + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
