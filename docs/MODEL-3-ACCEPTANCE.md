# Model #3 acceptance matrix

**Feature branch:** `feature/model-3-local-business-offers`  
**State:** implementation in progress; no end-to-end deployment claim.

| ID | Acceptance criterion | Current state | Evidence |
|---|---|---|---|
| M301 | Six versioned business vertical copy packs | Implemented; test pending CI | `js/business-template-packs.mjs` |
| M302 | Template application preserves merchant identity fields | Implemented; test pending CI | `tools/model3-tests.mjs` |
| M303 | Business Studio publishes an offer with a cryptographic slug | Implemented in source; D1/Worker deploy pending | Worker offer POST route |
| M304 | Public offer page, metadata and generated SVG poster | Implemented in source; hosted test pending | Worker `/o/{slug}` routes |
| M305 | WhatsApp enquiry, link copy and native share | Implemented in source; hosted test pending | Offer page module |
| M306 | Owner edit token is random; only SHA-256 hash stored | Implemented; token recovery explicitly browser-local | `edit_token_hash`, copy-token control |
| M307 | Offer expiry, disable and delete controls | Implemented in source; integration test pending | Worker offer routes |
| M308 | Privacy-minimizing analytics events and idempotent queue consumer | Implemented in source; consumer deployment/test pending | `offer_events`, `daily_offer_metrics` |
| M309 | Direct UPI intent with fixed INR prices and unique reference | Implemented in source; Worker secret/deploy test pending | `createUpiPaymentUri` |
| M310 | UTR submission remains pending; only owner can verify or reverse | Implemented in source; admin secret/deploy test pending | Payment routes and ledger |
| M311 | R2 uploaded-photo persistence and lifecycle | BLOCKED — R2 activation not enabled; local photos are not uploaded |
| M312 | QR generation and scan flow | NOT IMPLEMENTED |
| M313 | Worker public deployment and direct HTTPS end-to-end test | NOT RUN |
| M314 | Owner-facing payment verification UI | NOT IMPLEMENTED; owner-only API route is available after secret configuration |
| M315 | Real merchant pilot / willingness-to-pay validation | NOT RUN |

## Owner edit-token recovery

The edit token is generated randomly in the merchant's browser. The Worker stores only its SHA-256 hash. The browser retains the token in local storage and exposes a copy control after publication. The token must be saved somewhere secure by the merchant. Clearing browser data, losing the device or using another browser loses edit access; there is no server-side token recovery. A replacement token/recovery mechanism is not part of this MVP.

## Offline and network-only routes

The service worker caches only the versioned static app shell and template modules. `/api/*` and `/o/*` are network-only and are not cached. Offline offer creation explicitly remains a local unpublished draft.

Statuses are not promoted until an executable test or independent deployed check exists.
