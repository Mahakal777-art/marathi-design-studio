import test from "node:test";
import assert from "node:assert/strict";
import worker, { SITE_CAMPAIGN_NAMES } from "../worker/src/index.mjs";
import { CAMPAIGN_NAMES } from "../js/core/campaigns.mjs";
import { captureAttribution, normalizeAttribution, readAttribution, ATTRIBUTION_SLOT } from "../js/core/attribution.mjs";
import { track, buildEventPayload, TRACKED_EVENTS } from "../js/core/events.mjs";

const VALID_SESSION = "a".repeat(64);

function makeDb({ hits = 1, rows = [], failGrowth = false, activeSession = false } = {}) {
  const log = [];
  return {
    log,
    prepare(sql) {
      const statement = {
        sql,
        args: [],
        bind(...args) { statement.args = args; return statement; },
        async first() {
          log.push({ op: "first", sql, args: statement.args });
          if (sql.startsWith("INSERT INTO rate_limit_buckets")) return { hits };
          if (sql.includes("FROM admin_sessions")) return activeSession ? { active: 1 } : null;
          return null;
        },
        async run() {
          log.push({ op: "run", sql, args: statement.args });
          if (failGrowth && sql.includes("growth_event_daily")) throw new Error("D1_ERROR: no such table");
          return { meta: { changes: 1 } };
        },
        async all() {
          log.push({ op: "all", sql, args: statement.args });
          return { results: rows };
        },
      };
      return statement;
    },
  };
}

function makeEnv(options = {}) {
  return { DB: makeDb(options), RATE_LIMIT_SALT: "test-salt", BUILD_SHA: "test", PAYMENTS_ENABLED: "false" };
}

function postEvent(body, env, { origin = null, contentType = "application/json" } = {}) {
  const headers = { "Content-Type": contentType, "CF-Connecting-IP": "203.0.113.9" };
  if (origin) headers.Origin = origin;
  return worker.fetch(
    new Request("https://marathi-design-studio-full.pages.dev/api/events", {
      method: "POST",
      headers,
      body: typeof body === "string" ? body : JSON.stringify(body),
    }),
    env,
  );
}

function getAdmin(env, token = VALID_SESSION) {
  return worker.fetch(
    new Request("https://marathi-design-studio-full.pages.dev/api/admin/events", {
      method: "GET",
      headers: { Authorization: "Bearer " + token, "CF-Connecting-IP": "203.0.113.9" },
    }),
    env,
  );
}

test("POST /api/events stores one daily counter row and nothing else", async () => {
  const env = makeEnv();
  const response = await postEvent({ name: "studio_open", studio: "biodata", source: "qr", campaign: "shop_counter" }, env);
  assert.equal(response.status, 204);
  assert.equal(await response.text(), "");
  const insert = env.DB.log.find((entry) => entry.sql.startsWith("INSERT INTO growth_event_daily"));
  assert.ok(insert, "counter insert must run");
  assert.match(insert.sql, /ON CONFLICT\(day,event,studio,source,campaign\) DO UPDATE SET count=count\+1/);
  assert.deepEqual(insert.args.slice(1, 5), ["studio_open", "biodata", "qr", "shop_counter"]);
  assert.match(String(insert.args[0]), /^\d{4}-\d{2}-\d{2}$/, "day must be a date, not a visitor id");
  assert.equal(insert.args.length, 6, "no extra column may be written");
});

test("POST /api/events rejects unknown events, fields, studios and content types", async () => {
  assert.equal((await postEvent({ name: "page_view" }, makeEnv())).status, 400);
  assert.equal((await postEvent({ name: "order_submit" }, makeEnv())).status, 400);
  assert.equal((await postEvent({ name: "studio_open", visitor: "abc" }, makeEnv())).status, 400);
  assert.equal((await postEvent({ name: "studio_open", studio: "poster" }, makeEnv())).status, 400);
  assert.equal((await postEvent([{ name: "studio_open" }], makeEnv())).status, 400);
  assert.equal((await postEvent({ name: "studio_open" }, makeEnv(), { contentType: "text/plain" })).status, 400);
  assert.equal((await postEvent('{"name":"studio_open"}', makeEnv(), { origin: "https://evil.example" })).status, 403);
  assert.equal((await postEvent({ name: "x".repeat(2000) }, makeEnv())).status, 413, "oversized body must be refused");
});

test("POST /api/events maps unknown sources and campaigns to other", async () => {
  const env = makeEnv();
  const response = await postEvent({ name: "share_click", studio: "quote", source: "instagram", campaign: "diwali_blast" }, env);
  assert.equal(response.status, 204);
  const insert = env.DB.log.find((entry) => entry.sql.startsWith("INSERT INTO growth_event_daily"));
  assert.deepEqual(insert.args.slice(3, 5), ["other", "other"]);
});

test("POST /api/events stops at the rate limit", async () => {
  const env = makeEnv({ hits: 121 });
  const response = await postEvent({ name: "export_success", studio: "business" }, env);
  assert.equal(response.status, 429);
  assert.equal(env.DB.log.some((entry) => entry.sql.startsWith("INSERT INTO growth_event_daily")), false);
});

test("POST /api/events stores nothing and still answers 204 when the table is missing", async () => {
  const env = makeEnv({ failGrowth: true });
  const response = await postEvent({ name: "export_success", studio: "invitation" }, env);
  assert.equal(response.status, 204);
});

test("GET /api/admin/events requires the owner session", async () => {
  assert.equal((await getAdmin(makeEnv(), "short")).status, 403);
  assert.equal((await getAdmin(makeEnv({ activeSession: false }))).status, 403);
  const unauthorised = await getAdmin(makeEnv());
  assert.match((await unauthorised.json()).error, /session/i);
});

test("GET /api/admin/events returns grouped totals for 30 days", async () => {
  const rows = [
    { event: "studio_open", studio: "biodata", source: "qr", campaign: "shop_counter", total: 4 },
    { event: "export_success", studio: "biodata", source: "qr", campaign: "shop_counter", total: 2 },
    { event: "studio_open", studio: "quote", source: "other", campaign: "other", total: 3 },
  ];
  const response = await getAdmin(makeEnv({ activeSession: true, rows }));
  assert.equal(response.status, 200);
  const body = await response.json();
  assert.equal(body.window_days, 30);
  assert.equal(body.has_data, true);
  assert.deepEqual(body.totals, { studio_open: 7, export_success: 2 });
  assert.equal(body.rows.length, 3);
  assert.equal(body.rows[0].count, 4);
  assert.match(body.from, /^\d{4}-\d{2}-\d{2}$/);
  assert.match(body.to, /^\d{4}-\d{2}-\d{2}$/);
});

test("GET /api/admin/events reports no data separately from zero", async () => {
  const response = await getAdmin(makeEnv({ activeSession: true, rows: [] }));
  const body = await response.json();
  assert.equal(body.has_data, false);
  assert.deepEqual(body.totals, {});
  assert.match(body.note, /not the same as zero/i);
});

test("worker campaign allow-list matches the client allow-list", () => {
  assert.deepEqual([...SITE_CAMPAIGN_NAMES].sort(), [...CAMPAIGN_NAMES].sort());
  assert.equal(SITE_CAMPAIGN_NAMES.length, 6);
});

test("client track sends only allow-listed fields and never throws", () => {
  const sent = [];
  const fetchImpl = (url, options) => { sent.push({ url, options }); return Promise.resolve(new Response(null, { status: 204 })); };
  assert.equal(track("studio_open", { studio: "biodata", attribution: { source: "social", campaign: "general" }, fetchImpl, beaconImpl: null }), true);
  const payload = JSON.parse(sent[0].options.body);
  assert.deepEqual(payload, { name: "studio_open", studio: "biodata", source: "social", campaign: "general" });
  assert.equal(sent[0].options.method, "POST");
  assert.equal(sent[0].options.keepalive, true);
  assert.equal(sent[0].url, "/api/events");
  assert.equal(track("page_view", { fetchImpl, beaconImpl: null }), false);
  assert.equal(track("studio_open", { studio: "unknown", fetchImpl, beaconImpl: null }), true);
  assert.deepEqual(buildEventPayload("studio_open", "unknown", null), { name: "studio_open" });
  assert.deepEqual([...TRACKED_EVENTS], ["studio_open", "export_success", "share_click"]);
});

test("a tracking failure is swallowed and cannot break the caller", async () => {
  const throwing = () => { throw new Error("network down"); };
  assert.doesNotThrow(() => track("export_success", { studio: "quote", fetchImpl: throwing, beaconImpl: null }));
  const rejecting = () => Promise.reject(new Error("offline"));
  assert.equal(track("export_success", { studio: "quote", fetchImpl: rejecting, beaconImpl: null }), true);
  await new Promise((resolve) => setImmediate(resolve));
  assert.doesNotThrow(() => track("export_success", { studio: "quote", fetchImpl: null, beaconImpl: null }), "a missing fetch must not throw");
  const beacons = [];
  const beaconImpl = (url, blob) => { beacons.push({ url, blob }); return true; };
  assert.equal(track("share_click", { studio: "business", attribution: { source: "qr", campaign: "general" }, beaconImpl, fetchImpl: throwing }), true);
  assert.equal(beacons.length, 1, "a beacon must be preferred over fetch");
  assert.equal(beacons[0].url, "/api/events");
  assert.match(String(beacons[0].blob.type), /application\/json/);
  const rejectedBeacon = () => false;
  const sent = [];
  assert.equal(track("studio_open", { studio: "quote", beaconImpl: rejectedBeacon, fetchImpl: (u, o) => { sent.push(o); return Promise.resolve(new Response(null, { status: 204 })); } }), true);
  assert.equal(sent.length, 1, "a refused beacon falls back to fetch");
});

test("attribution keeps only an allow-listed source and campaign in session storage", () => {
  const store = new Map();
  const storage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) };
  assert.deepEqual(captureAttribution("?utm_source=qr&utm_campaign=shop_counter", storage), { source: "qr", campaign: "shop_counter" });
  assert.deepEqual(readAttribution(storage), { source: "qr", campaign: "shop_counter" });
  assert.equal(JSON.parse(store.get(ATTRIBUTION_SLOT)).source, "qr");
  assert.deepEqual(captureAttribution("?utm_source=newsletter&utm_campaign=sale2027", storage), { source: "other", campaign: "other" });
  assert.deepEqual(captureAttribution("", storage), { source: "other", campaign: "other" }, "an empty URL keeps the first touch");
  assert.deepEqual(normalizeAttribution("", ""), null);
  const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
  assert.deepEqual(captureAttribution("?utm_source=qr", broken), { source: "", campaign: "" });
  assert.deepEqual(readAttribution(broken), { source: "", campaign: "" });
});
