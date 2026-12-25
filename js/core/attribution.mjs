// First-touch campaign attribution for the growth counters.
// Stores only a source name and a campaign name. No user id, no personal data.
import { isKnownCampaign } from "./campaigns.mjs";

export const ATTRIBUTION_SLOT = "mds.attribution.v1";
const SOURCES = new Set(["search", "social", "qr", "whatsapp", "referral", "direct", "other"]);

function safeStorage(storage) {
  if (storage) return storage;
  try {
    return globalThis.sessionStorage || null;
  } catch {
    return null;
  }
}

export function normalizeAttribution(rawSource, rawCampaign) {
  const source = String(rawSource || "").trim().toLowerCase().slice(0, 16);
  const campaign = String(rawCampaign || "").trim().toLowerCase().slice(0, 32);
  if (!source && !campaign) return null;
  return {
    source: SOURCES.has(source) ? source : "other",
    campaign: campaign ? (isKnownCampaign(campaign) ? campaign : "other") : "",
  };
}

export function readAttribution(storage = null) {
  const store = safeStorage(storage);
  if (!store) return { source: "", campaign: "" };
  try {
    const parsed = JSON.parse(store.getItem(ATTRIBUTION_SLOT) || "null");
    if (!parsed || typeof parsed !== "object") return { source: "", campaign: "" };
    return {
      source: SOURCES.has(parsed.source) ? parsed.source : parsed.source ? "other" : "",
      campaign: isKnownCampaign(parsed.campaign) ? parsed.campaign : parsed.campaign ? "other" : "",
    };
  } catch {
    return { source: "", campaign: "" };
  }
}

export function captureAttribution(search = null, storage = null) {
  const query = search ?? (globalThis.location?.search || "");
  const store = safeStorage(storage);
  if (!store) return { source: "", campaign: "" };
  try {
    const params = new URLSearchParams(query);
    const record = normalizeAttribution(params.get("utm_source"), params.get("utm_campaign"));
    if (!record) return readAttribution(store);
    store.setItem(ATTRIBUTION_SLOT, JSON.stringify(record));
    return record;
  } catch {
    return { source: "", campaign: "" };
  }
}
