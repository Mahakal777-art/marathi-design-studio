# Cloudflare Pages Deployment Verification

**Pages project:** `marathi-design-studio-preview`  
**Environment:** preview only  
**Latest API-successful deployment:** `9f598f52-ce9b-475f-9a57-4e50ebf516c5`  
**Deployment-specific URL:** https://9f598f52.marathi-design-studio-preview.pages.dev  
**Release-branch alias:** https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev  
**Deployment source metadata:** branch `release/127-acceptance-closure`, commit `05f1884fca4a2f9f14d49485c70cfbd17ee1c1f7`  
**Latest independent public verification:** Security Audit Run #2, commit `19de22c1...`, 25 paths PASS  
**Updated:** 2026-12-11

## Project and upload configuration

- A new standalone Pages project was created because the connected Cloudflare account had no existing Pages project.
- Git-connected project creation and attachment failed with Cloudflare error `8000011` (internal issue with the Pages Git installation). This is a **Direct Upload** project, not an automatically Git-connected Pages project.
- The static runtime files were sourced from the immutable release branch. The package contains 24 runtime assets: root HTML, manifest, service worker, CSS, icon and all JavaScript modules used by the app/service worker. `_headers` was supplied separately as a deployment configuration part.
- Pages asset uploads used Wrangler-compatible BLAKE3 content keys and a leading-slash asset manifest. The deployment API recorded all 24 asset hashes.
- Latest deployment API response: `environment: preview`, branch `release/127-acceptance-closure`, source commit metadata `05f1884f...`, `commit_dirty: false`, output directory `.`, deployment stage `success`, `uses_functions: false`.
- A temporary KV namespace was used only to stage package transfer and was deleted afterward. It is not bound to the Pages application.
- No D1 database, Worker, custom domain, DNS zone or production route was created, deleted or repurposed.

## Independent hosted verification — release branch alias

Security Audit Run #2:
https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595838

The job ran on GitHub-hosted infrastructure and fetched the release-branch alias:
https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev

The uploaded machine-readable report records:
- `status: PASS`.
- 25 runtime paths checked, including the root and all 24 runtime resources.
- 25/25 final responses HTTP 200 and non-empty.
- Zero failed checks.
- Root page contains the quote, biodata, invitation and business studio navigation markers.
- The five required response security headers are present.
- Required CSP directives were present.

The verifier follows redirects: `/index.html` resolves to the canonical root URL. It records SHA-256 response hashes for each path. The full JSON is available in artifact `marathi-design-studio-security-audit-48824595838` (artifact ID `16544996020`).

## Hosted browser regression

A hosted Playwright run against the earlier deployment-specific URL:
https://eb9ec364.marathi-design-studio-preview.pages.dev

completed **50 PASS / 0 FAIL / 0 BLOCKED** using a temporary CSP-compatible test-harness copy. The temporary harness changes were not committed; this is supplemental hosted browser evidence. The committed GitHub CI suite is separate.

## GitHub CI and security runs

- CI Run #41: https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595769 — 21/21 Node tests, 50/50 grouped browser smoke scenarios.
- Security Audit Run #2: https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595838 — seven scanner/check statuses all exit 0; release-alias HTTP verification 25/25.
- The security workflow now targets the branch alias so subsequent Direct Upload deployments for this branch can be verified without editing the URL each time.

## Remaining limitations

- Cloudflare Git integration is not connected. Future deployments require Direct Upload or repairing the account's Pages Git installation.
- The deployment-specific `9f598f52...` host was not separately tested; the stable release-branch alias was independently tested and passed 25/25 paths.
- Physical device Safari/Chrome, real browser Save-as-PDF UI, installability on physical devices and a two-deployment service-worker update transition remain unverified.

**Production/custom-domain environment: untouched. Latest release-branch alias: independently HTTP-verified. Pages Git integration: unavailable; Direct Upload used.**
