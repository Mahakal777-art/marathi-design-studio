# Marathi Poster Maker

मराठी डिझाईन स्टुडिओमध्ये सहा तयार टेम्पलेटमधून दुकानाच्या ऑफर, सण आणि लग्नासाठी मराठी पोस्टर तयार करा. मजकूर बदला, झटपट पूर्वदृश्य पाहा आणि PNG डाउनलोड किंवा WhatsApp वर शेअर करा.

A free, static Marathi poster maker that runs in the browser.

**Live site:** https://marathi-design-studio.pages.dev/

## Features

- Six templates: festival, shop, hotel, salon, quote and wedding invitation.
- Live Marathi preview while typing.
- 1080 × 1350 PNG download.
- WhatsApp sharing; the fallback downloads the PNG and opens a wa.me caption link.
- Offline reload after the app shell has been cached.
- Saved projects and selected image assets stored on this device in browser IndexedDB (with an in-memory fallback when IndexedDB is unavailable).

## Privacy

No sign-up and no application backend. The 360px Playwright smoke run recorded no external request hosts and no /api requests: externalHosts=[] and apiRequests=[]. Its intercepted share fallback recorded wa.me as the destination; the test did not navigate there. Static site files and self-hosted font assets are served by this Pages site. A deliberate native-share or WhatsApp action sends the selected poster or generated caption to the platform and recipient chosen by the user.

## Run locally

From the repository root:

```sh
node tools/build-v1.mjs
python -m http.server --directory dist-v1
```

Local builds default to preview metadata (noindex, follow). The release workflow sets MDS_BUILD_ENV=production to build with index, follow.

## Deployment

A push to release/v1-static runs the dependency-closed build and 12-point Playwright smoke at 360px. Cloudflare Pages deploys dist-v1 only after both jobs pass.

## Branches

- release/v1-static — V1 free poster maker.
- feature/model-3-local-business-offers — V2 backend (publishing, UPI payments and owner console); not part of V1.

## Fonts and licences

The bundled Noto Sans Devanagari, Tiro Devanagari Marathi, Rozha One, Yatra One and Kalam font families have their upstream SIL Open Font License 1.1 texts in `assets/fonts/LICENSES/`. Each file retains its upstream copyright notice. The sources are the corresponding family directories in [Google Fonts](https://github.com/google/fonts/tree/main/ofl). No root-level `LICENSE` is added; that remains an owner decision.

The V1 Playwright smoke waits for `document.fonts.ready` and explicitly loads each bundled Devanagari font face using Marathi sample text before every screenshot. It also generates the 1200 × 630 social image from the Diwali and wedding template SVGs as `public/og-image.png` for deployment.

**Contact:** TBD
