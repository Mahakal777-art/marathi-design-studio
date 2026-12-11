# Machine-readable evidence

## Completed security audit

- Run: [Security Audit #2](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/48824595838)
- Artifact ID: `16544996020`
- Artifact name: `marathi-design-studio-security-audit-48824595838`
- Scanned commit: `19de22c1c22ec7d19d3caec3149fb6f028c3b0ba`
- Committed summary: `evidence/security-audit/run-48824595838-summary.json`
- Supplementary static-pattern dispositions: `evidence/security-audit/pattern-review-dispositions.json`

The run artifact includes npm audit, Gitleaks working tree/history, Semgrep, OSV-Scanner, source pattern inventory, deployment verification, scanner status TSV, tool versions and execution metadata. The raw artifact was downloaded and inspected. Every recorded scanner/check exit code was zero.

Raw scanner reports remain in the GitHub Actions artifact rather than being committed. This avoids copying raw source fragments or potentially secret-like scanner output into the repository. The committed summary contains counts and references only.
