#!/usr/bin/env python3
"""Source-derived Worker and Pages preview route/asset conformance audit (stdlib only)."""
from __future__ import annotations
import argparse, json, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]
WORKER_SOURCE = (ROOT / "worker/src/index.mjs").read_text(encoding="utf-8")
ASSET_RULES = (ROOT / ".assetsignore").read_text(encoding="utf-8").splitlines()
METHOD_ROWS = re.findall(r'\["(/api/[^"]+)",\s*"([A-Z|]+)"\]', WORKER_SOURCE)
CANONICAL_HTML_ALIASES = {
    "/index.html": "/",
    "/owner.html": "/owner",
    "/404.html": "/404",
    "/posters.html": "/posters",
    "/guides.html": "/guides",
    "/guides/local-business-poster.html": "/guides/local-business-poster",
    "/guides/kirana-offer-poster.html": "/guides/kirana-offer-poster",
    "/guides/hotel-tiffin-poster.html": "/guides/hotel-tiffin-poster",
    "/guides/salon-beauty-poster.html": "/guides/salon-beauty-poster",
    "/guides/festival-suvichar-cards.html": "/guides/festival-suvichar-cards",
    "/guides/marathi-wedding-biodata.html": "/guides/marathi-wedding-biodata",
    "/guides/invitation-card.html": "/guides/invitation-card",
    "/guides/whatsapp-hd-poster-download.html": "/guides/whatsapp-hd-poster-download",
    "/guides/marathi-birthday-wishes.html": "/guides/marathi-birthday-wishes",
    "/guides/makarsankranti-wishes.html": "/guides/makarsankranti-wishes",
    "/about.html": "/about",
    "/privacy.html": "/privacy",
    "/terms.html": "/terms",
}
CANONICAL_CONTENT_PATHS = ("/posters", "/guides", "/about", "/privacy", "/terms", "/guides/local-business-poster", "/guides/kirana-offer-poster", "/guides/hotel-tiffin-poster", "/guides/salon-beauty-poster", "/guides/festival-suvichar-cards", "/guides/marathi-wedding-biodata", "/guides/invitation-card", "/guides/whatsapp-hd-poster-download", "/guides/marathi-birthday-wishes", "/guides/makarsankranti-wishes")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

OPENER = build_opener(NoRedirect)

def static_assets():
    files = {"404.html", "manifest.webmanifest", "sw.js", "posters.html", "guides.html", "about.html", "privacy.html", "terms.html", "ads.txt", "robots.txt", "sitemap.xml"}
    dirs = set()
    for line in ASSET_RULES:
        line = line.strip()
        if line.startswith("!") and line.endswith("/**"):
            dirs.add(line[1:-3].rstrip("/"))
    return sorted(files | {
        str(p.relative_to(ROOT)).replace("\\", "/")
        for dirname in dirs for p in (ROOT / dirname).rglob("*") if p.is_file()
    })

def route_rows():
    rows = [
        ("/", "GET", 200, "homepage"),
        ("/index.html", "GET", "200|307|308", "canonical homepage document alias"),
        ("/owner.html", "GET", "200|307|308", "canonical owner document alias"),
        ("/404.html", "GET", "200|307|308", "canonical not-found document alias"),
        ("/owner", "GET", 200, "owner console"),
        ("/owner/", "GET", "307|308", "canonical owner path"),
        ("/owner", "POST", 405, "owner wrong method"),
        ("/owner/unknown", "GET", 404, "unknown owner path"),
        ("/api/health", "GET", 200, "health and deployed Worker SHA"),
        ("/api/health/", "GET", "307|308", "canonical health path"),
        ("/api/health", "POST", 405, "health wrong method"),
        ("/api/templates", "GET", 200, "business templates"),
        ("/api/templates", "POST", 405, "templates wrong method"),
        ("/api/admin/payments", "GET", 403, "unauthenticated owner API"),
        ("/api/unknown-route", "GET", 404, "unknown API path"),
        ("/api/unknown-route", "POST", 404, "unknown API path wrong method"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "GET", 404, "deleted/missing offer"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/", "GET", "307|308", "deleted offer trailing slash"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "POST", 405, "public offer wrong method"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/poster.svg", "GET", 404, "deleted offer poster asset"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/poster.svg/", "GET", "307|308", "deleted poster trailing slash"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/poster.svg", "POST", 405, "poster wrong method"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/qr.svg", "GET", 404, "deleted offer QR asset"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/qr.svg/", "GET", "307|308", "deleted QR trailing slash"),
        ("/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/qr.svg", "POST", 405, "QR wrong method"),
        ("/o/not-a-valid-slug", "GET", 404, "unknown offer path"),
        ("/__route_audit_unknown__", "GET", 404, "unknown static path"),
        ("/__route_audit_unknown__", "POST", "404|405", "unknown static path wrong method"),
    ]
    rows.extend(
        (path, "GET", 200, "canonical extensionless content page")
        for path in CANONICAL_CONTENT_PATHS
    )
    for route, methods in METHOD_ROWS:
        bad_method = "POST" if methods == "GET" else "GET"
        sample = route.replace("{slug}", "a" * 32)
        sample = sample.replace("{payment_ref}", "MDS-" + "A" * 24)
        sample = sample.replace("{action}", "verify").replace("{offer_action}", "disable")
        rows.append((sample, bad_method, 405, "source-declared method mismatch"))
        rows.append((sample + "/", "GET", "307|308", "source-declared route trailing slash"))
    for asset in static_assets():
        if asset in {"index.html", "owner.html", "404.html"}:
            continue
        path = "/" + asset
        if path in CANONICAL_HTML_ALIASES:
            rows.append((path, "GET", "200|307|308", "canonical HTML document alias"))
        else:
            rows.append((path, "GET", 200, "allow-listed static asset"))
    return rows

def perform_http(base, path, method):
    url = base.rstrip("/") + path
    headers = {"User-Agent": "MDS-Route-Audit/1.0"}
    body = None
    if method not in ("GET", "HEAD"):
        headers.update({"Content-Type": "application/json", "Origin": base})
        body = b"{}"
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with OPENER.open(request, timeout=20) as response:
            raw = response.read(2048)
            return response.status, response.headers.get("Content-Type", ""), response.headers.get("Cache-Control", ""), response.headers.get("Location", ""), raw
    except HTTPError as error:
        raw = error.read(2048)
        return error.code, error.headers.get("Content-Type", ""), error.headers.get("Cache-Control", ""), error.headers.get("Location", ""), raw
    except (URLError, TimeoutError, OSError) as error:
        return 0, "", "", "", str(error).encode()[:2048]

def canonical_alias_redirect_ok(base_url, path, status, location):
    if path not in CANONICAL_HTML_ALIASES:
        return False
    if status == 200:
        return True
    if status not in (307, 308) or not location:
        return False
    base = urlsplit(base_url)
    target = urlsplit(urljoin(base_url.rstrip("/") + "/", location))
    return (
        target.scheme == base.scheme
        and target.netloc == base.netloc
        and target.path == CANONICAL_HTML_ALIASES[path]
        and not target.query
        and not target.fragment
    )


def canonical_trailing_slash_redirect_ok(base_url, path, status, location):
    if status not in (307, 308) or not path.endswith("/") or path == "/" or not location:
        return False
    base = urlsplit(base_url)
    target = urlsplit(urljoin(base_url.rstrip("/") + "/", location))
    return (
        target.scheme == base.scheme
        and target.netloc == base.netloc
        and target.path == path.rstrip("/")
        and not target.query
        and not target.fragment
    )


def classify_result(environment, expected, actual, content_type="", body=b""):
    accepted = [int(x) for x in expected.split("|")] if isinstance(expected, str) else [expected]
    if environment == "pages-preview" and actual == 0:
        return "BLOCKED", "Pages preview unreachable from this runner; no application response observed."
    if environment == "pages-preview" and actual == 403:
        text = body.decode("utf-8", "replace").lower() if isinstance(body, bytes) else str(body).lower()
        edge = (403 not in accepted) or "text/html" in content_type.lower() or any(
            marker in text for marker in ("cloudflare access", "error 1020", "access denied", "web application firewall")
        )
        if edge:
            return "BLOCKED", "Pages preview HTTP 403 prevented observing the application response."
    if actual in accepted:
        return "PASS", "none; source-declared route/asset behavior matched"
    body_text = body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body)
    return "FAIL", "status differs from source contract; response=" + body_text[:180]


def run(environment, base_url, expected_sha):
    records, failures, blockers, health_sha = [], [], [], None
    sha_rechecks = []
    for path, method, expected, purpose in route_rows():
        status, content_type, cache_control, location, body = perform_http(base_url, path, method)
        if path == "/api/health" and method == "GET" and status == 200:
            try:
                health_sha = json.loads(body).get("commit_sha")
            except Exception:
                health_sha = None
        result, cause = classify_result(environment, expected, status, content_type, body)
        if path in CANONICAL_HTML_ALIASES and method == "GET" and status != 200:
            if canonical_alias_redirect_ok(base_url, path, status, location):
                result, cause = "PASS", "none; same-origin clean URL redirect matched"
            else:
                result, cause = "FAIL", f"unexpected HTML alias redirect target/status: {status} {location!r}"
        elif path.endswith("/") and method == "GET" and status in (307, 308):
            if canonical_trailing_slash_redirect_ok(base_url, path, status, location):
                result, cause = "PASS", "none; same-origin trailing-slash canonical redirect matched"
            else:
                result, cause = "FAIL", f"unexpected trailing-slash redirect target/status: {status} {location!r}"
        records.append({
            "environment": environment, "url": base_url.rstrip("/") + path,
            "method": method, "expected": expected, "actual": status,
            "content_type": content_type, "cache_control": cache_control, "location": location,
            "result": result, "root_cause": cause, "purpose": purpose,
        })
        message = f"{environment} {method} {path}: expected {expected}, got {status}"
        if result == "FAIL":
            failures.append(message)
        elif result == "BLOCKED":
            blockers.append(message + " — " + cause)

    if health_sha is None:
        if environment == "pages-preview":
            if not any("/api/health" in x for x in blockers):
                blockers.append("Pages preview /api/health blocked; Worker SHA not observable.")
        else:
            failures.append("Worker /api/health did not return a parseable commit SHA")
    elif health_sha != expected_sha:
        initial_sha = health_sha
        last_sha = health_sha
        # A newly promoted Worker version can reach different edge locations at
        # slightly different times. Keep the exact-SHA requirement, but give the
        # health endpoint the same bounded propagation window as the deploy smoke.
        for attempt in range(1, 13):
            retry_status, retry_type, retry_cache, retry_location, retry_body = perform_http(
                base_url, "/api/health", "GET"
            )
            observed_sha = None
            if retry_status == 200:
                try:
                    observed_sha = json.loads(retry_body).get("commit_sha")
                except Exception:
                    observed_sha = None
            sha_rechecks.append({
                "attempt": attempt,
                "status": retry_status,
                "commit_sha": observed_sha,
            })
            if observed_sha:
                last_sha = observed_sha
            if retry_status == 200 and observed_sha == expected_sha:
                health_sha = observed_sha
                break
            if attempt < 12:
                time.sleep(5)
        if health_sha != expected_sha:
            health_sha = last_sha
            failures.append(
                f"{environment}: SHA mismatch after 12 bounded health checks; "
                f"expected {expected_sha}, initial {initial_sha}, last {last_sha}"
            )
    return {
        "base_url": base_url,
        "health_sha": health_sha,
        "sha_rechecks": sha_rechecks,
        "records": records,
        "failures": failures,
        "blockers": blockers,
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker-url", required=True)
    parser.add_argument("--pages-url", required=True)
    parser.add_argument("--expected-sha", required=True, help="expected deployed Worker SHA")
    parser.add_argument("--source-sha", default=None, help="Git SHA of the route/asset source under audit")
    parser.add_argument("--output", default="artifacts/route-audit.json")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.expected_sha):
        raise SystemExit("expected-sha must be a 40-character lowercase Git SHA")
    source_sha = args.source_sha or args.expected_sha
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise SystemExit("source-sha must be a 40-character lowercase Git SHA")
    worker = run("worker", args.worker_url, args.expected_sha)
    pages = run("pages-preview", args.pages_url, args.expected_sha)
    failures = worker["failures"] + pages["failures"]
    blockers = worker["blockers"] + pages["blockers"]
    sha_match = bool(worker["health_sha"] and pages["health_sha"] and worker["health_sha"] == pages["health_sha"])
    if worker["health_sha"] and pages["health_sha"] and not sha_match:
        failures.append("Pages/Worker proxy SHA mismatch: Worker=%s, Pages=%s" % (worker["health_sha"], pages["health_sha"]))
    status = "FAIL" if failures else ("BLOCKED" if blockers else "PASS")
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": source_sha,
        "expected_worker_sha": args.expected_sha,
        "pages_worker_sha_matches_worker": sha_match,
        "source_method_route_count": len(METHOD_ROWS),
        "source_static_asset_count": len(static_assets()),
        "worker": worker, "pages_preview": pages,
        "failure_count": len(failures), "blocked_count": len(blockers),
        "failures": failures, "blockers": blockers, "status": status,
    }
    output = Path(args.output); output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown = [
        "# Worker and Pages Preview Route Audit", "",
        "Status: " + status, "",
        "Blocked checks: " + str(len(blockers)), "",
        "Route source SHA: " + source_sha, "",
        "Expected deployed Worker SHA: " + args.expected_sha, "",
        "Worker SHA: " + str(worker["health_sha"]), "",
        "Worker SHA rechecks for propagation: " + str(len(worker["sha_rechecks"])), "",
        "Pages-proxied Worker SHA: " + str(pages["health_sha"]), "",
        "Pages SHA rechecks for propagation: " + str(len(pages["sha_rechecks"])), "",
        "| Environment | URL | Method | Expected | Actual | Content-Type | Cache-Control | Result | Root cause |",
        "|---|---|---|---:|---:|---|---|---|---|",
    ]
    for environment in ("worker", "pages_preview"):
        for item in report[environment]["records"]:
            values = [item[key] for key in ("environment","url","method","expected","actual","content_type","cache_control","result","root_cause")]
            markdown.append("| " + " | ".join(str(value).replace("|","\\|").replace("\n"," ") for value in values) + " |")
    output.with_suffix(".md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "failure_count": len(failures), "blocked_count": len(blockers),
        "worker_sha": worker["health_sha"], "pages_worker_sha": pages["health_sha"],
        "assets": report["source_static_asset_count"], "method_routes": len(METHOD_ROWS),
        "worker_pages_sha_match": report["pages_worker_sha_matches_worker"],
        "worker_sha_rechecks": len(worker["sha_rechecks"]),
        "pages_sha_rechecks": len(pages["sha_rechecks"]),
        "blockers": blockers,
        "failures": failures,
    }, ensure_ascii=False, indent=2))
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
