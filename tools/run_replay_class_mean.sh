#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
python_bin="${PYTHON:-.venv/bin/python}"
step() {
  "$python_bin" -m experiments.ravd.replay_class_mean.development "$1"
}

case "${1:-}" in
  prepare|freeze|verify|export|analyze) step "$1" ;;
  check) step replay; step anchors ;;
  train) step paired ;;
  infer) step infer; step export ;;
  *) echo 'usage: bash tools/run_replay_class_mean.sh prepare|check|train|freeze|verify|infer|export|analyze' >&2; exit 2 ;;
esac
