# Security Audit — Marathi Design Studio

**Audit state: PENDING EXECUTION — NOT CLEARED**  
**Release branch:** `release/127-acceptance-closure`  
**Baseline source commit:** `d87fcea7126dd6303acd65cf72f286f703ff1944`  
**Last updated:** 2026-12-11

## Evidence rules

A scanner is recorded as executed only after its command runs and produces a report. A scanner that has not run is **NOT RUN**. Exit code zero does not by itself validate every finding or prove the absence of application-level risks. Every finding must be reviewed against the source location and runtime behavior. No finding is suppressed by this workflow.

## Automated scanner workflow

Workflow: `.github/workflows/security-audit.yml`  
Reports: GitHub Actions artifact `marathi-design-studio-security-audit-<run_id>`  
Artifact directory: `evidence/security-audit/`

| Scanner/check | Pinned version or command | Scope | Current recorded state |
|---|---|---|---|
| npm audit | `npm audit --audit-level=low --json` | Committed npm lockfile and transitive dependencies | PENDING — workflow run required |
| Gitleaks working-tree scan | v8.30.1, `gitleaks dir` | Checked-out source files | PENDING — workflow run required |
| Gitleaks history scan | v8.30.1, `gitleaks git` | Complete Git history (`fetch-depth: 0`) | PENDING — workflow run required |
| Semgrep | v1.189.0, `p/javascript` and `p/secrets` | JavaScript modules, HTML and secrets patterns | PENDING — workflow run required |
| OSV-Scanner | v2.7.1, `osv-scanner scan source -r .` | Supported dependency manifests and lockfiles | PENDING — workflow run required |
| Static source pattern inventory | Python standard library | Dynamic evaluation, HTML insertion, document writes, network and beacon APIs | PENDING — workflow run required |
| Deployed preview verification | `tools/deployment-verification.py` | Homepage, 24 runtime paths, CSP and security headers | PENDING — workflow run required |

Pinned scanner release references:
- Gitleaks: https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1
- Semgrep: https://github.com/semgrep/semgrep/releases/tag/v1.189.0
- OSV-Scanner: https://github.com/google/osv-scanner/releases/tag/v2.7.1

## Manual review still required

The automated pattern inventory is a locator, not a finding disposition. Review must cover:
- Every `innerHTML` / HTML-string insertion, including whether values are constants or user-controlled.
- Every network call and external resource origin.
- CSP directives and deployed response headers.
- Browser storage boundaries for project text and uploaded images.
- Logs and browser-visible bundles for secrets or personal data.
- Scanner false positives, with file, line, rationale and supporting assertion.

## GitHub-native security features

Dependabot alert, code-scanning alert and secret-scanning alert endpoints were not available through the current connected GitHub read interface. Their state is **NOT VERIFIED**, not “no alerts”. Recheck them in the repository Security tab or with an authorized GitHub security API integration.

## Initial source observations (not a clean bill of health)

- `package-lock.json` contains only the project root package and no declared third-party npm packages. This reduces the npm dependency surface but does not replace an audit.
- `requirements-ci.txt` pins Playwright and its Python dependencies; OSV-Scanner is configured to inspect supported dependency manifests.
- The deployed preview returned Content-Security-Policy, HSTS, `nosniff`, Referrer-Policy and Permissions-Policy headers. The CI verifier will re-fetch them.
- The deployed CSP includes `default-src 'self'`, `script-src 'self'`, `object-src 'none'` and `frame-ancestors 'none'`.
- No scanner findings have yet been manually validated or dispositioned in this report.

**Decision: SECURITY REVIEW OPEN. Do not claim the project is vulnerability-free until the workflow runs and each finding is triaged.**
