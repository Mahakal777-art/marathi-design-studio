#!/usr/bin/env python3
"""Local UI test of publish -> UPI payment panel -> owner console (wrangler dev --local)."""
from __future__ import annotations
import secrets
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8787/"


def admin_token():
    for line in Path("worker/.dev.vars").read_text(encoding="utf-8").splitlines():
        if line.startswith("ADMIN_VERIFICATION_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("no token")


results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)[:160]) if detail else ""))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(BASE, wait_until="load")
        page.wait_for_timeout(1500)
        print("info page width", page.evaluate("document.documentElement.scrollWidth"))

        page.locator('.tab[data-tab="business"]').first.click()
        page.wait_for_selector("#bizName", state="visible", timeout=15000)
        page.fill("#bizName", "पेमेंट चाचणी दुकान")
        page.fill("#bizHead", "पेमेंट चाचणी ऑफर")
        page.fill("#bizPhone", "9876500077")
        page.click("#btnCreateOffer")
        page.wait_for_selector("#offerLinkResult", state="visible", timeout=20000)
        link = page.get_attribute("#offerPublicLink", "href")
        check("publish offer", bool(link and "/o/" in link), link)

        page.click("#btnPayMonthly")
        page.wait_for_selector("#paymentResult", state="visible", timeout=15000)
        page.wait_for_timeout(1200)
        status = page.locator("#paymentStatus").inner_text()
        check("payment panel shows reference", "पेमेंट संदर्भ" in status, status)
        qr_ok = page.evaluate("() => { const i=document.getElementById('paymentQrImage'); return i.complete && i.naturalWidth>0; }")
        check("UPI QR image loads", qr_ok)
        page.screenshot(path="test-results/local-pay/01-payment.png", full_page=False)

        utr = secrets.token_hex(5).upper()
        page.fill("#paymentUtr", utr)
        page.click("#btnSubmitUtr")
        page.wait_for_timeout(1500)
        msg = page.locator("#paymentStatus").inner_text()
        check("UTR status shows pending verification", "तपास" in msg or "पडताळणी" in msg, msg)
        check("no page errors in app", not errors, errors[:2])

        # owner console
        admin = ctx.new_page()
        admin.on("dialog", lambda d: d.accept())
        admin.set_viewport_size({"width": 360, "height": 780})
        r = admin.goto(BASE + "owner", wait_until="load")
        check("/owner loads", r.status == 200, r.status)
        admin.fill("#token", admin_token())
        admin.click("#loginButton")
        admin.wait_for_selector("#dashboard", state="visible", timeout=15000)
        admin.wait_for_timeout(1200)
        check("owner dashboard visible", admin.locator("#dashboard").is_visible())
        text = admin.inner_text("#list")
        check("pending payment listed", utr in text or "9876500077" in text, text[:120])
        admin.screenshot(path="test-results/local-pay/02-owner.png", full_page=True)

        verify = admin.locator('.actions .verify').first
        if verify.count() == 0:
            check("verify button present", False, "no verify button")
        else:
            verify.click()
            admin.wait_for_timeout(1500)
            admin.locator('button[data-filter="verified"]').click()
            admin.wait_for_timeout(1000)
            check("verified payment in verified filter", "VERIFIED" in admin.inner_text("#list").upper())

        admin.click("#logout")
        admin.wait_for_timeout(800)
        check("logout returns to login", admin.locator("#login").is_visible())

        # cleanup
        page.bring_to_front()
        page.click("#btnDeleteOffer")
        page.wait_for_timeout(2000)
        check("offer deleted", "हटवली" in page.locator("#offerStatus").inner_text())
        ctx.close()
        browser.close()

    failed = [r for r in results if not r[1]]
    print(f"\nTOTAL {len(results)} checks, FAILED {len(failed)}")


if __name__ == "__main__":
    Path("test-results/local-pay").mkdir(parents=True, exist_ok=True)
    main()
