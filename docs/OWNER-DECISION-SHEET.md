# Owner decision sheet — Marathi Design Studio Model #3

**Status: NOT APPROVED — owner choices intentionally blank.**
**Source reviewed:** feature branch HEAD a6e7947e284f3958baceab246eda83ab153bbfe8
**Customer-facing Privacy/Terms copy was not changed.**

This sheet separates current implementation from choices that require owner approval. It does not choose policy on the owner's behalf.

| Decision | Current implementation | Decision required from owner | Owner decision |
|---|---|---|---|
| **Refund / reversal** | UPI intent/reference is generated; UTR submission remains pending until owner bank-credit verification. The reverse action changes payment status to reversed, revokes entitlement and records payment/audit events. No bank transfer, UPI payout or payment-provider refund API exists in the Worker. The owner UI asks for a reversal/refund reference, but the code only revokes entitlement. | Define eligibility, rejected/duplicate/mistaken UTR, cancellation, outage/non-delivery, approval authority, whether refunds are manual outside the app or require an actual refund integration, and processing timeline. Decide whether the UI should call this operation Reverse / revoke rather than refund. | **Not decided.** |
| **Retention / deletion** | Offer expiry marks the row expired; it does not purge it. Explicit offer deletion cascades to assets, offer event logs and daily metrics. Payment order is retained with offer_id NULL; its payment events and entitlements remain; audit rows are separate. Admin sessions are checked for expiry but no scheduled cleanup was found. Idempotency rows have a 24-hour expiry timestamp but no scheduled cleanup handler was found. Rate-limit rows are opportunistically removed during requests. | Set separate periods for business/offer content, analytics, UTR/payment orders, payment events, entitlements, audit records, admin sessions, idempotency keys, rate-limit rows and Cloudflare operational logs. Decide deletion-request handling, backup retention and accounting/legal exceptions. | **Not decided.** |
| **Customer support contact** | Contact modal says no direct contact facility is available. No support email, phone, ticket endpoint, address or response SLA is exposed in the customer UI. | Choose official support channel, displayed address, coverage hours, response SLA, escalation path and complaint handling. Do not expose a private founder identity or unapproved personal contact detail. | **Not decided.** |
| **Pricing / plan terms** | UI displays ₹99/month and ₹499/year. Worker constants are ₹99 (9,900 paise / 30 days) and ₹499 (49,900 paise / 365 days). Active offer caps are 3 without Pro and 20 with active Pro. No GST/tax calculation or inclusion flag is present in the payment order schema. | Confirm whether prices are final/promotional, GST/tax inclusion, invoice/receipt expectations, cancellation/renewal, grace period, precise Pro benefits/limits and amounts shown at checkout. Confirm public copy matches the plan constants. | **Not decided.** |

## Evidence anchors

- js/core/storage.mjs: editor projects/drafts/photos are persisted through browser IndexedDB; no editor draft/photo upload endpoint was found in the current Worker.
- js/app.mjs:750: Privacy wording describes local draft/photos, public online offers, payment/UTR data, possible analytics and an unspecified retention duration.
- js/app.mjs:751: Terms say refund and retention details are not finalized.
- js/app.mjs:752: Contact wording says there is no direct contact facility.
- index.html:322,326,435-439: business-offer publishing is internet-backed; public visibility is disclosed; prices displayed as ₹99 and ₹499; basic editing is described as free.
- worker/src/index.mjs:155-180: payment creation, UPI intent and UTR submission; UTR does not activate entitlement.
- worker/src/index.mjs:216-251: manual owner verification/rejection/reversal state transitions; reversal revokes entitlement but does not issue a cash refund.
- worker/src/index.mjs:443-448: analytics queue consumer persists page_view, WhatsApp click, share and QR scan events to D1 and updates daily metrics.
- worker/migrations/0001_model3.sql:17-24: financial-record retention comment, payment-order offer reference set NULL on offer deletion, event/entitlement/audit table relationships.
- No scheduled() handler was found in the current Worker source.
- Current live D1 has 0 payment orders, 0 payment events, 0 entitlements, 0 admin sessions and 23 audit events. This is a live zero-row observation, not lifecycle evidence.

## Release constraint

Do not enable commercial payment acceptance or publish final policy claims until the decisions above are approved and the customer-facing terms, backend behaviour and actual operations agree. No decision is preselected here.
