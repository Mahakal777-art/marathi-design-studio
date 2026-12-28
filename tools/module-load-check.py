#!/usr/bin/env python3
"""A116 exact-SHA browser verification for the deployed Pages preview.

Usage:
  BASE_URL=https://<preview> EXPECTED_COMMIT=<40-char-sha> python tools/module-load-check.py
"""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765").rstrip("/")
EXPECTED_COMMIT = os.environ.get("EXPECTED_COMMIT", "").strip()
USER_AGENT = "MDS-A116-preview-verifier/1.0"
EVIDENCE_DIR = Path(os.environ.get("A116_EVIDENCE_DIR", "artifacts"))
SCREENSHOT = EVIDENCE_DIR / "a116-preview-business.png"
REPORT = EVIDENCE_DIR / "a116-result.json"


def fetch(path, timeout=30, cache_bust=False):
    url = BASE_URL + path
    if cache_bust:
        url += ("&" if "?" in url else "?") + "verify=" + str(int(time.time() * 1000))
    request = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    })
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read()


def navigate_with_retry(page, url, *, max_attempts=3, delay_ms=2000):
    """Retry only transient HTTP responses; a final non-200 remains a hard failure."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")
    if delay_ms < 0:
        raise ValueError("delay_ms cannot be negative.")

    retryable_statuses = {404, 429, 500, 502, 503, 504}
    attempts = []
    response = None

    for number in range(1, max_attempts + 1):
        response = page.goto(url, wait_until="networkidle", timeout=30000)
        status = None if response is None else response.status
        attempts.append({
            "attempt": number,
            "status": status,
            "url": None if response is None else response.url,
        })
        if status == 200 or status not in retryable_statuses:
            break
        if number < max_attempts:
            page.wait_for_timeout(delay_ms)

    return response, attempts


def write_report(report):
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    report = {
        "criterion": "A116",
        "base_url": BASE_URL,
        "expected_commit": EXPECTED_COMMIT,
        "actual_commit": None,
        "build_info_http": None,
        "service_worker_http": None,
        "module_count": 0,
        "modules_missing": [],
        "app_booted": False,
        "business_poster_choices": 0,
        "failed_requests": [],
        "page_errors": [],
        "console_errors": [],
        "external_font_requests": [],
        "navigation_attempts": [],
        "navigation_status": None,
        "navigation_final_url": None,
        "screenshot": str(SCREENSHOT),
        "status": "FAIL",
    }

    try:
        if not re.fullmatch(r"[0-9a-f]{40}", EXPECTED_COMMIT):
            raise ValueError("EXPECTED_COMMIT must be a full 40-character lowercase Git SHA.")

        # Pages can briefly serve the previous deployment's build-info.json at the edge.
        # Retry with a cache-busting URL until the new exact SHA is visible, then fail.
        deadline = time.time() + 90
        while True:
            status, build_bytes = fetch("/build-info.json", cache_bust=True)
            report["build_info_http"] = status
            if status != 200:
                raise RuntimeError(f"/build-info.json returned HTTP {status}.")
            build_info = json.loads(build_bytes.decode("utf-8"))
            actual_commit = build_info.get("commit_sha", "")
            report["actual_commit"] = actual_commit
            if actual_commit == EXPECTED_COMMIT:
                break
            if time.time() >= deadline:
                raise RuntimeError(
                    f"Deployed Pages commit mismatch: {actual_commit!r} != {EXPECTED_COMMIT!r}."
                )
            time.sleep(3)

        sw_status, sw_bytes = fetch("/sw.js")
        report["service_worker_http"] = sw_status
        if sw_status != 200:
            raise RuntimeError(f"/sw.js returned HTTP {sw_status}.")
        modules = sorted(set(re.findall(
            rb'"(/js/[^"]+\.mjs)"', sw_bytes
        )))
        if not modules:
            raise RuntimeError("No application ES modules were found in the deployed service worker.")
        report["module_count"] = len(modules)

        for raw_module in modules:
            module = raw_module.decode("ascii")
            try:
                module_status, _ = fetch(module)
            except HTTPError as error:
                module_status = error.code
            if module_status != 200:
                report["modules_missing"].append({"path": module, "http_status": module_status})

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 430, "height": 950})
            failed = []
            page_errors = []
            console_errors = []
            external_fonts = []

            page.on("requestfailed", lambda request: failed.append({
                "url": request.url.split("?", 1)[0],
                "failure": request.failure,
            }))
            page.on("response", lambda response: failed.append({
                "url": response.url.split("?", 1)[0],
                "http_status": response.status,
            }) if response.status >= 400 else None)
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on("console", lambda message: console_errors.append(message.text)
                    if message.type == "error" else None)
            page.on("request", lambda request: external_fonts.append(
                request.url.split("?", 1)[0]
            ) if "fonts.g" in request.url else None)

            try:
                response, navigation_attempts = navigate_with_retry(page, BASE_URL)
                report["navigation_attempts"] = navigation_attempts
                report["navigation_status"] = None if response is None else response.status
                report["navigation_final_url"] = None if response is None else response.url
                if response is None or response.status != 200:
                    raise RuntimeError(
                        f"Application navigation did not return HTTP 200 after "
                        f"{len(navigation_attempts)} attempt(s): "
                        f"{None if response is None else response.status}."
                    )
                page.wait_for_function(
                    "() => document.querySelector('#projectSelect')?.value",
                    timeout=25000,
                )
                page.wait_for_timeout(600)
                page.locator('.tabs [data-tab="business"]').click()
                page.wait_for_timeout(900)
                report["app_booted"] = (
                    page.locator("#preview").is_visible()
                    and page.locator("#projectSelect").input_value() != ""
                )
                report["business_poster_choices"] = page.locator(
                    "#businessPosterTemplates [data-poster-template]"
                ).count()
                EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(SCREENSHOT), full_page=False)
            finally:
                report["failed_requests"] = failed
                report["page_errors"] = page_errors
                report["console_errors"] = console_errors
                report["external_font_requests"] = external_fonts
                browser.close()

        report["status"] = "PASS" if (
            report["build_info_http"] == 200
            and report["actual_commit"] == EXPECTED_COMMIT
            and report["service_worker_http"] == 200
            and report["module_count"] > 0
            and not report["modules_missing"]
            and report["app_booted"]
            and report["business_poster_choices"] == 6
            and not report["failed_requests"]
            and not report["page_errors"]
            and not report["console_errors"]
            and not report["external_font_requests"]
        ) else "FAIL"
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"

    write_report(report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("A116 RESULT:", report["status"])
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
