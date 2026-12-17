#!/usr/bin/env python3
"""Verify a deployed Marathi Design Studio static Pages preview using stdlib only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

RUNTIME_PATHS = [
    "/", "/index.html", "/manifest.webmanifest", "/sw.js", "/css/app.css",
    "/assets/icons/icon.svg", "/js/app.mjs", "/js/data/legacy-data.mjs",
    "/js/core/project-model.mjs", "/js/core/geometry.mjs", "/js/core/history.mjs",
    "/js/core/storage.mjs", "/js/core/image-assets.mjs", "/js/core/legacy-migration.mjs",
    "/js/core/text-layout.mjs", "/js/core/theme-renderer.mjs", "/js/core/canvas-renderer.mjs",
    "/js/core/editor-controller.mjs", "/js/core/studio-content.mjs", "/js/core/export.mjs",
    "/js/studios/quote.mjs", "/js/studios/biodata.mjs", "/js/studios/invitation.mjs",
    "/js/studios/business.mjs", "/js/studios/registry.mjs",
    "/posters.html", "/guides.html", "/about.html", "/privacy.html", "/terms.html",
    "/css/poster-gallery.css", "/css/content-pages.css", "/js/poster-gallery.mjs",
    "/js/core/poster-templates.mjs", "/ads.txt", "/robots.txt", "/sitemap.xml",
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

    for path in RUNTIME_PATHS[1:]:
        item = fetch(args.base_url, path)
        body = item.pop("body", b"")
        item.pop("headers", None)
        results.append(item)
        if item.get("status") != 200:
            failures.append(f"{path} returned HTTP {item.get('status')}")
        if item.get("bytes", 0) <= 0:
            failures.append(f"{path} returned an empty response")
        if path in {"/", "/index.html", "/posters.html", "/guides.html", "/about.html", "/privacy.html", "/terms.html"}:
            lowered = body.lower()
            if b'<meta name="robots" content="noindex, nofollow">' not in lowered:
                failures.append(f"{path} must be noindex in the preview deployment")
            if b"adsbygoogle.js" in lowered or b"google-adsense-account" in lowered:
                failures.append(f"{path} unexpectedly includes AdSense markup on the preview host")
        if path == "/ads.txt" and body.strip() != b"google.com, ca-pub-4183895966428727, DIRECT, f08c47fec0942fa0":
            failures.append("/ads.txt does not match the configured AdSense publisher")
        if path == "/sitemap.xml" and b"https://marathi-design-studio-full.pages.dev/" not in body:
            failures.append("/sitemap.xml must use the canonical full-site hostname")

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "commit": args.commit,
        "base_url": args.base_url,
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
