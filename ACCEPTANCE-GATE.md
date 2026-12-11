# A001-A127 Acceptance Gate

**Status: OPEN — NOT CERTIFIED.**

The workflow `.github/workflows/ci.yml` currently runs the existing source verifier,
20 Node unit tests, and the existing grouped Playwright browser smoke scenarios.
It does **not** claim to execute 127 independently identifiable acceptance tests.

A001-A127 may only be marked PASS after an individual executable test for that ID
has run and its result and evidence have been recorded. BLOCKED and NOT RUN are
not PASS. The five previously disputed items A051, A052, A056, A071 and A073
require direct functional browser evidence.

Do not use this baseline CI workflow as a release certification gate until the
127-case suite and per-ID result reporter have been implemented and reviewed.
