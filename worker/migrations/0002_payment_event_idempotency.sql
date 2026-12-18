-- Model #3 migration 0002: make one-time payment lifecycle events idempotent.
-- One order can have at most one event of each lifecycle type.
-- This prevents concurrent/replayed verification from duplicating ledger events.
CREATE UNIQUE INDEX IF NOT EXISTS idx_payment_events_order_type
ON payment_events(payment_order_id,event_type);
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(2,'payment-event-idempotency',datetime('now'));
