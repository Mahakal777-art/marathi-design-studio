-- Model #3 migration 0005: make event persistence and daily metric increments atomic.
-- The trigger runs inside the same SQLite statement as the offer_events INSERT.
-- INSERT OR IGNORE ignores duplicate event IDs without firing the trigger, so a
-- queue retry or duplicate delivery can never increment metrics twice, and a
-- failed metric update rolls back the event insert instead of leaving an event
-- that is permanently missing from daily_offer_metrics.
-- Existing offer_events and daily_offer_metrics rows are not modified.
CREATE TRIGGER IF NOT EXISTS trg_offer_events_daily_metrics
AFTER INSERT ON offer_events
FOR EACH ROW
BEGIN
 INSERT INTO daily_offer_metrics(offer_id,event_day,page_views,whatsapp_clicks,shares,qr_scans,updated_at)
 VALUES(
  NEW.offer_id,
  NEW.event_day,
  CASE WHEN NEW.event_type='page_view' THEN 1 ELSE 0 END,
  CASE WHEN NEW.event_type='whatsapp_click' THEN 1 ELSE 0 END,
  CASE WHEN NEW.event_type='share' THEN 1 ELSE 0 END,
  CASE WHEN NEW.event_type='qr_scan' THEN 1 ELSE 0 END,
  NEW.created_at
 )
 ON CONFLICT(offer_id,event_day) DO UPDATE SET
  page_views=page_views+excluded.page_views,
  whatsapp_clicks=whatsapp_clicks+excluded.whatsapp_clicks,
  shares=shares+excluded.shares,
  qr_scans=qr_scans+excluded.qr_scans,
  updated_at=excluded.updated_at;
END;
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(5,'offer-event-daily-metrics-atomic',datetime('now'));
