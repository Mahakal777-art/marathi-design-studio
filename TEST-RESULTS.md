# Test Results — Marathi Design Studio

Date: 2026-12-11

## Executed test commands

### 1. `npm test`

Result: **PASS**.

- `node tools/verify.mjs` — PASS.
  - Required files found.
  - JavaScript syntax checks passed.
  - Manifest checks passed.
  - Service worker source checks passed.
  - Studio registry, project model and hit-testing checks passed.
  - Local HTTP smoke test passed.
- `node --test tools/unit-tests.mjs` — **20 tests passed, 0 failed**.

### 2. Playwright browser tests

Command: `python tools/browser-tests.py`

Result: **BLOCKED before the first application assertion**.

- Playwright launched the system Chromium executable at `/usr/bin/chromium`.
- The local static server returned HTTP 200 to `curl`.
- Chromium navigation to `http://127.0.0.1:8765/` failed with `net::ERR_BLOCKED_BY_ADMINISTRATOR`.
- The test runner stopped before it could load the app. No browser workflow was marked PASS or FAIL.

The browser script is included and can be run from this project root with Python Playwright installed:

```bash
python -m pip install playwright
playwright install chromium
python tools/browser-tests.py
```

Use `BASE_URL` to target a reachable preview deployment. The print function is stubbed only to verify that the application invokes the browser print API; Web Share, Clipboard and WhatsApp system integrations require separate real-device testing.

### 3. Local HTTP smoke test

Command: `curl -I http://127.0.0.1:8765/`

Actual response: `HTTP/1.0 200 OK`, `Content-type: text/html`.

### 4. Packaged Cloudflare directory and ZIP smoke test

Result: **PASS for static package integrity; not a Cloudflare-hosted deployment test.**

- Served the actual `cloudflare-upload/` directory through a temporary local HTTP server.
- Fetched 26 unique paths successfully: the root document, all 25 packaged files, and their referenced production paths (HTTP 200 for every request).
- Followed and resolved 19 ES modules from `js/app.mjs`.
- Confirmed `cloudflare-upload.zip` contains `index.html` at archive root.
- Confirmed the ZIP contains exactly the same 25 files as the folder and every file hash matches byte-for-byte.
- ZIP SHA-256: `688f4f9d1bd0978ea2005a73d86fe3b941ecfbadf551b209f434eb9fba6ba765`.

This verifies the generated static package locally. It does not verify Cloudflare Pages behavior or a hosted URL.

### 5. Legacy preservation

`legacy/index.legacy.html` SHA-256 in the working tree and extracted uploaded baseline matched exactly:

`8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374`

## Unit-test inventory

1. Four legacy studio project objects construct and validate.
2. Four original modular starter designs remain available and valid.
3. Legacy quote, invitation, business, biodata field, theme/font/colour catalog counts are preserved.
4. Quote, invitation, business and biodata sample content is checked against the legacy source text.
5. Square, Story, Portrait and A4 document presets retain their expected dimensions.
6. Project validation rejects duplicate layer IDs and zero/negative geometry.
7. Z-order, locked-layer and hidden-layer hit testing.
8. Editor add/select/text edit/visibility/locking/order/deletion logic.
9. Project history restores form content, design, asset references and layer geometry.
10. Marathi text wrapping, long words, conjuncts and overflow detection.
11. All advertised theme renderer configurations execute without runtime exceptions and resolve separately.
12. Image asset references create corresponding studio image layers and preserve crop values.
13. Resize-handle hit testing.
14. CanvasRenderer pointer-level drag, resize and image crop state transitions; one edit-start/edit-end pair per pointer gesture.
15. Legacy localStorage migration creates four projects and preserves the source keys.
16. Storage deletion does not delete an asset still shared by another project (memory fallback adapter).
17. Relative imports, HTML resource paths, local Windows path check and service-worker precache coverage.
18. Modular HTML retains static legacy element IDs.
19. Manifest structure and service-worker cache namespace policy.
20. Legacy HTML SHA-256 unchanged from uploaded baseline.

## Test limitations

- Node tests exercise project logic and mocked Canvas 2D contexts, not rendered pixel fidelity.
- Storage deletion and migration logic tests ran through the Node memory fallback because Node has no browser IndexedDB. IndexedDB browser transactions and persistence across reload are not certified.
- Browser UI, actual Canvas output, file picker, PNG output, print/PDF, native Web Share, Clipboard, WhatsApp, real mobile touch, service-worker install/offline/update lifecycle and Cloudflare-hosted runtime were not executed.

See `RELEASE-127.md` for per-requirement status A001–A127. The package integrity evidence is T05; Cloudflare-hosted runtime remains unverified.
