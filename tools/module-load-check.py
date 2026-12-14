#!/usr/bin/env python3
"""A116 evidence: every required ES module loads from the served origin and the app boots.

Usage: BASE_URL=https://<preview> py -3 tools/module-load-check.py
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765").rstrip("/")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"}


def fetch(path, timeout=30):
    request = Request(BASE_URL + path, headers=UA)
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read().decode("utf-8", "replace")


def main():
    status, worker_ok = None, None
    status, build_info = fetch("/build-info.json")
    commit = json.loads(build_info).get("commit_sha", "")
    print("build-info", status, commit[:7])

    seen, missing = set(), []
    modules = set(re.findall(r'"(/js/[^"]+\.mjs)"', fetch("/sw.js")[1]))
    for module in sorted(modules):
        code, _ = fetch(module)
        seen.add(module)
        if code != 200:
            missing.append((module, code))
    print("core modules checked", len(seen), "missing", missing)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 430, "height": 950})
        failed, external = [], []
        page.on("requestfailed", lambda r: failed.append(r.url))
        page.on("response", lambda r: failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        page.on("request", lambda r: external.append(r.url) if "fonts.g" in r.url else None)
        page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
        page.wait_for_function("() => document.querySelector('#projectSelect')?.value", timeout=25000)
        page.wait_for_timeout(600)
        page.locator('.tabs [data-tab="business"]').click()
        page.wait_for_timeout(900)
        booted = page.locator("#preview").is_visible() and page.locator("#projectSelect").input_value() != ""
        poster = page.locator("#businessPosterTemplates [data-poster-template]").count()
        page.screenshot(path="test-results/acceptance/preview-business.png", full_page=False)
        browser.close()

    ok = status == 200 and not missing and booted and poster == 6 and not failed and not external
    print("booted", booted, "poster choices", poster, "failed requests", failed[:4], "external font requests", len(external))
    print("A116 RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
