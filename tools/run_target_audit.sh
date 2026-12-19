#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUBLAS_WORKSPACE_CONFIG=:4096:8
export PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0
python_bin="${PYTHON:-.venv/bin/python}"
case "${1:-plan}" in
  plan)
    "$python_bin" -m experiments.ravd.target_audit.development plan
    "$python_bin" -m tools.gpu_pool plan --queue outputs/ravd/target_audit/anchors.json --queue outputs/ravd/target_audit/paired.json
    ;;
  train)
    "$python_bin" -m experiments.ravd.target_audit.development train --gpus "${GPUS:-0,1,2,3}"
    ;;
  verify)
    "$python_bin" -m experiments.ravd.target_audit.development verify
    ;;
  infer)
    "$python_bin" -m experiments.ravd.target_audit.evaluation infer --gpu "${GPU:-0}"
    ;;
  *) echo 'usage: bash tools/run_target_audit.sh plan|train|verify|infer' >&2; exit 2 ;;
esac
