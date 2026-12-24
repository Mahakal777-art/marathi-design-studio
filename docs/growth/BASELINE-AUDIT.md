# MDS Growth Baseline Audit

Date: 2026-12-23, updated 2026-12-24
Branch under test: `growth/seo-foundation` (rebased on `main` at `50c330f`)
Production at audit time: `6a2e27c179c05dbcb7dd983543989607096bc8aa`. `main` later moved to `50c330f` (PR #39) but that commit is **not deployed**: the release job was skipped because no deploy authorization was given.

This file records what was inspected, what was measured, and what is still unknown. No number here is estimated unless it says "unmeasured".

## 1. Production baseline

| Item | Value | Evidence |
| --- | --- | --- |
| Serving branch | `main` | `https://marathi-design-studio-full.pages.dev/build-info.json` |
| Deployed SHA | `6a2e27c179c05dbcb7dd983543989607096bc8aa` | same endpoint, mode `production` |
| Worker health | `status: ok`, `assets/db/analytics: true`, `payments_enabled: false` | `/api/health` |
| Hosting | Cloudflare Pages + one Worker (`marathi-design-studio-platform`) + D1 | `wrangler` config, `_headers`, `_routes.json` |
| Analytics binding | `ANALYTICS_QUEUE` exists and is reported healthy | `/api/health` |
| Client-side event tracking | **none** (no `trackEvent`, `sendBeacon` or `/api/events` caller in `js/`) | `grep` over `js/` |
| Owner console | `owner.html`, token login via `POST /api/admin/session`, payments dashboard | `worker/src/index.mjs` route table |

## 2. Pages, indexation and technical SEO (production)

14 URLs are in `sitemap.xml` and all return 200.

| Check | Result |
| --- | --- |
| `robots.txt` | 200, `Allow: /`, `Disallow: /owner`, `Disallow: /api/`, sitemap declared |
| `sitemap.xml` | 200, 14 clean URLs, no `.html`, no redirect targets |
| Canonical | exactly one per page, clean URL form |
| H1 | exactly one per page (14/14) |
| Title / description | unique on all 14 pages |
| `.html` and trailing-slash duplicates | 308 to the clean URL |
| `/owner` | `X-Robots-Tag: noindex, nofollow` |
| 404 | real 404 status |
| http -> https | 301 |
| Internal links | 17 targets, 0 broken |
| JSON-LD | home: `WebSite` + `SoftwareApplication`; guides: `BreadcrumbList` + `Article`; `/posters`, `/about`, `/privacy`, `/terms`: none |
| Fake ratings / reviews | none found |

### Defects found and their status

| # | Issue | Status on this branch |
| --- | --- | --- |
| 1 | `/posters` needed JavaScript for all 6 design cards (239 text chars, 0 cards) | **Fixed**: 6 static cards with links, 687 text chars without JS, JavaScript still renders the interactive gallery |
| 2 | Guide and content pages declared no icon, so every visit requested `/favicon.ico` and got 404 (console error, Lighthouse best-practices 75) | **Fixed**: icon link added to 14 pages |
| 3 | Footer links used `/about.html`, `/privacy.html`, `/terms.html`, costing one 308 hop each | **Fixed**: clean URLs |
| 4 | Mobile home performance | **Open**: Lighthouse mobile 20-43 over 3 runs; FCP 8.8-10.4 s, LCP 10.4-12.3 s, TBT 500-5,410 ms |
| 5 | Home accessibility 93: 2 unlabelled form controls, 1 contrast failure, 5 `aria-label` / visible-text mismatches | **Open**, not touched |
| 6 | Short meta descriptions on `/terms` (89), `/about` (110), `/posters` (126) | **Open** |
| 7 | Home JSON-LD uses `SoftwareApplication`, no `BreadcrumbList` on home | **Open** |
| 8 | Canonical host is the `pages.dev` domain | **Open**, needs an owner decision on a custom domain |

## 3. Performance evidence (production, mobile Lighthouse)

| Page | Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- | --- |
| `/` | 20 / 43 / 21 (3 runs) | 93 | 100 | 100 |
| `/guides` | 61 | 100 | 75 (now fixed) | 100 |
| guide pages | 49-64 | 100 | 75 (now fixed) | 100 |
| `/posters` | 61 | 100 | 100 | 100 |
| `/about` | 74 | 100 | 96 | 100 |
| `/privacy` | 97 | 100 | 96 | 100 |
| `/terms` | 76 | 100 | 96 | 100 |

Render-blocking CSS on the home page: `experience.css` 1.2 s, `app.css` 0.8 s, `fonts.css` 0.5 s. Total transfer 2,098 KiB.

The home page score varies widely between runs on the same build, so a single run cannot prove a speed change. Any performance work must use a repeatable median of at least 3 runs.

## 4. Product and conversion paths

| Path | State |
| --- | --- |
| 4 studios (quote, biodata, invite, business) | working; each exports a PNG (verified on production at 360 px) |
| Multi-page biodata | working; 2-page A4 biodata exports a 2-page PDF (verified on production) |
| Order panel | shows the configured UPI id and a WhatsApp link with a prefilled message; no payment link while payments are off. The identifier itself is kept out of this document on purpose. |
| Payments | disabled by configuration (`payments_enabled: false`, `UPI_PAYEE_NAME` missing) |
| Share | WhatsApp share button and caption copy exist; multi-page work shares a PDF |

## 5. Growth-capable assets that already exist

| Asset | Where | Use |
| --- | --- | --- |
| 8 Marathi guide pages | `/guides/*` | search-intent coverage, internal linking |
| Poster gallery with 6 templates | `/posters` | demonstration, no-signup use |
| QR library (MIT, local) | `worker/src/qrcode.mjs` | offline QR campaign material, no external API |
| Worker route table + D1 + rate limiter | `worker/src/index.mjs` | a place for a validated event endpoint |
| Owner console | `owner.html` | a place for a growth view (token protected) |
| Existing UTM-less share links | `js/core/export.mjs`, `order-config.mjs` | need campaign parameters before attribution is possible |

## 6. What is missing

1. No client-side event collection, so studio opens, exports and shares are unmeasured.
2. No first-touch attribution: `utm_*` parameters are not read or stored.
3. No growth view in the owner console.
4. No campaign landing pages.
5. No offline or QR distribution material.
6. No content factory outside the existing weekly social automation.

## 7. Measurement limits

- Website users are not identified, so "unique people" cannot be counted from the website data alone.
- Platform reach (Instagram, Facebook, YouTube) and website sessions cannot be added together. They count different things.
- Search Console data was not available during this audit. Indexing was confirmed only from the owner's screenshot of the homepage.
- No traffic, order or revenue figures exist for this baseline: all are unmeasured, not zero.

## 8. Priorities used for this branch

1. P0: production stayed unchanged; no deploy, no merge.
2. P1: this audit.
3. P2: the three SEO defects above, all fixed and tested.
4. P3 and later: measurement, sharing loop, content, QR, dashboard, experiments. See `GROWTH-ARCHITECTURE.md` and `50K-ROADMAP.md`.

## 9. Parallel owner work (PR #39, merged 2026-12-24)

The owner merged a second growth change while this audit was in progress. It is now on `main`:

| Change | Effect |
| --- | --- |
| `/?studio=quote|biodata|invite|business` | a link can open a studio directly; seven guide buttons use it |
| Share button | now sends the homepage address, not the current page address |
| CSP + privacy page | Cloudflare Web Analytics is allowed, so it can be switched on in the Pages project |
| Existing event collection | public offer pages only: `page_view`, `qr_scan`, `share` |

Consequences for this plan:

1. The landing pages on `growth/stage3-landing-pages` now point at `/?studio=<tab>` instead of asking the visitor to pick a tab by hand.
2. Cloudflare Web Analytics gives page visits and referrers without new code. It does not give UTM campaigns, QR campaigns or studio events. Treat it as an interim source, not as the event system in `EVENT-DICTIONARY.md`.
3. Production still serves `6a2e27c`; the deep links are not live yet.

## 10. Owner baseline document

An earlier, shorter baseline written by the owner on the deep-link branch was replaced by this audit. Its facts are kept above: production SHA, 14 sitemap URLs, metadata state, the missing analytics tag, and "unavailable is not zero". Its priority list matches section 8, with one addition: enable Cloudflare Web Analytics in the Pages project (owner action, no code change).
