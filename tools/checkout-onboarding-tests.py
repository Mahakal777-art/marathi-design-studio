#!/usr/bin/env python3
"""Focused, non-production Playwright coverage for plan selection and UPI checkout."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

from playwright.sync_api import expect, sync_playwright


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8766/studio.html")
OUTPUT_DIR = Path(os.environ.get("PLAYWRIGHT_OUTPUT_DIR", "test-results/checkout-onboarding"))
PENDING_UTR = "QAUTR12345678"
CONFIG_PATH = Path(__file__).resolve().parents[1] / "js" / "order-config.mjs"


def public_order_vpa() -> str:
    """Read the public UPI id from its single source of truth, js/order-config.mjs."""
    source = CONFIG_PATH.read_text(encoding="utf-8")
    match = re.search(r'upiId:\s*"([^"]+)"', source)
    if not match:
        raise SystemExit("js/order-config.mjs has no upiId")
    return match.group(1)


def plan_uri(amount_paise: int, reference: str) -> str:
    vpa = quote(public_order_vpa(), safe="")
    return f"upi://pay?pa={vpa}&am={amount_paise / 100:.2f}&cu=INR&tr={reference}&tn=Marathi%20Design%20Studio"


VPA = public_order_vpa()
PLANS = {
    "pro_monthly": {
        "label": "Pro मासिक",
        "amount": 9900,
        "reference": "MDS-AAAAAAAAAAAAAAAAAAAAAAAA",
        "uri": plan_uri(9900, "MDS-AAAAAAAAAAAAAAAAAAAAAAAA"),
    },
    "pro_yearly": {
        "label": "Pro वार्षिक",
        "amount": 49900,
        "reference": "MDS-BBBBBBBBBBBBBBBBBBBBBBBB",
        "uri": plan_uri(49900, "MDS-BBBBBBBBBBBBBBBBBBBBBBBB"),
    },
}


def safe_failure_screenshot(page, name: str) -> None:
    try:
        page.locator("#offerOwnerTokenPanel").evaluate("el => { el.hidden = true; }")
        page.screenshot(path=str(OUTPUT_DIR / name), full_page=False)
    except Exception:
        pass


def exercise_service_navigation(browser) -> None:
    context = browser.new_context(viewport={"width": 360, "height": 800})
    page = context.new_page()
    context.route("**/api/health", lambda route: route.fulfill(status=200, json={"status": "ok", "payments_enabled": True}))
    stage = "page startup"
    try:
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
        expect(page.locator("#preview")).to_be_visible(timeout=15000)
        page.wait_for_function("document.querySelector('#projectSelect')?.options.length > 0", timeout=15000)
        page.wait_for_function("document.querySelector('#projectSelect')?.options.length > 0", timeout=15000)
        stage = "hero service navigation"
        page.locator('.design-a-actions [data-goto="business"]').click()
        expect(page.locator('.tabs [data-tab="business"]')).to_have_class(re.compile(r"\bactive\b"))
        expect(page.locator("#view-business")).to_be_visible()

        stage = "service discovery cards"
        titles = {"quote": "सुविचार कार्ड", "biodata": "लग्न बायोडाटा", "invite": "आमंत्रण पत्रिका", "business": "बिझनेस बॅनर"}
        for studio in ("quote", "biodata", "invite", "business"):
            page.locator(f'#studioCards [data-goto="{studio}"]').click()
            expect(page.locator(f'.tabs [data-tab="{studio}"]')).to_have_class(re.compile(r"\bactive\b"))
            expect(page.locator(f"#view-{studio}")).to_be_visible()
            expect(page.locator("#activeStudioName")).to_have_text(titles[studio])

        stage = "pricing section navigation"
        page.locator('.design-a-pricing-link[href="#pricing"]').click()
        expect(page.locator("#pricingTitle")).to_be_visible()
        page.screenshot(path=str(OUTPUT_DIR / "pricing-navigation-360.png"), full_page=False)
    except Exception as error:
        safe_failure_screenshot(page, "service-navigation-failure-360.png")
        raise AssertionError(f"{stage}: {type(error).__name__}") from None
    finally:
        context.close()


def exercise_plan(browser, plan_code: str) -> None:
    expected = PLANS[plan_code]
    context = browser.new_context(viewport={"width": 360, "height": 800})
    page = context.new_page()
    payment_requests: list[dict] = []
    utr_submissions: list[bool] = []
    owner_verification_requests: list[bool] = []

    def mock_api(route) -> None:
        request = route.request
        path = urlsplit(request.url).path
        if path == "/api/health":
            route.fulfill(status=200, json={"status": "ok", "payments_enabled": True})
            return
        if path == "/api/offers" and request.method == "POST":
            slug = "a" * 32
            route.fulfill(status=201, json={"slug": slug, "url": request.url.split("/api/")[0] + "/o/" + slug, "state": "published"})
            return
        if path.endswith("/payments") and request.method == "POST" and "/api/offers/" in path:
            body = json.loads(request.post_data or "{}")
            payment_requests.append({"plan_code": body.get("plan_code")})
            route.fulfill(status=201, json={
                "payment_ref": expected["reference"],
                "amount_paise": expected["amount"],
                "currency": "INR",
                "upi_uri": expected["uri"],
                "upi_vpa": VPA,
                "status": "pending",
                "validity_days": 30 if plan_code == "pro_monthly" else 365,
            })
            return
        if path.endswith("/utr") and request.method == "POST":
            body = json.loads(request.post_data or "{}")
            utr_submissions.append(body.get("utr") == PENDING_UTR)
            route.fulfill(status=202, json={"status": "pending"})
            return
        if path.endswith("/qr.svg") and request.method == "GET":
            route.fulfill(status=200, content_type="image/svg+xml", body="<svg xmlns='http://www.w3.org/2000/svg' width='1' height='1'></svg>")
            return
        if path.startswith("/api/admin/payments"):
            owner_verification_requests.append(True)
            route.fulfill(status=403, json={"error": "Owner authorization required."})
            return
        route.continue_()

    context.route("**/api/**", mock_api)
    stage = "page startup"
    try:
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=15000)
        expect(page.locator("#preview")).to_be_visible(timeout=15000)

        stage = "pricing CTA availability"
        assert page.locator("#pricing").count() == 1, "pricing section is missing"
        page.locator("#pricing").scroll_into_view_if_needed()
        cta = page.locator(f'#pricing [data-plan-cta="{plan_code}"]')
        expect(cta).to_be_visible()
        cta.click()
        panel = page.locator("#checkoutOnboarding")
        stage = "onboarding panel visibility"
        expect(panel).to_be_visible()
        stage = "selected plan label in onboarding"
        expect(panel).to_contain_text(expected["label"])
        stage = "onboarding continue action enabled"
        expect(page.locator("#btnContinueCheckout")).to_be_enabled()
        stage = "document width at 360px"
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1"), "mobile page overflows after opening onboarding"
        stage = "onboarding panel width at 360px"
        assert panel.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "onboarding panel overflows at 360px"
        stage = "selected plan stored for onboarding session"
        assert page.evaluate("sessionStorage.getItem('mds_pending_checkout_plan')") == plan_code, "selected plan was not saved for the current onboarding session"
        page.screenshot(path=str(OUTPUT_DIR / f"{plan_code}-onboarding-360.png"), full_page=False)

        stage = "selected plan survives reload"
        page.reload(wait_until="domcontentloaded", timeout=15000)
        page.wait_for_function("document.querySelector('#projectSelect')?.options.length > 0", timeout=15000)
        expect(page.locator("#checkoutOnboarding")).to_be_visible(timeout=15000)
        expect(page.locator("#checkoutOnboarding")).to_contain_text(expected["label"])

        stage = "continue onboarding to offer publication"
        page.locator("#btnContinueCheckout").click()
        expect(page.locator('.tabs [data-tab="business"]')).to_have_class(re.compile(r"\bactive\b"))
        expect(page.locator("#offerPublishPanel")).to_be_visible()

        stage = "payment intent resumes after publication"
        page.locator("#btnCreateOffer").click()
        expect(page.locator("#paymentResult")).to_be_visible(timeout=15000)
        assert payment_requests == [{"plan_code": plan_code}], "the selected plan was not resumed after publication"
        stage = "server generated UPI URI and configured VPA"
        expect(page.locator("#upiPayLink")).to_have_attribute("href", expected["uri"])
        expect(page.locator("#paymentVpa")).to_have_text(VPA)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1"), "mobile checkout overflows at 360px"

        stage = "UTR remains pending for owner verification"
        page.locator("#paymentUtr").fill(PENDING_UTR)
        page.locator("#btnSubmitUtr").click()
        expect(page.locator("#paymentStatus")).to_contain_text("बँक खात्यातील रक्कम तपासल्यानंतरच पेमेंट मंजूर होईल.")
        assert utr_submissions == [True], "synthetic UTR was not submitted to the pending-only response"
        assert owner_verification_requests == [], "customer flow must not invoke owner verification"
    except Exception as error:
        safe_failure_screenshot(page, f"{plan_code}-failure-360.png")
        raise AssertionError(f"{stage}: {type(error).__name__}") from None
    finally:
        context.close()


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    checks = ["service navigation and pricing link", "pro_monthly onboarding, publication resume, server UPI URI and pending UTR", "pro_yearly onboarding, publication resume, server UPI URI and pending UTR"]
    results = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                exercise_service_navigation(browser)
                results.append({"name": checks[0], "status": "PASS"})
                print("PASS " + checks[0], flush=True)
                for plan_code in PLANS:
                    exercise_plan(browser, plan_code)
                    results.append({"name": checks[1 if plan_code == "pro_monthly" else 2], "status": "PASS"})
                    print("PASS " + checks[1 if plan_code == "pro_monthly" else 2], flush=True)
            finally:
                browser.close()
        report = {"base_url": BASE_URL, "real_payment": False, "results": results, "passed": len(results), "failed": 0}
        (OUTPUT_DIR / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("PLAYWRIGHT RESULT: 3 PASS, 0 FAIL", flush=True)
        return 0
    except Exception as error:
        failure_name = checks[min(len(results), len(checks) - 1)]
        results.append({"name": failure_name, "status": "FAIL", "error_type": type(error).__name__, "failed_stage": str(error)})
        report = {"base_url": BASE_URL, "real_payment": False, "results": results, "passed": sum(item["status"] == "PASS" for item in results), "failed": 1}
        (OUTPUT_DIR / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("FAIL " + failure_name + " — " + str(error), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
