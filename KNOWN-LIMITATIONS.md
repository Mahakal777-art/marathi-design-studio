# Known Limitations — Marathi Design Studio

These are genuine verification limits at the time of this build. They are not represented as passed tests.

1. **Browser testing is blocked in this execution host.** Playwright launched Chromium, but navigating to the local app was denied with `net::ERR_BLOCKED_BY_ADMINISTRATOR`. All browser-only acceptance items remain BLOCKED in `RELEASE-127.md`.
2. **IndexedDB is not runtime-certified.** The Node migration and project-storage tests use the storage abstraction's memory fallback because Node does not provide browser IndexedDB. Test the actual IndexedDB transaction lifecycle, quota behavior and reload persistence in a real browser.
3. **Visual parity is not certified.** Theme functions were executed with a mocked Canvas 2D context. Legacy golden screenshots could not be captured and compared, so typography, decorative geometry, photo crop and spacing fidelity require browser review.
4. **Real devices were not tested.** Physical Android Chrome and iOS Safari touch interactions, viewport behavior, memory pressure and install prompts remain unverified.
5. **Native sharing and printing were not certified.** Web Share, Clipboard, WhatsApp popup behavior and browser print/PDF output need actual browser/device checks. The automated browser script stubs `window.print` only to assert invocation if it can run.
6. **Cloudflare Pages was not deployed.** The static folder and ZIP passed local package integrity and HTTP smoke checks (25 matching files; 26 production paths returned HTTP 200; 19 ES module imports resolved), but no Cloudflare account action or hosted URL verification was performed.
7. **Google Fonts remain external.** The five legacy font families load from Google Fonts when online. They are not bundled or precached; offline rendering relies on browser fallback fonts unless a font was already cached by the browser.
8. **No payment or live advertising provider is integrated.** Legacy ad placeholders and policy copy remain, but this project has no AdSense publisher/ad-unit integration, payment gateway or subscription backend.
9. **Local IndexedDB is device/browser scoped.** There is no account-based cloud synchronization or cross-device project sync. Browser storage eviction or user-cleared site data can remove locally saved projects.

The release is therefore an implementation candidate, not a 127/127 production-certified release.
