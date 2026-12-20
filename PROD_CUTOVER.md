# Production cutover plan (document only — DO NOT run in this session)

No production Worker, Pages, D1 or secret was changed in this work. Run these steps only after the owner approves production promotion and the PR is merged to `main`.

## 0. Preconditions

- CI and Security Audit are green on the exact `main` SHA.
- `main` branch protection is applied (`BRANCH_PROTECTION.md`).
- Owner has Cloudflare credentials with Worker/D1/Pages access.
- No real secret value is pasted into a command argument, shell history, issue, PR or file committed to the repository.

Set local shell variables (no secret values in history):

```bash
cd worker
export CF_SHA="$(git rev-parse HEAD)"
test "${#CF_SHA}" -eq 40
```

Use `wrangler login` or export `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` in the shell through a secret manager or interactive prompt. Never echo them.

## 1. Backup production D1 before migration

Create a backup directory outside git and export production D1:

```bash
mkdir -p ../backups
npx --yes wrangler@4.135.0 d1 export mds-prod --remote \
  --output "../backups/mds-prod-$(date -u +%Y%m%dT%H%M%SZ).sql"
ls -lh ../backups/mds-prod-*.sql
```

Also record the Time Travel bookmark and keep it out of git:

```bash
mkdir -p ../artifacts
curl --fail --silent --show-error --retry 2 --retry-all-errors \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" \
  "https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/d1/database/f5c0b6a8-bfa3-446e-8784-1800bb5dd55a/time_travel/bookmark" \
  --output ../artifacts/prod-d1-bookmark.json
python -c 'import json; d=json.load(open("../artifacts/prod-d1-bookmark.json")); assert d.get("success") and d["result"].get("bookmark"); print("bookmark saved")'
```

Check pending migrations before writing anything:

```bash
npx --yes wrangler@4.135.0 d1 migrations list mds-prod --remote
```

Expected pending additive migrations: `0006_payment_order_expiry_late_approval.sql` and `0007_payment_order_unique_paise_suffix.sql` (if either is already applied, `wrangler` will skip it).

## 2. Apply additive production migrations 0006 + 0007

```bash
npx --yes wrangler@4.135.0 d1 migrations apply mds-prod --remote
npx --yes wrangler@4.135.0 d1 migrations list mds-prod --remote | tee ../artifacts/prod-d1-migrations-after.txt
```

Confirm `0006` and `0007` show as applied. If migration fails, stop and restore from the backup/bookmark before any deploy.

## 3. Set production Worker secrets (stdin only)

Placeholder meaning in this document: `<PAYEE_NAME>` is the owner's exact payee name, `<UPI_VPA>` is the owner's UPI ID, and `<TELEGRAM_CHAT_ID>` is the owner's Telegram chat ID. Never commit real values.

Run each command interactively. `wrangler` prompts for the value and reads it from stdin; do not pass the value as an argument.

```bash
npx --yes wrangler@4.135.0 secret put UPI_PAYEE_NAME --env production
npx --yes wrangler@4.135.0 secret put UPI_VPA --env production
npx --yes wrangler@4.135.0 secret put TELEGRAM_CHAT_ID --env production
# Optional; only when the bot token is available:
# npx --yes wrangler@4.135.0 secret put TELEGRAM_BOT_TOKEN --env production
```

Existing production legacy bindings (`PAYMENT_UPI_VPA`, `ADMIN_VERIFICATION_TOKEN`, `RATE_LIMIT_SALT`) remain untouched. Do not print secret values during or after entry.

## 4. Build and deploy the same SHA

Production deployment is normally done by the `Marathi Design Studio Production Release` workflow on `main` with explicit authorization. Manual break-glass equivalent:

```bash
cd ..
npm ci
MDS_BUILD_MODE=production npm run build:full
cd worker
npx --yes wrangler@4.135.0 deploy --env production \
  --var "BUILD_SHA:$CF_SHA" \
  --message "Git SHA $CF_SHA"
cd ..
npx --yes wrangler@4.135.0 pages deploy dist-full \
  --project-name marathi-design-studio-full \
  --branch main \
  --commit-hash "$CF_SHA" \
  --commit-message "Git SHA $CF_SHA"
```

Note: production `wrangler.toml` currently has `PAYMENTS_ENABLED = "false"` as the safety default. Keep it false until the first-real-payment test is explicitly authorized, then change it only through the approved production config/workflow step and redeploy. Never test with a live payment while this flag is false.

## 5. Smoke test after deploy

```bash
export WORKER_URL="https://marathi-design-studio-platform-prod.patilhemantt.workers.dev"
export PAGES_URL="https://marathi-design-studio-full.pages.dev"
curl --fail --silent --show-error "$WORKER_URL/api/health" | python -m json.tool
curl --fail --silent --show-error "$PAGES_URL/build-info.json" | python -m json.tool
```

Expected `health`:
- `status: "ok"`, `assets: true`, `db: true`, `analytics: true`
- `payments_configured: true`, `payments_config_missing: []` (after secrets are set)
- `telegram_configured: true` only if both Telegram bindings exist; if only chat ID exists, it must stay `false`
- `commit_sha` equals `CF_SHA`; `build-info.json` `commit_sha` equals `CF_SHA` and `mode` is `"production"`

Then run read-only route/browser checks against production using the workflow or:

```bash
python tools/deployment-verification.py --base-url "$PAGES_URL" --commit "$CF_SHA" --mode production --output artifacts/production-deployment-verification.json
python tools/route-audit.py --worker-url "$WORKER_URL" --pages-url "$PAGES_URL" --expected-sha "$CF_SHA" --source-sha "$CF_SHA" --output artifacts/production-route-audit.json
```

Do not submit a real UTR until the owner authorizes the first-payment checklist below.

## 6. Rollback steps

Record previous Worker version and Pages deployment ID before deploy. If smoke fails after deploy, roll back both:

1. Worker rollback (Cloudflare API, same method as workflow):

```bash
# PREVIOUS_VERSION_ID is the version captured before deploy
curl --fail --silent --show-error -X POST \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" \
  -H "Content-Type: application/json" \
  --data "{\"strategy\":\"percentage\",\"versions\":[{\"version_id\":\"$PREVIOUS_VERSION_ID\",\"percentage\":100}]}" \
  "https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/workers/scripts/marathi-design-studio-platform-prod/deployments"
```

2. Pages rollback: open Cloudflare Pages → `marathi-design-studio-full` → Deployments → previous deployment → Rollback, or restore the previous deployment ID through the Cloudflare API.
3. D1: migrations 0006 and 0007 are additive and can remain; if schema/restore is required, use Cloudflare D1 Time Travel restore with the saved bookmark or the SQL export backup. Restore only on explicit owner approval.
4. Verify `/api/health` and `/build-info.json` show the previous known-good SHA; confirm no entitlements were created by the failed attempt.

## 7. First real payment checklist (owner runs, ₹1 test)

Enable payments only after this checklist is approved and production secrets are confirmed. Use a second UPI app on a separate phone.

- [ ] Production `/api/health` shows `payments_configured: true`, `payments_config_missing: []`, and `commit_sha` matches the approved `main` SHA.
- [ ] Create one production checkout order with the smallest plan; note order reference and exact amount including the unique paise suffix.
- [ ] In the second UPI app, scan the order QR and verify the displayed payee name matches `<PAYEE_NAME>` and the UPI ID matches `<UPI_VPA>`.
- [ ] Pay the exact amount (₹1 test only when a ₹1/small test plan is approved; otherwise pay the smallest approved plan amount). Do not edit the amount.
- [ ] Confirm the bank account/UPI app shows the credit, and record the 12-digit UTR from the UPI app.
- [ ] Submit the UTR on the order page; confirm UI shows pending verification and never says "Paid" before owner approval.
- [ ] In `/owner`, verify the exact bank credit independently, then click `Approve payment · Verify bank credit`.
- [ ] Confirm order state becomes approved and the entitlement is active; check audit rows for the order reference.
- [ ] Confirm duplicate UTR on a second order is rejected.
- [ ] Refund test: process the refund outside the app from the bank/UPI app, then use the owner console `Reversed / refund review` / reversal flow to revoke entitlement; confirm the UI says refund is handled separately and never claims the app refunded money automatically.
- [ ] Confirm Telegram notification to `<TELEGRAM_CHAT_ID>` if configured; if bot token is absent, confirm order flow still works and `telegram_configured` is `false`.
