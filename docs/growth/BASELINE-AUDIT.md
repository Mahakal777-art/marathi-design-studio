# MDS growth baseline (2026-12-24)

## Evidence
| Item | Observation |
|---|---|
| Production Pages deployment | commit 19d079c, created 2026-12-22 (Cloudflare API, read-only) |
| main | 6e57372, includes PR #37 (font, cache, 360px fix): NOT in production |
| Sitemap | 14 URLs live |
| Metadata | public pages have titles and canonicals; guides have JSON-LD |
| Web analytics | no tag in the Pages project build config; no page-view or studio events in the main editor code |
| Existing events | public offer pages only (page_view, qr_scan, share) |
| Before this change | no URL opened a specific studio; guide buttons led to "/" |

Baseline visitors, studio use, shares and orders: **unavailable** (not the same as zero).

## Changed on branch growth/studio-deep-links
- `/?studio=quote|biodata|invite|business` opens that studio.
- Seven guide buttons use these links.
- Website share sends the homepage address, not the current page URL.

## Priorities
- P0: release main plus this branch through the existing gated workflow (needs owner authorization).
- P1: enable Cloudflare Web Analytics in the Pages project (Metrics > Web Analytics), then deploy. The CSP and privacy page on this branch already allow for it; verify after release that the beacon loads on "/" and on a guide page. It gives page visits and referrers, not UTM or QR campaigns or studio events.
- P1: check Search Console: indexed count, queries, impressions.
- P2: first-party events (studio_open, export_success, share). Needs a D1 migration and Worker change.
- P3: optional, user-controlled MDS link in design share captions.
- P3: QR kit, after release and measurement.

## Links to use after release
- Business posters: https://marathi-design-studio-full.pages.dev/?studio=business
- Biodata: https://marathi-design-studio-full.pages.dev/?studio=biodata
- Invitations: https://marathi-design-studio-full.pages.dev/?studio=invite
- Suvichar: https://marathi-design-studio-full.pages.dev/?studio=quote

## Verification
| Check | Result |
|---|---|
| npm test | 61/61 PASS |
| test:model3 | 62/62 PASS |
| test:secrets, build:full | PASS |
| Browser suite (local build) | 89 PASS, 0 FAIL |
| Deep links, 4 studios fresh and returning visitor (local) | PASS |
| production-go-gate | no blockers |
| test-checkout-qr.py | BLOCKED: zxing-cpp not installed |
| Full CI, A001-A127 certification, preview deployment, live verification of this change | NOT RUN |
