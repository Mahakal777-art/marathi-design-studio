# Marathi Design Studio

Browser-based Marathi design studio containing Quote Studio, Biodata Studio, Invitation Studio, and Business Studio.

## Local verification

The release baseline includes Node.js unit tests and a Playwright browser smoke suite. The smoke suite is not the 127-check acceptance certification. See `ACCEPTANCE-GATE.md` and `RELEASE-CLOSURE-STATUS.md` for the current release gate and evidence status.

## Run locally

- Install dependencies: `npm ci`
- Run unit tests: `npm test`
- Run the browser suite: `python tools/browser-tests.py` (requires Playwright and Chromium)

Production deployment is intentionally separate from CI and requires explicit release authorization.