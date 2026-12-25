import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import {
  onRequest, ADSENSE_PRODUCTION_HOST, isAdsenseProductionHost,
  isVerificationDocument, isAdContentDocument, isWorkerOwnedPath
} from "../functions/_middleware.js";

const root = new URL("../", import.meta.url);
const pageHtml = '<!doctype html><html lang="mr"><head><title>MDS</title><script type="module" src="/js/app.mjs"></script></head><body>content</body></html>';
const production = "https://" + ADSENSE_PRODUCTION_HOST;
const publisher = "ca-pub-4183895966428727";
const adsTxtLine = "google.com, pub-4183895966428727, DIRECT, f08c47fec0942fa0";
const htmlResponse = () => new Response(pageHtml, { status: 200, headers: { "content-type": "text/html; charset=utf-8" } });
const run = (url, method = "GET", response = htmlResponse()) => onRequest({
  request: new Request(url, { method }),
  next: async () => response
});

test("AdSense host gate accepts only the exact HTTPS production hostname", () => {
  assert.equal(isAdsenseProductionHost(ADSENSE_PRODUCTION_HOST), true);
  assert.equal(isAdsenseProductionHost(ADSENSE_PRODUCTION_HOST, "http:"), false);
  assert.equal(isAdsenseProductionHost("branch.marathi-design-studio-full.pages.dev"), false);
  assert.equal(isAdsenseProductionHost("marathi-design-studio-preview.pages.dev"), false);
  assert.equal(isAdsenseProductionHost("marathi-design-studio-full.pages.dev.attacker.test"), false);
});

test("homepage receives ownership meta but never auto-places ads inside the editor", async () => {
  assert.equal(isVerificationDocument("/"), true);
  assert.equal(isVerificationDocument("/index.html"), true);
  assert.equal(isVerificationDocument("/posters.html"), false);
  const result = await run(production + "/");
  const markup = await result.text();
  assert.match(markup, new RegExp('<meta name="google-adsense-account" content="' + publisher + '">'));
  assert.doesNotMatch(markup, /adsbygoogle\.js/);
  assert.match(result.headers.get("content-security-policy"), /script-src 'self'/);
  assert.equal(result.headers.get("cache-control"), "no-store");
});

const guidePaths = [
  "/guides/local-business-poster",
  "/guides/kirana-offer-poster",
  "/guides/hotel-tiffin-poster",
  "/guides/salon-beauty-poster",
  "/guides/festival-suvichar-cards",
  "/guides/marathi-wedding-biodata",
  "/guides/invitation-card",
  "/guides/whatsapp-hd-poster-download",
  "/guides/marathi-birthday-wishes",
  "/guides/makarsankranti-wishes"
];
test("AdSense script is present on the guides index and each published guide article on production", async () => {
  assert.equal(isAdContentDocument("/guides"), true);
  assert.equal(isAdContentDocument("/guides.html"), true);
  for (const path of guidePaths) {
    assert.equal(isAdContentDocument(path), true, path);
    assert.equal(isAdContentDocument(path + ".html"), true, path + ".html");
  }
  assert.equal(isAdContentDocument("/guides/not-a-published-guide"), false);
  assert.equal(isAdContentDocument("/posters.html"), false);

  for (const path of ["/guides", ...guidePaths]) {
    const result = await run(production + path);
    const markup = await result.text();
    assert.match(markup, /google-adsense-account/, path + " missing publisher meta");
    assert.match(markup, /pagead2\.googlesyndication\.com\/pagead\/js\/adsbygoogle\.js\?client=ca-pub-4183895966428727/, path + " missing loader");
    assert.match(markup, /<script nonce="[a-f0-9]{32}" async src=/, path + " missing CSP nonce");
    assert.match(result.headers.get("content-security-policy"), /strict-dynamic/, path + " missing AdSense CSP");
    assert.equal(result.headers.get("cache-control"), "no-store", path);
  }
});
test("preview and alternate hosts strip AdSense markup and retain strict CSP", async () => {
  const source = '<!doctype html><html><head><meta name="google-adsense-account" content="' + publisher + '"><script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + publisher + '" crossorigin="anonymous"></script><script src="/app.mjs"></script></head><body></body></html>';
  for (const url of [
    "https://branch.marathi-design-studio-full.pages.dev/guides",
    "https://branch.marathi-design-studio-full.pages.dev/guides/local-business-poster",
    "https://marathi-design-studio-preview.pages.dev/guides",
    "http://" + ADSENSE_PRODUCTION_HOST + "/guides"
  ]) {
    const result = await run(url, "GET", new Response(source, { headers: { "content-type": "text/html" } }));
    const markup = await result.text();
    assert.doesNotMatch(markup, /google-adsense-account|adsbygoogle\.js/);
    assert.match(result.headers.get("content-security-policy"), /script-src 'self'/);
    assert.doesNotMatch(result.headers.get("content-security-policy"), /strict-dynamic/);
  }
});

test("poster gallery, editor, policy pages and static assets bypass AdSense middleware", async () => {
  for (const path of ["/posters.html", "/privacy.html", "/terms.html", "/about.html", "/ads.txt", "/robots.txt", "/sitemap.xml", "/studio.html"]) {
    const original = htmlResponse();
    const result = await onRequest({ request: new Request(production + path), next: async () => original });
    assert.equal(result, original, path);
  }
});

test("Worker-owned API, offer and owner paths bypass HTML rewriting", async () => {
  for (const path of ["/api/health", "/api/offers", "/o/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "/owner", "/owner/payments"]) {
    assert.equal(isWorkerOwnedPath(path), true);
    const original = htmlResponse();
    const result = await onRequest({ request: new Request(production + path), next: async () => original });
    assert.equal(result, original);
  }
});

test("HEAD returns guide policy headers and no HTML body", async () => {
  const result = await run(production + "/guides", "HEAD");
  assert.equal(result.status, 200);
  assert.equal(result.headers.get("cache-control"), "no-store");
  assert.match(result.headers.get("content-security-policy"), /strict-dynamic/);
  assert.equal(await result.text(), "");
});

test("404 and non-HTML responses are not rewritten", async () => {
  for (const original of [
    new Response("not found", { status: 404, headers: { "content-type": "text/html" } }),
    new Response("ads.txt", { status: 200, headers: { "content-type": "text/plain" } })
  ]) {
    const result = await onRequest({ request: new Request(production + "/guides.html"), next: async () => original });
    assert.equal(result, original);
  }
});

test("publisher file, crawler rules, sitemap and content pages match the production identity", async () => {
  const [ads, robotsText, sitemapText, indexText, routesText, privacyText, termsText, aboutText, guidesText] = await Promise.all([
    readFile(new URL("ads.txt", root), "utf8"),
    readFile(new URL("robots.txt", root), "utf8"),
    readFile(new URL("sitemap.xml", root), "utf8"),
    readFile(new URL("index.html", root), "utf8"),
    readFile(new URL("_routes.json", root), "utf8"),
    readFile(new URL("privacy.html", root), "utf8"),
    readFile(new URL("terms.html", root), "utf8"),
    readFile(new URL("about.html", root), "utf8"),
    readFile(new URL("guides.html", root), "utf8")
  ]);
  const pagesFunctionRoutes = JSON.parse(routesText).include;
  assert.ok(pagesFunctionRoutes.includes("/"));
  assert.ok(pagesFunctionRoutes.includes("/guides"));
  assert.ok(pagesFunctionRoutes.includes("/guides/*"));
  assert.ok(!pagesFunctionRoutes.includes("/index.html"));
  assert.ok(!pagesFunctionRoutes.includes("/guides.html"));
  assert.equal(ads, adsTxtLine + "\n");
  assert.match(robotsText, /Sitemap: https:\/\/marathi-design-studio-full\.pages\.dev\/sitemap\.xml/);
  assert.doesNotMatch(robotsText, /Disallow:\s*\/ads\.txt/);
  for (const path of ["/", "/guides", "/posters", "/privacy", "/terms", "/about"]) {
    assert.ok(sitemapText.includes("https://marathi-design-studio-full.pages.dev" + path), path + " missing from sitemap");
  }
  for (const path of guidePaths) {
    assert.ok(sitemapText.includes("https://marathi-design-studio-full.pages.dev" + path), path + " missing from sitemap");
  }
  assert.match(indexText, /rel="canonical" href="https:\/\/marathi-design-studio-full\.pages\.dev\//);
  assert.match(indexText, /href="\/guides"/);
  assert.match(indexText, /href="\/posters"/);
  assert.match(routesText, /"\/api\/\*"/);
  assert.match(routesText, /"\/o\/\*"/);
  assert.match(privacyText, /Google AdSense/);
  assert.match(privacyText, /CMP|संमती मंच/);
  assert.match(termsText, /UTR/);
  assert.match(aboutText, /चार/);
  assert.ok(guidesText.includes('href="/guides/local-business-poster"'), "guide index must link to the standalone business poster guide");
});

test("every CSP permits the Cloudflare Web Analytics beacon", async () => {
  const { publicCsp, strictCsp } = await import("../functions/_middleware.js");
  const { readFile } = await import("node:fs/promises");
  const header = (await readFile(new URL("../_headers", import.meta.url), "utf8")).match(/Content-Security-Policy: (.*)/)[1];
  for (const csp of [publicCsp("n"), strictCsp("n"), header]) {
    const directives = csp.split(";").map((part) => part.trim().split(/\s+/));
    const get = (name) => directives.find((d) => d[0] === name);
    assert.ok(get("script-src").includes("https://static.cloudflareinsights.com"));
    assert.ok(get("connect-src").includes("https://cloudflareinsights.com"));
  }
});
