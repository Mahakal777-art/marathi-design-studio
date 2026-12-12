const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };

export async function onRequest(context) {
  const service = context.env?.MDS_PLATFORM;
  if (!service || typeof service.fetch !== "function") {
    return new Response(JSON.stringify({ error: "Preview API service is not configured." }), { status: 503, headers: JSON_HEADERS });
  }
  try {
    // Public offer HTML, poster SVG and QR SVG must use the same Worker data
    // plane while retaining the Pages deployment origin.
    return await service.fetch(context.request);
  } catch {
    return new Response(JSON.stringify({ error: "The platform service is temporarily unavailable." }), { status: 502, headers: JSON_HEADERS });
  }
}
