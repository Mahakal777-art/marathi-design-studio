#!/usr/bin/env python3
"""Check the deployed owner console without the owner secret.

It proves: the console page loads, the login form is reachable, a wrong token is
refused with a visible message, and the owner payment API refuses anonymous and
wrong-token callers. It never asks for, reads or sends the real secret.

Usage: py -3 tools/owner-console-live-check.py
"""
from __future__ import annotations

import os
import urllib.error
import urllib.request

BASE = os.environ.get("WORKER_BASE_URL", "https://marathi-design-studio-platform.patilhemantt.workers.dev").rstrip("/")
WRONG = "0" * 64
checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))


def status_of(path, token=None):
    request = urllib.request.Request(BASE + path)
    # Cloudflare rejects the default urllib user agent (error 1010); name the client.
    request.add_header("User-Agent", "MDS-owner-console-check/1.0")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def main():
    page_status, html = status_of("/owner")
    check("owner console page loads", page_status == 200 and "owner" in html.lower(), str(page_status))
    check("login form and token field exist", 'id="token"' in html and 'id="login"' in html)
    check("no real secret is embedded in the page", "ADMIN_VERIFICATION_TOKEN" not in html)
    check("page is not indexable", "noindex" in html.lower())

    for path in ("/api/admin/payments?status=pending", "/api/admin/payments?status=all"):
        code, _ = status_of(path)
        check(f"anonymous {path} is refused", code == 403, str(code))
        code, body = status_of(path, WRONG)
        check(f"wrong-token {path} is refused", code == 403, f"{code} {body[:60]}")

    code, _ = status_of("/api/admin/session", None)
    check("session endpoint exists and needs a token", code in (403, 405, 401), str(code))

    browser_check()
    print("FAILED:", len([c for c in checks if not c[1]]))


def browser_check():
    """Sign in with a wrong token and read the message the console shows."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("SKIP browser login check: Playwright is not installed")
        return
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_context(viewport={"width": 360, "height": 780}).new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)[:160]))
        page.goto(BASE + "/owner", wait_until="domcontentloaded", timeout=30000)
        page.locator("#token").fill(WRONG)
        page.click("#loginButton")
        page.wait_for_timeout(4000)
        message = page.locator("#loginStatus").inner_text()
        check("wrong token shows a refusal in the console",
              any(word in message.lower() for word in ("invalid", "expired", "authorization", "failed")), message[:90])
        check("dashboard stays closed after a wrong token", page.locator("#dashboard").is_hidden())
        check("console reports no page errors", not errors, "; ".join(errors)[:120])
        browser.close()


if __name__ == "__main__":
    main()
