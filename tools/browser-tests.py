#!/usr/bin/env python3
"""Playwright browser regression suite for Marathi Design Studio.

Run from the project root:
  python -m pip install playwright
  playwright install chromium
  python tools/browser-tests.py

BASE_URL may be supplied for a deployed preview. Tests deliberately distinguish
browser-native APIs that are stubbed (print/share/clipboard) from real features.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from browser_evidence import build_report, write_report
from playwright.sync_api import sync_playwright, expect

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765/")
OUTPUT_DIR = Path(os.environ.get("PLAYWRIGHT_OUTPUT_DIR", "test-results"))
PASS = []
FAIL = []
OUTCOMES = []


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def save_report(started_at):
    report = build_report(BASE_URL, OUTCOMES, started_at, utc_now())
    json_path, html_path = write_report(OUTPUT_DIR, report)
    print(f"JSON report: {json_path}")
    print(f"HTML report: {html_path}")


def check(name, fn, page):
    started = perf_counter()
    try:
        fn()
        PASS.append(name)
        OUTCOMES.append({"name": name, "status": "PASS", "duration_ms": round((perf_counter() - started) * 1000)})
        print(f"PASS  {name}")
    except Exception as exc:  # retain failure text and a screenshot for diagnosis
        FAIL.append((name, str(exc)))
        screenshot = None
        try:
            OUTPUT_DIR.joinpath("screenshots").mkdir(parents=True, exist_ok=True)
            screenshot = OUTPUT_DIR.joinpath("screenshots", f"failure-{len(FAIL):02d}.png")
            page.screenshot(path=str(screenshot), full_page=True)
            screenshot = str(screenshot)
        except Exception:
            screenshot = None
        OUTCOMES.append({"name": name, "status": "FAIL", "duration_ms": round((perf_counter() - started) * 1000), "error": str(exc), "screenshot": screenshot})
        print(f"FAIL  {name}: {exc}")


def main():
    started_at = utc_now()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        executable = "/usr/bin/chromium" if Path("/usr/bin/chromium").exists() else None
        browser = p.chromium.launch(headless=True, executable_path=executable)
        context = browser.new_context(accept_downloads=True, viewport={"width": 1440, "height": 1100})
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = context.new_page()
        browser_errors = []
        page.on("pageerror", lambda error: browser_errors.append(f"pageerror: {error}"))
        page.on("console", lambda message: browser_errors.append(f"console: {message.text}") if message.type == "error" else None)
        page.on("requestfailed", lambda request: browser_errors.append(f"requestfailed: {request.url} — {request.failure}"))
        try:
            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
            page.locator("#preview").wait_for(state="visible", timeout=10000)
        except Exception as exc:
            OUTCOMES.append({"name": "application navigation and ready state", "status": "BLOCKED", "error": str(exc)})
            print(f"BLOCKED: browser could not navigate to {BASE_URL}: {exc}", file=sys.stderr)
            print("This is an environment/navigation block, not a product test failure.", file=sys.stderr)
            try:
                context.tracing.stop(path=str(OUTPUT_DIR / "browser-trace.zip"))
            finally:
                save_report(started_at)
                browser.close()
            return 2

        def app_shell():
            expect(page.locator("#preview")).to_be_visible()
            expect(page.locator("#projectSelect")).to_be_visible()
            assert page.locator(".tabs [data-tab]").count() == 4
            assert page.locator("#qCats [data-category]").count() == 12
        check("application shell and four studios render", app_shell, page)

        def quote_workflow():
            page.locator("#qText").fill("मराठी मजकूर चाचणी")
            expect(page.locator("#qCount")).to_have_text(str(len("मराठी मजकूर चाचणी")))
            page.locator('#qCats [data-category]').nth(1).click()
            assert page.locator("#qList .qitem").count() > 0
            page.locator('#themes [data-t="mumbai"]').click()
            assert "active" in (page.locator('#themes [data-t="mumbai"]').get_attribute("class") or "")
            assert page.locator("#fonts [data-f]").count() == 5
            assert page.locator("#textColors [data-color]").count() == 8
        check("quote category, custom text, counter, theme, fonts and colors", quote_workflow, page)

        def font_choices():
            buttons = page.locator("#fonts [data-f]")
            assert buttons.count() == 5
            for index in range(buttons.count()):
                button = page.locator("#fonts [data-f]").nth(index)
                family = button.get_attribute("data-f")
                button.click()
                expect(page.locator(f'#fonts [data-f="{family}"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
                page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                page.evaluate("() => document.fonts.ready.then(() => true)")
                loaded = page.evaluate("(family) => ({ check: document.fonts.check('24px ' + JSON.stringify(family)), faces: [...document.fonts].filter(face => face.family.replaceAll('\\\"', '') === family).map(face => face.status) })", family)
                assert loaded["check"] and "loaded" in loaded["faces"], f"font did not become available after canvas render: {family}; faces={loaded['faces']}"
        check("A051 all five Marathi font choices load and become active", font_choices, page)

        def color_choices():
            colors = page.locator("#textColors [data-color]")
            assert colors.count() == 8
            values = [colors.nth(index).get_attribute("data-color") for index in range(colors.count())]
            for value in values:
                page.locator(f'#textColors [data-color="{value}"]').click()
                selected = page.locator(f'#textColors [data-color="{value}"]')
                assert "active" in (selected.get_attribute("class") or ""), f"color not selected: {value}"
        check("A052 all eight text colours can be selected", color_choices, page)

        def format_dimensions():
            for key, expected in [("square", (1080, 1080)), ("story", (1080, 1920))]:
                page.locator(f'#sizeSeg [data-s="{key}"]').click()
                dimensions = page.locator("#preview").evaluate("(canvas) => [canvas.width, canvas.height]")
                assert tuple(dimensions) == expected, f"{key}: expected {expected}, got {dimensions}"
        check("A056 square and story format selection updates real canvas dimensions", format_dimensions, page)

        def form_undo_redo():
            page.locator('.tabs [data-tab="quote"]').click()
            original = page.locator("#qText").input_value()
            changed = "A071 फॉर्म undo redo मराठी चाचणी"
            page.locator("#qText").fill(changed)
            page.wait_for_timeout(550)
            page.locator("#btnUndo").click()
            expect(page.locator("#qText")).to_have_value(original)
            page.locator("#btnRedo").click()
            expect(page.locator("#qText")).to_have_value(changed)
        check("A071 form-field edits undo and redo through the UI", form_undo_redo, page)

        def biodata_workflow():
            page.locator('.tabs [data-tab="biodata"]').click()
            page.locator("#bdSample").click()
            expect(page.locator("#bdName")).not_to_have_value("")
            saved_header = page.locator("#bdHeader").input_value()
            saved_gender = page.locator("#bdGender").input_value()
            clear_dialogs = []
            def accept_clear_confirmation(dialog):
                clear_dialogs.append(dialog.message)
                dialog.accept()
            page.once("dialog", accept_clear_confirmation)
            page.locator("#bdClear").click()
            assert clear_dialogs == ["बायोडाटा माहिती रिकामी करायची आहे का?"]
            expect(page.locator("#bdName")).to_have_value("")
            expect(page.locator("#bdHeader")).to_have_value(saved_header)
            expect(page.locator("#bdGender")).to_have_value(saved_gender)
            expect(page.locator("#btnPrint")).to_be_visible()
        check("biodata sample and clear semantics", biodata_workflow, page)

        def invitation_workflow():
            page.locator('.tabs [data-tab="invite"]').click()
            assert page.locator("#invTypes [data-inv-type]").count() == 8
            page.locator("#invTypes [data-inv-type]").nth(1).click()
            expect(page.locator("#invName1")).to_be_visible()
            assert page.locator("#invName1").is_enabled()
        check("all eight invitation event choices and dynamic form", invitation_workflow, page)

        def business_workflow():
            page.locator('.tabs [data-tab="business"]').click()
            assert page.locator("#bizTypes [data-biz-type]").count() == 8
            page.locator("#bizTypes [data-biz-type]").nth(1).click()
            page.locator("#bizName").fill("चाचणी दुकान")
            page.locator("#bizHead").fill("विशेष ऑफर")
            expect(page.locator("#bizName")).to_have_value("चाचणी दुकान")
        check("all eight business categories and editable business content", business_workflow, page)

        def layer_editor():
            page.locator("#addTextLayer").click()
            expect(page.locator("#layerText")).to_be_enabled()
            page.locator("#layerText").fill("नवीन संपादन स्तर")
            expect(page.locator("#layerText")).to_have_value("नवीन संपादन स्तर")
            page.locator("#toggleLayerLock").click()
            expect(page.locator("#layerText")).to_be_disabled()
            page.locator("#toggleLayerLock").click()
            page.locator("#btnUndo").click()
            page.locator("#btnRedo").click()
        check("layer add, text edit, lock and undo/redo controls", layer_editor, page)

        def projects_storage():
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(5, timeout=5000)
            current = page.locator("#projectSelect").input_value()
            page.locator("#projectTitle").fill("Browser persistence test")
            page.locator("#projectTitle").press("Tab")
            page.wait_for_timeout(800)
            record = page.evaluate("""async (id) => new Promise((resolve, reject) => {
              const request = indexedDB.open('marathi-design-studio');
              request.onerror = () => reject(request.error);
              request.onsuccess = () => { const db=request.result; const get=db.transaction('projects').objectStore('projects').get(id); get.onsuccess=()=>resolve(get.result || null); get.onerror=()=>reject(get.error); };
            })""", current)
            assert record and record["title"] == "Browser persistence test"
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator("#btnDeleteProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(4, timeout=5000)
        check("IndexedDB autosave and safe project deletion", projects_storage, page)

        def image_upload():
            # 1x1 PNG test fixture; upload processing is real, not mocked.
            png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000b49444154789c636000020000050001a5f645400000000049454e44ae426082")
            page.locator('.tabs [data-tab="quote"]').click()
            page.locator("#pPhoto").set_input_files({"name": "pixel.png", "mimeType": "image/png", "buffer": png})
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            expect(page.locator("#pZoom")).to_be_visible()
        check("photo upload and image asset workflow", image_upload, page)

        def photo_undo_redo():
            history_png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000b49444154789c636000020000050001a5f645400000000049454e44ae426082")
            page.locator("#btnNewProject").click()
            page.wait_for_timeout(300)
            page.locator("#pPhoto").set_input_files({"name": "history-pixel.png", "mimeType": "image/png", "buffer": history_png})
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#btnUndo").click()
            expect(page.locator("#pPhotoLbl")).to_contain_text("फोटो निवडा")
            page.locator("#btnRedo").click()
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह")
            page.locator("#pPhotoRemove").click()
            expect(page.locator("#pPhotoLbl")).to_contain_text("फोटो निवडा")
            page.locator("#btnUndo").click()
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह")
            page.locator("#btnRedo").click()
            expect(page.locator("#pPhotoLbl")).to_contain_text("फोटो निवडा")
        check("A073 photo upload and removal undo and redo through the UI", photo_undo_redo, page)

        def export_workflow():
            with page.expect_download(timeout=10000) as download_info:
                page.locator("#btnDownload").click()
            download = download_info.value
            assert download.suggested_filename.endswith(".png")
            page.evaluate("window.print = () => { window.__printCalled = true; }")
            page.locator('.tabs [data-tab="biodata"]').click()
            page.locator("#btnPrint").click()
            page.wait_for_function("window.__printCalled === true", timeout=10000)
        check("PNG download and biodata print invocation", export_workflow, page)

        def png_integrity():
            page.locator('.tabs [data-tab="quote"]').click()
            for key, expected in [("square", (1080, 1080)), ("story", (1080, 1920))]:
                page.locator(f'#sizeSeg [data-s="{key}"]').click()
                with page.expect_download(timeout=15000) as download_info:
                    page.locator("#btnDownload").click()
                download = download_info.value
                path = Path(download.path())
                data = path.read_bytes()
                assert data[:8] == bytes.fromhex("89504e470d0a1a0a"), "invalid PNG signature"
                assert data[12:16] == b"IHDR", "missing PNG IHDR chunk"
                dimensions = (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
                assert dimensions == expected, f"{key}: expected {expected}, got {dimensions}"
                assert b"IDAT" in data and data[-8:-4] == b"IEND", "PNG image data or IEND chunk missing"
                assert download.suggested_filename.startswith(f"suvichar-card-{key}-")
                assert download.suggested_filename.endswith(".png")
        check("A088 A089 and A093 downloaded PNG files have correct dimensions, chunks and names", png_integrity, page)

        def mobile_layout():
            page.set_viewport_size({"width": 390, "height": 844})
            expect(page.locator(".tabs")).to_be_visible()
            expect(page.locator("#preview")).to_be_visible()
            assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1")
        check("mobile viewport layout remains within screen width", mobile_layout, page)

        check("no uncaught browser console, page or request errors", lambda: assert_no_errors(browser_errors), page)
        context.tracing.stop(path=str(OUTPUT_DIR / "browser-trace.zip"))
        save_report(started_at)
        browser.close()

    print(f"\nBROWSER RESULT: {len(PASS)} PASS, {len(FAIL)} FAIL, {sum(1 for item in OUTCOMES if item['status'] == 'BLOCKED')} BLOCKED")
    for name, error in FAIL:
        print(f"- {name}: {error}")
    return 1 if FAIL else 0


def assert_no_errors(errors):
    assert not errors, "\n".join(errors)


if __name__ == "__main__":
    sys.exit(main())
