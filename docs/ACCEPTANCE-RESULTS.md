# A001–A127 Acceptance Results

**Release state: OPEN — NOT CERTIFIED**

Register validation: 127 unique acceptance IDs, A001 through A127. The four status counts total 127.

| Status | Count |
|---|---:|
| PASS | 25 |
| FAIL | 0 |
| BLOCKED | 102 |
| NOT RUN | 0 |
| **Total** | **127** |

The 25 PASS entries are backed by existing Node unit/static/package assertions cited in the detailed traceability register. They are not 25 independently executed browser workflows. The 102 BLOCKED requirements were not observed in the browser because the managed local browser policy rejected navigation before the application loaded. No BLOCKED item is promoted to PASS.

The existing 11 grouped Playwright smoke scenarios are a baseline smoke suite, not 127 acceptance tests. A051, A052, A056, A071 and A073 remain unverified at the UI/functional level.
