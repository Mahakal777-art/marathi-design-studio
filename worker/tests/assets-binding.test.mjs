import assert from "node:assert/strict";
import test from "node:test";
import worker from "../src/index.mjs";

test("GET / fails clearly when the ASSETS binding is missing", async () => {
  const response = await worker.fetch(
    new Request("https://preview.example/"),
    {},
  );

  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), {
    error: "Static assets binding is unavailable.",
  });
});

test("GET / serves index.html through the present ASSETS binding", async () => {
  let requestedPath = null;
  const html = "<!doctype html><html lang=\"mr\"><head><title>MDS</title></head><body>मराठी</body></html>";
  const env = {
    ASSETS: {
      async fetch(request) {
        requestedPath = new URL(request.url).pathname;
        return new Response(html, {
          status: 200,
          headers: { "content-type": "text/html; charset=utf-8" },
        });
      },
    },
  };

  const response = await worker.fetch(
    new Request("https://preview.example/"),
    env,
  );

  assert.equal(requestedPath, "/index.html");
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") || "", /text\/html/i);
  assert.equal(await response.text(), html);
});

test("GET /api/health reports the actual presence of each binding", async () => {
  const request = () => new Request("https://preview.example/api/health");

  const missing = await worker.fetch(request(), { BUILD_SHA: "test-sha" });
  assert.equal(missing.status, 200);
  assert.deepEqual(
    (({ assets, db, analytics }) => ({ assets, db, analytics }))(
      await missing.json(),
    ),
    { assets: false, db: false, analytics: false },
  );

  const present = await worker.fetch(request(), {
    BUILD_SHA: "test-sha",
    ASSETS: { fetch: async () => new Response("ok") },
    DB: {},
    ANALYTICS_QUEUE: {},
  });
  assert.equal(present.status, 200);
  const health = await present.json();
  assert.equal(health.commit_sha, "test-sha");
  assert.equal(health.service, "marathi-design-studio-platform-v2");
  assert.equal(health.assets, true);
  assert.equal(health.db, true);
  assert.equal(health.analytics, true);
});
