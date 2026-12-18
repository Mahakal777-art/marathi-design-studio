# A001–A127 Acceptance Results

**Release state: OPEN — 125/127 independently verified PASS (98.4%)**

Register validation: 127 unique acceptance IDs, A001 through A127. Current detailed traceability totals:

| Status | Count |
|---|---:|
| PASS | 125 |
| FAIL | 0 |
| BLOCKED | 2 |
| NOT RUN | 0 |
| **Total** | **127** |

## Latest verification — 2026-12-18

- Current detailed register: **125 PASS / 2 BLOCKED / 0 FAIL / 0 NOT RUN** across 127 requirements. The 25 newly promoted rows are A026, A044–A048, A050, A059, A061–A063, A067, A074, A075, A077, A085, A102–A107, A119, A120 and A124.
- Exact tested code SHA: `f6c6182e1526ceb9ed5560c83bd8b3f9e1e9ac03`; branch: `go/launch-readiness`.
- Local full browser suite on the final test tree: **89 PASS / 0 FAIL / 0 BLOCKED** (`tmp-scratch/pw-4/report.json`). Node suite: **44 PASS / 0 FAIL**; Model 3 suite: **51 PASS / 0 FAIL**.
- Final Preview Release workflow [#244](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50264944094) on final SHA `f6c6182e1526ceb9ed5560c83bd8b3f9e1e9ac03`: **SUCCESS**; required CI browser suite **89 PASS / 0 FAIL / 0 BLOCKED**; Node suite **44 PASS**; Model 3 suite **51 PASS**; authenticated owner-console E2E on disposable local D1 **PASS**; Security Audit **SUCCESS**; Worker and Pages preview deployment **SUCCESS**, with identical Worker/Pages SHA.
- Preview deployment #244: Pages https://c4e51137.marathi-design-studio-preview.pages.dev; Worker https://marathi-design-studio-platform.patilhemantt.workers.dev; Pages runtime 43 paths / 0 failures; deployed A116 24 modules / 0 missing / 0 browser/console errors; M314 deployed owner-console PASS; route audit 77 assets, 12 method routes, 0 failures, `worker_pages_sha_match: true`.
- A026 real Chromium print-to-PDF evidence: print image 1240×1754 pixel-matched exported artwork; print media exposed only `#printArea`; generated PDF had A4 MediaBox 595.92×842.88 pt, 1 page and one embedded 1240×1754 image XObject.
- Theme renderers A044–A048 matched the preserved legacy canvas pixels for square and story sizes; A050 Mumbai rendered distinct non-blank square/story output and changed live canvas pixels.
- Layer, undo/redo and history evidence A059, A061–A063, A067, A074, A075, A077: real pointer/keyboard events, all eight resize handles, hidden-layer pixel/selection checks, one-gesture/one-history action, exact project/pixel restoration.
- Storage recovery A085: real IndexedDB transaction abort on second put left existing project/asset/meta and legacy localStorage keys intact; retry migrated four studios with one valid shared PNG asset; repeat was idempotent.
- Text/visual evidence A102–A107: three rendered line bands matched real layoutText pitch; biodata, invitation and business overflow showed visible warning state/text; all four studios refused overflow export and exported valid PNG after shortening; real font load events preceded canvas measurements at startup and after Kalam switch.
- Legacy workflow evidence A119, A120, A124: full three-step workflow reached real PNG download; controlled-clock festival tests covered exact date, 10-day boundary, 11-day hidden state and year rollover; synthetic beforeinstallprompt acceptance, cancellation, dismissal and reload persistence passed.
- A defect found during Batch 5 was fixed in `js/app.mjs`: autosave completion no longer overwrites an active overflow warning, and `#layerHelp` returns to its default text when overflow clears.
- The one-time isolated live Model 3 CRUD/analytics/UPI-pending E2E job was **SKIPPED** in #244. This run does not establish that live E2E result.
- Remaining BLOCKED rows: **A068** (physical Android/iOS touch operations) and **A115** (physical Android/iOS mobile accessibility controls). Both need genuine authorized physical-device evidence; desktop viewport emulation is not accepted as a substitute. Production remains **NO-GO**.

## Evidence for the 14 newly promoted rows

Branch `feature/model-3-local-business-offers`, commit `386f0ed`, CI run #136 (`49373467083`, success: unit/browser, security audit and preview deploy jobs).

All 13 in-app checks were executed on 2026-12-14 by `tools/acceptance-verify.py` against a local static server (`http://127.0.0.1:8765`) with headless Chromium 1.66. The script asserts each requirement in the real app and stores the observed values in `evidence/acceptance/results.json` (13 PASS, 0 FAIL). A116 was executed by `tools/module-load-check.py` against the deployed preview, which served `build-info.json` commit `386f0ed`.

| ID | Requirement | Observed evidence |
|---|---|---|
| A003 | Layer selection and z-index rendering | Layer selected from the layer list; send-backward changed the canvas render; bring-forward restored it byte-for-byte |
| A007 | All 12 quote categories appear | 12 category chips rendered with their Marathi labels |
| A010 | Character count updates correctly | 320-character textarea value and counter both read 320 |
| A065 | Text styling properties work | Fill colour, alignment and font size each produced a distinct canvas render while the layer was selected |
| A069 | Editor changes save automatically | Save status read `तुमचे सर्व बदल जतन झाले.` and the field returned after reload |
| A079 | Projects save automatically | An edit that was never explicitly saved returned after a full page reload |
| A080 | Multiple projects can be created | Project list grew 2 → 4 with four unique project ids |
| A087 | Deleting one project does not damage another | Second project deleted; the first still opened with its saved name |
| A091 | Export contains the actual canvas artwork | Downloaded PNG: valid signature, IEND chunk, 1080×1080, same size as the live canvas |
| A092 | Export includes the correct photograph and crop | Uploaded photo plus zoom change rendered as a uniform photo region in the exported canvas |
| A098 | Site-sharing control works | Mocked `navigator.share` captured the site URL, title and text |
| A116 | Cloudflare Pages root deployment loads all modules | Run #151 preview SHA `5f63d5c7c9e3bb76010d37f447d5a260c92172ec`; 22/22 service-worker modules loaded; app booted; six business poster choices rendered; zero missing modules, failed requests, page errors, console errors or external font requests |
| A118 | No user design data is sent to a backend | Zero non-GET requests while editing business fields |
| A127 | Site-sharing fallback works | With `navigator.share` removed, the control opened the `https://wa.me/?text=…` fallback |


## Earlier deployed preview evidence — workflow run #148 (2026-12-15)

Workflow run [#148](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/49610055571) completed successfully for branch `feature/model-3-local-business-offers`, commit [`9ea68fe50e92eef8e11fbe5b05f448c749c35960`](https://github.com/Mahakal777-art/marathi-design-studio/commit/9ea68fe50e92eef8e11fbe5b05f448c749c35960).

The run passed the required CI job, security audit, additive-migration checks, isolated local D1 migration replay, preview D1 bookmark, remote preview D1 migration step, Worker deployment, Pages deployment, exact-SHA smoke checks, Pages runtime/security-header verification, deployed A116 browser verification, live Worker smoke, and Worker/Pages route matrix.

### Deployed identities

- Worker deployment: `025f5cfa-adcd-4606-b7a7-d788d0377375`, Version 58 `d898f829-42cb-4258-83ea-6b6b388f846b`, 100% traffic, annotation SHA `9ea68fe50e92eef8e11fbe5b05f448c749c35960`.
- Pages preview deployment: `e9c15a71-1193-4dc5-b7a6-a22639ce19b5`, URL [https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev](https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev), deployment SHA `9ea68fe50e92eef8e11fbe5b05f448c749c35960`.
- Worker and Pages `/api/health` and `/build-info.json` returned the exact expected SHA.

### A116 — deployed Pages module loading and browser boot

Executed by `tools/module-load-check.py` against the exact Pages preview URL above.

| Check | Observed result |
|---|---|
| Expected commit / actual commit | Both `9ea68fe50e92eef8e11fbe5b05f448c749c35960` |
| `build-info.json` / `sw.js` | HTTP 200 / HTTP 200 |
| Modules listed in service worker | 22 |
| Missing modules | 0 |
| Application booted | true |
| Business poster choices rendered | 6 |
| Failed requests | 0 |
| Page errors / console errors | 0 / 0 |
| External font requests | 0 |
| Result | PASS |

Screenshot evidence was captured as `artifacts/a116-preview-business.png` in the run artifact.

### Additional deployed smoke evidence

- `tools/live-worker-smoke.py`: PASS for Worker health, ASSETS/D1/analytics binding availability, homepage/static assets, MIME types, owner console response, unauthenticated payment-list denial, cache policy and root security headers.
- `tools/deployment-verification.py`: PASS; zero failures.
- `tools/route-audit.py`: PASS; 12 declared API method routes checked, zero failures, zero blocked checks; Worker and Pages-proxied Worker SHA matched.
- Required CI and security audit jobs: PASS.

This updates evidence for A116, which was already included in the existing PASS total. It does not promote any additional acceptance ID or change the register totals.


## Historical deployed preview evidence — workflow run #151

[GitHub Actions run #151](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/49620227505) completed successfully for feature branch `feature/model-3-local-business-offers`, exact commit [`5f63d5c7c9e3bb76010d37f447d5a260c92172ec`](https://github.com/Mahakal777-art/marathi-design-studio/commit/5f63d5c7c9e3bb76010d37f447d5a260c92172ec).

- Required CI / unit and browser smoke job: PASS.
- Required security audit: PASS.
- Additive migration gate, isolated local D1 replay, preview D1 bookmark, remote preview D1 migrations, Worker deployment and Pages deployment: PASS.
- Worker deployment `0db32de2-2254-441c-80fb-5eb60c80990f`; Version 59 `6cc997a1-4b47-4697-b14f-747c8db1a48c`; 100% of preview Worker traffic; exact SHA `5f63d5c7c9e3bb76010d37f447d5a260c92172ec`.
- Pages preview deployment `849b3287-1b46-4306-9067-584fccc1e1bb`; URL [https://849b3287.marathi-design-studio-preview.pages.dev](https://849b3287.marathi-design-studio-preview.pages.dev); exact same SHA.
- Worker `/api/health` and Pages `/build-info.json`: HTTP 200 and exact same SHA.
- Pages runtime/security-header verification: PASS.
- A116 Playwright browser check: PASS; 22/22 modules, app booted, six poster choices, zero missing modules, failed requests, page errors, console errors or external font requests.
- Live Worker smoke: PASS.
- Worker/Pages route matrix: PASS; 65 static assets, 12 declared API method routes, zero failures, zero blocked checks, exact Worker/Pages SHA match.
- Deployment evidence artifact: `mds-preview-release-5f63d5c7c9e3bb76010d37f447d5a260c92172ec` (artifact ID `16917153909`).

Historical snapshot at workflow #151: A001–A127 totals were 93 PASS / 34 BLOCKED / 0 FAIL / 0 NOT RUN. This historical snapshot does not represent the current register; see the current 125 PASS / 2 BLOCKED summary at the top of this document.

At that historical snapshot, 34 rows were BLOCKED. The current remaining blockers are only A068 and A115, pending physical Android/iOS evidence.

**A001–A127 certification remains NOT GRANTED.**
