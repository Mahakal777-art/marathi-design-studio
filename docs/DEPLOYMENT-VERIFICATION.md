# Cloudflare Pages Deployment Verification

**Deployment state: PREVIEW DEPLOYED AND HTTP-VERIFIED**  
**Project:** `marathi-design-studio-preview`  
**Preview URL:** https://eb9ec364.marathi-design-studio-preview.pages.dev  
**Deployment ID:** `eb9ec364-d6b2-4932-a8a3-3f05ebf9e885`  
**Source branch:** `release/127-acceptance-closure`  
**Source commit metadata:** `d87fcea7126dd6303acd65cf72f286f703ff1944`  
**Environment:** `preview`  
**Last verified:** 2026-12-11

## Deployment method and limitations

- A new isolated Pages project was created because the connected account had no existing Pages project.
- Git-connected project creation/attachment failed with Cloudflare error `8000011` (Pages Git installation internal issue). The project therefore uses **Direct Upload**, not automatic Git integration.
- The static runtime files were transferred from the immutable GitHub source commit above. The Pages Direct Upload asset store was populated using Wrangler-compatible BLAKE3 asset keys and a root-relative manifest. `_headers` was sent as a deployment configuration part, not stored as a normal static asset.
- The deployment package contains the root app, CSS, manifest, service worker, SVG icon and all JavaScript modules referenced by the application/service worker.
- No custom domain, DNS zone, production deployment, unrelated Worker or D1 database was created, deleted or modified.
- The deployed project has no Functions, D1 or KV runtime binding. A temporary KV namespace was used only to stage package transfer; it is not an application binding.

## Public hosted verification actually performed

The deployment-specific URL was requested over HTTPS. The root page returned HTTP 200 and contained the four studio navigation markers. All required application resources were fetched from the preview origin; `/index.html` redirects to the canonical root and resolves when redirects are followed. The manifest, service worker, CSS, icon and application modules returned successful non-empty responses.

Response security headers observed on the root response:
- Content-Security-Policy
- Strict-Transport-Security
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy

The deployed CSP includes the restrictive directives `default-src 'self'`, `script-src 'self'`, `object-src 'none'` and `frame-ancestors 'none'`. The policy was not weakened to make browser tests pass.

A hosted Playwright run against this preview completed **50 PASS / 0 FAIL / 0 BLOCKED** after two CSP-compatibility corrections were made to a temporary test-harness copy only: A083 no longer used eval-based polling in a second page, and A090 checked decoded print pixels plus the downloaded PNG bytes instead of using `fetch(blob:)` under the restrictive `connect-src` rule. Those two test-harness corrections have not yet been committed into the branch; the hosted run is supplemental evidence, not a substitute for a committed repeatable test run.

The original committed GitHub Actions Run #39 is separately recorded:
https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48805988656
- Node unit tests: 21 PASS / 0 FAIL.
- Grouped browser smoke suite: 50 PASS / 0 FAIL / 0 BLOCKED.
- This CI run used the GitHub-hosted local static server; it is not the hosted preview test.

## Repeatable verification

`tools/deployment-verification.py` re-requests the homepage and every required static runtime path, checks final HTTP status and non-empty bytes, records SHA-256 digests, and asserts the required security headers/CSP directives. The security workflow runs it against the preview URL and stores the JSON report in its Actions artifact under `evidence/security-audit/deployment-verification.json`.

## Remaining limitations

- GitHub-to-Pages automatic source integration is not connected. Deploying future branch commits requires an authorized direct-upload workflow or repair of the Cloudflare Pages Git integration.
- Physical-device Safari/Chrome testing, real browser Save-as-PDF UI, installability on physical devices and update transitions across two different service-worker versions remain manual/unverified.
- A green Pages API deployment status alone is not proof that assets resolve; only the preview URL HTTP and browser checks above establish the observed state.

**Production environment: untouched. Preview environment: deployed. Git source integration: unavailable.**
