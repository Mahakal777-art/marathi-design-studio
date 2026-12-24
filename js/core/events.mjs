// Fire-and-forget growth counters.
// Every path here is guarded: a tracking failure must never break editing,
// download, share or order flows.
import { readAttribution } from "./attribution.mjs";

export const TRACKED_EVENTS = ["studio_open", "export_success", "share_click"];
const TRACKED = new Set(TRACKED_EVENTS);
const STUDIOS = new Set(["quote", "biodata", "invitation", "business"]);
export const EVENTS_ENDPOINT = "/api/events";

export function buildEventPayload(name, studio = "", attribution = null) {
  if (!TRACKED.has(name)) return null;
  const payload = { name };
  if (STUDIOS.has(studio)) payload.studio = studio;
  const source = attribution?.source || "";
  const campaign = attribution?.campaign || "";
  if (source) payload.source = source;
  if (campaign) payload.campaign = campaign;
  return payload;
}

export function track(name, { studio = "", attribution = null, endpoint = EVENTS_ENDPOINT, fetchImpl = null } = {}) {
  try {
    const payload = buildEventPayload(name, studio, attribution || readAttribution());
    if (!payload) return false;
    const sender = fetchImpl || (typeof globalThis.fetch === "function" ? globalThis.fetch.bind(globalThis) : null);
    if (!sender) return false;
    const request = sender(endpoint, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
      keepalive: true,
      credentials: "same-origin",
    });
    if (request && typeof request.catch === "function") request.catch(() => {});
    return true;
  } catch {
    return false;
  }
}
