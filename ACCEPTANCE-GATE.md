# A001–A127 Acceptance Gate

**Gate state: OPEN — NOT CERTIFIED**

## Current candidate

- Candidate branch: `go/launch-readiness`.
- Candidate SHA: `313ee72b6032ecf441d3d267ab362d0cf804ef30`.
- Original A001–A127 requirement wording: 127/127 IDs compared with `release/127-acceptance-closure`; 0 wording differences.
- `legacy/index.legacy.html`: Git blob SHA matches `full/v2` exactly (`ab154020a3b0cd083881b7446d3f5261fc617f29`).

## Acceptance traceability

The detailed register `docs/A001-A127-TRACEABILITY.md` currently records:

| Status | Count |
|---|---:|
| PASS | 93 |
| BLOCKED | 34 |
| FAIL | 0 |
| NOT RUN | 0 |
| **Total** | **127** |

This supersedes the older 79 PASS / 48 BLOCKED figure in the previous gate summary. The 34 BLOCKED rows remain blocked; no blanket certification is inferred from grouped smoke tests.

## Fresh verification for the current candidate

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

- 34 A001–A127 rows remain BLOCKED; physical-device, actual print-to-PDF and two-version service-worker update checks remain open.
- Model #3 live offer CRUD, valid public-offer lifecycle, UPI/UTR pending-to-manual-verification lifecycle, duplicate UTR and entitlement lifecycle have not been proven end-to-end against production.
- GATE-6/7/8 require current, exact-SHA evidence beyond the local grouped CI and the read-only preview checks above.
- Commercial/privacy owner decisions remain open: support contact/SLA, retention/deletion periods, refunds/reversals, final price and tax treatment.
- Production is still on the older SHA; preview success is not production release approval.

**Definition of complete is not met. A001–A127 certification is NOT GRANTED.**
