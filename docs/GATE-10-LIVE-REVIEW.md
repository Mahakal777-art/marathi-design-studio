# GATE-10 — MDS full-candidate live-source review

**Decision: NO-GO for Production.**

## Candidate and branch protection

- Integration branch: `release/mds-full-launch-candidate`.
- PR #5 base: `release/mds-full-staging`, branched from `full/v2`.
- PR #3 was merged into `full/v2` at `2b0faba31f4f0fdb2603aacb4b02944d72d46cad`, which triggered production workflow run `50042784820`. PR #5 remains isolated on `release/mds-full-staging`; `main` has not been changed.
- `legacy/index.legacy.html` is byte-identical to `full/v2` (Git blob SHA `ab154020a3b0cd083881b7446d3f5261fc617f29`).
- A001–A127 requirement wording matches `release/127-acceptance-closure` for all 127 IDs with zero wording differences.

## Candidate verification evidence

- CI run [50042200996](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50042200996) succeeded on code SHA `913a868bb54309476c93f041f57f11a7e00a3f84`.
- 57 browser scenarios PASS, 0 FAIL, 0 BLOCKED.
- Node/Worker tests, Worker ASSETS binding regression, additive migration policy, fresh local D1 migrations 0001–0005, atomic event/metric integration, dual production/preview build modes and preview workflow YAML parse passed.
- CI does not certify all A001–A127 requirements.
- Exact current candidate head is receiving a fresh CI/security re-run after documentation-only changes.

## Current Cloudflare resources (read-only review)

### Preview resources

- Current live preview Pages alias: `https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev`, serving the earlier `go/launch-readiness` SHA `313ee72b6032ecf441d3d267ab362d0cf804ef30`, not the full-candidate SHA.
- Its preview Worker `marathi-design-studio-platform` is bound to `mds-model3-preview` and `mds-analytics`; preview D1 migrations 0001–0005 were confirmed by read-only query.
- The full-candidate staging workflow will deploy the exact candidate SHA to the same dedicated MDS preview project and Worker only after exact-SHA CI + security success. It will not apply remote migrations.
- The candidate preview Worker config sets `PAYMENTS_ENABLED=false`; the preview Pages build is `noindex`.
- Candidate preview deployment and exact-SHA live browser verification are pending.

### Production resources

- Production Pages project `marathi-design-studio-full` currently serves SHA `2b0faba31f4f0fdb2603aacb4b02944d72d46cad` (deployment `73218022-cc6a-492c-a767-f8a1ef26a6d2`).
- Production Worker `marathi-design-studio-platform-prod` was automatically rolled back after that workflow failed and currently serves SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`. Its health endpoint is HTTP 200; ASSETS, DB and analytics are healthy; payments are disabled.
- Production Worker binds to separate D1 `mds-prod` (UUID `f5c0b6a8-bfa3-446e-8784-1800bb5dd55a`) and queue `mds-prod-analytics` with separate DLQ `mds-prod-analytics-dlq`.
- Production Pages Production environment has `MDS_PLATFORM` bound to the production Worker.
- Read-only D1 query confirmed production migrations 0001–0005 and expected application tables; zero rows were written.
- Live Production `/` returns HTTP 200 and serves the V1 poster-maker page; `/build-info.json` reports Pages SHA `2b0faba…`; `/posters` and `/posters.html` return HTTP 404. The six-template gallery is not yet in Production.

## Acceptance and release decision

- Candidate traceability: 92 PASS / 35 BLOCKED / 0 FAIL / 0 NOT RUN.
- A116 is BLOCKED until the full-candidate SHA is deployed to staging Pages and independently verified. Previous go-branch preview evidence is not reused as candidate-SHA proof.
- Production payments remain disabled.
- Model #3 live offer CRUD, public-link lifecycle, UPI/UTR verification/rejection/reversal and entitlement lifecycle have not been proven end-to-end.
- Support contact/SLA, data retention/deletion, refunds/reversals, final pricing and tax treatment remain unresolved owner policy decisions.
- Physical-device, actual print-to-PDF and two-version service-worker update acceptance remain open.

**Production remains NO-GO.** The failed workflow changed Production Pages/Worker/D1/secret state as documented in the addendum. No `main` merge occurred; no manual production recovery was performed.


## Addendum — 2026-12-17 production workflow incident

This addendum supersedes earlier statements in this file that Production remained entirely unchanged.

- PR #3 was merged into `full/v2` at `2b0faba31f4f0fdb2603aacb4b02944d72d46cad`. A push-triggered production-candidate workflow then ran as GitHub Actions run [50042784820](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50042784820).
- The workflow applied its production D1 migration step, deployed the production Worker, wrote the configured production Worker secrets, and deployed Pages project `marathi-design-studio-full`.
- Production candidate smoke passed health, owner unauthenticated denial, synthetic offer create/update/public render/QR, payments-disabled behavior and exact-ID cleanup. Cleanup reported zero residue for the synthetic test IDs; no payment order or UTR was created.
- The final V1 smoke failed at the sitemap assertion. The check expected `https://marathi-design-studio.pages.dev/`, but the deployed sitemap returned `https://marathi-design-studio-full.pages.dev/`.
- The workflow automatically restored the previous Worker version. Current production Worker health reports SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`, healthy ASSETS/DB/analytics and payments disabled.
- Pages did not roll back. Current Pages deployment `73218022-cc6a-492c-a767-f8a1ef26a6d2` serves SHA `2b0faba31f4f0fdb2603aacb4b02944d72d46cad` in production mode. Production Pages and Worker therefore currently have different SHAs.
- Current production root returns HTTP 200 and the V1 poster-maker page. `/posters` and `/posters.html` both return HTTP 404. The six-template gallery is not in Production.
- Production D1 `mds-prod` currently reports migrations 0001–0005. The synthetic offer cleanup was successful; no live payment/UTR or entitlement activation occurred.

No manual production rollback or further production write was performed after this workflow. Do not run another production deployment as part of this staging task. All further candidate work must use `release/mds-full-staging` and its preview-only workflow. Production remains NO-GO until the Pages/Worker SHA mismatch is resolved through an explicitly authorized recovery and the candidate passes the complete gates.
