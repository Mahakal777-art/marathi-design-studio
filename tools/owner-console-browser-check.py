#!/usr/bin/env python3
"""Credential-free browser verification for the deployed MDS owner console."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

BASE_URL = (
    os.environ.get("LIVE_BASE_URL")
    or os.environ.get("WORKER_BASE_URL")
    or "https://marathi-design-studio-platform.patilhemantt.workers.dev"
).rstrip("/")
EXPECTED_SHA = os.environ.get("BUILD_SHA", "").strip()
EVIDENCE_DIR = Path(os.environ.get("OWNER_CONSOLE_EVIDENCE_DIR", "artifacts"))
REPORT_PATH = EVIDENCE_DIR / "owner-console-browser-check.json"
DESKTOP_SCREENSHOT = EVIDENCE_DIR / "owner-console-login-desktop.png"
MOBILE_SCREENSHOT = EVIDENCE_DIR / "owner-console-login-mobile.png"


def require(condition: bool, message: str, checks: list[str]) -> None:
    if not condition:
        raise AssertionError(message)
    checks.append(message)
    print("PASS", message, flush=True)


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "status": "FAIL",
        "base_url": BASE_URL,
        "expected_sha": EXPECTED_SHA,
        "actual_sha": None,
        "owner_http": None,
        "api_unauthorized_http": None,
        "screenshots": [str(DESKTOP_SCREENSHOT), str(MOBILE_SCREENSHOT)],
        "checks": [],
        "page_errors": [],
        "console_errors": [],
        "login_requests_after_invalid_input": [],
    }
    checks: list[str] = report["checks"]

    try:
        require(urlsplit(BASE_URL).scheme == "https", "owner console uses HTTPS", checks)
        require(
            len(EXPECTED_SHA) == 40 and all(ch in "0123456789abcdef" for ch in EXPECTED_SHA),
            "expected deployment SHA is a full lowercase Git SHA",
            checks,
        )

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()
            page_errors: list[str] = []
            console_errors: list[str] = []
            login_requests: list[str] = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on(
                "console",
                lambda message: console_errors.append(message.text)
                if message.type == "error" else None,
            )
            page.on(
                "request",
                lambda request: login_requests.append(request.url)
                if request.url.rstrip("/").endswith("/api/admin/session") else None,
            )

            health = page.request.get(BASE_URL + "/api/health", timeout=25000)
            require(health.status == 200, "deployed Worker health endpoint returns HTTP 200", checks)
            health_json = health.json()
            report["actual_sha"] = health_json.get("commit_sha")
            require(
                health_json.get("commit_sha") == EXPECTED_SHA,
                "owner console Worker exposes the exact tested commit SHA",
                checks,
            )
            require(
                health_json.get("status") == "ok"
                and health_json.get("assets") is True
                and health_json.get("db") is True,
                "Worker health and required runtime bindings are available",
                checks,
            )

            response = page.goto(BASE_URL + "/owner", wait_until="networkidle", timeout=30000)
            require(response is not None and response.status == 200, "GET /owner returns HTTP 200", checks)
            report["owner_http"] = response.status if response else None
            headers = response.all_headers()
            html = page.content()

            require(page.title() == "Owner Console | Marathi Design Studio", "owner console title is rendered", checks)
            require(page.locator("h1").inner_text().strip() == "Owner Console", "owner console heading is rendered", checks)
            require(page.locator("#loginForm").count() == 1, "owner authentication form is present", checks)
            token_input = page.locator("#token")
            require(token_input.get_attribute("type") == "password", "admin token field is password-masked", checks)
            require(token_input.get_attribute("autocomplete") == "current-password", "admin token field uses password-manager semantics", checks)
            require(token_input.get_attribute("required") is not None, "admin token field is required", checks)
            require(page.locator("#loginButton").count() == 1, "owner login submit control is present", checks)
            require(page.locator("#dashboard").is_hidden(), "payment dashboard remains hidden before authentication", checks)

            filters = [value.strip() for value in page.locator("#filters button[data-filter]").all_text_contents()]
            required_filters = {"Pending", "Verified", "Rejected", "Reversed", "All"}
            require(required_filters.issubset(set(filters)), "all five payment status filters are present", checks)
            require(page.locator("#list").count() == 1, "payment list container is present", checks)
            require(
                all(label in html for label in ("Verify bank credit", "Reject", "Reverse / revoke")),
                "verify, reject and reverse/revoke actions are wired in the owner console",
                checks,
            )

            robots = page.locator('meta[name="robots"]').get_attribute("content") or ""
            require("noindex" in robots.lower() and "nofollow" in robots.lower(), "owner console HTML is noindex/nofollow", checks)
            require("no-store" in headers.get("cache-control", "").lower(), "owner console response is not cached", checks)
            require(headers.get("x-robots-tag", "").lower() == "noindex, nofollow", "owner console response sends X-Robots-Tag noindex", checks)
            require(headers.get("x-frame-options", "").upper() == "DENY", "owner console denies iframe embedding", checks)
            csp = headers.get("content-security-policy", "")
            require("script-src 'nonce-" in csp and "frame-ancestors 'none'" in csp, "owner console CSP uses a nonce and blocks framing", checks)

            overflow = page.evaluate(
                "({inner: window.innerWidth, scroll: document.documentElement.scrollWidth})"
            )
            require(overflow["scroll"] <= overflow["inner"], "desktop owner console has no horizontal overflow", checks)
            page.screenshot(path=str(DESKTOP_SCREENSHOT), full_page=True)

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(100)
            mobile_overflow = page.evaluate(
                "({inner: window.innerWidth, scroll: document.documentElement.scrollWidth})"
            )
            require(mobile_overflow["scroll"] <= mobile_overflow["inner"], "390px mobile owner login has no horizontal overflow", checks)
            page.screenshot(path=str(MOBILE_SCREENSHOT), full_page=True)

            # A malformed value is rejected locally; the real admin secret is never used.
            token_input.fill("invalid-length")
            page.locator("#loginButton").click()
            status_text = page.locator("#loginStatus").inner_text()
            require("64 hexadecimal characters" in status_text, "invalid admin-token format is rejected in the browser", checks)
            require(not login_requests, "invalid token is rejected without sending a login request", checks)
            stored = page.evaluate(
                "({admin: sessionStorage.getItem('mds_owner_admin_token'), session: sessionStorage.getItem('mds_owner_session_token')})"
            )
            require(stored["admin"] is None and stored["session"] is None, "no admin token or session is persisted before authentication", checks)

            unauth = page.request.get(BASE_URL + "/api/admin/payments?status=pending", timeout=25000)
            report["api_unauthorized_http"] = unauth.status
            require(unauth.status == 403, "payment records remain protected from unauthenticated requests", checks)
            unauth_headers = unauth.all_headers()
            require("no-store" in unauth_headers.get("cache-control", "").lower(), "unauthenticated payment response is not cached", checks)

            report["page_errors"] = page_errors
            report["console_errors"] = console_errors
            report["login_requests_after_invalid_input"] = login_requests
            require(not page_errors, "owner console has no uncaught browser exceptions", checks)
            require(not console_errors, "owner console has no browser console errors", checks)
            browser.close()

        report["status"] = "PASS"
        print("OWNER CONSOLE DEPLOYED BROWSER CHECK: PASS", flush=True)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {str(error)[:500]}"
        print(f"FAIL owner console browser check: {type(error).__name__}: {str(error)[:500]}", file=sys.stderr, flush=True)
    finally:
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({key: report[key] for key in ("status", "base_url", "expected_sha", "actual_sha", "owner_http", "api_unauthorized_http", "checks", "error") if key in report}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
