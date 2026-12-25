# MDS Event Dictionary

This is the specification for first-party growth events. It is a design document: no event endpoint exists yet, so no event is collected today.

## Transport

- `POST /api/events`, JSON body, `navigator.sendBeacon` on the page.
- Batch of at most 10 events per request.
- Server checks: known event name, body size under 2 KB, existing rate limiter keyed by hashed IP, unknown fields dropped.
- Response: `204`. Invalid events are dropped, not stored.
- Never send during a download or share click in a way that delays the action.

## Common fields

| Field | Type | Rule |
| --- | --- | --- |
| `name` | string | one of the allowlist below |
| `ts` | number | client epoch ms, clamped to the last 7 days by the server |
| `visitor` | string | random id made once in `localStorage`; not a device fingerprint, no personal data |
| `session` | string | random id per tab session |
| `path` | string | current path only, no query string |
| `utm_source`, `utm_medium`, `utm_campaign`, `utm_content` | string | first touch values, max 64 chars each |
| `studio` | string | `quote`, `biodata`, `invite`, `business`, empty if none |
| `ref` | string | `document.referrer` host only, max 64 chars |

Explicitly not collected: names, phone numbers, addresses, emails, biodata fields, uploaded photos, design text, IP address (only a salted hash for rate limiting), UTRs, payment data.

## Allowlisted events

| Event | When it fires | Purpose |
| --- | --- | --- |
| `page_view` | page load, once per path per session | sessions and landing pages |
| `landing_page_view` | page load when a `utm_*` value exists | campaign coverage |
| `qr_landing` | page load when `utm_medium=qr` | offline distribution |
| `studio_open` | a studio tab becomes active | activation |
| `template_select` | a template or poster card is chosen | which designs attract use |
| `editor_start` | first field edit in the current project | real engagement |
| `preview_success` | first successful render of a non-empty design | whether the editor worked |
| `design_export_success` | PNG or PDF actually saved | the core value event |
| `share_click` | WhatsApp share pressed | distribution attempt |
| `copy_link` | caption or link copied | distribution attempt |
| `order_start` | order panel opened | revenue funnel |
| `order_submit` | order request accepted by the API | revenue funnel |

Not an event: `payment_success`. Payment state is read from the verified order record only.

## Definitions that must stay fixed

- **Session**: one tab, until 30 minutes of inactivity.
- **Measured user**: one `visitor` id in one browser. A person on two devices counts twice. Say "measured users", never "people".
- **Export conversion rate**: `design_export_success` / `studio_open` for the same period and the same studio.
- **Returning visitor**: a `visitor` id seen on an earlier day.

## Storage

Proposed table `growth_events`:

```
id TEXT PRIMARY KEY, name TEXT NOT NULL, ts INTEGER NOT NULL,
visitor_hash TEXT NOT NULL, session_hash TEXT NOT NULL,
path TEXT, studio TEXT, utm_source TEXT, utm_medium TEXT,
utm_campaign TEXT, utm_content TEXT, ref TEXT, created_at INTEGER NOT NULL
```

Retention: 180 days, then delete rows in a scheduled job. No personal data to delete on request because none is stored.

## Status

| Item | State |
| --- | --- |
| This specification | written |
| Client sender | not built |
| Endpoint | not built |
| Table and migration | not built, needs owner approval |
| Owner growth view | not built |
