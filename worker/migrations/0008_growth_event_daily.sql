-- Growth funnel counters: one row per day, event, studio, source and campaign.
-- No per-visitor rows, no IP address, no user id, no cookie value is stored.
-- Every request adds 1 to one row, so the table stays small and cannot be used
-- to rebuild a single person's session.
CREATE TABLE IF NOT EXISTS growth_event_daily(
 day TEXT NOT NULL,
 event TEXT NOT NULL,
 studio TEXT NOT NULL,
 source TEXT NOT NULL,
 campaign TEXT NOT NULL,
 count INTEGER NOT NULL DEFAULT 0,
 updated_at INTEGER NOT NULL,
 PRIMARY KEY(day,event,studio,source,campaign)
);
CREATE INDEX IF NOT EXISTS idx_growth_event_daily_day ON growth_event_daily(day);
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(8,'growth-event-daily',datetime('now'));
