-- Model #3 migration 0003: short-lived, revocable owner console sessions.
CREATE TABLE IF NOT EXISTS admin_sessions(
 session_hash TEXT PRIMARY KEY,
 created_at INTEGER NOT NULL,
 expires_at INTEGER NOT NULL,
 revoked_at INTEGER
);
CREATE INDEX IF NOT EXISTS idx_admin_sessions_expiry ON admin_sessions(expires_at);
INSERT OR IGNORE INTO schema_migrations(version,name,applied_at)
VALUES(3,'short-lived-admin-sessions',datetime('now'));
