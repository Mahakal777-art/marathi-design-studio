# Security Audit — Marathi Design Studio

**Automated audit: COMPLETE — NO FINDINGS REPORTED BY THE EXECUTED SCANNERS**  
**Manual security review: REVIEWED — REMAINING MANUAL/ACCOUNT CHECKS OPEN**  
**Scanned commit:** `05f1884fca4a2f9f14d49485c70cfbd17ee1c1f7`  
**Branch:** `release/127-acceptance-closure`  
**Run:** [Security Audit #1](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48820599591)  
**Artifact ID:** `16543236148`  
**Artifact:** `marathi-design-studio-security-audit-48820599591`  
**Updated:** 2026-12-11

## Executed scanner evidence

All seven recorded workflow checks completed with exit code 0. The raw JSON reports and version logs are in the Actions artifact above; the artifact was downloaded and inspected.

| Scanner/check | Version / exact command | Target / execution result | Findings |
|---|---|---|---|
| npm CI | npm 10.9.2, `npm ci --ignore-scripts` | committed `package-lock.json`, exit 0 | install succeeded |
| npm audit | npm 10.9.2, `npm audit --audit-level=low --json` | committed lockfile, exit 0 | **0 vulnerabilities** at all severities |
| Gitleaks current files | 8.30.1, `gitleaks dir --redact --report-format json` | checked-out working tree, exit 0 | **0 findings** |
| Gitleaks full history | 8.30.1, `gitleaks git --redact --report-format json` | complete Git history (`fetch-depth: 0`), exit 0 | **0 findings** |
| Semgrep | 1.189.0, `semgrep scan --config p/javascript --config p/secrets --error --json` | 71 files, exit 0, no scan errors | **0 findings** |
| OSV-Scanner | 2.7.1 (scalibr 0.5.3), `osv-scanner scan source -r . --format json` | repository manifests/lockfiles, exit 0 | **0 vulnerabilities reported** |
| Preview HTTP verification | Python standard library, `tools/deployment-verification.py` | `https://eb9ec364.marathi-design-studio-preview.pages.dev`, 25 paths, exit 0 | **0 failed checks** |

Run execution time recorded in the artifact: `2026-12-11T16:03:36Z`. The exact scanner statuses are preserved in `scanner-status.tsv`; it records seven rows, all exit code `0`. npm reported “found 0 vulnerabilities”; OSV JSON results were empty; Gitleaks JSON reports were empty; Semgrep returned 0 results and no errors.

Pinned scanner release references:
- Gitleaks: https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1
- Semgrep: https://github.com/semgrep/semgrep/releases/tag/v1.189.0
- OSV-Scanner: https://github.com/google/osv-scanner/releases/tag/v2.7.1

## Static pattern review — 13 text matches manually classified

The workflow's supplementary pattern inventory is a source locator, not a vulnerability scanner. It found 13 textual matches. Each was inspected against its context:

| Location | Pattern | Disposition |
|---|---|---|
| `js/app.mjs:652` | `.innerHTML` | Fixed modal markup is selected from an internal constant object with four known keys. No user-entered content is interpolated. |
| `js/app.mjs:685` | `.innerHTML` | Festival banner uses the fixed `FESTIVALS` data catalog, computed date difference and fixed button markup. No user-controlled HTML value is used. |
| `legacy/index.legacy.html:794,795,818,823,831,881,903` | `.innerHTML` (7 matches) | Historical reference only. This file is not part of the deployed 24-asset runtime manifest and is not imported by the modular app. Preserved unchanged by requirement. |
| `legacy/index.legacy.html:889` | `fetch(` | Embedded service-worker text in the unused legacy reference; not registered by the current app. |
| `sw.js:35,52` | `fetch(` (2 matches) | Runtime service worker only handles GET requests, checks that the URL origin equals its own origin, then uses cache/network fallback. No user data is POSTed. |
| `tools/verify.mjs:189` | `fetch(` | CI test verifier calls its own loopback HTTP server at 127.0.0.1; it does not send user application data to an external service. |

**Disposition:** The 13 matches are reviewed as non-findings in the current application context. This does not prove absence of all injection or privacy risks; code changes must be rescanned and new sinks reviewed.

## Deployed preview header evidence

The preview verifier recorded HTTP 200 for the homepage and all 24 static resources (25 paths including root). It checked and found:
- Content-Security-Policy
- Strict-Transport-Security
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy

The CSP includes `default-src 'self'`, `script-src 'self'`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'` and `frame-ancestors 'none'`. It permits only the required Google Fonts hosts for styles/fonts and includes `img-src 'self' data: blob: https:`. The two CSP-sensitive test harness adjustments were made only in a temporary validation copy; the CSP was not relaxed.

## Outstanding checks and limits

- GitHub-native Dependabot, code-scanning and secret-scanning alert APIs were not exposed through the connected GitHub read interface. Their state is **NOT VERIFIED**, not “no alerts”.
- Browser requests to external font hosts are expected by the HTML/CSP. No dedicated independent packet-capture or network proxy audit was performed.
- Physical-device privacy behavior, browser storage inspection on all target browsers, Safari and physical print-to-PDF remain unverified.
- Scanner zero findings do not constitute a warranty that the app is free of vulnerabilities. New source commits must rerun the workflow; each new non-zero result needs triage and disposition.

**Decision:** Automated scanners executed successfully with zero findings. The documented static-pattern matches were contextually reviewed. GitHub-native alert state and several physical-device/manual checks remain unverified.
