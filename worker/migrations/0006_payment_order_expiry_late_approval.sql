-- Model #3 migration 0006: payment order expiry and explicit late-payment approval.
-- Existing pending orders with NULL expires_at are treated as created_at + 48 hours in code.
ALTER TABLE payment_orders ADD COLUMN expires_at INTEGER;
ALTER TABLE payment_orders ADD COLUMN late_approved_at INTEGER;
CREATE INDEX IF NOT EXISTS idx_payment_orders_open ON payment_orders(business_id,status,plan_code,created_at);
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(6,'payment-order-expiry-late-approval',datetime('now'));
