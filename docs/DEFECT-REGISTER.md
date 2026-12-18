# Defect Register

**Release state: OPEN — NOT CERTIFIED**

## Verified test-infrastructure fixes

| Item | Root cause | Corrective action | Verification |
|---|---|---|---|
| Non-portable legacy integrity test | Test referenced a sibling `/mnt/data/source/legacy/index.legacy.html` path not present in a clean checkout | Replaced path dependency with immutable SHA-256 comparison of `legacy/index.legacy.html` | Node unit test UT-20 PASS; digest `8f31206e40f09f9975a4b2759793114ca3b3c4a59593dc50654ea65b5528b374` |
| Browser evidence lacked durable diagnostics | Existing grouped browser checks did not emit a complete machine-readable result bundle | Added JSON/HTML evidence writer, Playwright trace and failure screenshots; BLOCKED navigation is represented as BLOCKED | Python reporter tests 2/2 PASS; current navigation attempt correctly reports BLOCKED |

## Open verification blockers

| Item | Status | Reason |
|---|---|---|
| A003, A007 and 100 further acceptance requirements | BLOCKED | Browser navigation policy stopped the local Playwright run before the app loaded. |
| A051 | BLOCKED | Actual Marathi font rendering not observed in an authorized browser. |
| A052 | BLOCKED | Actual color selection and rendered result not observed. |
| A056 | BLOCKED | Actual export bytes/format/integrity not observed through UI. |
| A071 | BLOCKED | Form-field undo/redo not observed through UI. |
| A073 | BLOCKED | Photo add/remove undo/redo not observed through UI. |
| P0/P1 classification | NOT TRIAGED | Product behavior could not be comprehensively exercised; do not infer zero defects from missing execution. |

No assertion was weakened and no browser-blocked case was relabeled PASS.
