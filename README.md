# Marathi Poster Maker

मराठी पोस्टर मेकर — दुकानाच्या ऑफर, सण आणि लग्नासाठी मराठीत पोस्टर तयार करा. टेम्पलेट निवडा, मजकूर बदला, PNG डाउनलोड करा आणि WhatsApp वर शेअर करा.

A free static Marathi poster maker. V1 contains six ready-made poster templates and runs in the browser without an application backend.

**Live site:** https://marathi-design-studio.pages.dev/

## Screenshots (360px)

![Six-template gallery](docs/screenshots/gallery-360.png)

![Template editor with live preview](docs/screenshots/editor-360.png)

![Poster result with share and download actions](docs/screenshots/poster-result-360.png)

## Features

- Six templates: festival, shop, hotel, salon, quote and wedding invitation.
- Live Marathi preview while typing.
- 1080 × 1350 PNG download with embedded Marathi fonts.
- WhatsApp share with a downloadable PNG fallback.
- Offline reload after the app shell has been cached.
- Saved projects on this device in browser IndexedDB.

**Privacy:** No sign-up, no app server; project text and selected images stay in browser storage. The smoke network log observed no external network hosts and no `/api` requests. External share destination: `wa.me` (the smoke test records the generated URL and does not navigate to it). Static files and self-hosted fonts are served by this Pages site.

## Run locally

From the repository root:

```sh
node tools/build-v1.mjs
python -m http.server --directory dist-v1
```

The local build defaults to preview metadata (`noindex, follow`). The release workflow sets `MDS_BUILD_ENV=production` for production builds (`index, follow`).

## Deployment

A push to `release/v1-static` runs the dependency-closed build, the 360px Playwright smoke tests, and then deploys the static `dist-v1` directory to Cloudflare Pages. Deployment runs only when both build and smoke pass.

## Branches

- `release/v1-static` — free static poster maker (V1).
- `feature/model-3-local-business-offers` — V2 backend work (publishing, UPI payments and owner console); not part of V1.

## Fonts and licences

The self-hosted WOFF2 font files are listed in `assets/fonts/fonts.css`. No font licence file is present inside `assets/fonts/`, so the bundled licence texts could not be checked. No repository-level `LICENSE` file is present; adding one requires an owner decision.

**Contact:** TBD
