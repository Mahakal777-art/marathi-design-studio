# Marathi Design Studio — Release Closure Status

**Release state: OPEN — NOT CERTIFIED**  
**Updated:** 2026-12-11

## Git state

- Repository: https://github.com/Mahakal777-art/marathi-design-studio
- Branch: `release/127-acceptance-closure`
- Release commit at this audit checkpoint: `05f1884fca4a2f9f14d49485c70cfbd17ee1c1f7`
- CI Run #40: [48820599632](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48820599632) — SUCCESS.
- Security Audit Run #1: [48820599591](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48820599591) — SUCCESS.
- `legacy/index.legacy.html` remains unchanged at blob SHA `ab154020a3b0cd083881b7446d3f5261fc617f29`.

## Automated test evidence

CI Run #40 on commit `05f1884f...`:
- Node unit tests: **21 PASS / 0 FAIL**.
- Grouped Playwright browser scenarios: **50 PASS / 0 FAIL / 0 BLOCKED**.
- Python browser evidence reporter tests: PASS.
- Source verifier: PASS.
- Chromium installation and local static test server: PASS.
- CI artifact: `marathi-design-studio-ci-48820599632`.

The workflow explicitly labels this grouped browser suite as *not A001–A127 certification*.

## Cloudflare Pages preview

- Project: `marathi-design-studio-preview`.
- Latest deployment ID: `9f598f52-ce9b-475f-9a57-4e50ebf516c5`.
- Latest deployment URL: https://9f598f52.marathi-design-studio-preview.pages.dev
- Branch alias: https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev
- API stage: deploy success, 24 runtime assets registered, preview environment, commit metadata `05f1884f...`.
- Earlier deployment `eb9ec364...` is separately confirmed by hosted browser testing (50/50) and Security Run #1 HTTP verification (25 paths, 0 failures).
- Latest `9f598f52...` deployment has not yet received an independent public HTTP/browser check. Do not assume the earlier preview check automatically covers the new deployment URL.
- Cloudflare Git integration failed with error `8000011`; project deploys via Direct Upload. No custom domain, DNS zone, production route or production deployment was changed.
- No unrelated Worker or D1 resource was repurposed. The temporary package-staging KV namespace was deleted after upload.
- See `docs/DEPLOYMENT-VERIFICATION.md`.

## Security audit

Security Audit Run #1 on `05f1884f...` completed successfully:
- npm audit (npm 10.9.2): 0 vulnerabilities.
- Gitleaks 8.30.1 working tree: 0 findings.
- Gitleaks 8.30.1 full Git history: 0 findings.
- Semgrep 1.189.0, p/javascript + p/secrets: 71 files, 0 findings, no scan errors.
- OSV-Scanner 2.7.1 (scalibr 0.5.3): empty results.
- Deployed-preview verifier: 25 paths, 0 failures on the earlier `eb9ec364...` preview.
- Supplementary static pattern inventory: 13 textual matches manually reviewed; dispositions are recorded in `docs/SECURITY-AUDIT.md`. They were not scanner findings.
- GitHub-native Dependabot, code-scanning and secret-scanning alert state remains NOT VERIFIED because those endpoints were unavailable through the connected GitHub read interface.
- No broad “no vulnerabilities” claim is made beyond the explicit scanner outputs.
- Artifact: `marathi-design-studio-security-audit-48820599591`, ID `16543236148`.
- See `docs/SECURITY-AUDIT.md`.

## Acceptance register

Source of truth: `docs/A001-A127-TRACEABILITY.md`.

- Evidence-based PASS: **79 / 127**
- BLOCKED: **48 / 127**
- The latest CI, preview upload and security scans do not independently satisfy the remaining 48 acceptance requirements.
- The exploratory criterion-specific test script was not committed and had unresolved assertions; it does not contribute to the PASS count.
- No BLOCKED item is promoted to PASS from broad coverage or source inspection alone.

## Remaining gate

- A001–A127: NOT CERTIFIED.
- 48 acceptance criteria still BLOCKED.
- Latest Pages URL: API-confirmed, public verification pending.
- GitHub-to-Cloudflare Pages auto integration: BLOCKED by Cloudflare Pages Git installation issue; Direct Upload is required until repaired.
- GitHub-native security alert state: NOT VERIFIED.
- Physical device, print-to-PDF and cross-version service-worker upgrade checks: NOT RUN.

**Decision: OPEN — NOT CERTIFIED.**
