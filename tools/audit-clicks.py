#!/usr/bin/env python3
"""Click-through audit at 360px against a running base URL.

Usage: BASE_URL=https://preview... py -3 tools/audit-clicks.py
"""
from __future__ import annotations
import hashlib, json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = os.environ["BASE_URL"].rstrip("/") + "/"
OUT = Path("test-results/clicks")
OUT.mkdir(parents=True, exist_ok=True)
issues = []


def note(kind, detail):
    issues.append({"kind": kind, "detail": detail})
    print(f"[{kind}] {detail}")


def canvas_hash(page):
    return page.evaluate("() => document.getElementById('preview').toDataURL().slice(-8000)")


def click_expect_change(page, sel, label, wait=600):
    try:
        if page.locator(sel).count() == 0:
            note("missing", f"{label}: selector {sel} not found")
            return
        before = canvas_hash(page)
        page.locator(sel).first.click(timeout=5000)
        page.wait_for_timeout(wait)
        after = canvas_hash(page)
        if before == after:
            note("no-change", f"{label}: click had no visible effect")
    except Exception as e:
        note("click-fail", f"{label}: {type(e).__name__} {str(e)[:120]}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 360, "height": 780}, is_mobile=True,
                                  has_touch=True, accept_downloads=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: note("pageerror", str(e)[:160]))
        page.on("response", lambda r: note("http", f"{r.status} {r.url[:100]}") if r.status >= 400 else None)
        page.on("dialog", lambda d: d.accept())
        page.goto(BASE, wait_until="load")
        page.wait_for_timeout(1500)

        # quote studio
        page.locator('.tab[data-tab="quote"]').first.click()
        page.wait_for_timeout(600)
        click_expect_change(page, "#qCats button:nth-child(2)", "quote category 2")
        click_expect_change(page, "#qList button:nth-child(2)", "quote item 2")
        click_expect_change(page, "#btnDice", "quote dice")
        click_expect_change(page, "#themes [data-t='warli']", "theme warli")
        click_expect_change(page, "#fonts [data-f='Rozha One']", "font Rozha")
        click_expect_change(page, "#sizeSeg [data-s='story']", "size story")
        click_expect_change(page, "#stickers", "stickers toggle")
        click_expect_change(page, "#watermark", "watermark toggle")
        page.screenshot(path=str(OUT / "01-quote.png"))

        # biodata
        page.locator('.tab[data-tab="biodata"]').first.click()
        page.wait_for_timeout(500)
        click_expect_change(page, "#bdSample", "biodata sample")
        click_expect_change(page, "#bdPhotoShape [data-v='portrait']", "biodata photo shape", 900)
        click_expect_change(page, "#bdClear", "biodata clear")
        page.screenshot(path=str(OUT / "02-biodata.png"))

        # invite
        page.locator('.tab[data-tab="invite"]').first.click()
        page.wait_for_timeout(500)
        click_expect_change(page, "#invVerseNext", "invite verse next")
        page.screenshot(path=str(OUT / "03-invite.png"))

        # business
        page.locator('.tab[data-tab="business"]').first.click()
        page.wait_for_selector("#bizName", state="visible", timeout=15000)
        page.wait_for_timeout(500)
        types = page.locator("#bizTypes button")
        note("info", f"business types: {types.count()}")
        for i in range(min(types.count(), 8)):
            label = types.nth(i).inner_text().strip()[:14]
            click_expect_change(page, f"#bizTypes button:nth-child({i+1})", f"business type {label}", 700)
        click_expect_change(page, "#bizThemes [data-biz-theme='warli']", "business theme warli")
        if page.locator("#bizTemplatePack option").count() > 1:
            page.select_option("#bizTemplatePack", index=3)
            click_expect_change(page, "#bizApplyTemplatePack", "template pack apply", 900)
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / "04-business.png"))

        # editor layers
        page.click("#addTextLayer")
        page.wait_for_timeout(400)
        n = page.locator("#layerList [data-layer-id]").count()
        note("info", f"layer count after add: {n}")
        click_expect_change(page, "#layerList [data-layer-id]:nth-child(1)", "select layer 1", 500)
        click_expect_change(page, "#toggleLayerVisibility", "hide layer", 500)
        click_expect_change(page, "#toggleLayerVisibility", "show layer", 500)
        click_expect_change(page, "#toggleLayerLock", "lock layer", 500)
        click_expect_change(page, "#toggleLayerLock", "unlock layer", 500)
        click_expect_change(page, "#bringForward", "bring forward", 500)
        click_expect_change(page, "#sendBackward", "send backward", 500)
        click_expect_change(page, "#btnUndo", "undo")
        click_expect_change(page, "#btnRedo", "redo")
        page.screenshot(path=str(OUT / "05-layers.png"))

        # guides / faq
        dets = page.locator("#guides details")
        note("info", f"guide details: {dets.count()}")
        if dets.count():
            dets.first.locator("summary").click()
            page.wait_for_timeout(300)
            if not dets.first.evaluate("e => e.open"):
                note("guide", "guide accordion did not open")

        # header share
        try:
            page.click("#btnShareSite", timeout=4000)
            page.wait_for_timeout(800)
            note("info", "header share clicked")
        except Exception as e:
            note("click-fail", f"header share {type(e).__name__}")

        # footer buttons
        for m in ["about", "privacy", "terms", "contact"]:
            page.locator(f'footer [data-modal="{m}"]').first.click()
            page.wait_for_timeout(400)
            if not page.locator("#modal").is_visible():
                note("modal", f"{m} did not open")
            page.locator("#modalX").click()
            page.wait_for_timeout(250)
        for tab in ["quote", "biodata", "invite", "business"]:
            page.locator(f'footer [data-goto="{tab}"]').first.click()
            page.wait_for_timeout(500)
            active = page.evaluate("document.querySelector('.tab.active')?.dataset.tab")
            if active != tab:
                note("footer", f"footer goto {tab} activated {active}")

        # 404 route
        r = page.goto(BASE + "this-page-does-not-exist", wait_until="load")
        note("info", f"404 route status {r.status}")
        page.screenshot(path=str(OUT / "06-404.png"))

        ctx.close()
        browser.close()

    (OUT / "issues.json").write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [i for i in issues if i["kind"] not in ("info",)]
    print("PROBLEMS:", len(bad))


if __name__ == "__main__":
    main()
