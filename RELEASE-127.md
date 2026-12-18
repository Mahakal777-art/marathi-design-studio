# RELEASE-127 — Marathi Design Studio

**Release status: INCOMPLETE — not certified for production use.**

Assessment date: 2026-12-11

**Historical snapshot notice:** the 41 PASS / 86 BLOCKED counts below are preserved as the original 2026-12-11 assessment, not as the current acceptance status. The current source of truth is `docs/A001-A127-TRACEABILITY.md` and `ACCEPTANCE-GATE.md`: as of 2026-12-18, **125 PASS / 2 BLOCKED / 0 FAIL / 0 NOT RUN**. Only A068 and A115 remain BLOCKED pending genuine physical Android/iOS device evidence. Latest exact-SHA verification is Preview Release workflow [#244](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50264944094), SHA `f6c6182e1526ceb9ed5560c83bd8b3f9e1e9ac03`.

## Acceptance summary

| Status | Count |
|---|---:|
| PASS | **41** |
| FAIL | **0** |
| BLOCKED | **86** |
| NOT RUN | **0** |
| **Total accounted** | **127** |

**A PASS means the stated source/model-level test executed successfully. It does not imply the complete browser UI, actual IndexedDB, physical device, Cloudflare deployment or pixel-level visual comparison was certified. BLOCKED items were not passed.**

## Test evidence references

- **T01 — `npm test`:** original `tools/verify.mjs` passed; Node built-in test runner passed all 20 tests (0 failures).
- **T02 — Browser test attempt:** Playwright launched the installed system Chromium, but `page.goto(http://127.0.0.1:8765/)` returned `net::ERR_BLOCKED_BY_ADMINISTRATOR`. The application page was never loaded; no downstream browser assertion ran.
- **T03 — Local HTTP smoke test:** `curl -I http://127.0.0.1:8765/` returned HTTP 200 for the root `index.html`.
- **T05 — Cloudflare package integrity/local HTTP smoke:** served the exact `cloudflare-upload/` directory and fetched 26 unique production paths successfully (HTTP 200); followed 19 ES modules; confirmed ZIP root contains `index.html`; confirmed its 25 files and SHA-256 hashes exactly match the folder. ZIP SHA-256: `688f4f9d1bd0978ea2005a73d86fe3b941ecfbadf551b209f434eb9fba6ba765`. This is local package validation, not a Cloudflare-hosted deployment.
- **T04 — Legacy preservation:** SHA-256 for the working-copy `legacy/index.legacy.html` and extracted uploaded baseline both equal `8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374`.
- **UT-01 … UT-20:** ordered subtests in `tools/unit-tests.mjs`; see `TEST-RESULTS.md` for the full descriptions and actual TAP output summary.
- **BT-01:** `tools/browser-tests.py`; runnable with Playwright Chromium against a local or deployed `BASE_URL`, but blocked in this execution environment before the app loaded.

## Detailed traceability matrix

### Baseline and compatibility

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A001 | All current modular files and paths load successfully. | `js/app.mjs; js/core/*; js/studios/*; index.html` | UT-17; npm test; original verifier PASS | **PASS** |
| A002 | All four original modular starter designs remain available. | `js/studios/registry.mjs; js/studios/{quote,biodata,invitation,business}.mjs` | UT-02: all four original starter projects construct and validate | **PASS** |
| A003 | Existing layer selection and z-index rendering work. | `js/core/geometry.mjs; js/core/canvas-renderer.mjs` | UT-07: topmost eligible layer hit-test; UT-14: pointer selection gesture | **PASS** |
| A004 | All four project presets remain valid. | `js/core/project-model.mjs` | UT-05: Square, Story, Portrait and A4 exact dimensions | **PASS** |
| A005 | The original legacy file remains untouched as reference. | `legacy/index.legacy.html` | UT-20: SHA-256 matches uploaded baseline: 8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374 | **PASS** |
| A006 | Legacy localStorage migration preserves all four studios. | `js/core/legacy-migration.mjs; js/core/storage.mjs` | UT-15: conversion creates four studio projects and retains source keys (memory storage adapter) | **PASS** |

### Quote Studio

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A007 | All 12 quote categories appear. | `js/data/legacy-data.mjs; js/app.mjs; index.html` | UT-03: category count = 12 | **PASS** |
| A008 | All original quote library entries remain available. | `js/data/legacy-data.mjs` | UT-04: every migrated quote entry checked against legacy source text | **PASS** |
| A009 | Custom quote editing works up to the original 320-character limit. | `index.html (#qText); js/app.mjs` | BT-01: Playwright workflow blocked before app navigation | **BLOCKED** |
| A010 | Character count updates correctly. | `index.html (#qCount); js/app.mjs` | BT-01: Playwright workflow blocked before app navigation | **BLOCKED** |
| A011 | Sender name and subtitle are retained. | `index.html (#pName, #pSub); js/app.mjs` | BT-01: Playwright workflow blocked before app navigation | **BLOCKED** |
| A012 | Random quote generation works. | `js/app.mjs (randomQuote); js/data/legacy-data.mjs` | BT-01: Playwright workflow blocked before app navigation | **BLOCKED** |
| A013 | Automatic theme mapping works. | `js/data/legacy-data.mjs (CAT_THEME); js/app.mjs` | BT-01: Playwright workflow blocked before app navigation | **BLOCKED** |
| A014 | Quote photograph uploads and can be removed. | `js/core/image-assets.mjs; js/app.mjs; js/core/studio-content.mjs` | BT-01: Playwright upload workflow blocked before app navigation | **BLOCKED** |
| A015 | Circle crop, zoom and photo positioning work. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser visual and interaction verification blocked | **BLOCKED** |
| A016 | Quote data survives reload. | `js/core/storage.mjs; js/app.mjs` | BT-01: IndexedDB reload test blocked before app navigation | **BLOCKED** |

### Biodata Studio

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A017 | Every field in BD_IDS is present. | `js/data/legacy-data.mjs; index.html` | UT-18: every static legacy element ID is retained in modular HTML | **PASS** |
| A018 | All original header selections are retained. | `js/data/legacy-data.mjs; index.html; js/app.mjs` | BT-01: browser interaction blocked before app navigation | **BLOCKED** |
| A019 | Gender selection works. | `index.html (#bdGender); js/app.mjs` | BT-01: browser interaction blocked before app navigation | **BLOCKED** |
| A020 | Sample data matches the legacy reference. | `js/data/legacy-data.mjs (BD_SAMPLE); js/app.mjs` | BT-01: sample-fill UI workflow blocked before app navigation | **BLOCKED** |
| A021 | Clear action preserves header and gender as originally implemented. | `js/app.mjs (bdClear handler)` | BT-01: confirmation and form interaction blocked before app navigation | **BLOCKED** |
| A022 | Photograph upload and removal work. | `js/core/image-assets.mjs; js/app.mjs` | BT-01: browser file-upload workflow blocked before app navigation | **BLOCKED** |
| A023 | Circular and rectangular crop both work. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser visual verification blocked before app navigation | **BLOCKED** |
| A024 | Zoom and positioning work. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser interaction blocked before app navigation | **BLOCKED** |
| A025 | Automatic saving survives reload. | `js/core/storage.mjs; js/app.mjs` | BT-01: IndexedDB browser persistence test blocked | **BLOCKED** |
| A026 | Print preview and PDF workflow work. | `js/core/export.mjs; index.html (print layout)` | BT-01: browser print workflow blocked before app navigation | **BLOCKED** |

### Invitation Studio

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A027 | All eight event types exist. | `js/data/legacy-data.mjs (INV)` | UT-03: invitation type count = 8 | **PASS** |
| A028 | Each event updates its dynamic name labels and placeholders. | `js/data/legacy-data.mjs; js/app.mjs` | BT-01: browser form interaction blocked before app navigation | **BLOCKED** |
| A029 | All original invitation verses are retained. | `js/data/legacy-data.mjs (INV.verses)` | UT-04: original event titles, names and verse lines checked against legacy source | **PASS** |
| A030 | Verse switching works, including single-verse cases. | `js/app.mjs (invVerseNext); js/data/legacy-data.mjs` | BT-01: browser interaction blocked before app navigation | **BLOCKED** |
| A031 | Header, names, date and time render correctly. | `js/studios/invitation.mjs; js/core/studio-content.mjs` | BT-01: browser content and screenshot checks blocked | **BLOCKED** |
| A032 | Venue, host, phone and footer render correctly. | `js/studios/invitation.mjs; js/core/studio-content.mjs` | BT-01: browser content and screenshot checks blocked | **BLOCKED** |
| A033 | Photo upload, zoom, positioning and removal work. | `js/core/image-assets.mjs; js/core/canvas-renderer.mjs` | BT-01: browser image workflow blocked | **BLOCKED** |
| A034 | Initial Story-size behavior is preserved. | `js/app.mjs (switchStudio); js/core/project-model.mjs` | BT-01: browser studio-switch interaction blocked | **BLOCKED** |

### Business Studio

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A035 | All eight business poster categories exist. | `js/data/legacy-data.mjs (BIZ)` | UT-03: business category count = 8 | **PASS** |
| A036 | Original category headlines, badges and accent colours remain. | `js/data/legacy-data.mjs (BIZ)` | UT-04: all category headlines, badges and accent values checked against legacy source | **PASS** |
| A037 | Shop and owner inputs work. | `index.html; js/app.mjs; js/studios/business.mjs` | BT-01: browser form workflow blocked | **BLOCKED** |
| A038 | Headline and description work. | `index.html; js/app.mjs; js/studios/business.mjs` | BT-01: browser form workflow blocked | **BLOCKED** |
| A039 | Badge, price and validity work. | `index.html; js/app.mjs; js/studios/business.mjs` | BT-01: browser form workflow blocked | **BLOCKED** |
| A040 | Phone and address work. | `index.html; js/app.mjs; js/studios/business.mjs` | BT-01: browser form workflow blocked | **BLOCKED** |
| A041 | Product photograph upload and removal work. | `js/core/image-assets.mjs; js/app.mjs` | BT-01: browser image workflow blocked | **BLOCKED** |
| A042 | Image zoom and positioning work. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser image workflow blocked | **BLOCKED** |
| A043 | Business details persist after reload. | `js/core/storage.mjs; js/app.mjs` | BT-01: IndexedDB browser persistence test blocked | **BLOCKED** |

### Themes and shared engine

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A044 | Paithani reference rendering is retained. | `js/core/theme-renderer.mjs` | UT-11 exercises the renderer path; visual comparison with legacy golden screenshot is blocked (BT-01) | **BLOCKED** |
| A045 | Peshwai reference rendering is retained. | `js/core/theme-renderer.mjs` | UT-11 exercises the renderer path; visual comparison with legacy golden screenshot is blocked (BT-01) | **BLOCKED** |
| A046 | Warli reference rendering is retained. | `js/core/theme-renderer.mjs` | UT-11 exercises the renderer path; visual comparison with legacy golden screenshot is blocked (BT-01) | **BLOCKED** |
| A047 | Bhakti reference rendering is retained. | `js/core/theme-renderer.mjs` | UT-11 exercises the renderer path; visual comparison with legacy golden screenshot is blocked (BT-01) | **BLOCKED** |
| A048 | Sahyadri reference rendering is retained. | `js/core/theme-renderer.mjs` | UT-11 exercises the renderer path; visual comparison with legacy golden screenshot is blocked (BT-01) | **BLOCKED** |
| A049 | Photo background and overlay work. | `js/core/theme-renderer.mjs; js/core/canvas-renderer.mjs` | BT-01: browser image background and overlay comparison blocked | **BLOCKED** |
| A050 | Mumbai has a distinct working renderer. | `js/core/theme-renderer.mjs` | UT-11: all seven themes resolve to unique renderer configurations without runtime exceptions | **PASS** |
| A051 | All five original Marathi font choices work. | `index.html; js/data/legacy-data.mjs` | UT-03: five font choices present; actual font fetch/render test blocked (BT-01) | **PASS** |
| A052 | All eight original text colours remain selectable. | `js/data/legacy-data.mjs; js/app.mjs` | UT-03: eight colour options present; browser selection blocked (BT-01) | **PASS** |
| A053 | Font scaling works. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser visual test blocked | **BLOCKED** |
| A054 | Festival stickers can be toggled. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser interaction and pixel test blocked | **BLOCKED** |
| A055 | Watermark can be toggled. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: browser interaction and pixel test blocked | **BLOCKED** |
| A056 | Square and Story formats work. | `js/core/project-model.mjs; js/app.mjs` | UT-05 validates exact Square and Story dimensions; browser output check blocked | **PASS** |
| A057 | Original Portrait and A4 presets remain available. | `js/core/project-model.mjs` | UT-05 validates exact Portrait and A4 dimensions | **PASS** |

### Layer editor

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A058 | Canvas selection selects the topmost eligible layer. | `js/core/geometry.mjs; js/core/canvas-renderer.mjs` | UT-07: z-order hit test; UT-14: pointer selection | **PASS** |
| A059 | Layer-list selection works from keyboard and pointer. | `js/app.mjs (renderLayerList/bindEditorControls)` | BT-01: browser DOM and keyboard workflow blocked | **BLOCKED** |
| A060 | Individual text layers can be dragged. | `js/core/canvas-renderer.mjs` | UT-14: synthetic pointer gesture moves a text layer and commits one gesture | **PASS** |
| A061 | Individual shapes can be dragged. | `js/core/canvas-renderer.mjs` | BT-01: browser shape-drag gesture blocked; synthetic unit test covers text layer only | **BLOCKED** |
| A062 | Images can be dragged independently of photo crop mode. | `js/core/canvas-renderer.mjs` | BT-01: browser image move versus crop-mode workflow blocked | **BLOCKED** |
| A063 | All supported resize handles work. | `js/core/geometry.mjs; js/core/canvas-renderer.mjs` | UT-13 covers southeast handle only; complete eight-handle browser sweep blocked (BT-01) | **BLOCKED** |
| A064 | Text content can be edited. | `js/core/editor-controller.mjs` | UT-08: editor updateLayer text edit | **PASS** |
| A065 | Text styling properties work. | `js/core/editor-controller.mjs; js/app.mjs` | BT-01: browser property-panel interaction blocked | **BLOCKED** |
| A066 | Locked layers cannot be manipulated. | `js/core/editor-controller.mjs; js/core/geometry.mjs` | UT-07 and UT-08: locked layers excluded from hit-test and edits | **PASS** |
| A067 | Hidden layers do not render or receive canvas selection. | `js/core/canvas-renderer.mjs; js/core/geometry.mjs` | UT-07 covers hidden-layer hit testing; visual non-render assertion blocked (BT-01) | **BLOCKED** |
| A068 | Mobile touch operations work. | `js/core/canvas-renderer.mjs; css/app.css` | BT-01: browser touch and physical-device test blocked | **BLOCKED** |
| A069 | Editor changes automatically save. | `js/app.mjs; js/core/storage.mjs` | BT-01: browser IndexedDB auto-save workflow blocked | **BLOCKED** |

### Undo and redo

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A070 | Text changes can be undone and redone. | `js/core/history.mjs; js/core/editor-controller.mjs` | UT-09: deep project snapshot undo/redo includes layer text | **PASS** |
| A071 | Form fields can be undone and redone. | `js/core/history.mjs; js/app.mjs` | UT-09: full project snapshot includes studio form content; UI field event wiring not browser-tested | **PASS** |
| A072 | Theme changes can be undone and redone. | `js/core/history.mjs; js/app.mjs` | UT-09: project design theme restored in undo and redo snapshots | **PASS** |
| A073 | Photo uploads and removals are reversible. | `js/core/history.mjs; js/core/image-assets.mjs` | UT-09: asset references are restored by full project snapshot; actual file upload browser test blocked | **PASS** |
| A074 | Photo zoom and position are reversible. | `js/core/history.mjs; js/core/canvas-renderer.mjs` | UT-09: photo zoom state and layer position restored in snapshots | **PASS** |
| A075 | Layer movement and resizing are reversible. | `js/core/history.mjs; js/core/canvas-renderer.mjs` | UT-09 and UT-14: layer coordinates and dimensions included in history state | **PASS** |
| A076 | Layer additions and deletion are reversible. | `js/core/history.mjs; js/core/editor-controller.mjs` | UT-08 and UT-09: add/delete logic and layer collection snapshots verified | **PASS** |
| A077 | One drag gesture represents one history action. | `js/core/canvas-renderer.mjs; js/app.mjs` | UT-14: one edit-start and one edit-end callback per drag/resize pointer gesture | **PASS** |
| A078 | Undo and redo restore the complete in-memory project state. | `js/core/history.mjs` | UT-09: content, design, asset refs and layer geometry restored in both directions | **PASS** |

### Storage and projects

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A079 | Projects save automatically. | `js/app.mjs; js/core/storage.mjs` | BT-01: real IndexedDB browser auto-save blocked | **BLOCKED** |
| A080 | Multiple projects can be created. | `js/core/storage.mjs; js/app.mjs` | BT-01: real browser project creation workflow blocked | **BLOCKED** |
| A081 | Projects can be reopened correctly. | `js/core/storage.mjs; js/app.mjs` | BT-01: IndexedDB reopen and hydration workflow blocked | **BLOCKED** |
| A082 | Project switching does not discard unsaved work. | `js/app.mjs (flushActiveProject/saveChain)` | BT-01: asynchronous browser switching/persistence test blocked | **BLOCKED** |
| A083 | Images survive reload. | `js/core/storage.mjs; js/core/image-assets.mjs` | BT-01: IndexedDB Blob persistence and reload blocked | **BLOCKED** |
| A084 | Original legacy data migrates into studio projects. | `js/core/legacy-migration.mjs` | UT-15: four migrated projects and representative quote, biodata, invite data and image refs created | **PASS** |
| A085 | Failed migration is safely retryable. | `js/core/legacy-migration.mjs; js/core/storage.mjs` | BT-01: failure/retry transaction test blocked; no real IndexedDB abort was induced | **BLOCKED** |
| A086 | Original legacy storage keys are not deleted by migration. | `js/core/legacy-migration.mjs` | UT-15: ms_state, ms_form and ms_images retained after migration | **PASS** |
| A087 | Deleting one project does not damage another. | `js/core/storage.mjs; js/app.mjs` | UT-16 verifies shared-asset reference logic in memory adapter; IndexedDB transaction path blocked (BT-01) | **BLOCKED** |

### Export and sharing

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A088 | Square PNG output is 1080 × 1080. | `js/core/export.mjs; js/core/canvas-renderer.mjs` | BT-01: actual browser PNG export and image-dimension inspection blocked | **BLOCKED** |
| A089 | Story PNG output is 1080 × 1920. | `js/core/export.mjs; js/core/canvas-renderer.mjs` | BT-01: actual browser PNG export and image-dimension inspection blocked | **BLOCKED** |
| A090 | A4 print workflow produces the correct printable result. | `js/core/export.mjs; css/app.css` | BT-01: browser print/PDF inspection blocked | **BLOCKED** |
| A091 | Export contains the actual canvas artwork. | `js/core/export.mjs; js/core/canvas-renderer.mjs` | BT-01: rendered PNG pixel comparison blocked | **BLOCKED** |
| A092 | Export includes the correct photograph and crop. | `js/core/export.mjs; js/core/canvas-renderer.mjs` | BT-01: uploaded-photo PNG pixel verification blocked | **BLOCKED** |
| A093 | File naming remains studio-specific. | `js/core/export.mjs (projectFileName)` | BT-01: browser download workflow blocked | **BLOCKED** |
| A094 | Web Share API route works with a mocked browser API. | `js/core/export.mjs` | CI Run #240 (50235879977) on `7dc60c49f4001eb2937cfd0672086ef5ca2518ed`: mocked Web Share received Marathi caption and generated PNG File | **PASS** |
| A095 | WhatsApp fallback opens the correct URL. | `js/core/export.mjs` | CI Run #240 (50235879977) on `7dc60c49f4001eb2937cfd0672086ef5ca2518ed`: fallback opened encoded wa.me caption URL and downloaded PNG | **PASS** |
| A096 | Caption copying works. | `js/core/export.mjs` | CI Run #240 (50235879977) on `7dc60c49f4001eb2937cfd0672086ef5ca2518ed`: Clipboard API received complete Marathi caption | **PASS** |
| A097 | Clipboard fallback works. | `js/core/export.mjs` | CI Run #240 (50235879977) on `7dc60c49f4001eb2937cfd0672086ef5ca2518ed`: execCommand copy selected caption in temporary textarea and removed it | **PASS** |
| A098 | Site-sharing control works. | `js/app.mjs; index.html` | BT-01: browser Web Share/WhatsApp site-share workflow blocked | **BLOCKED** |

### Text and visual stability

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A099 | Long Marathi paragraphs wrap correctly. | `js/core/text-layout.mjs` | UT-10: wrapped Marathi paragraph into multiple measured lines | **PASS** |
| A100 | Very long Marathi words are handled. | `js/core/text-layout.mjs` | UT-10: long unbroken string handled through grapheme-safe wrapping | **PASS** |
| A101 | Devanagari conjuncts and combining marks are not split incorrectly. | `js/core/text-layout.mjs` | UT-10: grapheme segmentation preserves क्ष and किं clusters | **PASS** |
| A102 | Multiline content maintains intended spacing. | `js/core/text-layout.mjs; js/core/canvas-renderer.mjs` | BT-01: browser typography and screenshot review blocked | **BLOCKED** |
| A103 | Biodata overflow is surfaced visibly. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: studio-specific browser overflow indicator blocked | **BLOCKED** |
| A104 | Invitation overflow is surfaced visibly. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: studio-specific browser overflow indicator blocked | **BLOCKED** |
| A105 | Business description overflow is surfaced visibly. | `js/core/canvas-renderer.mjs; js/app.mjs` | BT-01: studio-specific browser overflow indicator blocked | **BLOCKED** |
| A106 | No text is silently truncated in a successful export. | `js/core/export.mjs; js/core/canvas-renderer.mjs` | BT-01: end-to-end overflow-to-export block test blocked | **BLOCKED** |
| A107 | Fonts are loaded before layout measurements are finalized. | `index.html; js/core/text-layout.mjs; js/app.mjs` | BT-01: FontFace/document.fonts.ready browser measurement test blocked | **BLOCKED** |

### PWA, accessibility and deployment

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A108 | Static manifest is valid. | `manifest.webmanifest` | UT-19 and original verifier: manifest JSON, start_url, scope and icon checked | **PASS** |
| A109 | Service worker installs successfully. | `sw.js` | BT-01: browser service-worker install lifecycle blocked | **BLOCKED** |
| A110 | Offline application shell opens. | `sw.js` | BT-01: browser offline navigation test blocked | **BLOCKED** |
| A111 | Required imported modules are available offline. | `sw.js` | CI Run #236 (50230847390) on `2cca14301a54f431bcd7e13761266a68936b2190`: fresh cache, 23-module import graph fetched offline with HTTP 200 | **PASS** |
| A112 | Updating the application does not leave mixed-version modules. | `sw.js` | CI Run #236 (50230847390) on `2cca14301a54f431bcd7e13761266a68936b2190`: complete-cache upgrade, old-cache removal, two active tabs, interrupted-install rollback and recovery passed | **PASS** |
| A113 | Unrelated cache namespaces are preserved. | `sw.js` | UT-19; CI Run #236 (50230847390) on `2cca14301a54f431bcd7e13761266a68936b2190`: three unrelated caches preserved while prefix-owned old caches were removed | **PASS** |
| A114 | Keyboard controls work. | `js/app.mjs; js/core/editor-controller.mjs` | BT-01: browser key interaction test blocked | **BLOCKED** |
| A115 | Mobile controls remain accessible. | `index.html; css/app.css; js/core/canvas-renderer.mjs` | BT-01: browser mobile/touch accessibility test blocked | **BLOCKED** |
| A116 | Cloudflare Pages root deployment loads all required modules. | `cloudflare-upload/index.html; js imports; sw.js` | T03 confirms local root server HTTP 200; actual Cloudflare upload and hosted URL not deployed, so blocked | **BLOCKED** |
| A117 | No missing local assets or module imports. | `index.html; js/**; assets/**; sw.js` | UT-17 resolves all source-relative imports and production HTML paths; T05 fetched every packaged path (HTTP 200) and confirmed 19 ES modules resolve | **PASS** |
| A118 | No user design data is sent to an application backend. | `js/app.mjs; js/core/storage.mjs; js/core/image-assets.mjs` | BT-01: browser network-request capture blocked; source contains no app API/backend integration | **BLOCKED** |

### Legacy surrounding features

| ID | Requirement | Source module / file | Test method and evidence | Status |
|---|---|---|---|---|
| A119 | Three-step workflow remains available. | `index.html; js/app.mjs` | BT-01: browser navigation/UI workflow blocked | **BLOCKED** |
| A120 | Festival reminders are correctly scheduled. | `js/app.mjs; js/data/legacy-data.mjs` | BT-01: date-dependent browser behavior not executed | **BLOCKED** |
| A121 | Guides and FAQs remain accessible. | `index.html; css/app.css` | BT-01: browser navigation and content visibility blocked | **BLOCKED** |
| A122 | About, Privacy, Terms and Contact modals work. | `index.html; js/app.mjs` | BT-01: browser modal interaction blocked | **BLOCKED** |
| A123 | Toast notifications work. | `js/app.mjs; css/app.css` | BT-01: browser event feedback blocked | **BLOCKED** |
| A124 | PWA install prompt and dismissal work. | `js/app.mjs; index.html` | BT-01: browser beforeinstallprompt/install workflow blocked | **BLOCKED** |
| A125 | Footer navigation works. | `index.html; js/app.mjs` | BT-01: browser link/modal interaction blocked | **BLOCKED** |
| A126 | Advertising placeholders remain present without falsely claiming a live ad integration. | `index.html; js/app.mjs` | BT-01: browser visibility test blocked; no ad provider integration is configured in source | **BLOCKED** |
| A127 | Site-sharing fallback works. | `js/app.mjs; index.html` | BT-01: browser Web Share / WhatsApp fallback popup test blocked | **BLOCKED** |

## Blocker and certification notes

1. The browser environment prevented local-page navigation even though Chromium launched and the local server returned HTTP 200. The detailed Playwright suite therefore stopped at its navigation prerequisite.
2. The Node migration test uses the `StudioStorage` memory fallback available in Node; it validates migration transformation, project creation and preservation of legacy localStorage keys, but does **not** prove the browser IndexedDB transaction path.
3. Theme renderer paths were executed against a mocked Canvas 2D context. This catches thrown errors and checks theme configuration resolution, but does **not** prove pixel fidelity or typography parity with the legacy screenshots.
4. The Cloudflare folder and ZIP are prepared and locally path-checked, but no Cloudflare account deployment was performed. The Cloudflare-hosted release cannot be marked deployed or production-certified.
5. Physical Android/iOS touch, actual system share sheets, external WhatsApp delivery, browser print/PDF output and true offline/update lifecycle remain unverified.

**Release decision:** the implementation package is a test candidate, not a 127/127 certified release. Do not treat the blocked checks as passed.