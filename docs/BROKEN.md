# BROKEN — live defect list

Testing method: Chrome via Playwright at 360×780 (mobile) against the live preview
`https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev`
and the local static app. Each item is one line. Status updates as fixes land.

## P0 — core flow fails
- [x] FIXED and checked on the live preview: after publish, "ऑफर हटवा" (delete) and the other offer buttons could not be clicked on a 360px phone. The 64-character owner token widened the page to 535px. Live end-to-end run: publish, public page 200, poster SVG, QR SVG, update, delete, deleted link 404 — 12/12 pass.

## P1 — feature fails
- [x] FIXED and checked live: when publishing failed, the status stayed "ऑफर प्रकाशित होत आहे…" forever. It now shows a Marathi error message.
- [x] FIXED and checked live: a network error showed the English toast "Failed to fetch". Offer, payment and UTR actions now show Marathi messages.
- [x] FIXED and checked locally: a UTR already used on another order returned HTTP 400 with a raw D1 SQL error. It now returns 409 with a clear message.
- [x] FIXED: Public offer page never showed the shop phone number. Now shows phone (tap to call), address, hours and validity in a contact card. Deployed and checked at 360px.
- [x] FIXED: Public offer poster URL line was tiny and clipped. Poster now uses Design A colours and short readable text.
- [x] FIXED: Font chips did nothing. Layer sync kept old fonts. Now the design font and text colour apply to existing layers.
- [x] FIXED: Business type chips did nothing. They now fill the headline and badge (when empty) and apply the type colour.

## P2 — looks bad
- [x] FIXED: Public offer page (`/o/:slug`) used a violet/purple UI from an older design. Now uses Design A colours.
- [x] FIXED: Poster SVG used a violet gradient. Now uses Design A colours and a Devanagari font stack.
- [ ] Two empty "जाहिरात" (advert) placeholder boxes look unfinished (home + studio).
- [ ] Project manager row (design selector) is clipped at 360px.
- [ ] Editor after publish: offer link, owner token and payment panel are a wall of text; needs grouping and spacing.
- [ ] Owner console (`/owner`) is fully English and uses the old violet palette, not Design A. Works: login, list, verify, reject, reverse, logout, 15-minute session revoke checked locally.
- [ ] Owner console login field is not inside a `<form>`; Chrome logs a password-field warning.

## Not yet tested
- [x] `/owner` console and payment flow tested locally with synthetic data (`wrangler dev --local`, fake secrets): 17 API checks and 12 UI checks pass, including verify, reject, reverse, reused UTR and revoked session. No real money, no live secrets.
- [ ] `/owner` console and payment flow on the live preview (only the local synthetic run is done).
- [ ] 15-minute session expiry over real time (tamper and logout are tested; expiry was not waited out).
- [ ] Share sheet, print/PDF, install prompt, offline mode on a real phone.
- [ ] Service-worker cache behaviour after this deploy.

## Environment note (not a product bug)
- `npm test` on this Windows checkout fails 2 tests because the files are checked out with CRLF. The repository stores LF and CI passes on Linux. Not changed.
