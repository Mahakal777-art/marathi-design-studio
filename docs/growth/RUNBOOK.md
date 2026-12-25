# MDS Growth Runbook

Short, repeatable steps. Run them from the repository root.

## Daily (2 minutes)

1. Check the live build:
   `curl -s https://marathi-design-studio-full.pages.dev/build-info.json`
   Confirm `commit_sha` is the commit you expect and `mode` is `production`.
2. Check the Worker:
   `curl -s https://marathi-design-studio-full.pages.dev/api/health`
   Confirm `status: ok`, `payments_enabled: false` unless a release says otherwise.

## Weekly (15 minutes)

1. Post one content pack from `CONTENT-FACTORY.md`, with its tracking id.
2. Log the pack: date, pillar, page linked, where posted.
3. Check the order panel on a real phone: UPI id and WhatsApp link still correct.

## Monthly (30 minutes)

1. Follow the Search Console steps in `SEO-PLAN.md` and record the numbers.
2. Compare with the previous month. Do not re-submit the whole sitemap.
3. Review open experiments in `SEO-PLAN.md` and `50K-ROADMAP.md`. Decide keep, improve or drop.

## Checks before any pull request

```
npm test
npm run test:model3
npm run test:browser
npm run test:secrets
```

`npm run build:full` must be run from PowerShell on Windows when `tar` fails in Git Bash.

## Generate the QR kit

```
node tools/make-campaign-qr.mjs
```

Writes six SVG files in `docs/growth/qr/`. Scan one with a phone before printing.

## Release gate

1. Feature branch only.
2. All checks green.
3. Merge to main only with explicit owner approval.
4. Production deploy only with explicit owner approval: dispatch `production-release.yml` on `main` with `authorize_production_deploy=true` and `production_confirmation=DEPLOY <full 40-char main SHA>`. Leave `apply_production_migrations=false`.
5. After deploy, verify `build-info.json` SHA, `/api/health`, and status 200 on `/`, `/guides`, `/posters`, `/about`, `/privacy`, `/terms`, `/sitemap.xml`.

## If production looks wrong

Do not change variables or secrets. Redeploy the last good commit with the same dispatch steps and report the failing check.
