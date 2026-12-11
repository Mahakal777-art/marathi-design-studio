# Marathi Design Studio — Release Closure Status

**Release state: OPEN — NOT CERTIFIED**
**Updated:** 2026-12-11

## Git state

- Repository: https://github.com/Mahakal777-art/marathi-design-studio
- Working branch: `release/127-acceptance-closure`
- Latest application/test commit: `f433902f2b6ee743bdb719c8901a727c172d1f35`
- Latest verified workflow: [Run #38](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48805163357)
- Run #38 conclusion: SUCCESS.
- `legacy/index.legacy.html` remains unchanged at blob SHA `ab154020a3b0cd083881b7446d3f5261fc617f29`.

## Verified CI evidence

- Node unit tests: 21 PASS, 0 FAIL.
- Browser smoke: 50 PASS, 0 FAIL, 0 BLOCKED.
- Python browser evidence reporter: PASS.
- Source verifier: PASS.
- Chromium setup and static application server: PASS.
- CI artifact: `marathi-design-studio-ci-48805163357` (artifact ID `16533786589`).
- Browser report: `test-results/report.json`.
- Browser log: `artifacts/browser-smoke.log`.

The two Run #36 defects now have passing end-to-end evidence:
- Biodata Clear: cancel preserves state; confirm clears intended fields while retaining header and gender; photo reference detaches; autosave and reload preserve cleared state; Undo restores the exact photo reference and form; Redo reapplies the cleared state.
- A090: the generated print PNG is checked for PNG signature, MIME type, byte size, IHDR dimensions, exact 1240 × 1754 canvas size, A4 aspect ratio and nonblank pixels.

Run #37 recorded 49 PASS, 1 FAIL (the missing `pytest` test symbol). The assertion was changed to a standard-library numeric tolerance. Run #38 passes.

## Acceptance register

See `docs/A001-A127-TRACEABILITY.md`. Only criteria with a directly matching executed Run #38 scenario are marked PASS. The grouped smoke suite is not treated as 127 individual acceptance tests. Unmatched criteria remain BLOCKED or NOT RUN.

## Cloudflare Pages

- Deployment was not performed.
- Repository includes `release/cloudflare-upload.zip`; previously documented SHA-256: `688f4f9d1bd0978ea2005a73d86fe3b941ecfbadf551b209f434eb9fba6ba765`.
- No Cloudflare Pages API/CLI/connector is available in the current connected tools.
- No Wrangler config or Pages deployment workflow exists on this branch.
- Required access to deploy a preview: an authenticated Cloudflare account session or scoped Cloudflare API token with permission to create a deployment on the existing Pages project. Production routing and resources were not changed.

## Remaining gate

- A001–A127: NOT CERTIFIED.
- Criteria without matching CI assertions: BLOCKED or NOT RUN in the traceability register.
- Full physical-device/manual visual acceptance: NOT RUN.
- Cloudflare preview and deployed URL verification: BLOCKED on Cloudflare access.

**Decision: OPEN — NOT CERTIFIED.**
