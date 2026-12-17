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

## Production isolation

- Production Pages remains on SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`.
- Production Worker remains on that older SHA; its health endpoint is healthy and payments are disabled.
- Production uses separate `mds-prod` D1, `mds-prod-analytics` queue and DLQ, and a Production Pages `MDS_PLATFORM` binding to the production Worker.
- Live production `/` and `/build-info.json` return HTTP 200; `/posters.html` returns HTTP 404.
- No production Worker/Pages deployment, D1 write/migration, secret change or resource/configuration mutation was performed.

## Remaining blockers

- 35 A001–A127 rows remain BLOCKED, including A116 pending exact-SHA candidate deployment, physical-device, actual print-to-PDF and two-version service-worker update verification.
- Model #3 live offer CRUD/public-link lifecycle, UPI/UTR pending-to-manual-verification, duplicate UTR and entitlement lifecycle remain unproven end-to-end.
- Commercial/privacy decisions remain open: support contact/SLA, retention/deletion periods, refunds/reversals, final pricing and tax treatment.
- Production is still on the older SHA. Preview verification is not production release approval.

**Definition of complete is not met. A001–A127 certification is NOT GRANTED.**
