"""Canonical application-owned schema; shared with safe backup validation."""
MODELS=('compact','dino')
JOB_STATES=('queued','running','completed','completed_with_errors','failed','cancelled','interrupted')
TABLES={
'jobs': """CREATE TABLE jobs (
 id TEXT PRIMARY KEY, command_id TEXT NOT NULL UNIQUE, request_json TEXT NOT NULL,
 case_id TEXT NOT NULL, status TEXT NOT NULL, phase TEXT NOT NULL,
 cancel_requested INTEGER NOT NULL DEFAULT 0, reserved_bytes INTEGER NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, error TEXT)""",
'job_items': """CREATE TABLE job_items (
 id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
 image_id TEXT NOT NULL, model TEXT NOT NULL, image_sha256 TEXT NOT NULL,
 position INTEGER NOT NULL, status TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
 result_id TEXT UNIQUE, UNIQUE(job_id,image_id,model))""",
'job_attempts': """CREATE TABLE job_attempts (
 item_id TEXT NOT NULL REFERENCES job_items(id) ON DELETE CASCADE,
 attempt INTEGER NOT NULL, status TEXT NOT NULL, started_at TEXT NOT NULL,
 ended_at TEXT, error TEXT, PRIMARY KEY(item_id,attempt))""",
'analysis_runs': """CREATE TABLE analysis_runs (
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL, image_id TEXT NOT NULL,
 job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE, attempt INTEGER NOT NULL,
 result_json TEXT NOT NULL, created_at TEXT NOT NULL)""",
'app_backups': """CREATE TABLE app_backups (
 id TEXT PRIMARY KEY, filename TEXT NOT NULL, sha256 TEXT NOT NULL, created_at TEXT NOT NULL)"""
}
INDEXES={}

