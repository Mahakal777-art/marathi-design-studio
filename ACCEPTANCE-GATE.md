# A001–A127 Acceptance Gate

**Gate state: OPEN — NOT CERTIFIED**

- Latest verified source baseline: `d87fcea7126dd6303acd65cf72f286f703ff1944`.
- GitHub Actions Run #39: 21/21 Node unit tests PASS and 50/50 grouped browser smoke scenarios PASS.
- Run #39 is a smoke suite, not a 127-check certification.
- Evidence-based traceability tally remains 79 PASS / 48 BLOCKED.
- The standalone Cloudflare Pages preview is deployed and externally exercised at https://eb9ec364.marathi-design-studio-preview.pages.dev. Its Direct Upload is tied to the release commit, but GitHub source integration is not connected.
- The hosted 50/50 Playwright result used a temporary CSP-compatible test-harness copy; those changes must be committed and rerun before becoming branch CI evidence.
- Dedicated Gitleaks, Semgrep, OSV-Scanner, npm audit and preview security checks are configured in `.github/workflows/security-audit.yml`; their execution results are PENDING.
- No BLOCKED item is promoted to PASS by inference or grouped test coverage.
- Physical-device, real browser print-to-PDF and service-worker cross-version upgrade assertions remain open.

**Definition of complete is not met.**
