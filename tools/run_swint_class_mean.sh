#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
python_bin="${PYTHON:-.venv/bin/python}"
module=experiments.ravd.swint_class_mean
work=outputs/ravd/swint_class_mean
locks=/home/ET/chenhan/fyp-ravd/locks

# POOL_ARGS holds extra tools.gpu_pool options such as "--max-load-unshared 6 --max-jobs-per-gpu 6".
pool() {
  "$python_bin" -m tools.gpu_pool run --queue "$work/$1.json" --state-dir "$work/$1" \
    --gpus "${GPUS:-0,1,2,3}" --gpu-lock-dir "$locks" ${POOL_ARGS:-}
}

case "${1:-}" in
  prepare|verify) "$python_bin" -m "$module.development" "$1" ;;
  train)
    # The pool can exit normally with failed jobs. The audits enforce complete, matching runs.
    "$python_bin" -m "$module.development" prepare
    "$python_bin" -m "$module.evaluation" replay --gpu "${GPU:-0}"
    pool anchors
    "$python_bin" -m "$module.development" audit-anchors
    pool paired
    "$python_bin" -m "$module.development" freeze
    ;;
  replay) "$python_bin" -m "$module.evaluation" replay --gpu "${GPU:-0}" ;;
  infer)
    "$python_bin" -m "$module.evaluation" infer --gpu "${GPU:-0}"
    "$python_bin" -m "$module.evaluation" export
    ;;
  analyze) "$python_bin" -m "$module.evaluation" analyze ;;
  *) echo 'usage: bash tools/run_swint_class_mean.sh prepare|replay|train|verify|infer|analyze' >&2; exit 2 ;;
esac
