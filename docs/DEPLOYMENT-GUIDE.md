# Cloudflare Pages Direct Upload Guide

## Package contents

Use either the `cloudflare-upload/` directory or `cloudflare-upload.zip` generated in this release. The ZIP has `index.html` at its top level; it does not contain a nested project folder.

The deployment artifact contains only production static files:

- `index.html`
- `css/`
- `js/`
- `assets/`
- `manifest.webmanifest`
- `sw.js`
- `_headers`

It contains no Node/Python test tools, development dependencies, local credentials or the separate legacy reference HTML. The package has 25 files. `cloudflare-upload.zip` has been checked to contain the same 25 files with identical SHA-256 hashes, and `index.html` is at ZIP root.

## Dashboard upload

1. Open the Cloudflare dashboard and go to **Workers & Pages**.
2. For a new Direct Upload project, choose **Create application → Get started → Drag and drop your files**.
3. Enter the Pages project name.
4. Drag `cloudflare-upload.zip` into the upload area, or select the `cloudflare-upload/` folder.
5. Select **Deploy site** and then **Save and Deploy** if the dashboard presents that confirmation.
6. Open the resulting `*.pages.dev` URL and verify the root page, CSS, JavaScript modules, manifest and service worker.

Cloudflare's current Direct Upload documentation states that dashboard drag-and-drop accepts either a ZIP file or one folder of assets. It also notes that a Direct Upload project cannot later be switched to Git integration; create a separate Git-integrated project if that deployment model is needed later.

Official documentation: https://developers.cloudflare.com/pages/get-started/direct-upload/

## Project settings

This is a prebuilt static site. No framework build command or output-directory transformation is required. The uploaded directory itself is the static site root and contains `index.html`.

Do not upload the development project root. Upload only the prepared `cloudflare-upload/` directory or its ZIP.

## Post-deployment checks

After deployment, check these URLs on the hosted domain:

- `/`
- `/css/app.css`
- `/js/app.mjs`
- `/js/core/legacy-migration.mjs`
- `/js/core/canvas-renderer.mjs`
- `/manifest.webmanifest`
- `/sw.js`
- `/assets/icons/icon.svg`

Then verify in a browser:

- all four studio tabs open;
- no missing-module or CSP console errors;
- the service worker registers with `/` scope;
- project storage is created in IndexedDB;
- photo upload and reload persistence work;
- PNG export and print work;
- mobile layout and touch editing work;
- offline reload serves the app shell after one successful online visit.

## Runtime dependencies and caveats

- The five legacy Marathi fonts are requested from Google Fonts. If the network is unavailable, the CSS/browser fallback fonts will be used. The external font files are not bundled in this package.
- Project contents and image blobs are intended to remain in the browser's IndexedDB. The application has no project API or remote database.
- The service worker caches same-origin app files. Google Fonts are external and are not part of the same-origin precache list.
- No Cloudflare account deployment was performed during this build. The prepared directory was served locally and all 26 checked production paths returned HTTP 200; its 19 module imports resolved. This verifies package structure only, not Cloudflare-specific behavior. This guide describes the deployment procedure; it is not proof that the current ZIP has been hosted or browser-certified.

## Rollback

Keep the previous Cloudflare Pages deployment available. If a post-upload smoke test fails, use the Pages deployment history to restore the previous working deployment, then investigate the failing asset or module path before uploading again.
