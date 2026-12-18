# Implementation Log — Marathi Design Studio

Date: 2026-12-11

## Baseline and preservation

- Extracted the newly uploaded ZIP into a read-only `source/` baseline and a separate writable `work/` copy.
- Kept `legacy/index.legacy.html` unchanged. Its SHA-256 remains `8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374`.
- Kept the original `index1.txt` backup file; it was not deleted or renamed.
- Preserved all four original modular starter studio definitions.

## Implemented modules and behavior

- Added versioned project data and validation, including duplicate-ID and invalid-dimension rejection.
- Added complete in-memory project history snapshots and editor controller callbacks for undo/redo.
- Added IndexedDB storage abstraction for projects, assets and metadata, with an explicit temporary memory fallback when IndexedDB is unavailable.
- Added a one-time legacy localStorage migration for `ms_state`, `ms_form` and `ms_images`. Original localStorage keys are deliberately retained.
- Added reusable image processing and asset caching.
- Migrated quote, invitation, business and biodata catalogs into `js/data/legacy-data.mjs` and studio content builders.
- Added modular theme rendering for five functioning legacy themes, Photo background and a separate Mumbai Marine Drive renderer.
- Added Devanagari grapheme-aware wrapping and overflow reporting.
- Added Canvas layer editing, drag, resize, crop-mode gestures, text properties, visibility, locking and z-order controls.
- Added PNG export, caption generation/copy, Web Share and WhatsApp fallback, plus browser print workflow.
- Added project selection, creation and deletion. Project deletion preserves assets still referenced by other projects.
- Added a static PWA manifest/service worker with an application-owned cache namespace and root navigation fallback.
- Added a Playwright browser regression script and Node built-in unit tests.

## Integration corrections made

- Replaced the old root controller that referenced a missing canvas ID with the controller for the expanded modular HTML (`#preview`).
- Fixed the biodata clear handler so it clears all fields except the legacy-preserved header and gender.
- Added save-chain flushing before project/studio switching to reduce the risk of discarding the previous project's pending save.
- Connected undo/redo replacement snapshots to the active application project object.
- Fixed the service-worker registration timing path when application initialization finishes after the window `load` event.
- Added missing project-delete UI and asset reference-aware deletion.
- Allowed memory fallback storage to save changes within the current session while clearly warning that they are temporary.

## Phase status

| Phase | Status | Evidence / limitation |
|---|---|---|
| 0 — Baseline and regression setup | Partial | Separate baseline preserved; `npm test` passes. Reference screenshots could not be captured because browser navigation is blocked by the host. |
| 1 — Project model and history | Implemented; unit-tested | Model, layer types, validation, history snapshots and editor actions are covered by Node tests. |
| 2 — IndexedDB and legacy migration | Implemented; browser certification blocked | Migration conversion is tested using memory storage; real browser IndexedDB transaction and reload persistence remain unverified. |
| 3 — Theme and Marathi typography | Implemented; visual certification blocked | Theme paths run against mocked Canvas context; pixel-level comparison and real font loading remain unverified. |
| 4 — Four studio parity | Implemented in source; browser certification blocked | Catalog source parity and field-ID parity are tested; interactive forms cannot be exercised in this host. |
| 5 — Professional layer editor | Implemented; logic-tested | Selection, text editing, drag, resize, crop and locking have code-level tests; real mouse/touch browser tests are blocked. |
| 6 — Export and sharing | Implemented in source; browser certification blocked | PNG, captions, share fallback and print workflows are coded; no actual browser download/share/print output was inspected. |
| 7 — PWA and Cloudflare compatibility | Implemented; deployment certification blocked | Manifest, cache ownership and local import paths are tested; service-worker lifecycle and hosted Pages URL were not tested. |
| 8 — 127-point regression certification | Incomplete | 39 PASS, 88 BLOCKED, 0 FAIL, 0 NOT RUN. See `RELEASE-127.md`. |

## Test runs

- `npm test` — passed: original verification and 20/20 Node unit tests.
- `python -m py_compile tools/browser-tests.py` — passed.
- `python tools/browser-tests.py` — blocked at page navigation with `net::ERR_BLOCKED_BY_ADMINISTRATOR`.
- Local HTTP root smoke test — HTTP 200.
- **T05 deployment package smoke — PASS:** 26 unique paths from the actual `cloudflare-upload/` directory fetched with HTTP 200; 19 ES modules followed; ZIP top-level `index.html` verified; 25-file ZIP tree and all file hashes match the folder; ZIP SHA-256 `688f4f9d1bd0978ea2005a73d86fe3b941ecfbadf551b209f434eb9fba6ba765`.

## Remaining work

Run the supplied Playwright suite in an environment that permits local or hosted browser navigation; certify actual IndexedDB, file upload, print/export, share, mobile touch and offline behavior; capture legacy-versus-modular screenshots; then re-run all 127 checks and update statuses only from actual evidence.


## Model #3 implementation batch 1

- Added six versioned Marathi text packs for coaching, food/tiffin, retail/grocery, clothing, salon and repair businesses.
- Added Business Studio offer publishing with cryptographic slugs and a browser-held owner token; Worker stores only the SHA-256 hash.
- Added structured public offer pages with Open Graph/Twitter metadata, WhatsApp enquiry, copy/share controls and generated SVG poster fallback.
- Added offer edit/disable/delete API, expiry, queue-backed event aggregates and privacy-minimal event payloads.
- Added direct UPI order generation, unique references, pending UTR submission and owner-only manual verify/reject/reverse APIs. No payment gateway or automatic activation exists.
- Uploaded Business Studio photos remain local; R2 is not enabled and the public SVG does not include local images.
- QR generation and a merchant-facing owner verification UI remain subsequent acceptance items.
- Added Node-native Model #3 validation tests; the original editor test suite remains enabled.
