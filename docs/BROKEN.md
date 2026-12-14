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
- [x] FIXED: empty "जाहिरात" advert boxes are now hidden when they have no content.
- [x] FIXED: project manager fields stack full width at 360px.
- [x] FIXED: publish panel fields stacked and the published link, owner code and actions grouped in a card.
- [x] FIXED (locally viewed): owner console now uses Design A colours and a Marathi font stack. Labels stay English. Works: login, list, verify, reject, reverse, logout, session revoke.
- [ ] Owner console login field is not inside a `<form>`; Chrome logs a password-field warning.
- [x] FIXED + unit-tested: invitation poster rows could overlap. The story layout put the phone row 4px under the host name; the square page used story-sized gaps. Both pages now have their own row heights, and a new test asserts no two text rows overlap and no row leaves the page.

- [x] FIXED 2026-12-14: a failed publish said "check your internet" for every server refusal. The offer panel now shows the real reason in Marathi (active-offer limit, rate limit, not found, wrong owner code), and an error response without JSON shows its HTTP status. Checked with mocked 400, 429 and 503 responses (`tools/diag-publish-error.py`).

## Not yet tested
- [ ] Live preview payment flow (only local synthetic run done).
- [x] Live offer lifecycle checked 2026-12-14 against the real deployment URL `https://ffd0309a.marathi-design-studio-preview.pages.dev`: publish, public page 200, poster SVG, QR SVG, update, delete, deleted link 404 — 12/12 pass. The branch alias `feature-model-3-local-busine...` still served an older build (app.mjs 72,987 bytes vs 76,288), so always use the deployment URL.
- [ ] Leftover preview record, not deleted: business id `294ac2b09a7371385418818a5bd03eb0` has its name stored as `?????? ?????` (lost Devanagari encoding, created 1797222014479) and one published offer `c23523b915c7e08396b90c26abe491fe`. It looks like an old test record, but its origin cannot be proven, so it stays for an owner decision.
- [ ] 15-minute session expiry over real time.
- [x] `/owner` console and payment flow tested locally with synthetic data (`wrangler dev --local`, fake secrets): 17 API checks and 11 UI checks pass, including verify, reject, reverse, reused UTR and revoked session. No real money, no live secrets. Re-run 2026-12-14 on the current working tree.
- [ ] `/owner` console and payment flow on the live preview (only the local synthetic run is done).
- [ ] 15-minute session expiry over real time (tamper and logout are tested; expiry was not waited out).
- [ ] Share sheet, print/PDF, install prompt, offline mode on a real phone.
- [ ] Service-worker cache behaviour after this deploy.

## Environment note
- FIXED 2026-12-14: two `npm test` checks failed on this Windows checkout only because the files are checked out with CRLF. The legacy-digest and `_headers` checks now normalise line endings before comparing, so they assert the same content on Windows and Linux. No assertion was removed or relaxed otherwise.
