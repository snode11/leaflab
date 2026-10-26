#!/bin/bash
# Separate teammate session. Existing user runtimes/results are not migrated.
set -eu
CONTACT_ROOT="$(cd "$(dirname "$0")/../.." && pwd -P)"
export LEAF_PYTHON="${LEAF_PYTHON:-$CONTACT_ROOT/.venv/bin/python}"
export LEAF_WORKSPACE="${CONTACT_WORKSPACE:-$HOME/.local/share/leaflab/contact-team-demo}"
export LEAFLAB_CONTACT_BUILD_ROOT="${LEAFLAB_CONTACT_BUILD_ROOT:-$CONTACT_ROOT/src/leaflab/web/contact}"
exec /bin/bash "$CONTACT_ROOT/apps/leaflab/Launch LeafLab.command"
