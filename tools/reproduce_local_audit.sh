#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python_bin="${PYTHON:-.venv/bin/python}"
evidence=paper/ijcai2027/evidence
work=outputs/ravd/local_audit
"$python_bin" "$evidence/reproduce_local_audit.py" --require-results
if [[ -f "$work/analysis.json" ]]; then
    "$python_bin" - "$work/analysis.json" "$evidence/inputs/local_audit_report.json" <<'PY'
import json
from pathlib import Path
import sys

server, replay = (json.loads(Path(p).read_bytes()) for p in sys.argv[1:])
if server != replay:
    raise SystemExit("Local audit differs from the returned analysis")
print("All fields match the returned analysis")
PY
fi
"$python_bin" "$evidence/generate_tables.py"
"$python_bin" tools/paper_analysis_tables.py
"$python_bin" tools/paper_analysis_figures.py
