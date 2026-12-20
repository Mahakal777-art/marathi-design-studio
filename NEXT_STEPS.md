# NEXT_STEPS

## Scope note (2026-12-20)
The handover brief named `Mahakal777-art/KaamSetu`; this workspace is
`Mahakal777-art/marathi-design-studio`. The checkout improvement was applied to
the existing manual-UPI order flow. Production (`main`, production Worker/Pages/D1,
production secrets) was not changed.

## Done in this change
- Canonical payee config: `UPI_VPA` + `UPI_PAYEE_NAME`, with legacy fallback
  `PAYMENT_UPI_VPA` / `PAYMENT_PAYEE_NAME`. Missing config fails closed in Marathi +
  English; `/api/health` reports binding NAMES only.
- Order-specific UPI QR (`checkout.html`, mr default + en) linked from editor payment
  actions. QR encodes `pa`, `pn`, `am`, `cu=INR`, `tr`, `tn`; decoded in tests.
- 24-hour order TTL for new orders; unique paise suffix 1–99 per base amount; pending
  orders reserve suffix until expiry + 48 hours; pool exhaustion returns bilingual 503.
- UTR submission requires exactly 12 digits and never activates entitlement. Public
  status endpoint `/api/payments/{ref}` exposes pending/submitted/expired/approved/
  rejected/reversed states without claiming settlement.
- Owner console: oldest-first submitted list, expiry badge, duplicate-payment warning,
  `Approve payment · Verify bank credit`, explicit `Approve late payment` with audit
  `payment.late_approved`, and `Reversed / refund review` wording (refund is outside app).
- Additive migration `0007_payment_order_unique_paise_suffix.sql` added.
- Local browser walk-through PASS: 13 checks, 390/1280 screenshots in `docs/screens/`.
  `npm test` 44/44, `npm run test:model3` 62/62, route tests 12/12, QR decode PASS,
  additive migration checker PASS (7), secret-pattern scan PASS.
- Staging preview release SUCCESS on commit `b8b71b2` (run 50592424573): Worker and
  Pages deployed, preview D1 migrations `0006` and `0007` applied, route audit
  89 assets / 13 method routes / 0 failures.
  Pages: https://1f01b071.marathi-design-studio-preview.pages.dev
  Worker: https://marathi-design-studio-platform.patilhemantt.workers.dev

## Not finished / blockers
1. **REAL owner blocker (staging payments):** staging health reports
   `payments_configured:false`, `payments_config_missing:["UPI_PAYEE_NAME"]`
   (`UPI_VPA` resolves via legacy `PAYMENT_UPI_VPA`). Set secret `UPI_PAYEE_NAME`
   (and optionally canonical `UPI_VPA`) on the preview Worker. Until then checkout
   fails closed as designed and a live staging QR/payment walk-through cannot run.
2. Staging Telegram notifications are not configured (`telegram_configured:false`).
   Owner must set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` if alerts are wanted.
3. Production promotion was not authorized or attempted. `main`, production Worker,
   Pages and D1 remain untouched.
4. Live bank-credit verification, real UPI transfer, physical-phone scanning,
   recurring mandates and manual refunds remain outside automated verification.
5. Automatic `pull_request` CI checks did not start for the last pushes; CI and
   Security Audit were run via `workflow_dispatch` on the exact tested SHA
   `b8b71b2` (runs 50591632554 and 50591635727, both SUCCESS). Re-run PR checks
   after the branch head update if GitHub requires them.
6. Scanner allowlist (`tools/secret-pattern-allowlist.json`) covers reviewed
   pre-existing public support contact in docs and synthetic test fixtures. Review
   it when those files change.
