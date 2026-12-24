#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
python_bin="${PYTHON:-.venv/bin/python}"
step() {
  "$python_bin" -m experiments.ravd.cars_calibrated.development "$1"
}

case "${1:-}" in
  prepare|freeze|verify|export|analyze) step "$1" ;;
  check) step replay; step anchors ;;
  train) step calibrate; step paired ;;
  infer) step infer; step export ;;
  *) echo 'usage: bash tools/run_cars_calibrated.sh prepare|check|train|freeze|verify|infer|export|analyze' >&2; exit 2 ;;
esac
