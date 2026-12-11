# File Change Register

## Modified existing files

| File | Change |
|---|---|
| `index.html` | Expanded Marathi studio UI, project manager, editor controls, forms, output controls and project deletion control. |
| `css/app.css` | Responsive project manager/editor layout and new editor UI styling. |
| `js/app.mjs` | Modular application controller integration, IndexedDB initialization, legacy migration, studio form bindings, project switching, save queue, history, editor controls, export/share/print and legacy surrounding interactions. |
| `js/core/project-model.mjs` | Versioned project model, layer factories, validation and document presets. |
| `js/core/geometry.mjs` | Layer geometry, hit testing, selection and resize-handle utilities. |
| `js/core/canvas-renderer.mjs` | Modular Canvas rendering, image layers, Marathi text layout, selection, pointer drag/resize/crop and overflow tracking. |
| `js/studios/quote.mjs` | Retained original quote starter; studio content is integrated through the shared studio content model. |
| `js/studios/biodata.mjs` | Retained original biodata starter; shared studio content integration. |
| `js/studios/invitation.mjs` | Retained original invitation starter; shared studio content integration. |
| `js/studios/business.mjs` | Retained original business starter; shared studio content integration. |
| `js/studios/registry.mjs` | Existing modular studio registry retained as the starter-design registry. |
| `sw.js` | Versioned app-owned cache namespace, full runtime module precache, navigation network-first/offline fallback and safe cache cleanup. |
| `manifest.webmanifest` | PWA metadata and theme color aligned to the modular UI. |
| `_headers` | Security headers and same-origin asset cache headers. |

## New files

| File | Purpose |
|---|---|
| `js/core/editor-controller.mjs` | Layer editing orchestration, mutation, selection, locking, visibility, ordering and history integration. |
| `js/core/export.mjs` | PNG export, filenames, captions, Web Share, WhatsApp fallback, clipboard and print workflow. |
| `js/core/history.mjs` | Bounded full-project undo/redo snapshots. |
| `js/core/image-assets.mjs` | Image validation, resize/JPEG processing, Data URL conversion and asset image cache. |
| `js/core/legacy-migration.mjs` | One-time legacy `localStorage` to project/asset migration without deleting original keys. |
| `js/core/storage.mjs` | IndexedDB project, asset and metadata persistence, plus in-memory fallback. |
| `js/core/studio-content.mjs` | Four studio forms, content binding and layer generation. |
| `js/core/text-layout.mjs` | Devanagari grapheme-safe wrapping, fit measurement and overflow reporting. |
| `js/core/theme-renderer.mjs` | Procedural theme backgrounds and decoration primitives, including the completed Mumbai renderer. |
| `js/data/legacy-data.mjs` | Legacy quote, event, business, biodata and design-option catalog data. |
| `tools/unit-tests.mjs` | Node built-in unit tests. |
| `tools/browser-tests.py` | Playwright browser interaction suite. |
| `package.json` | Local test scripts; no application build dependency. |
| `package-lock.json` | Minimal dependency-free npm lockfile. |
| `cloudflare-upload/` | Production static deployment root. |
| `cloudflare-upload.zip` | Top-level static deployment ZIP. |
| `RELEASE-127.md` | Requirement-by-requirement acceptance report. |
| `IMPLEMENTATION-LOG.md` | Implementation phases and current completion status. |
| `DEPLOYMENT-GUIDE.md` | Cloudflare Pages Direct Upload instructions. |
| `TEST-RESULTS.md` | Actual test commands and results. |
| `FILE-CHANGE-REGISTER.md` | This register. |
| `KNOWN-LIMITATIONS.md` | Unverified capabilities and current limitations. |

## Retained unchanged files

| File | Verification |
|---|---|
| `legacy/index.legacy.html` | SHA-256 matches the uploaded baseline: `8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374`. |
| `index1.txt` | Kept unchanged from the uploaded project as a historical backup/reference. |
| `assets/icons/icon.svg` | Kept unchanged. |
| `DEPLOY-NOTES.txt` | Kept in the development source tree; not required in the production deployment package. |
| `tools/verify.mjs` | Original verifier retained and run successfully. |

No existing file was deleted or renamed. The deployment package intentionally omits source-only tools and the separate legacy HTML because the active root app does not load it.
