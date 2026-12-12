-- Bind a completed offer-create idempotency reservation to its validated request.
-- Existing rows intentionally remain NULL: they cannot be safely replayed because their original payload was not recorded.
ALTER TABLE idempotency_keys ADD COLUMN request_fingerprint_hash TEXT;
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(4,'offer-create-request-fingerprint',datetime('now'));
