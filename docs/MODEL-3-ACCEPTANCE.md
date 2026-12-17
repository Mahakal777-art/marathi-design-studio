# Model #3 acceptance matrix

**Feature branch:** `feature/model-3-local-business-offers`  
**State:** preview Worker and Pages deployed; synthetic offer, analytics and UPI-pending E2E passed on run #213. Authenticated owner actions and production separation remain open.

| ID | Acceptance criterion | Current state | Evidence |
|---|---|---|---|
| M301 | Six versioned business vertical copy packs | Implemented; unit tested in CI | `js/business-template-packs.mjs`, `tools/model3-tests.mjs` |
| M302 | Template application preserves merchant identity fields | Implemented; unit tested in CI | `tools/model3-tests.mjs` |
| M303 | Business Studio publishes an offer with a cryptographic slug | Preview E2E PASS: synthetic merchant/offer created, 32-hex slug returned, identical idempotent retry returned the original offer, and D1 rows matched the exact business | Run #213; `tools/live-model3-preview-e2e.py` |
| M304 | Public offer page, metadata and generated SVG poster | Preview E2E PASS for public offer page and poster SVG; metadata tags are not independently asserted yet | Run #213; public `/o/{slug}` and `/poster.svg` checks |
| M305 | WhatsApp enquiry, link copy and native share | Source deployed; live offer interaction test pending | `js/offer-page.mjs`; no valid public offer interaction run yet |
| M306 | Owner edit token is random; only SHA-256 hash stored; one-time reveal/copy | Synthetic owner edit token successfully updated the offer and authorized disable/delete; one-time reveal/copy UX is not part of the live E2E | Run #213; owner edit-token API and D1 checks |
| M307 | Offer expiry, disable and delete controls | Preview E2E PASS for disable, unavailable/noindex response and delete/404; natural time-based expiry was not exercised | Run #213; synthetic offer lifecycle checks |
| M308 | Privacy-minimizing analytics events and idempotent queue consumer | Preview E2E PASS: valid-offer `page_view` reached D1 as exactly one event and incremented the daily metric exactly once; atomic local-D1 integration also verifies duplicate and rollback behavior | Run #213; `tools/live-model3-preview-e2e.py`, `tools/test-offer-events-atomic.py` |
| M309 | Direct UPI intent, configured VPA display/copy, fixed INR prices and unique reference | Preview E2E PASS for a ₹99 INR monthly order, configured receiver presence, encoded UPI URI, matching reference/amount/currency and payment QR; annual checkout was not exercised | Run #213; synthetic payment E2E; secret value not read |
| M310 | UTR submission remains pending; only owner can verify or reverse | PASS for synthetic local lifecycle: owner login with throwaway local token, raw admin token not stored, pending payment Reject, pending UTR Verify, Reverse/revoke, status filters, logout/403 and server-session revocation; independent local D1 assertions confirm rejected/reversed states, event/audit rows, no entitlement for rejection and revoked entitlement after reversal. Real receiving-bank credit verification, real customer payment and production owner operation remain untested/manual | Run #225; SHA `7683a783`; `tools/owner-console-local-e2e.py`, `tools/model3-tests.mjs`; disposable Wrangler-local D1 only |
| M311 | R2 uploaded-photo persistence and lifecycle | BLOCKED — R2 activation not verified; no multipart upload implementation; local photos are not uploaded |
| M312 | QR generation and scan flow | Preview E2E PASS for valid public-offer QR SVG and pending-payment QR SVG; physical camera scan remains untested | Run #213; public offer and payment QR responses |
| M313 | Worker public deployment and direct HTTPS end-to-end test | Preview Worker and Pages deployed from the same exact SHA; health, bindings, 43 Pages runtime paths, A116, live API/asset smoke and 77 asset + 12 method-route matrix all PASS; production deployment remains separate | Run #213; SHA `c02ebfc8479dccedf736261d2d5540e84cfaa8a5`; `tools/live-worker-smoke.py`, `tools/route-audit.py` |
| M314 | Owner-facing payment verification UI | PASS on preview: Worker `/owner` login and dashboard wiring verified in 31 credential-free Chromium assertions; desktop 1280px and mobile 390px have no horizontal overflow; authentication gate, five filters, verify/reject/reverse controls, noindex/no-store/CSP, invalid-token local rejection, unauthenticated payment API 403/no-store and zero page/console errors all pass. Valid owner login/actions remain outside this credential-free live check | Run #217; preview SHA `f8b992e`; owner browser JSON + desktop/mobile screenshots in preview artifact |
| M315 | Real merchant pilot / willingness-to-pay validation | NOT RUN |

## Owner edit-token recovery

The edit token is generated in the merchant's browser. The Worker stores only its SHA-256 hash. The token is retained in browser local storage for edit requests and is shown once after publication with a copy control. The merchant must save it securely. Clearing browser data, losing the device or using another browser loses edit access; there is no server-side recovery. A token rotation/recovery flow is not part of this MVP.

## Direct UPI payment verification

The Worker accepts a customer-submitted UTR as an unverified claim. Payment stays pending until an owner-only API request verifies the actual credit independently in the bank/UPI account. Customer redirects, screenshots and UTR submission are not proof of payment. No gateway or recurring mandate is used. The Worker-owned `/owner` console is wired to the owner session and payment APIs. CI does not perform an authenticated owner action because the admin secret must never be read or exposed.

## Offline and cache policy

The service worker caches only versioned static application assets and templates. `/api/*` and `/o/*` are network-only. Offer and poster responses use `Cache-Control: no-store`; offline offer creation remains an unpublished local draft.

## Latest Cloudflare preview state inspected — 2026-12-16 (Asia/Kolkata)

- Preview D1 `mds-model3-preview`: migrations `0001` through `0004` recorded as applied; the idempotency request-fingerprint column is present. This is the preview database, not a separate production database.
- Analytics queues `mds-analytics` and `mds-analytics-dlq`: both exist. The deployed Worker has the `ANALYTICS_QUEUE` producer binding and a `queue(batch, env)` consumer handler. A synthetic Cloudflare Queues API message with a well-formed but nonexistent `offer_id` was accepted; backlog moved 0 → 1 → 0, DLQ backlog remained 0, and read-only D1 checks found no matching event or metric rows. This proves only queue drain/no-write behavior for a missing offer; a valid offer event through the app's `/api/offers/{slug}/events` producer route and incremented metrics remain untested.
- Preview Worker `marathi-design-studio-platform`: Version 59 `6cc997a1-4b47-4697-b14f-747c8db1a48c`, deployment `0db32de2-2254-441c-80fb-5eb60c80990f`, 100% traffic, source SHA `5f63d5c7c9e3bb76010d37f447d5a260c92172ec`.
- Pages preview: `marathi-design-studio-preview`, deployment `849b3287-1b46-4306-9067-584fccc1e1bb`, URL `https://849b3287.marathi-design-studio-preview.pages.dev`, source SHA `5f63d5c7c9e3bb76010d37f447d5a260c92172ec`; service binding `MDS_PLATFORM` points to the preview Worker.
- Worker bindings observed: `ASSETS`, D1 `DB`, `ANALYTICS_QUEUE`, and protected secret bindings `ADMIN_VERIFICATION_TOKEN`, `PAYMENT_UPI_VPA`, `RATE_LIMIT_SALT`. Secret values were not read.
- R2 uploaded-photo persistence remains unimplemented/unverified.
- There is no separately provisioned production Worker/D1/queue/secrets set or production Pages service binding/route. The current deployment is preview-only; production release remains NO-GO.

## Latest preview deployment evidence — workflow run #148

[GitHub Actions run #148](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/49610055571) completed successfully for commit `9ea68fe50e92eef8e11fbe5b05f448c749c35960`.

- Required CI and security audit jobs: PASS.
- Worker and Pages deployment from the same SHA: PASS.
- Worker `/api/health`: HTTP 200, exact SHA, `status=ok`, `assets=true`, `db=true`, `analytics=true`.
- Pages `/build-info.json`: HTTP 200 and exact same SHA.
- Pages runtime/security-header verification: PASS, zero failures.
- Deployed A116 Playwright check: PASS; 22/22 service-worker modules available, app booted, six business poster choices rendered, zero missing modules, failed requests, page errors, console errors or external font requests.
- Live Worker smoke: PASS for static assets, MIME types, owner console, unauthenticated payment-list denial, cache policy and security headers.
- Worker/Pages route matrix: PASS; 12 declared API method routes checked, zero failures, zero blocked checks, exact Worker/Pages SHA match.

The queue probe described above is not a valid-offer analytics test and does not certify the app's analytics producer route or metric increments.
The preview deployment and smoke checks above do not certify live offer creation, a valid payment QR, synthetic UTR lifecycle, owner bank-credit verification, queue-message consumption, or production readiness. No synthetic offer/payment was created during this verification.
