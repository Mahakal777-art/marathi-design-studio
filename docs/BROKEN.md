# BROKEN — live defect list

Testing method: Chrome via Playwright at 360×780 (mobile) against the live preview
`https://feature-model-3-local-busine-u4yl.marathi-design-studio-preview.pages.dev`
and the local static app. Each item is one line. Status updates as fixes land.

## P0 — core flow fails
- [ ] FIXED (awaiting deploy check): after publish, "ऑफर हटवा" (delete) and the other offer buttons cannot be clicked on a 360px phone. The 64-character owner token widened the page to 535px. `css/app.css`: grid column now `minmax(0,1fr)` and the token wraps.

## P1 — feature fails
- [ ] FIXED (awaiting deploy check): when publishing fails, the status stays "ऑफर प्रकाशित होत आहे…" forever. `js/app.mjs` now sets a Marathi error status.
- [ ] Public offer page never shows the shop phone number. Only a WhatsApp button appears.
- [ ] Public offer page poster: the URL line at the bottom is tiny and clipped.
- [ ] Public offer page: shop owner name, hours and description are hard to read; verify each field after publish.

## P2 — looks bad
- [ ] Public offer page (`/o/:slug`) uses a violet/purple UI from an older design, not Design A (warm paper + terracotta). Inconsistent with the editor.
- [ ] Poster SVG uses a violet gradient and generic sans-serif, not Design A colours or Marathi fonts.
- [ ] Two empty "जाहिरात" (advert) placeholder boxes look unfinished (home + studio).
- [ ] Project manager row (design selector) is clipped at 360px.
- [ ] Editor after publish: offer link, owner token and payment panel are a wall of text; needs grouping and spacing.

## Not yet tested
- [ ] `/owner` console: login, session expiry, verify/reject/reverse.
- [ ] Payment flow end to end (no real money).
- [ ] Share sheet, print/PDF, install prompt, offline mode on a real phone.
- [ ] Service-worker cache behaviour after this deploy.

## Environment note (not a product bug)
- `npm test` on this Windows checkout fails 2 tests because the files are checked out with CRLF. The repository stores LF and CI passes on Linux. Not changed.
