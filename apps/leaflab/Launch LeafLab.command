#!/bin/bash
set -eu
LEAF_ROOT="$(cd "$(dirname "$0")/../.." && pwd -P)"
if [ -z "${LEAF_PYTHON+x}" ]; then
  LEAF_PYTHON="$LEAF_ROOT/.venv/bin/python"
  if [ ! -x "$LEAF_PYTHON" ] || [ ! -f "$LEAF_PYTHON" ]; then
    LEAF_PYTHON="$(command -v python3.11 || true)"
  fi
fi
LEAF_WORKSPACE="${LEAF_WORKSPACE:-$HOME/Library/Application Support/LeafLab}"
LEAF_LEGACY_ROOT="${LEAF_LEGACY_ROOT:-$LEAF_ROOT}"
if [ ! -x "$LEAF_PYTHON" ] || [ ! -f "$LEAF_PYTHON" ]; then
  echo 'LeafLab needs the existing configured Python runtime. Set LEAF_PYTHON; nothing was installed.' >&2
  exit 1
fi
export PYTHONPATH="$LEAF_ROOT/src"
export PYTHONDONTWRITEBYTECODE=1
exec "$LEAF_PYTHON" -B -m leaflab.app --workspace "$LEAF_WORKSPACE" --legacy-root "$LEAF_LEGACY_ROOT"
