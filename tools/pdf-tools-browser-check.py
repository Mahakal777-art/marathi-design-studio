#!/usr/bin/env python3
"""Browser E2E checks for PDF merge, photo conversion and document printing."""
from __future__ import annotations

import os
import re
import struct
import zlib
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765/").rstrip("/")


def minimal_pdf() -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << >> /Contents 4 0 R >>",
        b"<< /Length 0 >>\nstream\n\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output)


def solid_png(width: int = 80, height: int = 60) -> bytes:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    signature = bytes.fromhex("89504e470d0a1a0a")
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    row = b"\x00" + bytes((40, 110, 210)) * width
    return signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(row * height)) + chunk(b"IEND", b"")


def pdf_page_count(data: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", data))


def main() -> int:
    errors: list[str] = []
    external_requests: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 390, "height": 844}, accept_downloads=True)
        page.add_init_script("window.__printCalls = 0; window.print = () => { window.__printCalls += 1; };")
        page.on("request", lambda request: external_requests.append(request.url) if not request.url.startswith(BASE_URL) else None)
        page.on("pageerror", lambda error: errors.append(str(error)))
        response = page.goto(BASE_URL + "/pdf-tools", wait_until="networkidle")
        assert response and response.status == 200, "PDF tools page did not return HTTP 200"
        expect(page.locator("h1")).to_contain_text("PDF")
        assert page.locator("#pdfFiles").count() == 1

        pdf_bytes = minimal_pdf()
        page.locator("#pdfFiles").set_input_files([
            {"name": "first.pdf", "mimeType": "application/pdf", "buffer": pdf_bytes},
            {"name": "second.pdf", "mimeType": "application/pdf", "buffer": pdf_bytes},
        ])
        expect(page.locator("#mergePdf")).to_be_enabled()
        with page.expect_download(timeout=20000) as download_info:
            page.locator("#mergePdf").click()
        merged_bytes = Path(download_info.value.path()).read_bytes()
        assert merged_bytes.startswith(b"%PDF-"), "PDF merge output is not a PDF"
        assert pdf_page_count(merged_bytes) == 2, "PDF merge should preserve pages from both inputs"
        expect(page.locator("#mergeStatus")).to_contain_text("2 PDF")

        page.locator("[data-tool-tab='photos']").click()
        page.locator("#photoFiles").set_input_files([
            {"name": "photo-one.png", "mimeType": "image/png", "buffer": solid_png()},
            {"name": "photo-two.png", "mimeType": "image/png", "buffer": solid_png(60, 90)},
        ])
        expect(page.locator("#makePhotoPdf")).to_be_enabled()
        with page.expect_download(timeout=20000) as photo_download_info:
            page.locator("#makePhotoPdf").click()
        photo_bytes = Path(photo_download_info.value.path()).read_bytes()
        assert photo_bytes.startswith(b"%PDF-"), "Photo conversion output is not a PDF"
        assert pdf_page_count(photo_bytes) == 2, "Each selected photo should create one PDF page"
        expect(page.locator("#photoStatus")).to_contain_text("2 फोटो")

        page.locator("[data-tool-tab='print']").click()
        page.locator("#documentTitle").fill("दुकान अर्ज")
        page.locator("#documentBody").fill("पहिली ओळ\nदुसरी ओळ")
        expect(page.locator("#printPreviewTitle")).to_have_text("दुकान अर्ज")
        expect(page.locator("#printPreviewBody")).to_contain_text("पहिली ओळ")
        page.locator("#printPaper").select_option("Letter")
        page.locator("#printOrientation").select_option("landscape")
        page.locator("#printDocument").click()
        assert page.evaluate("window.__printCalls") == 1, "Document print should call the browser print dialog"
        assert "Letter landscape" in (page.locator("#pagePrintStyle").text_content() or "")
        long_document = "\\n".join("Document line " + str(index).zfill(3) + " — मराठी कागदपत्र प्रिंट तपासणी." for index in range(700))
        page.locator("#documentBody").fill(long_document)
        page.emulate_media(media="print")
        printed_pdf = page.pdf(prefer_css_page_size=True, print_background=True)
        printed_pages = pdf_page_count(printed_pdf)
        assert printed_pages >= 2, "Long document must flow onto multiple printed PDF pages"
        print_layout = page.locator("#printSheet").evaluate("(node) => ({display:getComputedStyle(node).display,position:getComputedStyle(node).position,width:getComputedStyle(node).width,form:getComputedStyle(document.querySelector('.pdf-print-form')).display,header:getComputedStyle(document.querySelector('.pdf-topbar')).display})")
        assert print_layout["display"] == "block", "Print sheet must be visible"
        assert print_layout["position"] == "static", "Print sheet must remain in normal flow for multi-page output"
        assert print_layout["form"] == "none" and print_layout["header"] == "none", "Print-only view must hide controls and navigation"
        page.emulate_media(media="screen")

        assert not errors, "Browser console errors: " + "; ".join(errors)
        assert not external_requests, "PDF tool made cross-origin requests: " + ", ".join(external_requests)
        browser.close()
    print("PASS: PDF merge, two photo pages, document preview/print and same-origin-only network checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())