# Cloudflare Pages Deployment Verification

**Pages project:** `marathi-design-studio-preview`  
**Environment:** preview only  
**Latest API-successful deployment:** `9f598f52-ce9b-475f-9a57-4e50ebf516c5`  
**Latest deployment URL:** https://9f598f52.marathi-design-studio-preview.pages.dev  
**Branch alias returned by Cloudflare:** https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev  
**Latest deployment source metadata:** `release/127-acceptance-closure`, commit `05f1884fca4a2f9f14d49485c70cfbd17ee1c1f7`  
**Latest API stage:** `deploy: success`  
**Last updated:** 2026-12-11

## Project and upload configuration

- A new standalone Pages project was created under the connected account because the account initially had zero Pages projects.
- The source repository Git integration could not be attached; the Pages API returned Cloudflare error `8000011` (internal issue with the Cloudflare Pages Git installation). This is therefore a **Direct Upload** project, not an automatically Git-connected project.
- Static application files were taken from the immutable release branch. The upload contains 24 runtime assets: root HTML, manifest, service worker, CSS, icon and every JavaScript module referenced by the app/service worker. `_headers` was supplied as a separate deployment part.
- Assets were uploaded and registered using Wrangler-compatible BLAKE3 content keys and a root-relative manifest. The latest deployment metadata lists all 24 expected runtime files and `uses_functions: false`.
- The latest API response confirms `environment: preview`, branch `release/127-acceptance-closure`, source commit metadata `05f1884f...`, `commit_dirty: false`, output directory `.`, and deployment stage `success`.
- A temporary KV namespace was used only as a package-transfer staging area and then deleted. It is not bound to the Pages application.
- No D1 database, Worker, custom domain, DNS zone or production routing was repurposed or modified.

## Publicly exercised deployment (earlier preview)

The earlier deployment `eb9ec364-d6b2-4932-a8a3-3f05ebf9e885` at https://eb9ec364.marathi-design-studio-preview.pages.dev was independently exercised before the latest deployment:
- HTTPS root page returned HTTP 200 and rendered all four studio navigation options.
- The manifest, service worker, CSS, SVG icon and all required modules returned non-empty HTTP 200 responses (25 paths including root).
- Response headers included CSP, HSTS, X-Content-Type-Options, Referrer-Policy and Permissions-Policy.
- The deployed CSP included `default-src 'self'`, `script-src 'self'`, `object-src 'none'` and `frame-ancestors 'none'`. It was not weakened to accommodate tests.
- Hosted Playwright on that preview completed **50 PASS / 0 FAIL / 0 BLOCKED** using a temporary CSP-compatible test-harness copy. That test copy was not committed; this hosted result is supplemental and is not the same as a committed CI browser suite.
- The security workflow [Run #1](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48820599591) later re-fetched the same earlier preview and its machine-readable verifier reported **25 paths, 0 failures, PASS**. This is the preview URL the workflow was configured to verify in Run #1.

## Latest deployment URL verification status

Cloudflare's API confirms the latest deployment `9f598f52...` reached `deploy: success` and lists all 24 asset hashes. However, the latest deployment-specific URL and its new branch alias were **not independently fetched after this deployment**:
- The Cloudflare API execution environment restricts outbound fetches to `api.cloudflare.com`; attempts to fetch the Pages URL through that tool were rejected before a request was sent. That is an execution-environment restriction, not an HTTP response from Pages.
- The connected browser/scraping session had exhausted its available execution credits. A separate web open attempt could not access the host either, so there is no public HTTP status to report for the new URL.

Do not equate Pages API stage success with a successful public browser test. The earlier preview is HTTP/browser-verified; the latest `9f598f52...` deployment is API-confirmed but awaiting independent public re-verification.

## CI and repeatable preview verification

- CI Run #40: https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48820599632 — Node tests 21/21 pass; grouped Playwright smoke 50/50 pass.
- Security Audit Run #1: https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48820599591 — all seven recorded scanner/check exit codes 0; the preview verifier tested the earlier `eb9ec364...` URL.
- `tools/deployment-verification.py` checks the root, all runtime asset paths, non-empty responses, CSP directives and the required response headers. The security workflow has been changed to use the release-branch alias `https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev` for subsequent runs so the newest branch preview can be checked after future deployments.

## Remaining limitations

- GitHub-to-Pages auto deployment integration is not connected. A future release requires a Direct Upload process or repair of Cloudflare's Git installation.
- The latest deployment URL has not yet been independently tested after deployment.
- Real physical-device Safari/Chrome, real browser Save-as-PDF, installability on physical devices and service-worker upgrade across two separately deployed versions are not complete.

**Production/custom-domain environment: untouched. Preview deployment: API-confirmed. Earlier preview: publicly/browser verified. Latest preview public verification: pending.**
