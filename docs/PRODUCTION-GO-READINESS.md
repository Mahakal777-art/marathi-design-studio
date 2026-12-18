# MDS Production GO Readiness

**Decision: NO-GO.** This document defines the controlled path to a future Production GO. It does not authorize or perform a production deployment.

## Verified baseline at preparation

- Repository: \`Mahakal777-art/marathi-design-studio\`
- Working branch: \`go/launch-readiness\`
- Candidate at the start of this readiness change: \`577e21b7731b31a56f7daeeedfacf3c0adfea2de\`
- Acceptance register: **125 PASS / 2 BLOCKED / 0 FAIL / 0 NOT RUN**. The remaining criteria are A068 (physical Android/iOS touch-operation evidence) and A115 (physical Android/iOS mobile accessibility-control evidence).
- Owner decision sheet: **NOT APPROVED**. Four commercial/privacy/operations decisions remain undecided: refund/reversal, retention/deletion, support contact/SLA, and pricing/tax terms.
- Production payments are configured as disabled. They must remain disabled until a separate explicit owner decision and matching implementation/terms are approved.

## Latest preview candidate verified — workflow #246

Preview Release [#246](https://github.com/Mahakal777-art/marathi-design-studio/actions/runs/50279800109) completed **SUCCESS** on exact SHA `577e21b7731b31a56f7daeeedfacf3c0adfea2de`.

- Pages preview: https://295b7210.marathi-design-studio-preview.pages.dev
- Preview Worker: https://marathi-design-studio-platform.patilhemantt.workers.dev
- Worker and Pages both exposed the same exact SHA.
- A116 deployed browser check: **PASS**; 24 modules, 0 missing; app booted; all 6 business poster choices rendered; 0 failed requests, page errors or console errors. Navigation returned HTTP 200 on its first recorded attempt; the bounded retry remains a safety net, not a reason to accept a persistent 404.
- Pages runtime/security check: **43 paths / 0 failures**.
- M314 owner-console browser check: **PASS**.
- Route audit: **77 static assets, 12 method routes, 0 failures, 0 blockers**, `pages_worker_sha_matches_worker: true`.
- Required CI and Security Audit: **SUCCESS**.
- The one-time isolated live Model 3 preview CRUD/analytics/UPI-pending E2E job was **SKIPPED**; no result is claimed for that flow.

This preview verification does not close A068/A115 and is not production certification.

## Production runtime mismatch — P0

The read-only Cloudflare inspection on 2026-12-18 observed:

- Production Worker active version: \`db55fbd8-1a7f-484d-b8ca-b6f3d2332880\`, serving 100% traffic. Its non-secret \`BUILD_SHA\` is \`f8ef9d9579f8a1ac9a898ca0305295ae04b584af\`; \`PAYMENTS_ENABLED=false\`.
- Latest successful production Pages deployment: \`73218022-cc6a-492c-a767-f8a1ef26a6d2\`, commit \`2b0faba31f4f0fdb2603aacb4b02944d72d46cad\`.
- A previously successful production Pages deployment exists for the Worker SHA \`f8ef9d9579f8a1ac9a898ca0305295ae04b584af\`: deployment \`3e1029e7-0e78-468a-ae66-406061165795\`.

The live Worker/Pages pair is mismatched. No production repair, deploy, migration, payment enablement or database write was performed. The new read-only preflight requires the current Worker health/version to agree, the live Pages build-info to agree with its latest successful deployment record, and a successful main-branch Pages deployment matching the active Worker SHA to exist as a paired rollback target. A mismatch is permitted only when that historical rollback pair is verified; it is reported explicitly. If a later authorized deploy attempt fails, both Worker and Pages are rolled back to that same SHA and a final health/build-info check must confirm the common baseline. Without a matching rollback target or a correct live Pages identity, deployment is blocked.

## Fail-closed release controls added

The production release workflow is changed so:

1. A push to \`main\` can run Required CI and Security Audit but cannot deploy production.
2. Production deployment is possible only through \`workflow_dispatch\` on \`main\`, with \`authorize_production_deploy=true\` and the exact typed confirmation \`DEPLOY <full main SHA>\`.
3. The deploy job uses the GitHub Environment named \`production\`. Repository administration must configure required reviewers and restrict deployment branches to \`main\`; declaring an environment in YAML alone does not create reviewer protection.
4. \`tools/production-go-gate.py\` fails closed unless the traceability register contains exactly A001–A127, every row is PASS, and all four owner decisions are explicitly approved.
5. \`tools/production-runtime-preflight.py\` reads the active Worker version, its BUILD_SHA/bindings, Worker health, the latest successful Pages deployment and live Pages build-info. It requires one common SHA and returns the verified paired rollback IDs. It performs no Cloudflare writes.
6. Optional production D1 migration remains explicitly opt-in and defaults to false.

## Promotion boundary — P0

The safeguards above are currently committed to `go/launch-readiness`; they are **not yet present on the current `main` branch**.

At the time of inspection:

- `main` was `2f9425db45fa136d07fd5a4a194dc5541e1f97f8`.
- The release candidate `go/launch-readiness` was 542 commits ahead of that `main` snapshot.
- `.github/workflows/production-release.yml` was not present on `main`.
- GitHub reported `main` as unprotected, with no repository rulesets returned.

Therefore, the new authorization gate only becomes the active production-release workflow after a reviewed promotion to `main`. Do not force-update `main`, merge the entire release branch blindly, or claim the production workflow is protected before the branch boundary is deliberately reviewed. The connected GitHub integration could not configure branch protection during this preparation.

## Branch protection state — P0

The GitHub read for this repository reported `main` as `protected: false` and returned an empty repository ruleset list. The current `main` SHA is `2f9425db45fa136d07fd5a4a194dc5541e1f97f8`; the reviewed candidate line was 542 commits ahead at the time of comparison. The production-release workflow is not present on that current `main` snapshot. The safeguards described above remain staged on `go/launch-readiness` until a reviewed promotion installs them on `main`.

The workflow now declares a `pull_request` trigger for `main`, so Required CI and Security Audit can report checks for the eventual promotion PR. Configure branch protection to require those checks after GitHub exposes their exact check names for that PR. The connected GitHub integration could not write branch-protection settings during this preparation.

## Remaining work before a Production GO

1. Obtain genuine physical Android/iOS evidence for A068 and A115. Desktop viewport emulation is not sufficient. Update the existing acceptance register only after evidence is captured.
2. The owner must decide and approve all four rows in \`docs/OWNER-DECISION-SHEET.md\`. Update customer-facing Privacy/Terms, checkout wording, backend behaviour and operating procedure to match those decisions. Do not invent support contacts or promise refund processing that the backend cannot perform.
3. A repository administrator must protect \`main\`: require pull requests and review, require the release CI/Security checks, dismiss stale approvals, block force-push/deletion and restrict bypass. The connected GitHub integration used during preparation could read branch metadata but could not change branch protection.
4. A repository administrator must configure the \`production\` Environment with required reviewers and deployment branch restriction \`main\`. Confirm those rules actually appear in GitHub Settings before calling the environment gate active.
5. Reconcile the current production Worker/Pages mismatch through an explicitly approved paired recovery/release plan. Do not assume that independently rolling back each service gives a consistent baseline. The new preflight must pass with a single SHA before any release can start.
6. Review the branch boundary before promotion. Do not force-push \`main\`, merge hundreds of commits blindly, or replace production from an unreviewed branch snapshot.
7. After every gate is closed, dispatch the workflow from \`main\`, use the exact SHA confirmation, obtain the protected Environment approval, leave D1 migrations disabled unless a separately approved additive migration is required, and inspect all production post-deploy evidence.
8. Keep payments disabled by default. Any future enablement requires a separate owner-approved decision and verified commercial/payment operations.

## Release decision

**Current state remains NO-GO.** A068, A115, owner policy approvals, GitHub branch/environment protection and the current production SHA mismatch are real blockers. The added automation is designed to stop rather than bypass any of them.

No production resource, production domain, production D1 database, production Worker or production Pages deployment was changed while preparing this gate.
