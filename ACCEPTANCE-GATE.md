# A001–A127 Acceptance Gate

**Gate state: OPEN — NOT CERTIFIED**

## Current candidate

- Candidate branch: `go/launch-readiness`.
- Candidate code SHA: `f6c6182e1526ceb9ed5560c83bd8b3f9e1e9ac03` (verified by Preview Release workflow [#244](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50264944094)).
- Original A001–A127 requirement wording: 127/127 IDs compared with `release/127-acceptance-closure`; 0 wording differences.
- `legacy/index.legacy.html`: Git blob SHA matches `full/v2` exactly (`ab154020a3b0cd083881b7446d3f5261fc617f29`).

## Acceptance traceability

The detailed register `docs/A001-A127-TRACEABILITY.md` currently records:

| Status | Count |
|---|---:|
| PASS | 125 |
| OWNER-ACCEPTED RISK | 2 |
| FAIL | 0 |
| NOT RUN | 0 |
| **Total** | **127** |

This supersedes the older 79 PASS / 48 BLOCKED figure in the previous gate summary. A068 and A115 are recorded as OWNER-ACCEPTED RISK, not technical PASS: the owner attests Android Preview testing/screenshots; iOS was not physically tested. No blanket technical certification is inferred.

## Fresh verification for the current candidate

- Preview Release workflow [#244](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50264944094) on exact SHA `f6c6182e1526ceb9ed5560c83bd8b3f9e1e9ac03`: **SUCCESS**. Required CI browser suite **89 PASS / 0 FAIL / 0 BLOCKED**; Node suite **44 PASS**; Model 3 suite **51 PASS**; authenticated owner-console E2E on disposable local D1 **PASS**; Security Audit **SUCCESS**; Worker + Pages preview deployment **SUCCESS** with identical SHA `f6c6182e1526ceb9ed5560c83bd8b3f9e1e9ac03`. Pages runtime: **43 paths / 0 failures**; deployed A116: **24 modules / 0 missing / 0 browser/console errors**; deployed owner-console M314 **PASS**; route audit: **77 assets, 12 method routes, 0 failures**, `worker_pages_sha_match: true`. Pages preview: https://c4e51137.marathi-design-studio-preview.pages.dev; Worker: https://marathi-design-studio-platform.patilhemantt.workers.dev.
- The one-time isolated live Model 3 preview CRUD/analytics/UPI-pending E2E subjob was **SKIPPED** in #244. No live CRUD/analytics/UPI-pending E2E result is claimed from this run.
- Local verification before final CI: browser suite **89 PASS / 0 FAIL / 0 BLOCKED** (`tmp-scratch/pw-4/report.json`), with one demonstrated app defect fixed in `js/app.mjs` (overflow warning preserved across autosave).
- A068 and A115 are no longer BLOCKED in the launch register; they are **OWNER-ACCEPTED RISK**, not technical PASS. Android Preview testing is owner-attested; iOS remains untested. The free-public-launch gate records this explicit risk acceptance.
- Preview Release workflow [#240](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50235879977): **SUCCESS** on exact SHA `7dc60c49f4001eb2937cfd0672086ef5ca2518ed`. Required CI browser suite **64 PASS / 0 FAIL / 0 BLOCKED**; Security Audit **SUCCESS**; Worker + Pages preview deployment **SUCCESS**. A094, A095, A096 and A097 all passed in this run. Pages runtime verification checked 43 paths with 0 failures; deployed A116 module/browser boot passed (24 modules, 0 missing, 0 errors); live Worker API/assets smoke and deployed owner-console check M314 passed.
- Matching preview Worker and Pages for #240: Pages https://5eb6fce2.marathi-design-studio-preview.pages.dev; Worker https://marathi-design-studio-platform.patilhemantt.workers.dev. Route audit checked 77 assets and 12 API method routes with 0 failures and confirmed identical Worker/Pages SHA.
- Preview Release workflow [#237](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50232739479): **SUCCESS** on exact SHA `aaa68d2478e5dc1509904e610cad4b6eca5f0131`. Required CI browser suite **60 PASS / 0 FAIL / 0 BLOCKED**; Security Audit **SUCCESS**; Worker + Pages preview deployment **SUCCESS**. A111, A112 and A113 all passed in this run. Live Worker API/assets smoke and deployed owner-console check M314 passed.
- The one-time isolated Model 3 CRUD/analytics/UPI-pending E2E subjob was **skipped** in #237; no new E2E claim is made from that workflow.
- Matching preview Worker and Pages for #237: Pages https://bfe5eafc.marathi-design-studio-preview.pages.dev; Worker https://marathi-design-studio-platform.patilhemantt.workers.dev. Route audit checked 77 assets and 12 API method routes with 0 failures and confirmed identical Worker/Pages SHA.
- Preview Release workflow #236 [50230847390](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50230847390): **SUCCESS** on exact SHA `2cca14301a54f431bcd7e13761266a68936b2190`. Required CI 60 browser scenarios PASS, 0 FAIL, 0 BLOCKED. Required security audit PASS. A111, A112 and A113 browser scenarios PASS with fresh-cache, import-graph, two-version/interrupted-install and unrelated-cache assertions.
- Matching preview Worker and Pages deployed from `2cca14301a54f431bcd7e13761266a68936b2190`: Pages https://0ca28a8e.marathi-design-studio-preview.pages.dev; Worker https://marathi-design-studio-platform.patilhemantt.workers.dev. Pages runtime verification 43 paths / 0 failures; A116 deployed module/browser boot PASS; Worker/Pages route audit 77 assets, 12 method routes, 0 failures, 0 blockers, identical SHA.

- PR #4 CI run [50032466207](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50032466207): success; 57 browser scenarios PASS, 0 FAIL, 0 BLOCKED. Includes all six poster-gallery templates, category filters, SVG escaping and HD PNG export.
- PR #3 CI run [50033400588](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50033400588): success; 56 browser scenarios PASS, 0 FAIL, 0 BLOCKED. This is a separate `full/v2` AdSense/privacy candidate, not the `go/launch-readiness` candidate.
- Current Pages preview deployment: `313ee72b6032ecf441d3d267ab362d0cf804ef30`; preview root, gallery and Pages-proxied `/api/health` returned HTTP 200.
- Preview Worker `/api/health`: HTTP 200; exact same SHA; ASSETS, D1 and analytics report healthy; payments are enabled in preview.
- Live browser smoke on the preview: all six gallery cards rendered; seven category filters rendered; hotel filter returned one card; editor opened; malicious title text remained escaped in SVG with no injected image; mobile layout had no horizontal overflow; `poster-diwali.png` download completed.
- Preview D1: migrations 0001–0005 present; expected application tables present. Read-only queries wrote zero rows.
- Preview analytics queue: Worker consumer and DLQ configured; observed backlog was zero.

## Production isolation

- Existing Pages production deployment remains SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`.
- Production Worker remains on the same older SHA; its health reports ASSETS, DB and analytics healthy, with payments disabled.
- Production uses separate `mds-prod` D1 and `mds-prod-analytics` queue/DLQ; production Pages deployment configuration has an `MDS_PLATFORM` binding to the production Worker.
- No production deployment, production D1 write, migration, or production resource/configuration change was performed in this verification.

- Live production route check: `https://marathi-design-studio-full.pages.dev/` returns HTTP 200 and `/build-info.json` reports SHA `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`; `/posters.html` returns HTTP 404. The six-template gallery is therefore verified on preview, not live on production.

## Remaining release blockers

- Exactly **2** A001–A127 rows are **OWNER-ACCEPTED RISK**: **A068** and **A115**. The other 125 rows remain PASS. This does not claim iOS testing or technical PASS for those two criteria.
- Model #3 live offer CRUD, valid public-offer lifecycle, UPI/UTR pending-to-manual-verification lifecycle, duplicate UTR and entitlement lifecycle have not been proven end-to-end against production.
- GATE-6/7/8 require current, exact-SHA evidence beyond the local grouped CI and the read-only preview checks above.
- Owner decisions recorded for free launch: retain data until owner deletion; initial launch is free. No assistant WhatsApp/email exists and the official support contact remains unconfigured. Commercial payments remain HOLD until official support contact and paid pricing/tax terms are approved.
- Production is still on the older SHA; preview success is not production release approval.

**Free-public-launch GO is evaluated separately from A001–A127 technical certification and commercial payment approval. A068/A115 remain owner-accepted risks, not technical PASS; commercial payments remain HOLD.**
