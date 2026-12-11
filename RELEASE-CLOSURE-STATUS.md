# Marathi Design Studio — Release Closure Status

**Release state: OPEN — NOT CERTIFIED**  
**Updated:** 2026-12-11

## Git state

- Repository: https://github.com/Mahakal777-art/marathi-design-studio
- Branch: `release/127-acceptance-closure`
- Application/code checkpoint used for preview asset deployment: `05f1884fca4a2f9f14d49485c70cfbd17ee1c1f7`.
- Latest docs/workflow checkpoint scanned by Security Run #2: `19de22c1c22ec7d19d3caec3149fb6f028c3b0ba`.
- CI Run #41: [48824595769](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595769) — SUCCESS.
- Security Audit Run #2: [48824595838](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595838) — SUCCESS.
- `legacy/index.legacy.html` remains unchanged at blob SHA `ab154020a3b0cd083881b7446d3f5261fc617f29`.

## Automated test evidence

CI Run #41 on commit `19de22c1...`:
- Node unit tests: **21 PASS / 0 FAIL**.
- Grouped Playwright browser smoke scenarios: **50 PASS / 0 FAIL / 0 BLOCKED**.
- Python browser evidence reporter tests: PASS.
- Source verifier: PASS.
- Chromium setup and static application server: PASS.
- CI artifact: `marathi-design-studio-ci-48824595769`.

This workflow labels the grouped browser suite as *not A001–A127 certification*.

## Cloudflare Pages preview

- Project: `marathi-design-studio-preview`.
- Latest API-successful deployment: `9f598f52-ce9b-475f-9a57-4e50ebf516c5`.
- Deployment-specific URL: https://9f598f52.marathi-design-studio-preview.pages.dev
- Release-branch alias: https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev
- Cloudflare API confirms preview environment, 24 registered assets, successful deploy stage and release branch metadata.
- Security Run #2 independently verified the branch alias: **25/25 paths HTTP 200, 0 failures**, with the expected security headers and CSP directives.
- Hosted Playwright previously completed 50/50 against an earlier deployment-specific preview using a temporary harness copy; those test-only changes are not committed.
- Cloudflare Git integration returned error `8000011`; this project uses Direct Upload. No custom domain, DNS zone, production route or production deployment was changed.
- Unrelated Worker `autumn-dust-2202` and D1 database `shivganga-tenders` were not repurposed.
- A temporary package-staging KV namespace was deleted after the upload.
- See `docs/DEPLOYMENT-VERIFICATION.md`.

## Security audit

Security Audit Run #2 on `19de22c1...` completed successfully:
- npm audit (npm 10.9.2): 0 vulnerabilities.
- Gitleaks 8.30.1 working tree: 0 findings.
- Gitleaks 8.30.1 full Git history: 0 findings.
- Semgrep 1.189.0, p/javascript + p/secrets: 106 rules across 71 files, 0 findings, no errors.
- OSV-Scanner 2.7.1 (scalibr 0.5.3): 0 vulnerabilities reported.
- Release-branch preview verifier: 25/25 paths HTTP 200, 0 failures.
- The supplementary static-pattern inventory found 13 text matches; each was manually reviewed and dispositioned in `docs/SECURITY-AUDIT.md`. They were not scanner findings.
- GitHub-native Dependabot, code-scanning and secret-scanning alert states remain NOT VERIFIED.
- No blanket “vulnerability-free” claim is made.
- Artifact: `marathi-design-studio-security-audit-48824595838`, ID `16544996020`.
- See `docs/SECURITY-AUDIT.md`.

## Acceptance register

Source of truth: `docs/A001-A127-TRACEABILITY.md`.

- Evidence-based PASS: **79 / 127**
- BLOCKED: **48 / 127**
- Latest CI, preview deployment and scanner runs do not independently satisfy the remaining 48 requirements.
- The temporary criterion-focused exploratory script was not committed and had unresolved assertions; it does not contribute to the PASS count.
- No BLOCKED item is promoted based on broad smoke coverage or source inspection alone.

## Remaining gate

- A001–A127: NOT CERTIFIED.
- 48 acceptance criteria remain BLOCKED.
- Cloudflare Pages Git integration: unavailable; Direct Upload remains the deployment path.
- GitHub-native security alert state: NOT VERIFIED.
- Physical device, print-to-PDF and cross-version service-worker upgrade checks: NOT RUN.

**Decision: OPEN — NOT CERTIFIED.**
