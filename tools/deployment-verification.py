#!/usr/bin/env python3
"""Verify a deployed Marathi Design Studio static Pages preview using stdlib only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

RUNTIME_PATHS = [
    "/", "/index.html", "/manifest.webmanifest", "/sw.js", "/css/app.css",
    "/assets/icons/icon.svg", "/js/app.mjs", "/js/data/legacy-data.mjs",
    "/js/core/project-model.mjs", "/js/core/geometry.mjs", "/js/core/history.mjs",
    "/js/core/storage.mjs", "/js/core/image-assets.mjs", "/js/core/legacy-migration.mjs",
    "/js/core/text-layout.mjs", "/js/core/theme-renderer.mjs", "/js/core/canvas-renderer.mjs",
    "/js/core/editor-controller.mjs", "/js/core/studio-content.mjs", "/js/core/export.mjs",
    "/js/studios/quote.mjs", "/js/studios/biodata.mjs", "/js/studios/invitation.mjs",
    "/js/studios/business.mjs", "/js/studios/registry.mjs", "/ads.txt", "/robots.txt",
]
REQUIRED_SECURITY_HEADERS = [
    "content-security-policy", "strict-transport-security",
    "x-content-type-options", "referrer-policy", "permissions-policy",
]


def fetch(base_url: str, path: str) -> dict:
    url = urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    request = Request(url, headers={"User-Agent": "MarathiDesignStudio-DeploymentVerifier/1.0"})
    try:
        with urlopen(request, timeout=25) as response:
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--commit", default=os.environ.get("GITHUB_SHA", "unknown"))
    parser.add_argument("--output", default="deployment-verification.json")
    args = parser.parse_args()

    failures: list[str] = []
    results: list[dict] = []
    adsense_site = urlsplit(args.base_url).hostname == "marathi-design-studio-full.pages.dev"
    root = fetch(args.base_url, "/")
    root_body = root.pop("body", b"")
    root_headers = root.pop("headers", {})
    if root.get("status") != 200:
        failures.append(f"Homepage returned HTTP {root.get('status')}")
    for marker in (b'data-tab="quote"', b'data-tab="biodata"', b'data-tab="invite"', b'data-tab="business"'):
        if marker not in root_body:
            failures.append(f"Homepage missing studio marker: {marker.decode()}")
    results.append(root)

    missing_headers = [name for name in REQUIRED_SECURITY_HEADERS if not root_headers.get(name)]
    if missing_headers:
        failures.append("Missing security headers: " + ", ".join(missing_headers))
    csp = root_headers.get("content-security-policy", "")
    for directive in ("default-src 'self'", "script-src 'self'", "object-src 'none'", "frame-ancestors 'none'"):
        if directive not in csp:
            failures.append(f"CSP directive missing: {directive}")
    if adsense_site:
        for directive in ("'strict-dynamic'", "https://pagead2.googlesyndication.com"):
            if directive not in csp:
                failures.append(f"Production AdSense CSP directive missing: {directive}")
    elif "googlesyndication" in csp:
        failures.append("Preview/local CSP must not enable AdSense origins")
    nonce_match = re.search(r"'nonce-([a-f0-9]{32})'", csp)
    script_tags = re.findall(rb"<script\\b[^>]*>", root_body, flags=re.I)
    if not nonce_match:
        failures.append("CSP missing a per-response 128-bit nonce")
    else:
        nonce = nonce_match.group(1).encode()
        if not script_tags:
            failures.append("Homepage contains no script tags")
        for tag in script_tags:
            if b'nonce="' + nonce + b'"' not in tag:
                failures.append("Homepage script tag missing matching CSP nonce: " + tag[:120].decode("utf-8", "replace"))
    loader_tags = [tag for tag in script_tags if b"adsbygoogle.js?client=ca-pub-" in tag]
    meta_tags = re.findall(rb"<meta\\b(?=[^>]*\\bname=[\"']google-adsense-account[\"'])[^>]*>", root_body, flags=re.I)
    if adsense_site:
        if len(loader_tags) != 1:
            failures.append(f"Production AdSense loader must occur exactly once (found {len(loader_tags)})")
        elif nonce_match and b'nonce="' + nonce_match.group(1).encode() + b'"' not in loader_tags[0]:
            failures.append("Production AdSense loader missing matching CSP nonce")
        if len(meta_tags) != 1 or b'content="ca-pub-4183895966428727"' not in (meta_tags[0] if meta_tags else b""):
            failures.append("Production Google AdSense verification meta tag missing or incorrect")
    else:
        if loader_tags:
            failures.append("Preview/local homepage must not load AdSense")
        if meta_tags:
            failures.append("Preview/local homepage must not expose production AdSense verification meta")

    for path in RUNTIME_PATHS[1:]:
        item = fetch(args.base_url, path)
        item.pop("body", None)
        item.pop("headers", None)
        results.append(item)
        if item.get("status") != 200:
            failures.append(f"{path} returned HTTP {item.get('status')}")
        if item.get("bytes", 0) <= 0:
            failures.append(f"{path} returned an empty response")

    ads_item = fetch(args.base_url, "/ads.txt")
    ads_body = ads_item.pop("body", b"").decode("utf-8", "replace")
    ads_item.pop("headers", None)
    results.append(ads_item)
    if ads_item.get("status") != 200:
        failures.append(f"/ads.txt returned HTTP {ads_item.get('status')}")
    if "text/plain" not in ads_item.get("content_type", "").lower():
        failures.append("/ads.txt content type is not text/plain")
    if "google.com, pub-4183895966428727, DIRECT, f08c47fec0942fa0" not in ads_body:
        failures.append("/ads.txt missing the authorized publisher line")
    if ("633648706920" + "5388") in ads_body:
        failures.append("/ads.txt contains the old publisher ID")

    robots_item = fetch(args.base_url, "/robots.txt")
    robots_body = robots_item.pop("body", b"").decode("utf-8", "replace")
    robots_item.pop("headers", None)
    results.append(robots_item)
    if robots_item.get("status") != 200:
        failures.append(f"/robots.txt returned HTTP {robots_item.get('status')}")
    robots_lines = {line.strip().lower() for line in robots_body.splitlines() if line.strip()}
    if "user-agent: *" not in robots_lines or "allow: /" not in robots_lines:
        failures.append("/robots.txt must explicitly allow public crawling")
    if "disallow: /" in robots_lines:
        failures.append("/robots.txt must not block the entire site")

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "commit": args.commit,
        "base_url": args.base_url,
        "adsense_site": adsense_site,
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
        "status", "commit", "base_url", "runtime_paths_checked", "failure_count", "failures"
    )}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
