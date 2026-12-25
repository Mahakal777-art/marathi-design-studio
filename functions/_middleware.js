const ADSENSE_CLIENT = "ca-pub-4183895966428727";
export const ADSENSE_PRODUCTION_HOST = "marathi-design-studio-full.pages.dev";
const ADSENSE_SCRIPT = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + ADSENSE_CLIENT + '" crossorigin="anonymous"></script>';

export function createCspNonce(api = globalThis.crypto) {
  const bytes = new Uint8Array(16);
  api.getRandomValues(bytes);
  return [...bytes].map((value) => value.toString(16).padStart(2, "0")).join("");
}
export function isAdsenseProductionHost(hostname, protocol = "https:") {
  return protocol === "https:" && String(hostname || "").toLowerCase() === ADSENSE_PRODUCTION_HOST;
}
export function isVerificationDocument(pathname) {
  return pathname === "/" || pathname === "/index.html";
}
const AD_CONTENT_SLUGS = new Set([
  "local-business-poster",
  "kirana-offer-poster",
  "hotel-tiffin-poster",
  "salon-beauty-poster",
  "festival-suvichar-cards",
  "marathi-wedding-biodata",
  "invitation-card",
  "whatsapp-hd-poster-download",
  "marathi-birthday-wishes",
  "makarsankranti-wishes"
]);
export function isAdContentDocument(pathname) {
  if (pathname === "/guides" || pathname === "/guides.html") return true;
  const match = /^\/guides\/([a-z0-9-]+)(?:\.html)?$/.exec(String(pathname || ""));
  return Boolean(match && AD_CONTENT_SLUGS.has(match[1]));
}
export function isWorkerOwnedPath(pathname) {
  return pathname === "/owner" || pathname.startsWith("/owner/") ||
    pathname.startsWith("/api/") || pathname.startsWith("/o/");
}
export function stripAdsenseMarkup(html) {
  return String(html)
    .replace(/<meta\b(?=[^>]*\bname=["']google-adsense-account["'])[^>]*>\s*/gi, "")
    .replace(/<script\b(?=[^>]*\bsrc=["'][^"']*adsbygoogle\.js[^"']*["'])[^>]*>[\s\S]*?<\/script>\s*/gi, "");
}
export function injectAdsenseMeta(html) {
  const clean = stripAdsenseMarkup(html);
  if (!/<head\b[^>]*>/i.test(clean)) return clean;
  return clean.replace(/<head\b[^>]*>/i, (head) =>
    head + '\n  <meta name="google-adsense-account" content="' + ADSENSE_CLIENT + '">'
  );
}
export function injectAdsenseMarkup(html) {
  const withMeta = injectAdsenseMeta(html);
  if (!/<head\b[^>]*>/i.test(withMeta)) return withMeta;
  return withMeta.replace(/<head\b[^>]*>/i, (head) => head + "\n  " + ADSENSE_SCRIPT);
}
export function publicCsp(nonce) {
  return [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "' 'strict-dynamic' https://pagead.googlesyndication.com https://static.cloudflareinsights.com",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com data:",
    "img-src 'self' data: blob: https:",
    "connect-src 'self' blob: https://fonts.googleapis.com https://fonts.gstatic.com https://pagead2.googlesyndication.com https://*.googlesyndication.com https://googleads.g.doubleclick.net https://*.doubleclick.net https://*.google.com https://*.adtrafficquality.google https://*.googleadservices.com https://cloudflareinsights.com",
    "frame-src https://googleads.g.doubleclick.net https://*.doubleclick.net https://*.googlesyndication.com https://www.google.com https://*.google.com https://*.adtrafficquality.google https://*.googleadservices.com",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "upgrade-insecure-requests"
  ].join("; ");
}
export function strictCsp(nonce) {
  return [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "' https://static.cloudflareinsights.com",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com data:",
    "img-src 'self' data: blob: https:",
    "connect-src 'self' blob: https://fonts.googleapis.com https://fonts.gstatic.com https://cloudflareinsights.com",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "upgrade-insecure-requests"
  ].join("; ");
}
export function injectNonce(html, nonce) {
  return String(html).replace(/<script\b(?![^>]*\snonce=)/gi, '<script nonce="' + nonce + '"');
}
export async function onRequest(context) {
  const { request, next } = context;
  const url = new URL(request.url);
  const verificationPage = isVerificationDocument(url.pathname);
  const adContentPage = isAdContentDocument(url.pathname);
  if (isWorkerOwnedPath(url.pathname) || (!verificationPage && !adContentPage)) return next();
  if (request.method !== "GET" && request.method !== "HEAD") return next();

  const response = await next();
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok || !contentType.toLowerCase().includes("text/html")) return response;

  const productionHost = isAdsenseProductionHost(url.hostname, url.protocol);
  const nonce = createCspNonce();
  const adsEnabledForPage = productionHost && adContentPage;
  const headers = new Headers(response.headers);
  headers.set("content-security-policy", adsEnabledForPage ? publicCsp(nonce) : strictCsp(nonce));
  headers.set("cache-control", "no-store");

  if (request.method === "HEAD") {
    return new Response(null, { status: response.status, statusText: response.statusText, headers });
  }

  const sourceHtml = await response.text();
  let output = stripAdsenseMarkup(sourceHtml);
  if (productionHost && verificationPage) output = injectAdsenseMeta(output);
  if (adsEnabledForPage) output = injectAdsenseMarkup(output);
  return new Response(injectNonce(output, nonce), {
    status: response.status,
    statusText: response.statusText,
    headers
  });
}
