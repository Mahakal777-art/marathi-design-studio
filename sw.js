const CACHE_PREFIX = "marathi-design-studio-";
const CACHE_VERSION = `${CACHE_PREFIX}v44-occasions`;
const CORE_ASSETS = [
  "/", "/manifest.webmanifest", "/css/app.css", "/css/experience.css", "/assets/icons/icon.svg",
  "/assets/fonts/fonts.css",
  "/js/register-sw.js", "/js/app.mjs", "/js/data/legacy-data.mjs",
  "/guides.html",
  "/privacy.html",
  "/terms.html",
  "/guides/local-business-poster.html",
  "/guides/kirana-offer-poster.html",
  "/guides/hotel-tiffin-poster.html",
  "/guides/salon-beauty-poster.html",
  "/guides/festival-suvichar-cards.html",
  "/guides/marathi-wedding-biodata.html",
  "/guides/invitation-card.html",
  "/guides/whatsapp-hd-poster-download.html",
  "/guides/marathi-birthday-wishes.html",
  "/guides/makarsankranti-wishes.html",
  "/posters.html", "/css/poster-gallery.css", "/js/poster-gallery.mjs", "/js/core/poster-templates.mjs",
  "/js/core/project-model.mjs", "/js/core/geometry.mjs", "/js/core/history.mjs",
  "/js/core/storage.mjs", "/js/core/image-assets.mjs", "/js/core/legacy-migration.mjs", "/js/core/text-layout.mjs",
  "/js/core/theme-renderer.mjs", "/js/core/canvas-renderer.mjs", "/js/core/business-poster-layouts.mjs",
  "/js/core/editor-controller.mjs", "/js/core/attribution.mjs", "/js/core/events.mjs", "/js/core/campaigns.mjs", "/js/track-landing.mjs", "/js/core/studio-content.mjs", "/js/core/export.mjs",
  "/js/studios/quote.mjs", "/js/studios/biodata.mjs", "/js/studios/invitation.mjs",
  "/js/studios/business.mjs", "/js/studios/registry.mjs",
  "/js/business-template-packs.mjs", "/js/offer-page.mjs",
  "/checkout.html", "/css/checkout.css", "/assets/fonts/inter.css",
  "/js/checkout.mjs", "/js/i18n.mjs",
  "/js/order-config.mjs", "/js/order-section.mjs", "/assets/order-upi-qr.svg"
];

function cleanDocumentPath(pathname) {
  if (pathname === "/guides") return "/guides.html";
  if (pathname === "/privacy") return "/privacy.html";
  if (pathname === "/terms") return "/terms.html";
  const guideMatch = pathname.match(/^\/guides\/([a-z0-9-]+)$/);
  return guideMatch ? `/guides/${guideMatch[1]}.html` : null;
}

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_VERSION).then((cache) => cache.addAll(CORE_ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE_VERSION).map((name) => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  // Dynamic owner, API and public offer routes must never enter the app-shell cache.
  if (url.pathname === "/owner" || url.pathname.startsWith("/owner/") || url.pathname.startsWith("/api/") || url.pathname.startsWith("/o/")) return;
  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response.ok && (url.pathname === "/" || url.pathname === "/index.html") && !/\bno-store\b/i.test(response.headers.get("cache-control") || "")) {
          const cache = await caches.open(CACHE_VERSION);
          await cache.put("/index.html", response.clone());
        }
        return response;
      } catch {
        const cache = await caches.open(CACHE_VERSION);
        const cached = (await cache.match(request))
          || (await cache.match(request, { ignoreSearch: true }))
          || (url.pathname === "/posters" ? await cache.match("/posters.html") : null)
          || (cleanDocumentPath(url.pathname) ? await cache.match(cleanDocumentPath(url.pathname)) : null)
          || ((url.pathname === "/" || url.pathname === "/index.html") ? await cache.match("/index.html") : null);
        if (!cached) return Response.error();
        if (!cached.redirected) return cached;
        const headers = new Headers(cached.headers);
        headers.delete("content-encoding");
        headers.delete("content-length");
        return new Response(await cached.blob(), {
          status: cached.status,
          statusText: cached.statusText,
          headers,
        });
      }
    })());
    return;
  }
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_VERSION);
    const cached = await cache.match(request) || await cache.match(request, { ignoreSearch: true });
    if (cached) return cached;
    const response = await fetch(request);
    if (response.ok && response.type !== "opaque") event.waitUntil(cache.put(request, response.clone()));
    return response;
  })());
});
