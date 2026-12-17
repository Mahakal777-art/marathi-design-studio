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

import base64
import os
import struct
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from time import perf_counter
from browser_evidence import build_report, write_report
from browser_request_monitor import is_navigation_abort
from playwright.sync_api import sync_playwright, expect

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765/")
OUTPUT_DIR = Path(os.environ.get("PLAYWRIGHT_OUTPUT_DIR", "test-results"))
PASS = []
FAIL = []
OUTCOMES = []


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def solid_png(width=64, height=64, rgba=(220, 30, 70, 255)):
    signature = bytes.fromhex("89504e470d0a1a0a")
    raw = b"".join(bytes([0]) + bytes(rgba) * width for _ in range(height))
    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def png_idat(data):
    if not data.startswith(bytes.fromhex("89504e470d0a1a0a")):
        raise AssertionError("download is not a PNG file")
    offset, chunks = 8, []
    while offset + 12 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + length]
        if len(payload) != length:
            raise AssertionError("truncated PNG chunk")
        if kind == b"IDAT":
            chunks.append(payload)
        offset += 12 + length
        if kind == b"IEND":
            break
    if not chunks:
        raise AssertionError("PNG contains no IDAT data")
    return b"".join(chunks)


def png_rgba_pixels(data):
    """Decode non-interlaced 8-bit RGBA PNG pixels without browser color conversion."""
    signature = bytes.fromhex("89504e470d0a1a0a")
    if not data.startswith(signature):
        raise AssertionError("image is not a PNG")
    offset, width, height, bit_depth, color_type, interlace = 8, None, None, None, None, None
    chunks = []
    while offset + 12 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + length]
        if len(payload) != length:
            raise AssertionError("truncated PNG chunk")
        if kind == b"IHDR":
            width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if compression != 0 or filtering != 0:
                raise AssertionError("unsupported PNG compression or filter method")
        elif kind == b"IDAT":
            chunks.append(payload)
        offset += 12 + length
        if kind == b"IEND":
            break
    if not chunks or bit_depth != 8 or color_type != 6 or interlace != 0:
        raise AssertionError("PNG must use non-interlaced 8-bit RGBA pixels")
    stride = width * 4
    raw = zlib.decompress(b"".join(chunks))
    if len(raw) != height * (stride + 1):
        raise AssertionError("PNG decompressed pixel length is invalid")
    pixels, previous, cursor = bytearray(), bytearray(stride), 0
    for _ in range(height):
        filter_type = raw[cursor]
        row = bytearray(raw[cursor + 1:cursor + 1 + stride])
        cursor += stride + 1
        for index in range(stride):
            left = row[index - 4] if index >= 4 else 0
            up = previous[index]
            upper_left = previous[index - 4] if index >= 4 else 0
            if filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = up
            elif filter_type == 3:
                predictor = (left + up) // 2
            elif filter_type == 4:
                estimate = left + up - upper_left
                distances = (abs(estimate - left), abs(estimate - up), abs(estimate - upper_left))
                predictor = (left, up, upper_left)[distances.index(min(distances))]
            elif filter_type == 0:
                predictor = 0
            else:
                raise AssertionError(f"unsupported PNG row filter: {filter_type}")
            row[index] = (row[index] + predictor) & 0xff
        pixels.extend(row)
        previous = row
    return width, height, bytes(pixels)


def download_png(page):
    with page.expect_download(timeout=10000) as download_info:
        page.locator("#btnDownload").click()
    download = download_info.value
    path = download.path()
    data = Path(path).read_bytes()
    png_idat(data)
    return data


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
            page.screenshot(path=str(screenshot), full_page=False)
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
        navigation_state = {"pending": False}

        def record_navigation_request(request):
            try:
                if request.is_navigation_request() and request.frame == page.main_frame:
                    navigation_state["pending"] = True
            except Exception:
                pass

        page.on("request", record_navigation_request)
        page.on("domcontentloaded", lambda: navigation_state.update(pending=False))
        page.on("pageerror", lambda error: browser_errors.append(f"pageerror: {error}"))
        page.on("console", lambda message: browser_errors.append(f"console: {message.text}") if message.type == "error" else None)

        def record_request_failure(request):
            if request.is_navigation_request():
                navigation_state["pending"] = False
            if is_navigation_abort(request, navigation_state["pending"]):
                return  # Suppress only ERR_ABORTED requests cancelled by a pending main-frame navigation.
            failure = request.failure or ""
            browser_errors.append(f"requestfailed: {request.url} — {failure}")

        page.on("requestfailed", record_request_failure)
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
            expect(page.locator("#preview")).to_be_visible(timeout=30000)
            expect(page.locator("#projectSelect")).to_be_visible(timeout=30000)
            expect(page.locator(".tabs [data-tab]")).to_have_count(4, timeout=30000)
            expect(page.locator("#qCats [data-category]")).to_have_count(12, timeout=30000)
        check("application shell and four studios render", app_shell, page)

        def capture_design_a_home_screenshots():
            OUTPUT_DIR.joinpath("screenshots").mkdir(parents=True, exist_ok=True)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.evaluate("() => Promise.race([document.fonts.ready, new Promise(resolve => setTimeout(resolve, 5000))])")
            desktop_path = OUTPUT_DIR / "screenshots" / "design-a-home-desktop-1440.png"
            page.set_viewport_size({"width": 1440, "height": 1100})
            page.screenshot(path=str(desktop_path), full_page=False)
            page.set_viewport_size({"width": 360, "height": 800})
            page.evaluate("() => window.scrollTo(0, 0)")
            assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1"), "Design A home overflows at 360px"
            mobile_path = OUTPUT_DIR / "screenshots" / "design-a-home-mobile-360.png"
            page.screenshot(path=str(mobile_path), full_page=False)
            page.set_viewport_size({"width": 1440, "height": 1100})
            print(f"DESIGN A SCREENSHOT: {desktop_path}")
            print(f"DESIGN A SCREENSHOT: {mobile_path}")
        check("Design A home screenshots at 360px and desktop", capture_design_a_home_screenshots, page)

        def landing_visual_samples():
            expect(page.locator(".hero-sample")).to_have_count(4)
            for sample in page.locator(".hero-sample").all():
                expect(sample).to_be_visible()
            expect(page.locator(".hero-sample-quote")).to_contain_text("प्रयत्नांना यशाची जोड")
            expect(page.locator(".hero-sample-biodata")).to_contain_text("विवाह परिचय")
            expect(page.locator(".hero-sample-invite")).to_contain_text("शुभविवाह")
            expect(page.locator(".hero-sample-business")).to_contain_text("२०% सूट")
            for selector, studio in [
                (".hero-sample-business", "business"),
                (".hero-sample-quote", "quote"),
                (".hero-sample-biodata", "biodata"),
                (".hero-sample-invite", "invite"),
            ]:
                page.locator(selector).click()
                expect(page.locator(f'.tabs [data-tab="{studio}"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
        check("landing page previews and opens the selected design studio", landing_visual_samples, page)

        def landing_discovery_controls():
            cards = page.locator("#studioCards .studio-discovery-card")
            expect(cards).to_have_count(4)
            filter_expectations = [("creative", 1), ("family", 2), ("business", 1), ("all", 4)]
            for kind, count in filter_expectations:
                button = page.locator(f'#studioFilters [data-studio-filter="{kind}"]')
                button.click()
                expect(button).to_have_attribute("aria-pressed", "true")
                expect(page.locator("#studioCards .studio-discovery-card:visible")).to_have_count(count)
            search = page.locator("#studioSearch")
            search.fill("सलून")
            expect(page.locator('#studioCards [data-kind="business"]')).to_be_visible()
            expect(page.locator('#studioCards [data-kind="creative"]')).to_be_hidden()
            search.fill("अशी कोणतीही सेवा नाही")
            expect(page.locator("#studioSearchEmpty")).to_be_visible()
            search.fill("")
            expect(page.locator("#studioSearchEmpty")).to_be_hidden()
            page.locator('#studioFilters [data-studio-filter="all"]').click()
            page.locator('.design-a-secondary[href="#studio-discovery"]').click()
            assert page.evaluate("location.hash") == "#studio-discovery"
            page.locator(".design-a-primary").click()
            expect(page.locator('.tabs [data-tab="business"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
            for studio in ["quote", "biodata", "invite", "business"]:
                page.locator(f'#studioCards [data-goto="{studio}"]').click()
                expect(page.locator(f'.tabs [data-tab="{studio}"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
            shared = page.evaluate("""() => {
              window.__designAShared = null;
              Object.defineProperty(navigator, "share", { configurable: true, value: async payload => { window.__designAShared = payload; } });
              return true;
            }""")
            assert shared
            page.locator("#btnShareSite").click()
            page.wait_for_function("() => !!window.__designAShared?.url")
            assert page.evaluate("new URL(window.__designAShared.url).origin") == page.evaluate("location.origin")
            assert page.evaluate("new URL(window.__designAShared.url).pathname") == "/"
            page.locator('.tabs [data-tab="quote"]').click()
        check("Design A home search, filters, navigation and share controls", landing_discovery_controls, page)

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

        def every_form_field_updates_preview():
            """Every studio form field must change the poster preview."""
            if page.locator("#btnNewProject").is_visible():
                page.locator('.tabs [data-tab="quote"]').click()
                page.locator("#btnNewProject").click()
                page.wait_for_timeout(800)
            studios = {"quote": "#view-quote", "biodata": "#view-biodata", "invite": "#view-invite", "business": "#view-business"}
            non_poster_fields = {"bizTemplatePack", "offerExpiryDate", "bizHours"}
            checked = 0
            for tab, root in studios.items():
                page.locator(f'.tabs [data-tab="{tab}"]').click()
                page.wait_for_timeout(500)
                fields = page.locator(f"{root} input[type=text], {root} input[type=tel], {root} input[type=date], {root} textarea, {root} select")
                for index in range(fields.count()):
                    field = fields.nth(index)
                    field_id = field.get_attribute("id") or ""
                    if field_id in non_poster_fields or not field.is_visible():
                        continue
                    before = page.evaluate("() => document.getElementById('preview').toDataURL()")
                    if field.evaluate("e => e.tagName") == "SELECT":
                        options = field.locator("option").count()
                        if options < 2:
                            continue
                        field.select_option(index=(field.evaluate("e => e.selectedIndex") + 1) % options)
                    elif (field.get_attribute("type") or "") == "date":
                        field.fill("2027-01-15")
                    else:
                        field.fill(f"मजकूर चाचणी {tab} {index} मराठी")
                    page.wait_for_timeout(520)
                    after = page.evaluate("() => document.getElementById('preview').toDataURL()")
                    assert before != after, f"{tab} field {field_id or index} did not change the preview"
                    checked += 1
                assert checked > 0, f"{tab} exposed no testable fields"
            assert checked >= 35, f"expected at least 35 studio fields, checked {checked}"
        check("every studio form field updates the poster preview", every_form_field_updates_preview, page)

        def quote_character_limit():
            page.locator('.tabs [data-tab="quote"]').click()
            page.locator("#qText").fill("अ" * 321)
            actual = page.locator("#qText").input_value()
            assert len(actual) == 320, f"expected 320-character limit, got {len(actual)}"
            expect(page.locator("#qCount")).to_have_text("320")
        check("A009 custom quote input enforces the 320-character limit and counter", quote_character_limit, page)

        def quote_category_theme_mapping():
            page.locator('.tabs [data-tab="quote"]').click()
            mapping = {"दिवाळी":"bhakti", "गणेशोत्सव":"bhakti", "शिवजयंती":"sahyadri", "गुढीपाडवा":"peshwai", "मकर संक्रांत":"paithani", "वाढदिवस":"paithani", "शुभ सकाळ":"bhakti", "शुभ रात्री":"sahyadri", "प्रेम व मैत्री":"paithani", "आजचा सुविचार":"peshwai", "छान शुभेच्छा":"warli"}
            for category, theme in mapping.items():
                page.locator("#qCats button").filter(has_text=category).click()
                assert "active" in (page.locator(f'#themes [data-t="{theme}"]').get_attribute("class") or ""), f"{category} did not select {theme}"
        check("A013 quote categories automatically select their documented theme", quote_category_theme_mapping, page)

        def quote_profile_and_content_reload():
            page.locator('.tabs [data-tab="quote"]').click()
            page.locator("#pName").fill("A011 हेमंत पाटील")
            page.locator("#pSub").fill("A011 उपशीर्षक")
            page.locator("#qText").fill("A016 मराठी सुविचार मजकूर रीलोड चाचणी")
            page.wait_for_timeout(900)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
            expect(page.locator("#pName")).to_have_value("A011 हेमंत पाटील")
            expect(page.locator("#pSub")).to_have_value("A011 उपशीर्षक")
            expect(page.locator("#qText")).to_have_value("A016 मराठी सुविचार मजकूर रीलोड चाचणी")
        check("A011 A016 quote sender subtitle and quote content survive reload", quote_profile_and_content_reload, page)

        def quote_photo_crop_zoom():
            page.locator('.tabs [data-tab="quote"]').click()
            page.locator("#pPhoto").set_input_files({"name":"quote-crop.png","mimeType":"image/png","buffer":solid_png()})
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#cropModeToggle").click()
            expect(page.locator("#cropModeToggle")).to_have_attribute("aria-pressed", "true")
            page.locator("#pZoom").evaluate("(el) => { el.value='1.8'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            expect(page.locator("#pZoom")).to_have_value("1.8")
            page.locator("#cropModeToggle").click()
            expect(page.locator("#cropModeToggle")).to_have_attribute("aria-pressed", "false")
        check("A015 quote photo crop mode and zoom controls respond to user input", quote_photo_crop_zoom, page)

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
                loaded = page.evaluate("(family) => document.fonts.check('24px ' + JSON.stringify(family), 'मराठी')", family)
                assert loaded, f"Devanagari glyph face did not become available after canvas render: {family}"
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

        def background_photo_overlay():
            page.locator('.tabs [data-tab="quote"]').click()
            page.locator('#themes [data-t="photo"]').click()
            expect(page.locator("#bgField")).to_be_visible()
            page.locator("#bgPhoto").set_input_files({"name":"background-photo.png","mimeType":"image/png","buffer":solid_png(96,96,(20,120,180,255))})
            expect(page.locator("#bgPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#bgOverlay").evaluate("(el) => { el.value='0.7'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            expect(page.locator("#bgOverlay")).to_have_value("0.7")
            was_on = "on" in (page.locator("#bgDark").get_attribute("class") or "")
            page.locator("#bgDark").click()
            assert ("on" in (page.locator("#bgDark").get_attribute("class") or "")) != was_on
        check("A049 background photo and dark overlay controls update the design", background_photo_overlay, page)

        def font_scale_stickers_watermark():
            page.locator("#fontScale").evaluate("(el) => { el.value='1.25'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            expect(page.locator("#fontScale")).to_have_value("1.25")
            for element_id in ["stickers", "watermark"]:
                before = "on" in (page.locator("#" + element_id).get_attribute("class") or "")
                page.locator("#" + element_id).click()
                after = "on" in (page.locator("#" + element_id).get_attribute("class") or "")
                assert after != before, f"{element_id} switch did not toggle"
                page.locator("#" + element_id).click()
        check("A053 A054 A055 font scale stickers and watermark controls work", font_scale_stickers_watermark, page)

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
            page.locator("#bdPhoto").set_input_files({"name":"biodata-clear.png","mimeType":"image/png","buffer":solid_png()})
            expect(page.locator("#bdPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            project_id = page.locator("#projectSelect").input_value()

            def read_project():
                return page.evaluate("""async (id) => await new Promise((resolve, reject) => {
                  const request = indexedDB.open("marathi-design-studio");
                  request.onerror = () => reject(request.error);
                  request.onsuccess = () => {
                    const db = request.result;
                    const tx = db.transaction(["projects", "assets"], "readonly");
                    const get = tx.objectStore("projects").get(id);
                    get.onsuccess = () => {
                      const project = get.result;
                      const assetId = project?.content?.assetIds?.bd || null;
                      const assetGet = assetId ? tx.objectStore("assets").get(assetId) : null;
                      if (!assetGet) { db.close(); resolve({project, asset: null}); return; }
                      assetGet.onsuccess = () => { db.close(); resolve({project, asset: assetGet.result || null}); };
                      assetGet.onerror = () => { db.close(); reject(assetGet.error); };
                    };
                    get.onerror = () => { db.close(); reject(get.error); };
                  };
                })""", project_id)

            page.wait_for_timeout(900)
            before = read_project()
            assert before["project"] is not None, "active Biodata project missing from IndexedDB"
            old_asset_id = before["project"].get("content", {}).get("assetIds", {}).get("bd")
            assert old_asset_id, f"uploaded Biodata photo reference missing: {before['project'].get('content', {})}"
            assert before["asset"] is not None, "uploaded Biodata asset was not stored"

            cancel_dialogs = []
            def cancel_clear_confirmation(dialog):
                cancel_dialogs.append(dialog.message)
                dialog.dismiss()
            page.once("dialog", cancel_clear_confirmation)
            page.locator("#bdClear").click()
            assert cancel_dialogs == ["बायोडाटा माहिती रिकामी करायची आहे का?"]
            expect(page.locator("#bdName")).not_to_have_value("")
            assert read_project()["project"].get("content", {}).get("assetIds", {}).get("bd") == old_asset_id, "cancel changed the photo reference"

            clear_dialogs = []
            def accept_clear_confirmation(dialog):
                clear_dialogs.append(dialog.message)
                dialog.accept()
            page.once("dialog", accept_clear_confirmation)
            page.locator("#bdClear").click()
            assert clear_dialogs == ["बायोडाटा माहिती रिकामी करायची आहे का?"]
            for field in (page.evaluate("() => import('/js/data/legacy-data.mjs').then(m => m.BD_IDS)")):
                if field not in ("bdHeader", "bdGender"):
                    expect(page.locator("#" + field)).to_have_value("")
            expect(page.locator("#bdHeader")).to_have_value(saved_header)
            expect(page.locator("#bdGender")).to_have_value(saved_gender)
            expect(page.locator("#bdPhotoLbl")).not_to_contain_text("सेव्ह")
            expect(page.locator("#bdPhotoRemove")).to_be_hidden()
            page.wait_for_timeout(900)
            cleared = read_project()
            assert "bd" not in cleared["project"]["content"]["assetIds"], "autosaved project retained Biodata photo reference"
            assert cleared["project"]["content"]["state"]["bd"].get("zoom", 1) == 1
            assert cleared["project"]["content"]["state"]["bd"].get("px", 0) == 0
            assert cleared["project"]["content"]["state"]["bd"].get("py", 0) == 0
            photo_layer = next(layer for layer in cleared["project"]["document"]["layers"] if layer.get("id") == "photo-bd")
            assert not photo_layer.get("assetId") and photo_layer.get("visible") is False, "Biodata photo layer still references old asset"

            page.locator("#btnUndo").click()
            expect(page.locator("#bdName")).not_to_have_value("")
            expect(page.locator("#bdPhotoLbl")).to_contain_text("सेव्ह")
            page.wait_for_timeout(900)
            restored = read_project()
            assert restored["project"]["content"]["assetIds"]["bd"] == old_asset_id, "Undo did not restore exact asset id"
            assert restored["asset"] is not None, "Undo photo asset bytes were not retained"
            page.locator("#btnRedo").click()
            for field in (page.evaluate("() => import('/js/data/legacy-data.mjs').then(m => m.BD_IDS)")):
                if field not in ("bdHeader", "bdGender"):
                    expect(page.locator("#" + field)).to_have_value("")
            expect(page.locator("#bdPhotoLbl")).not_to_contain_text("सेव्ह")
            page.wait_for_timeout(900)
            redone = read_project()
            assert "bd" not in redone["project"]["content"]["assetIds"], "Redo did not reapply cleared asset reference"

            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
            expect(page.locator("#bdName")).to_have_value("")
            expect(page.locator("#bdHeader")).to_have_value(saved_header)
            expect(page.locator("#bdGender")).to_have_value(saved_gender)
            expect(page.locator("#bdPhotoLbl")).not_to_contain_text("सेव्ह")
            reloaded = read_project()
            assert "bd" not in reloaded["project"]["content"]["assetIds"], "reload restored cleared Biodata photo reference"
        check("Biodata Clear cancel, full reset, photo detach, autosave, reload, Undo and Redo", biodata_workflow, page)

        def biodata_header_gender():
            page.locator('.tabs [data-tab="biodata"]').click()
            header = page.locator("#bdHeader")
            gender = page.locator("#bdGender")
            header_values = header.locator("option").evaluate_all("(items) => items.map(item => item.value)")
            gender_values = gender.locator("option").evaluate_all("(items) => items.map(item => item.value)")
            assert len(header_values) == 8, f"expected 8 header choices, got {header_values}"
            assert len(gender_values) == 2, f"expected 2 gender choices, got {gender_values}"
            for value in header_values:
                header.select_option(value)
                expect(header).to_have_value(value)
            for value in gender_values:
                gender.select_option(value)
                expect(gender).to_have_value(value)
        check("A018 A019 all eight biodata headers and both gender choices are selectable", biodata_header_gender, page)

        def biodata_sample_matches_legacy():
            page.locator('.tabs [data-tab="biodata"]').click()
            expected = page.evaluate("async () => (await import('/js/data/legacy-data.mjs')).BD_SAMPLE")
            page.locator("#bdSample").click()
            for field, value in expected.items():
                expect(page.locator("#" + field)).to_have_value(value)
        check("A020 biodata sample populates every field from the legacy reference", biodata_sample_matches_legacy, page)

        def biodata_photo_shape_zoom():
            page.locator('.tabs [data-tab="biodata"]').click()
            before_count = page.locator("#projectSelect option").count()
            previous_id = page.locator("#projectSelect").input_value()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
            page.wait_for_function("(previous) => document.querySelector('#projectSelect')?.value !== previous", arg=previous_id, timeout=10000)
            page.locator("#bdPhoto").set_input_files({"name":"biodata-photo.png","mimeType":"image/png","buffer":solid_png()})
            expect(page.locator("#bdPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator('#bdPhotoShape [data-v="portrait"]').click()
            assert "active" in (page.locator('#bdPhotoShape [data-v="portrait"]').get_attribute("class") or "")
            page.locator("#bdZoom").evaluate("(el) => { el.value='1.75'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            expect(page.locator("#bdZoom")).to_have_value("1.75")
            page.locator('#bdPhotoShape [data-v="circle"]').click()
            assert "active" in (page.locator('#bdPhotoShape [data-v="circle"]').get_attribute("class") or "")
            page.locator("#bdPhotoRemove").click()
            expect(page.locator("#bdPhotoLbl")).not_to_contain_text("सेव्ह")
        check("A022 A023 A024 biodata photo upload removal crop shape and zoom", biodata_photo_shape_zoom, page)

        def biodata_reload_persistence():
            page.locator('.tabs [data-tab="biodata"]').click()
            page.locator("#bdName").fill("A025 चि. आर्यन देशमुख")
            page.locator("#bdFather").fill("सुरेश देशमुख")
            page.locator("#bdPhone").fill("9876543210")
            page.wait_for_timeout(900)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
            expect(page.locator("#bdName")).to_have_value("A025 चि. आर्यन देशमुख")
            expect(page.locator("#bdFather")).to_have_value("सुरेश देशमुख")
            expect(page.locator("#bdPhone")).to_have_value("9876543210")
        check("A025 biodata form fields autosave and restore after reload", biodata_reload_persistence, page)

        def invitation_workflow():
            page.locator('.tabs [data-tab="invite"]').click()
            assert page.locator("#invTypes [data-inv-type]").count() == 8
            page.locator("#invTypes [data-inv-type]").nth(1).click()
            expect(page.locator("#invName1")).to_be_visible()
            assert page.locator("#invName1").is_enabled()
        check("all eight invitation event choices and dynamic form", invitation_workflow, page)

        def invitation_dynamic_fields():
            page.locator('.tabs [data-tab="invite"]').click()
            choices = page.locator("#invTypes [data-inv-type]")
            assert choices.count() == 8
            for index in range(choices.count()):
                choice = page.locator("#invTypes [data-inv-type]").nth(index)
                choice.click()
                expect(page.locator("#invN1Lbl")).not_to_have_text("")
                expect(page.locator("#invN2Lbl")).not_to_have_text("")
                assert page.locator("#invName1").get_attribute("placeholder").strip()
                assert page.locator("#invName2").get_attribute("placeholder").strip()
                assert page.locator("#invVerse").input_value().strip()
        check("A028 each invitation event updates both labels, placeholders and verse", invitation_dynamic_fields, page)

        def invitation_verse_cycle():
            page.locator('.tabs [data-tab="invite"]').click()
            page.locator('#invTypes [data-inv-type="लग्न"]').click()
            first = page.locator("#invVerse").input_value()
            page.locator("#invVerseNext").click()
            second = page.locator("#invVerse").input_value()
            assert first and second and first != second
            page.locator("#invVerseNext").click()
            expect(page.locator("#invVerse")).to_have_value(first)
            page.locator('#invTypes [data-inv-type="साखरपुडा"]').click()
            single = page.locator("#invVerse").input_value()
            page.locator("#invVerseNext").click()
            expect(page.locator("#invVerse")).to_have_value(single)
            expect(page.locator("#toast")).to_contain_text("एकच")
        check("A030 invitation verse cycling and single-verse handling", invitation_verse_cycle, page)

        def invitation_live_preview():
            page.locator('.tabs [data-tab="invite"]').click()
            page.locator('#invTypes [data-inv-type="लग्न"]').click()
            before = page.locator("#preview").evaluate("(canvas) => canvas.toDataURL()")
            for field, value in [("invName1","A031 वराचे नाव"),("invName2","A031 वधूचे नाव"),("invDate","१५ जानेवारी २०२७"),("invTime","सकाळी १० वाजता"),("invVenue","पुणे"),("invHost","देशमुख परिवार"),("invPhone","9876543210")]:
                page.locator("#" + field).fill(value)
            page.wait_for_timeout(500)
            after = page.locator("#preview").evaluate("(canvas) => canvas.toDataURL()")
            assert after != before, "invitation form edits did not change the rendered canvas"
            expect(page.locator("#invName1")).to_have_value("A031 वराचे नाव")
            expect(page.locator("#invName2")).to_have_value("A031 वधूचे नाव")
        check("A031 A032 invitation names date venue and contact render into the live preview", invitation_live_preview, page)

        def invitation_story_size():
            page.locator('.tabs [data-tab="invite"]').click()
            before_count = page.locator("#projectSelect option").count()
            previous_id = page.locator("#projectSelect").input_value()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
            page.wait_for_function("(previous) => document.querySelector('#projectSelect')?.value !== previous", arg=previous_id, timeout=10000)
            dimensions = page.locator("#preview").evaluate("(canvas) => [canvas.width, canvas.height]")
            assert dimensions == [1080, 1920], f"new invitation project should default to Story size, got {dimensions}"
        check("A034 new invitation projects default to 1080 by 1920 Story size", invitation_story_size, page)

        def invitation_photo_upload_zoom_remove():
            page.locator('.tabs [data-tab="invite"]').click()
            page.locator("#invPhoto").set_input_files({"name":"invitation-photo.png","mimeType":"image/png","buffer":solid_png()})
            expect(page.locator("#invPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#invZoom").evaluate("(el) => { el.value='1.8'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            expect(page.locator("#invZoom")).to_have_value("1.8")
            page.locator("#invPhotoRemove").click()
            expect(page.locator("#invPhotoLbl")).not_to_contain_text("सेव्ह")
        check("A033 invitation photo upload zoom and removal work", invitation_photo_upload_zoom_remove, page)


        def business_mobile_full_flow():
            page.set_viewport_size({"width": 360, "height": 800})
            page.locator('.tabs [data-tab="business"]').click()
            page.locator("#btnNewProject").click()
            page.wait_for_timeout(700)
            page.locator('#bizTypes [data-biz-type="नवीन स्टॉक"]').click()
            long_name = "श्री लक्ष्मी नारायण सुपरमार्केट आणि जनरल स्टोअर्स परिवार सेवा केंद्र महाराष्ट्र"
            page.locator("#bizName").fill(long_name)
            page.locator("#bizOwner").fill("संचालक · देशमुख परिवार")
            page.locator("#bizHead").fill("सणासुदीची खास ऑफर")
            page.locator("#bizDesc").fill("दर्जेदार किराणा, ताजे धान्य आणि घरपोच सेवा")
            page.locator("#bizBadge").fill("२५% सूट")
            page.locator("#bizPrice").fill("फक्त ₹९९")
            page.locator("#bizPhone").fill("9876543210")
            page.locator("#bizAddress").fill("मुख्य बाजारपेठ, पुणे")
            page.locator('#bizThemes [data-biz-theme="sahyadri"]').click()
            expect(page.locator('#bizThemes [data-biz-theme="sahyadri"]')).to_have_attribute("aria-pressed", "true")
            page.locator("#bizPhoto").set_input_files({"name":"business-product.png","mimeType":"image/png","buffer":solid_png(128,96,(30,130,90,255))})
            expect(page.locator("#bizPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#logoPhoto").set_input_files({"name":"business-logo.png","mimeType":"image/png","buffer":solid_png(96,96,(180,80,40,255))})
            expect(page.locator("#logoPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#bizZoom").evaluate("(el) => { el.value='1.6'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            page.locator("#logoZoom").evaluate("(el) => { el.value='1.4'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            page.locator("#bizCropModeToggle").click()
            expect(page.locator("#bizCropModeToggle")).to_have_attribute("aria-pressed", "true")
            # Project metadata is debounced separately from the asset Blob write.
            page.wait_for_timeout(650)
            page.locator("#preview").scroll_into_view_if_needed()

            def read_business_media_state():
                return page.evaluate("""async () => {
                  const db = await new Promise((resolve, reject) => {
                    const request = indexedDB.open("marathi-design-studio");
                    request.onsuccess = () => resolve(request.result);
                    request.onerror = () => reject(request.error);
                  });
                  const projectId = document.querySelector("#projectSelect").value;
                  const tx = db.transaction(["projects", "assets"], "readonly");
                  const project = await new Promise((resolve, reject) => {
                    const request = tx.objectStore("projects").get(projectId);
                    request.onsuccess = () => resolve(request.result);
                    request.onerror = () => reject(request.error);
                  });
                  const ids = project?.content?.assetIds || {};
                  const [bizAsset, logoAsset] = await Promise.all(["biz", "logo"].map(slot =>
                    new Promise((resolve, reject) => {
                      const request = ids[slot] ? tx.objectStore("assets").get(ids[slot]) : null;
                      if (!request) { resolve(null); return; }
                      request.onsuccess = () => resolve(request.result || null);
                      request.onerror = () => reject(request.error);
                    })
                  ));
                  db.close();
                  const layers = project?.document?.layers || [];
                  const imageLayers = Object.fromEntries(["biz", "logo"].map(slot => {
                    const layer = layers.find(item => item.type === "image" && item.slot === slot);
                    return [slot, layer ? { id: layer.id, assetId: layer.assetId, x: layer.x, y: layer.y, width: layer.width, height: layer.height, zoom: layer.zoom, px: layer.px || 0, py: layer.py || 0 } : null];
                  }));
                  return {
                    assetIds: { biz: ids.biz || null, logo: ids.logo || null },
                    assets: { bizBytes: bizAsset?.blob?.size || 0, logoBytes: logoAsset?.blob?.size || 0 },
                    state: {
                      biz: { zoom: project?.content?.state?.biz?.zoom || 1, px: project?.content?.state?.biz?.px || 0, py: project?.content?.state?.biz?.py || 0 },
                      logo: { zoom: project?.content?.state?.logo?.zoom || 1, px: project?.content?.state?.logo?.px || 0, py: project?.content?.state?.logo?.py || 0 }
                    },
                    imageLayers
                  };
                }""")

            def crop_business_image(slot):
                geometry = page.evaluate("""async (slot) => {
                  const db = await new Promise((resolve, reject) => {
                    const request = indexedDB.open("marathi-design-studio");
                    request.onsuccess = () => resolve(request.result);
                    request.onerror = () => reject(request.error);
                  });
                  const id = document.querySelector("#projectSelect").value;
                  const project = await new Promise((resolve, reject) => {
                    const request = db.transaction("projects").objectStore("projects").get(id);
                    request.onsuccess = () => resolve(request.result);
                    request.onerror = () => reject(request.error);
                  });
                  db.close();
                  const layer = (project?.document?.layers || []).find(item => item.type === "image" && item.slot === slot);
                  const canvas = document.querySelector("#preview");
                  const rect = canvas.getBoundingClientRect();
                  if (!layer) return null;
                  return {
                    x: rect.left + (layer.x + layer.width / 2) * rect.width / canvas.width,
                    y: rect.top + (layer.y + layer.height / 2) * rect.height / canvas.height
                  };
                }""", slot)
                assert geometry, f"{slot} image layer missing before crop drag"
                page.mouse.move(geometry["x"], geometry["y"])
                page.mouse.down()
                page.mouse.move(geometry["x"] + 18, geometry["y"] + 12, steps=3)
                page.mouse.up()
                page.wait_for_timeout(180)

            crop_business_image("biz")
            crop_business_image("logo")
            page.locator("#bizCropModeToggle").click()
            expect(page.locator("#bizCropModeToggle")).to_have_attribute("aria-pressed", "false")
            page.wait_for_timeout(650)
            page.locator("#btnUndo").click()
            page.locator("#btnRedo").click()
            page.wait_for_timeout(900)
            media_before_reload = read_business_media_state()
            assert media_before_reload["assetIds"]["biz"] and media_before_reload["assetIds"]["logo"], f"business photo/logo asset references missing: {media_before_reload}"
            assert media_before_reload["assets"]["bizBytes"] > 0 and media_before_reload["assets"]["logoBytes"] > 0, f"business photo/logo bytes not stored: {media_before_reload}"
            for slot, zoom in [("biz", 1.6), ("logo", 1.4)]:
                state = media_before_reload["state"][slot]
                assert abs(state["zoom"] - zoom) < 0.01, f"{slot} zoom not saved: {state}"
                assert abs(state["px"]) > 0.001 or abs(state["py"]) > 0.001, f"{slot} crop drag was not committed: {state}"
                assert media_before_reload["imageLayers"][slot]["assetId"] == media_before_reload["assetIds"][slot], f"{slot} image layer lost its asset reference"
            empty_canvas_point_before_reload = page.locator("#preview").evaluate(
                "canvas => ({x: canvas.clientWidth - 3, y: Math.round(canvas.clientHeight * 0.225)})"
            )
            page.locator("#preview").click(position=empty_canvas_point_before_reload)
            page.wait_for_timeout(200)
            preview_before_reload = page.locator("#preview").evaluate("canvas => canvas.toDataURL('image/png')")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
            expect(page.locator("#bizName")).to_have_value(long_name)
            expect(page.locator("#bizHead")).to_have_value("सणासुदीची खास ऑफर")
            expect(page.locator("#bizPhotoLbl")).to_contain_text("सेव्ह")
            expect(page.locator("#logoPhotoLbl")).to_contain_text("सेव्ह")
            assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1"), "business editor clips horizontally at 360px"
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(350)
            media_after_reload = read_business_media_state()
            assert media_after_reload["assetIds"] == media_before_reload["assetIds"], f"business photo/logo asset references changed on reload: {media_after_reload}"
            assert media_after_reload["assets"]["bizBytes"] > 0 and media_after_reload["assets"]["logoBytes"] > 0, f"business photo/logo bytes missing after reload: {media_after_reload}"
            for slot in ["biz", "logo"]:
                before_state = media_before_reload["state"][slot]
                after_state = media_after_reload["state"][slot]
                for key in ["zoom", "px", "py"]:
                    assert abs(after_state[key] - before_state[key]) < 0.001, f"{slot} {key} crop state not restored: before={before_state}; after={after_state}"
                assert media_after_reload["imageLayers"][slot]["assetId"] == media_after_reload["assetIds"][slot], f"{slot} image layer lost its asset reference after reload"
            page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
            preview_after_reload = page.locator("#preview").evaluate("canvas => canvas.toDataURL('image/png')")
            assert preview_after_reload == preview_before_reload, "business photo/logo crop preview changed after reload"
            # The editor canvas includes selection handles; deselect before comparing the export
            # with the artwork pixels so the test compares poster content, not editor chrome.
            empty_canvas_point = page.locator("#preview").evaluate(
                "canvas => ({x: canvas.clientWidth - 3, y: Math.round(canvas.clientHeight * 0.225)})"
            )
            page.locator("#preview").click(position=empty_canvas_point)
            page.wait_for_timeout(200)
            OUTPUT_DIR.joinpath("screenshots").mkdir(parents=True, exist_ok=True)
            with page.expect_download(timeout=15000) as download_info:
                page.locator("#btnDownload").click()
            download = download_info.value
            assert download.suggested_filename.lower().endswith(".png"), "business poster download is not PNG"
            # Export awaits image decoding and queues the visible renderer's repaint; compare only after that frame commits.
            page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
            downloaded_png = Path(download.path()).read_bytes()
            png_idat(downloaded_png)
            preview_info = page.locator("#preview").evaluate(
                "canvas => ({width: canvas.width, height: canvas.height, dpr: window.devicePixelRatio})"
            )
            preview_png = base64.b64decode(page.locator("#preview").evaluate("canvas => canvas.toDataURL('image/png').split(',')[1]"))
            diagnostics = OUTPUT_DIR / "diagnostics"
            diagnostics.mkdir(parents=True, exist_ok=True)
            diagnostics.joinpath("downloaded-poster.png").write_bytes(downloaded_png)
            diagnostics.joinpath("preview-canvas.png").write_bytes(preview_png)
            preview_width, preview_height, preview_pixels = png_rgba_pixels(preview_png)
            download_width, download_height, download_pixels = png_rgba_pixels(downloaded_png)
            assert (download_width, download_height) == (preview_width, preview_height), (
                f"download dimensions differ from the visible poster preview: "
                f"download={download_width}x{download_height}, preview={preview_width}x{preview_height}, "
                f"canvas={preview_info}"
            )
            different_positions = [
                offset // 4 for offset in range(0, len(download_pixels), 4)
                if download_pixels[offset:offset + 4] != preview_pixels[offset:offset + 4]
            ]
            different_pixels = len(different_positions)
            diff_bbox = None
            if different_positions:
                xs = [position % download_width for position in different_positions]
                ys = [position // download_width for position in different_positions]
                diff_bbox = [min(xs), min(ys), max(xs), max(ys)]
            assert different_pixels == 0, (
                f"downloaded PNG must exactly match the canonical preview pixels: "
                f"{different_pixels} differing pixels; bounds={diff_bbox}; canvas={preview_info}"
            )
            print(f"BUSINESS EDITOR SCREENSHOT: {OUTPUT_DIR / 'screenshots' / 'business-editor-preview-mobile-360.png'}")
        check("Design A business editor: 360px flow, themes, photo/logo crop, undo, autosave and PNG download", business_mobile_full_flow, page)

        def all_studio_draft_undo_redo():
            history_context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            history_page = history_context.new_page()
            try:
                history_page.goto(BASE_URL, wait_until="domcontentloaded")
                history_page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
                studios = [
                    ("quote", [("qText", "जुना सुविचार - Q", "नवीन सुविचार - Q"), ("pName", "जुने लेखक - Q", "नवीन लेखक - Q")]),
                    ("biodata", [("bdName", "जुने नाव - B", "नवीन नाव - B"), ("bdFather", "जुने वडील - B", "नवीन वडील - B")]),
                    ("invite", [("invName1", "जुने नाव - I", "नवीन नाव - I"), ("invVenue", "जुने ठिकाण - I", "नवीन ठिकाण - I")]),
                    ("business", [("bizName", "जुने दुकान - S", "नवे दुकान - S"), ("bizHead", "जुनी ऑफर - S", "नवी ऑफर - S")]),
                ]
                saved_projects = []
                for tab, fields in studios:
                    history_page.locator(f'.tabs [data-tab="{tab}"]').click()
                    history_page.locator("#btnNewProject").click()
                    history_page.wait_for_timeout(180)
                    project_id = history_page.locator("#projectSelect").input_value()
                    assert project_id, f"{tab} project was not created"
                    for field, before_value, after_value in fields:
                        history_page.locator("#" + field).fill(before_value)
                    history_page.wait_for_timeout(550)
                    for field, before_value, after_value in fields:
                        history_page.locator("#" + field).fill(after_value)
                    history_page.wait_for_timeout(550)
                    assert not history_page.locator("#btnUndo").is_disabled(), f"{tab} undo not enabled after form edits"
                    history_page.locator("#btnUndo").click()
                    for field, before_value, after_value in fields:
                        expect(history_page.locator("#" + field)).to_have_value(before_value)
                    assert not history_page.locator("#btnRedo").is_disabled(), f"{tab} redo not enabled after undo"
                    history_page.locator("#btnRedo").click()
                    for field, before_value, after_value in fields:
                        expect(history_page.locator("#" + field)).to_have_value(after_value)
                    history_page.wait_for_timeout(700)
                    saved_projects.append({
                        "tab": tab,
                        "project_id": project_id,
                        "fields": [(field, after_value) for field, _before, after_value in fields],
                    })

                history_page.reload(wait_until="domcontentloaded")
                history_page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
                history_page.wait_for_function("() => document.querySelector('#projectSelect')?.options.length >= 4", timeout=15000)
                for item in saved_projects:
                    history_page.locator("#projectSelect").select_option(item["project_id"])
                    for field, expected_value in item["fields"]:
                        expect(history_page.locator("#" + field)).to_have_value(expected_value)
                assert history_page.locator("#projectSelect option").count() >= 4, "not all four studio drafts survived reload"
            finally:
                history_context.close()

        check(
            "A070-A083 full-project draft autosave and form undo/redo recover across all four studios and project switches",
            all_studio_draft_undo_redo,
            page,
        )

        def business_workflow():
            page.locator('.tabs [data-tab="business"]').click()
            assert page.locator("#bizTypes [data-biz-type]").count() == 8
            page.locator("#bizTypes [data-biz-type]").nth(1).click()
            page.locator("#bizName").fill("चाचणी दुकान")
            page.locator("#bizHead").fill("विशेष ऑफर")
            expect(page.locator("#bizName")).to_have_value("चाचणी दुकान")
        check("all eight business categories and editable business content", business_workflow, page)

        def business_contact_fields():
            page.locator('.tabs [data-tab="business"]').click()
            for field, value in [("bizName", "शिवगंगा स्टोअर्स"), ("bizOwner", "हेमंत पाटील")]:
                page.locator("#" + field).fill(value)
                expect(page.locator("#" + field)).to_have_value(value)
        check("A037 business name and owner fields accept edits", business_contact_fields, page)

        def business_content_fields():
            page.locator('.tabs [data-tab="business"]').click()
            for field, value in [("bizHead", "विशेष मराठी ऑफर"), ("bizDesc", "पहिली ओळ\nदुसरी ओळ")]:
                page.locator("#" + field).fill(value)
                expect(page.locator("#" + field)).to_have_value(value)
        check("A038 business headline and multiline description accept edits", business_content_fields, page)

        def business_offer_fields():
            page.locator('.tabs [data-tab="business"]').click()
            for field, value in [("bizBadge", "४०% सूट"), ("bizPrice", "फक्त ₹९९"), ("bizValid", "३१ डिसेंबर")]:
                page.locator("#" + field).fill(value)
                expect(page.locator("#" + field)).to_have_value(value)
        check("A039 business badge, price and validity fields accept edits", business_offer_fields, page)

        def business_contact_details():
            page.locator('.tabs [data-tab="business"]').click()
            for field, value in [("bizPhone", "9876543210"), ("bizAddress", "मुख्य रस्ता, पुणे")]:
                page.locator("#" + field).fill(value)
                expect(page.locator("#" + field)).to_have_value(value)
        check("A040 business phone and address fields accept edits", business_contact_details, page)

        def business_photo_upload_zoom_remove():
            page.locator('.tabs [data-tab="business"]').click()
            before_count = page.locator("#projectSelect option").count()
            previous_id = page.locator("#projectSelect").input_value()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
            page.wait_for_function("(previous) => document.querySelector('#projectSelect')?.value !== previous", arg=previous_id, timeout=10000)
            page.locator("#bizPhoto").set_input_files({"name":"business-photo.png","mimeType":"image/png","buffer":solid_png()})
            expect(page.locator("#bizPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#bizZoom").evaluate("(el) => { el.value='1.9'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
            expect(page.locator("#bizZoom")).to_have_value("1.9")
            page.locator("#bizPhotoRemove").click()
            expect(page.locator("#bizPhotoLbl")).not_to_contain_text("सेव्ह")
        check("A041 A042 business photo upload zoom and removal work", business_photo_upload_zoom_remove, page)

        def business_reload_persistence():
            page.locator('.tabs [data-tab="business"]').click()
            page.locator("#bizName").fill("A043 शिवगंगा व्यवसाय")
            page.locator("#bizOwner").fill("हेमंत पाटील")
            page.locator("#bizAddress").fill("मुख्य बाजारपेठ, पुणे")
            page.wait_for_timeout(900)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
            expect(page.locator("#bizName")).to_have_value("A043 शिवगंगा व्यवसाय")
            expect(page.locator("#bizOwner")).to_have_value("हेमंत पाटील")
            expect(page.locator("#bizAddress")).to_have_value("मुख्य बाजारपेठ, पुणे")
        check("A043 business details autosave and restore after reload", business_reload_persistence, page)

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

        def layer_text_undo_redo():
            page.locator("#addTextLayer").click()
            expect(page.locator("#layerText")).to_be_enabled()
            page.wait_for_timeout(500)
            layer_id = page.locator("#layerList li.is-selected").get_attribute("data-layer-id")
            original = page.locator("#layerText").input_value()
            changed = "A070 मजकूर इतिहास चाचणी"
            page.locator("#layerText").fill(changed)
            page.wait_for_timeout(550)
            page.locator("#btnUndo").click()
            page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
            expect(page.locator("#layerText")).to_have_value(original)
            page.locator("#btnRedo").click()
            page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
            expect(page.locator("#layerText")).to_have_value(changed)
        check("A070 layer text edits undo and redo through the UI", layer_text_undo_redo, page)

        def theme_undo_redo():
            page.locator('.tabs [data-tab="quote"]').click()
            expect(page.locator('.tabs [data-tab="quote"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
            original = page.locator("#themes [data-t].active").get_attribute("data-t")
            target = "peshwai" if original != "peshwai" else "warli"
            page.locator(f'#themes [data-t="{target}"]').click()
            expect(page.locator(f'#themes [data-t="{target}"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
            page.wait_for_timeout(250)
            page.locator("#btnUndo").click()
            expect(page.locator(f'#themes [data-t="{original}"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
            page.locator("#btnRedo").click()
            expect(page.locator(f'#themes [data-t="{target}"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
        check("A072 theme changes undo and redo through the UI", theme_undo_redo, page)

        def layer_add_delete_undo_redo():
            before = page.locator("#layerList li").count()
            page.locator("#addTextLayer").click()
            expect(page.locator("#layerList li")).to_have_count(before + 1)
            page.locator("#deleteLayer").click()
            expect(page.locator("#layerList li")).to_have_count(before)
            page.locator("#btnUndo").click()
            expect(page.locator("#layerList li")).to_have_count(before + 1)
            page.locator("#btnRedo").click()
            expect(page.locator("#layerList li")).to_have_count(before)
        check("A076 layer creation and deletion undo and redo through the UI", layer_add_delete_undo_redo, page)

        def keyboard_layer_nudge():
            page.locator("#addTextLayer").click()
            before = int(page.locator("#layerX").input_value())
            page.keyboard.press("ArrowRight")
            expect(page.locator("#layerX")).to_have_value(str(before + 1))
        check("A114 keyboard arrow keys move the selected unlocked layer", keyboard_layer_nudge, page)

        def projects_storage():
            before_count = page.locator("#projectSelect option").count()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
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
            expect(page.locator("#projectSelect option")).to_have_count(before_count, timeout=10000)
        check("IndexedDB autosave and safe project deletion", projects_storage, page)

        def project_switch_reopen():
            page.locator('.tabs [data-tab="quote"]').click()
            expect(page.locator('.tabs [data-tab="quote"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
            before_count = page.locator("#projectSelect option").count()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
            project_id = page.locator("#projectSelect").input_value()
            title = "A081 project reopen verification"
            text_value = "A082 unsaved switch मराठी मजकूर"
            page.locator("#projectTitle").fill(title)
            page.locator("#projectTitle").press("Tab")
            page.locator("#qText").fill(text_value)
            options = page.locator("#projectSelect option").evaluate_all("(items) => items.map(item => item.value)")
            other_id = next(value for value in options if value != project_id)
            page.locator("#projectSelect").select_option(other_id)
            page.locator("#projectSelect").select_option(project_id)
            expect(page.locator("#projectTitle")).to_have_value(title)
            expect(page.locator("#qText")).to_have_value(text_value)
        check("A081 A082 project switching flushes edits and reopening restores content", project_switch_reopen, page)

        def quote_photo_upload_remove():
            page.locator('.tabs [data-tab="quote"]').click()
            before_count = page.locator("#projectSelect option").count()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
            page.locator("#pPhoto").set_input_files({"name": "quote-upload.png", "mimeType": "image/png", "buffer": solid_png(96, 96, (40, 120, 200, 255))})
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            page.locator("#pPhotoRemove").click()
            expect(page.locator("#pPhotoLbl")).to_contain_text("फोटो निवडा")
            expect(page.locator("#pPhotoRemove")).to_be_hidden()
        check("A014 quote photo can be uploaded and removed", quote_photo_upload_remove, page)

        def photo_undo_redo():
            page.locator('.tabs [data-tab="quote"]').click()
            before_count = page.locator("#projectSelect option").count()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=10000)
            page.locator("#pPhoto").set_input_files({"name": "photo-history.png", "mimeType": "image/png", "buffer": solid_png(96, 96, (80, 150, 210, 255))})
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
        check("A073 photo upload and removal are reversible through undo and redo", photo_undo_redo, page)

        def image_reload_recovery():
            fresh_context = browser.new_context(viewport={"width": 1280, "height": 900})
            fresh_page = fresh_context.new_page()
            try:
                fresh_page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
                expect(fresh_page.locator("#projectSelect option").first).to_be_attached(timeout=15000)
                expect(fresh_page.locator("#projectSelect")).not_to_have_value("", timeout=15000)
                fresh_page.locator('.tabs [data-tab="quote"]').click()
                expect(fresh_page.locator('.tabs [data-tab="quote"]')).to_have_class(__import__("re").compile(r"\bactive\b"), timeout=15000)
                previous_project_id = fresh_page.locator("#projectSelect").input_value()
                before_count = fresh_page.locator("#projectSelect option").count()
                fresh_page.locator("#btnNewProject").click()
                expect(fresh_page.locator("#projectSelect option")).to_have_count(before_count + 1, timeout=15000)
                expect(fresh_page.locator("#projectSelect")).not_to_have_value(previous_project_id, timeout=15000)
                project_id = fresh_page.locator("#projectSelect").input_value()
                project_info = fresh_page.evaluate("""async (id) => await Promise.race([new Promise((resolve) => {
                  const request = indexedDB.open("marathi-design-studio");
                  request.onerror = () => resolve(null);
                  request.onsuccess = () => {
                    const db = request.result;
                    const tx = db.transaction(["projects", "meta"], "readonly");
                    const projectRequest = tx.objectStore("projects").get(id);
                    const metaRequest = tx.objectStore("meta").get("last-active-project");
                    let project = null, meta = null, projectDone = false, metaDone = false;
                    const finish = () => { if (projectDone && metaDone) { db.close(); resolve({ studioId: project?.studioId, template: project?.content?.template, lastActive: meta?.value }); } };
                    projectRequest.onsuccess = () => { project = projectRequest.result; projectDone = true; finish(); };
                    projectRequest.onerror = () => { projectDone = true; finish(); };
                    metaRequest.onsuccess = () => { meta = metaRequest.result; metaDone = true; finish(); };
                    metaRequest.onerror = () => { metaDone = true; finish(); };
                  };
                }), new Promise(resolve => setTimeout(() => resolve(null), 12000))])""", project_id)
                assert project_info and project_info["studioId"] == "quote" and project_info["template"] != "starter", f"fresh project is not an editable Quote project: {project_info}"
                history_png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000b49444154789c636000020000050001a5f645400000000049454e44ae426082")
                fresh_page.locator("#pPhoto").set_input_files({"name": "reload-photo.png", "mimeType": "image/png", "buffer": history_png})
                fresh_page.wait_for_timeout(500)
                label_before_reload = fresh_page.locator("#pPhotoLbl").inner_text()
                upload_debug = fresh_page.evaluate("""async () => await Promise.race([(async () => {
                  const input = document.querySelector("#pPhoto");
                  const id = document.querySelector("#projectSelect")?.value;
                  const toast = document.querySelector("#toast")?.textContent || "";
                  const request = indexedDB.open("marathi-design-studio");
                  const record = await new Promise((resolve) => {
                    request.onerror = () => resolve(null);
                    request.onsuccess = () => {
                      const db = request.result;
                      const get = db.transaction("projects", "readonly").objectStore("projects").get(id);
                      get.onsuccess = () => { const value = get.result; db.close(); resolve(value ? { studioId: value.studioId, template: value.content?.template, assetIds: value.content?.assetIds } : null); };
                      get.onerror = () => { db.close(); resolve(null); };
                    };
                  });
                  return { projectId: id, disabled: input?.disabled, fileCount: input?.files?.length, label: document.querySelector("#pPhotoLbl")?.textContent, toast, record };
                })(), new Promise(resolve => setTimeout(() => resolve({error: "indexeddb-read-timeout"}), 12000))])""")
                assert "सेव्ह" in label_before_reload, f"fresh-context photo upload did not reach saved UI state: label={label_before_reload}; debug={upload_debug}"
                asset_saved = fresh_page.evaluate("""async (id) => {
                  const task = (async () => {
                  const deadline = Date.now() + 15000;
                  while (Date.now() < deadline) {
                    const saved = await new Promise((resolve) => {
                      const request = indexedDB.open("marathi-design-studio");
                      request.onerror = () => resolve(false);
                      request.onsuccess = () => {
                        const db = request.result;
                        const tx = db.transaction(["projects", "meta", "assets"], "readonly");
                        const projectRequest = tx.objectStore("projects").get(id);
                        const metaRequest = tx.objectStore("meta").get("last-active-project");
                        let project = null, lastActive = null, projectDone = false, metaDone = false, assetDone = false, assetExists = false;
                        const finish = () => { if (projectDone && metaDone && assetDone) { db.close(); resolve(!!project?.content?.assetIds?.p && assetExists && lastActive?.value === id); } };
                        projectRequest.onsuccess = () => {
                          project = projectRequest.result;
                          const assetId = project?.content?.assetIds?.p;
                          if (!assetId) { projectDone = true; assetDone = true; finish(); return; }
                          const assetRequest = tx.objectStore("assets").get(assetId);
                          assetRequest.onsuccess = () => { assetExists = !!assetRequest.result; assetDone = true; projectDone = true; finish(); };
                          assetRequest.onerror = () => { assetDone = true; projectDone = true; finish(); };
                        };
                        projectRequest.onerror = () => { projectDone = true; assetDone = true; finish(); };
                        metaRequest.onsuccess = () => { lastActive = metaRequest.result; metaDone = true; finish(); };
                        metaRequest.onerror = () => { metaDone = true; finish(); };
                      };
                    });
                    if (saved) return true;
                    await new Promise(resolve => setTimeout(resolve, 100));
                  }
                  return false;
                  })();
                  return await Promise.race([task, new Promise(resolve => setTimeout(() => resolve(false), 12000))]);
                }""", project_id)
                assert asset_saved, "uploaded image asset or project metadata was not persisted"
                fresh_page.reload(wait_until="domcontentloaded")
                expect(fresh_page.locator("#projectSelect")).to_have_value(project_id, timeout=15000)
                expect(fresh_page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
                expect(fresh_page.locator("#pPhotoRemove")).to_be_visible()
            finally:
                fresh_context.close()
        check("A083 uploaded image asset and project metadata survive a full page reload", image_reload_recovery, page)

        def export_workflow():
            with page.expect_download(timeout=10000) as download_info:
                page.locator("#btnDownload").click()
            download = download_info.value
            assert download.suggested_filename.endswith(".png")
            page.evaluate("window.print = () => { window.__printCalled = true; }")
            page.locator('.tabs [data-tab="biodata"]').click()
            page.locator("#btnPrint").click()
            page.wait_for_function("() => window.__printCalled === true", timeout=10000)
        check("PNG download and biodata print invocation", export_workflow, page)

        def print_image_integrity():
            page.locator('.tabs [data-tab="biodata"]').click()
            page.locator("#bdSample").click()
            page.locator("#advancedSizeSelect").select_option("a4")
            expect(page.locator("#canvasSizeLabel")).to_contain_text("1240 × 1754")
            page.evaluate("window.print = () => { window.__printCalled = true; }")
            page.locator("#btnPrint").click()
            page.wait_for_function("() => window.__printCalled === true", timeout=10000)
            dimensions = page.locator("#preview").evaluate("(canvas) => [canvas.width, canvas.height]")
            assert dimensions == [1240, 1754], f"A4 canvas dimensions are wrong: {dimensions}"
            print_result = page.locator("#printImg").evaluate("""async (img) => {
              if (!img.complete || img.naturalWidth === 0) await new Promise((resolve, reject) => {
                img.addEventListener("load", resolve, { once: true });
                img.addEventListener("error", () => reject(new Error("print PNG failed to decode")), { once: true });
              });
              const response = await fetch(img.src);
              const blob = await response.blob();
              const bytes = new Uint8Array(await blob.arrayBuffer());
              const canvas = document.createElement("canvas");
              canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
              const context = canvas.getContext("2d", { willReadFrequently: true });
              context.drawImage(img, 0, 0);
              const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
              let nonWhite = 0;
              for (let i = 0; i < pixels.length; i += 4) {
                if (pixels[i] < 248 || pixels[i + 1] < 248 || pixels[i + 2] < 248) nonWhite++;
              }
              return {
                width: img.naturalWidth, height: img.naturalHeight,
                mime: blob.type, size: blob.size,
                signature: Array.from(bytes.slice(0, 8)),
                pngWidth: (bytes[16] << 24) | (bytes[17] << 16) | (bytes[18] << 8) | bytes[19],
                pngHeight: (bytes[20] << 24) | (bytes[21] << 16) | (bytes[22] << 8) | bytes[23],
                nonWhite
              };
            }""")
            assert [print_result["width"], print_result["height"]] == dimensions, f"decoded print dimensions invalid: {print_result}"
            assert print_result["mime"] == "image/png" and print_result["size"] > 10000, f"print blob is empty/invalid: {print_result}"
            assert print_result["signature"] == [137, 80, 78, 71, 13, 10, 26, 10], f"print output is not PNG: {print_result}"
            assert [print_result["pngWidth"], print_result["pngHeight"]] == dimensions, f"PNG IHDR dimensions invalid: {print_result}"
            assert print_result["nonWhite"] > 1000, f"print PNG appears visually blank: {print_result}"
            assert abs((dimensions[0] / dimensions[1]) - (210 / 297)) <= 0.001, f"A4 aspect ratio is incorrect: {dimensions}"
            assert page.locator("#printImg").get_attribute("src").startswith("blob:")
        check("A090 A4 print output has valid PNG bytes, exact A4 dimensions, aspect ratio and rendered content", print_image_integrity, page)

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
        check("A088 and A089 square/story PNG files have valid bytes and exact dimensions", png_integrity, page)

        def business_editor_full_flow():
            business_context = browser.new_context(viewport={"width": 360, "height": 800})
            page = business_context.new_page()
            try:
                page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
                page.locator("#preview").wait_for(state="visible", timeout=15000)
                expect(page.locator("#projectSelect")).not_to_have_value("", timeout=15000)
                page.locator('.tabs [data-tab="business"]').click()
                expect(page.locator("#activeStudioName")).to_have_text("बिझनेस बॅनर", timeout=15000)
                expect(page.locator("#bizTypes [data-biz-type]")).to_have_count(8)
                before_type = page.locator("#preview").evaluate("canvas => canvas.toDataURL()")
                page.locator('#bizTypes [data-biz-type="नवीन स्टॉक"]').click()
                page.wait_for_timeout(250)
                after_type = page.locator("#preview").evaluate("canvas => canvas.toDataURL()")
                assert after_type != before_type, "business type must immediately change the preview"
                expect(page.locator('#bizTypes [data-biz-type="नवीन स्टॉक"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
                before_name = after_type
                page.locator("#bizName").fill("श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट नाशिक पंचवटी")
                page.wait_for_timeout(250)
                after_name = page.locator("#preview").evaluate("canvas => canvas.toDataURL()")
                assert after_name != before_name, "editing Marathi business name must immediately change the preview"
                page.locator("#bizHead").fill("आजच खास सवलत")
                page.locator("#bizDesc").fill("ताजा माल · घरपोच सेवा · उत्तम गुणवत्ता")
                expect(page.locator("#preview")).to_be_visible()
                page.wait_for_timeout(180)
                assert page.locator("#preview").evaluate("canvas => canvas.width") >= 1080
                page.locator("#bizName").fill("श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट " * 3)
                page.wait_for_timeout(220)
                layout = page.evaluate("""async (value) => {
                  const { layoutText } = await import('/js/core/text-layout.mjs');
                  await document.fonts.ready;
                  const ctx = document.createElement('canvas').getContext('2d');
                  return layoutText(ctx, { text: value, width: 795, height: 142, fontSize: 48, minFontSize: 18, fontFamily: '"Noto Sans Devanagari", sans-serif', fontWeight: 600, lineHeight: 1.3 });
                }""", "श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट " * 3)
                assert not layout["overflow"], f"long Marathi name must auto-fit: {layout}"
                assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1"), "long Marathi name must not create horizontal clipping"
                # Capture the actual canvas output for all six poster choices with short and long Marathi copy.
                page.locator("#businessPosterTemplates").scroll_into_view_if_needed()
                template_ids = ["retail-premium", "retail-local", "food-premium", "food-local", "salon-premium", "salon-local"]
                assert page.locator("#businessPosterTemplates [data-poster-template]").count() == 6
                for template_id in template_ids:
                    page.locator(f'#businessPosterTemplates [data-poster-template="{template_id}"]').click()
                    page.locator("#bizName").fill("श्री गणेश स्टोअर्स")
                    page.locator("#bizHead").fill("आजची खास ऑफर")
                    page.locator("#bizDesc").fill("उत्तम गुणवत्ता · योग्य दर · घरपोच सेवा")
                    page.wait_for_timeout(160)
                    page.locator("#preview").screenshot(path=str(OUTPUT_DIR / "screenshots" / f"business-poster-{template_id}-short.png"))
                    page.locator("#bizName").fill("श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट नाशिक पंचवटी महाराष्ट्र")
                    page.locator("#bizHead").fill("संपूर्ण कुटुंबासाठी विश्वासार्ह खरेदी आणि आकर्षक बचत")
                    page.locator("#bizDesc").fill("ताजा किराणा, भाजीपाला, धान्य, मसाले, घरगुती वस्तू आणि घरपोच सेवा उपलब्ध. प्रत्येक खरेदीत योग्य दर आणि उत्तम गुणवत्ता.")
                    page.wait_for_timeout(160)
                    page.locator("#preview").screenshot(path=str(OUTPUT_DIR / "screenshots" / f"business-poster-{template_id}-long.png"))
                    assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1"), template_id
                page.locator("#bizName").fill("श्री गणेश किराणा स्टोअर्स")
                image = solid_png(80, 60)
                page.locator("#bizPhoto").set_input_files({"name": "shop.png", "mimeType": "image/png", "buffer": image})
                expect(page.locator("#bizPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
                page.locator("#logoPhoto").set_input_files({"name": "logo.png", "mimeType": "image/png", "buffer": image})
                expect(page.locator("#logoPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
                expect(page.locator("#logoPhotoRemove")).to_be_visible()
                page.locator("#bizCropModeToggle").click()
                expect(page.locator("#bizCropModeToggle")).to_have_attribute("aria-pressed", "true")
                page.locator("#bizZoom").evaluate("(el) => { el.value = '1.6'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
                page.locator("#logoZoom").evaluate("(el) => { el.value = '1.3'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
                page.locator("#themes [data-t='sahyadri']").click()
                expect(page.locator("#themes [data-t='sahyadri']")).to_have_class(__import__("re").compile(r"\bactive\b"))
                page.locator("#btnUndo").click()
                page.wait_for_timeout(700)
                expect(page.locator("#saveStatus")).to_contain_text("जतन")
                page.locator("#bizCropModeToggle").click()
                with page.expect_download(timeout=15000) as download_info:
                    page.locator("#btnDownload").click()
                png_idat(Path(download_info.value.path()).read_bytes())
                assert download_info.value.suggested_filename.startswith("business-poster-")
                assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1")
                page.locator("#bizTypes").scroll_into_view_if_needed()
                page.screenshot(path=str(OUTPUT_DIR / "screenshots" / "business-editor-form-mobile-360.png"), full_page=False)
                page.locator("#bizPhotoBox").scroll_into_view_if_needed()
                page.screenshot(path=str(OUTPUT_DIR / "screenshots" / "business-editor-media-mobile-360.png"), full_page=False)
                page.locator("#preview").scroll_into_view_if_needed()
                page.screenshot(path=str(OUTPUT_DIR / "screenshots" / "business-editor-preview-mobile-360.png"), full_page=False)
    
            finally:
                business_context.close()
        check("Design A business editor: type, instant preview, long Marathi copy, photo/logo crop, themes, undo, autosave and PNG download at 360px", business_editor_full_flow, page)

        def long_marathi_business_copy_layout():
            cases = page.evaluate("""async () => {
              const { createStudioProject, syncStudioLayers } = await import('/js/core/studio-content.mjs');
              const { CanvasRenderer } = await import('/js/core/canvas-renderer.mjs');
              await document.fonts.ready;
              const form = {
                bizName: "श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट नाशिक पंचवटी महाराष्ट्र ".repeat(2),
                bizHead: "संपूर्ण कुटुंबासाठी विश्वासार्ह खरेदी आणि आकर्षक बचत, ताजा माल आणि घरपोच सेवा ".repeat(2),
                bizDesc: "ताजा किराणा, भाजीपाला, धान्य, मसाले, घरगुती वस्तू, पॅकबंद खाद्यपदार्थ आणि घरपोच सेवा उपलब्ध. प्रत्येक खरेदीत योग्य दर, उत्तम गुणवत्ता आणि विश्वासार्ह सेवा. आजच भेट द्या. ".repeat(2),
                bizPrice: "किफायतशीर दरात सर्व वस्तू उपलब्ध",
                bizValid: "३१ डिसेंबर २०२६ पर्यंत वैध",
                bizPhone: "+91 9876543210",
                bizOwner: "संचालक: गणेश पाटील",
                bizAddress: "श्री गणेश किराणा स्टोअर्स, पंचवटी, नाशिक, महाराष्ट्र"
              };
              const templates = ["retail-premium", "retail-local", "food-premium", "food-local", "salon-premium", "salon-local"];
              const results = [];
              for (const size of ["square", "story"]) {
                for (const template of templates) {
                  const project = createStudioProject("business", {
                    form,
                    state: { size, biz: { posterTemplate: template } },
                    assetIds: { biz: "qa-product-photo", logo: "qa-business-logo" }
                  });
                  syncStudioLayers(project);
                  const canvas = document.createElement("canvas");
                  const renderer = new CanvasRenderer({ canvas, project });
                  try {
                    const rendered = await renderer.renderToCanvas({ scale: 1 });
                    const strip = project.document.layers.find(layer => layer.id === "business-contact-strip");
                    const contact = new Set(["business-phone", "business-owner", "business-address"]);
                    const required = ["photo-biz", "business-name", "business-headline", "business-description", "business-price", "business-validity", "business-contact-strip", "business-phone", "business-owner", "business-address"];
                    const byId = new Map(project.document.layers.map(layer => [layer.id, layer]));
                    const missing = required.filter(id => !byId.has(id));
                    const overlap = strip ? project.document.layers
                      .filter(layer => layer.type === "text" && layer.visible !== false && !contact.has(layer.id) && layer.y + layer.height > strip.y + 1)
                      .map(layer => layer.id) : [];
                    const outOfCanvas = project.document.layers
                      .filter(layer => layer.type === "text" && layer.visible !== false &&
                        (layer.x < 0 || layer.y < 0 || layer.x + layer.width > project.document.size.width ||
                         layer.y + layer.height > project.document.size.height))
                      .map(layer => layer.id);
                    const boxes = ["business-headline", "business-description", "business-price", "business-validity"].map(id => {
                      const layer = byId.get(id);
                      return layer ? { id, y: layer.y, height: layer.height, bottom: layer.y + layer.height } : { id, missing: true };
                    });
                    results.push({ size, template, hasPhoto: !!project.content.assetIds?.biz, stripY: strip?.y ?? null, missing, boxes, overflow: rendered.overflow, overlap, outOfCanvas });
                  } finally {
                    renderer.destroy();
                  }
                }
              }
              return results;
            }""")
            assert len(cases) == 12, f"expected 12 square/story poster cases, got {len(cases)}"
            setup_fail = [item for item in cases if not item["hasPhoto"] or item["stripY"] is None or item["missing"]]
            assert not setup_fail, f"poster fixture must include the uploaded-photo and contact-detail layers: {setup_fail}"
            failed = [
                item for item in cases
                if item["overflow"] or item["overlap"] or item["outOfCanvas"]
            ]
            assert not failed, f"long Marathi business copy must fit all six square/story posters with photo and contact details: {failed}"
        check(
            "long Marathi business names, headlines and descriptions fit all six square/story templates with photo and contact details",
            long_marathi_business_copy_layout,
            page,
        )

        def studio_specific_file_names():
            expected = {
                "quote": "suvichar-card",
                "biodata": "marathi-biodata",
                "invite": "marathi-invitation",
                "business": "business-poster",
            }
            for studio, stem in expected.items():
                page.locator(f'.tabs [data-tab="{studio}"]').click()
                with page.expect_download(timeout=15000) as download_info:
                    page.locator("#btnDownload").click()
                name = download_info.value.suggested_filename
                assert name.startswith(stem + "-") and name.endswith(".png"), f"{studio}: unexpected filename {name}"
        check("A093 PNG filenames are specific to each of the four studios", studio_specific_file_names, page)

        def mobile_layout():
            page.set_viewport_size({"width": 360, "height": 800})
            expect(page.locator(".tabs")).to_be_visible()
            expect(page.locator("#preview")).to_be_visible()
            assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1")
        check("360px mobile viewport layout remains within screen width", mobile_layout, page)

        def four_studio_mobile_editor_layouts():
            page.set_viewport_size({"width": 360, "height": 800})
            OUTPUT_DIR.joinpath("screenshots").mkdir(parents=True, exist_ok=True)
            studio_views = [
                ("quote", "quote"),
                ("biodata", "biodata"),
                ("invite", "invite"),
                ("business", "business"),
            ]
            for studio, view_id in studio_views:
                page.locator(f'.tabs [data-tab="{studio}"]').click()
                active_view = page.locator(f"#view-{view_id}")
                expect(active_view).to_be_visible(timeout=5000)
                page.wait_for_timeout(100)
                assert page.locator("body").evaluate(
                    "el => el.scrollWidth <= window.innerWidth + 1"
                ), f"{studio} editor overflows horizontally at 360px"
                row3_widths = active_view.locator(
                    ".row3 input, .row3 select, .row3 textarea"
                ).evaluate_all(
                    "(items) => items.filter(el => el.getClientRects().length).map(el => ({id: el.id, width: el.getBoundingClientRect().width}))"
                )
                narrow = [item for item in row3_widths if item["width"] < 130]
                assert not narrow, (
                    f"{studio} editor has controls too narrow for mobile use at 360px: {narrow}"
                )
                assert active_view.locator(
                    "input:not([type=file]):not([type=range]), select, textarea"
                ).count() > 0, f"{studio} editor has no usable form controls"
                screenshot = OUTPUT_DIR / "screenshots" / f"studio-{studio}-editor-mobile-360.png"
                page.locator(".studio").screenshot(path=str(screenshot))
                print(f"FOUR-STUDIO MOBILE SCREENSHOT: {screenshot}")
        check(
            "all four studio editors remain usable at 360px and capture mobile evidence",
            four_studio_mobile_editor_layouts,
            page,
        )

        def modal_faq_footer_ads():
            page.locator("#guides").scroll_into_view_if_needed()
            assert page.locator("#guides .gcards .gcard").count() == 4
            assert page.locator("#guides .faq details").count() == 5
            first_faq = page.locator("#guides .faq details").first
            first_faq.locator("summary").click()
            expect(first_faq).to_have_attribute("open", "")
            expected = {
                "about": "आमच्याबद्दल",
                "privacy": "गोपनीयता धोरण",
                "terms": "वापराच्या अटी",
                "contact": "संपर्क",
            }
            page.locator("footer").scroll_into_view_if_needed()
            for kind, heading in expected.items():
                page.locator(f'[data-modal="{kind}"]').click()
                expect(page.locator("#modal")).to_have_class(__import__("re").compile(r"\bopen\b"))
                expect(page.locator("#modalBody h2")).to_have_text(heading)
                page.locator("#modalX").click()
                assert "open" not in (page.locator("#modal").get_attribute("class") or "")
            for ad_id in ["ad-top-banner", "ad-mid-studio", "ad-bottom-sticky"]:
                expect(page.locator("#" + ad_id)).to_be_attached()
        check("A121 A122 A126 guides, FAQs, all information modals and ad placeholders work", modal_faq_footer_ads, page)

        def footer_navigation():
            page.locator('footer [data-goto="business"]').click()
            expect(page.locator('.tabs [data-tab="business"]')).to_have_class(__import__("re").compile(r"\bactive\b"))
        check("A125 footer studio navigation opens the selected studio", footer_navigation, page)

        def random_quote_and_toast():
            page.locator('.tabs [data-tab="quote"]').click()
            page.locator("#btnDice").click()
            expect(page.locator("#qText")).not_to_have_value("")
            expect(page.locator("#toast")).to_contain_text("नवीन सुविचार", timeout=10000)
            family = page.locator("#fonts [data-f].active").get_attribute("data-f")
            assert page.evaluate("(family) => document.fonts.check('24px ' + JSON.stringify(family), 'मराठी')", family)
        check("A012 A123 random quote generation loads its font and announces success", random_quote_and_toast, page)

        def pwa_offline_shell():
            offline_context = browser.new_context(viewport={"width": 1280, "height": 900})
            # The production bootstrap reloads once on controllerchange; isolate this
            # offline test from that deliberate reload to avoid overlapping navigations.
            offline_context.add_init_script("sessionStorage.setItem('mds-sw-reload-v22', '1')")
            offline_page = offline_context.new_page()
            try:
                offline_page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
                offline_page.locator("#preview").wait_for(state="visible", timeout=15000)
                sw_state = {"active": False, "controlled": False}
                for _ in range(75):
                    sw_state = offline_page.locator("body").evaluate("""async (body) => {
                      const registration = await navigator.serviceWorker.getRegistration("/");
                      return { active: !!registration?.active, controlled: !!navigator.serviceWorker.controller };
                    }""")
                    if sw_state["active"] and sw_state["controlled"]:
                        break
                    offline_page.wait_for_timeout(200)
                assert sw_state["active"] and sw_state["controlled"], sw_state
                offline_page.wait_for_load_state("load", timeout=15000)
                registration = offline_page.evaluate("""async () => {
                  const reg = await navigator.serviceWorker.ready;
                  return { scope: reg.scope, script: reg.active && reg.active.scriptURL };
                }""")
                assert registration["script"] and registration["script"].endswith("/sw.js"), registration
                offline_context.set_offline(True)
                offline_page.reload(wait_until="domcontentloaded", timeout=15000)
                offline_page.locator("#preview").wait_for(state="visible", timeout=15000)
                assert offline_page.evaluate("!!navigator.serviceWorker.controller"), "service worker must control the offline page"
                unknown_offline = BASE_URL.rstrip("/") + "/__offline_unknown_route__"
                unknown_page = offline_context.new_page()
                try:
                    unknown_response = unknown_page.goto(unknown_offline, wait_until="domcontentloaded", timeout=10000)
                except Exception as error:
                    assert "ERR_" in str(error), f"unexpected offline navigation error: {error}"
                else:
                    assert unknown_response is None or unknown_response.status != 200, (
                        f"unknown offline route must not return 200; response={unknown_response.status if unknown_response else None}"
                    )
                    assert unknown_page.url.rstrip("/").endswith("__offline_unknown_route__"), unknown_page.url
                    expect(unknown_page.locator("#preview")).to_have_count(0)
            finally:
                offline_context.close()
        check("A109 A110 service worker registers and cached application shell opens offline", pwa_offline_shell, page)


        def poster_template_gallery():
            parsed = urlsplit(BASE_URL)
            gallery_url = f"{parsed.scheme}://{parsed.netloc}/posters.html"
            gallery = context.new_page()
            gallery_errors = []
            gallery.on("pageerror", lambda error: gallery_errors.append(f"pageerror: {error}"))
            gallery.on("console", lambda message: gallery_errors.append(f"console: {message.text}") if message.type == "error" else None)
            try:
                gallery.goto(gallery_url, wait_until="domcontentloaded", timeout=15000)
                expect(gallery.locator("#homeView")).to_be_visible(timeout=10000)
                expect(gallery.locator("#btnBack")).to_be_hidden()
                expect(gallery.locator("#categoryChips [data-category]")).to_have_count(7)
                expect(gallery.locator("#v1Gallery [data-template]")).to_have_count(6)
                OUTPUT_DIR.joinpath("screenshots").mkdir(parents=True, exist_ok=True)
                gallery.screenshot(path=str(OUTPUT_DIR / "screenshots" / "poster-gallery-desktop.png"), full_page=True)
                for category, expected in [("सण", 1), ("दुकान", 1), ("हॉटेल", 1), ("सलून", 1), ("सुविचार", 1), ("निमंत्रण", 1), ("सर्व", 6)]:
                    gallery.locator(f'#categoryChips [data-category="{category}"]').click()
                    expect(gallery.locator("#v1Gallery [data-template]")).to_have_count(expected)
                gallery.locator('#categoryChips [data-category="सर्व"]').click()
                for template_id in ["diwali", "fresh", "hotel", "beauty", "suvichar", "wedding"]:
                    gallery.locator(f'#v1Gallery [data-template="{template_id}"]').click()
                    expect(gallery.locator("#btnBack")).to_be_visible()
                    expect(gallery.locator("#editorView")).to_be_visible()
                    expect(gallery.locator("#posterPreview svg")).to_be_visible()
                    assert gallery.locator("#posterPreview svg").get_attribute("viewBox") == "0 0 1080 1350"
                    gallery.locator("#posterPreview").screenshot(path=str(OUTPUT_DIR / "screenshots" / f"poster-template-{template_id}.png"))
                    if template_id == "diwali":
                        gallery.locator('[data-field="name"]').fill("<script>not executed</script> & मराठी")
                        assert gallery.locator("#posterPreview script").count() == 0, "poster text must be escaped as SVG text"
                        gallery.locator("#btnCreatePoster").click()
                        result_state = gallery.evaluate("""() => ({resultHidden: document.querySelector("#resultView")?.hidden, resultSvg: !!document.querySelector("#resultPoster svg"), editorHidden: document.querySelector("#editorView")?.hidden, templateId: document.querySelector("#resultPoster")?.dataset.templateId})""")
                        assert not result_state["resultHidden"] and result_state["resultSvg"], f"Poster result view did not open: {result_state}; errors={gallery_errors}"
                        expect(gallery.locator("#resultView")).to_be_visible()
                        with gallery.expect_download(timeout=15000) as download_info:
                            gallery.locator("#btnDownloadV1").click()
                        data = Path(download_info.value.path()).read_bytes()
                        assert data[:8] == bytes.fromhex("89504e470d0a1a0a"), "poster gallery export is not PNG"
                        assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (1080, 1350), "poster gallery export dimensions are incorrect"
                    gallery.locator("#btnBack").click()
                    if not gallery.locator("#homeView").is_visible():
                        gallery.locator("#btnBack").click()
                    expect(gallery.locator("#homeView")).to_be_visible()
                gallery.set_viewport_size({"width": 360, "height": 800})
                assert gallery.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1"), "poster gallery overflows at 360px"
                gallery.evaluate("() => window.scrollTo(0, 0)")
                gallery.screenshot(path=str(OUTPUT_DIR / "screenshots" / "poster-gallery-mobile-360.png"), full_page=True)
            finally:
                gallery.close()
        check("six poster gallery templates, category filters, Marathi SVG safety and HD PNG export", poster_template_gallery, page)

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
