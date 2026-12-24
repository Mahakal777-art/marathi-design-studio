import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { ORDER_CONFIG, findOffer, offerWhatsAppUrl, orderUpiUri } from "../js/order-config.mjs";
import { generateOrderQrSvg } from "./generate-order-qr.mjs";

const root = new URL("../", import.meta.url);
const read = (name) => readFile(new URL(name, root), "utf8");

test("custom order config is one source for three Marathi offers, UPI ID and WhatsApp", () => {
  assert.equal(ORDER_CONFIG.offers.length, 3);
  assert.deepEqual(ORDER_CONFIG.offers.map((offer) => offer.id), ["new-year-poster", "festival-pack-3", "marriage-biodata"]);
  assert.deepEqual(ORDER_CONFIG.offers.map((offer) => offer.price), ["₹९९", "₹२४९", "₹१४९"]);
  assert.match(ORDER_CONFIG.upiId, /^[A-Za-z0-9._-]+@[A-Za-z]+$/);
  assert.match(ORDER_CONFIG.whatsappNumber, /^\+91[6-9][0-9]{9}$/);
  assert.ok(ORDER_CONFIG.payeeName.length > 3);
  assert.match(orderUpiUri(), /^upi:\/\/pay\?pa=/);
  assert.ok(orderUpiUri().includes("cu=INR"));
});

test("each paid order card renders its price from ORDER_CONFIG without hardcoded HTML pricing", async () => {
  const html = await read("index.html");
  const section = html.slice(html.indexOf('id="custom-orders"'), html.indexOf('id="studio-discovery"'));
  assert.equal((section.match(/data-order-card=/g) || []).length, 3);
  assert.equal((section.match(/data-order-price/g) || []).length, 3);
  for (const offer of ORDER_CONFIG.offers) {
    assert.ok(section.includes(`data-order-card="${offer.id}"`), `missing card for ${offer.id}`);
    assert.ok(!section.includes(offer.price), `price for ${offer.id} must not be duplicated in HTML`);
  }
  const styles = await read("css/experience.css");
  assert.match(styles, /\.order-price\\{[^}]*font-size:clamp\\(22px,2vw,26px\\)[^}]*white-space:nowrap/);
  const module = await read("js/order-section.mjs");
  assert.match(module, /section\.querySelectorAll\("\[data-order-card\]"\)/);
  assert.match(module, /price\.textContent = offer\.price/);
});

test("every offer button opens WhatsApp with an encoded Marathi order message", () => {
  for (const offer of ORDER_CONFIG.offers) {
    const url = offerWhatsAppUrl(findOffer(offer.id));
    assert.match(url, /^https:\/\/wa\.me\/91[6-9][0-9]{9}\?text=/);
    const decoded = decodeURIComponent(url.split("?text=")[1]);
    assert.equal(decoded, offer.message);
    assert.match(decoded, /नमस्कार/);
    assert.ok(decoded.includes(offer.price));
  }
});

test("homepage section and payment block are present near top; membership buttons are hidden", async () => {
  const html = await read("index.html");
  const hero = html.indexOf('class="coastal-hero design-a-hero"');
  const section = html.indexOf('id="custom-orders"');
  const discovery = html.indexOf('id="studio-discovery"');
  assert.ok(hero > -1 && section > hero && section < discovery, "custom orders section sits after hero and before studio discovery");
  assert.ok(html.includes("आम्ही बनवून देतो"));
  for (const id of ["orderUpiId", "copyOrderUpi", "orderUpiQr", "orderPayeeName", "orderDeliveryNote", "orderRefundNote"]) {
    assert.ok(html.includes(`id="${id}"`), `missing #${id}`);
  }
  assert.ok(!html.includes('id="btnPayMonthly"'), "monthly membership button must be hidden");
  assert.ok(!html.includes('id="btnPayYearly"'), "yearly membership button must be hidden");
  assert.ok(!html.includes("व्यवसाय सदस्यता · UPI पेमेंट"), "membership block must be removed from homepage");
  const middleware = await read("functions/_middleware.js");
  assert.ok(middleware.includes("google-adsense-account"), "AdSense middleware hook must remain present");
});

test("terms and privacy include Marathi delivery/refund and custom order payment rules", async () => {
  const terms = await read("terms.html");
  const privacy = await read("privacy.html");
  for (const text of ["कस्टम डिझाईन ऑर्डर", "डिलिव्हरी", "परतावा", "२–३ कामकाजाच्या दिवसांत", "५ कामकाजाच्या दिवसांत", "manual पडताळणी"]) {
    assert.ok(terms.includes(text), `terms missing: ${text}`);
  }
  assert.ok(terms.includes("UTR"));
  assert.ok(privacy.includes("कस्टम डिझाईन ऑर्डर आणि WhatsApp"));
  assert.ok(privacy.includes("Google AdSense"));
  assert.ok(privacy.includes("CMP") || privacy.includes("संमती मंच"));
});

test("static UPI QR asset matches config URI and is precached", async () => {
  const svg = await read("assets/order-upi-qr.svg");
  assert.equal(svg, generateOrderQrSvg());
  const sw = await read("sw.js");
  for (const asset of ["/assets/order-upi-qr.svg", "/js/order-config.mjs", "/js/order-section.mjs"]) {
    assert.ok(sw.includes(`"${asset}"`), `service worker missing ${asset}`);
  }
});
