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

export function sendEvent(payload, { endpoint = EVENTS_ENDPOINT, fetchImpl = null, beaconImpl = null } = {}) {
  const body = typeof payload === "string" ? payload : JSON.stringify(payload);
  const beacon = beaconImpl || (typeof globalThis.navigator?.sendBeacon === "function"
    ? globalThis.navigator.sendBeacon.bind(globalThis.navigator)
    : null);
  // A beacon is delivered even when the page closes right away, so a visitor who
  // leaves during the request still counts and no request is left aborted.
  if (beacon) {
    try {
      const blob = typeof globalThis.Blob === "function"
        ? new globalThis.Blob([body], { type: "application/json" })
        : body;
      if (beacon(endpoint, blob)) return true;
    } catch {
      // Fall through to fetch.
    }
  }
  const sender = fetchImpl || (typeof globalThis.fetch === "function" ? globalThis.fetch.bind(globalThis) : null);
  if (!sender) return false;
  const request = sender(endpoint, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body,
    keepalive: true,
    credentials: "same-origin",
  });
  if (request && typeof request.catch === "function") request.catch(() => {});
  return true;
}

export function track(name, { studio = "", attribution = null, ...options } = {}) {
  try {
    const payload = buildEventPayload(name, studio, attribution || readAttribution());
    if (!payload) return false;
    return sendEvent(payload, options);
  } catch {
    return false;
  }
}
