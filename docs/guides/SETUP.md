# Setup and bounded generated checks

Updated 6 October 2026. Clone/access instructions are in [README.md](../../README.md).
Use [earlier handoff overview](../archive/2026-10-06_earlier_handoff_overview.md) for the current delivery and checks;
the original manifest/verification are historical, not current-tree certificates.
Commands here are teammate instructions. This documentation refresh does not
install dependencies, start the app, run tests or certify a fresh machine.

## Independent runtime

Use an independently provisioned Python **3.11** with SQLite on a local POSIX
filesystem. Python 3.11.15 was used in the source environment; that is not a
certificate for other machines. Use real non-symlink directories and preserve
accepted source/JSON bytes. Each collaborator uses their own private workspace
outside this folder (0700, unchanged 2 GiB quota and 15 GiB free-disk floor).

The browser UI has no npm build or downloaded frontend dependency. Node is only
needed for JavaScript developer tests. Standard-library Python is sufficient
for the read-only Research view and retained Inspector metadata; Pillow enables
optional image decoding. Neither metadata workflow needs model weights.

```bash
cd /absolute/path/to/leaflab
export LEAF_PYTHON="$(command -v python3.11)"
test -n "$LEAF_PYTHON" && test -x "$LEAF_PYTHON"
"$LEAF_PYTHON" --version
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/src"
"$LEAF_PYTHON" -B -m leaflab.app --help
bash -n 'apps/leaflab/Launch LeafLab.command'
"$LEAF_PYTHON" -B - <<'PY'
from pathlib import Path
import sys
from leaflab.inspector.evidence import PairEvidence
from leaflab.research.snapshot import build_research_snapshot
research = build_research_snapshot(Path.cwd())
assert research['read_only'] is True
assert research['comparison']['status'] == 'available', research['comparison']['reason_code']
panels = research['comparison']['data']['datasets']
assert [(p['dataset_id'], p['n_images'], len(p['rows'])) for p in panels] == [
    ('plantcity', 842, 15), ('plantseg', 39, 15), ('imtiaz', 59, 15)]
for name, section in research['source_studies'].items():
    print('Source study:', name, section['status'], section['reason_code'])
snapshot = PairEvidence(Path.cwd()).snapshot()
assert len(snapshot['rows']) == 940
assert [(s['source_id'], s['count']) for s in snapshot['sources']] == [
    ('plantcity', 842), ('plantseg', 39), ('imtiaz', 59)]
assert not {'torch', 'transformers', 'numpy', 'PIL', 'open_clip'} & set(sys.modules)
print('Research: 15 conditions x 3 datasets; Inspector: 940 rows; no model imports')
PY
```

If admission fails, report the error; do not rewrite hashes, substitute synthetic
predictions or regenerate evidence. A missing or invalid source-study record
is shown as unavailable, not replaced with a fabricated result. This check is
not model readiness, a complete app test or native-device acceptance. Current
selected evidence and verification are indexed in CURRENT_STATUS; the original
handoff receipts remain historical.

## Launch and expected behavior

```bash
export LEAF_LEGACY_ROOT="$PWD"
export LEAF_WORKSPACE="$HOME/Library/Application Support/LeafLab-team"
bash 'apps/leaflab/Launch LeafLab.command'
```

Keep the interpreter override in each new shell. The launcher opens an authenticated
loopback session and owns its app instance; never share tokens/session URLs. Do not
copy another user's SQLite/WAL/instance files. The retained AppleScript's historical
runtime is not a portable compiled application. No `LeafLab.app` is supplied.

**Describe image** is the default page. With Pillow, import one ordinary JPEG,
PNG or WebP (at most 8 MiB and 20 megapixels); export HEIC to a supported format
first. Import and preview do not invoke a model. Clicking **Describe** requests
real local generation and requires the exact pinned pretrained
`Qwen/Qwen3-VL-4B-Instruct` snapshot plus its compatible runtime/provenance and
current device admission. The supported description path is Apple Silicon
macOS MPS/FP16; this package does not certify another device. Descriptions do not
require the leaf LoRA adapter or research datasets. They can be wrong and are
not disease identification, diagnosis or treatment advice. Saved description
history can be read without rerunning inference; personal history is not bundled.

**Research** needs no model: it displays 15 conditions across PlantCity, PlantSeg
and Imtiaz, selected checkpoint/runtime evidence, and source-study negatives and
second-opinion findings. **Inspect Qwen4B changes** within Research opens the
separate retained 940-case pair; it is not a per-case inspector for all 15
conditions. Saved reports and missing historical previews do not trigger
inference. See [earlier handoff overview (Research view)](../archive/2026-10-06_earlier_handoff_overview.md) for metric/population limits.

**Leaf comparison** is a separate new-image classification workflow, not a
description mode or a reliable healthy/unknown screening test. It needs its own
exact selected model states and runtime admission. **Try a sample** additionally
needs separately admitted source pixels. Missing assets refuse execution rather
than silently substitute a model. Do not execute native acceptance or
research-run scripts merely to browse the app; do not replace checkpoints or
change expected hashes to force readiness.

For later new-image classification, ask the owner for the exact selected Compact/DINO
state, matching configuration/producer/provenance and loading instructions. Qwen
needs its pinned base plus the relevant runtime admission; the LoRA condition
also needs its exact adapter. A downloaded base is not the project-trained state,
and an old machine's acceptance receipt does not certify your hardware. See
[ASSETS_AND_RIGHTS.md](ASSETS_AND_RIGHTS.md).
There is no turnkey training or silent CPU/device/model fallback.

## Development dependencies

[requirements-dev.txt](../../requirements-dev.txt) pins **pytest 8.4.1**,
**Pillow 12.2.0** and **NumPy 1.26.4**. No dependencies were installed during this documentation task.
Use an existing compatible interpreter or a separately provisioned environment:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
export LEAF_PYTHON="$PWD/.venv/bin/python"
export LEAF_LEGACY_ROOT="$PWD"
export LEAF_WORKSPACE="$HOME/Library/Application Support/LeafLab-team"
```

This optional collaborator setup contacts the configured package index unless
offline wheels are supplied independently. It is not an automatic installer or
authorization to download models. These direct pins are not a complete historical
ML environment lock. Torch/Transformers are unnecessary for the commands below.

The fake Qwen tests reuse a NumPy-backed `Tensor` helper, hence the third dependency;
they do not load a real Torch model. This is the focused generated app selection:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/src" "$LEAF_PYTHON" -B -m pytest -q \
  tests/leaflab/testbench/test_testbench_runtime.py \
  tests/leaflab/testbench/test_testbench_qwen.py \
  tests/leaflab/testbench/test_testbench_api.py \
  tests/leaflab/testbench/test_testbench_lifecycle.py \
  tests/leaflab/testbench/test_testbench_records.py \
  tests/leaflab/testbench/test_testbench_backup.py \
  tests/leaflab/testbench/test_testbench_exports.py \
  tests/leaflab/testbench/test_testbench_acceptance.py \
  tests/leaflab/inspector/test_inspector_evidence.py \
  tests/leaflab/inspector/test_inspector_records.py \
  tests/leaflab/inspector/test_inspector_exports.py \
  tests/leaflab/inspector/test_inspector_previews.py \
  tests/leaflab/inspector/test_inspector_api.py \
  tests/leaflab/descriptions/test_descriptions_runtime.py \
  tests/leaflab/descriptions/test_descriptions_records.py \
  tests/leaflab/descriptions/test_descriptions_lifecycle.py \
  tests/leaflab/descriptions/test_descriptions_api.py \
  tests/leaflab/descriptions/test_descriptions_backup.py \
  tests/leaflab/descriptions/test_upload_description_acceptance.py \
  tests/leaflab/research/test_research_snapshot.py \
  tests/leaflab/research/test_research_api.py \
  -p no:cacheprovider
```

These tests use generated pixels, fake runtime boundaries and temporary storage;
some use loopback HTTP. They do not load real models or certify native timing.
Generated fixture disk thresholds may differ from unchanged production limits.
Keep sibling test helpers together. Do not run the entire historical test tree as
a setup requirement: it includes omitted assets/platform-specific research work.

## JavaScript checks

Use a Node release supporting built-in `node:test`; no npm packages are required:

```bash
node --test tests/leaflab/web/test_testbench_view.mjs \
  tests/leaflab/web/test_testbench_controller.mjs \
  tests/leaflab/web/test_inspector_web.mjs \
  tests/leaflab/web/test_descriptions_view.mjs \
  tests/leaflab/web/test_descriptions_controller.mjs \
  tests/leaflab/web/test_research_view.mjs \
  tests/leaflab/web/test_research_controller.mjs
```

The original `VERIFICATION.json` records dated relocated results and runtime
versions, not results for today's edited checkout. No pass count or fresh-machine
certificate is inferred from that historical receipt. Use
[earlier handoff overview](../archive/2026-10-06_earlier_handoff_overview.md) for Main's current verification and
its optional generated research-check command. Main's
[requirements-research.txt](../../requirements-research.txt) includes the development
pins plus SciPy 1.17.1 and scikit-learn 1.7.1; it is a direct-pin list, not a
complete ML environment lock. Use that documented subset, not the full native
lifecycle/asset test tree. These research-producer development checks are not
needed for the read-only Research page or ordinary app startup,
and installing those packages neither downloads models nor authorizes a study.

## If something is unavailable

- **Private clone refused:** confirm your GitHub account has access with the
  owner. Do not share a token or change repository visibility.
- **Interpreter missing:** install/provision your own compatible Python 3.11;
  set `LEAF_PYTHON` explicitly. Do not paste a maintainer's absolute interpreter path.
- **Startup/storage refusal:** check that the checkout/workspace are real,
  absolute local directories, the workspace is outside the repo and private, and
  at least 15 GiB disk remains free. Preserve existing state; do not delete a store
  or relax the quota/headroom checks to force startup.
- **Research/Inspector evidence admission failure:** record the exact checked-out
  revision and a sanitized error for the owner. Preserve accepted files; never
  edit their digests.
- **No historical previews or inference:** expected without optional images or
  authenticated model states. Read-only Research remains the initial model-free
  workflow.

Do not post workspace databases, session links, credentials, runtime/operator
receipts or personal image paths in an issue. Report OS/Python version, the
command with private paths removed, expected behavior and focused test results.

## Portability limits

Native Windows lacks the required fcntl/UID/POSIX behavior; WSL is unverified.
Linux core POSIX operation does not provide the current macOS browser bootstrap.
A wheel includes app/web source, not evidence/experiments/catalog assets; use this
source folder. `project.py` and historical catalog links describe optional archives,
not app health. Missing previews/models are expected; consult
[ASSETS_AND_RIGHTS.md](ASSETS_AND_RIGHTS.md), not an old rental command.
