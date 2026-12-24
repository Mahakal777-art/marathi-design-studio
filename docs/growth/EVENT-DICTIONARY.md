# MDS Event Dictionary

This is the specification of the first-party growth counters. Sections marked **built** match the code on `growth/event-tracking`. Nothing here is a per-visitor record.

## 1. What is counted

Only three events:

| Event | Fires when | Fired from |
| --- | --- | --- |
| `studio_open` | a studio tab becomes the active studio | `switchStudio()` in `js/app.mjs` |
| `export_success` | the PNG or PDF file was produced and handed to the browser download | download handler in `js/app.mjs`, after `downloadBlob()` |
| `share_click` | the visitor presses a share button | project share and site share handlers |

Not an event: `payment_success`, `page_view`, `editor_start`, `order_submit`. Payments are read from the verified order record, never from a click.

## 2. Transport (built)

- `POST /api/events`, JSON body, `fetch` with `keepalive: true`, same origin.
- One event per request. Body limit 1 KB.
- A failure is silent: the client sends and forgets, so editing, download, share and order flows keep working.
- The server answers `204` with no body when the counter is stored or skipped.

## 3. Fields (built)

Only these four keys are accepted. Any other key is rejected with `400`.

| Field | Values |
| --- | --- |
| `name` | `studio_open`, `export_success`, `share_click` |
| `studio` | `quote`, `biodata`, `invitation`, `business`, or empty |
| `source` | `direct`, `search`, `social`, `qr`, `whatsapp`, `referral`, `other` |
| `campaign` | one of the six campaign names in `js/core/campaigns.mjs` (`shop_counter`, `salon_counter`, `tiffin_box`, `wedding_service`, `biodata_desk`, `general`), or `other` |

An unknown source or campaign becomes `other` and is stored that way. The campaign list in the Worker must stay equal to the client list; a unit test compares them.

Never sent, never stored: name, phone, email, address, biodata fields, design text, photos, IP address, user id, cookie value, UTR, payment data.

## 4. Attribution (built)

- `js/track-landing.mjs` runs on the guides, the guides hub, `/posters` and the four landing pages. It reads `utm_source` and `utm_campaign`, keeps an allow-listed value, and writes it to `sessionStorage` under `mds.attribution.v1`.
- The home page calls the same capture during boot.
- First touch wins: a later page without `utm_*` parameters keeps the stored value.
- The studio opened in the same tab reads that value when it sends an event.
- No cookie is written. Closing the tab ends the attribution.

## 5. Storage (built, migration 0008)

Table `growth_event_daily`:

```
day TEXT, event TEXT, studio TEXT, source TEXT, campaign TEXT,
count INTEGER, updated_at INTEGER,
PRIMARY KEY(day, event, studio, source, campaign)
```

- The server sets `day` as a UTC date. The client cannot choose it.
- Each accepted request runs one upsert: `count = count + 1` for that key.
- The table holds daily totals only, so it cannot be used to rebuild one person's session.
- Rate limit: 120 requests per minute per hashed IP on `/api/events`, using the existing `rate_limit_buckets` table.
- If the table is missing or the write fails, the endpoint logs a `growth.counter.skipped` line and answers `204`. The visitor sees no error.

Retention: daily totals are kept indefinitely because they contain no personal data. Delete a month only if the owner asks for it.

## 6. Owner read (built)

`GET /api/admin/events`, only with a valid owner session (`Bearer` session token from `POST /api/admin/session`):

- Window: the last 30 days, inclusive.
- Response: `{window_days, from, to, has_data, totals:{event:count}, rows:[{event,studio,source,campaign,count}], note}`.
- `has_data: false` means no event was counted in the window. The owner console shows "No data for this window. No data is not the same as zero activity."
- There is no public read route.

The owner console shows a "Growth counters · last 30 days" panel with the three totals and up to 40 grouped rows.

## 7. Definitions that must stay fixed

- **Studio open**: an active studio switch, not a page view.
- **Export**: a produced file that reached `downloadBlob()`. A failed export is not counted.
- **Share click**: a press of a share button. A cancelled share sheet still counts as an attempt.
- **Measured activity**: totals of the three events. This is not a count of people. The counters cannot deduplicate visitors, so never report them as users.

## 8. Status

| Item | State |
| --- | --- |
| Specification | written and matched to code |
| Client sender | built (`js/core/events.mjs`) |
| Endpoint | built (`POST /api/events`) |
| Table and migration | built (`0008_growth_event_daily.sql`), local D1 tested, **not applied to any remote database** |
| Owner read endpoint | built (`GET /api/admin/events`) |
| Owner panel | built (`owner.html`, `js/owner.mjs`) |
| Privacy page | updated |
| Production deployment | not done |

## 9. Not built yet

- Per-page views (`page_view`). Cloudflare Web Analytics can cover visits if the owner turns it on.
- Order funnel events (`order_start`, `order_submit`). Order code was out of scope for this change.
- Deduplication of visitors. Daily totals cannot do it.
