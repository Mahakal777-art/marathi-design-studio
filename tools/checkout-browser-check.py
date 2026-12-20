#!/usr/bin/env python3
"""Real-browser checkout and late-payment walk-through against a local or staging Worker.

Uses synthetic/local env values only. Writes screenshots under docs/screens.
Run with CHECKOUT_BASE_URL, CHECKOUT_OFFER_SLUG, CHECKOUT_OWNER_TOKEN and
CHECKOUT_ADMIN_TOKEN when pointing at a non-default local Worker.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = os.environ.get("CHECKOUT_BASE_URL", "http://127.0.0.1:8791").rstrip("/")
OFFER_SLUG = os.environ.get("CHECKOUT_OFFER_SLUG", "a" * 32)
OWNER_TOKEN = os.environ.get("CHECKOUT_OWNER_TOKEN", "c" * 64)
ADMIN_TOKEN = os.environ.get("CHECKOUT_ADMIN_TOKEN", "b" * 64)
SCREEN_DIR = ROOT / "docs" / "screens"
REPORT_PATH = ROOT / "artifacts" / "checkout-browser-check.json"
LATE_ONE = "MDS-" + "D" * 24
LATE_TWO = "MDS-" + "E" * 24
checks: list[str] = []


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    checks.append(message)
    print("PASS", message, flush=True)


def attach_errors(page, errors: list[str]) -> None:
    page.on("pageerror", lambda error: errors.append("pageerror: " + str(error)))
    page.on("console", lambda message: errors.append("console: " + message.text) if message.type == "error" else None)


def owner_context(browser, viewport):
    context = browser.new_context(viewport=viewport)
    context.add_init_script(
        "localStorage.setItem('mds_active_offer_slug', %s);"
        "localStorage.setItem('mds_offer_owner_' + %s, %s);"
        % (json.dumps(OFFER_SLUG), json.dumps(OFFER_SLUG), json.dumps(OWNER_TOKEN))
    )
    return context


def checkout_walkthrough(browser, errors: list[str]) -> str:
    context = owner_context(browser, {"width": 390, "height": 844})
    page = context.new_page()
    attach_errors(page, errors)
    page.goto(BASE_URL + "/checkout.html?plan=pro_monthly&offer=" + OFFER_SLUG, wait_until="domcontentloaded", timeout=30000)
    expect(page.locator("#checkoutState")).to_be_visible(timeout=20000)
    expect(page.locator("#qrImage")).to_have_attribute("src", re.compile(r"/api/payments/MDS-[A-F0-9]{24}/qr\.svg"), timeout=15000)
    page.wait_for_timeout(300)
    amount = page.locator("#exactAmount").inner_text()
    require(amount.startswith("₹99."), "checkout shows exact monthly amount with paise suffix: " + amount)
    require(page.locator("#payeeName").inner_text() == "QA Merchant", "checkout shows the configured payee name")
    require(page.locator("#upiId").inner_text().endswith("@example"), "checkout shows the configured UPI ID")
    require(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1"), "checkout fits 390px without horizontal scroll")
    page.screenshot(path=str(SCREEN_DIR / "checkout-390.png"), full_page=True)
    reference = page.locator("#orderRef").inner_text()
    require(reference.startswith("MDS-"), "checkout shows an order-specific payment reference")

    page.locator("#paidButton").click()
    expect(page.locator("#utrStep")).to_be_visible()
    page.locator("#utrInput").fill("123")
    page.locator("#utrSubmitButton").click()
    expect(page.locator("#utrError")).to_contain_text("१२ अंक")
    require(True, "UTR form rejects a value that is not 12 digits")
    page.locator("#utrInput").fill("123456789012")
    page.locator("#utrSubmitButton").click()
    expect(page.locator("#pendingStep")).to_be_visible(timeout=15000)
    pending_text = page.locator("#pendingStep").inner_text()
    require("पडताळणी बाकी" in pending_text and "मंजूर" in pending_text, "submitted UTR shows Verification pending, never Paid")
    require(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1"), "pending checkout fits 390px without horizontal scroll")
    page.screenshot(path=str(SCREEN_DIR / "checkout-pending-390.png"), full_page=True)

    page.goto(BASE_URL + "/checkout.html?ref=" + reference, wait_until="domcontentloaded", timeout=30000)
    expect(page.locator("#statusContent")).to_be_visible(timeout=15000)
    status_text = page.locator("#statusBanner").inner_text()
    require("UTR नोंदवला" in status_text and "पडताळणी बाकी" in status_text, "order status page shows submitted UTR and pending verification")
    page.screenshot(path=str(SCREEN_DIR / "order-status-390.png"), full_page=True)
    context.close()

    context = owner_context(browser, {"width": 1280, "height": 900})
    page = context.new_page()
    attach_errors(page, errors)
    page.goto(BASE_URL + "/checkout.html?plan=pro_yearly&offer=" + OFFER_SLUG, wait_until="domcontentloaded", timeout=30000)
    expect(page.locator("#checkoutState")).to_be_visible(timeout=20000)
    expect(page.locator("#qrImage")).to_have_attribute("src", re.compile(r"/api/payments/MDS-[A-F0-9]{24}/qr\.svg"), timeout=15000)
    page.wait_for_timeout(300)
    require(page.locator("#exactAmount").inner_text().startswith("₹499."), "yearly checkout shows exact amount with paise suffix")
    page.screenshot(path=str(SCREEN_DIR / "checkout-1280.png"), full_page=True)
    context.close()
    return reference


def late_approval_walkthrough(browser, viewport, late_ref: str, screenshot_name: str, errors: list[str]) -> None:
    context = browser.new_context(viewport=viewport)
    page = context.new_page()
    attach_errors(page, errors)
    page.goto(BASE_URL + "/owner", wait_until="networkidle", timeout=30000)
    page.locator("#token").fill(ADMIN_TOKEN)
    page.locator("#loginButton").click()
    expect(page.locator("#dashboard")).to_be_visible(timeout=15000)
    card = page.locator("#list article").filter(has_text=late_ref)
    expect(card).to_have_count(1, timeout=15000)
    expect(card).to_contain_text("EXPIRED, UTR submitted")
    page.screenshot(path=str(SCREEN_DIR / screenshot_name), full_page=True)
    dialog_messages: list[str] = []

    def accept(dialog) -> None:
        dialog_messages.append(dialog.message)
        dialog.accept()

    page.once("dialog", accept)
    card.get_by_role("button", name="Approve late payment").click()
    expect(page.locator("#list article").filter(has_text=late_ref)).to_have_count(0, timeout=15000)
    require(len(dialog_messages) == 1 and "independently checked the exact credit" in dialog_messages[0], "late-payment action asks for independent bank-credit verification at " + str(viewport["width"]) + "px")
    context.close()


def main() -> int:
    SCREEN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    report = {"base_url": BASE_URL, "real_payment": False, "checks": checks, "errors": errors, "screenshots": []}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                checkout_walkthrough(browser, errors)
                late_approval_walkthrough(browser, {"width": 390, "height": 844}, LATE_ONE, "owner-late-390.png", errors)
                late_approval_walkthrough(browser, {"width": 1280, "height": 900}, LATE_TWO, "owner-late-1280.png", errors)
            finally:
                browser.close()
        require(not errors, "browser walk-through has no page or console errors: " + repr(errors[:5]))
        report["screenshots"] = sorted(
            str(path.relative_to(ROOT)).replace("\\", "/")
            for path in SCREEN_DIR.glob("*.png")
        )
        report["status"] = "PASS"
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("PASS checkout and late-payment browser walk-through")
        return 0
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = f"{type(error).__name__}: {str(error)[:600]}"
        report["errors"] = errors[:10]
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("FAIL checkout browser check:", report["error"], flush=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
