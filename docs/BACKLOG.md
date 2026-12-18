# Backlog

- Correct the final success message in `tools/test-local-d1-migrations.py`: it validates migrations 0001–0004 but currently prints “versions 1, 2, 3”.

- **Flaky Playwright request-abort noise (2026-12-13):** Run `49132475875` attempt 1 reported six `net::ERR_ABORTED` module requests (`quote.mjs`, `text-layout.mjs`, `business.mjs`, `theme-renderer.mjs`, `biodata.mjs`, `invitation.mjs`) during page/navigation transitions; all functional browser scenarios passed. Attempt 2 on the same SHA `a05c83cbce3877909335883636376207f3fc83c8` completed **53 PASS, 0 FAIL, 0 BLOCKED**, including the uncaught console/page/request-error assertion. Treat the first-attempt aborts as transient/flaky evidence only; no test was weakened or suppressed. If reproduced, investigate navigation lifecycle and request cancellation before changing assertions.

- **Duplicate owner-console markup:** `/owner` is served by the Worker `ownerConsolePage()` route, while root `owner.html` and `js/owner.mjs` contain a second implementation. They can drift; consolidate only in a separate scoped task after checking every static reference.
