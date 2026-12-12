# P1 — Offer-create idempotency key is not bound to request payload

**Status:** Open — discovered by live GATE-6 on the deployed preview Worker  
**Severity:** P1  
**Found in:** Worker release `e2fe256630616e0e00c079f38db9859afd42fbaf`, version 33  
**Evidence run:** GitHub Actions `49011285965`, artifact `gate6-http-finalization` (ID `16634865111`)

## Reproduction

1. Create an offer with idempotency scope `offer.create` and key `ff480419d051583ef409fba329ecfa6a`.
2. Repeat the request with the same key but a changed offer headline (the GATE-6 R3 synthetic request changed the original headline by appending ` ALTERED`).
3. The Worker returned **HTTP 200** and replayed the original cached response:
   - original slug: `5914979e8e6af2a5dc820c55157b543b`
   - response matched the original cached `response_json`.
4. D1 verification and cleanup found no second business, offer, asset or idempotency row for the changed request.

This is **not correct behaviour**. A completed key must not silently accept a different request payload.

## Expected behaviour

- Same key + same canonical request payload: replay the original successful response.
- Same key + different canonical request payload: return **HTTP 409 Conflict** or **HTTP 422 Unprocessable Content**; create nothing and do not change the original idempotency record.
- Concurrent same-key/same-payload requests: exactly one creation; all other callers receive the identical successful response.
- Concurrent same-key/different-payload requests: only the payload that won the reservation is accepted; the other payload receives 409/422.

## Root cause indicated by source inspection

The current `idempotency_keys` table stores scope, key, resource ID and cached response but no request fingerprint. The offer-create path replays `response_json` when it finds an existing completed key, without comparing the current payload against the payload that originally claimed that key.

## Step-8 fix and acceptance tests

1. Add an additive migration for a canonical request fingerprint/hash on idempotency reservations. Backfill/compatibility handling for existing rows must be explicit.
2. Compute the fingerprint from the validated canonical request (including the merchant edit-token identity, without storing the raw token).
3. On an existing key, compare the fingerprint before returning a cached response. Mismatch must return 409 or 422 and leave all records unchanged.
4. Keep reservation/creation atomic under concurrent requests and preserve same-payload replay behaviour.
5. Add regression tests for completed-key mismatch, in-progress mismatch, same-payload replay, 20-way identical concurrency, failed-validation retry, expired key and concurrent competing payloads.
6. Verify mismatch requests leave businesses, offers, assets, audit events and idempotency rows unchanged.

**Release boundary:** no Worker source or deployment was changed during GATE-6. This issue is deferred to Step 8 as requested.
