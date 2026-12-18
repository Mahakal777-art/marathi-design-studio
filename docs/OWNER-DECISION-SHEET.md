# MODEL #3 — OWNER DECISIONS & GO-LIVE READINESS

**Project:** Marathi Design Studio  
**Branch:** `feature/model-3-local-business-offers`  
**Reviewed baseline:** `a6e7947e284f3958baceab246eda83ab153bbfe8`  
**Objective:** Minimum-friction launch with transparent customer terms and sustainable solo-founder operations.

**Status: APPROVED FOR FREE PUBLIC LAUNCH — commercial payments remain on HOLD.**

**Owner-confirmed decisions (2026-12-18):**

| Decision | Owner decision |
|---|---|
| **Refund / reversal** | **APPROVED — ₹49 payment is voluntary; no forced purchase or subscription. If a customer requests a refund for the ₹49 purchase, the full ₹49 is to be refunded manually outside the app. Record the refund as complete only after the actual bank/UPI transfer is confirmed. The in-app Reverse / Revoke operation only removes entitlement; it is not a money refund. No automatic refund integration or unsupported processing-time promise is approved.** |
| **Retention / deletion** | **APPROVED — retain business and offer data until the owner deletes it. No automatic time-based deletion is authorized.** |
| **Customer support contact** | **CONFIGURED — Owner-provided customer support contact: mobile 9284769061; email hemant@shivgangaconsulting.in. Publish these exact channels as the official support contact. Do not invent support hours, response SLAs or WhatsApp availability. Commercial payments remain on HOLD until paid pricing/tax terms are separately approved.** |
| **Pricing / plan terms** | **APPROVED — the initial launch period is free. Do not offer paid plans, checkout or subscriptions during this launch period. Any later commercial pricing requires a new owner decision.** |

## 1. Refund and Payment Policy

**Owner-approved decision for the ₹49 purchase (2026-12-18):**

- The ₹49 purchase is voluntary; no forced purchase or subscription.
- When a customer asks for a refund of the ₹49 purchase, refund the full ₹49 manually outside the application.
- Mark the refund as complete only after the actual bank/UPI transfer is confirmed.
- `Reverse / Revoke Entitlement` only cancels entitlement and must never be represented as a completed money refund.
- No automatic refund integration or unsupported processing-time promise is approved.

**Additional payment controls remain in force:**

- Payment is voluntary. No forced subscription or automatic purchase.
- No subscription entitlement is activated merely because a customer submits a UTR.
- Owner verifies actual bank credit before activating paid entitlement.
- Incorrect, duplicate, rejected or unverified UTR submissions remain unapproved.
- Reverse/revoke means entitlement cancellation. It must never be represented as a completed bank refund.
- Any approved refund is processed manually outside the application until a genuine refund integration exists.
- Display the actual refund status honestly.
- Do not promise instant refunds or unsupported processing timelines.
- Do not collect payment when the payment workflow cannot be safely completed.

**Required implementation:**
1. Label the owner action `Reverse / Revoke Entitlement`.
2. Clearly separate entitlement reversal from money refund.
3. Keep payment verification and audit events intact.
4. Never claim that money has been transferred without evidence.

## 2. Data Retention and Deletion

**Owner-approved decision (2026-12-18):**

- Retain stored business and offer data until the owner deletes it.
- Do not apply automatic time-based deletion or expiry cleanup to owner data.
- Provide and verify an owner-controlled deletion path before claiming that owner deletion is available.
- Explain any records that cannot be deleted, if such records are required for security or financial audit; do not silently retain them or claim complete erasure without verification.
- Browser-local drafts and photographs remain subject to browser storage management.
- Do not invent a fixed retention period.

**Required implementation:**
1. Document every stored data category.
2. Identify records requiring financial or security retention.
3. Do not run automatic cleanup against owner business/offer data; separately document any security-only expiry before implementing it.
4. Preserve auditability.
5. Never introduce destructive database cleanup.

## 3. Customer Support

**Status: CONFIGURED (2026-12-18), using owner-supplied channels.**

- Official customer support mobile: **9284769061**.
- Official customer support email: **hemant@shivgangaconsulting.in**.
- These are owner-provided contact details and may be displayed in customer-facing support surfaces.
- Do not imply WhatsApp support unless that number is explicitly configured for WhatsApp.
- Do not invent support hours or response SLAs.
- Commercial payment launch remains on HOLD until paid pricing and tax terms receive a separate owner approval.

**Required implementation:**
1. No fake support email or phone number.
2. No false 24/7 support promise.
3. No unsupported ticketing system.
4. Keep support wording consistent across the application.

## 4. Pricing and Subscription

**Owner-approved decision (2026-12-18): initial launch period is free.**

- Do not offer paid plans, checkout, payment collection or subscriptions during the initial launch period.
- Keep the launch free until the owner makes a later explicit commercial-pricing decision; no end date was supplied.
- Existing ₹99 monthly / ₹499 annual implementation values are not approved launch prices and must not be presented as available plans.
- Do not add unsupported taxes, GST calculations or tax-inclusion claims.
- Do not issue fabricated invoices or receipts.

**Existing implementation to verify:**

| Plan | Current price | Duration |
|---|---:|---:|
| Pro Monthly | ₹99 | 30 days |
| Pro Annual | ₹499 | 365 days |
| Basic | Free | No paid subscription |

The prices above are existing implementation values, not independently approved commercial terms.

**Required implementation:**
1. Verify checkout amount against Worker constants.
2. Verify entitlement duration.
3. Verify subscription cancellation and expiry behaviour.
4. Keep paid checkout disabled until commercial terms are approved.
5. Never activate paid access using an unverified payment reference.

## 5. Technical GO Requirements

The following work can proceed without waiting for commercial policy approval.

- [ ] Existing editor functionality remains operational.
- [ ] All existing templates remain available.
- [ ] Business profile and offer editing work.
- [ ] Offer publishing works.
- [ ] Public offer links work.
- [ ] QR generation and scanning work.
- [ ] WhatsApp sharing works.
- [ ] Mobile layout works at 360px.
- [ ] Marathi text does not clip.
- [ ] Owner authentication and authorization work.
- [ ] Payment verification remains owner-controlled.
- [ ] Reverse/revoke correctly removes entitlement.
- [ ] Audit events remain consistent.
- [ ] Analytics queue producer and consumer work.
- [ ] D1 migrations are verified.
- [ ] Static asset binding works in deployed Worker.
- [ ] Privacy and Terms accurately describe actual behaviour.
- [ ] Existing legacy file remains byte-for-byte unchanged.
- [ ] CI, security and browser tests pass.

## 6. Release Strategy

### GO — Free Public Launch

May proceed when:
- Core editor and publishing functionality pass.
- Public offers work correctly.
- Security and authorization tests pass.
- Privacy and Terms accurately describe the free service.
- No unsupported payment claims are displayed.
- No production security blocker remains.

### HOLD — Commercial Payment Launch

Must remain disabled until:
- Pricing terms are approved.
- Refund/reversal wording is accurate.
- Tax treatment is verified.
- Customer support channel is configured.
- Payment and entitlement lifecycle tests pass.

## 7. Execution Instructions

1. Do not reopen already resolved issues without new evidence.
2. Do not repeat completed audits.
3. Do not create additional branches unnecessarily.
4. Do not rewrite existing acceptance criteria A001–A127.
5. Do not modify `legacy/index.legacy.html`.
6. Do not introduce paid services, unnecessary dependencies or AI APIs.
7. Do not modify production resources without authorization.
8. Execute remaining technical blockers one by one.
9. Run actual tests after each fix.
10. Record commit SHA, test evidence and deployment verification.
11. Do not report PASS without fresh evidence.
12. Keep commercial payment acceptance disabled until its approval gates are satisfied.

## FINAL RELEASE RULE

**Priority: Make the complete Marathi Design Studio usable and launch-ready first.**

Do not hold the entire product hostage to optional subscription functionality.

Free product launch and commercial payment launch are separate release decisions.

No fake compliance claims, no fake refunds, no forced purchases, no unnecessary operational complexity.

## 5. Owner-Accepted Device Risk

**Owner decision (2026-12-18):** The owner reports testing the Preview on a physical Android device and capturing screenshots. iOS was not physically tested. The owner explicitly accepts the residual iOS risk for A068 and A115. This is recorded as `OWNER-ACCEPTED RISK`, not as an iOS test or a technical PASS. The Android screenshots remain owner-held and have not been attached to this repository.

**Owner approval:** Free public launch decisions (retention and initial free pricing) are approved. Support contact is configured with the owner-provided mobile 9284769061 and email hemant@shivgangaconsulting.in. Commercial payment launch remains on HOLD pending separate paid pricing/tax approval.

**Technical execution:** Proceed independently on all authorized GO-ready work.

**Release status:** Free-public-launch GO gate may pass with explicitly owner-accepted A068/A115 risk; commercial payments remain gated.
