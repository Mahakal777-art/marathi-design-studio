// Build/environment detection for Version 1.
// Production builds hide publishing, payment and owner links, and must not call /api/ routes.
export function isProductionBuild({ meta = "", hostname = "" } = {}) {
  const explicit = String(meta || "").trim().toLowerCase();
  if (explicit === "production") return true;
  if (explicit === "preview" || explicit === "development") return false;
  const host = String(hostname || "").trim().toLowerCase().replace(/^\[|\]$/g, "");
  if (!host) return false;
  if (host === "localhost" || host === "127.0.0.1" || host === "::1") return false;
  if (host.endsWith(".pages.dev") || host.endsWith(".workers.dev")) return false;
  return true;
}

export function isProductionDocument() {
  const meta = typeof document !== "undefined" ? (document.querySelector('meta[name="mds-build"]')?.content || "") : "";
  const hostname = typeof location !== "undefined" ? location.hostname : "";
  return isProductionBuild({ meta, hostname });
}

export const PRODUCTION_BUILD = isProductionDocument();
