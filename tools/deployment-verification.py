#!/usr/bin/env python3
"""Verify a deployed Marathi Design Studio static Pages preview using stdlib only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

RUNTIME_PATHS = [
    "/", "/index.html", "/manifest.webmanifest", "/sw.js", "/css/app.css",
    "/assets/icons/icon.svg", "/js/app.mjs", "/js/data/legacy-data.mjs",
    "/js/core/project-model.mjs", "/js/core/geometry.mjs", "/js/core/history.mjs",
    "/js/core/storage.mjs", "/js/core/image-assets.mjs", "/js/core/legacy-migration.mjs",
    "/js/core/text-layout.mjs", "/js/core/theme-renderer.mjs", "/js/core/canvas-renderer.mjs",
    "/js/core/editor-controller.mjs", "/js/core/studio-content.mjs", "/js/core/export.mjs",
    "/js/studios/quote.mjs", "/js/studios/biodata.mjs", "/js/studios/invitation.mjs",
    "/js/studios/business.mjs", "/js/studios/registry.mjs",
    "/posters", "/guides", "/guides/local-business-poster", "/guides/kirana-offer-poster", "/guides/hotel-tiffin-poster", "/guides/salon-beauty-poster", "/guides/festival-suvichar-cards", "/guides/marathi-wedding-biodata", "/guides/invitation-card", "/guides/whatsapp-hd-poster-download", "/about", "/privacy", "/terms",
    "/posters.html", "/guides.html", "/guides/local-business-poster.html", "/guides/kirana-offer-poster.html", "/guides/hotel-tiffin-poster.html", "/guides/salon-beauty-poster.html", "/guides/festival-suvichar-cards.html", "/guides/marathi-wedding-biodata.html", "/guides/invitation-card.html", "/guides/whatsapp-hd-poster-download.html", "/about.html", "/privacy.html", "/terms.html",
    "/css/poster-gallery.css", "/css/content-pages.css", "/js/poster-gallery.mjs",
    "/js/core/poster-templates.mjs", "/ads.txt", "/robots.txt", "/sitemap.xml", "/build-info.json",
]
REQUIRED_SECURITY_HEADERS = [
    "content-security-policy", "strict-transport-security",
    "x-content-type-options", "referrer-policy", "permissions-policy",
]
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
    "/about.html": "/about",
    "/privacy.html": "/privacy",
    "/terms.html": "/terms",
}


ADS_TXT_CONTENT = b"google.com, pub-4183895966428727, DIRECT, f08c47fec0942fa0\n"


def ads_txt_response_valid(path: str, content_type: str, body: bytes) -> bool:
    """Require the exact plain-text publisher record at the root ads.txt path."""
    media_type = content_type.split(";", 1)[0].strip().lower()
    return path == "/ads.txt" and media_type == "text/plain" and body == ADS_TXT_CONTENT


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


NO_REDIRECT_OPENER = build_opener(NoRedirect)


def canonical_alias_redirect_ok(base_url: str, path: str, status: int, location: str) -> bool:
    """Accept a direct document response or an exact same-origin Pages canonical redirect."""
    expected_path = CANONICAL_HTML_ALIASES.get(path)
    if expected_path is None:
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
        and target.path == expected_path
        and not target.query
        and not target.fragment
    )


def fetch(base_url: str, path: str, *, follow_redirects: bool = True) -> dict:
    url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    request = Request(url, headers={
        "User-Agent": "MarathiDesignStudio-DeploymentVerifier/1.0",
        "Cache-Control": "no-cache",
    })
    try:
        opener = urlopen if follow_redirects else NO_REDIRECT_OPENER.open
        with opener(request, timeout=25) as response:
            body = response.read()
            headers = {key.lower(): value for key, value in response.headers.items()}
            return {
                "path": path, "requested_url": url, "final_url": response.geturl(),
                "status": response.status, "content_type": headers.get("content-type", ""),
                "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                "headers": headers, "body": body,
            }
    except HTTPError as error:
        body = error.read()
        return {
            "path": path, "requested_url": url, "final_url": error.geturl(),
            "status": error.code, "content_type": error.headers.get("Content-Type", ""),
            "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
            "headers": {key.lower(): value for key, value in error.headers.items()},
            "body": body, "error": str(error),
        }
    except (URLError, TimeoutError, OSError) as error:
        return {"path": path, "requested_url": url, "status": 0, "bytes": 0, "error": str(error)}



def fetch_when_ready(base_url: str, path: str, attempts: int = 12, delay_seconds: float = 5.0) -> dict:
    """Wait for a fresh Pages deployment to propagate to the requested edge path."""
    result = {}
    for attempt in range(attempts):
        result = fetch(base_url, path)
        if result.get("status") == 200 and result.get("bytes", 0) > 0:
            return result
        if result.get("status") not in (0, 404, 429, 500, 502, 503, 504):
            return result
        if attempt + 1 < attempts:
            time.sleep(delay_seconds)
    return result


def build_info_matches(body: bytes, mode: str, commit: str) -> bool:
    """Return True when build-info.json reports the deployment under test."""
    try:
        info = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    return info.get("mode") == mode and info.get("commit_sha") == commit


def fetch_build_info(
    base_url: str, mode: str, commit: str, attempts: int = 12, delay_seconds: float = 5.0
) -> dict:
    """Wait for the previous build-info.json to be replaced at the edge.

    Pages can keep serving the previous deployment's build-info.json for a short
    time after a new deployment goes live while the new SHA is already healthy.
    Retry the same bounded window used for the /guides route, then report the
    last response so a genuine mismatch still fails the verification.
    """
    result: dict = {}
    for attempt in range(attempts):
        result = fetch(base_url, "/build-info.json")
        if result.get("status") == 200 and build_info_matches(
            result.get("body", b""), mode, commit
        ):
            return result
        if attempt + 1 < attempts:
            time.sleep(delay_seconds)
    return result


def fetch_runtime_path(base_url: str, path: str) -> dict:
    """Fetch HTML aliases without following redirects; retry the deployed guides route for edge propagation."""
    if path in CANONICAL_HTML_ALIASES:
        return fetch(base_url, path, follow_redirects=False)
    if path == "/guides":
        # Pages may publish the static asset before the Pages Functions route has
        # propagated to every edge. Keep the same HTTP 200/content checks below.
        return fetch_when_ready(base_url, path)
    return fetch(base_url, path)


def canonical_origin_for_deployment(base_url: str, mode: str, root_body: bytes) -> str | None:
    """Resolve the canonical site origin without baking a Pages hostname into the smoke test.

    Production must match the actual deployment URL. A preview's public pages intentionally
    retain the production canonical identity, so derive that origin from the homepage itself.
    """
    base = urlsplit(base_url)
    if base.scheme not in ("http", "https") or not base.netloc or base.path not in ("", "/") or base.query or base.fragment:
        return None
    if mode == "production":
        return f"{base.scheme}://{base.netloc}"

    match = re.search(
        rb'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)',
        root_body,
        re.IGNORECASE,
    )
    if not match:
        return None
    canonical = urlsplit(match.group(1).decode("utf-8", "replace"))
    if canonical.scheme not in ("http", "https") or not canonical.netloc or canonical.query or canonical.fragment:
        return None
    return f"{canonical.scheme}://{canonical.netloc}"


def canonical_urls_for_origin(origin: str) -> dict[str, str]:
    """Build expected clean canonical URLs from one resolved site origin."""
    origin = origin.rstrip("/")
    return {
        "/": origin + "/",
        "/posters": origin + "/posters",
        "/guides": origin + "/guides",
        "/about": origin + "/about",
        "/privacy": origin + "/privacy",
        "/terms": origin + "/terms",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--commit", default=os.environ.get("GITHUB_SHA", "unknown"))
    parser.add_argument("--output", default="deployment-verification.json")
    parser.add_argument("--mode", choices=("preview", "production"), default="preview")
    args = parser.parse_args()

    failures: list[str] = []
    results: list[dict] = []
    root = fetch_when_ready(args.base_url, "/")
    root_body = root.pop("body", b"")
    root_headers = root.pop("headers", {})
    if root.get("status") != 200:
        failures.append(f"Homepage returned HTTP {root.get('status')}")
    for marker in (b'data-tab="quote"', b'data-tab="biodata"', b'data-tab="invite"', b'data-tab="business"'):
        if marker not in root_body:
            failures.append(f"Homepage missing studio marker: {marker.decode()}")
    root_lower = root_body.lower()
    canonical_origin = canonical_origin_for_deployment(args.base_url, args.mode, root_body)
    canonical_paths = canonical_urls_for_origin(canonical_origin) if canonical_origin else {}
    home_canonical_match = re.search(
        rb'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)',
        root_body,
        re.IGNORECASE,
    )
    home_canonical = home_canonical_match.group(1).decode("utf-8", "replace") if home_canonical_match else ""
    if not canonical_origin:
        failures.append("Homepage is missing a valid absolute canonical URL or deployment origin")
    elif home_canonical != canonical_paths["/"]:
        failures.append(f"Homepage has incorrect canonical URL: {home_canonical!r}")
    expected_robots = b'<meta name="robots" content="noindex, nofollow">' if args.mode == "preview" else b'<meta name="robots" content="index, follow">'
    if expected_robots not in root_lower:
        failures.append(f"Homepage has incorrect robots indexing policy for {args.mode}")
    if args.mode == "preview":
        if b"adsbygoogle.js" in root_lower or b"google-adsense-account" in root_lower:
            failures.append("Preview homepage unexpectedly includes AdSense markup")
    else:
        if b'google-adsense-account' not in root_lower:
            failures.append("Production homepage is missing the AdSense publisher ownership meta tag")
        if b"adsbygoogle.js" in root_lower:
            failures.append("AdSense loader must not be injected into the interactive editor homepage")
    results.append(root)

    missing_headers = [name for name in REQUIRED_SECURITY_HEADERS if not root_headers.get(name)]
    if missing_headers:
        failures.append("Missing security headers: " + ", ".join(missing_headers))
    csp = root_headers.get("content-security-policy", "")
    for directive in ("default-src 'self'", "script-src 'self'", "object-src 'none'", "frame-ancestors 'none'"):
        if directive not in csp:
            failures.append(f"CSP directive missing: {directive}")

    for path in RUNTIME_PATHS[1:]:
        is_html_alias = path in CANONICAL_HTML_ALIASES
        if path == "/build-info.json":
            item = fetch_build_info(args.base_url, args.mode, args.commit)
        else:
            item = fetch_runtime_path(args.base_url, path)
        body = item.pop("body", b"")
        headers = item.pop("headers", {})
        results.append(item)
        if is_html_alias:
            status = item.get("status")
            location = headers.get("location", "")
            if status in (307, 308):
                if canonical_alias_redirect_ok(args.base_url, path, status, location):
                    item["canonical_alias_target"] = CANONICAL_HTML_ALIASES[path]
                else:
                    failures.append(
                        f"{path} returned an unexpected canonical redirect: HTTP {status}, Location={location!r}"
                    )
                continue
            if status != 200:
                failures.append(
                    f"{path} returned HTTP {status}; expected 200 or a same-origin 307/308 redirect "
                    f"to {CANONICAL_HTML_ALIASES[path]}"
                )
                continue
        elif item.get("status") != 200:
            failures.append(f"{path} returned HTTP {item.get('status')}")
        if item.get("bytes", 0) <= 0:
            failures.append(f"{path} returned an empty response")
        if path in {"/", "/index.html", "/posters", "/guides", "/about", "/privacy", "/terms", "/posters.html", "/guides.html", "/about.html", "/privacy.html", "/terms.html"}:
            lowered = body.lower()
            robots_marker = b'<meta name="robots" content="noindex, nofollow">' if args.mode == "preview" else b'<meta name="robots" content="index, follow">'
            if robots_marker not in lowered:
                failures.append(f"{path} has incorrect robots indexing policy for {args.mode}")
            if args.mode == "preview":
                if b"adsbygoogle.js" in lowered or b"google-adsense-account" in lowered:
                    failures.append(f"{path} unexpectedly includes AdSense markup on the preview host")
            elif path in ("/guides", "/guides.html"):
                if b"google-adsense-account" not in lowered or b"adsbygoogle.js" not in lowered:
                    failures.append("Production /guides.html must contain the AdSense publisher meta and script")
                if b'nonce="' not in lowered:
                    failures.append("Production /guides.html AdSense script is missing a CSP nonce")
                guide_csp = headers.get("content-security-policy", "")
                if "strict-dynamic" not in guide_csp or "pagead2.googlesyndication.com" not in guide_csp:
                    failures.append("Production /guides.html CSP does not permit the nonce-based AdSense loader")
            elif b"adsbygoogle.js" in lowered:
                failures.append(f"AdSense script must not be placed on {path}")
            elif path == "/" and b"google-adsense-account" not in lowered:
                failures.append("Production homepage is missing the AdSense publisher ownership meta tag")
        if path in canonical_paths:
            match = re.search(rb'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)', lowered)
            actual_canonical = match.group(1).decode("utf-8", "replace") if match else ""
            if actual_canonical != canonical_paths[path]:
                failures.append(f"{path} has incorrect canonical URL: {actual_canonical!r}")
        if path == "/ads.txt" and not ads_txt_response_valid(path, item.get("content_type", ""), body):
            failures.append("/ads.txt must be the exact plain-text publisher record at the root path")
        if path == "/sitemap.xml" and canonical_paths and canonical_paths["/"].encode("utf-8") not in body:
            failures.append("/sitemap.xml must use the canonical origin resolved for this deployment")
        if path == "/build-info.json":
            try:
                info = json.loads(body)
                if info.get("mode") != args.mode or info.get("commit_sha") != args.commit:
                    failures.append("build-info.json mode or commit SHA does not match the deployment")
            except (UnicodeDecodeError, json.JSONDecodeError):
                failures.append("build-info.json is not valid JSON")

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "commit": args.commit,
        "base_url": args.base_url,
        "mode": args.mode,
        "runtime_paths_checked": len(RUNTIME_PATHS),
        "security_headers": {name: root_headers.get(name, "") for name in REQUIRED_SECURITY_HEADERS},
        "csp_directives_checked": [
            "default-src 'self'", "script-src 'self'", "object-src 'none'", "frame-ancestors 'none'"
        ],
        "results": results,
        "failure_count": len(failures),
        "failures": failures,
        "status": "PASS" if not failures else "FAIL",
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "status", "mode", "commit", "base_url", "runtime_paths_checked", "failure_count", "failures"
    )}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
