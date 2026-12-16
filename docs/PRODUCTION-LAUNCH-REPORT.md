# MDS Production Launch Report

**Status:** PRODUCTION LIVE
**Repository:** `Mahakal777-art/marathi-design-studio`
**Branch:** `go/launch-readiness`
**Verified deployment commit:** `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`
**Report date:** 2026-12-16 (UTC)
**Report commit:** documentation-only commit on `go/launch-readiness` (the SHA is in the final chat response and in `git log`).

This is an evidence-based release record. All facts below come from checked-in commands and the local test runs recorded in `test-results/`. Items that were not verified, or that exist only as historical logs, are marked clearly.

---

## 1. Public URLs

| Surface | URL |
|---|---|
| Production Pages | https://marathi-design-studio-full.pages.dev |
| Production Worker | https://marathi-design-studio-platform-prod.patilhemantt.workers.dev |
| Preview Pages (branch alias) | https://go-launch-readiness.marathi-design-studio-preview.pages.dev |
| Preview Worker | https://marathi-design-studio-platform.patilhemantt.workers.dev |

Production Pages project: `marathi-design-studio-full`.
Production Worker script: `marathi-design-studio-platform-prod`.
Production Pages serves the same SHA as the production Worker (`api/health`, `build-info.json`).

## 2. Exact Git commit SHA

- Final deployed and tested commit: `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`
- Recent branch history:
  - `f8ef9d9` — `test(browser): run landing sample gallery check on every deployed host`
  - `524cb44` — `test(browser): use function predicates for assertions under strict CSP`
  - `76b5360` — `fix(model3): harden request limits, error handling, admin rate limits and atomic event metrics`
  - `95d7adf` — `merge: reconcile go/launch-readiness with deployed model-3 feature branch`
  - `997306a` — `test(worker): cover static assets binding availability`
- Application code in `f8ef9d9` is identical to `76b5360`. Commits `524cb44` and `f8ef9d9` change only `tools/browser-tests.py`.
- `main` was not modified.

## 3. Cloudflare deployment and version IDs

### Production
- **Pages canonical deployment:** `3e1029e7-0e78-468a-ae66-406061165795` (environment `production`, branch `main`, commit `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`)
- **Worker version:** `db55fbd8-1a7f-484d-b8ca-b6f3d2332880`
- **Worker deployment:** `5199c95e-4035-4548-9388-9d6246ecf5a7` (version at 100%, message `Git SHA f8ef9d9579f8a1ac9a898ca0305295ae04b584af`)
- Production bindings after deploy: D1 `mds-prod` (`f5c0b6a8-bfa3-446e-8784-1800bb5dd55a`), queue `mds-prod-analytics`, ASSETS, `BUILD_SHA=f8ef9d9579f8a1ac9a898ca0305295ae04b584af`, `PAYMENTS_ENABLED=false`.
- Production secret names present (values not recorded): `ADMIN_VERIFICATION_TOKEN`, `PAYMENT_UPI_VPA`, `RATE_LIMIT_SALT`.

### Preview
- **Pages preview deployment:** `6e5e280b-9ce1-432c-a5bf-fa8a92ca9a59`, alias `https://go-launch-readiness.marathi-design-studio-preview.pages.dev`, commit `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`
- **Worker version:** `d236dce4-049b-4f8b-b7df-e9bf92813c77`
- **Worker deployment:** `525c48c5-3332-4904-b7c6-2ed6f5f1a632` (version at 100%)
- Preview bindings: D1 `mds-model3-preview` (`ad838324-4b62-46b8-af81-d500471cd72a`), queue `mds-analytics`, ASSETS, `PAYMENTS_ENABLED` enabled.

## 4. Preview and production deployment verification results

Both environments were verified at commit `f8ef9d9579f8a1ac9a898ca0305295ae04b584af`.

| Check | Preview | Production |
|---|---|---|
| `tools/deployment-verification.py` | PASS, 25/25 runtime paths, 0 failures | PASS, 25/25 runtime paths, 0 failures |
| `tools/route-audit.py` | PASS, 0 failures, 0 blocked, 65 assets, 12 method routes, Worker/Pages SHA match | PASS, 0 failures, 0 blocked, 65 assets, 12 method routes, Worker/Pages SHA match |
| `tools/live-worker-smoke.py` | PASS | PASS |
| `/api/health` | `commit_sha` matches, `assets:true`, `db:true`, `analytics:true`, `payments_enabled:true` | `commit_sha` matches, `assets:true`, `db:true`, `analytics:true`, `payments_enabled:false` |
| `/build-info.json` | `commit_sha` matches | `commit_sha` matches |
| Public browser suite | 56 PASS, 0 FAIL, 0 BLOCKED | 56 PASS, 0 FAIL, 0 BLOCKED, 0 skipped |

Production public checks (observed):
- `/` returns HTTP 200 with CSP (`script-src 'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`.
- `/assets/fonts/fonts.css` returns HTTP 200 `text/css`.
- `/sw.js` returns HTTP 200 with JavaScript MIME type.
- `/owner.html` returns HTTP 200, is `noindex`, and rejects unauthenticated payment list requests.
- Unauthenticated owner payment API requests are not cached.
- Production payment QR endpoint returns HTTP 503 with the Marathi disabled message, as configured.

Raw outputs: `test-results/prod-deployment-verification.json`, `test-results/preview-deployment-verification.json`, `test-results/prod-route-audit.json`, `test-results/preview-route-audit.json`, `test-results/prod-route-audit.md`, `test-results/preview-route-audit.md`.

## 5. Test results

Run on the final branch HEAD `f8ef9d9579f8a1ac9a898ca0305295ae04b584af` unless marked historical.

| Test | Result | Source |
|---|---|---|
| Node tests (`npm test`) | 34 pass, 0 fail | Local run on final HEAD |
| Model-3 tests (`npm run test:model3`) | 45 pass, 0 fail | Local run on final HEAD |
| Worker ASSETS binding (`node --test worker/tests/assets-binding.test.mjs`) | 3 pass, 0 fail | Local run on final HEAD |
| Additive migration checker (`tools/check-additive-migrations.py`) | PASS, 5 migration files | Local run on final HEAD |
| Local D1 migration replay (`tools/test-local-d1-migrations.py`) | PASS, versions 1–5, trigger present | Local run on final HEAD |
| Atomic event metrics integration (`tools/test-offer-events-atomic.py`) | PASS, 7 checks, exit 0 (local D1 only; remote D1 untouched) | `test-results/atomic-final.log` |
| Worker config contract (`tools/verify-worker-config.py`) | PASS, includes production env | Local run on final HEAD |
| Hosted browser suite, production | 56 PASS, 0 FAIL, 0 BLOCKED, 0 skipped | `test-results/prod-browser/report.json`, `test-results/prod-browser-run-final.log` |
| Hosted browser suite, preview | 56 PASS, 0 FAIL, 0 BLOCKED | `test-results/preview-browser/report.json`, `test-results/preview-browser-run-final.log` |

Notes:
- The browser report keeps `acceptance_certification: false`.
- The atomic test proves: migration 0005 preserves existing `offer_events` and `daily_offer_metrics` rows; re-apply is idempotent; all four event types increment once and duplicate delivery is ignored; unknown offer events are ignored without metrics; a failed metrics update rolls back the `offer_events` insert; retry persists once and does not double count.
- Browser test harness change in `524cb44`: string Playwright predicates were replaced with function predicates because the deployed `script-src 'self'` CSP blocks eval. The assertions are unchanged.
- Browser test harness change in `f8ef9d9`: removed an obsolete pre-launch skip so the landing sample gallery check runs on production too. No test is skipped.

## 6. D1 migration history 0001–0005

Both preview D1 and production D1 show the same applied history in `d1_migrations`:

1. `0001_model3.sql` — `model3-offers-payments-analytics`
2. `0002_payment_event_idempotency.sql` — `payment-event-idempotency`
3. `0003_admin_sessions.sql` — `short-lived-admin-sessions`
4. `0004_idempotency_request_fingerprint.sql` — `offer-create-request-fingerprint`
5. `0005_offer_event_daily_metrics_atomic.sql` — `offer-event-daily-metrics-atomic`

Migration 0005 adds the trigger `trg_offer_events_daily_metrics` (`AFTER INSERT ON offer_events`). It performs one atomic `INSERT ... ON CONFLICT DO UPDATE` into `daily_offer_metrics`. An ignored duplicate event insert does not fire the trigger. The trigger exists in both preview and production D1. The migration is additive only.

## 7. Offer creation and public-link verification

These write-flow checks ran live on the **preview** environment with disposable test data, using the same application code now deployed. They were run at preview commit `76b5360` (application code identical to final `f8ef9d9`); the final commit `f8ef9d9` also passed route, smoke and browser verification.

Verified on preview live:
- Create offer, create idempotency, edit offer.
- Public offer page renders, poster renders, QR renders.
- `page_view` event is recorded and counted.
- Disable offer, delete offer, unknown offer returns 404.
- Pending payment orders survive offer changes where expected.
- HTML escaping works on the offer page and poster SVG.
- Wrong owner token returns 403.
- Hostile `Origin` returns 403; oversized request body returns 413.
- Disable leads to unavailable page; expiry leads to unavailable page and event ingest returns 410.
- All four event types increment `daily_offer_metrics` once each `(1,1,1,1)`; duplicate delivery is ignored.
- Cleanup removed all synthetic rows (zero residuals). Pre-existing preview rows were preserved.

Evidence files present locally: `test-results/preview-e2e-state.json`, `test-results/preview-e2e-cleanup.json`, `test-results/extra-e2e-a-state.json`, `test-results/extra-e2e-a-cleanup.json`, `test-results/extra-e2e-b-cleanup.json`, `test-results/extra-poster.svg`. The original live E2E console logs were not saved as files; the cleanup JSON files are the available records. `test-results/live-extra-check.py` and `test-results/cleanup-extra-a.mjs` were temporary helper scripts (uncommitted, under ignored `test-results/`).

No synthetic business or offer was written to production.

## 8. UPI payment verification results from preview

Verified on the preview environment only (disposable data):
- ₹99 monthly order (`pro_monthly`) created, with QR, pending UTR, duplicate UTR rejection.
- Second order and ₹499 annual order (`pro_yearly`, 49900 paise, `am=499.00`, 365 days) created with QR, pending UTR.
- Unauthenticated payment verify/list requests return 403.
- No entitlement is granted before owner verification.
- Pending UTR flow remains manual: owner verification is required.
- Payment cleanup removed synthetic test orders. Residuals: 0.

Available evidence files: the preview E2E state/cleanup JSON files listed in section 7. No automated bank verification was performed or claimed. UPI verification stays manual.

## 9. Production payments status

**DISABLED.** Production Worker has `PAYMENTS_ENABLED=false` after deploy.
- Health output on production shows `payments_enabled:false`.
- Production payment QR endpoint returned HTTP 503 with the Marathi disabled message.
- No production payment data exists (0 rows in `payment_orders` before and after).

## 10. A001–A127 certification status

**NOT CERTIFIED.**
- Browser reports keep `acceptance_certification: false`.
- This launch did not claim A001–A127 certification.
- `A001–A127` wording and `legacy/index.legacy.html` were preserved; no acceptance wording was changed.
- Existing acceptance documentation under `docs/` was not modified.

## 11. Production database preservation evidence

Production D1: `mds-prod`, ID `f5c0b6a8-bfa3-446e-8784-1800bb5dd55a`.

| Item | Before launch changes | After deployment |
|---|---|---|
| `businesses` | 0 | 0 |
| `offers` | 0 | 0 |
| `offer_events` | 0 | 0 |
| `daily_offer_metrics` | 0 | 0 |
| `payment_orders` | 0 | 0 |
| `audit_events` | 0 | 0 |
| `d1_migrations` | 0001–0004 | 0001–0005 |
| Triggers | none | `trg_offer_events_daily_metrics` |

- Only migration 0005 was applied to production D1.
- No reset, replace, or delete operation was used on any existing database.
- Production Time Travel bookmarks:
  - Before migration: `00000006-00000000-00005143-48aa64c5e964579b0dfb1c87df403f26`
  - After deployment: `0000000b-00000000-00005143-06c8bbcfc6947bca9a6af2c1e312807b`
- Preview D1 after cleanup: businesses 1, offers 1, offer_events 0, daily_offer_metrics 0, payment_orders 0, audit_events 90. The 1/1 pre-existing rows and the audit history were preserved; synthetic test rows were removed. Preview Time Travel bookmarks:
  - Before migration: `000000b5-00000000-00005143-f2a2bf5d49fa2ca0771177d9b45dc3a3`
  - After deployment: `000000be-00000000-00005143-1a6225eccb60c5c424d947a57506706e`

## 12. Rollback references

### Production
- **Worker rollback version:** `6ba64a73-9a47-4f51-81de-519076517c27` (previous production deployment `4a389fc0-f078-4db6-8b7d-222ac4c9e0fd`, commit `fd950ee`)
- **Pages rollback deployment:** `a805137f-dcf7-44bd-9b9f-830f4bacf397` (commit `fd950ee`)
- **D1 pre-migration bookmark:** `00000006-00000000-00005143-48aa64c5e964579b0dfb1c87df403f26`

Rollback notes:
- Roll back Worker using the Cloudflare dashboard or `wrangler rollback 6ba64a73-9a47-4f51-81de-519076517c27 --config wrangler.toml --env production`.
- Roll back Pages in Cloudflare Pages deployments to `a805137f-dcf7-44bd-9b9f-830f4bacf397`.
- Migration 0005 is additive and safe to leave in place on a code rollback.
- A D1 Time Travel restore is destructive to later writes. Use the bookmark only if a database restore is truly required.

### Preview
- Worker baseline before launch work: `4ecbaf8d-41ad-4f26-b8ae-e63875b74b29`
- Pages baseline before launch work: `0006718d-5261-40a6-b5a2-d1d24e7f77d4`
- D1 pre-migration bookmark: `000000b5-00000000-00005143-f2a2bf5d49fa2ca0771177d9b45dc3a3`

## 13. Remaining risks and future actions

1. **Production payments are disabled.** Enabling payments needs an owner decision. It also needs a config change to `PAYMENTS_ENABLED=true` on the production Worker, followed by a new smoke test. Do not enable production payments without explicit approval.
2. **UPI verification is manual.** No automated bank verification exists or is claimed.
3. **A001–A127 is not certified.** Full acceptance wording certification is still open.
4. **Production Pages was deployed by direct upload on branch `main`.** A future git-connected deployment from an older `main` could replace this release. Fast-forward `main` to `go/launch-readiness` only when the owner approves.
5. **Live write-flow logs are historical.** The preview E2E write-flow tests ran at `76b5360` with identical application code. The final commit `f8ef9d9` changed only the browser test harness and was verified with route audit, smoke, and browser suites. The original E2E console logs are not stored; only state/cleanup JSON files remain.
6. **Isolated Wrangler auth copy.** The temporary worktree contains a gitignored `.wrangler/` auth copy used for deployment. It is not committed. Remove or secure it when the worktree is no longer needed.
7. **Temporary live test helpers.** Scripts under `test-results/` (ignored by git) were used for live checks and token reads. They are not part of the release and must not be committed.

## 14. Evidence artifact paths and test report references

All paths are relative to the repository root and are under gitignored `test-results/` unless noted.

| Purpose | Path |
|---|---|
| Production deployment verification | `test-results/prod-deployment-verification.json` |
| Preview deployment verification | `test-results/preview-deployment-verification.json` |
| Production route audit | `test-results/prod-route-audit.json`, `test-results/prod-route-audit.md` |
| Preview route audit | `test-results/preview-route-audit.json`, `test-results/preview-route-audit.md` |
| Production browser report and log | `test-results/prod-browser/report.json`, `test-results/prod-browser-run-final.log` |
| Preview browser report and log | `test-results/preview-browser/report.json`, `test-results/preview-browser-run-final.log` |
| Atomic event metrics test log | `test-results/atomic-final.log` |
| Local baseline browser log (historical) | `test-results/browser-run.log` |
| Preview write-flow test state and cleanup | `test-results/preview-e2e-state.json`, `test-results/preview-e2e-cleanup.json`, `test-results/extra-e2e-a-state.json`, `test-results/extra-e2e-a-cleanup.json`, `test-results/extra-e2e-b-cleanup.json` |
| Prepared Pages upload outputs | `test-results/pages-preview-output/`, `test-results/pages-prod-output/` |
| Live test helper scripts (temporary) | `test-results/live-extra-check.py`, `test-results/cleanup-extra-a.mjs` |

Existing project documentation under `docs/` was preserved and not edited by this report.
