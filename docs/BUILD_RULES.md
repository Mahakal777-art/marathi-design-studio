# Build Rules

These rules govern all work in this repository and every continuation session.

1. **Build, don't audit.** Execute the requested implementation or verification task. Do not substitute an audit, report, or status review for the requested work.
2. **Chat replies are limited to 10 lines.** Keep the response to verified outcomes and genuine blockers.
3. **No inventories or plans as deliverables.** Put necessary implementation details, evidence, and durable handover notes in the repository.
4. **Fix only task-blocking bugs.** If a discovered bug does not block the current task, do not expand scope; add one concise line to docs/BACKLOG.md.
5. **UI work requires screenshots.** Every UI task must finish with captured screenshots that demonstrate the resulting UI. If screenshots cannot be captured, report the blocker and do not claim UI completion.
6. **Preserve tests.** Never weaken, remove, skip, or bypass tests to obtain a passing result. Fix the implementation or test setup instead.
7. **Protect release boundaries.** Never modify or deploy to main or production unless a separate explicit instruction authorizes that exact action. Work only on the named feature/preview scope.
8. **Protect credentials.** Never request, print, log, commit, or expose secret values, tokens, passwords, or private credentials.
9. **Protect data.** Never delete or mutate records that were not created by the current task's own tests. Clean test data only by verified exact IDs and preserve audit history unless the test explicitly owns an audit record.
10. **Evidence only.** Never claim a change, test, cleanup, deployment, screenshot, or success unless the corresponding result was actually observed and verified.

When a task reaches a meaningful checkpoint, update docs/EXECUTION_HANDOVER.md with the exact commit, actions performed, evidence, cleanup status, and remaining blocker. Do not repeat completed work in chat.
