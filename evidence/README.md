# Machine-readable evidence

GitHub Actions workflows generate machine-readable results in the `evidence/security-audit/` artifact directory:

- `npm-audit.json`
- `gitleaks-working-tree.json`
- `gitleaks-history.json`
- `semgrep.json`
- `osv-scanner.json`
- `static-pattern-review.json`
- `deployment-verification.json`
- `scanner-status.tsv`
- scanner versions and execution metadata

The reports are uploaded as the Actions artifact `marathi-design-studio-security-audit-<run_id>`. Raw findings are not committed automatically because reports can contain secret-like values or source snippets. Redact data before moving selected findings into documentation.
