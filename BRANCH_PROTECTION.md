# Branch protection for `main`

## Why PR checks did not auto-start

PR #23 was `mergeStateStatus: DIRTY` because `origin/main` had newer commits that conflicted with the branch in `docs/EXECUTION_HANDOVER.md` and `sw.js`. While a PR has unresolved merge conflicts, GitHub does not create the merge commit needed to trigger `pull_request` workflows.

Fix applied: `origin/main` was merged into `feat/checkout-visible-qr` with conflicts resolved. The next push started `pull_request` CI, Security Audit and Production Release runs automatically (no `workflow_dispatch`).

The workflows already have correct triggers after the sync:
- `.github/workflows/ci.yml`: `pull_request` (all branches), `push` to `release/**`, `workflow_call`, `workflow_dispatch`.
- `.github/workflows/security-audit.yml`: `pull_request` to `main`, `release/**`, `feature/model-3-local-business-offers`, plus `workflow_call` and `workflow_dispatch`.
- No `paths` filters, no draft-only exclusion, no fork-only rule, and concurrency uses `run_id` so it does not cancel earlier runs.

## Current repository state

`GET /repos/Mahakal777-art/marathi-design-studio/branches/main/protection` returned:

```
HTTP 404: Branch not protected
```

The token available in this session can read branch metadata but repository settings must be applied by the owner.

## Exact required-checks setting for `main`

Enable **Require status checks to pass before merging** on `main`.

Required check contexts (exact names shown by GitHub Actions on a PR):
1. `Unit and browser smoke tests (not A001-A127 certification)` — from `Marathi Design Studio CI`
2. `Dependency, secret, static and preview security checks` — from `Marathi Design Studio Security Audit`

Also keep these production-release reusable checks visible/required if GitHub lists them separately:
3. `Required CI / Unit and browser smoke tests (not A001-A127 certification)`
4. `Required security audit / Dependency, secret, static and preview security checks`

Recommended settings:
- Require a pull request before merging.
- Require status checks to pass; require branches to be up to date before merging (`strict: true`).
- Do not allow force pushes or deletions.
- Require conversation resolution if the owner wants review comments resolved before merge.
- Do not require approvals from the same author if Hemant is the only reviewer; set required approvals to `0` unless another reviewer is available.

## Owner command (run after reviewing)

Save this JSON as `branch-protection.json` locally:

```json
{
  "required_status_checks": {
    "strict": true,
    "contexts": [
      "Unit and browser smoke tests (not A001-A127 certification)",
      "Dependency, secret, static and preview security checks"
    ]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": true,
    "require_code_owner_reviews": false,
    "required_approving_review_count": 0
  },
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
```

Then:

```bash
gh api -X PUT repos/Mahakal777-art/marathi-design-studio/branches/main/protection \
  --input branch-protection.json
```

Verify:

```bash
gh api repos/Mahakal777-art/marathi-design-studio/branches/main/protection
```

If the owner prefers the GitHub UI: Settings → Branches → Add branch protection rule → pattern `main` → Require a pull request before merging → Require status checks to pass → add the two check names above → Require branches to be up to date → Save.
