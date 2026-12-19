# NEXT_STEPS

## Scope note (2026-12-20)
The handover brief named `Mahakal777-art/KaamSetu` and KaamSetu-only concepts
(paise-suffix pool, 48h suffix reservation, UPI_VPA/UPI_PAYEE_NAME, Google OAuth,
Marathi Design Studio i18n redesign). This workspace is `Mahakal777-art/marathi-design-studio`.
The five mandatory ADDITIONS were applied to this repository's existing manual-UPI
order flow. Everything below is NOT done.

## Done in this change
- Idempotent payment start: one open order per business + offer + plan; refresh/back/double-tap
  returns the existing pending order (200, `reused: true`); conditional INSERT closes the race.
- Abuse limits: per-IP and per-business order rate limits; max 3 open orders per business.
- Late payment: 48h order window; admin list shows `EXPIRED, UTR submitted`; explicit
  `approve-late` action (audit action `payment.late_approved`).
- Telegram notification on every UTR submission; missing config or network failure logs and
  never blocks the order.
- Health never echoes config values; lists missing config binding NAME. Checkout fails closed
  with Marathi + English message. CI scanner fails on VPA-like and 10-digit patterns in tracked
  files and `dist-full` built assets.

## Unfinished / not started
1. KaamSetu-specific paise-suffix pool and 48h suffix reservation do not exist here: this app uses
   fixed plan amounts (₹99 / ₹499), not unique paise suffixes.
2. Payee name binding (`UPI_PAYEE_NAME` / `PAYMENT_PAYEE_NAME`) is not implemented; only
   `PAYMENT_UPI_VPA` is used. If a payee name is required, add the binding, include it in
   `PAYMENT_CONFIG_KEYS`, pass `pn` in the UPI URI, and update `/api/health` missing-name output.
3. Phase 1 design foundation (token system, self-hosted fonts, component library, new checkout,
   3-tap flow, i18n default mr + en) was not started: it belongs to the KaamSetu brief and would
   be a full UI redesign of this editor product.
4. No staging deploy was run. New migration `0006` and Worker code are committed only.
5. Owner must set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` on the Worker for notifications;
   optional `APP_ORIGIN` overrides the admin link base.
6. Scanner allowlist (`tools/secret-pattern-allowlist.json`) covers reviewed pre-existing public
   support contact in docs and synthetic test fixtures. Review it when those files change.
