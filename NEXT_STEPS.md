# NEXT_STEPS

## Scope note (2026-12-20 continuation)
Repo: `Mahakal777-art/marathi-design-studio`. Branch: `feat/checkout-visible-qr`, draft PR #23. Production (`main`, production Worker/Pages/D1/secrets) was not changed.

## Done in this continuation
- **Phase 1 staging:** owner set staging secrets; re-verified only booleans via `/api/health`: `payments_configured:true`, `payments_config_missing:[]`, `telegram_configured:true`. Synthetic staging checkout created; QR decoded with zxing-cpp; decoded `pa/pn/am/tn/cu` matched the Worker's env-derived payment-intent response in memory (values never printed); unique paise suffix 1–99 checked; refresh reused same order; 390px + 1280px browser walkthrough passed (34 checks). Screenshots stayed in ignored `test-results/`; never committed. Three synthetic pending orders were created for repeated checks (no UTR, no entitlement); synthetic offers were disabled/deleted.
- **Phase 2 merge gate:** root cause was PR #23 `mergeStateStatus: DIRTY` (conflicts with `main` in `docs/EXECUTION_HANDOVER.md` + `sw.js`); fixed by merging `origin/main` into the feature branch. Pull-request CI, Security Audit and Production Release runs then auto-started on push (no `workflow_dispatch`). `BRANCH_PROTECTION.md` documents exact required check names. `GET .../branches/main/protection` returned HTTP 404 `Branch not protected`; owner must apply.
- **Phase 3 design:** audited checkout/status foundation (tokens light+dark, Inter + Noto Sans Devanagari self-hosted, components, reduced motion, i18n key parity test already present). Applied the same calm palette, tokens, fonts, dark mode, focus rings and reduced-motion rules to the Worker-served owner console and legacy owner shell. Lighthouse mobile on local checkout: performance **74**, accessibility **100**.
- **Phase 4:** added `PROD_CUTOVER.md` (document only) with backup/export, additive 0006+0007 migration, stdin-only secret commands with `<PAYEE_NAME>`/`<UPI_VPA>`/`<TELEGRAM_CHAT_ID>` placeholders, deploy, smoke, rollback and first-real-payment checklist.
- **Phase 5:** final local tests, secret scan and auto changes checks run before report; see final report.

## Still open / owner actions
1. Apply `BRANCH_PROTECTION.md` on `main` (currently unprotected). Required contexts: `Unit and browser smoke tests (not A001-A127 certification)` and `Dependency, secret, static and preview security checks`.
2. Production workflow trigger audit: `.github/workflows/production-release.yml` auto-runs CI + Security Audit on push/PR to `main`, but production deploy jobs are guarded by `github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'` plus explicit `authorize_production_deploy` + `DEPLOY <main-sha>` confirmation; it cannot auto-deploy on merge. GitHub environment `production` exists but currently has **no protection rules / required reviewer**; owner should add required reviewer protection for a true approval gate.
3. Production promotion is not executed. Follow `PROD_CUTOVER.md` only after explicit approval; production `PAYMENTS_ENABLED` stays `false` until separately approved.
4. Staging final-SHA deploy and auto PR checks are triggered after final push; confirm their run links in the final report/PR.
