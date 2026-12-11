# Security Audit — Marathi Design Studio

**Automated audit: COMPLETE — NO FINDINGS REPORTED BY EXECUTED SCANNERS**  
**Manual source-pattern review: REVIEWED**  
**GitHub-native repository alerts: NOT VERIFIED**  
**Audit run:** [Security Audit #2](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595838)  
**Scanned commit:** `19de22c1c22ec7d19d3caec3149fb6f028c3b0ba`  
**Artifact ID:** `16544996020`  
**Artifact:** `marathi-design-studio-security-audit-48824595838`  
**Updated:** 2026-12-11

## Executed scanner evidence

The complete second security workflow completed successfully. Its uploaded artifact was downloaded and inspected. All seven recorded check commands exited 0.

| Scanner/check | Version / exact command | Scope | Recorded result |
|---|---|---|---|
| npm install | npm 10.9.2, `npm ci --ignore-scripts` | committed `package-lock.json` | exit 0 |
| npm audit | npm 10.9.2, `npm audit --audit-level=low --json` | committed npm lockfile | exit 0; **0 vulnerabilities** at info/low/moderate/high/critical |
| Gitleaks working tree | 8.30.1, `gitleaks dir --redact --report-format json` | checked-out source | exit 0; **0 findings** |
| Gitleaks full Git history | 8.30.1, `gitleaks git --redact --report-format json` | full history (`fetch-depth: 0`) | exit 0; **0 findings** |
| Semgrep | 1.189.0, `semgrep scan --config p/javascript --config p/secrets --error --json` | 106 rules across 71 files | exit 0; **0 findings**, no scan errors |
| OSV-Scanner | 2.7.1 (scalibr 0.5.3), `osv-scanner scan source -r . --format json` | `package-lock.json` and `requirements-ci.txt` | exit 0; **0 vulnerabilities reported** |
| Deployed preview verifier | Python standard library, `tools/deployment-verification.py` | release-branch preview alias, 25 paths | exit 0; **25/25 HTTP 200, 0 failures** |

The exact execution log records run ID `48824595838`, start time `2026-12-11T16:24:36Z`, branch `release/127-acceptance-closure`, commit `19de22c1...` and all seven exit codes as 0. OSV-Scanner identified zero packages in the npm lockfile and three packages in `requirements-ci.txt`; its JSON result array was empty. Both Gitleaks JSON reports were empty. The Semgrep JSON report had zero results and zero errors.

Pinned scanner release references:
- Gitleaks: https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1
- Semgrep: https://github.com/semgrep/semgrep/releases/tag/v1.189.0
- OSV-Scanner: https://github.com/google/osv-scanner/releases/tag/v2.7.1

### Scanner warning

The workflow log contains Node warning `[DEP0169]` about npm's use of the legacy `url.parse()` API. It is emitted by the npm CLI during the audit command; npm's JSON audit report still reports zero dependency vulnerabilities. This warning was not suppressed or represented as a project vulnerability finding.

## Static pattern review — 13 text matches manually classified

The workflow's supplementary source-pattern inventory is a locator, not a vulnerability scanner. It returned 13 textual matches. Each was inspected in context:

| Location | Pattern | Disposition |
|---|---|---|
| `js/app.mjs:652` | `.innerHTML` | Modal markup is selected from an internal constant object with four known keys. No user-entered content is interpolated. |
| `js/app.mjs:685` | `.innerHTML` | Festival banner markup uses the fixed `FESTIVALS` catalog, a computed date difference and fixed button markup. No user-provided HTML is used. |
| `legacy/index.legacy.html:794,795,818,823,831,881,903` | `.innerHTML` (7 matches) | Historical reference only. This file is not part of the modular runtime manifest and is not imported by the current app. It is deliberately preserved byte-for-byte. |
| `legacy/index.legacy.html:889` | `fetch(` | Embedded service-worker text in the unused legacy reference; not registered by the current app. |
| `sw.js:35,52` | `fetch(` (2 matches) | Runtime service worker accepts GET requests, checks URL origin equals its own origin, then uses same-origin cache/network fallback. No user design data is POSTed. |
| `tools/verify.mjs:189` | `fetch(` | CI integration test contacts its own loopback HTTP server at 127.0.0.1. |

**Disposition:** These 13 text matches were reviewed as non-findings in the checked application context. This is a limited, manually scoped review; it is not proof that every possible injection or privacy risk is absent.

## Deployed preview security evidence

Security Run #2 independently fetched the **release-branch preview alias**:
https://release-127-acceptance-closu.marathi-design-studio-preview.pages.dev

The machine-readable `deployment-verification.json` reports:
- Status: PASS.
- 25 paths checked, including root and all required static assets.
- 25/25 responses HTTP 200 and non-empty.
- Zero failures.
- Root response includes the four studio navigation markers.

Response headers recorded:
- Content-Security-Policy
- Strict-Transport-Security
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy

The deployed CSP includes `default-src 'self'`, `script-src 'self'`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'` and `frame-ancestors 'none'`. It allows the configured Google Fonts hosts and required image data/blob sources. No CSP directive was relaxed to satisfy the tests.

## Outstanding checks and limits

- Dependabot alert, code-scanning alert and secret-scanning alert states are **NOT VERIFIED** because the connected GitHub read integration did not expose those alert endpoints. This does not mean there are no alerts.
- No independent network packet capture/proxy test was performed. The static source and browser checks did not find a user-data upload path, but they do not replace a full browser/network privacy audit.
- Physical-device testing, Safari-specific behavior, real print-to-PDF UI and browser storage inspection across all target browsers remain unverified.
- A scanner's zero finding count is limited to its rules and supported inputs. Re-run scans after source changes and triage all future non-zero results.

**Decision:** Automated scanners executed successfully with zero reported findings. The 13 supplementary source-pattern matches were reviewed in context. GitHub-native alert state and some physical-device/manual checks remain open.
