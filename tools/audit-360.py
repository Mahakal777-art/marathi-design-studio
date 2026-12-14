#!/usr/bin/env python3
"""Temporary 360px walkthrough audit. Not part of the committed test suite.

Usage: BASE_URL=http://127.0.0.1:8765/ py -3 tools/audit-360.py
"""
from __future__ import annotations

import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8765/")
TAG = os.environ.get("AUDIT_TAG", "local")
OUT = Path("test-results") / f"audit360-{TAG}"
OUT.mkdir(parents=True, exist_ok=True)
issues = []


def note(kind, detail):
    issues.append({"kind": kind, "detail": detail})
    print(f"[{kind}] {detail}")


def check_overflow(page, where):
    data = page.evaluate("""() => {
      const w = document.documentElement.clientWidth;
      const bad = [];
      for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect();
        if (r.width === 0) continue;
        if (r.right > w + 1 || r.left < -1) {
          const s = getComputedStyle(el);
          if (s.position === 'fixed' || s.visibility === 'hidden' || s.display === 'none') continue;
          let p = el.parentElement, clipped = false;
          while (p && p !== document.body) {
            const ps = getComputedStyle(p);
            if (ps.overflow !== 'visible' || ps.overflowX !== 'visible') { clipped = true; break; }
            p = p.parentElement;
          }
          if (!clipped) bad.push(el.tagName + '.' + (el.className && typeof el.className === 'string' ? el.className.split(' ')[0] : '') + '#' + (el.id || '') + ' right=' + Math.round(r.right));
        }
      }
      return { scroll: document.documentElement.scrollWidth - w, bad: bad.slice(0, 12) };
    }""")
    if data["scroll"] > 1:
        note("overflow", f"{where}: page scroll overflow {data['scroll']}px")
    for b in data["bad"]:
        note("overflow", f"{where}: {b}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 360, "height": 780},
                                  device_scale_factor=2, is_mobile=True, has_touch=True,
                                  service_workers="block", accept_downloads=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: note("pageerror", str(e)[:200]))
        page.on("requestfailed", lambda r: note("requestfailed", f"{r.method} {r.url[:90]} {r.failure}"))
        page.on("response", lambda r: note("http", f"{r.status} {r.url[:110]}") if r.status >= 400 else None)
        page.on("dialog", lambda d: (note("dialog", d.message[:80]), d.accept()))

        page.goto(BASE, wait_until="load")
        page.wait_for_timeout(1500)
        check_overflow(page, "home")
        page.screenshot(path=str(OUT / "01-home.png"))

        # discovery filters
        for f in ["creative", "family", "business", "all"]:
            page.locator(f'.discovery-filter[data-studio-filter="{f}"]').click()
            page.wait_for_timeout(200)
            visible = page.evaluate("""() => Array.from(document.querySelectorAll('.studio-card')).filter(c => c.offsetParent !== null).length""")
            note("info", f"filter {f}: {visible} cards visible")

        # tabs
        for tab in ["quote", "biodata", "invite", "business"]:
            page.locator(f'.tab[data-tab="{tab}"]').first.click()
            page.wait_for_timeout(600)
            ok = page.evaluate(f"""() => {{
              const v = document.querySelector('#view-{tab}');
              const active = document.querySelector('.tab.active');
              return {{ vis: v ? getComputedStyle(v).display !== 'none' : false, act: active ? active.dataset.tab : null }};
            }}""")
            if not ok["vis"] or ok["act"] != tab:
                note("tab", f"{tab}: visible={ok['vis']} activeTab={ok['act']}")
            check_overflow(page, f"tab-{tab}")
            page.screenshot(path=str(OUT / f"02-tab-{tab}.png"))

        # ---- quote studio ----
        page.locator('.tab[data-tab="quote"]').first.click()
        page.wait_for_timeout(400)
        cats = page.locator("#qCats button")
        note("info", f"quote categories: {cats.count()}")
        cats.first.click()
        page.wait_for_timeout(300)
        qitems = page.locator("#qList button, #qList [data-q]")
        note("info", f"quote items: {qitems.count()}")
        if qitems.count():
            qitems.nth(1).click()
            page.wait_for_timeout(300)
        page.fill("#qText", "श्री गणेशाय नमः। आपल्या दुकानात आजपासून खास सवलत.")
        page.fill("#pName", "परीक्षण नाव")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "03-quote-filled.png"))

        # export quote
        try:
            with page.expect_download(timeout=20000) as dl:
                page.click("#btnDownload")
            d = dl.value
            target = OUT / "export-quote.png"
            d.save_as(str(target))
            note("info", f"quote export ok {target.stat().st_size} bytes")
        except Exception as e:
            note("export", f"quote download {type(e).__name__}: {str(e)[:200]}")

        # ---- biodata ----
        page.locator('.tab[data-tab="biodata"]').first.click()
        page.wait_for_timeout(400)
        page.click("#bdSample")
        page.wait_for_timeout(700)
        check_overflow(page, "biodata-filled")
        page.screenshot(path=str(OUT / "04-biodata-sample.png"))
        try:
            with page.expect_download(timeout=20000) as dl:
                page.click("#btnDownload")
            dl.value.save_as(str(OUT / "export-biodata.png"))
            note("info", "biodata export ok")
        except Exception as e:
            note("export", f"biodata download {type(e).__name__}: {str(e)[:200]}")

        # ---- invite ----
        page.locator('.tab[data-tab="invite"]').first.click()
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / "05-invite.png"))

        # ---- business ----
        page.locator('.tab[data-tab="business"]').first.click()
        page.wait_for_timeout(600)
        for bid in ["bizName", "bizOwner", "bizPhone", "bizHead", "bizDesc", "bizPrice", "bizBadge", "bizValid", "bizAddress", "bizHours"]:
            el = page.locator("#" + bid)
            if el.count() == 0:
                note("missing", f"input #{bid} not found")
                continue
            try:
                el.fill("श्री स्वामी समर्थ ट्रेडर्स" if bid in ("bizName", "bizOwner") else ("9876543210" if bid == "bizPhone" else el.input_value() or "नमुना माहिती"))
            except Exception as e:
                note("form", f"#{bid} fill {type(e).__name__}")
        page.wait_for_timeout(700)
        check_overflow(page, "business-filled")
        page.screenshot(path=str(OUT / "06-business-filled.png"))
        note("info", "canvas visible: " + str(page.locator("#preview").is_visible()))

        # theme + font + size buttons
        for sel in ['#themes [data-t="warli"]', '#fonts [data-f="Rozha One"]', '#sizeSeg [data-s="story"]']:
            if page.locator(sel).count() == 0:
                note("missing", sel)
                continue
            page.locator(sel).first.click()
            page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / "07-business-story.png"))
        check_overflow(page, "business-story")

        # editor: add text layer, undo, redo, reset
        page.click("#addTextLayer")
        page.wait_for_timeout(300)
        note("info", f"layers after add: {page.locator('#layerList [data-layer-id]').count()}")
        page.click("#btnUndo")
        page.wait_for_timeout(200)
        page.click("#btnRedo")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "08-layers.png"))

        # footer modals
        for m in ["about", "privacy", "terms", "contact"]:
            btn = page.locator(f'footer [data-modal="{m}"]')
            if btn.count() == 0:
                note("missing", f"footer modal {m}")
                continue
            btn.first.click()
            page.wait_for_timeout(400)
            vis = page.locator("#modal").is_visible()
            text = page.locator("#modalBody").inner_text()[:40].replace("\n", " ")
            if not vis:
                note("modal", f"{m} did not open")
            page.screenshot(path=str(OUT / f"09-modal-{m}.png"))
            page.locator("#modalX").click()
            page.wait_for_timeout(300)
            if page.locator("#modal").is_visible():
                note("modal", f"{m} did not close")
            note("info", f"modal {m}: '{text}'")

        # publish flow (local server has no API => expect a clean error message)
        if page.locator("#btnCreateOffer").count():
            page.click("#btnCreateOffer")
            page.wait_for_timeout(2500)
            status = page.locator("#offerStatus").inner_text()[:120]
            note("info", f"publish status: {status}")
            page.screenshot(path=str(OUT / "10-publish.png"))

        ctx.close()
        browser.close()

    (OUT / "issues.json").write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"TOTAL ISSUES: {len([i for i in issues if i['kind'] not in ('info',)])}")


if __name__ == "__main__":
    main()
