# Model #3 acceptance matrix

**Feature branch:** `feature/model-3-local-business-offers`  
**State:** preview Worker deployed and smoke-tested; Model #3 hosted CRUD/UPI E2E and production separation remain open.

| ID | Acceptance criterion | Current state | Evidence |
|---|---|---|---|
| M301 | Six versioned business vertical copy packs | Implemented; unit tested in CI | `js/business-template-packs.mjs`, `tools/model3-tests.mjs` |
| M302 | Template application preserves merchant identity fields | Implemented; unit tested in CI | `tools/model3-tests.mjs` |
| M303 | Business Studio publishes an offer with a cryptographic slug | Source deployed; D1-backed create/edit/delete E2E pending | Worker `/api/offers` POST route; live offer creation not yet exercised |
| M304 | Public offer page, metadata and generated SVG poster | Source deployed; valid offer page/metadata/poster E2E pending | Worker `/o/{slug}` routes; missing-slug response only observed so far |
| M305 | WhatsApp enquiry, link copy and native share | Source deployed; live offer interaction test pending | `js/offer-page.mjs`; no valid public offer interaction run yet |
| M306 | Owner edit token is random; only SHA-256 hash stored; one-time reveal/copy | Source/UI deployed; owner-token lifecycle E2E pending | `edit_token_hash`, `offerOwnerTokenPanel` |
| M307 | Offer expiry, disable and delete controls | Source deployed; full create/edit/disable/delete/expiry E2E pending | Worker offer routes; no valid offer lifecycle has been exercised against live D1 |
| M308 | Privacy-minimizing analytics events and idempotent queue consumer | Producer binding and consumer handler deployed; one synthetic queue message drained to zero backlog with zero DLQ entries and no D1 writes for a nonexistent offer ID. Valid-offer producer-to-metric persistence remains pending | `ANALYTICS_QUEUE`, `queue(batch, env)`, `offer_events`, `daily_offer_metrics`; read-only D1 verification after the queue probe |
| M309 | Direct UPI intent, configured VPA display/copy, fixed INR prices and unique reference | Source deployed; protected `PAYMENT_UPI_VPA` binding observed; valid order/UPI-intent E2E pending | `createUpiPaymentUri`, payment-order route and protected binding; secret value not read |
| M310 | UTR submission remains pending; only owner can verify or reverse | Source deployed; synthetic UTR and owner verify/reverse E2E pending; owner verification UI remains unwired | Payment routes, protected admin API and payment ledger |
| M311 | R2 uploaded-photo persistence and lifecycle | BLOCKED — R2 activation not verified; no multipart upload implementation; local photos are not uploaded |
| M312 | QR generation and scan flow | QR SVG generator plus public-offer/payment QR routes implemented and deployed; valid QR output and physical scan test pending | `createOfferQrSvg`, `/o/{slug}/qr.svg`, `/api/payments/{payment_ref}/qr.svg` |
| M313 | Worker public deployment and direct HTTPS end-to-end test | Preview Worker deployed; direct HTTPS health, asset, owner-console and route-matrix checks PASS on 2026-12-16; production deployment remains absent | Worker Version 59; workflow run #151; `tools/live-worker-smoke.py`, `tools/route-audit.py` |
| M314 | Owner-facing payment verification UI | NOT IMPLEMENTED — protected owner API route only |
| M315 | Real merchant pilot / willingness-to-pay validation | NOT RUN |

## Owner edit-token recovery

The edit token is generated in the merchant's browser. The Worker stores only its SHA-256 hash. The token is retained in browser local storage for edit requests and is shown once after publication with a copy control. The merchant must save it securely. Clearing browser data, losing the device or using another browser loses edit access; there is no server-side recovery. A token rotation/recovery flow is not part of this MVP.

## Direct UPI payment verification

The Worker accepts a customer-submitted UTR as an unverified claim. Payment stays pending until an owner-only API request verifies the actual credit independently in the bank/UPI account. Customer redirects, screenshots and UTR submission are not proof of payment. No gateway or recurring mandate is used. The owner verification API is not yet wired to a UI.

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
