#!/usr/bin/env python3
"""Check the publish error path without touching a database.

Intercepts POST /api/offers and returns the given status/body, then reads the
offer status line. Runs against a local server.

Usage: BASE_URL=http://127.0.0.1:8787/ py -3 tools/diag-publish-error.py mock
"""
from __future__ import annotations

import json
import os
from playwright.sync_api import sync_playwright

BASE = os.environ["BASE_URL"].rstrip("/") + "/"
MODE = os.environ.get("MODE", "mock")

CASES = [
    (400, {"error": "This business has reached its active offer limit."}, "active offer limit"),
    (429, {"error": "Too many requests."}, "rate limited json"),
    (429, "", "rate limited empty body"),
    (503, {"error": "unavailable"}, "service unavailable"),
]


def run(page, status, body, label):
    def handler(route):
        headers = {"Content-Type": "application/json"} if body else {"Content-Type": "text/plain"}
        route.fulfill(status=status, headers=headers, body=json.dumps(body) if body else "")

    page.route("**/api/offers", handler)
    page.click("#btnCreateOffer")
    page.wait_for_timeout(2500)
    text = page.locator("#offerStatus").inner_text()
    print(f"{label}: {status} -> {text!r}")
    page.unroute("**/api/offers")
    return text


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.goto(BASE, wait_until="load")
        page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=30000)
        page.locator('.tab[data-tab="business"]').first.click()
        page.fill("#bizName", "मॉक तपासणी दुकान")
        page.fill("#bizPhone", "9000000999")
        page.wait_for_timeout(400)
        for status, body, label in CASES:
            run(page, status, body, label)
        ctx.close()
        browser.close()


if __name__ == "__main__":
    main()
