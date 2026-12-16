#!/usr/bin/env python3
"""Capture full-resolution business poster PNGs for all six templates and text variants.

Run with a static server on BASE_URL (default http://127.0.0.1:8765).
"""
import base64
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8765")
OUT = Path("test-results/poster-screenshots")
OUT.mkdir(parents=True, exist_ok=True)

TEMPLATES = ["retail-premium", "retail-local", "food-premium", "food-local", "salon-premium", "salon-local"]

SHORT = {
    "bizName": "श्री गणेश स्टोअर्स",
    "bizHead": "आजची खास ऑफर",
    "bizDesc": "उत्तम गुणवत्ता · योग्य दर · घरपोच सेवा",
    "bizBadge": "२०% सूट",
    "bizPrice": "₹१९९ पासून",
    "bizValid": "३१ डिसेंबरपर्यंत",
    "bizPhone": "९८७६५ ४३२१०",
    "bizOwner": "रमेश पाटील",
    "bizAddress": "पंचवटी, नाशिक",
}

LONG = {
    "bizName": "श्री गणेश किराणा स्टोअर्स आणि सुपरमार्केट नाशिक पंचवटी महाराष्ट्र",
    "bizHead": "संपूर्ण कुटुंबासाठी विश्वासार्ह खरेदी आणि आकर्षक बचत",
    "bizDesc": "ताजा किराणा, भाजीपाला, धान्य, मसाले, घरगुती वस्तू आणि घरपोच सेवा उपलब्ध. प्रत्येक खरेदीत योग्य दर आणि उत्तम गुणवत्ता.",
    "bizBadge": "सर्व वस्तूंवर विशेष सूट",
    "bizPrice": "₹१९९ पासून सुरु",
    "bizValid": "३१ डिसेंबर २०२६ पर्यंत मर्यादित",
    "bizPhone": "९८७६५ ४३२१०",
    "bizOwner": "रमेश पाटील",
    "bizAddress": "पंचवटी, नाशिक",
}

FIELDS = ["bizName", "bizHead", "bizDesc", "bizBadge", "bizPrice", "bizValid", "bizPhone", "bizOwner", "bizAddress"]


def fill(page, values):
    for field in FIELDS:
        page.locator(f"#{field}").fill(values.get(field, ""))
    page.wait_for_timeout(250)


def save(page, name):
    wait_for_devanagari_fonts(page)
    data = page.locator("#preview").evaluate("canvas => canvas.toDataURL('image/png').split(',')[1]")
    path = OUT / name
    path.write_bytes(base64.b64decode(data))
    print("saved", path)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 430, "height": 950})
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=20000)
        page.locator("#preview").wait_for(state="visible", timeout=20000)
        page.wait_for_function("() => document.querySelector('#projectSelect')?.value", timeout=20000)
        page.wait_for_timeout(400)
        page.locator('.tabs [data-tab="business"]').click()
        page.locator("#businessPosterTemplates").wait_for(state="visible", timeout=20000)
        for template in TEMPLATES:
            page.locator(f'#businessPosterTemplates [data-poster-template="{template}"]').click()
            page.wait_for_timeout(200)
            fill(page, SHORT)
            save(page, f"{template}-short.png")
            fill(page, LONG)
            save(page, f"{template}-long.png")
            fill(page, {"bizName": "श्री गणेश स्टोअर्स"})
            save(page, f"{template}-empty-optional.png")
        # Photo and logo present on the default template.
        page.locator('#businessPosterTemplates [data-poster-template="retail-premium"]').click()
        fill(page, SHORT)
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        )
        tmp = OUT / "_one.png"
        tmp.write_bytes(png)
        page.locator("#bizPhoto").set_input_files(str(tmp))
        page.locator("#logoPhoto").set_input_files(str(tmp))
        page.wait_for_timeout(900)
        save(page, "retail-premium-photo-logo.png")
        tmp.unlink()
        browser.close()


if __name__ == "__main__":
    sys.exit(main())
