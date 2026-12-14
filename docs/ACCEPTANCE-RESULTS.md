# A001–A127 Acceptance Results

**Release state: OPEN — 93/127 independently verified PASS (73.2%)**

Register validation: 127 unique acceptance IDs, A001 through A127. Current detailed traceability totals:

| Status | Count |
|---|---:|
| PASS | 93 |
| FAIL | 0 |
| BLOCKED | 34 |
| NOT RUN | 0 |
| **Total** | **127** |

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
| A116 | Cloudflare Pages root deployment loads all modules | Preview served commit `386f0ed`; 22/22 modules listed in `sw.js` returned HTTP 200; app booted; 0 failed requests; 0 external font requests |
| A118 | No user design data is sent to a backend | Zero non-GET requests while editing business fields |
| A127 | Site-sharing fallback works | With `navigator.share` removed, the control opened the `https://wa.me/?text=…` fallback |

The remaining 34 BLOCKED rows still have no executed evidence. They are physical-device, print/PDF, share-target, theme-reference, migration-failure and browser-API scenarios that no executed test covers yet. No blocked row was promoted without a real run.

**A001–A127 certification remains NOT GRANTED.**
