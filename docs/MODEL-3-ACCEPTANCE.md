# Model #3 acceptance matrix

**Feature branch:** `feature/model-3-local-business-offers`  
**State:** implementation in progress; no Worker deployment or hosted end-to-end claim.

| ID | Acceptance criterion | Current state | Evidence |
|---|---|---|---|
| M301 | Six versioned business vertical copy packs | Implemented; unit tested in CI | `js/business-template-packs.mjs`, `tools/model3-tests.mjs` |
| M302 | Template application preserves merchant identity fields | Implemented; unit tested in CI | `tools/model3-tests.mjs` |
| M303 | Business Studio publishes an offer with a cryptographic slug | Source implemented; D1-backed Worker runtime test pending | Worker offer POST route |
| M304 | Public offer page, metadata and generated SVG poster | Source implemented; hosted test pending | Worker `/o/{slug}` routes |
| M305 | WhatsApp enquiry, link copy and native share | Source implemented; hosted test pending | `js/offer-page.mjs` |
| M306 | Owner edit token is random; only SHA-256 hash stored; one-time reveal/copy | Source and UI implemented; runtime test pending | `edit_token_hash`, `offerOwnerTokenPanel` |
| M307 | Offer expiry, disable and delete controls | Source implemented; D1-backed runtime test pending | Worker offer routes |
| M308 | Privacy-minimizing analytics events and idempotent queue consumer | Source consumer implemented; Cloudflare queue has no producer/consumer binding yet | `offer_events`, `daily_offer_metrics` |
| M309 | Direct UPI intent, configured VPA display/copy, fixed INR prices and unique reference | Source implemented; Worker secret/deploy test pending | `createUpiPaymentUri`, `PAYMENT_UPI_VPA` |
| M310 | UTR submission remains pending; only owner can verify or reverse | Source implemented; owner secret/deploy test pending | Payment routes and ledger |
| M311 | R2 uploaded-photo persistence and lifecycle | BLOCKED — R2 activation not verified; no multipart upload implementation; local photos are not uploaded |
| M312 | QR generation and scan flow | NOT IMPLEMENTED |
| M313 | Worker public deployment and direct HTTPS end-to-end test | NOT RUN — no Worker deployed |
| M314 | Owner-facing payment verification UI | NOT IMPLEMENTED — protected owner API route only |
| M315 | Real merchant pilot / willingness-to-pay validation | NOT RUN |

## Owner edit-token recovery

The edit token is generated in the merchant's browser. The Worker stores only its SHA-256 hash. The token is retained in browser local storage for edit requests and is shown once after publication with a copy control. The merchant must save it securely. Clearing browser data, losing the device or using another browser loses edit access; there is no server-side recovery. A token rotation/recovery flow is not part of this MVP.

## Direct UPI payment verification

The Worker accepts a customer-submitted UTR as an unverified claim. Payment stays pending until an owner-only API request verifies the actual credit independently in the bank/UPI account. Customer redirects, screenshots and UTR submission are not proof of payment. No gateway or recurring mandate is used. The owner verification API is not yet wired to a UI.

## Offline and cache policy

The service worker caches only versioned static application assets and templates. `/api/*` and `/o/*` are network-only. Offer and poster responses use `Cache-Control: no-store`; offline offer creation remains an unpublished local draft.

## Cloudflare state last inspected

- D1 `mds-model3-preview`: migration version 1 applied, 12 application tables.
- Analytics queues `mds-analytics` and `mds-analytics-dlq`: exist; no producer/consumer binding observed.
- Worker `marathi-design-studio-platform`: not deployed at inspection.
- R2: not yet verified as available/activated.
- Worker secrets: cannot be inspected until the Worker script exists.

Statuses are not promoted until an executable test or independent deployed check exists.
