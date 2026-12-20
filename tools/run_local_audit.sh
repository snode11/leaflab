#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
python_bin="${PYTHON:-.venv/bin/python}"
module=experiments.ravd.local_audit
work=outputs/ravd/local_audit
case "${1:-plan}" in
  plan)
    "$python_bin" -m "$module.development" plan
    "$python_bin" -m tools.gpu_pool plan --queue "$work/anchors.json" --queue "$work/paired.json"
    ;;
  train) "$python_bin" -m "$module.development" train --gpus "${GPUS:-0,1,2,3}" ;;
  verify) "$python_bin" -m "$module.development" verify ;;
  infer|export|analyze) "$python_bin" -m "$module.evaluation" "$1" --gpu "${GPU:-0}" ;;
  *) echo 'usage: bash tools/run_local_audit.sh plan|train|verify|infer|export|analyze' >&2; exit 2 ;;
esac
