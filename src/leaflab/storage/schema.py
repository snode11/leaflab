"""Fixed application data schema. Never execute SQL from a backup manifest."""

SCHEMA = '''
CREATE TABLE IF NOT EXISTS cases (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, plant TEXT NOT NULL, plot TEXT NOT NULL,
 observed_on TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 trashed INTEGER NOT NULL CHECK(trashed IN (0,1))
);
CREATE TABLE IF NOT EXISTS images (
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
 sha256 TEXT NOT NULL, media_type TEXT NOT NULL, width INTEGER NOT NULL,
 height INTEGER NOT NULL, retained_original INTEGER NOT NULL CHECK(retained_original IN (0,1)),
 preview_sha256 TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
 note TEXT NOT NULL, author TEXT NOT NULL, suggested_label TEXT,
 uncertain INTEGER NOT NULL CHECK(uncertain IN (0,1)), created_at TEXT NOT NULL
);
'''
