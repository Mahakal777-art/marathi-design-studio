import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import worker, {
  createOfferQrSvg,
  createUpiPaymentUri,
  assetCspNonceFor
} from "../worker/src/index.mjs";
import { ADSENSE_CLIENT, ADSENSE_PRODUCTION_HOST, isAdsenseProductionHost, onRequest as middlewareOnRequest } from "../functions/_middleware.js";

const ROOT = new URL("../", import.meta.url);
const read = (path) => readFileSync(new URL(path, ROOT), "utf8");
const indexHtml = read("index.html");
const ownerHtml = read("owner.html");
const ownerJs = read("js/owner.mjs");
const appJs = read("js/app.mjs");
const workerSource = read("worker/src/index.mjs");
const adsTxt = read("ads.txt");
const robotsTxt = read("robots.txt");
const PUBLIC_PUBLISHER = "ca-pub-4183895966428727";
const PUBLISHER_NUMBER = "pub-4183895966428727";

test("AdSense publisher ID is correct and the old ID is absent everywhere", () => {
  assert.equal(ADSENSE_CLIENT, PUBLIC_PUBLISHER);
  const sources = [indexHtml, ownerHtml, ownerJs, appJs, workerSource, adsTxt, read("functions/_middleware.js"), read("sw.js"), read("css/premium.css")];
  const oldPublisher = "633648706920" + "5388";
  for (const source of sources) assert.ok(!source.includes(oldPublisher), "old publisher ID must not remain");
  assert.equal(ADSENSE_PRODUCTION_HOST, "marathi-design-studio-full.pages.dev");
  assert.equal(isAdsenseProductionHost(ADSENSE_PRODUCTION_HOST, "https:"), true);
  assert.equal(isAdsenseProductionHost(ADSENSE_PRODUCTION_HOST, "http:"), false);
  assert.equal((indexHtml.match(/adsbygoogle\.js\?client=/g) || []).length, 0, "shared HTML must not load AdSense on preview hosts");
  assert.ok(!indexHtml.includes("google-adsense-account"), "verification tag must be injected by the production host middleware");
  assert.ok(!ownerHtml.includes("adsbygoogle"), "owner.html must not load AdSense");
  assert.ok(!ownerJs.includes("adsbygoogle"), "owner console JS must not load AdSense");
});

test("ads.txt contains the correct publisher line and only text", () => {
  assert.equal(adsTxt.trim(), `google.com, ${PUBLISHER_NUMBER}, DIRECT, f08c47fec0942fa0`);
  assert.ok(!adsTxt.includes("633648706920" + "5388"));
  assert.equal(adsTxt.trim().split(/\r?\n/).length, 1);
});

test("robots.txt allows public crawling and excludes private owner/API routes", () => {
  const rules = robotsTxt.split(/\r?\n/).map((line) => line.trim().toLowerCase()).filter(Boolean);
  assert.ok(rules.includes("user-agent: *"));
  assert.ok(rules.includes("allow: /"));
  assert.ok(rules.includes("disallow: /owner"));
  assert.ok(rules.includes("disallow: /api/"));
  assert.ok(!rules.includes("disallow: /"));
});

test("middleware CSP nonce matches every script tag and differs per response", async () => {
  const make = async (path) => middlewareOnRequest({
    request: new Request("https://" + ADSENSE_PRODUCTION_HOST + path),
    next: async () => new Response(indexHtml, { headers: { "content-type": "text/html; charset=utf-8" } })
  });
  const first = await make("/");
  const second = await make("/index.html");
  const csp1 = first.headers.get("content-security-policy");
  const csp2 = second.headers.get("content-security-policy");
  const nonce1 = csp1.match(/'nonce-([a-f0-9]{32})'/)?.[1];
  const nonce2 = csp2.match(/'nonce-([a-f0-9]{32})'/)?.[1];
  assert.ok(nonce1 && nonce2, "each response needs a 128-bit hex nonce");
  assert.notEqual(nonce1, nonce2, "nonce must be new for every response");
  let firstHtml = "";
  for (const [csp, response] of [[csp1, first], [csp2, second]]) {
    const expectedNonce = response === first ? nonce1 : nonce2;
    assert.ok(csp.includes("default-src 'self'"));
    assert.ok(csp.includes("script-src 'self' 'nonce-" + expectedNonce + "' 'strict-dynamic'"));
    assert.ok(csp.includes("object-src 'none'"));
    assert.ok(csp.includes("frame-ancestors 'none'"));
    assert.ok(csp.includes("connect-src 'self' blob:"));
    assert.ok(csp.includes("https://pagead2.googlesyndication.com"));
    assert.ok(csp.includes("frame-src https://googleads.g.doubleclick.net"));
    assert.ok(!csp.includes("'unsafe-eval'"), "must not weaken script-src with unsafe-eval");
    assert.equal(response.headers.get("cache-control"), "no-store");
    const html = await response.text();
    if (response === first) firstHtml = html;
    const scriptTags = html.match(/<script\b[^>]*>/gi) || [];
    assert.ok(scriptTags.length >= 3, "loader plus local scripts must be present");
    for (const tag of scriptTags) assert.ok(tag.includes(`nonce="${expectedNonce}"`), `missing nonce on ${tag}`);
  }
  assert.ok(rootHasLoaderNonce(firstHtml, nonce1));
  assert.equal((firstHtml.match(/google-adsense-account/g) || []).length, 1);
  assert.ok(firstHtml.includes('<meta name="google-adsense-account" content="' + PUBLIC_PUBLISHER + '">'));
});


test("preview homepage has no AdSense script or verification meta and uses strict CSP", async () => {
  const response = await middlewareOnRequest({
    request: new Request("https://feature-adsense-payments-fro.marathi-design-studio-preview.pages.dev/"),
    next: async () => new Response(indexHtml, { headers: { "content-type": "text/html; charset=utf-8" } })
  });
  const csp = response.headers.get("content-security-policy");
  assert.ok(csp && !csp.includes("googlesyndication"));
  assert.ok(!csp.includes("strict-dynamic"));
  const html = await response.text();
  assert.ok(!html.includes("adsbygoogle.js"));
  assert.ok(!html.includes("google-adsense-account"));
});

function rootHasLoaderNonce(html, nonce) {
  const m = html.match(/<script[^>]*adsbygoogle\.js[^>]*>/i);
  return !!m && m[0].includes(`nonce="${nonce}"`);
}

test("owner.html receives strict nonce CSP without AdSense", async () => {
  const response = await middlewareOnRequest({
    request: new Request("https://studio.test/owner.html"),
    next: async () => new Response(ownerHtml, { headers: { "content-type": "text/html; charset=utf-8" } })
  });
  const csp = response.headers.get("content-security-policy");
  const nonce = csp.match(/'nonce-([a-f0-9]{32})'/)?.[1];
  assert.ok(nonce);
  assert.ok(!csp.includes("strict-dynamic"));
  assert.ok(!csp.includes("googlesyndication"));
  const html = await response.text();
  assert.ok(!html.includes("adsbygoogle"));
  assert.ok(html.includes(`<script nonce="${nonce}" type="module" src="/js/owner.mjs"></script>`));
});

test("worker-owned routes pass through middleware untouched", async () => {
  for (const path of ["/owner", "/api/health", "/o/" + "a".repeat(32)]) {
    const marker = new Response("<html><script>inline()</script></html>", { headers: { "content-type": "text/html", "content-security-policy": "default-src 'none'" } });
    const response = await middlewareOnRequest({ request: new Request("https://studio.test" + path), next: async () => marker });
    assert.equal(response.headers.get("content-security-policy"), "default-src 'none'");
    assert.equal(await response.text(), "<html><script>inline()</script></html>");
  }
});

test("worker static root and index get public nonce CSP; ads.txt gets text/plain", async () => {
  const assets = {
    fetch: async (request) => {
      const path = new URL(request.url).pathname;
      if (path === "/index.html") return new Response(indexHtml, { headers: { "content-type": "text/html; charset=utf-8" } });
      if (path === "/owner.html") return new Response(ownerHtml, { headers: { "content-type": "text/html; charset=utf-8" } });
      if (path === "/ads.txt") return new Response(adsTxt, { headers: { "content-type": "text/plain" } });
      return new Response("missing", { status: 404 });
    }
  };
  const env = { ASSETS: assets, DB: {}, ANALYTICS_QUEUE: {} };
  assert.equal(assetCspNonceFor("/", ADSENSE_PRODUCTION_HOST), "public");
  assert.equal(assetCspNonceFor("/index.html", ADSENSE_PRODUCTION_HOST), "public");
  assert.equal(assetCspNonceFor("/", "preview.pages.dev"), "strict");
  assert.equal(assetCspNonceFor("/", ADSENSE_PRODUCTION_HOST, "http:"), "strict");
  assert.equal(assetCspNonceFor("/owner.html", ADSENSE_PRODUCTION_HOST), "strict");
  for (const path of ["/", "/index.html"]) {
    const response = await worker.fetch(new Request("https://" + ADSENSE_PRODUCTION_HOST + path), env);
    assert.equal(response.status, 200);
    const csp = response.headers.get("content-security-policy");
    const nonce = csp.match(/'nonce-([a-f0-9]{32})'/)?.[1];
    assert.ok(nonce, `${path} needs nonce CSP`);
    assert.ok(csp.includes("'strict-dynamic'"), `${path} must use public CSP`);
    assert.ok(csp.includes("https://pagead2.googlesyndication.com"));
    const html = await response.text();
    for (const tag of html.match(/<script\b[^>]*>/gi) || []) assert.ok(tag.includes(`nonce="${nonce}"`), `missing nonce on ${tag}`);
    assert.ok(rootHasLoaderNonce(html, nonce));
    assert.equal((html.match(/google-adsense-account/g) || []).length, 1);
  }
  const preview = await worker.fetch(new Request("https://preview.pages.dev/"), env);
  const previewCsp = preview.headers.get("content-security-policy");
  assert.ok(!previewCsp.includes("googlesyndication"));
  assert.ok(!previewCsp.includes("strict-dynamic"));
  const previewHtml = await preview.text();
  assert.ok(!previewHtml.includes("adsbygoogle.js"));
  assert.ok(!previewHtml.includes("google-adsense-account"));
  const owner = await worker.fetch(new Request("https://studio.test/owner.html"), env);
  const ownerCsp = owner.headers.get("content-security-policy");
  assert.ok(ownerCsp.includes("script-src 'self' 'nonce-"));
  assert.ok(!ownerCsp.includes("googlesyndication"));
  const ads = await worker.fetch(new Request("https://studio.test/ads.txt"), env);
  assert.equal(ads.status, 200);
  assert.match(ads.headers.get("content-type"), /^text\/plain/);
  assert.equal(await ads.text(), adsTxt);
});

test("pricing UI has unique IDs, correct plans, CTAs and manual-verification notice", () => {
  const ids = [...indexHtml.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]);
  const duplicates = ids.filter((id, index) => ids.indexOf(id) !== index);
  assert.deepEqual(duplicates, [], "duplicate DOM ids in index.html");
  for (const id of ["pricing", "pricingPaymentStatus", "pricingStatusCard", "paymentPlanLabel", "paymentAmount", "paymentDuration", "paymentReferenceValue", "paymentStateBadge", "paymentEntitlementStatus", "btnRefreshPaymentStatus", "ad-landing-reserved", "premium-features"]) {
    assert.ok(ids.includes(id), `missing id ${id}`);
  }
  assert.equal((indexHtml.match(/data-plan-cta="pro_monthly"/g) || []).length, 1);
  assert.equal((indexHtml.match(/data-plan-cta="pro_yearly"/g) || []).length, 1);
  assert.ok(indexHtml.includes("₹९९"));
  assert.ok(indexHtml.includes("₹४९९"));
  assert.ok(indexHtml.includes("३० दिवस"));
  assert.ok(indexHtml.includes("३६५ दिवस"));
  assert.ok(indexHtml.includes("UPI payment is manually verified by the owner. Pro access begins only after successful verification."));
  assert.ok(appJs.includes("[data-plan-cta]"));
  assert.ok(appJs.includes("/billing"));
  assert.ok(appJs.includes("Idempotency-Key"));
  assert.ok(read("css/premium.css").includes(".mds-pricing-grid"));
});

function createD1() {
  const db = new DatabaseSync(":memory:");
  db.exec("PRAGMA foreign_keys=ON;");
  const migrations = readdirSync(new URL("worker/migrations/", ROOT)).filter((name) => name.endsWith(".sql")).sort();
  assert.deepEqual(migrations, ["0001_model3.sql", "0002_payment_event_idempotency.sql", "0003_admin_sessions.sql", "0004_idempotency_request_fingerprint.sql", "0005_offer_event_daily_metrics_atomic.sql"]);
  for (const name of migrations) db.exec(read("worker/migrations/" + name));
  const clean = (value) => value === undefined ? null : (typeof value === "boolean" ? (value ? 1 : 0) : value);
  const prepare = (sql) => ({
    sql,
    bind(...values) {
      const params = values.map(clean);
      return {
        sql,
        values: params,
        first: async () => { const row = db.prepare(sql).get(...params); return row ?? null; },
        all: async () => ({ results: db.prepare(sql).all(...params) }),
        run: async () => { const info = db.prepare(sql).run(...params); return { meta: { changes: Number(info.changes) } }; }
      };
    }
  });
  const batch = async (statements) => {
    db.exec("BEGIN IMMEDIATE;");
    try {
      const results = statements.map((statement) => {
        const info = db.prepare(statement.sql).run(...statement.values);
        return { meta: { changes: Number(info.changes) } };
      });
      db.exec("COMMIT;");
      return results;
    } catch (error) {
      db.exec("ROLLBACK;");
      throw error;
    }
  };
  return { db, adapter: { prepare, batch } };
}

test("full local D1 payment lifecycle: plans, UPI, QR, idempotency, UTR, owner verification, entitlement, reversal, expiry and 3/20 offer limits", async () => {
  const { db, adapter } = createD1();
  const env = {
    DB: adapter,
    PAYMENT_UPI_VPA: "mds.test@upi",
    ADMIN_VERIFICATION_TOKEN: "a".repeat(64),
    RATE_LIMIT_SALT: "feature-test-salt",
    PAYMENTS_ENABLED: "true",
    BUILD_SHA: "b".repeat(40),
    ASSETS: { fetch: async () => new Response("missing", { status: 404 }) },
    ANALYTICS_QUEUE: { send: async () => {} }
  };
  const BASE = "https://studio.test";
  let ipCounter = 10;
  const request = (method, path, body, headers = {}) => {
    const h = { Origin: BASE, "CF-Connecting-IP": `198.51.100.${ipCounter++}`, ...headers };
    if (body !== undefined && !h["Content-Type"]) h["Content-Type"] = "application/json";
    return new Request(BASE + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body) });
  };
  const call = async (method, path, body, headers) => {
    const response = await worker.fetch(request(method, path, body, headers), env);
    let data = null;
    try { data = await response.json(); } catch {}
    return { status: response.status, data, headers: response.headers };
  };
  const ownerToken = "c".repeat(64);
  const ownerHeaders = { "X-Offer-Edit-Token": ownerToken };
  const offerPayload = (headline = "QA पेमेंट ओफर") => ({
    owner_token: ownerToken,
    business: { name: "QA Payment Merchant", owner: "QA Owner", phone: "9876543210", address: "पुणे", hours: "" },
    offer: { headline, description: "Synthetic feature test offer", price: "₹99", discount: "10%", validity: "7 days", template_id: "retail-new-stock", expires_at: new Date(Date.now() + 10 * 86400000).toISOString() }
  });

  const createdOffer = await call("POST", "/api/offers", offerPayload());
  assert.equal(createdOffer.status, 201, JSON.stringify(createdOffer.data));
  const slug = createdOffer.data.slug;

  // Billing requires the valid owner token.
  assert.equal((await call("GET", "/api/offers/" + slug + "/billing")).status, 403);
  assert.equal((await call("GET", "/api/offers/" + slug + "/billing", undefined, { "X-Offer-Edit-Token": "d".repeat(64) })).status, 403);
  const initialBilling = await call("GET", "/api/offers/" + slug + "/billing", undefined, ownerHeaders);
  assert.equal(initialBilling.status, 200);
  assert.deepEqual(initialBilling.data.payments, []);
  assert.equal(initialBilling.data.entitlement, null);
  assert.equal(initialBilling.data.payments_enabled, true);

  // Invalid plan, wrong owner token and invalid idempotency key.
  assert.equal((await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_weekly" }, ownerHeaders)).status, 400);
  assert.equal((await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_monthly" }, { "X-Offer-Edit-Token": "d".repeat(64) })).status, 403);
  assert.equal((await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_monthly" }, { ...ownerHeaders, "Idempotency-Key": "short" })).status, 400);

  const monthlyKey = "11111111-1111-1111-1111-111111111111";
  const monthly = await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_monthly" }, { ...ownerHeaders, "Idempotency-Key": monthlyKey });
  assert.equal(monthly.status, 201, JSON.stringify(monthly.data));
  assert.equal(monthly.data.amount_paise, 9900);
  assert.equal(monthly.data.validity_days, 30);
  assert.equal(monthly.data.status, "pending");
  assert.match(monthly.data.payment_ref, /^MDS-[A-F0-9]{24}$/);
  assert.equal(monthly.data.upi_vpa, "mds.test@upi");
  assert.ok(!monthly.data.upi_uri.includes("+"));
  const monthlyUri = new URL(monthly.data.upi_uri.replace("upi://pay", "https://upi.invalid"));
  assert.equal(monthlyUri.searchParams.get("pa"), "mds.test@upi");
  assert.equal(monthlyUri.searchParams.get("am"), "99.00");
  assert.equal(monthlyUri.searchParams.get("cu"), "INR");
  assert.equal(monthlyUri.searchParams.get("tr"), monthly.data.payment_ref);

  // QR SVG matches the exact UPI URI for the created order.
  const qrResponse = await worker.fetch(new Request(`${BASE}/api/payments/${monthly.data.payment_ref}/qr.svg`), env);
  assert.equal(qrResponse.status, 200);
  assert.match(qrResponse.headers.get("content-type"), /image\/svg\+xml/);
  assert.equal(qrResponse.headers.get("cache-control"), "no-store");
  const qrSvg = await qrResponse.text();
  const expectedUri = createUpiPaymentUri("mds.test@upi", 9900, monthly.data.payment_ref, "Marathi Design Studio Pro monthly");
  assert.equal(qrSvg, createOfferQrSvg(expectedUri));

  // Same idempotency key returns the same order; different plan is rejected.
  const monthlyReplay = await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_monthly" }, { ...ownerHeaders, "Idempotency-Key": monthlyKey });
  assert.equal(monthlyReplay.status, 200);
  assert.equal(monthlyReplay.data.payment_ref, monthly.data.payment_ref);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_orders WHERE payment_ref=?").get(monthly.data.payment_ref).n, 1);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM idempotency_keys WHERE scope='payment.create'").get().n, 1);
  const monthlyKeyMismatch = await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_yearly" }, { ...ownerHeaders, "Idempotency-Key": monthlyKey });
  assert.equal(monthlyKeyMismatch.status, 409);

  const annual = await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_yearly" }, { ...ownerHeaders, "Idempotency-Key": "22222222-2222-2222-2222-222222222222" });
  assert.equal(annual.status, 201);
  assert.equal(annual.data.amount_paise, 49900);
  assert.equal(annual.data.validity_days, 365);
  assert.equal(new URL(annual.data.upi_uri.replace("upi://pay", "https://upi.invalid")).searchParams.get("am"), "499.00");
  assert.notEqual(annual.data.payment_ref, monthly.data.payment_ref);

  // UTR validation, uniqueness and pending-only behavior.
  assert.equal((await call("POST", `/api/payments/${monthly.data.payment_ref}/utr`, { utr: "123" })).status, 400);
  assert.equal((await call("POST", "/api/payments/MDS-" + "F".repeat(24) + "/utr", { utr: "UTRMONTHLY001" })).status, 404);
  const annualUtr = await call("POST", `/api/payments/${annual.data.payment_ref}/utr`, { utr: " ab 123456 " });
  assert.equal(annualUtr.status, 202);
  assert.equal(annualUtr.data.status, "pending");
  assert.equal(db.prepare("SELECT status FROM payment_orders WHERE payment_ref=?").get(annual.data.payment_ref).status, "pending");
  assert.equal(db.prepare("SELECT utr_normalized FROM payment_orders WHERE payment_ref=?").get(annual.data.payment_ref).utr_normalized, "AB123456");
  assert.equal((await call("POST", `/api/payments/${annual.data.payment_ref}/utr`, { utr: "AB123456" })).status, 409);
  assert.equal((await call("POST", `/api/payments/${monthly.data.payment_ref}/utr`, { utr: "AB123456" })).status, 409);
  const monthlyUtr = await call("POST", `/api/payments/${monthly.data.payment_ref}/utr`, { utr: "UTRMONTHLY001" });
  assert.equal(monthlyUtr.status, 202);
  assert.equal(monthlyUtr.data.status, "pending");
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_entitlements").get().n, 0, "UTR never creates an entitlement");

  const pendingBilling = await call("GET", `/api/offers/${slug}/billing`, undefined, ownerHeaders);
  assert.equal(pendingBilling.status, 200);
  assert.equal(pendingBilling.data.payments.length, 2);
  assert.equal(pendingBilling.data.entitlement, null);
  assert.ok(pendingBilling.data.payments.every((item) => item.status === "pending" && item.utr_submitted_at));

  // Owner authentication and manual verification.
  assert.equal((await call("POST", "/api/admin/session", {}, { Authorization: "Bearer " + "f".repeat(64) })).status, 403);
  const login = await call("POST", "/api/admin/session", {}, { Authorization: "Bearer " + env.ADMIN_VERIFICATION_TOKEN });
  assert.equal(login.status, 201);
  assert.match(login.data.session_token, /^[a-f0-9]{64}$/);
  const sessionHeaders = { Authorization: "Bearer " + login.data.session_token };
  const pendingList = await call("GET", "/api/admin/payments?status=pending", undefined, sessionHeaders);
  assert.equal(pendingList.status, 200);
  assert.ok(pendingList.data.payments.some((item) => item.payment_ref === monthly.data.payment_ref));
  assert.ok(pendingList.data.payments.some((item) => item.payment_ref === annual.data.payment_ref));

  const rejectedOrder = await call("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_monthly" }, { ...ownerHeaders, "Idempotency-Key": "33333333-3333-3333-3333-333333333333" });
  assert.equal(rejectedOrder.status, 201);
  assert.equal((await call("POST", `/api/admin/payments/${rejectedOrder.data.payment_ref}/verify`, {}, sessionHeaders)).status, 409);
  assert.equal((await call("POST", `/api/admin/payments/${rejectedOrder.data.payment_ref}/verify`, {})).status, 403);
  assert.equal((await call("POST", `/api/payments/${rejectedOrder.data.payment_ref}/utr`, { utr: "UTRREJECT001" })).status, 202);
  const rejected = await call("POST", `/api/admin/payments/${rejectedOrder.data.payment_ref}/reject`, { note: "Synthetic rejection test" }, sessionHeaders);
  assert.equal(rejected.status, 200);
  assert.equal(rejected.data.status, "rejected");
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_entitlements WHERE payment_order_id=?").get(db.prepare("SELECT id FROM payment_orders WHERE payment_ref=?").get(rejectedOrder.data.payment_ref).id).n, 0);
  assert.equal((await call("POST", `/api/admin/payments/${rejectedOrder.data.payment_ref}/verify`, {}, sessionHeaders)).status, 409);

  const verifiedAnnual = await call("POST", `/api/admin/payments/${annual.data.payment_ref}/verify`, { note: "Synthetic bank credit check" }, sessionHeaders);
  assert.equal(verifiedAnnual.status, 200);
  assert.equal(verifiedAnnual.data.status, "verified");
  const annualEntitlement = db.prepare("SELECT e.* FROM payment_entitlements e JOIN payment_orders p ON p.id=e.payment_order_id WHERE p.payment_ref=?").get(annual.data.payment_ref);
  assert.equal(annualEntitlement.status, "active");
  assert.equal(annualEntitlement.plan_code, "pro_yearly");
  assert.equal(annualEntitlement.expires_at - verifiedAnnual.data.entitlement_expires_at, 0);
  assert.ok(Math.abs((annualEntitlement.expires_at - annualEntitlement.starts_at) - 365 * 86400000) <= 2);
  const replayVerify = await call("POST", `/api/admin/payments/${annual.data.payment_ref}/verify`, {}, sessionHeaders);
  assert.equal(replayVerify.status, 409);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_entitlements").get().n, 1, "replayed verify must not duplicate entitlements");
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_events WHERE event_type='verified'").get().n, 1);

  // Simulated database failure during verification rolls back; retry succeeds.
  db.exec(`CREATE TRIGGER fail_verify BEFORE UPDATE ON payment_orders WHEN NEW.payment_ref='${monthly.data.payment_ref}' AND NEW.status='verified' BEGIN SELECT RAISE(ABORT,'simulated failure'); END;`);
  const failedVerify = await call("POST", `/api/admin/payments/${monthly.data.payment_ref}/verify`, {}, sessionHeaders);
  assert.equal(failedVerify.status, 500);
  assert.equal(failedVerify.data.error, "Unexpected server error.");
  assert.equal(db.prepare("SELECT status FROM payment_orders WHERE payment_ref=?").get(monthly.data.payment_ref).status, "pending");
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_entitlements").get().n, 1);
  db.exec("DROP TRIGGER fail_verify;");
  const verifiedMonthly = await call("POST", `/api/admin/payments/${monthly.data.payment_ref}/verify`, {}, sessionHeaders);
  assert.equal(verifiedMonthly.status, 200);
  const monthlyEntitlement = db.prepare("SELECT e.* FROM payment_entitlements e JOIN payment_orders p ON p.id=e.payment_order_id WHERE p.payment_ref=?").get(monthly.data.payment_ref);
  assert.equal(monthlyEntitlement.status, "active");
  assert.ok(Math.abs((monthlyEntitlement.expires_at - monthlyEntitlement.starts_at) - 30 * 86400000) <= 2);
  assert.equal(db.prepare("SELECT COUNT(*) AS n FROM payment_entitlements").get().n, 2);

  const activeBilling = await call("GET", `/api/offers/${slug}/billing`, undefined, ownerHeaders);
  assert.equal(activeBilling.status, 200);
  assert.equal(activeBilling.data.entitlement.active, true);
  assert.equal(activeBilling.data.entitlement.plan_code, "pro_yearly");
  assert.equal(activeBilling.data.payments.find((item) => item.payment_ref === monthly.data.payment_ref).status, "verified");

  // Reversal revokes only that entitlement; the other active plan still shows as active.
  assert.equal((await call("POST", `/api/admin/payments/${annual.data.payment_ref}/reverse`, { note: "" }, sessionHeaders)).status, 400);
  const reversed = await call("POST", `/api/admin/payments/${annual.data.payment_ref}/reverse`, { note: "Synthetic refund QA-1" }, sessionHeaders);
  assert.equal(reversed.status, 200);
  assert.equal(reversed.data.status, "reversed");
  assert.equal(reversed.data.entitlement, "revoked");
  assert.equal(db.prepare("SELECT status FROM payment_entitlements WHERE payment_order_id=?").get(annualEntitlement.payment_order_id).status, "revoked");
  const afterReversal = await call("GET", `/api/offers/${slug}/billing`, undefined, ownerHeaders);
  assert.equal(afterReversal.data.entitlement.active, true);
  assert.equal(afterReversal.data.entitlement.plan_code, "pro_monthly");

  // Expired entitlement is not active.
  db.prepare("UPDATE payment_entitlements SET expires_at=? WHERE payment_order_id=?").run(Date.now() - 1000, monthlyEntitlement.payment_order_id);
  const expiredBilling = await call("GET", `/api/offers/${slug}/billing`, undefined, ownerHeaders);
  assert.equal(expiredBilling.data.entitlement.active, false);

  // Active offer limit: free plan allows 3 active offers; Pro allows 20.
  const activeCount = () => db.prepare("SELECT COUNT(*) AS n FROM offers o JOIN businesses b ON b.id=o.business_id WHERE b.phone_e164='+919876543210' AND o.state='published' AND o.expires_at>?").get(Date.now()).n;
  assert.equal(activeCount(), 1);
  const freshOwner = () => "e".repeat(64);
  for (let index = 0; index < 2; index++) {
    const payload = offerPayload("Free limit offer " + index);
    payload.owner_token = freshOwner();
    const created = await call("POST", "/api/offers", payload);
    assert.equal(created.status, 201, `free offer ${index + 2} should succeed: ${JSON.stringify(created.data)}`);
  }
  assert.equal(activeCount(), 3);
  const blocked = offerPayload("Free limit fourth");
  blocked.owner_token = freshOwner();
  const blockedResponse = await call("POST", "/api/offers", blocked);
  assert.equal(blockedResponse.status, 400);
  assert.match(blockedResponse.data.error, /active offer limit/);
  assert.equal(activeCount(), 3);

  // Reactivate Pro entitlement; 4th offer succeeds up to 20, 21st is blocked.
  db.prepare("UPDATE payment_entitlements SET status='active', expires_at=? WHERE payment_order_id=?").run(Date.now() + 86400000, monthlyEntitlement.payment_order_id);
  const fourth = offerPayload("Pro limit fourth");
  fourth.owner_token = freshOwner();
  assert.equal((await call("POST", "/api/offers", fourth)).status, 201);
  while (activeCount() < 20) {
    const payload = offerPayload("Pro limit offer " + activeCount());
    payload.owner_token = freshOwner();
    const created = await call("POST", "/api/offers", payload);
    assert.equal(created.status, 201, `pro offer should succeed: ${JSON.stringify(created.data)}`);
  }
  const proBlocked = offerPayload("Pro limit 21");
  proBlocked.owner_token = freshOwner();
  const proBlockedResponse = await call("POST", "/api/offers", proBlocked);
  assert.equal(proBlockedResponse.status, 400);
  assert.equal(activeCount(), 20);

  // Production-style disabled payments gate.
  const disabled = await worker.fetch(request("POST", `/api/offers/${slug}/payments`, { plan_code: "pro_monthly" }, { ...ownerHeaders, "Idempotency-Key": "44444444-4444-4444-4444-444444444444" }), { ...env, PAYMENTS_ENABLED: "false" });
  assert.equal(disabled.status, 503);
  assert.match((await disabled.json()).error, /UPI/);
  const health = await worker.fetch(new Request(BASE + "/api/health"), { ...env, PAYMENTS_ENABLED: "false" });
  assert.equal((await health.json()).payments_enabled, false);
});

test("worker owner console has no AdSense and keeps nonce CSP", async () => {
  const response = await worker.fetch(new Request("https://studio.test/owner"), { DB: {}, ANALYTICS_QUEUE: {} });
  assert.equal(response.status, 200);
  assert.ok(!(await response.text()).includes("adsbygoogle"));
  assert.match(response.headers.get("content-security-policy"), /script-src 'nonce-[a-f0-9]+'/);
});
