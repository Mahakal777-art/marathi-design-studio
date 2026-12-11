# Marathi Design Studio — Release Closure Status

**Release state: OPEN — NOT CERTIFIED**  
**Updated:** 2026-12-11

## Git state

- Repository: https://github.com/Mahakal777-art/marathi-design-studio
- Working branch: `release/127-acceptance-closure`
- Baseline source commit for this checkpoint: `d87fcea7126dd6303acd65cf72f286f703ff1944`
- Latest verified CI workflow at checkpoint start: [Run #39](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48805988656)
- Run #39 conclusion: SUCCESS.
- `legacy/index.legacy.html` remains unchanged at blob SHA `ab154020a3b0cd083881b7446d3f5261fc617f29`.

## Verified CI and preview evidence

- Run #39 Node unit tests: 21 PASS, 0 FAIL.
- Run #39 grouped browser smoke scenarios: 50 PASS, 0 FAIL, 0 BLOCKED.
- Python browser evidence reporter tests: PASS.
- Source verifier: PASS.
- Chromium setup and static application server: PASS.
- CI artifact: `marathi-design-studio-ci-48805988656` (artifact ID `16533868249`).
- The workflow label explicitly states that the grouped smoke suite is not A001–A127 certification.

A separate preview deployment is live:
- Project: `marathi-design-studio-preview`
- Preview: https://eb9ec364.marathi-design-studio-preview.pages.dev
- Deployment: `eb9ec364-d6b2-4932-a8a3-3f05ebf9e885`
- Environment: preview.
- Source metadata: branch `release/127-acceptance-closure`, commit `d87fcea7126dd6303acd65cf72f286f703ff1944`.
- Public HTTPS root and required runtime assets were fetched successfully. Security response headers and CSP were observed.
- A hosted Playwright run completed 50 PASS / 0 FAIL / 0 BLOCKED after test-only CSP-compatible adjustments made in a temporary test-harness copy. Those adjustments have not yet been committed; see `docs/DEPLOYMENT-VERIFICATION.md`.

## Cloudflare source integration and safety

- A new standalone Pages preview project was created because the connected account had no existing Pages project.
- Cloudflare Git integration could not be attached: the Pages API returned error `8000011` (internal issue with the Pages Git installation).
- The current deployment was made through Direct Upload from the immutable release commit. It is not automatically connected to GitHub.
- No custom domain, DNS zone, production deployment or production routing change was made.
- The unrelated `autumn-dust-2202` Worker and `shivganga-tenders` D1 database were not repurposed.
- See `docs/DEPLOYMENT-VERIFICATION.md`.

## Acceptance register

See `docs/A001-A127-TRACEABILITY.md`.

- Evidence-based PASS: **79 / 127**
- BLOCKED: **48 / 127**
- Preview deployment and hosted browser checks do not automatically change trace-register statuses.
- The separate criterion-focused exploratory script is not committed and had unresolved assertions; it does not contribute to the PASS count.
- No unmatched criterion is promoted to PASS by inference or grouped test coverage.

## Security audit

- A dedicated pinned-tool security workflow has been added.
- Gitleaks working-tree and full-history scans, Semgrep, OSV-Scanner, npm audit and deployed-preview checks are **PENDING until the new workflow executes**.
- No claim of “no vulnerabilities” is made.
- GitHub-native Dependabot, code-scanning and secret-scanning alerts were not accessible through the connected GitHub read interface; their state remains NOT VERIFIED.
- See `docs/SECURITY-AUDIT.md`.

## Remaining gate

- A001–A127: NOT CERTIFIED.
- Current acceptance tally: 79 PASS / 48 BLOCKED.
- Full independently committed acceptance coverage of all 48 remaining rows: NOT COMPLETE.
- Security findings and scanner disposition: PENDING.
- GitHub-to-Cloudflare Pages automatic source integration: BLOCKED by Cloudflare Git integration error.
- Physical-device/manual print-to-PDF and two-version service-worker upgrade checks: NOT RUN.

**Decision: OPEN — NOT CERTIFIED.**
