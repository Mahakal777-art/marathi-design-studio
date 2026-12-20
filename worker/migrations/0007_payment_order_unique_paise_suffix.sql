-- Model #3 migration 0007: unique paise suffix per open payment order.
-- amount_base_paise is the plan price and paise_suffix (1-99) makes the payable
-- total unique while the order is open and for 48 hours after expiry.
ALTER TABLE payment_orders ADD COLUMN amount_base_paise INTEGER;
ALTER TABLE payment_orders ADD COLUMN paise_suffix INTEGER;
CREATE INDEX IF NOT EXISTS idx_payment_orders_suffix ON payment_orders(amount_base_paise,status,paise_suffix,expires_at);
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(7,'payment-order-unique-paise-suffix',datetime('now'));
