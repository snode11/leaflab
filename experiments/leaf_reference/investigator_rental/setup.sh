#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
if command -v python3.11 >/dev/null 2>&1; then
  INVESTIGATOR_PYTHON=python3.11
else
  INVESTIGATOR_PYTHON=python3
fi
"$INVESTIGATOR_PYTHON" -c 'import sys; assert sys.version_info[:2] == (3,11), "Use a Python 3.11 GPU template; do not change the host Python"'
"$INVESTIGATOR_PYTHON" -m venv .venv
.venv/bin/python -m pip install --no-cache-dir torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu126
.venv/bin/python -m pip install --no-cache-dir -r experiments/leaf_reference/investigator_rental/requirements-gpu.txt
.venv/bin/python -m pip check
.venv/bin/python -m experiments.leaf_reference.investigator_rental prepare
.venv/bin/python -m experiments.leaf_reference.investigator_rental preflight --device cuda
