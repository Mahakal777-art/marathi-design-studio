#!/usr/bin/env python3
"""Targeted local Playwright reproduction for A083 project reload recovery."""
from __future__ import annotations

import json
import os
import struct
import sys
import threading
import time
import zlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


PORT = int(os.environ.get("A083_PORT", "8785"))
BASE_URL = os.environ.get("BASE_URL", f"http://127.0.0.1:{PORT}/")
OUTPUT_DIR = Path(os.environ.get("PLAYWRIGHT_OUTPUT_DIR", "test-results/a083-font-delay-baseline"))
FONT_DELAY_SECONDS = float(os.environ.get("A083_FONT_DELAY_SECONDS", "18"))
VIEWPORT_WIDTH = int(os.environ.get("A083_VIEWPORT_WIDTH", "1280"))
REQUEST_LOG: list[str] = []
FONT_DELAY_LOCK = threading.Lock()
DELAYED_FONT: str | None = None


def test_png(width: int = 96, height: int = 96) -> bytes:
    signature = bytes.fromhex("89504e470d0a1a0a")

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)

    rows = b"".join(bytes([0]) + bytes((40, 120, 200, 255)) * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return signature + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def browser_state(page, project_id: str | None = None) -> dict:
    return page.evaluate("""async (projectId) => {
      const select = document.querySelector('#projectSelect');
      const status = document.querySelector('#saveStatus');
      const dbInfo = await Promise.race([
        (async () => {
          const db = await new Promise((resolve) => {
            const request = indexedDB.open('marathi-design-studio');
            request.onsuccess = () => resolve(request.result);
            request.onerror = () => resolve(null);
            request.onblocked = () => resolve(null);
          });
          if (!db) return { opened: false, stores: [] };
          const stores = [...db.objectStoreNames];
          if (!stores.includes('projects')) { db.close(); return { opened: true, stores, projectExists: false }; }
          const tx = db.transaction(['projects','assets','meta'], 'readonly');
          const projectRequest = tx.objectStore('projects').get(projectId || select?.value || '');
          const record = await new Promise((resolve) => { projectRequest.onsuccess = () => resolve(projectRequest.result || null); projectRequest.onerror = () => resolve(null); });
          const assetId = record?.content?.assetIds?.p || null;
          const assetRequest = assetId ? tx.objectStore('assets').get(assetId) : null;
          const asset = assetRequest ? await new Promise((resolve) => { assetRequest.onsuccess = () => resolve(assetRequest.result || null); assetRequest.onerror = () => resolve(null); }) : null;
          const metaRequest = tx.objectStore('meta').get('last-active-project');
          const lastActive = await new Promise((resolve) => { metaRequest.onsuccess = () => resolve(metaRequest.result?.value || null); metaRequest.onerror = () => resolve(null); });
          db.close();
          return { opened: true, stores, projectExists: !!record, projectId: record?.id || null, studioId: record?.studioId || null, photoAssetId: assetId, hasPhotoAsset: !!asset, lastActiveProjectId: lastActive };
        })(),
        new Promise(resolve => setTimeout(() => resolve({ opened: 'timeout' }), 2500))
      ]);
      let databases = [];
      try { databases = await indexedDB.databases?.() || []; } catch {}
      return {
        optionCount: select?.options.length ?? -1,
        selectedValue: select?.value || '',
        selectedIdPresent: [...(select?.options || [])].some(option => option.value === projectId),
        photoLabel: document.querySelector('#pPhotoLbl')?.textContent || '',
        photoRemoveVisible: !!document.querySelector('#pPhotoRemove') && getComputedStyle(document.querySelector('#pPhotoRemove')).display !== 'none',
        saveStatus: status?.textContent || '',
        saveStatusClass: status?.className || '',
        databaseNames: databases.map(item => item.name),
        database: dbInfo
      };
    }""", project_id)


class LocalHandler(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        global DELAYED_FONT
        REQUEST_LOG.append(self.path.split("?", 1)[0])
        delay_font = False
        if self.path.lower().endswith(".woff2"):
            with FONT_DELAY_LOCK:
                if DELAYED_FONT is None:
                    DELAYED_FONT = self.path.split("?", 1)[0]
                    delay_font = True
        if delay_font:
            time.sleep(FONT_DELAY_SECONDS)
        if self.path == "/api/health":
            body = json.dumps({"status": "ok", "payments_enabled": False}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, _format: str, *_args) -> None:
        return


class LocalServer(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    server = LocalServer(("127.0.0.1", PORT), LocalHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    errors: dict[str, list[str]] = {"page": [], "console": [], "requests": []}
    state: dict = {}
    pre_reload_state: dict = {}
    stage = "browser startup"
    result = {"base_url": BASE_URL, "real_payment": False, "synthetic_image": True, "status": "FAIL", "delayed_font": None, "font_delay_seconds": FONT_DELAY_SECONDS, "viewport_width": VIEWPORT_WIDTH}

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": VIEWPORT_WIDTH, "height": 800 if VIEWPORT_WIDTH <= 700 else 900})
        page = context.new_page()
        context.tracing.start(screenshots=True, snapshots=True, sources=False)
        page.on("pageerror", lambda error: errors["page"].append(type(error).__name__))
        page.on("console", lambda message: errors["console"].append(message.text[:240]) if message.type == "error" else None)
        page.on("requestfailed", lambda request: errors["requests"].append(f"{request.method} {request.url.split('?')[0]}"))
        try:
            stage = "fresh page project-list bootstrap"
            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_function("document.querySelector('#projectSelect')?.options.length > 0", timeout=15000)
            expect(page.locator("#projectSelect")).not_to_have_value("")
            expect(page.locator("#preview")).to_be_visible()
            page.locator("#advancedOptions").evaluate("(details) => { details.open = true; }")

            stage = "create editable quote project"
            previous_id = page.locator("#projectSelect").input_value()
            previous_count = page.locator("#projectSelect option").count()
            page.locator("#btnNewProject").click()
            expect(page.locator("#projectSelect option")).to_have_count(previous_count + 1, timeout=15000)
            expect(page.locator("#projectSelect")).not_to_have_value(previous_id, timeout=15000)
            project_id = page.locator("#projectSelect").input_value()

            stage = "upload and persist synthetic photo"
            page.locator("#pPhoto").set_input_files({"name": "a083-reload.png", "mimeType": "image/png", "buffer": test_png()})
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=15000)
            page.wait_for_function("""async (id) => {
              const request = indexedDB.open('marathi-design-studio');
              const db = await new Promise((resolve, reject) => { request.onsuccess=()=>resolve(request.result); request.onerror=()=>reject(request.error); });
              const tx = db.transaction(['projects','assets','meta'], 'readonly');
              const project = await new Promise((resolve,reject)=>{const r=tx.objectStore('projects').get(id);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});
              if (!project?.content?.assetIds?.p) { db.close(); return false; }
              const asset = await new Promise((resolve,reject)=>{const r=tx.objectStore('assets').get(project.content.assetIds.p);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});
              const last = await new Promise((resolve,reject)=>{const r=tx.objectStore('meta').get('last-active-project');r.onsuccess=()=>resolve(r.result?.value);r.onerror=()=>reject(r.error)});
              db.close(); return !!asset && last === id;
            }""", arg=project_id, timeout=20000)
            pre_reload_state = browser_state(page, project_id)

            stage = "full reload restores selected project and photo"
            page.reload(wait_until="domcontentloaded", timeout=15000)
            page.wait_for_function("""(id) => [...(document.querySelector('#projectSelect')?.options || [])].some(option => option.value === id)""", arg=project_id, timeout=15000)
            expect(page.locator("#projectSelect")).to_have_value(project_id, timeout=15000)
            expect(page.locator("#pPhotoLbl")).to_contain_text("सेव्ह", timeout=10000)
            expect(page.locator("#pPhotoRemove")).to_be_visible()
            state = browser_state(page, project_id)
            result.update({"status": "PASS", "project_id": project_id, "pre_reload_state": pre_reload_state, "final_state": state, "delayed_font": DELAYED_FONT})
        except Exception as error:
            try:
                state = browser_state(page, locals().get("project_id"))
            except Exception:
                state = {"unavailable": True}
            result.update({
                "status": "FAIL",
                "failed_stage": stage,
                "error_type": type(error).__name__,
                "error_detail": str(error)[:300],
                "browser_state": state,
                "pre_reload_state": pre_reload_state,
                "browser_errors": errors,
                "local_server": {"thread_alive": server_thread.is_alive(), "recent_requests": REQUEST_LOG[-30:]},
                "delayed_font": DELAYED_FONT,
            })
            try:
                page.screenshot(path=str(OUTPUT_DIR / "a083-failure.png"), full_page=False)
            except Exception:
                pass
        finally:
            context.tracing.stop(path=str(OUTPUT_DIR / "a083-trace.zip"))
            context.close()
            browser.close()
            server.shutdown()

    (OUTPUT_DIR / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
