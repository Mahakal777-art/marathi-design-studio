# 50,000 Marathi People: Roadmap and Measurement Model

This is a plan with targets. No target is an achieved number. Nothing below is claimed as reached.

## 1. What "50,000" must mean

The only defensible count is **measured users on the website**, counted as distinct first-party visitor ids. If the event endpoint is not live, this number does not exist yet.

These are counted separately and are never added together:

| Number | Source |
| --- | --- |
| Platform reach | Instagram, Facebook, YouTube insights |
| Impressions | platform insights, Search Console |
| Website sessions | first-party `page_view` events |
| Measured users | distinct `visitor` ids |
| Returning users | visitor ids seen on an earlier day |
| Exports | `design_export_success` |
| Shares | `share_click` |
| Orders | order API records |
| Confirmed revenue | verified payment records only |

## 2. Milestones

Each milestone is a checkpoint, not a launch.

| Milestone | Measured users | What must be true before moving on |
| --- | --- | --- |
| M1 | 100 | event endpoint live; at least one export per studio observed |
| M2 | 500 | one channel is repeatable without new code |
| M3 | 1,000 | returning visitors above 10% of sessions |
| M4 | 5,000 | two channels working at once; QR kit has real scan data |
| M5 | 10,000 | export conversion rate known per studio |
| M6 | 25,000 | one channel can be scaled without more content per user |
| M7 | 50,000 | evidence reviewed; measurement limits documented |

Dates are not promised. A milestone with no measurement is not reached.

## 3. At each milestone, answer

1. Which channel produced these users, with the counts.
2. Which landing page or guide they arrived on.
3. Which studio they opened.
4. How many produced an export, and on which studio.
5. Where the drop-off happened.
6. How many came back.
7. Whether any order happened.
8. Whether the channel can be repeated with the effort already in place.

## 4. Channel model (fill with real numbers only)

| Channel | Reach | Sessions | Users | Exports | Orders | Repeatable |
| --- | --- | --- | --- | --- | --- | --- |
| Organic search | | | | | | |
| Instagram | | | | | | |
| Facebook | | | | | | |
| YouTube Shorts | | | | | | |
| WhatsApp shares | | | | | | |
| QR / offline | | | | | | |
| Direct | | | | | | |

An empty cell means unmeasured. It never means zero.

## 5. Order of work

1. Measurement first (event endpoint, approved migration, owner view). Without it, every later step is blind.
2. Search fixes (done on this branch) and one or two real landing pages.
3. Share loop: campaign tag inside the WhatsApp share message.
4. QR kit: print a small run, measure scans.
5. Content packs on a weekly rhythm, each with a tracking id.
6. Experiments after the first 100 measured users.
7. Scale only the channel that shows evidence.

## 6. Realistic limits

- Deduplication across channels is impossible with local storage ids.
- A single shop owner who shares a poster with 30 customers may bring 3 visitors, not 30.
- Search traffic takes weeks to months to appear and cannot be forced.
- A 50,000 target with no paid budget needs either high repeat use or a channel that reaches groups, such as printing shops, coaching classes and business associations.
- Any claim of reach must be traceable to a log, an export or a platform report.
