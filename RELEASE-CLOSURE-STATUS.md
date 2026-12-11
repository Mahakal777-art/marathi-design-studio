# Marathi Design Studio — Execution Status

**Release state: OPEN — NOT CERTIFIED**

## Repository creation

- Requested GitHub repository: `Mahakal777-art/marathi-design-studio`
- Authenticated account: `Mahakal777-art`
- GitHub GET repository lookup: HTTP 404 Not Found; repository is also absent from the 7 repositories visible to the installed GitHub integration.
- The connected GitHub tool catalog exposes repository read/write, branch, blob, tree and commit operations, but exposes no repository-creation operation or POST `/user/repos` action. The local `gh` CLI is not installed.
- Existing visible repositories show admin/push permissions, but this does not establish account-wide repository-creation permission. No claim of repository creation or permission denial is made.

## Local source repository

- Local path: `/mnt/data/marathi-design-studio`
- Imported source archive: `/mnt/data/marathi-design-studio-source.zip`
- Source archive SHA-256: `f1e793bbe6c81362e96f7f9f48aeb959279040a7a8edbb3dfc237fe4859f86e6`
- Original source files imported: 39
- Baseline import commit on local `main`: `e145593b497414d3e647c4ec65838237d4e679b0`
- Working branch: `release/127-acceptance-closure`
- Git remote: none; no GitHub push or Actions run has occurred.
- All 39 original archive paths exist. 37 files remain byte-identical; `tools/unit-tests.mjs` contains the portable legacy-integrity assertion change and `tools/browser-tests.py` contains the documented smoke-report/trace/screenshot instrumentation.
- Legacy file SHA-256: `8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374` (matches original archive).

## Changes on release branch

1. `.github/workflows/ci.yml` — deterministic baseline workflow for PRs and `release/**` pushes; runs Node tests, reporter unit tests and existing grouped browser smoke scenarios; emits JSON/HTML reports, traces and failure screenshots; uploads logs/evidence.
2. `requirements-ci.txt` — pinned Playwright/Python dependencies.
3. `ACCEPTANCE-GATE.md` — explicitly prevents baseline smoke CI from being mistaken for A001–A127 certification.
4. `.gitignore` — excludes local test artifacts.
5. `tools/unit-tests.mjs` — replaces non-portable sibling-folder baseline lookup with immutable SHA-256 comparison. Initial run reproduced ENOENT at `/mnt/data/source/legacy/index.legacy.html`; after correction, fresh full suite passed.
6. `tools/browser-tests.py`, `tools/browser_evidence.py`, `tools/test_browser_evidence.py` — write per-scenario JSON/HTML smoke results, Playwright trace and failure screenshots; reporter tests verify PASS/FAIL/BLOCKED are never conflated.

## Verification

- `npm ci`: PASS.
- `npm test`: PASS, 20/20 Node tests, 0 failures; fresh run after final code commit.
- Workflow YAML syntax parse: PASS.
- Browser evidence reporter tests: 2/2 PASS.
- Local browser attempt: 1 BLOCKED navigation result; JSON/HTML report and Playwright trace were generated.
- Pinned installed Python packages: Playwright 1.57.0, greenlet 3.5.1, pyee 13.0.1.
- Local Playwright browser run: BLOCKED before app load by host Chromium policy, `net::ERR_BLOCKED_BY_ADMINISTRATOR`; no browser acceptance was marked PASS.
- GitHub Actions: NOT RUN; no GitHub repository exists and no remote can be pushed.

## Acceptance certification

The current detailed register contains exactly 127 unique IDs:

| Status | Count |
|---|---:|
| PASS | 25 |
| FAIL | 0 |
| BLOCKED | 102 |
| NOT RUN | 0 |
| Total | 127 |

This is not a 127-case Playwright run. The 25 PASS entries are the previously evidenced source/unit/package checks. The 102 BLOCKED entries remain uncertified. A051, A052, A056, A071 and A073 require direct functional browser execution.

## External verification and deployment

- TinyFish: NOT AVAILABLE in the connected tool set; no session or cloud-browser evidence.
- Cloudflare Pages production deployment: NOT PERFORMED.
- Existing Cloudflare upload ZIP SHA-256: `688f4f9d1bd0978ea2005a73d86fe3b941ecfbadf551b209f434eb9fba6ba765`.
- This ZIP is a locally verified deployment package, not proof of a Cloudflare-hosted runtime.

## Release decision

**OPEN — NOT CERTIFIED.** Repository creation, GitHub Actions execution, 127 independent acceptance tests, TinyFish and production deployment remain outstanding. No production deployment, merge or remote push was performed.
