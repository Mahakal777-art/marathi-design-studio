# GATE-10 — live-source review and release decision

**Review date:** 2026-12-13 (Asia/Kolkata)
**Repository / branch:** Mahakal777-art/marathi-design-studio / feature/model-3-local-business-offers
**Audited source HEAD:** a6e7947e284f3958baceab246eda83ab153bbfe8
**Decision:** **NO-GO**

## 1. Live deployment, bindings and data

| Surface | Verified live observation | Result |
|---|---|---|
| GitHub branch | Branch API returned exact HEAD a6e7947e284f3958baceab246eda83ab153bbfe8. | PASS |
| Pages Preview deployment | Deployment 58182f0a-1c19-47e5-adcb-b2b366461ac8, unique URL https://58182f0a.marathi-design-studio-preview.pages.dev, branch commit exactly matches the audited HEAD; queued, initialize, clone, build and deploy stages all success. | API deploy PASS; runtime HTTP access not yet verified |
| Pages Preview Worker binding | MDS_PLATFORM → marathi-design-studio-platform. | Config PASS |
| Pages Production Worker binding | Production deployment configuration has no MDS_PLATFORM service binding. | P0 FAIL |
| Worker runtime version | Current Worker version 33, ID e7c6c1e9-6eee-4cce-b560-454ae8416268, deployed 2026-12-12 17:36:31Z, 100% traffic, annotation SHA e2fe256630616e0e00c079f38db9859afd42fbaf. Not the audited feature-branch SHA. | P1 FAIL |
| Worker bindings | ASSETS, DB, ANALYTICS_QUEUE, BUILD_SHA and protected secrets are configured. Secret values were not read. | Config observed |
| Preview D1 | Database mds-model3-preview, UUID ad838324-4b62-46b8-af81-d500471cd72a. Migrations 1–3 only. | P1 FAIL |
| Live idempotency schema | idempotency_keys has scope, key, resource_id, response_json, created_at and expires_at; no request_fingerprint_hash. | P1 FAIL |
| Analytics queues | mds-analytics has one producer and one consumer bound to the Worker and DLQ mds-analytics-dlq. DLQ has no consumer. | Preview config observed |
| Production separation | Only one Worker script, one application D1, one analytics queue/DLQ and one set of Worker bindings were found. The Worker config binds only mds-model3-preview and mds-analytics; there is no independent production Worker/D1/queue/DLQ/secrets set. | P0 FAIL |
| Production route/domain | Pages project production branch is main, but its Production service-binding config is empty. Cloudflare account zone list is empty; no production zone/custom route was found. | P0 FAIL |
| Cloudflare Access | Access API returned access.api.error.not_enabled; Access is not enabled. This does not explain the known Pages HTTP 403. | Observed; 403 cause unresolved |

### Current D1 record state

Read-only Cloudflare D1 queries returned:
- GATE-6 test keys: 0
- GATE-6 test businesses: 0
- GATE-6 test offers: 0
- GATE-6 test poster assets: 0
- related offer_events: 0
- related daily_offer_metrics: 0
- four explicitly preserved GATE-6 publish audit rows: 4
- payment_orders: 0
- payment_events: 0
- payment_entitlements: 0
- admin_sessions: 0
- audit_events total: 23

These queries wrote zero rows. Migration 4 was not applied.

### Preview reachability

Cloudflare records a successful Pages deployment stage for the current HEAD. A previous GitHub-hosted preview request against the stable preview alias returned HTTP 403 for /sw.js during its retry window. BrowserPair's connected Chrome profile currently has no task credits remaining until 2027-01-01 00:00 UTC. Therefore the current unique deployment's root/modules/service binding have not been independently verified in a browser. Deployment API success is not treated as proof of runtime reachability.

## 2. Privacy / Terms checked against code

| Policy topic | Actual code behaviour | Review |
|---|---|---|
| Local drafts and images | Editor projects and image assets use browser IndexedDB. No editor draft/photo upload route was found in the Worker. External Google Fonts may be requested. | Customer statement is consistent with current app code; dynamic network-body capture is still NOT TESTED. |
| Business offers | Offer publishing sends business name, owner, phone, address, hours, headline, description, price/discount/validity/template and expiry to the Worker and stores it in D1. Public offer page displays business/offer content and public link, address, phone/WhatsApp route and QR/share actions. | Public-link disclosure is accurate and necessary. |
| Offer analytics | Fixed event types include page_view, whatsapp_click, share and qr_scan; queue consumer writes event and daily metric rows to D1. | Disclosure of possible event logging is consistent; retention term is not defined. |
| UPI / UTR | Worker creates UPI intent/reference; UTR is stored in a pending order; owner must manually confirm bank credit before verification and entitlement activation. | Existing copy saying UTR is not automatic confirmation is accurate. |
| Offer deletion | Offer assets, offer events and daily metrics cascade with offer deletion. Payment order remains with offer_id set NULL. Payment events and entitlements remain linked to the payment order; audit rows are separate. | Payment/checking rows may remain as the UI says, but no period is specified. |
| Expiry and retention | Offer expiry changes state to expired; it does not automatically delete the row. Rate-limit rows are cleaned opportunistically on incoming limited requests. Idempotency has a 24-hour expiry timestamp; admin sessions are checked for expiry. No scheduled cleanup handler was found. | No complete data-retention schedule exists. |
| Refund/reversal | Reversal changes order state, revokes entitlement and writes events/audit. No money movement or UPI/bank refund call exists in the Worker. | Reverse/revoke is not a cash refund; wording and process need owner decision. |
| Customer support | Contact modal explicitly says there is no direct contact facility; no support address or ticket mechanism exists in customer UI. | Support decision required before paid launch. |
| Price | UI displays ₹99/month and ₹499/year; Worker constants are 9,900 and 49,900 paise for 30 and 365 days. Non-Pro active offer cap is 3; Pro cap is 20. No tax/GST calculation is present in payment order schema. | Price values match code; final rate/tax/plan promise not approved. |

The Privacy and Terms UI were not edited. The actual customer-facing text remains provisional where it already says retention/refund details are not finalized.

## 3. Current prompt gates

| Gate | Status | Evidence |
|---|---|---|
| GATE-6 | BLOCKED | Previous three concurrency rounds and cleanup are evidenced. Source fix and unit regression now bind the key to the validated payload, but the deployed Worker remains version 33 and live D1 lacks migration 4. No live 409/no-write probe has run on the fixed Worker. |
| GATE-7 | BLOCKED | Separate Free-plan E2E environment not provisioned; no live payment/UTR/verification/rejection/reversal/entitlement/queue/DLQ lifecycle proof. |
| GATE-8 | BLOCKED | Route/method/offline source changes and tests exist; Pages API deployment success is recorded, but live preview runtime is not reachable to the hosted runner (known 403), and Worker source SHA is stale. Full Worker/Pages route matrix and browser diagnostics are incomplete. |
| GATE-9 | PASS — reassessment register reconciled | 127/127 IDs; 78 PASS / 46 NOT TESTED / 3 BLOCKED / 0 FAIL; 0 wording mismatches, duplicates, missing or extra rows. This is not blanket product certification. |
| GATE-10 | NO-GO | Live-source review completed. Open P0 and owner policy decisions remain. |

## 4. Open priority items

### P0
- P0-01 — production environment absent. No separate production Worker, D1, queues/DLQ, secrets set, production service binding and route were found. The Pages Production environment has no MDS_PLATFORM service binding. This alone blocks release.

### P1
- P1-01 — current Worker is stale. Version 33 reports SHA e2fe256…, not the feature-branch source SHA.
- P1-02 — migration 4 is not live. The live idempotency table has no request fingerprint column. The current source fix cannot work in the running Worker until migration 4 is applied first.
- P1-03 — live GATE-6 changed-payload probe pending. After tag deploy, prove same-payload replay still works, changed payload returns 409/422 with zero writes, and remove emitted test rows by exact ID while preserving required audits.
- P1-04 — GATE-7 lifecycle E2E blocked. Separate Free-plan E2E resources or explicit account/plan/billing-read authorization needed.
- P1-05 — GATE-8 Pages reachability / response matrix incomplete. Worker and Pages HTTP responses, headers, SHA equality, assets, service-worker update/offline and browser errors remain unverified from an accessible browser.
- P1-06 — CI not green on the audited HEAD at review time. CI run 49024319827 was pending; Security run 49024320035 was in progress. The preceding same-HEAD CI attempt on d2dc565… was cancelled. Pending/cancelled is not PASS.
- P1-07 — commercial/privacy decisions remain unapproved. Refund/reversal, retention periods, official support contact/SLA and final pricing/tax inclusion require owner decisions.
- P1-08 — dynamic no-egress proof missing. Source and IndexedDB show local drafts/photos, but no browser request-body capture verifies all editor workflows end-to-end.

### P2
- P2-01 — 25 NOT TESTED requirements are P2 priority; 21 NOT TESTED and 3 BLOCKED are P1 priority. Per-ID evidence is recorded in docs/acceptance-reassessment/A001-A025.md through A101-A127.md.
- P2-02 — physical device validation. Android/iOS, Chrome/Safari touch and assistive technology remain in docs/acceptance-reassessment/PHYSICAL-DEVICE-CHECKLIST.md.
- P2-03 — visual/date/cache/browser edge cases. Golden theme comparisons, festival date boundary tests, full offline module graph, update transition/cache namespace integration and install/share/clipboard fallbacks need targeted evidence.

## 5. Owner actions

- Complete docs/OWNER-DECISION-SHEET.md with refund/reversal, retention, support and pricing choices. Do not infer or silently pick values.
- Provide a genuinely isolated production Worker/D1/queue/DLQ/secrets/domain/backup environment; do not repurpose the current preview or unrelated resources.
- Provide a confirmed Free-plan E2E account, or explicitly authorize an alternative plan and Billing Read before any isolated E2E resources are created.
- Resolve Pages preview browser access so the live route matrix can be executed.
- Keep the real owner token private; live owner-session verification remains owner-operated.

## 6. Final release decision

**NO-GO.** The missing separate production environment is an open P0 and independently blocks release. GATE-6, GATE-7 and GATE-8 are also open. This review did not change customer-facing Privacy/Terms text, deploy a Worker, apply a D1 migration, create a preview tag, alter Pages Production or merge to main.


## 2026-12-16 — Preview-only reassessment addendum

This addendum records new evidence after the 2026-12-13 historical review above. It does not rewrite that review's findings as if they had been observed on the earlier date, and it does not change the production release decision.

### Exact preview deployment

GitHub Actions [run #148](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/49610055571) completed successfully for feature-branch source SHA `9ea68fe50e92eef8e11fbe5b05f448c749c35960`.

- Preview Worker deployment: `025f5cfa-adcd-4606-b7a7-d788d0377375`; Version 58 `d898f829-42cb-4258-83ea-6b6b388f846b`; 100% of the preview Worker route; exact source SHA `9ea68fe50e92eef8e11fbe5b05f448c749c35960`.
- Pages preview deployment: `e9c15a71-1193-4dc5-b7a6-a22639ce19b5`; preview URL `https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev`; exact same source SHA.
- Worker `/api/health` and Pages `/build-info.json` returned the expected SHA. Worker health reported ASSETS, D1 and analytics bindings present.
- Pages runtime and security-header verification: PASS, zero failures.
- A116 Playwright verification: PASS; 22/22 service-worker modules available, app booted, six business poster choices rendered, zero missing modules, failed requests, page errors, console errors or external font requests.
- Live Worker smoke and Worker/Pages route matrix: PASS; route matrix reported 12 declared API method routes, zero failures, zero blocked checks and exact Worker/Pages SHA equality.
- Required CI and security audit jobs: PASS.

### Preview database and queue observations

- Preview D1 `mds-model3-preview` now records migrations `0001` through `0004`; `idempotency_keys.request_fingerprint_hash` is present.
- The deployed Worker is bound to the preview D1 and `mds-analytics` queue. The Worker version exposes both `fetch` and `queue` handlers; source includes the analytics producer send and queue consumer writes to `offer_events` / `daily_offer_metrics`.
- A bounded synthetic queue probe was executed through the Cloudflare Queues API using a valid-shaped `page_view` message with a nonexistent offer ID. API push succeeded; backlog was 0 before, 1 immediately after push, then 0 after delivery; DLQ backlog remained 0. A read-only D1 query returned zero matching `offer_events` and `daily_offer_metrics` rows. This is evidence of queue drain and the handler's missing-offer no-write behavior. It does **not** verify the Worker app's `ANALYTICS_QUEUE.send` producer route or a valid offer's metric increment. Probe IDs: event `feedc0ffee1234567890abcdef123456`, nonexistent offer `deadbeefdeadbeefdeadbeefdeadbeef`.
- No live synthetic offer, payment order, or UTR was created during this reassessment. Valid QR generation, offer CRUD, UTR lifecycle and owner bank-credit verification remain to be proven by the dedicated isolated E2E test. No bank verification or entitlement activation was attempted.


### Latest exact-SHA preview deployment — workflow run #151

GitHub Actions [run #151](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/49620227505) completed successfully for feature SHA `5f63d5c7c9e3bb76010d37f447d5a260c92172ec`.

- Worker deployment `0db32de2-2254-441c-80fb-5eb60c80990f`; Version 59 `6cc997a1-4b47-4697-b14f-747c8db1a48c`; 100% preview traffic.
- Pages deployment `849b3287-1b46-4306-9067-584fccc1e1bb`; [preview URL](https://849b3287.marathi-design-studio-preview.pages.dev); service binding `MDS_PLATFORM` → preview Worker.
- Worker `/api/health` and Pages `/build-info.json`: HTTP 200 with exact SHA `5f63d5c7c9e3bb76010d37f447d5a260c92172ec`.
- Required CI/browser smoke: PASS; required security audit: PASS; additive migrations, isolated D1 replay, preview D1 migration, Worker and Pages deployment: PASS.
- Pages runtime/security headers: PASS; A116 Playwright: PASS; live Worker smoke: PASS.
- Worker/Pages route matrix: PASS, 65 assets, 12 method routes, zero failures, zero blocked checks and exact SHA equality.
- The Cloudflare Workers API incident was marked resolved at 2026-12-15 18:47 UTC by Cloudflare. The subsequent run #151 deployment completed successfully.

### Acceptance and release decision

- A001–A127 remains 93 PASS / 34 BLOCKED / 0 FAIL / 0 NOT RUN. A116 is supported by the latest run #151 evidence; no additional acceptance ID was promoted in this addendum. Certification remains NOT GRANTED.
- GATE-8's deployed A116, Worker smoke, security-header and route-matrix checks have new PASS evidence, but the broader offline/update/physical-device acceptance is not certified by these checks.
- Production remains **NO-GO**. The Worker and D1 used here are preview resources. No separate production Worker, D1, queues/DLQ, secrets, production Pages service binding, custom domain/route or production backup environment was provisioned. Owner policy decisions (support, retention/deletion, refunds/reversals, pricing and tax treatment) also remain open.
- No main merge, production deployment, production resource creation or production configuration change was performed.


## Addendum — 2026-12-17 current resource and preview verification

This addendum supersedes the earlier snapshot above where it stated that no separate production Worker/D1/queue/Pages service binding existed. The earlier statement was accurate for that snapshot, but is no longer accurate for the current Cloudflare account state.

### Current preview candidate

- Candidate SHA: `313ee72b6032ecf441d3d267ab362d0cf804ef30`.
- Pages preview deployment alias `feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev`: deployment API stage success.
- Pages `/api/health` and Worker `/api/health`: HTTP 200 and report the exact candidate SHA. Worker health reports ASSETS, D1 and analytics healthy; preview payments are enabled.
- Preview D1 `mds-model3-preview`: migrations 0001–0005 and the expected Model 3 application tables are present. Read-only verification queries report zero rows written.
- Preview analytics queue `mds-analytics`: consumer is attached to `marathi-design-studio-platform`, DLQ is `mds-analytics-dlq`, observed backlog is zero.
- Live browser verification on the deployed preview: six gallery cards rendered; seven category filters rendered; hotel filter returned one card; selecting a template opened the editor; SVG text escaping rejected markup injection; mobile viewport had no horizontal overflow; PNG download completed as `poster-diwali.png`.

### Current production isolation

- Pages project `marathi-design-studio-full` remains on production deployment SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`.
- Its current deployment configuration has `MDS_PLATFORM` bound to `marathi-design-studio-platform-prod`.
- The production Worker is a separate script and remains on SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`. Its health endpoint returns HTTP 200 and reports ASSETS, DB and analytics healthy; `payments_enabled=false`.
- Production Worker bindings reference separate `mds-prod` D1 and `mds-prod-analytics` queue. The production queue has a consumer attached to the production Worker and a separate `mds-prod-analytics-dlq`.
- Production D1 migrations 0001–0005 and expected application tables are present. Verification was read-only; zero rows were written.
- Secret values were not read. No production write, deployment, migration, secret change or configuration mutation was performed.

### Fresh CI and acceptance integrity

- PR #4 CI run [50032466207](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50032466207): success; 57 browser scenarios PASS, 0 FAIL, 0 BLOCKED. Includes all six poster gallery templates and export.
- PR #3 CI run [50033400588](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50033400588): success; 56 browser scenarios PASS, 0 FAIL, 0 BLOCKED. It is a separate `full/v2` AdSense/privacy candidate.
- Detailed A001–A127 register on `go/launch-readiness`: 93 PASS / 34 BLOCKED / 0 FAIL / 0 NOT RUN. Original requirement wording was compared across all 127 IDs with `release/127-acceptance-closure`: zero differences. `legacy/index.legacy.html` blob SHA matches `full/v2` exactly.
- The root `ACCEPTANCE-GATE.md` summary was reconciled to 93 PASS / 34 BLOCKED. This does not certify the gate.

### Updated release decision

The prior P0 finding about the absence of separate production Worker/D1/queue resources and a Pages production service binding is superseded by the observations above. However, **production remains NO-GO**: production still serves the older SHA, production payments are disabled, current candidate is only independently exercised on preview, 34 acceptance rows remain BLOCKED, and live Model 3 offer CRUD/payment/UTR/entitlement lifecycle plus the outstanding owner commercial/privacy decisions remain unverified or unresolved. Full production release is not authorized by this evidence.

No A001–A127 requirement wording was changed. No main merge or production deployment was performed.


### Production route confirmation — 2026-12-17

A live read-only browser request against `https://marathi-design-studio-full.pages.dev` returned:
- `/`: HTTP 200.
- `/build-info.json`: HTTP 200, SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`.
- `/api/health`: HTTP 200, same older SHA.
- `/posters.html`: HTTP 404.

The six-template gallery is live and verified on the preview deployment only. It is not yet present on the production Pages project. This is a direct, current production release blocker; no promotion was attempted.
