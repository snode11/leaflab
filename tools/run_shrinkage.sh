#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
python_bin="${PYTHON:-.venv/bin/python}"
step() {
  "$python_bin" -m experiments.ravd.shrinkage.run "$1"
}

case "${1:-}" in
  prepare|check|endpoints|rho|train|audit) step "$1" ;;
  all) for action in prepare check endpoints rho train audit; do step "$action"; done ;;
  *) echo 'usage: bash tools/run_shrinkage.sh all|prepare|check|endpoints|rho|train|audit' >&2; exit 2 ;;
esac
