# GATE-10 — Owner decision sheet

Repository: Mahakal777-art/marathi-design-studio
Branch: feature/model-3-local-business-offers
Review SHA: a6e7947e284f3958baceab246eda83ab153bbfe8
Status: Decision record prepared. No owner policy decision has been made or silently inferred.

This sheet separates verified application behavior from choices that belong to the owner. Blank decision fields are intentional.

## Verified current behavior

| Area | What the current code does | What it does not do |
|---|---|---|
| Draft projects and studio photos | Saves projects, form content and image blobs through IndexedDB in the browser. If IndexedDB cannot be opened, it falls back to memory storage and warns that data will not persist after the browser closes. | It does not upload ordinary studio drafts or selected studio photos through the application Worker API. |
| External font requests | The page may request Google Fonts and font files from Google origins to render selected typefaces. | The application code does not send the project document or image blob as a font request. |
| Public business offers | On an explicit publish action, business name, owner name, phone, address, opening hours, offer text, expiry and public slug are written to Cloudflare D1 and served through public URLs. | These fields are not private after publication. Anyone with the public link can read them. The selected product/business photo is not included in the published offer. |
| Offer analytics | Public views, WhatsApp clicks, shares and QR-origin visits can be sent to the analytics queue. The queue consumer writes event rows and daily metric counters to D1. | No owner-approved retention period or scheduled analytics purge is configured in the Worker code reviewed here. |
| UPI payment | The Worker creates a UPI intent and a pending payment order. The current Worker constants encode ₹99/30 days and ₹499/365 days. A submitted UTR remains pending. | There is no payment-gateway confirmation webhook or automatic bank reconciliation in this flow. A UTR submission is not proof of payment. |
| Verification and rejection | An authenticated owner can verify a pending order with a UTR, creating the entitlement, or reject a pending order. | A merchant cannot activate their own entitlement merely by entering a UTR. |
| Reversal | The owner can change a verified payment order to the reversed state, revoke its active entitlement, and create payment-event/audit records. | This action does not transfer money back to the payer or invoke a bank/UPI refund API. It is an internal entitlement and ledger reversal, not evidence of a monetary refund. |
| Offer deletion | The offer and business are deleted. Offer poster assets, offer events and daily metrics are configured to cascade with the offer. The payment order's offer_id becomes null rather than deleting the payment order; payment and audit records are separate. | The application does not implement a complete deletion/retention schedule for financial, audit, backup or operational records. |
| Owner support | The Contact modal currently says direct contact is not available in this version. | No customer-facing support email, phone, WhatsApp or ticket endpoint is configured in the reviewed UI. |

Source locations: js/core/storage.mjs, js/core/image-assets.mjs, js/app.mjs (privacy/terms/contact modal and offer API calls), worker/src/index.mjs (PLANS, createPayment, submitUtr, adminPayment, recordEvent, ownerAction, queue consumer), worker/migrations/0001_model3.sql and worker/wrangler.toml.

## Decisions required from the owner

No value below is preselected. Record the chosen policy and its approval date before changing customer-facing wording or payment behavior.

| Decision | Verified current state | Owner decision to record | Implementation / release dependency |
|---|---|---|---|
| Refund and cancellation | The reversal action revokes the entitlement and marks the order reversed. It does not refund money. Terms say refund rules are not finalized. | Define whether refunds are offered; full/partial eligibility; time window; treatment of duplicate/failed payments; cancellation timing; who authorizes and executes a bank/UPI refund; evidence and response deadline. | Before selling subscriptions, either implement and test the approved refund process or explicitly document an approved manual process. Do not label internal reversal as refund. |
| Data retention and deletion | Offer/business records and public analytics are removed/cascaded with offer deletion. Payment orders, UTR/payment events, entitlements and audit rows remain separate. The privacy notice says retention periods are not finalized. | Set a retention duration and deletion trigger for: public offers/business data; page/QR/share analytics; payment reference and UTR; entitlements; audit/security records; service logs and backups. Define the request channel and exceptions for legally required records. | Add retention jobs and deletion evidence where chosen. Update Privacy/Terms only after behavior matches the selected periods and exceptions. |
| Customer support contact | The Contact modal currently states that direct contact is unavailable. | Choose the public support channel(s), monitored address/number, service hours, response target, escalation contact and payment-dispute process. | Add a working customer-facing contact route and verify that messages reach the approved owner-controlled inbox/number before claiming support is available. |
| Pricing and plan terms | UI and Worker currently use ₹99 monthly / 30 days and ₹499 yearly / 365 days. Worker amounts are hard-coded as 9,900 and 49,900 paise. No tax treatment is stated in the current customer text. | Confirm or replace both prices; confirm currency; whether displayed prices include applicable taxes; exact duration/renewal semantics; included features and limits; any trial/discount; cancellation and price-change notice. | If changed, update UI and Worker amounts together, add a single-source pricing test, and verify that the amount shown equals the UPI intent amount and stored order amount. |
| Public business data | Published business name, phone, address, hours and offer copy are public by design. The selected photo is not sent with the public offer. | Confirm the exact required public fields, consent/authorization language, and whether any field should be optional or hidden. | Align publish consent, field validation, public rendering and Privacy notice before release. |
| External font provider | Google Fonts may be requested by the browser. | Confirm whether Google Fonts is acceptable or whether fonts should be bundled locally. | If local-only delivery is required, bundle and test the fonts and remove external font requests. |

### Owner approval record

| Item | Owner decision / approval |
|---|---|
| Refund and cancellation policy | PENDING — owner input required |
| Data retention/deletion schedule | PENDING — owner input required |
| Public support contact and response target | PENDING — owner input required |
| Monthly/yearly pricing and tax treatment | PENDING — owner input required |
| Published business fields and consent | PENDING — owner input required |
| Google Fonts external dependency | PENDING — owner input required |

## GATE-10 release assessment

| Gate | Current result | Evidence / remaining condition |
|---|---|---|
| GATE-6 — idempotency and cleanup | BLOCKED pending live verification | Source fingerprint fix and v4 migration are committed. Live Worker is still on SHA e2fe256630616e0e00c079f38db9859afd42fbaf; D1 reports migrations 1–3 only. Must deploy preview tag, run the single changed-payload probe, query exact D1 identifiers, then exact-ID cleanup and zero-residual check. Do not repeat prior 20-request rounds. |
| GATE-7 — payment lifecycle E2E | BLOCKED | No isolated -e2e Worker/D1/queues are provisioned. The connected account usage model is standard; creating paid resources or changing billing was not authorized. Must use a separate confirmed Free-plan E2E resource set and fake UPI only. |
| GATE-8 — route/asset/browser matrix | IN PROGRESS | Source-derived route audit is in branch CI as a pre-deploy diagnostic; it is expected to report old Worker/runtime mismatch until tag deployment. Strict post-deploy route and Worker SHA audit is in the tag workflow. Actual live matrix artifact is not yet complete. |
| GATE-9 — A001–A127 | COMPLETE — reassessment only | 127/127 exact source requirements, 0 duplicates/missing/wording mismatches; 78 PASS / 46 NOT TESTED / 3 BLOCKED / 0 FAIL. This is not equivalent to 127/127 PASS. |
| GATE-10 — privacy, terms and owner policies | REVIEW COMPLETE; OWNER DECISIONS PENDING | Code behavior and current customer wording are compared above. Refund, retention, support, pricing and selected public-data choices are intentionally not decided by the engineering agent. |

### Release blockers

- P0 — NO-GO: No separately configured production Worker, production D1, production queue/consumer or isolated production deployment is present in the reviewed worker/wrangler.toml. The current Worker and D1 are explicitly the preview platform. Production isolation must be designed and provisioned separately; do not repurpose the preview resources.
- P0 — NO-GO: A production release cannot be authorized while the independent production environment is absent.
- P1: GATE-6 live changed-payload proof, v4 remote migration, D1 post-write verification and exact test-record cleanup remain pending a preview tag deployment.
- P1: GATE-7 E2E lifecycle remains blocked by the lack of an isolated Free-plan E2E environment.
- P1: GATE-8 live route audit must finish against the tag-deployed Worker and Pages proxy; no tag is allowed until current same-SHA CI and Security are green.
- P1: A001–A127 contains 46 NOT TESTED and 3 BLOCKED requirements. The physical-device checklist is separate; those items must not be represented as browser-emulator passes.
- P1 owner approvals: Refund, data retention and support policy require owner decisions before enabling paid customer operations. Pricing and public-data consent also require explicit approval.
- P2: Decide whether fonts remain externally served by Google Fonts or are bundled locally; record the privacy decision.

Decision: NO-GO for production. Preview-only work may continue through the tag workflow after same-SHA CI/Security and the pre-deploy route diagnostic are checked. No production deployment, main merge, paid resource creation or plan change is authorized by this sheet.
