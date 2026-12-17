import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import {
  ADSENSE_PRODUCTION_HOST,
  onRequest,
  isAdsenseProductionHost,
  isPublicDocument,
  isWorkerOwnedPath
} from "../functions/_middleware.js";

const ROOT = new URL("../", import.meta.url);
const read = (path) => readFile(new URL(path, ROOT), "utf8");
const PUBLISHER = "ca-pub-4183895966428727";

async function requestThroughMiddleware(url, method = "GET", html) {
  if (html === undefined) html = await read("index.html");
  let nextCalled = false;
  const response = await onRequest({
    request: new Request(url, { method }),
    next: async () => {
      nextCalled = true;
      return new Response(method === "HEAD" ? null : html, {
        status: 200,
        headers: { "content-type": "text/html; charset=utf-8" }
      });
    }
  });
  return { response, nextCalled };
}

test("AdSense is restricted to the exact HTTPS production homepage hostname", () => {
  assert.equal(ADSENSE_PRODUCTION_HOST, "marathi-design-studio-full.pages.dev");
  assert.equal(isAdsenseProductionHost(ADSENSE_PRODUCTION_HOST), true);
  assert.equal(isAdsenseProductionHost(ADSENSE_PRODUCTION_HOST, "http:"), false);
  assert.equal(isAdsenseProductionHost("preview.marathi-design-studio-full.pages.dev"), false);
  assert.equal(isAdsenseProductionHost("marathi-design-studio-preview.pages.dev"), false);
  assert.equal(isPublicDocument("/"), true);
  assert.equal(isPublicDocument("/index.html"), true);
  assert.equal(isPublicDocument("/studio.html"), false);
  assert.equal(isWorkerOwnedPath("/api/health"), true);
  assert.equal(isWorkerOwnedPath("/owner"), true);
  assert.equal(isWorkerOwnedPath("/o/" + "a".repeat(32)), true);
});

test("production homepage receives one correct verification meta, one loader and nonce CSP", async () => {
  const { response } = await requestThroughMiddleware("https://" + ADSENSE_PRODUCTION_HOST + "/");
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("cache-control"), "no-store");
  const csp = response.headers.get("content-security-policy") || "";
  const nonce = csp.match(/'nonce-([a-f0-9]{32})'/)?.[1];
  assert.ok(nonce, "public CSP must contain a 128-bit nonce");
  assert.ok(csp.includes("'strict-dynamic'"));
  assert.ok(csp.includes("https://pagead2.googlesyndication.com"));
  const html = await response.text();
  assert.equal((html.match(/google-adsense-account/g) || []).length, 1);
  assert.equal((html.match(/adsbygoogle\.js\?client=/g) || []).length, 1);
  assert.ok(html.includes('<meta name="google-adsense-account" content="' + PUBLISHER + '">'));
  assert.ok(html.includes("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" + PUBLISHER));
  const scripts = html.match(/<script\b[^>]*>/gi) || [];
  assert.ok(scripts.length > 0);
  for (const tag of scripts) assert.ok(tag.includes('nonce="' + nonce + '"'), "every homepage script must carry the CSP nonce");
});

test("preview, local, HTTP and non-homepage documents never receive AdSense markup or relaxed CSP", async () => {
  const cases = [
    "https://feature.example.pages.dev/",
    "https://marathi-design-studio-preview.pages.dev/",
    "http://" + ADSENSE_PRODUCTION_HOST + "/",
    "https://" + ADSENSE_PRODUCTION_HOST + "/studio.html",
    "https://another.example/"
  ];
  for (const url of cases) {
    const { response } = await requestThroughMiddleware(url);
    const csp = response.headers.get("content-security-policy") || "";
    assert.ok(!csp.includes("googlesyndication"), url + " must retain strict CSP");
    assert.ok(!csp.includes("strict-dynamic"), url + " must not use public AdSense CSP");
    const html = await response.text();
    assert.ok(!html.includes("adsbygoogle.js"), url + " must not load AdSense");
    assert.ok(!html.includes("google-adsense-account"), url + " must not expose production verification");
  }
});

test("private Worker-owned paths bypass homepage AdSense middleware", async () => {
  for (const url of [
    "https://" + ADSENSE_PRODUCTION_HOST + "/owner",
    "https://" + ADSENSE_PRODUCTION_HOST + "/api/health",
    "https://" + ADSENSE_PRODUCTION_HOST + "/o/" + "a".repeat(32)
  ]) {
    const { response, nextCalled } = await requestThroughMiddleware(url);
    assert.equal(nextCalled, true);
    assert.equal(response.headers.get("content-security-policy"), null);
    const html = await response.text();
    assert.ok(!html.includes("adsbygoogle.js"));
  }
});

test("HEAD gets matching production CSP without an HTML body", async () => {
  const { response } = await requestThroughMiddleware("https://" + ADSENSE_PRODUCTION_HOST + "/", "HEAD");
  assert.ok(response.headers.get("content-security-policy").includes("'strict-dynamic'"));
  assert.equal(await response.text(), "");
});

test("ads.txt, robots.txt and sitemap publish production identity and public crawling rules", async () => {
  assert.equal((await read("public/ads.txt")).trim(), "google.com, pub-4183895966428727, DIRECT, f08c47fec0942fa0");
  const robots = await read("public/robots.txt");
  assert.ok(robots.includes("User-agent: *"));
  assert.ok(robots.includes("Allow: /"));
  assert.ok(robots.includes("Disallow: /owner"));
  assert.ok(robots.includes("Disallow: /api/"));
  assert.ok(!robots.includes("Disallow: /o/"), "public offer pages must remain crawlable");
  assert.ok(robots.includes("https://marathi-design-studio-full.pages.dev/sitemap.xml"));
  const sitemap = await read("public/sitemap.xml");
  assert.ok(sitemap.includes("<loc>https://marathi-design-studio-full.pages.dev/</loc>"));
});

test("homepage source is indexable and canonical to the AdSense production site", async () => {
  const html = await read("index.html");
  assert.ok(html.includes('<meta name="robots" content="index, follow">'));
  assert.ok(html.includes('<link rel="canonical" href="https://marathi-design-studio-full.pages.dev/">'));
  assert.ok(!html.includes("noindex"));
  assert.ok(!html.includes("marathi-design-studio.pages.dev"));
});

test("production build copies ads.txt and the Pages middleware into dist-full", async () => {
  const build = await read("tools/build-full.mjs");
  assert.ok(build.includes('["public/ads.txt", "ads.txt"]'));
  assert.ok(build.includes('"functions"'), "production build must include Pages Functions");
  const routes = JSON.parse(await read("_routes.json"));
  assert.ok(routes.include.includes("/"));
  assert.ok(routes.include.includes("/index.html"));
});
