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
import re
import struct
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from time import perf_counter, perf_counter_ns
from browser_evidence import build_report, write_report
from browser_request_monitor import is_navigation_abort

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright, expect, Browser

_original_browser_new_context = Browser.new_context
def _browser_new_context_with_advanced(self, *args, **kwargs):
    context = _original_browser_new_context(self, *args, **kwargs)
    try:
        context.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const d=document.getElementById('advancedOptions'); if(d) d.open=true;});")
    except Exception:
        pass
    return context
Browser.new_context = _browser_new_context_with_advanced

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765/")
OUTPUT_DIR = Path(os.environ.get("PLAYWRIGHT_OUTPUT_DIR", "test-results"))
TEST_SCOPE = os.environ.get("MDS_BROWSER_TEST_SCOPE", "").strip().lower()
if TEST_SCOPE not in ("", "local-only"):
    raise ValueError("MDS_BROWSER_TEST_SCOPE must be empty or 'local-only'")
PASS = []
FAIL = []
OUTCOMES = []


def is_local_base_url() -> bool:
    parsed = urlsplit(BASE_URL)
    return parsed.hostname in ("127.0.0.1", "localhost", "::1")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def solid_png(width=64, height=64, rgba=(220, 30, 70, 255)):
    signature = bytes.fromhex("89504e470d0a1a0a")
    raw = b"".join(bytes([0]) + bytes(rgba) * width for _ in range(height))
    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def pattern_png(width=160, height=160):
    signature = bytes.fromhex("89504e470d0a1a0a")
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            row.extend(((x * 255) // max(1, width - 1), (y * 255) // max(1, height - 1), ((x // 20 + y // 20) % 2) * 180 + 40, 255))
        rows.append(bytes(row))
    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")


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


def fresh_page(browser, viewport=None, timezone_id=None, init_scripts=()):
    context = browser.new_context(accept_downloads=True, viewport=viewport or {"width": 1440, "height": 1100}, timezone_id=timezone_id)
    for script in init_scripts:
        context.add_init_script(script)
    page = context.new_page()
    return context, page


def wait_app(page):
    page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30000)
    page.locator("#preview").wait_for(state="visible", timeout=20000)
    page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=30000)
    page.evaluate("() => document.fonts.ready.then(() => true)")
    page.evaluate("() => { const d = document.getElementById('advancedOptions'); if (d) d.open = true; }")
    page.wait_for_timeout(350)


def canvas_to_client(page, x, y):
    page.locator("#preview").scroll_into_view_if_needed()
    box = page.locator("#preview").bounding_box()
    size = page.locator("#preview").evaluate("(canvas) => [canvas.width, canvas.height]")
    assert box and size[0] and size[1], f"canvas is not measurable: {box} {size}"
    return box["x"] + x * box["width"] / size[0], box["y"] + y * box["height"] / size[1]


def drag_canvas(page, start, end, steps=6):
    page.locator("#preview").scroll_into_view_if_needed()
    sx, sy = canvas_to_client(page, start[0], start[1])
    ex, ey = canvas_to_client(page, end[0], end[1])
    page.mouse.move(sx, sy)
    page.mouse.down()
    page.mouse.move(ex, ey, steps=steps)
    page.mouse.up()
    page.wait_for_timeout(120)


def read_idb_project(page, project_id):
    return page.evaluate("""(id) => new Promise((resolve, reject) => {
      const request = indexedDB.open("marathi-design-studio");
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction("projects", "readonly");
        const get = tx.objectStore("projects").get(id);
        get.onerror = () => reject(get.error);
        get.onsuccess = () => { db.close(); resolve(get.result || null); };
      };
    })""", project_id)


def current_idb_project(page):
    project_id = page.locator("#projectSelect").input_value()
    return read_idb_project(page, project_id)


def idb_snapshot(page):
    return page.evaluate("""() => new Promise((resolve, reject) => {
      const request = indexedDB.open("marathi-design-studio");
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction(["projects", "assets", "meta"], "readonly");
        const projectsReq = tx.objectStore("projects").getAll();
        const assetsReq = tx.objectStore("assets").getAll();
        const metaReq = tx.objectStore("meta").getAll();
        tx.oncomplete = () => {
          db.close();
          resolve({
            projects: projectsReq.result || [],
            assets: (assetsReq.result || []).map((asset) => ({
              id: asset.id, mime: asset.mime, size: asset.blob?.size || 0, width: asset.width, height: asset.height,
              originalName: asset.originalName, blobIsBlob: typeof Blob !== "undefined" && asset.blob instanceof Blob
            })),
            meta: (metaReq.result || []).map((item) => ({ key: item.key, value: item.value }))
          });
        };
        tx.onerror = () => reject(tx.error);
        tx.onabort = () => reject(tx.error || new Error("snapshot transaction aborted"));
      };
    })""")


def canvas_png(page):
    data_url = page.locator("#preview").evaluate("(canvas) => canvas.toDataURL('image/png')")
    return base64.b64decode(data_url.split(",", 1)[1])


def wait_frames(page):
    page.evaluate("() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))")


def project_without_updated(project):
    if not project:
        return project
    return {key: value for key, value in project.items() if key != "updatedAt"}


def pixel_diff_bbox(first, second):
    width, height, a = png_rgba_pixels(first)
    bw, bh, b = png_rgba_pixels(second)
    assert (width, height) == (bw, bh), "canvas dimensions changed"
    xs, ys, count = [], [], 0
    for offset in range(0, len(a), 4):
        if a[offset:offset + 4] != b[offset:offset + 4]:
            position = offset // 4
            xs.append(position % width)
            ys.append(position // width)
            count += 1
    return count, ([min(xs), min(ys), max(xs), max(ys)] if xs else None)


def save_report(started_at):
    report = build_report(BASE_URL, OUTCOMES, started_at, utc_now())
    json_path, html_path = write_report(OUTPUT_DIR, report)
    print(f"JSON report: {json_path}")
    print(f"HTML report: {html_path}")


def check(name, fn, page, *, local_only=False, include_in_local_only=False):
    if TEST_SCOPE == "local-only" and not (local_only or include_in_local_only):
        return
    if TEST_SCOPE != "local-only" and local_only and not is_local_base_url():
        OUTCOMES.append({
            "name": name,
            "status": "NOT RUN",
            "duration_ms": 0,
            "error": "requires a locally served Pages artifact; covered by the local dist-full browser step",
        })
        print(f"NOT RUN  {name}: local-only scenario")
        return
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
            page.evaluate("() => { const d = document.getElementById('advancedOptions'); if (d) d.open = true; }")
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
            non_poster_fields = {"bizTemplatePack", "offerExpiryDate", "bizHours", "bdCustomSection", "bdCustomLabel", "bdCustomValue"}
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
                    try:
                        page.wait_for_function("(before) => document.getElementById('preview').toDataURL() !== before", arg=before, timeout=3000)
                    except Exception as exc:
                        raise AssertionError(f"{tab} field {field_id or index} did not change the preview: {exc}") from exc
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
            page.locator("#bizCropModeToggle").click()
            expect(page.locator("#bizCropModeToggle")).to_have_attribute("aria-pressed", "false")
            page.wait_for_timeout(650)
            page.locator("#btnUndo").click()
            page.locator("#btnRedo").click()
            page.wait_for_timeout(900)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
            expect(page.locator("#bizName")).to_have_value(long_name)
            expect(page.locator("#bizHead")).to_have_value("सणासुदीची खास ऑफर")
            expect(page.locator("#bizPhotoLbl")).to_contain_text("सेव्ह")
            expect(page.locator("#logoPhotoLbl")).to_contain_text("सेव्ह")
            assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1"), "business editor clips horizontally at 360px"
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(350)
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

        def layer_list_pointer_and_keyboard_selection():
            selection_context, selection_page = fresh_page(browser)
            try:
                wait_app(selection_page)
                initial_png = canvas_png(selection_page)
                selection_page.locator('#layerList li[data-layer-id="quote-text"] .layer-select').click()
                expect(selection_page.locator('#layerList li[data-layer-id="quote-text"]')).to_have_class(re.compile(r"\bis-selected\b"))
                expect(selection_page.locator("#selectedLayerLabel")).to_contain_text("मुख्य सुविचार")
                wait_frames(selection_page)
                pointer_png = canvas_png(selection_page)
                assert pixel_diff_bbox(initial_png, pointer_png)[0] > 100, "pointer selection did not draw selection handles on the canvas"
                panel_button = selection_page.locator('#layerList li[data-layer-id="quote-panel"] .layer-select')
                panel_button.focus()
                selection_page.keyboard.press("Enter")
                expect(selection_page.locator('#layerList li[data-layer-id="quote-panel"]')).to_have_class(re.compile(r"\bis-selected\b"))
                expect(selection_page.locator("#selectedLayerLabel")).to_contain_text("सुविचाराची चौकट")
                wait_frames(selection_page)
                enter_png = canvas_png(selection_page)
                assert pixel_diff_bbox(pointer_png, enter_png)[0] > 100, "keyboard Enter selection did not update the canvas selection"
                sender_button = selection_page.locator('#layerList li[data-layer-id="quote-sender"] .layer-select')
                sender_button.focus()
                selection_page.keyboard.press("Space")
                expect(selection_page.locator('#layerList li[data-layer-id="quote-sender"]')).to_have_class(re.compile(r"\bis-selected\b"))
                expect(selection_page.locator("#selectedLayerLabel")).to_contain_text("पाठवणाऱ्याचे नाव")
            finally:
                selection_context.close()
        check("A059 layer-list selection works with pointer and keyboard events", layer_list_pointer_and_keyboard_selection, page)

        def shape_drag_isolation():
            shape_context, shape_page = fresh_page(browser)
            try:
                wait_app(shape_page)
                before = current_idb_project(shape_page)
                before_panel = next(layer for layer in before["document"]["layers"] if layer["id"] == "quote-panel")
                before_text = next(layer for layer in before["document"]["layers"] if layer["id"] == "quote-text")
                shape_page.locator('#layerList li[data-layer-id="quote-panel"] .layer-select').click()
                wait_frames(shape_page)
                drag_canvas(shape_page, (115, 450), (165, 500))
                wait_frames(shape_page)
                shape_page.wait_for_timeout(700)
                after = current_idb_project(shape_page)
                after_panel = next(layer for layer in after["document"]["layers"] if layer["id"] == "quote-panel")
                after_text = next(layer for layer in after["document"]["layers"] if layer["id"] == "quote-text")
                assert abs(after_panel["x"] - (before_panel["x"] + 50)) <= 2.5 and abs(after_panel["y"] - (before_panel["y"] + 50)) <= 2.5, f"shape drag did not move by the pointer delta: {before_panel} -> {after_panel}"
                assert abs(after_panel["width"] - before_panel["width"]) <= 0.01 and abs(after_panel["height"] - before_panel["height"]) <= 0.01, "shape drag unexpectedly resized the layer"
                for key in ("x", "y", "width", "height"):
                    assert abs(after_text[key] - before_text[key]) <= 0.01, f"dragging a shape also moved another layer ({key})"
            finally:
                shape_context.close()
        check("A061 individual rectangle shapes can be dragged without moving other layers", shape_drag_isolation, page)

        def image_drag_independent_of_crop():
            image_context, image_page = fresh_page(browser)
            try:
                wait_app(image_page)
                image_page.locator("#pPhoto").set_input_files({"name": "drag-photo.png", "mimeType": "image/png", "buffer": solid_png(120, 120, (205, 60, 90, 255))})
                expect(image_page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
                expect(image_page.locator('#layerList li[data-layer-id="photo-p"]')).to_be_visible(timeout=10000)
                image_page.wait_for_timeout(600)
                before = current_idb_project(image_page)
                before_layer = next(layer for layer in before["document"]["layers"] if layer["id"] == "photo-p")
                before_zoom = before["content"]["state"]["q"]
                assert image_page.locator("#cropModeToggle").get_attribute("aria-pressed") == "false"
                start = (before_layer["x"] + before_layer["width"] / 2, before_layer["y"] + before_layer["height"] / 2)
                drag_canvas(image_page, start, (start[0] + 120, start[1] + 80))
                wait_frames(image_page)
                image_page.wait_for_timeout(700)
                moved = current_idb_project(image_page)
                moved_layer = next(layer for layer in moved["document"]["layers"] if layer["id"] == "photo-p")
                moved_state = moved["content"]["state"]["q"]
                assert abs(moved_layer["x"] - (before_layer["x"] + 120)) <= 2.5 and abs(moved_layer["y"] - (before_layer["y"] + 80)) <= 2.5, f"photo move with crop mode off failed: {before_layer} -> {moved_layer}"
                for key in ("zoom", "px", "py"):
                    assert abs((moved_layer.get(key) or 0) - (before_layer.get(key) or 0)) <= 0.0001, f"photo move with crop mode off changed crop field {key}"
                    assert abs((moved_state.get(key) or 0) - (before_zoom.get(key) or 0)) <= 0.0001, f"photo move changed photo state crop field {key}"
                image_page.locator("#cropModeToggle").click()
                expect(image_page.locator("#cropModeToggle")).to_have_attribute("aria-pressed", "true")
                crop_start = (moved_layer["x"] + moved_layer["width"] / 2, moved_layer["y"] + moved_layer["height"] / 2)
                drag_canvas(image_page, crop_start, (crop_start[0] + 60, crop_start[1] + 50))
                wait_frames(image_page)
                image_page.wait_for_timeout(700)
                cropped = current_idb_project(image_page)
                cropped_layer = next(layer for layer in cropped["document"]["layers"] if layer["id"] == "photo-p")
                cropped_state = cropped["content"]["state"]["q"]
                assert abs(cropped_layer["x"] - moved_layer["x"]) <= 0.01 and abs(cropped_layer["y"] - moved_layer["y"]) <= 0.01, "crop drag moved the image layer position"
                assert abs(cropped_layer["px"] - (moved_layer["px"] + 60 / moved_layer["width"])) <= 0.03, f"crop drag did not update horizontal crop offset: {cropped_layer}"
                assert abs(cropped_layer["py"] - (moved_layer["py"] + 50 / moved_layer["height"])) <= 0.03, f"crop drag did not update vertical crop offset: {cropped_layer}"
                assert abs(cropped_state["px"] - cropped_layer["px"]) <= 0.0001 and abs(cropped_state["py"] - cropped_layer["py"]) <= 0.0001, "crop drag did not synchronize photo state"
            finally:
                image_context.close()
        check("A062 images drag independently of photo crop mode and crop mode only changes crop offsets", image_drag_independent_of_crop, page)

        def all_resize_handles():
            resize_context, resize_page = fresh_page(browser)
            try:
                wait_app(resize_page)
                resize_page.locator("#addTextLayer").click()
                expect(resize_page.locator("#layerText")).to_be_enabled()
                layer_id = resize_page.locator("#layerList li.is-selected").get_attribute("data-layer-id")
                resize_page.wait_for_timeout(150)
                wait_frames(resize_page)
                baseline_png = canvas_png(resize_page)
                baseline = {"x": 180.0, "y": 180.0, "width": 520.0, "height": 120.0}
                for handle in ("nw", "n", "ne", "e", "se", "s", "sw", "w"):
                    original = baseline
                    cx = original["x"] + (0 if "w" in handle else original["width"] if "e" in handle else original["width"] / 2)
                    cy = original["y"] + (0 if "n" in handle else original["height"] if "s" in handle else original["height"] / 2)
                    dx = -40 if "w" in handle else 40 if "e" in handle else 0
                    dy = -30 if "n" in handle else 30 if "s" in handle else 0
                    drag_canvas(resize_page, (cx, cy), (cx + dx, cy + dy))
                    wait_frames(resize_page)
                    resize_page.wait_for_timeout(650)
                    resized = current_idb_project(resize_page)
                    layer = next(item for item in resized["document"]["layers"] if item["id"] == layer_id)
                    expected = {
                        "x": original["x"] + (dx if "w" in handle else 0),
                        "y": original["y"] + (dy if "n" in handle else 0),
                        "width": original["width"] + (abs(dx) if "w" in handle or "e" in handle else 0),
                        "height": original["height"] + (abs(dy) if "n" in handle or "s" in handle else 0),
                    }
                    for key in ("x", "y", "width", "height"):
                        assert abs(layer[key] - expected[key]) <= 2.5, f"handle {handle} produced wrong {key}: got {layer[key]}, expected {expected[key]}"
                    resize_page.locator("#btnUndo").click()
                    resize_page.wait_for_timeout(650)
                    restore = current_idb_project(resize_page)
                    restored_layer = next(item for item in restore["document"]["layers"] if item["id"] == layer_id)
                    for key in ("x", "y", "width", "height"):
                        assert abs(restored_layer[key] - original[key]) <= 0.01, f"undo after handle {handle} did not restore {key}: {restored_layer[key]}"
                    resize_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                    wait_frames(resize_page)
                    restored_png = canvas_png(resize_page)
                    assert restored_png == baseline_png, f"undo after handle {handle} did not restore exact canvas pixels"
            finally:
                resize_context.close()
        check("A063 all eight resize handles resize correctly and undo restores exact geometry and pixels", all_resize_handles, page)

        def hidden_layer_behavior():
            hidden_context, hidden_page = fresh_page(browser)
            try:
                wait_app(hidden_page)
                hidden_page.locator("#addTextLayer").click()
                expect(hidden_page.locator("#layerText")).to_be_enabled()
                layer_id = hidden_page.locator("#layerList li.is-selected").get_attribute("data-layer-id")
                hidden_page.locator("#layerText").fill("A067 लपलेला स्तर")
                hidden_page.wait_for_timeout(550)
                bounds = hidden_page.evaluate("""() => ({
                  x: Number(document.querySelector('#layerX').value), y: Number(document.querySelector('#layerY').value),
                  width: Number(document.querySelector('#layerW').value), height: Number(document.querySelector('#layerH').value)
                })""")
                click_x, click_y = bounds["x"] + 70, bounds["y"] + 40
                hidden_page.locator("#preview").scroll_into_view_if_needed()
                client_x, client_y = canvas_to_client(hidden_page, 20, 20)
                hidden_page.mouse.click(client_x, client_y)
                expect(hidden_page.locator("#layerList li.is-selected")).to_have_count(0)
                wait_frames(hidden_page)
                visible_png = canvas_png(hidden_page)
                row = hidden_page.locator(f'#layerList li[data-layer-id="{layer_id}"]')
                row.locator('.layer-mini[aria-label="लपवा"]').click()
                wait_frames(hidden_page)
                hidden_png = canvas_png(hidden_page)
                changed, bbox = pixel_diff_bbox(visible_png, hidden_png)
                assert changed > 50 and bbox, f"hiding layer did not change the rendered canvas: {changed} pixels"
                assert bbox[0] >= bounds["x"] - 20 and bbox[1] >= bounds["y"] - 20 and bbox[2] <= bounds["x"] + bounds["width"] + 20 and bbox[3] <= bounds["y"] + bounds["height"] + 20, f"hiding changed pixels outside the layer bounds: {bbox} vs {bounds}"
                hidden_page.locator("#preview").scroll_into_view_if_needed()
                client_x, client_y = canvas_to_client(hidden_page, click_x, click_y)
                hidden_page.mouse.click(client_x, client_y)
                expect(hidden_page.locator("#layerList li.is-selected")).to_have_count(0)
                expect(hidden_page.locator("#selectedLayerLabel")).to_contain_text("बदल करण्यासाठी")
                hidden_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-mini[aria-label="दाखवा"]').click()
                wait_frames(hidden_page)
                unhidden_png = canvas_png(hidden_page)
                assert unhidden_png == visible_png, "unhiding layer did not restore exact rendered canvas pixels"
                hidden_page.locator("#preview").scroll_into_view_if_needed()
                client_x, client_y = canvas_to_client(hidden_page, click_x, click_y)
                hidden_page.mouse.click(client_x, client_y)
                expect(hidden_page.locator(f'#layerList li[data-layer-id="{layer_id}"]')).to_have_class(re.compile(r"\bis-selected\b"))
                expect(hidden_page.locator("#selectedLayerLabel")).to_contain_text("नवीन मजकूर")
            finally:
                hidden_context.close()
        check("A067 hidden layers do not render or receive canvas selection and reappear after unhide", hidden_layer_behavior, page)

        def photo_zoom_and_crop_reversible():
            photo_context, photo_page = fresh_page(browser)
            try:
                wait_app(photo_page)
                photo_page.locator("#pPhoto").set_input_files({"name": "undo-photo.png", "mimeType": "image/png", "buffer": pattern_png(180, 180)})
                expect(photo_page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
                expect(photo_page.locator("#pZoom")).to_be_visible(timeout=10000)
                photo_page.wait_for_timeout(650)
                original = current_idb_project(photo_page)
                wait_frames(photo_page)
                original_png = canvas_png(photo_page)
                photo_page.locator("#pZoom").evaluate("(el) => { el.value = '2'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
                photo_page.wait_for_timeout(650)
                zoomed = current_idb_project(photo_page)
                zoom_layer = next(layer for layer in zoomed["document"]["layers"] if layer["id"] == "photo-p")
                assert abs(zoom_layer["zoom"] - 2) <= 0.001 and abs(zoomed["content"]["state"]["q"]["zoom"] - 2) <= 0.001, f"photo zoom did not apply: {zoom_layer}"
                wait_frames(photo_page)
                zoomed_png = canvas_png(photo_page)
                assert zoomed_png != original_png, "photo zoom did not change the rendered canvas"
                photo_page.locator("#btnUndo").click()
                photo_page.wait_for_timeout(650)
                undone = current_idb_project(photo_page)
                undone_layer = next(layer for layer in undone["document"]["layers"] if layer["id"] == "photo-p")
                assert abs((undone_layer.get("zoom") or 1) - 1) <= 0.001 and abs((undone["content"]["state"]["q"].get("zoom") or 1) - 1) <= 0.001, "undo did not restore photo zoom"
                wait_frames(photo_page)
                assert canvas_png(photo_page) == original_png, "undo did not restore exact canvas pixels after photo zoom"
                photo_page.locator("#btnRedo").click()
                photo_page.wait_for_timeout(650)
                redone = current_idb_project(photo_page)
                redone_layer = next(layer for layer in redone["document"]["layers"] if layer["id"] == "photo-p")
                assert abs(redone_layer["zoom"] - 2) <= 0.001, "redo did not restore photo zoom"
                photo_page.locator('#layerList li[data-layer-id="photo-p"] .layer-select').click()
                wait_frames(photo_page)
                selected_zoomed_png = canvas_png(photo_page)
                photo_page.locator("#cropModeToggle").click()
                expect(photo_page.locator("#cropModeToggle")).to_have_attribute("aria-pressed", "true")
                start = (redone_layer["x"] + redone_layer["width"] / 2, redone_layer["y"] + redone_layer["height"] / 2)
                drag_canvas(photo_page, start, (start[0] + 55, start[1] + 45))
                wait_frames(photo_page)
                photo_page.wait_for_timeout(650)
                cropped = current_idb_project(photo_page)
                crop_layer = next(layer for layer in cropped["document"]["layers"] if layer["id"] == "photo-p")
                assert abs(crop_layer["px"] - 55 / crop_layer["width"]) <= 0.03 and abs(crop_layer["py"] - 45 / crop_layer["height"]) <= 0.03, f"crop drag did not change position: {crop_layer}"
                assert abs(cropped["content"]["state"]["q"]["px"] - crop_layer["px"]) <= 0.0001 and abs(cropped["content"]["state"]["q"]["py"] - crop_layer["py"]) <= 0.0001
                wait_frames(photo_page)
                cropped_png = canvas_png(photo_page)
                assert cropped_png != selected_zoomed_png, "crop position drag did not change rendered pixels"
                photo_page.locator("#btnUndo").click()
                photo_page.wait_for_timeout(650)
                uncropped = current_idb_project(photo_page)
                uncrop_layer = next(layer for layer in uncropped["document"]["layers"] if layer["id"] == "photo-p")
                assert abs(uncrop_layer.get("px") or 0) <= 0.0001 and abs(uncrop_layer.get("py") or 0) <= 0.0001, "undo did not restore photo crop position"
                assert abs(uncropped["content"]["state"]["q"].get("px") or 0) <= 0.0001 and abs(uncropped["content"]["state"]["q"].get("py") or 0) <= 0.0001
                photo_page.locator('#layerList li[data-layer-id="photo-p"] .layer-select').click()
                wait_frames(photo_page)
                assert canvas_png(photo_page) == selected_zoomed_png, "undo did not restore exact canvas pixels after crop position change"
                photo_page.locator("#btnRedo").click()
                photo_page.wait_for_timeout(650)
                recropped = current_idb_project(photo_page)
                recrop_layer = next(layer for layer in recropped["document"]["layers"] if layer["id"] == "photo-p")
                assert abs(recrop_layer["px"] - crop_layer["px"]) <= 0.0001 and abs(recrop_layer["py"] - crop_layer["py"]) <= 0.0001, "redo did not restore photo crop position"
                photo_page.locator('#layerList li[data-layer-id="photo-p"] .layer-select').click()
                wait_frames(photo_page)
                assert canvas_png(photo_page) == cropped_png, "redo did not restore exact canvas pixels after crop position change"
            finally:
                photo_context.close()
        check("A074 photo zoom and crop-position changes are reversible through undo and redo", photo_zoom_and_crop_reversible, page)

        def layer_move_and_resize_reversible():
            movement_context, movement_page = fresh_page(browser)
            try:
                wait_app(movement_page)
                movement_page.locator("#addTextLayer").click()
                expect(movement_page.locator("#layerText")).to_be_enabled()
                layer_id = movement_page.locator("#layerList li.is-selected").get_attribute("data-layer-id")
                movement_page.wait_for_timeout(200)
                wait_frames(movement_page)
                original_png = canvas_png(movement_page)
                original_geometry = {"x": 180.0, "y": 180.0, "width": 520.0, "height": 120.0}
                drag_canvas(movement_page, (450, 250), (520, 300))
                wait_frames(movement_page)
                movement_page.wait_for_timeout(650)
                moved = current_idb_project(movement_page)
                moved_layer = next(layer for layer in moved["document"]["layers"] if layer["id"] == layer_id)
                assert abs(moved_layer["x"] - 250) <= 2.5 and abs(moved_layer["y"] - 230) <= 2.5, f"layer move gesture failed: {moved_layer}"
                assert abs(moved_layer["width"] - 520) <= 0.01 and abs(moved_layer["height"] - 120) <= 0.01
                wait_frames(movement_page)
                moved_png = canvas_png(movement_page)
                assert moved_png != original_png, "layer move did not change rendered pixels"
                movement_page.locator("#btnUndo").click()
                movement_page.wait_for_timeout(650)
                undone = current_idb_project(movement_page)
                undone_layer = next(layer for layer in undone["document"]["layers"] if layer["id"] == layer_id)
                for key in original_geometry:
                    assert abs(undone_layer[key] - original_geometry[key]) <= 0.01, f"undo after move did not restore {key}: {undone_layer}"
                movement_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                wait_frames(movement_page)
                assert canvas_png(movement_page) == original_png, "undo after move did not restore exact pixel output"
                movement_page.locator("#btnRedo").click()
                movement_page.wait_for_timeout(650)
                redone = current_idb_project(movement_page)
                redone_layer = next(layer for layer in redone["document"]["layers"] if layer["id"] == layer_id)
                assert abs(redone_layer["x"] - moved_layer["x"]) <= 0.01 and abs(redone_layer["y"] - moved_layer["y"]) <= 0.01, "redo after move did not restore moved geometry"
                movement_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                wait_frames(movement_page)
                assert canvas_png(movement_page) == moved_png, "redo after move did not restore exact pixel output"
                handle_x = redone_layer["x"] + redone_layer["width"]
                handle_y = redone_layer["y"] + redone_layer["height"]
                drag_canvas(movement_page, (handle_x, handle_y), (handle_x + 60, handle_y + 40))
                wait_frames(movement_page)
                movement_page.wait_for_timeout(650)
                resized = current_idb_project(movement_page)
                resized_layer = next(layer for layer in resized["document"]["layers"] if layer["id"] == layer_id)
                assert abs(resized_layer["width"] - (moved_layer["width"] + 60)) <= 2.5 and abs(resized_layer["height"] - (moved_layer["height"] + 40)) <= 2.5, f"resize gesture failed: {resized_layer}"
                assert abs(resized_layer["x"] - moved_layer["x"]) <= 0.01 and abs(resized_layer["y"] - moved_layer["y"]) <= 0.01
                wait_frames(movement_page)
                resized_png = canvas_png(movement_page)
                assert resized_png != moved_png, "resize did not change rendered pixels"
                movement_page.locator("#btnUndo").click()
                movement_page.wait_for_timeout(650)
                unresized = current_idb_project(movement_page)
                unresized_layer = next(layer for layer in unresized["document"]["layers"] if layer["id"] == layer_id)
                for key in ("x", "y", "width", "height"):
                    assert abs(unresized_layer[key] - redone_layer[key]) <= 0.01, f"undo after resize did not restore {key}: {unresized_layer}"
                movement_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                wait_frames(movement_page)
                assert canvas_png(movement_page) == moved_png, "undo after resize did not restore exact pixel output"
                movement_page.locator("#btnRedo").click()
                movement_page.wait_for_timeout(650)
                redone_resize = current_idb_project(movement_page)
                redone_resize_layer = next(layer for layer in redone_resize["document"]["layers"] if layer["id"] == layer_id)
                assert abs(redone_resize_layer["width"] - resized_layer["width"]) <= 0.01 and abs(redone_resize_layer["height"] - resized_layer["height"]) <= 0.01, "redo after resize did not restore resized geometry"
                movement_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                wait_frames(movement_page)
                assert canvas_png(movement_page) == resized_png, "redo after resize did not restore exact pixel output"
            finally:
                movement_context.close()
        check("A075 layer movement and resizing are reversible through undo and redo with exact pixel restoration", layer_move_and_resize_reversible, page)

        def single_drag_single_history_action():
            history_context, history_page = fresh_page(browser)
            try:
                wait_app(history_page)
                layers_before_add = history_page.locator("#layerList li").count()
                history_page.locator("#addTextLayer").click()
                expect(history_page.locator("#layerList li")).to_have_count(layers_before_add + 1)
                layer_id = history_page.locator("#layerList li.is-selected").get_attribute("data-layer-id")
                history_page.wait_for_timeout(650)
                original = project_without_updated(current_idb_project(history_page))
                wait_frames(history_page)
                original_png = canvas_png(history_page)
                drag_canvas(history_page, (450, 250), (540, 320), steps=10)
                wait_frames(history_page)
                history_page.wait_for_timeout(650)
                dragged = project_without_updated(current_idb_project(history_page))
                dragged_layer = next(layer for layer in dragged["document"]["layers"] if layer["id"] == layer_id)
                assert abs(dragged_layer["x"] - 270) <= 2.5 and abs(dragged_layer["y"] - 250) <= 2.5, f"multi-step drag did not move to expected point: {dragged_layer}"
                wait_frames(history_page)
                dragged_png = canvas_png(history_page)
                history_page.locator("#btnUndo").click()
                history_page.wait_for_timeout(650)
                undone = project_without_updated(current_idb_project(history_page))
                undone_layer = next(layer for layer in undone["document"]["layers"] if layer["id"] == layer_id)
                assert abs(undone_layer["x"] - 180) <= 0.01 and abs(undone_layer["y"] - 180) <= 0.01, f"a single undo did not undo the whole drag gesture: {undone_layer}"
                assert undone == original, "a single undo after one drag did not restore exact original project state"
                history_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                wait_frames(history_page)
                assert canvas_png(history_page) == original_png, "single undo after drag did not restore exact original canvas pixels"
                history_page.locator("#btnUndo").click()
                history_page.wait_for_timeout(650)
                assert history_page.locator("#layerList li").count() == layers_before_add, "second undo did not undo the earlier add-layer action (drag produced more than one history action)"
                history_page.locator("#btnRedo").click()
                history_page.locator("#btnRedo").click()
                history_page.wait_for_timeout(650)
                redone = project_without_updated(current_idb_project(history_page))
                assert redone == dragged, "redo after a single drag did not restore exact dragged project state"
                history_page.locator(f'#layerList li[data-layer-id="{layer_id}"] .layer-select').click()
                wait_frames(history_page)
                assert canvas_png(history_page) == dragged_png, "redo after a single drag did not restore exact dragged canvas pixels"
            finally:
                history_context.close()
        check("A077 one complete drag gesture creates exactly one history action and undo/redo restore exact project state", single_drag_single_history_action, page)

        def failed_legacy_migration_retry_and_idempotence():
            migration_context, migration_page = fresh_page(browser)
            try:
                wait_app(migration_page)
                migration_page.wait_for_timeout(650)
                existing_snapshot = idb_snapshot(migration_page)
                assert existing_snapshot["projects"], "fresh app did not create the existing project used for migration safety checks"
                existing_project = project_without_updated(existing_snapshot["projects"][0])
                existing_project_id = existing_snapshot["projects"][0]["id"]
                existing_meta = {item["key"]: item["value"] for item in existing_snapshot["meta"]}
                existing_last_active = existing_meta.get("last-active-project")
                assert existing_last_active, "existing last-active meta value was not present"
                seed_raw = migration_page.evaluate("""async () => {
                  const { StudioStorage } = await import('/js/core/storage.mjs');
                  const storage = await new StudioStorage().init();
                  const existingAsset = { id: 'existing-asset-keep', blob: new Blob([new Uint8Array([1, 2, 3, 4])], { type: 'image/png' }), mime: 'image/png', width: 10, height: 10, originalName: 'existing-keep.png', createdAt: new Date().toISOString() };
                  await storage.putAsset(existingAsset);
                  const canvas = document.createElement('canvas'); canvas.width = 12; canvas.height = 12;
                  const ctx = canvas.getContext('2d'); ctx.fillStyle = '#c0392b'; ctx.fillRect(0, 0, 12, 12);
                  const legacy = {
                    ms_state: JSON.stringify({ q: { text: 'लेगसी स्थलांतर चाचणी मजकूर', cat: 'आजचा सुविचार' }, profile: { name: 'लेगसी चाचणी' } }),
                    ms_form: JSON.stringify({ bdName: 'लेगसी नाव', invName1: 'लेगसी वर' }),
                    ms_images: JSON.stringify({ p: canvas.toDataURL('image/png') })
                  };
                  for (const [key, value] of Object.entries(legacy)) localStorage.setItem(key, value);
                  return legacy;
                }""")
                seed_info = {"state": seed_raw["ms_state"], "form": seed_raw["ms_form"], "images": seed_raw["ms_images"]}
                before_failure_counts = idb_snapshot(migration_page)
                assert len(before_failure_counts["projects"]) == len(existing_snapshot["projects"])
                assert sorted(asset["id"] for asset in before_failure_counts["assets"]) == ["existing-asset-keep"]
                failure = migration_page.evaluate("""async () => {
                  const { migrateLegacyLocalStorage } = await import('/js/core/legacy-migration.mjs');
                  const { StudioStorage } = await import('/js/core/storage.mjs');
                  const storage = await new StudioStorage().init();
                  const originalPut = IDBObjectStore.prototype.put;
                  let writes = 0, aborted = false;
                  IDBObjectStore.prototype.put = function (...args) {
                    const request = originalPut.apply(this, args);
                    writes += 1;
                    if (writes === 2) {
                      aborted = true;
                      try { this.transaction.abort(); } catch (error) {}
                    }
                    return request;
                  };
                  let error = null;
                  try {
                    await migrateLegacyLocalStorage({ storage });
                  } catch (caught) {
                    error = caught && caught.message ? caught.message : String(caught);
                  } finally {
                    IDBObjectStore.prototype.put = originalPut;
                  }
                  return { error, writes, aborted };
                }""")
                assert failure["aborted"] and failure["writes"] >= 2 and failure["error"], f"IndexedDB transaction failure was not actually injected: {failure}"
                after_failure = idb_snapshot(migration_page)
                assert len(after_failure["projects"]) == len(existing_snapshot["projects"]), f"failed migration left partial projects: {[p['id'] for p in after_failure['projects']]}"
                assert [p["id"] for p in after_failure["projects"]] == [p["id"] for p in existing_snapshot["projects"]], "failed migration replaced the existing project"
                assert project_without_updated(after_failure["projects"][0]) == existing_project, "failed migration corrupted the existing project data"
                assert sorted(asset["id"] for asset in after_failure["assets"]) == ["existing-asset-keep"], f"failed migration left partial assets: {after_failure['assets']}"
                failure_meta = {item["key"]: item["value"] for item in after_failure["meta"]}
                assert "legacy-migration-v2" not in failure_meta, "failed migration wrote its completion marker"
                assert failure_meta.get("last-active-project") == existing_last_active, "failed migration changed existing metadata"
                legacy_after_failure = migration_page.evaluate("() => ({ state: localStorage.getItem('ms_state'), form: localStorage.getItem('ms_form'), images: localStorage.getItem('ms_images') })")
                assert legacy_after_failure == seed_info, "failed migration altered original legacy localStorage keys"

                retry = migration_page.evaluate("""async () => {
                  const { migrateLegacyLocalStorage } = await import('/js/core/legacy-migration.mjs');
                  const { StudioStorage } = await import('/js/core/storage.mjs');
                  const storage = await new StudioStorage().init();
                  const migrated = await migrateLegacyLocalStorage({ storage });
                  return migrated.map((project) => ({
                    id: project.id, studioId: project.studioId, title: project.title,
                    template: project.content.template, migratedFromLegacy: project.content.migratedFromLegacy,
                    assetIds: project.content.assetIds, legacyText: project.content.state.q.text,
                    layers: project.document.layers.length
                  }));
                }""")
                assert len(retry) == 4, f"retry did not migrate four studio projects: {len(retry)}"
                assert {project["studioId"] for project in retry} == {"quote", "biodata", "invitation", "business"}, f"migrated studio set is wrong: {retry}"
                assert all(project["migratedFromLegacy"] and project["template"] == "legacy" and project["legacyText"] == "लेगसी स्थलांतर चाचणी मजकूर" and project["layers"] > 0 for project in retry), f"migrated projects are incomplete: {retry}"
                migrated_asset_ids = {project["assetIds"]["p"] for project in retry}
                assert len(migrated_asset_ids) == 1 and next(iter(migrated_asset_ids)).startswith("legacy-p-"), f"migrated projects do not share one consistent photo asset: {migrated_asset_ids}"
                retry_asset_id = next(iter(migrated_asset_ids))
                after_retry = idb_snapshot(migration_page)
                assert len(after_retry["projects"]) == len(existing_snapshot["projects"]) + 4, f"retry did not keep existing and migrated projects: {len(after_retry['projects'])}"
                assert existing_project_id in [project["id"] for project in after_retry["projects"]]
                assert project_without_updated(next(project for project in after_retry["projects"] if project["id"] == existing_project_id)) == existing_project, "retry corrupted existing project"
                retry_assets = {asset["id"]: asset for asset in after_retry["assets"]}
                assert set(retry_assets) == {"existing-asset-keep", retry_asset_id}, f"retry assets inconsistent: {set(retry_assets)}"
                assert retry_assets[retry_asset_id]["blobIsBlob"] and retry_assets[retry_asset_id]["size"] > 0 and retry_assets[retry_asset_id]["mime"] == "image/png", f"migrated asset is invalid: {retry_assets[retry_asset_id]}"
                retry_meta = {item["key"]: item["value"] for item in after_retry["meta"]}
                marker = retry_meta.get("legacy-migration-v2")
                assert marker and sorted(marker["projects"]) == sorted(project["id"] for project in retry) and marker["migratedAssetSlots"] == ["p"], f"migration marker invalid: {marker}"
                assert retry_meta.get("last-active-project") == existing_last_active
                legacy_after_retry = migration_page.evaluate("() => ({ state: localStorage.getItem('ms_state'), form: localStorage.getItem('ms_form'), images: localStorage.getItem('ms_images') })")
                assert legacy_after_retry == seed_info, "successful migration altered original legacy localStorage keys"

                repeat = migration_page.evaluate("""async () => {
                  const { migrateLegacyLocalStorage } = await import('/js/core/legacy-migration.mjs');
                  const { StudioStorage } = await import('/js/core/storage.mjs');
                  const storage = await new StudioStorage().init();
                  return (await migrateLegacyLocalStorage({ storage })).length;
                }""")
                assert repeat == 0, f"repeated migration returned {repeat} projects instead of being idempotent"
                after_repeat = idb_snapshot(migration_page)
                assert len(after_repeat["projects"]) == len(after_retry["projects"]), "repeated migration duplicated projects"
                assert sorted(project["id"] for project in after_repeat["projects"]) == sorted(project["id"] for project in after_retry["projects"]), "repeated migration changed project ids"
                assert sorted(asset["id"] for asset in after_repeat["assets"]) == sorted(asset["id"] for asset in after_retry["assets"]), "repeated migration changed assets"
                repeat_meta = {item["key"]: item["value"] for item in after_repeat["meta"]}
                assert repeat_meta.get("legacy-migration-v2") == marker, "repeated migration rewrote the completion marker"
                legacy_after_repeat = migration_page.evaluate("() => ({ state: localStorage.getItem('ms_state'), form: localStorage.getItem('ms_form'), images: localStorage.getItem('ms_images') })")
                assert legacy_after_repeat == seed_info, "repeated migration altered original legacy localStorage keys"
            finally:
                migration_context.close()
        check("A085 failed legacy IndexedDB migration is atomic, retryable, idempotent and keeps legacy keys intact", failed_legacy_migration_retry_and_idempotence, page)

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

        def print_to_pdf_workflow():
            print_context, print_page = fresh_page(browser)
            try:
                wait_app(print_page)
                print_page.locator('.tabs [data-tab="biodata"]').click()
                expect(print_page.locator('.tabs [data-tab="biodata"]')).to_have_class(re.compile(r"\bactive\b"))
                print_page.locator("#bdSample").click()
                print_page.wait_for_timeout(350)
                expect(print_page.locator("#canvasSizeLabel")).to_contain_text("1240 × 1754")
                with print_page.expect_download(timeout=10000) as download_info:
                    print_page.locator("#btnDownload").click()
                reference_png = Path(download_info.value.path()).read_bytes()
                png_idat(reference_png)
                ref_w, ref_h, ref_pixels = png_rgba_pixels(reference_png)
                assert (ref_w, ref_h) == (1240, 1754), f"unexpected biodata A4 canvas size: {(ref_w, ref_h)}"
                # Stub only the native dialog; the app still builds the real print image through its production export path.
                print_page.evaluate("() => { window.__printCalls = 0; window.print = () => { window.__printCalls += 1; }; }")
                print_page.locator("#btnPrint").click()
                print_page.wait_for_function("() => window.__printCalls === 1", timeout=10000)
                print_page.wait_for_function("() => { const img = document.querySelector('#printImg'); return img && img.src.startsWith('blob:') && img.complete && img.naturalWidth > 0; }", timeout=15000)
                print_info = print_page.locator("#printImg").evaluate("""async (img) => {
                  const blob = await (await fetch(img.src)).blob();
                  const dataUrl = await new Promise((resolve, reject) => {
                    const reader = new FileReader();
                    reader.onload = () => resolve(reader.result);
                    reader.onerror = () => reject(reader.error);
                    reader.readAsDataURL(blob);
                  });
                  const bytes = new Uint8Array(await blob.arrayBuffer());
                  const canvas = document.createElement('canvas');
                  canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
                  const context = canvas.getContext('2d', { willReadFrequently: true });
                  context.drawImage(img, 0, 0);
                  const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
                  let nonWhite = 0;
                  for (let i = 0; i < pixels.length; i += 4) {
                    if (pixels[i] < 248 || pixels[i + 1] < 248 || pixels[i + 2] < 248) nonWhite++;
                  }
                  return { dataUrl, width: img.naturalWidth, height: img.naturalHeight, mime: blob.type, size: blob.size, signature: Array.from(bytes.slice(0, 8)), nonWhite };
                }""")
                assert print_info["mime"] == "image/png" and print_info["size"] > 10000, f"print image blob invalid: {print_info}"
                assert print_info["signature"] == [137, 80, 78, 71, 13, 10, 26, 10], "print image is not a PNG"
                assert (print_info["width"], print_info["height"]) == (1240, 1754), f"print image dimensions are wrong: {print_info}"
                assert print_info["nonWhite"] > 10000, f"print image appears blank: {print_info}"
                print_png = base64.b64decode(print_info["dataUrl"].split(",", 1)[1])
                png_idat(print_png)
                png_w, png_h, png_pixels = png_rgba_pixels(print_png)
                assert (png_w, png_h) == (1240, 1754)
                assert png_pixels == ref_pixels, "print image pixels differ from the actual exported artwork"

                print_page.emulate_media(media="print")
                print_page.wait_for_timeout(120)
                layout = print_page.evaluate("""() => {
                  const area = document.querySelector('#printArea');
                  const img = document.querySelector('#printImg');
                  const visibleBodyChildren = [...document.body.children]
                    .filter((el) => getComputedStyle(el).display !== 'none' && el.tagName !== 'SCRIPT' && el.tagName !== 'STYLE')
                    .map((el) => el.id || el.tagName);
                  const areaStyle = getComputedStyle(area);
                  const imgStyle = getComputedStyle(img);
                  const rect = img.getBoundingClientRect();
                  return {
                    visibleBodyChildren, areaDisplay: areaStyle.display, areaVisibility: areaStyle.visibility,
                    imgVisibility: imgStyle.visibility, imgObjectFit: imgStyle.objectFit,
                    imgRect: [rect.left, rect.top, rect.width, rect.height],
                    viewport: [window.innerWidth, window.innerHeight],
                    natural: [img.naturalWidth, img.naturalHeight]
                  };
                }""")
                assert layout["visibleBodyChildren"] == ["printArea"], f"print CSS left other content visible: {layout}"
                assert layout["areaDisplay"] == "grid" and layout["areaVisibility"] == "visible" and layout["imgVisibility"] == "visible", f"print area or image hidden: {layout}"
                assert layout["natural"] == [1240, 1754]
                left, top, width, height = layout["imgRect"]
                viewport_w, viewport_h = layout["viewport"]
                assert width > 100 and height > 100, f"print image has no layout box: {layout}"
                assert left >= -1 and top >= -1 and left + width <= viewport_w + 1 and top + height <= viewport_h + 1, f"print image overflows print viewport: {layout}"
                assert abs((width / height) - (1240 / 1754)) <= 0.005, f"print image aspect ratio changed: {layout}"

                pdf = print_page.pdf(format="A4", print_background=True)
                assert len(pdf) > 20000, f"generated PDF is too small: {len(pdf)}"
                assert pdf.startswith(b"%PDF-"), "generated document is not a PDF"
                assert b"%%EOF" in pdf[-1024:], "generated PDF is truncated"
                media_box = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]", pdf)
                assert media_box, "generated PDF has no MediaBox"
                page_w, page_h = float(media_box.group(3)), float(media_box.group(4))
                assert abs(page_w - 595.28) <= 1.5 and abs(page_h - 841.89) <= 1.5, f"PDF page is not A4: {(page_w, page_h)}"
                page_count = len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf))
                assert page_count == 1, f"single-card print unexpectedly produced {page_count} pages"
                assert re.search(rb"/Subtype\s*/Image", pdf), "generated PDF has no embedded image XObject"
                pdf_width = re.search(rb"/Width\s+(\d+)", pdf)
                pdf_height = re.search(rb"/Height\s+(\d+)", pdf)
                assert pdf_width and pdf_height, "embedded PDF image has no dimensions"
                pdf_w, pdf_h = int(pdf_width.group(1)), int(pdf_height.group(1))
                assert pdf_w >= 1000 and pdf_h >= 1400 and abs((pdf_w / pdf_h) - (1240 / 1754)) <= 0.01, f"embedded PDF image dimensions invalid: {(pdf_w, pdf_h)}"
                if layout["imgObjectFit"] not in ("contain", "fill"):
                    raise AssertionError(f"unexpected print object-fit: {layout['imgObjectFit']}")
                print_page.emulate_media(media="screen")
            finally:
                print_context.close()
        check("A026 real print-to-PDF workflow produces A4 PDF bytes with embedded rendered image and print-only CSS", print_to_pdf_workflow, page)

        def multiline_line_spacing():
            spacing_context, spacing_page = fresh_page(browser)
            try:
                wait_app(spacing_page)
                spacing_page.locator("#qText").fill("")
                spacing_page.wait_for_timeout(650)
                wait_frames(spacing_page)
                empty_png = canvas_png(spacing_page)
                text = "क ख ग\nच छ ज\nट ठ ड"
                spacing_page.locator("#qText").fill(text)
                spacing_page.wait_for_timeout(700)
                wait_frames(spacing_page)
                lines_png = canvas_png(spacing_page)
                changed, bbox = pixel_diff_bbox(empty_png, lines_png)
                assert changed > 100 and bbox, f"multiline quote did not render pixels: {changed}"
                width, height, first_pixels = png_rgba_pixels(empty_png)
                _, _, second_pixels = png_rgba_pixels(lines_png)
                rows = []
                for y in range(height):
                    count = 0
                    row_start = y * width * 4
                    for x in range(width):
                        offset = row_start + x * 4
                        if first_pixels[offset:offset + 4] != second_pixels[offset:offset + 4]:
                            count += 1
                    if count > 2:
                        rows.append(y)
                bands = []
                for y in rows:
                    if not bands or y > bands[-1][1] + 1:
                        bands.append([y, y])
                    else:
                        bands[-1][1] = y
                assert len(bands) == 3, f"expected three rendered line bands, found {bands}"
                assert bands[0][1] < bands[1][0] and bands[1][1] < bands[2][0], f"rendered lines are not separated: {bands}"
                layout = spacing_page.evaluate("""async () => {
                  const { layoutText } = await import('/js/core/text-layout.mjs');
                  const id = document.querySelector('#projectSelect').value;
                  const project = await new Promise((resolve, reject) => {
                    const request = indexedDB.open('marathi-design-studio');
                    request.onerror = () => reject(request.error);
                    request.onsuccess = () => {
                      const db = request.result;
                      const get = db.transaction('projects', 'readonly').objectStore('projects').get(id);
                      get.onerror = () => reject(get.error);
                      get.onsuccess = () => { db.close(); resolve(get.result); };
                    };
                  });
                  const layer = project.document.layers.find((item) => item.id === 'quote-text');
                  const ctx = document.createElement('canvas').getContext('2d');
                  await document.fonts.ready;
                  const scaled = { ...layer, fontSize: Number(layer.fontSize) * (Number(project.design.fontScale) || 1) };
                  const result = layoutText(ctx, scaled, { minFontSize: layer.minFontSize || 12 });
                  return { lines: result.lines, lineHeight: result.lineHeight, requiredHeight: result.requiredHeight, overflow: result.overflow, layer: { x: layer.x, y: layer.y, width: layer.width, height: layer.height } };
                }""")
                assert layout["lines"] == text.split("\n") and len(layout["lines"]) == 3, f"real layoutText did not preserve three lines: {layout}"
                centers = [(top + bottom) / 2 for top, bottom in bands]
                pitch_one = centers[1] - centers[0]
                pitch_two = centers[2] - centers[1]
                assert abs(pitch_one - layout["lineHeight"]) <= 3.0 and abs(pitch_two - layout["lineHeight"]) <= 3.0, f"rendered line pitch differs from layoutText lineHeight {layout['lineHeight']}: bands={bands}, centers={centers}"
                for index in range(len(bands) - 1):
                    gap = bands[index + 1][0] - bands[index][1] - 1
                    assert gap >= 1, f"rendered lines have no gap between bands: {bands}"
                for top, bottom in bands:
                    assert (bottom - top + 1) <= layout["lineHeight"], f"rendered line band is taller than the line pitch: band={top}-{bottom}, pitch={layout['lineHeight']}"
                bounds = layout["layer"]
                assert bbox[0] >= bounds["x"] - 20 and bbox[1] >= bounds["y"] - 20 and bbox[2] <= bounds["x"] + bounds["width"] + 20 and bbox[3] <= bounds["y"] + bounds["height"] + 20, f"multiline text rendered outside its layer: {bbox} vs {bounds}"
            finally:
                spacing_context.close()
        check("A102 multiline content renders three separated line bands at real layoutText line pitch", multiline_line_spacing, page)

        OVERSIZED = "श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट औरंगाबाद "

        def overflow_warning_for(studio):
            overflow_context, overflow_page = fresh_page(browser)
            try:
                wait_app(overflow_page)
                wait_frames(overflow_page)
                before_png = canvas_png(overflow_page)
                if studio == "biodata":
                    overflow_page.locator('.tabs [data-tab="biodata"]').click()
                    expect(overflow_page.locator('.tabs [data-tab="biodata"]')).to_have_class(re.compile(r"\bactive\b"))
                    overflow_page.wait_for_timeout(200)
                    wait_frames(overflow_page)
                    before_png = canvas_png(overflow_page)
                    overflow_page.locator("#bdName").fill(OVERSIZED * 80)
                elif studio == "invitation":
                    overflow_page.locator('.tabs [data-tab="invite"]').click()
                    expect(overflow_page.locator('.tabs [data-tab="invite"]')).to_have_class(re.compile(r"\bactive\b"))
                    overflow_page.wait_for_timeout(200)
                    wait_frames(overflow_page)
                    before_png = canvas_png(overflow_page)
                    overflow_page.locator("#invName1").fill(OVERSIZED * 80)
                elif studio == "business":
                    overflow_page.locator('.tabs [data-tab="business"]').click()
                    expect(overflow_page.locator('.tabs [data-tab="business"]')).to_have_class(re.compile(r"\bactive\b"))
                    overflow_page.wait_for_timeout(200)
                    wait_frames(overflow_page)
                    before_png = canvas_png(overflow_page)
                    overflow_page.locator("#bizDesc").fill(OVERSIZED * 260)
                else:
                    raise AssertionError(f"unsupported overflow studio: {studio}")
                overflow_page.wait_for_timeout(800)
                wait_frames(overflow_page)
                after_png = canvas_png(overflow_page)
                changed, _ = pixel_diff_bbox(before_png, after_png)
                assert changed > 100, f"{studio} overflow text did not change rendered canvas pixels"
                expect(overflow_page.locator("#saveStatus")).to_be_visible()
                expect(overflow_page.locator("#saveStatus")).to_contain_text("काही मजकूर चौकटीत पूर्ण बसत नाही.")
                assert overflow_page.locator("#saveStatus").get_attribute("data-state") == "warning", "overflow warning did not set warning state"
                expect(overflow_page.locator("#layerHelp")).to_be_visible()
                expect(overflow_page.locator("#layerHelp")).to_have_text("अक्षरांचा आकार कमी करा किंवा मजकूर थोडक्यात लिहा.")
            finally:
                overflow_context.close()

        def biodata_overflow_warning():
            overflow_warning_for("biodata")
        check("A103 biodata overflow is surfaced with visible warning text and warning state", biodata_overflow_warning, page)

        def invitation_overflow_warning():
            overflow_warning_for("invitation")
        check("A104 invitation overflow is surfaced with visible warning text and warning state", invitation_overflow_warning, page)

        def business_overflow_warning():
            overflow_warning_for("business")
        check("A105 business description overflow is surfaced with visible warning text and warning state", business_overflow_warning, page)

        def export_refuses_overflow_in_all_studios():
            expected_sizes = {"quote": (1080, 1080), "biodata": (1240, 1754), "invitation": (1080, 1920), "business": (1080, 1080)}
            for studio in ("quote", "biodata", "invitation", "business"):
                export_context, export_page = fresh_page(browser)
                try:
                    wait_app(export_page)
                    if studio == "quote":
                        export_page.locator("#addTextLayer").click()
                        expect(export_page.locator("#layerText")).to_be_enabled()
                        export_page.locator("#layerText").fill(OVERSIZED * 120)
                    elif studio == "biodata":
                        export_page.locator('.tabs [data-tab="biodata"]').click()
                        expect(export_page.locator('.tabs [data-tab="biodata"]')).to_have_class(re.compile(r"\bactive\b"))
                        export_page.locator("#bdName").fill(OVERSIZED * 80)
                    elif studio == "invitation":
                        export_page.locator('.tabs [data-tab="invite"]').click()
                        expect(export_page.locator('.tabs [data-tab="invite"]')).to_have_class(re.compile(r"\bactive\b"))
                        export_page.locator("#invName1").fill(OVERSIZED * 80)
                    else:
                        export_page.locator('.tabs [data-tab="business"]').click()
                        expect(export_page.locator('.tabs [data-tab="business"]')).to_have_class(re.compile(r"\bactive\b"))
                        export_page.locator("#bizDesc").fill(OVERSIZED * 260)
                    export_page.wait_for_timeout(800)
                    wait_frames(export_page)
                    expect(export_page.locator("#saveStatus")).to_contain_text("काही मजकूर चौकटीत पूर्ण बसत नाही.")
                    downloads = []
                    export_page.on("download", lambda download: downloads.append(download))
                    export_page.locator("#btnDownload").click()
                    expect(export_page.locator("#toast")).to_have_class(re.compile(r"\bshow\b"), timeout=5000)
                    expect(export_page.locator("#toast")).to_contain_text("HD इमेज तयार करता आली नाही.")
                    export_page.wait_for_timeout(300)
                    assert not downloads, f"{studio} exported a PNG despite text overflow"
                    if studio == "quote":
                        export_page.locator("#layerText").fill("छोटा मजकूर")
                    elif studio == "biodata":
                        export_page.locator("#bdName").fill("सचिन पाटील")
                    elif studio == "invitation":
                        export_page.locator("#invName1").fill("सचिन पाटील")
                    else:
                        export_page.locator("#bizDesc").fill("ताजा माल, घरपोच सेवा.")
                    export_page.wait_for_timeout(800)
                    with export_page.expect_download(timeout=15000) as download_info:
                        export_page.locator("#btnDownload").click()
                    data = Path(download_info.value.path()).read_bytes()
                    png_idat(data)
                    width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
                    assert (width, height) == expected_sizes[studio], f"{studio} valid export size is wrong: {(width, height)}"
                    assert len(data) > 10000, f"{studio} valid export is unexpectedly small: {len(data)}"
                finally:
                    export_context.close()
        check("A106 overlong content never exports silently and valid shortened text exports in all four studios", export_refuses_overflow_in_all_studios, page)

        def fonts_loaded_before_layout_measurements():
            font_context, font_page = fresh_page(browser, init_scripts=["""
              (() => {
                const declared = ["Tiro Devanagari Marathi", "Rozha One", "Yatra One", "Kalam", "Noto Sans Devanagari"];
                window.__fontEvidence = { loads: [], measurements: [], seen: {} };
                const originalLoad = document.fonts && document.fonts.load ? document.fonts.load.bind(document.fonts) : null;
                if (originalLoad) {
                  document.fonts.load = function (font, text) {
                    const entry = { font: String(font || ''), text: String(text || '') };
                    window.__fontEvidence.loads.push(entry);
                    const result = originalLoad(font, text);
                    result.then((faces) => { entry.loaded = (faces || []).some((face) => face.status === 'loaded'); });
                    return result;
                  };
                }
                const originalMeasure = CanvasRenderingContext2D.prototype.measureText;
                CanvasRenderingContext2D.prototype.measureText = function (text) {
                  const font = this.font || '';
                  const match = /\\d+px\\s+(?:"([^"]+)"|'([^']+)'|([^,\\s]+))/.exec(font);
                  const family = match ? (match[1] || match[2] || match[3]) : null;
                  if (family && declared.includes(family)) {
                    const loaded = [...document.fonts].some((face) => face.family.replace(/^["']|["']$/g, '') === family && face.status === 'loaded');
                    const key = family + '|' + loaded;
                    if (!window.__fontEvidence.seen[key]) {
                      window.__fontEvidence.seen[key] = true;
                      window.__fontEvidence.measurements.push({ family, font, loaded });
                    }
                  }
                  return originalMeasure.apply(this, arguments);
                };
              })();
            """])
            try:
                wait_app(font_page)
                font_page.wait_for_timeout(300)
                initial_evidence = font_page.evaluate("window.__fontEvidence")
                assert initial_evidence["measurements"], "no real canvas text measurements were recorded"
                assert all(entry["loaded"] for entry in initial_evidence["measurements"]), f"layout measured a declared font before it was loaded: {initial_evidence['measurements']}"
                assert any(entry["family"] == "Tiro Devanagari Marathi" and entry["loaded"] for entry in initial_evidence["measurements"]), f"startup font was never measured after loading: {initial_evidence['measurements']}"
                assert any("Tiro Devanagari Marathi" in entry["font"] and entry.get("loaded") for entry in initial_evidence["loads"]), f"startup font was not explicitly loaded before use: {initial_evidence['loads']}"
                before_png = canvas_png(font_page)
                font_page.locator('#fonts [data-f="Kalam"]').click()
                expect(font_page.locator('#fonts [data-f="Kalam"]')).to_have_class(re.compile(r"\bactive\b"), timeout=10000)
                font_page.wait_for_timeout(250)
                wait_frames(font_page)
                after_png = canvas_png(font_page)
                changed, _ = pixel_diff_bbox(before_png, after_png)
                assert changed > 100, "selecting Kalam did not change rendered text pixels"
                switched_evidence = font_page.evaluate("window.__fontEvidence")
                assert all(entry["loaded"] for entry in switched_evidence["measurements"]), f"layout measured a declared font before it was loaded after font switch: {switched_evidence['measurements']}"
                assert any(entry["family"] == "Kalam" and entry["loaded"] for entry in switched_evidence["measurements"]), f"Kalam was measured before loading or never measured: {switched_evidence['measurements']}"
                assert any("Kalam" in entry["font"] and entry.get("loaded") for entry in switched_evidence["loads"]), f"Kalam was not explicitly loaded before layout: {switched_evidence['loads']}"
                assert font_page.evaluate("() => document.fonts.check('400 24px \"Kalam\"', 'मराठी')"), "Kalam face is not actually available in document.fonts"
            finally:
                font_context.close()
        check("A107 fonts are loaded before final canvas layout measurements at startup and after font switching", fonts_loaded_before_layout_measurements, page)

        theme_reference_cache = {}

        def theme_reference_data():
            if "data" in theme_reference_cache:
                return theme_reference_cache["data"]
            theme_context = browser.new_context(
                accept_downloads=True,
                viewport={"width": 1440, "height": 1100},
                service_workers="block",
            )

            def strip_reference_csp(route):
                request = route.request
                if request.resource_type != "document":
                    route.continue_()
                    return
                response = route.fetch()
                headers = {
                    key: value for key, value in response.headers.items()
                    if key.lower() not in ("content-security-policy", "content-encoding", "content-length")
                }
                route.fulfill(
                    status=response.status,
                    headers=headers,
                    body=response.body(),
                )

            theme_context.route("**/*", strip_reference_csp)
            theme_page = theme_context.new_page()
            try:
                theme_page.goto(BASE_URL, wait_until="domcontentloaded", timeout=20000)
                legacy_source = Path("legacy/index.legacy.html").read_text(encoding="utf-8")
                start = legacy_source.index("/* ---- Decorative primitives ---- */")
                end = legacy_source.index("function textColor(t)", start)
                theme_code = legacy_source[start:end]
                data = theme_page.evaluate("""async (themeCode) => {
                  const { drawThemeBackground } = await import('/js/core/theme-renderer.mjs');
                  const themes = ['paithani', 'peshwai', 'warli', 'bhakti', 'sahyadri', 'mumbai'];
                  const sizes = [['square', 1080, 1080], ['story', 1080, 1920]];
                  const results = {};
                  for (const [sizeKey, w, h] of sizes) {
                    let legacyKeys = null;
                    for (const theme of themes) {
                      const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h;
                      const ctx = canvas.getContext('2d', { willReadFrequently: true });
                      const project = { design: { theme, sizeKey, fontScale: 1, stickers: true, watermark: false, bgDark: true, bgOverlay: 0.45, font: 'Tiro Devanagari Marathi', color: '#ffffff' }, document: { size: { width: w, height: h } } };
                      drawThemeBackground(ctx, project, {});
                      const modularData = canvas.toDataURL('image/png');
                      const pixels = ctx.getImageData(0, 0, w, h).data;
                      const colors = new Set(); let sampledOpaque = 0;
                      for (let i = 0; i < pixels.length; i += 4 * 53) {
                        if (pixels[i + 3] > 0) sampledOpaque += 1;
                        colors.add(`${pixels[i]},${pixels[i + 1]},${pixels[i + 2]},${pixels[i + 3]}`);
                        if (colors.size > 500) break;
                      }
                      const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
                      const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()))).map((b) => b.toString(16).padStart(2, '0')).join('');
                      let match = null;
                      if (theme !== 'mumbai') {
                        const legacyCanvas = document.createElement('canvas'); legacyCanvas.width = w; legacyCanvas.height = h;
                        const legacyCtx = legacyCanvas.getContext('2d');
                        const legacyState = { theme, size: sizeKey, stickers: true, watermark: false, bgDark: true, bgOverlay: 0.45, fontScale: 1, font: 'Tiro Devanagari Marathi', color: '#ffffff' };
                        const legacyImages = { bg: null };
                        const drawImageCover = () => {};
                        const buildLegacyTheme = new Function('ctx', 'S', 'IMG', 'drawImageCover', themeCode + ' return THEME;');
                        const legacyTheme = buildLegacyTheme(legacyCtx, legacyState, legacyImages, drawImageCover);
                        if (legacyKeys === null) legacyKeys = Object.keys(legacyTheme);
                        if (legacyTheme[theme] && typeof legacyTheme[theme].bg === 'function') legacyTheme[theme].bg(w, h);
                        const legacyData = legacyCanvas.toDataURL('image/png');
                        match = legacyData === modularData;
                        if (!match) {
                          const a = ctx.getImageData(0, 0, w, h).data, b = legacyCtx.getImageData(0, 0, w, h).data;
                          let differing = 0;
                          for (let i = 0; i < a.length; i += 4) if (a[i] !== b[i] || a[i + 1] !== b[i + 1] || a[i + 2] !== b[i + 2] || a[i + 3] !== b[i + 3]) differing += 1;
                          match = { equal: false, differing };
                        }
                      }
                      results[`${theme}:${sizeKey}`] = { match, digest, nonBlank: sampledOpaque > 1000, colors: colors.size, legacyAvailable: theme !== 'mumbai', legacyKeys: legacyKeys ? [...legacyKeys] : null };
                    }
                  }
                  return results;
                }""", theme_code)
                theme_reference_cache["data"] = data
                for key, value in data.items():
                    match = value["match"]
                    print(f"THEME PIXELS {key}: match={match} colors={value['colors']} sha256={value['digest'][:16]}...")
                return data
            finally:
                theme_context.close()

        def theme_matches_legacy(theme):
            data = theme_reference_data()
            for size_key in ("square", "story"):
                row = data[f"{theme}:{size_key}"]
                assert row["legacyAvailable"], f"legacy {theme} theme was not found"
                match = row["match"]
                assert match is True, f"{theme} {size_key} canvas differs from preserved legacy renderer: {match}; digest={row['digest']}"
                assert row["nonBlank"] and row["colors"] > 5, f"{theme} render appears blank: {row}"

        def paithani_reference():
            theme_matches_legacy("paithani")
        check("A044 Paithani rendering matches the preserved legacy reference canvas pixels", paithani_reference, page)

        def peshwai_reference():
            theme_matches_legacy("peshwai")
        check("A045 Peshwai rendering matches the preserved legacy reference canvas pixels", peshwai_reference, page)

        def warli_reference():
            theme_matches_legacy("warli")
        check("A046 Warli rendering matches the preserved legacy reference canvas pixels", warli_reference, page)

        def bhakti_reference():
            theme_matches_legacy("bhakti")
        check("A047 Bhakti rendering matches the preserved legacy reference canvas pixels", bhakti_reference, page)

        def sahyadri_reference():
            theme_matches_legacy("sahyadri")
        check("A048 Sahyadri rendering matches the preserved legacy reference canvas pixels", sahyadri_reference, page)

        def mumbai_distinct_working_renderer():
            data = theme_reference_data()
            for size_key in ("square", "story"):
                row = data[f"mumbai:{size_key}"]
                assert row["nonBlank"] and row["colors"] > 20, f"Mumbai render is blank or nearly flat: {row}"
                assert "mumbai" not in (row["legacyKeys"] or []), "legacy theme table unexpectedly contains mumbai"
                for other in ("paithani", "peshwai", "warli", "bhakti", "sahyadri", "photo"):
                    if f"{other}:{size_key}" in data:
                        assert row["digest"] != data[f"{other}:{size_key}"]["digest"], f"Mumbai {size_key} output is identical to {other}"
            ui_context, ui_page = fresh_page(browser)
            try:
                wait_app(ui_page)
                ui_page.locator('#themes [data-t="paithani"]').click()
                expect(ui_page.locator('#themes [data-t="paithani"]')).to_have_class(re.compile(r"\bactive\b"))
                wait_frames(ui_page)
                before_png = canvas_png(ui_page)
                ui_page.locator('#themes [data-t="mumbai"]').click()
                expect(ui_page.locator('#themes [data-t="mumbai"]')).to_have_class(re.compile(r"\bactive\b"))
                wait_frames(ui_page)
                after_png = canvas_png(ui_page)
                changed, _ = pixel_diff_bbox(before_png, after_png)
                assert changed > 1000, f"selecting Mumbai theme did not change the working canvas: {changed} pixels"
            finally:
                ui_context.close()
        check("A050 Mumbai has a distinct working renderer and changes the live canvas", mumbai_distinct_working_renderer, page)

        def three_step_workflow_end_to_end():
            step_context, step_page = fresh_page(browser)
            try:
                wait_app(step_page)
                assert step_page.locator("#step1").evaluate("el => el.classList.contains('active')"), "step 1 is not active at start"
                assert not step_page.locator("#step2").evaluate("el => el.classList.contains('active')")
                assert not step_page.locator("#step3").evaluate("el => el.classList.contains('active')")
                quote_text = "तीन पायऱ्यांची पूर्ण चाचणी"
                step_page.locator("#qText").fill(quote_text)
                expect(step_page.locator("#qText")).to_have_value(quote_text)
                step_page.locator('#themes [data-t="warli"]').click()
                expect(step_page.locator('#themes [data-t="warli"]')).to_have_class(re.compile(r"\bactive\b"))
                wait_frames(step_page)
                assert step_page.locator("#step1").evaluate("el => el.classList.contains('active')") and step_page.locator("#step2").evaluate("el => el.classList.contains('active')"), "step 2 did not activate after design selection"
                assert not step_page.locator("#step3").evaluate("el => el.classList.contains('active')")
                with step_page.expect_download(timeout=15000) as download_info:
                    step_page.locator("#btnDownload").click()
                data = Path(download_info.value.path()).read_bytes()
                png_idat(data)
                assert download_info.value.suggested_filename.endswith(".png") and len(data) > 10000
                expect(step_page.locator("#toast")).to_contain_text("HD इमेज तयार")
                assert step_page.locator("#step1").evaluate("el => el.classList.contains('active')") and step_page.locator("#step2").evaluate("el => el.classList.contains('active')") and step_page.locator("#step3").evaluate("el => el.classList.contains('active')"), "step 3 did not activate after download"
                assert step_page.locator("#saveStatus").get_attribute("data-state") != "error"
            finally:
                step_context.close()
        check("A119 full three-step workflow works from information entry to design choice to real PNG download", three_step_workflow_end_to_end, page)

        def fixed_clock_script(iso_timestamp):
            return """
              (() => {
                const fixed = new Date(%s).getTime();
                const RealDate = Date;
                class FixedDate extends RealDate {
                  constructor(...args) { if (args.length === 0) super(fixed); else super(...args); }
                  static now() { return fixed; }
                }
                window.Date = FixedDate;
              })();
            """ % repr(iso_timestamp).replace("'", '"')

        def festival_banner_state(festival_page):
            return festival_page.evaluate("""() => {
              const strip = document.querySelector('#festivalStrip');
              return { hidden: strip.hidden, inlineDisplay: strip.style.display, computedDisplay: getComputedStyle(strip).display, text: strip.innerText, html: strip.innerHTML };
            }""")

        def festival_reminders_controlled_clock():
            scenarios = [
                ("2026-01-14T12:00:00+05:30", True, ["आज", "मकर संक्रांत"], False),
                ("2026-01-04T12:00:00+05:30", True, ["मकर संक्रांत", "अजून १० दिवसांवर"], False),
                ("2026-01-03T12:00:00+05:30", False, [], False),
                ("2026-12-27T12:00:00+05:30", True, ["नवीन वर्ष", "अजून ५ दिवसांवर"], False),
            ]
            for timestamp, should_show, expected_parts, click_cta in scenarios:
                festival_context, festival_page = fresh_page(browser, timezone_id="Asia/Kolkata", init_scripts=[fixed_clock_script(timestamp)])
                try:
                    wait_app(festival_page)
                    state = festival_banner_state(festival_page)
                    if should_show:
                        assert not state["hidden"] and state["inlineDisplay"] == "block" and state["computedDisplay"] != "none", f"festival banner hidden for controlled date {timestamp}: {state}"
                        for part in expected_parts:
                            assert part in state["text"], f"festival banner for {timestamp} is missing {part!r}: {state['text']}"
                        if click_cta:
                            festival_page.locator("#festivalQuote").click()
                            expect(festival_page.locator('.tabs [data-tab="quote"]')).to_have_class(re.compile(r"\bactive\b"))
                            expect(festival_page.locator('#qCats [data-category="मकर संक्रांत"]')).to_have_class(re.compile(r"\bactive\b"))
                            assert festival_page.locator("#qText").input_value().strip(), "festival CTA did not load a quote"
                    else:
                        assert state["hidden"] and state["inlineDisplay"] == "none" and state["computedDisplay"] == "none", f"festival banner should be hidden for controlled date {timestamp}: {state}"
                        assert not state["text"].strip(), f"hidden festival banner still contains text: {state}"
                finally:
                    festival_context.close()
        check("A120 festival reminders respect exact dates, ten-day boundary and year rollover under a controlled clock", festival_reminders_controlled_clock, page)

        def install_prompt_accept_cancel_and_dismissal():
            install_context, install_page = fresh_page(browser)
            try:
                wait_app(install_page)
                assert "show" not in (install_page.locator("#installBanner").get_attribute("class") or ""), "install banner shown without beforeinstallprompt"
                install_page.evaluate("""() => {
                  window.__installPromptEvidence = { calls: 0, events: [] };
                  window.__dispatchInstallPrompt = (outcome) => {
                    const event = new Event('beforeinstallprompt', { cancelable: true });
                    event.prompt = () => { window.__installPromptEvidence.calls += 1; };
                    event.userChoice = Promise.resolve({ outcome });
                    const dispatched = window.dispatchEvent(event);
                    window.__installPromptEvidence.events.push({ outcome, defaultPrevented: event.defaultPrevented, dispatched });
                    return { defaultPrevented: event.defaultPrevented, dispatched, calls: window.__installPromptEvidence.calls };
                  };
                  window.__dispatchInstallPrompt('accepted');
                }""")
                expect(install_page.locator("#installBanner")).to_have_class(re.compile(r"\bshow\b"))
                expect(install_page.locator("#btnInstall")).to_be_visible()
                expect(install_page.locator("#btnInstallHdr")).to_be_visible()
                first = install_page.evaluate("window.__installPromptEvidence.events[0]")
                assert first["defaultPrevented"] and not first["dispatched"], f"beforeinstallprompt was not prevented as required: {first}"
                install_page.locator("#btnInstall").click()
                expect(install_page.locator("#toast")).to_contain_text("इन्स्टॉल झाले!")
                assert install_page.evaluate("window.__installPromptEvidence.calls") == 1, "install prompt was not invoked"
                assert "show" not in (install_page.locator("#installBanner").get_attribute("class") or ""), "install banner stayed visible after acceptance"
                install_page.evaluate("window.__dispatchInstallPrompt('dismissed')")
                expect(install_page.locator("#installBanner")).to_have_class(re.compile(r"\bshow\b"))
                install_page.locator("#btnInstall").click()
                expect(install_page.locator("#toast")).to_contain_text("इन्स्टॉल रद्द केले.")
                assert install_page.evaluate("window.__installPromptEvidence.calls") == 2, "second install prompt was not invoked"
                assert "show" not in (install_page.locator("#installBanner").get_attribute("class") or "")
                install_page.evaluate("window.__dispatchInstallPrompt('accepted')")
                expect(install_page.locator("#installBanner")).to_have_class(re.compile(r"\bshow\b"))
                install_page.locator("#btnInstallNo").click()
                assert "show" not in (install_page.locator("#installBanner").get_attribute("class") or ""), "install banner did not dismiss via later button"
                assert install_page.evaluate("() => localStorage.getItem('ms_installDismissed')") == "true", "install dismissal was not persisted"
                install_page.reload(wait_until="domcontentloaded")
                install_page.locator("#preview").wait_for(state="visible", timeout=15000)
                install_page.wait_for_function("() => !!document.querySelector('#projectSelect')?.value", timeout=15000)
                assert "show" not in (install_page.locator("#installBanner").get_attribute("class") or ""), "dismissed install banner returned after reload"
                install_page.evaluate("""() => {
                  const event = new Event('beforeinstallprompt', { cancelable: true });
                  event.prompt = () => {}; event.userChoice = Promise.resolve({ outcome: 'accepted' });
                  window.dispatchEvent(event);
                }""")
                install_page.wait_for_timeout(200)
                assert "show" not in (install_page.locator("#installBanner").get_attribute("class") or ""), "persisted dismissal was ignored by a new beforeinstallprompt event"
            finally:
                install_context.close()
        check("A124 beforeinstallprompt shows the banner, invokes the prompt, handles acceptance/cancellation and persists dismissal", install_prompt_accept_cancel_and_dismissal, page)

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

        def mocked_web_share():
            page.locator('.tabs [data-tab="quote"]').click()
            marker = "A094 Web Share payload verification"
            page.locator("#qText").fill(marker)
            page.evaluate("""() => {
              window.__mdsSharePayload = null;
              Object.defineProperty(navigator, "canShare", {
                configurable: true,
                value: (payload) => Array.isArray(payload?.files) &&
                  payload.files.length === 1 &&
                  payload.files[0] instanceof File &&
                  payload.files[0].type === "image/png"
              });
              Object.defineProperty(navigator, "share", {
                configurable: true,
                value: async (payload) => {
                  window.__mdsSharePayload = {
                    title: payload.title || "",
                    text: payload.text || "",
                    files: Array.from(payload.files || []).map((file) => ({
                      name: file.name, type: file.type, size: file.size
                    }))
                  };
                }
              });
            }""")
            try:
                page.locator("#btnShare").click()
                page.wait_for_function("() => window.__mdsSharePayload !== null", timeout=10000)
                payload = page.evaluate("() => window.__mdsSharePayload")
                assert payload["title"] == "मराठी शुभेच्छा कार्ड", payload
                assert marker in payload["text"], payload
                assert len(payload["files"]) == 1, payload
                file = payload["files"][0]
                assert file["name"].endswith(".png") and file["type"] == "image/png" and file["size"] > 0, file
            finally:
                page.evaluate("""() => {
                  delete navigator.canShare;
                  delete navigator.share;
                  delete window.__mdsSharePayload;
                }""")
        check("A094 mocked Web Share API receives the Marathi caption and generated PNG file", mocked_web_share, page)

        def whatsapp_share_fallback():
            page.locator('.tabs [data-tab="quote"]').click()
            marker = "A095 WhatsApp fallback URL verification"
            page.locator("#qText").fill(marker)
            page.evaluate("""() => {
              window.__mdsOpened = null;
              window.__mdsDownloaded = null;
              window.__mdsOriginalOpen = window.open;
              window.__mdsOriginalAnchorClick = HTMLAnchorElement.prototype.click;
              window.open = (url, target, features) => {
                window.__mdsOpened = { url: String(url), target, features };
                return null;
              };
              HTMLAnchorElement.prototype.click = function() {
                if (this.download) {
                  window.__mdsDownloaded = { filename: this.download, href: this.href };
                  return;
                }
                return window.__mdsOriginalAnchorClick.call(this);
              };
              Object.defineProperty(navigator, "canShare", {
                configurable: true, value: () => false
              });
            }""")
            try:
                page.locator("#btnShare").click()
                page.wait_for_function("() => window.__mdsOpened !== null && window.__mdsDownloaded !== null", timeout=10000)
                result = page.evaluate("""() => {
                  const opened = window.__mdsOpened;
                  const url = new URL(opened.url);
                  return {
                    origin: url.origin, pathname: url.pathname, text: url.searchParams.get("text"),
                    target: opened.target, features: opened.features,
                    filename: window.__mdsDownloaded.filename,
                    downloadedBlob: window.__mdsDownloaded.href.startsWith("blob:")
                  };
                }""")
                assert result["origin"] == "https://wa.me" and result["pathname"] == "/", result
                assert marker in result["text"], result
                assert "असे मोफत मराठी कार्ड बनवा:" in result["text"], result
                assert result["target"] == "_blank" and "noopener" in result["features"] and "noreferrer" in result["features"], result
                assert result["filename"].startswith("suvichar-card-") and result["filename"].endswith(".png"), result
                assert result["downloadedBlob"], result
            finally:
                page.evaluate("""() => {
                  window.open = window.__mdsOriginalOpen;
                  HTMLAnchorElement.prototype.click = window.__mdsOriginalAnchorClick;
                  delete navigator.canShare;
                  delete window.__mdsOpened;
                  delete window.__mdsDownloaded;
                  delete window.__mdsOriginalOpen;
                  delete window.__mdsOriginalAnchorClick;
                }""")
        check("A095 WhatsApp fallback opens the exact encoded caption URL and downloads the PNG", whatsapp_share_fallback, page)

        def caption_clipboard_api():
            page.locator('.tabs [data-tab="quote"]').click()
            marker = "A096 primary clipboard API verification"
            page.locator("#qText").fill(marker)
            page.evaluate("""() => {
              window.__mdsClipboardText = null;
              Object.defineProperty(navigator, "clipboard", {
                configurable: true,
                value: { writeText: async (value) => { window.__mdsClipboardText = String(value); } }
              });
            }""")
            try:
                page.locator("#btnCopyCaption").click()
                page.wait_for_function("() => window.__mdsClipboardText !== null", timeout=10000)
                copied = page.evaluate("() => window.__mdsClipboardText")
                assert marker in copied, copied
                assert "असे मोफत मराठी कार्ड बनवा:" in copied, copied
            finally:
                page.evaluate("""() => {
                  delete navigator.clipboard;
                  delete window.__mdsClipboardText;
                }""")
        check("A096 caption copy writes the complete Marathi caption through Clipboard API", caption_clipboard_api, page)

        def clipboard_exec_command_fallback():
            page.locator('.tabs [data-tab="quote"]').click()
            marker = "A097 legacy clipboard fallback verification"
            page.locator("#qText").fill(marker)
            page.evaluate("""() => {
              window.__mdsFallbackCopy = null;
              window.__mdsFallbackTextarea = null;
              Object.defineProperty(navigator, "clipboard", {
                configurable: true, value: undefined
              });
              Object.defineProperty(document, "execCommand", {
                configurable: true,
                value: (command) => {
                  const active = document.activeElement;
                  window.__mdsFallbackCopy = {
                    command,
                    tagName: active?.tagName || "",
                    value: active?.value || "",
                    selectionStart: active?.selectionStart,
                    selectionEnd: active?.selectionEnd,
                    valueLength: active?.value?.length
                  };
                  window.__mdsFallbackTextarea = active;
                  return command === "copy";
                }
              });
            }""")
            try:
                page.locator("#btnCopyCaption").click()
                page.wait_for_function("() => window.__mdsFallbackCopy !== null", timeout=10000)
                result = page.evaluate("""() => ({
                  ...window.__mdsFallbackCopy,
                  textareaRemoved: !window.__mdsFallbackTextarea.isConnected
                })""")
                assert result["command"] == "copy" and result["tagName"] == "TEXTAREA", result
                assert marker in result["value"], result
                assert result["selectionStart"] == 0 and result["selectionEnd"] == result["valueLength"], result
                assert result["textareaRemoved"], result
            finally:
                page.evaluate("""() => {
                  delete navigator.clipboard;
                  delete document.execCommand;
                  delete window.__mdsFallbackCopy;
                  delete window.__mdsFallbackTextarea;
                }""")
        check("A097 Clipboard fallback selects and copies the caption then removes its temporary textarea", clipboard_exec_command_fallback, page)

        def mobile_layout():
            page.set_viewport_size({"width": 360, "height": 800})
            expect(page.locator(".tabs")).to_be_visible()
            expect(page.locator("#preview")).to_be_visible()
            assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth + 1")
        check("360px mobile viewport layout remains within screen width", mobile_layout, page)

        def modal_faq_footer_ads():
            page.locator("#guides").scroll_into_view_if_needed()
            assert page.locator("#howTo").get_attribute("open") is None
            assert page.locator("#faq").get_attribute("open") is None
            page.locator("#howTo > summary").click()
            expect(page.locator("#howTo")).to_have_attribute("open", "")
            assert page.locator("#howTo .gcards .gcard").count() == 4
            page.locator("#faq > summary").click()
            expect(page.locator("#faq")).to_have_attribute("open", "")
            assert page.locator("#faq .faq details").count() == 5
            first_faq = page.locator("#faq .faq details").first
            first_faq.locator("summary").click()
            expect(first_faq).to_have_attribute("open", "")
            for href in ("/about.html", "/privacy.html", "/terms.html"):
                expect(page.locator(f'footer a[href="{href}"]')).to_have_count(1)
            expected = {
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

                # The standalone poster gallery is a separately routed app shell.
                # It must be available from the install precache on the first offline visit.
                offline_gallery_page = offline_context.new_page()
                gallery_response = offline_gallery_page.goto(
                    BASE_URL.rstrip("/") + "/posters.html",
                    wait_until="domcontentloaded",
                    timeout=10000,
                )
                assert gallery_response is not None and gallery_response.status == 200, (
                    f"poster gallery must open from the offline precache; "
                    f"response={gallery_response.status if gallery_response else None}"
                )
                expect(offline_gallery_page.locator("#v1Gallery .v1-card")).to_have_count(6, timeout=10000)
                offline_gallery_page.locator("#v1Gallery .v1-card").first.click()
                expect(offline_gallery_page.locator("#editorView")).to_be_visible(timeout=10000)
                expect(offline_gallery_page.locator("#posterPreview svg")).to_be_attached(timeout=10000)
                expect(offline_gallery_page.locator("#posterForm [data-field]")).not_to_have_count(0, timeout=10000)

                # A109/A110 — guide and policy clean URLs must resolve from the offline cache.
                clean_pages = [
                    ("/guides", "मराठी पोस्टर आणि कार्ड तयार करण्याच्या मार्गदर्शिका"),
                    ("/guides/local-business-poster", "स्थानिक व्यवसायासाठी चांगले पोस्टर कसे बनवावे?"),
                    ("/guides/kirana-offer-poster", "किराणा किंवा जनरल स्टोअरसाठी ऑफर पोस्टर"),
                    ("/guides/hotel-tiffin-poster", "हॉटेल, रेस्टॉरंट किंवा टिफिन सेवेसाठी पोस्टर"),
                    ("/guides/salon-beauty-poster", "सलून आणि ब्युटी पार्लरसाठी आकर्षक पोस्टर"),
                    ("/guides/festival-suvichar-cards", "सणांच्या शुभेच्छा आणि सुविचार कार्ड"),
                    ("/guides/marathi-wedding-biodata", "मराठी लग्न बायोडाटा तयार करताना काय तपासावे?"),
                    ("/guides/invitation-card", "लग्न किंवा कार्यक्रमासाठी आमंत्रण पत्रिका"),
                    ("/guides/whatsapp-hd-poster-download", "WhatsApp साठी HD पोस्टर डाउनलोड आणि शेअर"),
                    ("/guides/marathi-birthday-wishes", "मराठी वाढदिवसाच्या शुभेच्छा संदेश आणि कार्ड"),
                    ("/guides/makarsankranti-wishes", "मकर संक्रांतीच्या शुभेच्छा: तयार मराठी संदेश"),
                    ("/privacy", "गोपनीयता धोरण"),
                    ("/terms", "वापराच्या अटी"),
                ]
                for clean_path, expected_heading in clean_pages:
                    content_page = offline_context.new_page()
                    try:
                        content_response = content_page.goto(
                            BASE_URL.rstrip("/") + clean_path,
                            wait_until="domcontentloaded",
                            timeout=10000,
                        )
                        assert content_response is not None and content_response.status == 200, (
                            f"clean URL must open offline: {clean_path}; "
                            f"status={content_response.status if content_response else None}"
                        )
                        expect(content_page.locator("h1")).to_contain_text(expected_heading)
                        canonical_url = content_page.locator('link[rel="canonical"]').get_attribute("href")
                        assert canonical_url and canonical_url.endswith(clean_path), (
                            f"clean route canonical mismatch: {clean_path} -> {canonical_url}"
                        )
                    finally:
                        content_page.close()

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

        def service_worker_details():
            root = Path(__file__).resolve().parents[1]
            worker_source = (root / "sw.js").read_text(encoding="utf-8")
            match = re.search(r"const CORE_ASSETS\s*=\s*\[(.*?)\];", worker_source, re.S)
            assert match, "service worker CORE_ASSETS list could not be read"
            assets = re.findall(r"""["']([^"']+)["']""", match.group(1))
            assert assets, "service worker CORE_ASSETS list is empty"
            assert all(path.startswith("/") and not path.startswith("//") for path in assets), f"CORE_ASSETS must contain same-origin paths: {assets}"
            old_version_line = next((line for line in worker_source.splitlines() if line.startswith("const CACHE_VERSION =")), None)
            assert old_version_line, "current service worker cache version was not found"
            prefix_match = re.search(r'^const CACHE_PREFIX\s*=\s*"([^"]+)"', worker_source, re.M)
            assert prefix_match, "service worker CACHE_PREFIX was not found"
            cache_prefix = prefix_match.group(1)
            old_cache_name = old_version_line.split("=", 1)[1].strip().rstrip(";").strip().replace(chr(96) + "${CACHE_PREFIX}", cache_prefix).strip(chr(96)).strip('"').strip("'")
            assert old_cache_name.startswith(cache_prefix), f"service worker cache name must use the owned prefix: {old_cache_name!r}"
            return root, worker_source, assets, cache_prefix, old_cache_name, old_version_line

        def required_module_graph(root, assets):
            entries = ["/js/app.mjs", "/js/poster-gallery.mjs"]
            graph = set()

            def visit(rel_path):
                if rel_path in graph:
                    return
                module_path = root / rel_path.lstrip("/")
                assert module_path.is_file(), f"imported module file does not exist: {rel_path}"
                graph.add(rel_path)
                source = module_path.read_text(encoding="utf-8")
                for match in re.finditer(r"""(?:from\s+|import\s*\(?\s*)["']([^"']+)["']""", source):
                    spec = match.group(1)
                    assert not re.match(r"^(?:[a-z]+:)?//", spec), f"{rel_path} imports an external dependency: {spec}"
                    if spec.startswith("."):
                        target = (module_path.parent / spec).resolve()
                        target_rel = "/" + target.relative_to(root.resolve()).as_posix()
                        visit(target_rel)

            for entry in entries:
                assert entry in assets, f"entry module {entry} is not in CORE_ASSETS"
                visit(entry)
            missing = sorted(graph - set(assets))
            assert not missing, f"required imported modules are missing from CORE_ASSETS: {missing}"
            return graph

        def offline_required_modules():
            root, worker_source, assets, cache_prefix, cache_name, old_version_line = service_worker_details()
            required_modules = sorted(required_module_graph(root, assets))
            assert required_modules, "no required ES modules were found in the import graph"
            module_context = browser.new_context(viewport={"width": 1280, "height": 900})
            module_context.add_init_script("sessionStorage.setItem('mds-sw-reload-v22', '1')")
            module_page = module_context.new_page()
            try:
                parsed = urlsplit(BASE_URL)
                origin = f"{parsed.scheme}://{parsed.netloc}"
                preflight_page = module_context.new_page()
                preflight_page.goto(origin + "/robots.txt", wait_until="domcontentloaded", timeout=15000)
                pre_state = preflight_page.evaluate("""async () => ({
                  cacheNames: await caches.keys(),
                  registrations: (await navigator.serviceWorker.getRegistrations()).length
                })""")
                assert pre_state["cacheNames"] == [] and pre_state["registrations"] == 0, f"fresh browser context was not cache-free: {pre_state}"
                preflight_page.close()
                module_page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
                module_page.locator("#preview").wait_for(state="visible", timeout=15000)
                state = {"active": False, "controlled": False}
                for _ in range(75):
                    state = module_page.evaluate("""async () => {
                      const registration = await navigator.serviceWorker.getRegistration("/");
                      return {active: !!registration?.active, controlled: !!navigator.serviceWorker.controller,
                        script: registration?.active?.scriptURL || ""};
                    }""")
                    if state["active"] and state["controlled"] and state["script"].endswith("/sw.js"):
                        break
                    module_page.wait_for_timeout(200)
                assert state["active"] and state["controlled"] and state["script"].endswith("/sw.js"), state
                cache_state = module_page.evaluate("""async ({cacheName, assets}) => {
                  const names = await caches.keys();
                  const cache = await caches.open(cacheName);
                  const cachedPaths = new Set((await cache.keys()).map(request => new URL(request.url).pathname));
                  return {names, cachedCount: cachedPaths.size, missing: assets.filter(path => !cachedPaths.has(path))};
                }""", {"cacheName": cache_name, "assets": assets})
                assert cache_state["names"] == [cache_name], f"fresh install produced unexpected caches: {cache_state['names']}"
                assert cache_state["cachedCount"] >= len(assets), f"cache population count is below the required assets: {cache_state['cachedCount']}/{len(assets)}"
                assert not cache_state["missing"], f"service worker cache is missing assets: {cache_state['missing']}"
                module_context.set_offline(True)
                results = module_page.evaluate("""async (paths) => {
                  const nonce = String(Date.now());
                  const results = [];
                  for (const path of paths) {
                    try {
                      const response = await fetch(path + "?__offline_acceptance=" + nonce, {cache: "no-store"});
                      const body = await response.text();
                      results.push({path, status: response.status, bytes: body.length});
                    } catch (error) {
                      results.push({path, error: String(error)});
                    }
                  }
                  return results;
                }""", required_modules)
                failures = [item for item in results if item.get("status") != 200 or item.get("bytes", 0) <= 0]
                assert not failures, f"required ES modules were unavailable offline: {failures}"
                assert [item.get("path") for item in results] == required_modules, "not every required module was checked"
            finally:
                module_context.close()
        check("A111 every required service-worker ES module can be fetched from cache while offline", offline_required_modules, page)

        upgrade_state = {}

        def served_asset_dir(root):
            parsed = urlsplit(BASE_URL)
            if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
                raise AssertionError("service-worker upgrade scenarios require a locally served Pages artifact; BASE_URL must be local")
            candidates = []
            if os.environ.get("MDS_TEST_SERVED_DIR"):
                candidates.append(Path(os.environ["MDS_TEST_SERVED_DIR"]))
            candidates.extend([root / "dist-full", root])
            for candidate in candidates:
                if (candidate / "sw.js").is_file():
                    return candidate
            raise AssertionError("served Pages artifact directory with sw.js was not found")

        def write_test_worker(root, served_dir, name, cache_name, interrupted=False):
            _, worker_source, assets, cache_prefix, old_cache_name, old_version_line = service_worker_details()
            new_version_line = f'const CACHE_VERSION = "{cache_name}";'
            source = worker_source.replace(old_version_line, new_version_line, 1)
            assert source != worker_source, "test worker version replacement did not occur"
            if interrupted:
                marker = "const CORE_ASSETS = ["
                assert marker in source, "service worker CORE_ASSETS marker was not found"
                source = source.replace(marker, marker + '\n  "/__mds_missing_asset_for_interrupted_install__.js",', 1)
            script_path = served_dir / name
            script_path.write_text(source, encoding="utf-8")
            return script_path, "/" + name

        def wait_for_controller(page_handle, script_url, timeout=30):
            deadline = perf_counter() + timeout
            last = ""
            while perf_counter() < deadline:
                last = page_handle.evaluate("() => navigator.serviceWorker.controller?.scriptURL || ''")
                if last.endswith(script_url):
                    return last
                page_handle.wait_for_timeout(150)
            raise AssertionError(f"worker did not take control: expected {script_url}, last={last}")

        def wait_for_upgrade(page_handle, script_url, new_cache, absent_caches, timeout=30):
            deadline = perf_counter() + timeout
            last = None
            while perf_counter() < deadline:
                last = page_handle.evaluate("""async ({scriptUrl, newCache, absentCaches}) => {
                  const controller = navigator.serviceWorker.controller;
                  const names = await caches.keys();
                  const script = controller?.scriptURL || "";
                  return {script, names, ready: !!controller && script.endsWith(scriptUrl) && names.includes(newCache) && absentCaches.every(name => !names.includes(name))};
                }""", {"scriptUrl": script_url, "newCache": new_cache, "absentCaches": absent_caches})
                if last["ready"]:
                    return last
                page_handle.wait_for_timeout(150)
            raise AssertionError(f"worker update did not complete: expected {script_url}, cache {new_cache}, absent {absent_caches}; last={last}")

        def offline_module_check(page_handle, paths, marker):
            results = page_handle.evaluate("""async ({paths, marker}) => {
              const nonce = String(Date.now());
              const results = [];
              for (const path of paths) {
                try {
                  const response = await fetch(path + "?__" + marker + "=" + nonce, {cache: "no-store"});
                  const body = await response.text();
                  results.push({path, status: response.status, bytes: body.length});
                } catch (error) {
                  results.push({path, error: String(error)});
                }
              }
              return results;
            }""", {"paths": paths, "marker": marker})
            failures = [item for item in results if item.get("status") != 200 or item.get("bytes", 0) <= 0]
            assert not failures, f"required modules were unavailable offline ({marker}): {failures}"
            assert [item.get("path") for item in results] == paths, f"not every required module was checked ({marker})"

        def pwa_update_without_mixed_modules():
            root, worker_source, assets, cache_prefix, old_cache_name, old_version_line = service_worker_details()
            required_modules = sorted(required_module_graph(root, assets))
            served_dir = served_asset_dir(root)
            assert (served_dir / "sw.js").read_text(encoding="utf-8") == worker_source, "served sw.js does not match source sw.js"
            token = str(os.getpid()) + "-" + str(perf_counter_ns())
            new_cache_name = "marathi-design-studio-v30-acceptance-" + token
            broken_cache_name = "marathi-design-studio-v31-interrupted-" + token
            recovered_cache_name = "marathi-design-studio-v32-recovered-" + token
            script_path, test_script_url = write_test_worker(root, served_dir, "mds-qa-sw-upgrade-" + token + ".js", new_cache_name)
            broken_path, broken_url = write_test_worker(root, served_dir, "mds-qa-sw-interrupted-" + token + ".js", broken_cache_name, interrupted=True)
            recovered_path, recovered_url = write_test_worker(root, served_dir, "mds-qa-sw-recovered-" + token + ".js", recovered_cache_name)
            unrelated_caches = {
                "unrelated-tool-cache-" + token: "preserve-unrelated-tool",
                "shared-app-shell-" + token: "preserve-shared-app",
                "x-marathi-design-studio-copy-" + token: "preserve-prefixed-by-other",
            }
            sentinel_key = "/__mds_unrelated_cache_sentinel__"
            update_context = browser.new_context(viewport={"width": 1280, "height": 900})
            update_context.add_init_script("sessionStorage.setItem('mds-sw-reload-v22', '1')")
            update_page = update_context.new_page()
            second_page = update_context.new_page()
            try:
                update_page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
                update_page.locator("#preview").wait_for(state="visible", timeout=15000)
                wait_for_controller(update_page, "/sw.js")
                second_page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
                second_page.locator("#preview").wait_for(state="visible", timeout=15000)
                wait_for_controller(second_page, "/sw.js")
                old_names = update_page.evaluate("() => caches.keys()")
                assert old_cache_name in old_names, f"expected previous application cache is absent: {old_names}"
                parsed = urlsplit(BASE_URL)
                expected_origin = f"{parsed.scheme}://{parsed.netloc}"
                scope = update_page.evaluate("async () => (await navigator.serviceWorker.getRegistration('/'))?.scope || ''")
                assert scope.rstrip("/") == expected_origin, f"service worker scope must cover the application origin: {scope}"
                update_page.evaluate("""async ({entries, key}) => {
                  for (const [cacheName, value] of Object.entries(entries)) {
                    const cache = await caches.open(cacheName);
                    await cache.put(key + "/" + encodeURIComponent(cacheName), new Response(value, {headers: {"Content-Type": "text/plain"}}));
                  }
                }""", {"entries": unrelated_caches, "key": sentinel_key})
                update_page.evaluate("""async (scriptUrl) => {
                  await navigator.serviceWorker.register(scriptUrl, {scope: "/", updateViaCache: "none"});
                }""", test_script_url)
                for tab in (update_page, second_page):
                    wait_for_upgrade(tab, test_script_url, new_cache_name, [old_cache_name])
                cache_state = update_page.evaluate("""async ({newCache, oldCache, unrelated, key, assets, prefix}) => {
                  const names = await caches.keys();
                  const cache = await caches.open(newCache);
                  const cachedPaths = new Set((await cache.keys()).map(request => new URL(request.url).pathname));
                  const unrelatedState = {};
                  for (const cacheName of Object.keys(unrelated)) {
                    const handle = await caches.open(cacheName);
                    const response = await handle.match(key + "/" + encodeURIComponent(cacheName));
                    unrelatedState[cacheName] = response ? await response.text() : null;
                  }
                  return {
                    names,
                    newCachePresent: names.includes(newCache),
                    oldCachePresent: names.includes(oldCache),
                    unexpectedOwned: names.filter(name => name.startsWith(prefix) && name !== newCache),
                    missingAssets: assets.filter(path => !cachedPaths.has(path)),
                    unrelatedState
                  };
                }""", {"newCache": new_cache_name, "oldCache": old_cache_name, "unrelated": unrelated_caches, "key": sentinel_key, "assets": assets, "prefix": cache_prefix})
                assert cache_state["newCachePresent"] and not cache_state["oldCachePresent"], cache_state
                assert not cache_state["unexpectedOwned"], f"old application-owned caches were not removed: {cache_state['unexpectedOwned']}"
                assert not cache_state["missingAssets"], f"new worker activated without a complete core cache: {cache_state['missingAssets']}"
                for cache_name, expected in unrelated_caches.items():
                    assert cache_state["unrelatedState"][cache_name] == expected, f"unrelated cache was modified or deleted: {cache_name}: {cache_state['unrelatedState']}"

                update_context.set_offline(True)
                for tab in (update_page, second_page):
                    tab.reload(wait_until="domcontentloaded", timeout=15000)
                    tab.locator("#preview").wait_for(state="visible", timeout=15000)
                    assert tab.evaluate("(scriptUrl) => navigator.serviceWorker.controller?.scriptURL.endsWith(scriptUrl)", test_script_url), "offline page is not controlled by the updated worker"
                offline_module_check(update_page, required_modules, "updated_offline_acceptance")

                update_context.set_offline(False)
                register_state = update_page.evaluate("""async (scriptUrl) => {
                  const registration = await navigator.serviceWorker.register(scriptUrl, {scope: "/", updateViaCache: "none"});
                  return {installing: registration.installing?.state || null, waiting: registration.waiting?.state || null, active: registration.active?.scriptURL || ""};
                }""", broken_url)
                saw_installing = bool(register_state["installing"] or register_state["waiting"])
                interrupted_state = {}
                for attempt in range(80):
                    interrupted_state = update_page.evaluate("""async () => {
                      const registration = await navigator.serviceWorker.getRegistration("/");
                      return {active: registration?.active?.scriptURL || "", installing: registration?.installing?.state || null,
                        waiting: registration?.waiting?.state || null, caches: await caches.keys()};
                    }""")
                    if interrupted_state["installing"] or interrupted_state["waiting"]:
                        saw_installing = True
                        update_page.wait_for_timeout(150)
                        continue
                    if saw_installing or attempt >= 4:
                        break
                    update_page.wait_for_timeout(150)
                assert saw_installing, f"interrupted worker installation did not start: {register_state}"
                assert interrupted_state["active"].endswith(test_script_url), f"failed installation replaced the active worker: {interrupted_state}"
                assert interrupted_state["installing"] is None and interrupted_state["waiting"] is None, interrupted_state
                assert new_cache_name in interrupted_state["caches"], f"previous complete cache was removed during failed installation: {interrupted_state['caches']}"
                if broken_cache_name in interrupted_state["caches"]:
                    broken_entries = update_page.evaluate("async (name) => (await (await caches.open(name)).keys()).length", broken_cache_name)
                    assert broken_entries == 0, f"failed installation left partial cache entries: {broken_entries}"
                update_context.set_offline(True)
                update_page.reload(wait_until="domcontentloaded", timeout=15000)
                update_page.locator("#preview").wait_for(state="visible", timeout=15000)
                assert update_page.evaluate("(scriptUrl) => navigator.serviceWorker.controller?.scriptURL.endsWith(scriptUrl)", test_script_url), "interrupted installation broke the previously active offline worker"
                offline_module_check(update_page, required_modules, "interrupted_rollback_offline_acceptance")

                update_context.set_offline(False)
                update_page.evaluate("""async (scriptUrl) => {
                  await navigator.serviceWorker.register(scriptUrl, {scope: "/", updateViaCache: "none"});
                }""", recovered_url)
                wait_for_upgrade(update_page, recovered_url, recovered_cache_name, [new_cache_name, old_cache_name, broken_cache_name])
                recovered_state = update_page.evaluate("""async ({recoveredCache, unrelated, key, assets}) => {
                  const names = await caches.keys();
                  const cache = await caches.open(recoveredCache);
                  const cachedPaths = new Set((await cache.keys()).map(request => new URL(request.url).pathname));
                  const unrelatedState = {};
                  for (const cacheName of Object.keys(unrelated)) {
                    const handle = await caches.open(cacheName);
                    const response = await handle.match(key + "/" + encodeURIComponent(cacheName));
                    unrelatedState[cacheName] = response ? await response.text() : null;
                  }
                  return {names, missingAssets: assets.filter(path => !cachedPaths.has(path)), unrelatedState};
                }""", {"recoveredCache": recovered_cache_name, "unrelated": unrelated_caches, "key": sentinel_key, "assets": assets})
                assert not recovered_state["missingAssets"], f"recovered worker activated without a complete cache: {recovered_state['missingAssets']}"
                for cache_name, expected in unrelated_caches.items():
                    assert recovered_state["unrelatedState"][cache_name] == expected, f"recovery modified unrelated cache: {cache_name}"
                update_context.set_offline(True)
                update_page.reload(wait_until="domcontentloaded", timeout=15000)
                update_page.locator("#preview").wait_for(state="visible", timeout=15000)
                assert update_page.evaluate("(scriptUrl) => navigator.serviceWorker.controller?.scriptURL.endsWith(scriptUrl)", recovered_url), "recovered worker does not control the offline page"
                offline_module_check(update_page, required_modules, "recovered_offline_acceptance")
                upgrade_state.update({
                    "complete": True,
                    "unrelated_cache_preserved": True,
                    "unrelated_caches": sorted(unrelated_caches),
                    "origin_scope_verified": True,
                    "interrupted_install_recovered": True,
                    "existing_active_tabs": 2,
                    "new_cache": recovered_cache_name,
                    "old_cache": old_cache_name,
                    "module_count": len(required_modules),
                    "cache_prefix": cache_prefix,
                })
            finally:
                update_context.close()
                script_path.unlink(missing_ok=True)
                broken_path.unlink(missing_ok=True)
                recovered_path.unlink(missing_ok=True)
        check("A112 service-worker upgrade activates only after a complete new cache and removes the old version", pwa_update_without_mixed_modules, page, local_only=True)

        def unrelated_cache_preserved():
            assert upgrade_state.get("complete"), "the two-version service-worker upgrade did not complete"
            assert upgrade_state.get("unrelated_cache_preserved"), upgrade_state
            assert upgrade_state.get("origin_scope_verified"), upgrade_state
            assert upgrade_state.get("interrupted_install_recovered"), upgrade_state
            assert upgrade_state.get("existing_active_tabs", 0) >= 2, upgrade_state
            assert upgrade_state.get("module_count", 0) > 0, upgrade_state
            assert len(upgrade_state.get("unrelated_caches", [])) >= 3, upgrade_state
            assert upgrade_state.get("cache_prefix") == "marathi-design-studio-", upgrade_state
        check("A113 service-worker activation preserves unrelated cache namespaces", unrelated_cache_preserved, page, local_only=True)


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

        check("no uncaught browser console, page or request errors", lambda: assert_no_errors(browser_errors), page, include_in_local_only=True)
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
