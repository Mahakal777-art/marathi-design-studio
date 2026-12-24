# MDS Growth Architecture

The system has four loops. Each loop is useful on its own, and each one produces a number that can be checked.

## Loop 1: search to studio

```
Google result -> landing page or guide (initial HTML text)
              -> studio tab opens
              -> design exported
```

What exists: 8 guide pages, `/posters` readable without JavaScript, clear studio links.
What is missing: per-page studio-open measurement.

## Loop 2: create, download, share, discover

```
visitor opens a studio -> creates a design -> downloads it
   -> WhatsApp share (caption + link) -> another person opens the link
```

What exists: download for all four studios, WhatsApp share button, caption copy, multi-page PDF share.
What is missing: the share link has no campaign tag, so a new visitor from a share cannot be told apart from organic traffic.

Smallest safe improvement (not implemented here, see blockers): add `utm_source=share&utm_medium=whatsapp&utm_campaign=<studio>` to the link inside the share message. This does not change the user's design and does not force sharing.

## Loop 3: offline QR to studio

```
printed QR (shop counter, salon, tiffin box) -> campaign landing URL
   -> studio preselected -> export
```

What exists: a local MIT QR library (`worker/src/qrcode.mjs`) already used for payment QRs. Campaign QR SVGs can be produced without any external service.
What is missing: campaign URLs, printed material, and the visit counting.

## Loop 4: measure, learn, keep or drop

```
event -> count -> compare with baseline -> keep, improve or remove
```

What exists: a Worker, a D1 database, an `ANALYTICS_QUEUE` binding, a rate limiter, and an authenticated owner console.
What is missing: a client event sender, a validated event endpoint, a D1 table for site events, and a growth view.

## Measurement design

Layers, kept separate on purpose:

| Layer | What it counts | Where it would come from | State |
| --- | --- | --- | --- |
| Platform reach | people a platform says it reached | Instagram / Facebook / YouTube insights | not available to code |
| Impressions | times a result was shown | Search Console, platform insights | Search Console not accessed |
| Sessions | visits | server-side request counts or a first-party event | not built |
| Measured users | distinct visitors | first-party visitor id in `localStorage`, no personal data | not built |
| Engaged visitors | opened a studio | `studio_open` event | not built |
| Exports | PNG/PDF produced | `design_export_success` event | not built |
| Shares | share action | `share_click` event | not built |
| Orders | order submitted | existing order API | exists but not counted for growth |
| Revenue | confirmed payment | existing verified payment state | authoritative, payments currently off |

Rules:

- Never add platform reach to website users and call the total "people".
- A metric that was not collected is "unmeasured", never "0".
- Payment success is read only from the verified order state, never from a button click.

## What can be implemented without a production migration

1. A `js/core/analytics.mjs` module that reads `utm_*` once, stores first touch in `localStorage`, and sends events with `navigator.sendBeacon` to `POST /api/events`.
2. A Worker route `POST /api/events` that validates a small allowlist of event names, drops unknown fields, applies the existing rate limiter, and writes to the queue binding.
3. A growth view inside `owner.html` that reads an owner-only aggregate endpoint.

## Blockers

| Blocker | Reason | Owner action |
| --- | --- | --- |
| D1 table for site events | a new table needs an additive production migration; production data changes are outside this task | approve the migration or approve queue-only storage with a consumer |
| Growth view in owner console | needs the aggregate endpoint, which needs storage | follows the migration decision |
| Search Console figures | no access in this task | provide access or paste the monthly export |
| Share campaign tag | changes the share message text; needs a copy decision and a test on a real phone | approve the wording |

Until those are approved, the site keeps working exactly as it does now. No placeholder endpoint was added.
