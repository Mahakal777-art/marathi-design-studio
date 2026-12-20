#!/usr/bin/env python3
"""Decode the generated UPI checkout QR and verify its payload fields.

Uses fake env values only. The QR SVG comes from the Worker generator, is
rendered in Chromium, and is decoded with zxing-cpp.
"""
from __future__ import annotations

import base64
import io
import json
import subprocess
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FAKE_VPA = "merchant" + "@" + "example"
FAKE_PAYEE = "QA Merchant"
FAKE_REF = "MDS-0123456789ABCDEF01234567"


def generate_uri_and_svg() -> tuple[str, str]:
    script = r"""
import { createUpiPaymentUri, createOfferQrSvg } from "./worker/src/index.mjs";
const uri = createUpiPaymentUri(process.argv[1], process.argv[2], 9907, process.argv[3], "Pro monthly");
process.stdout.write(JSON.stringify({ uri, svg: createOfferQrSvg(uri) }));
"""
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script, FAKE_VPA, FAKE_PAYEE, FAKE_REF],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    return data["uri"], data["svg"]


def main() -> int:
    if find_spec("zxingcpp") is None:
        raise SystemExit("BLOCKED: zxing-cpp Python package is not installed")
    from playwright.sync_api import sync_playwright
    import zxingcpp

    uri, svg = generate_uri_and_svg()
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 520, "height": 520})
            page.set_content(
                "<!doctype html><style>html,body{margin:0;background:#fff}</style>"
                f"<img src='data:image/svg+xml;base64,{encoded}' width='500' height='500'>"
            )
            page.wait_for_timeout(200)
            png = page.screenshot(type="png")
        finally:
            browser.close()
    image = Image.open(io.BytesIO(png)).convert("RGB")
    found = zxingcpp.read_barcodes(image)
    if not found:
        raise AssertionError("QR did not decode")
    decoded = found[0].text
    if decoded != uri:
        raise AssertionError(f"decoded QR mismatch: {decoded!r} != {uri!r}")
    params = parse_qs(urlparse(decoded).query)
    expected = {
        "pa": [FAKE_VPA],
        "pn": [FAKE_PAYEE],
        "am": ["99.07"],
        "cu": ["INR"],
        "tr": [FAKE_REF],
    }
    for key, value in expected.items():
        if params.get(key) != value:
            raise AssertionError(f"QR field {key}: {params.get(key)!r} != {value!r}")
    if "+" in decoded:
        raise AssertionError("UPI URI must encode spaces as %20, not plus")
    print("PASS: decoded checkout QR payload fields match fake env values")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
