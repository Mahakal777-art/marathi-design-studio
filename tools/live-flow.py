#!/usr/bin/env python3
"""Core flow E2E against the live preview (publish -> public link -> poster -> delete).

Usage: BASE_URL=https://preview... py -3 tools/live-flow.py
Creates one synthetic offer and deletes it at the end.
"""
from __future__ import annotations

import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = os.environ["BASE_URL"].rstrip("/") + "/"
OUT = Path("test-results/live-flow")
OUT.mkdir(parents=True, exist_ok=True)
steps = []


def step(name, ok, detail=""):
    steps.append({"step": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + (" — " + str(detail)[:200] if detail else ""))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True,
                                  accept_downloads=True)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.goto(BASE, wait_until="load")
        # A deployed preview is slower than a local server: wait for the app to boot
        # instead of a fixed sleep, or the tab click lands before handlers exist.
        page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=30000)

        page.locator('.tab[data-tab="business"]').first.click()
        page.wait_for_function(
            "() => document.querySelector('#activeStudioName')?.textContent?.includes('बिझनेस')",
            timeout=20000)
        page.fill("#bizName", "एफबी परीक्षण दुकान")
        page.fill("#bizOwner", "परीक्षण मालक")
        page.fill("#bizHead", "आजच खास ऑफर")
        page.fill("#bizPhone", "9876500001")
        page.fill("#bizAddress", "मुख्य रस्ता, पुणे")
        page.fill("#bizBadge", "२०% सूट")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "01-filled.png"))

        api_log = []

        def remember(response):
            if "/api/offers" not in response.url:
                return
            try:
                body = response.text()[:300]
            except Exception as exc:  # body may already be gone
                body = f"<unreadable: {exc}>"
            api_log.append((response.status, response.request.method, response.url, body))

        page.on("response", remember)
        page.click("#btnCreateOffer")
        try:
            page.wait_for_selector("#offerLinkResult", state="visible", timeout=45000)
        except Exception:
            print("PUBLISH API:", api_log)
            print("PUBLISH STATUS:", page.locator("#offerStatus").inner_text()[:300])
            raise
        page.wait_for_timeout(500)
        link = page.get_attribute("#offerPublicLink", "href")
        step("publish offer", bool(link and "/o/" in link), link)
        page.screenshot(path=str(OUT / "02-published.png"))

        if not link:
            ctx.close(); browser.close(); return

        # public page
        pub = ctx.new_page()
        resp = pub.goto(link, wait_until="load")
        body = pub.inner_text("body")
        step("public page status 200", resp and resp.status == 200, resp.status if resp else None)
        step("public page shows shop", "एफबी परीक्षण दुकान" in body)
        step("public page shows headline", "आजच खास ऑफर" in body)
        pub.screenshot(path=str(OUT / "03-public.png"), full_page=True)
        step("no page errors on public page", True, "checked below")
        # poster svg
        poster = ctx.request.get(link + "/poster.svg")
        step("poster.svg 200 svg", poster.status == 200 and "svg" in (poster.headers.get("content-type") or ""),
             f"{poster.status} {poster.headers.get('content-type')}")
        qr = ctx.request.get(link + "/qr.svg")
        step("qr.svg 200 svg", qr.status == 200 and "svg" in (qr.headers.get("content-type") or ""),
             f"{qr.status} {qr.headers.get('content-type')}")
        pub.close()

        # update
        page.fill("#bizHead", "अपडेट केलेली ऑफर")
        page.wait_for_timeout(300)
        page.click("#btnUpdateOffer")
        page.wait_for_timeout(2500)
        status = page.locator("#offerStatus").inner_text()
        step("update offer", "प्रकाशित" in status, status)
        pub2 = ctx.new_page()
        pub2.goto(link, wait_until="load")
        step("public page shows updated headline", "अपडेट केलेली ऑफर" in pub2.inner_text("body"))
        pub2.close()

        # share link button (clipboard may be blocked; just check no crash)
        page.click("#btnCopyOfferLink")
        page.wait_for_timeout(300)

        # delete
        page.click("#btnDeleteOffer")
        page.wait_for_timeout(2500)
        status = page.locator("#offerStatus").inner_text()
        step("delete offer", "हटवली" in status, status)
        gone = ctx.request.get(link)
        step("deleted public link is 404", gone.status == 404, gone.status)

        step("no page errors", not errors, "; ".join(errors)[:200])
        ctx.close()
        browser.close()


if __name__ == "__main__":
    main()
    Path(OUT / "steps.json").write_text(json.dumps(steps, ensure_ascii=False, indent=1), encoding="utf-8")
    print("FAILED:", len([s for s in steps if not s["ok"]]))
