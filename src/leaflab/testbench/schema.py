"""Additive fixed SQLite schema; no SQL is accepted from saved records."""

TABLES = {
    'bench_batches': 'CREATE TABLE bench_batches (batch_id TEXT PRIMARY KEY,case_id TEXT NOT NULL UNIQUE)',
    'bench_imports': 'CREATE TABLE bench_imports (command_id TEXT PRIMARY KEY,request_json TEXT NOT NULL,response_json TEXT NOT NULL)',
    'bench_images': 'CREATE TABLE bench_images (image_id TEXT PRIMARY KEY,case_id TEXT NOT NULL,batch_id TEXT NOT NULL REFERENCES bench_batches(batch_id),image_json TEXT NOT NULL,preview_sha256 TEXT NOT NULL)',
    'bench_runs': 'CREATE TABLE bench_runs (id TEXT PRIMARY KEY,command_id TEXT NOT NULL UNIQUE,request_json TEXT NOT NULL,request_sha256 TEXT NOT NULL,images_json TEXT NOT NULL,title TEXT NOT NULL,status TEXT NOT NULL,phase TEXT NOT NULL,token TEXT,cancel_requested INTEGER NOT NULL,reserved_bytes INTEGER NOT NULL,created_at TEXT NOT NULL,started_at TEXT,finished_at TEXT,error TEXT)',
    'bench_steps': 'CREATE TABLE bench_steps (run_id TEXT NOT NULL REFERENCES bench_runs(id),position INTEGER NOT NULL,step_json TEXT NOT NULL,attempted INTEGER NOT NULL,PRIMARY KEY(run_id,position))',
    'bench_events': 'CREATE TABLE bench_events (id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES bench_runs(id),kind TEXT NOT NULL,created_at TEXT NOT NULL)',
    'bench_timings': 'CREATE TABLE bench_timings (run_id TEXT NOT NULL REFERENCES bench_runs(id),phase TEXT NOT NULL,seconds REAL NOT NULL,PRIMARY KEY(run_id,phase))',
}
