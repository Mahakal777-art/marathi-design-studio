# Model #3 acceptance matrix

**Feature branch:** `feature/model-3-local-business-offers`  
**State:** preview Worker and Pages deployed from run #227; synthetic monthly/annual UPI checkout and authenticated owner lifecycle passed against disposable Wrangler-local D1. Real bank-credit verification remains owner-controlled; production promotion remains NO-GO.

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
| M309 | Direct UPI intent, configured VPA display/copy, fixed INR prices and unique reference | **Local Worker + disposable D1 checkout PASS for both plans:** monthly ₹99/30 days and annual ₹499/365 days return HTTP 201 with distinct server references; UPI URI has the configured test VPA, exact amount, INR and matching reference; both payment QR endpoints return no-store SVG; D1 independently confirms both orders remain pending/unverified, grant no entitlement, and each writes one created payment event and audit row. Uses fake `merchant@example` locally; no real UPI payment. | Run #227; SHA `047e90b`; `tools/owner-console-local-e2e.py`; disposable Wrangler-local D1; no live payment |
| M310 | UTR submission remains pending; only owner can verify or reverse | **Synthetic local lifecycle PASS:** owner login, Reject, Verify, Reverse/revoke, filters, logout/403 and session revocation; independent D1 confirms rejected/reversed states, payment events, three owner audit events, no entitlement for rejected payment and revoked entitlement after reversal. Combined local E2E report has 42 PASS checks, including M309 checkout. Real receiving-bank credit verification and production owner operation remain manual/unverified. | Run #227; SHA `047e90b`; `tools/owner-console-local-e2e.py`; disposable Wrangler-local D1 only |
| M311 | R2 uploaded-photo persistence and lifecycle | BLOCKED — R2 activation not verified; no multipart upload implementation; local photos are not uploaded |
| M312 | QR generation and scan flow | Preview E2E PASS for valid public-offer QR SVG and pending-payment QR SVG; physical camera scan remains untested | Run #213; public offer and payment QR responses |
| M313 | Worker public deployment and direct HTTPS end-to-end test | **Preview PASS:** Worker and Pages deployed from the same exact SHA; health/bindings, 43 Pages runtime paths, A116, live API/asset smoke and exact-SHA route audit pass. Route audit: 133 Worker + 133 Pages = 266 PASS, 0 failures/0 blocked; 12 method routes and 77 static assets. Production deployment remains separate. | Run #227; SHA `047e90b`; `tools/live-worker-smoke.py`, `tools/route-audit.py` |
| M314 | Owner-facing payment verification UI | **PASS on preview:** Worker `/owner` verified in 31 credential-free Chromium assertions; desktop 1280px and mobile 390px have no horizontal overflow; authentication gate, five filters, verify/reject/reverse controls, noindex/no-store/CSP, invalid-token local rejection, unauthenticated payment API 403/no-store and zero page/console errors all pass. Live bank-credit verification remains owner-controlled and was not performed by CI. | Run #227; SHA `047e90b`; owner browser JSON + desktop/mobile screenshots in preview artifact |
| M315 | Real merchant pilot / willingness-to-pay validation | NOT RUN |

## Owner edit-token recovery

The edit token is generated in the merchant's browser. The Worker stores only its SHA-256 hash. The token is retained in browser local storage for edit requests and is shown once after publication with a copy control. The merchant must save it securely. Clearing browser data, losing the device or using another browser loses edit access; there is no server-side recovery. A token rotation/recovery flow is not part of this MVP.

## Direct UPI payment verification

The Worker accepts a customer-submitted UTR as an unverified claim. Payment stays pending until an owner-only API request verifies the actual credit independently in the bank/UPI account. Customer redirects, screenshots and UTR submission are not proof of payment. No gateway or recurring mandate is used. The Worker-owned `/owner` console is wired to the owner session and payment APIs. CI owner actions use a throwaway local admin token and synthetic local records only; CI never reads a live admin secret or confirms an actual bank credit. M309 checkout testing uses only a fake local VPA (`merchant@example`) against disposable Wrangler-local D1.

## Offline and cache policy

The service worker caches only versioned static application assets and templates. `/api/*` and `/o/*` are network-only. Offer and poster responses use `Cache-Control: no-store`; offline offer creation remains an unpublished local draft.

## Latest Cloudflare preview state inspected — 2026-12-18 (Asia/Kolkata)

- Latest verified preview SHA: `047e90b05397ec59853c768520d2ef96c0d5ffd4`.
- Preview Worker `marathi-design-studio-platform`: `https://marathi-design-studio-platform.patilhemantt.workers.dev`; Worker health exposes the exact latest SHA.
- Pages preview project `marathi-design-studio-preview`: `https://2e8e20e7.marathi-design-studio-preview.pages.dev`; `build-info.json` returns the exact same SHA and `mode=preview`; service binding points to the preview Worker.
- Preview D1 `mds-model3-preview` (ID `ad838324-4b62-46b8-af81-d500471cd72a`): deployment captured Time Travel bookmark `000000e7-00000000-00005144-2215814ef24ad36bbaad0275f4be1183` before the migration gate. Post-deploy migration replay returned `No migrations to apply!`; no pending migration remained.
- Runtime bindings and owner API authorization boundary were checked. Protected secret values were not read.
- Pages runtime/security verification: 43 paths, 0 failures. A116: 24 modules, six poster choices, successful app boot, zero missing modules, failed requests, page errors, console errors or external font requests. M314: 31 deployed Chromium checks passed on desktop/mobile.
- Exact-SHA route audit: 133 Worker + 133 Pages records = 266 PASS; 0 failures/0 blocked; source contains 12 method routes and 77 static assets.
- R2 uploaded-photo persistence remains unimplemented/unverified. Physical QR camera scanning remains untested. Production release remains NO-GO; these preview checks do not promote production.

## Historical preview deployment evidence — workflow run #148

[Historical GitHub Actions run #148](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/49610055571) completed successfully for commit `9ea68fe50e92eef8e11fbe5b05f448c749c35960`.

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
