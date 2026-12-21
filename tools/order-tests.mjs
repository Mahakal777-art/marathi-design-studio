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
  const studioTop = html.indexOf('id="studio-top"');
  const section = html.indexOf('id="custom-orders"');
  const hero = html.indexOf('class="coastal-hero design-a-hero"');
  const discovery = html.indexOf('id="studio-discovery"');
  assert.ok(studioTop > -1 && section > studioTop && section < hero && hero < discovery, "custom orders section sits after the studio selector and before hero/discovery");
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

test("paid offers show clearly labelled sample images and UTR instruction", async () => {
  const html = await read("index.html");
  const samples = ["new-year-poster-sample.png", "festival-pack-3-sample.png", "marriage-biodata-sample.png"];
  for (const name of samples) {
    assert.ok(html.includes(`src="/assets/samples/${name}"`), `missing sample image ${name}`);
    const file = await readFile(new URL(`assets/samples/${name}`, root));
    assert.ok(file.length > 10000, `${name} is unexpectedly small`);
    assert.equal(file.subarray(1, 4).toString("ascii"), "PNG", `${name} must be a PNG`);
  }
  assert.ok(html.includes("order-sample-tag\">नमुना<"), "sample image label missing");
  assert.ok(html.includes("UTR WhatsApp वर पाठवा"), "static UTR instruction missing");
  assert.ok(ORDER_CONFIG.paymentNote.includes("UTR WhatsApp वर पाठवा"), "config UTR instruction missing");
  assert.ok(!html.includes("आमची टीम"), "आमची टीम should be replaced with आम्ही");
  assert.ok(html.includes("आम्ही तुमच्यासाठी मराठी डिझाईन बनवून देऊ"));
});

test("home page keeps pricing and QR out of offer cards and uses a hidden checkout dialog", async () => {
  const html = await read("index.html");
  assert.ok(!html.includes('<strong class="order-price"'), "offer cards must not show prices on the home page");
  assert.ok(!html.includes('class="order-delivery"'), "offer cards must not show delivery lines on the home page");
  assert.match(html, /id="custom-order-payment"[^>]*hidden/, "payment dialog must be hidden until an order button is clicked");
  assert.ok(html.includes('role="dialog"'), "checkout must be a dialog");
  assert.ok(html.includes('aria-modal="true"'), "checkout dialog must be modal");
});
