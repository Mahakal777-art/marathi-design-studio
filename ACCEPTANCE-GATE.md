# A001–A127 Acceptance Gate

**Gate state: OPEN — NOT CERTIFIED**

## Candidate

- Integration branch: `release/mds-full-launch-candidate`.
- PR #5 targets `release/mds-full-staging`, a staging branch created from `full/v2`; it does not target `full/v2` or `main`.
- Original A001–A127 requirement wording compared with `release/127-acceptance-closure`: 127/127 IDs, zero wording differences.
- `legacy/index.legacy.html` Git blob SHA remains identical to `full/v2`: `ab154020a3b0cd083881b7446d3f5261fc617f29`.

## Acceptance traceability

The candidate register `docs/A001-A127-TRACEABILITY.md` currently records:

| Status | Count |
|---|---:|
| PASS | 92 |
| BLOCKED | 35 |
| FAIL | 0 |
| NOT RUN | 0 |
| **Total** | **127** |

A116 is intentionally BLOCKED until the exact full-candidate SHA is deployed to the staging Pages project and the deployed `/studio.html`, service-worker modules and six poster choices are verified. The separate `go/launch-readiness` preview is not substituted as exact-SHA evidence.

## Fresh candidate verification

- CI run [50042200996](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50042200996) succeeded on code SHA `913a868bb54309476c93f041f57f11a7e00a3f84`.
- Browser smoke: 57 PASS, 0 FAIL, 0 BLOCKED. Includes four studios, 360px/desktop UI, all forms, undo/redo, IndexedDB persistence, PNG/print assertions, information modals, offline shell, six gallery templates, SVG escaping and HD PNG export.
- Node/Worker tests, additive migration policy, fresh local D1 migration replay 0001–0005, atomic offer-event metrics test, preview/production bundle-mode checks and staging workflow YAML parse passed.
- All D1 test runs used disposable Wrangler-local D1; remote preview and production databases were not written.
- The latest candidate head has documentation/evidence updates after the cited successful CI run; exact-head CI and security runs are being revalidated before staging merge.

## Preview release controls

- `.github/workflows/full-staging-preview.yml` triggers only after a push to `release/mds-full-staging`.
- It waits for exact-SHA CI and Security Audit success, checks preview D1 migration 0005 without applying migrations, deploys only the dedicated preview Worker and Pages project, verifies SHA, and rolls back preview resources on verification failure.
- Preview build is `noindex`; preview Worker has `PAYMENTS_ENABLED=false`.
- The staging preview workflow has not yet been executed. The currently live go-branch preview is not the full candidate.

## Production state — incident and current verification

- GitHub Actions run [50042784820](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50042784820), triggered by a push to `full/v2` at SHA `2b0faba31f4f0fdb2603aacb4b02944d72d46cad`, executed the production-candidate workflow.
- It applied the production D1 migration command, deployed the production Worker, wrote the configured production Worker secrets, and deployed Pages project `marathi-design-studio-full`.
- The production candidate smoke passed health, owner access, synthetic offer create/update/public page/QR, payments-disabled behavior and exact-ID cleanup (zero residue). No payment or UTR was created.
- The final 12-point V1 smoke failed because its sitemap assertion expected `https://marathi-design-studio.pages.dev/`, while the deployed production sitemap returned `https://marathi-design-studio-full.pages.dev/`.
- The workflow automatically rolled the Worker back to its prior version. Current Worker health returns SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`, healthy bindings and `payments_enabled=false`.
- Pages did not roll back: deployment `73218022-cc6a-492c-a767-f8a1ef26a6d2` is currently serving SHA `2b0faba31f4f0fdb2603aacb4b02944d72d46cad`, mode production. The Pages/Worker SHA mismatch is an open production incident.
- Current production `/` and `/build-info.json` return HTTP 200; `/posters` and `/posters.html` return HTTP 404. The six-template gallery is not in this deployment.
- Production D1 `mds-prod` has migrations 0001–0005. The run's synthetic offer cleanup reported zero residual offers, assets, business, audit, idempotency or payment-order references for its test IDs.
- No manual production rollback or additional production write was performed. Do not promote the gallery or run another production workflow from `full/v2`; use the isolated staging workflow only.

## Remaining blockers

- 35 A001–A127 rows remain BLOCKED, including A116 pending exact-SHA candidate deployment, physical-device, actual print-to-PDF and two-version service-worker update verification.
- Model #3 live offer CRUD/public-link lifecycle, UPI/UTR pending-to-manual-verification, duplicate UTR and entitlement lifecycle remain unproven end-to-end.
- Commercial/privacy decisions remain open: support contact/SLA, retention/deletion periods, refunds/reversals, final pricing and tax treatment.
- Production is still on the older SHA. Preview verification is not production release approval.

**Definition of complete is not met. A001–A127 certification is NOT GRANTED.**
