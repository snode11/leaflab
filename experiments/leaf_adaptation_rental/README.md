# DINO source-screen rental operator

Local preparation for a separately authorized private GPU rental. No provider
operation, automatic rental, top-up, lifecycle action or paid API is included.
The scientific recipe is unchanged: ordinary B versus L2-SP R, three original
source folds each, six50-epoch terminal fits. No final fit, external prediction,
parameter sweep, automatic promotion or promise of improved accuracy.

## What transfers

`bundle inventory` writes a small manifest and rsync file list referencing the
canonical project files. It makes no duplicate image/model archive. Only580
source-training pixels, the seven retained metadata members/inventory, original
DINOv2-S/14 base and author source/license, exact scientific/operator code and
compact provenance transfer. No138 exposed-validation/940 comparison pixels,
old VLMs, caches, environments, historical checkpoints or optimizer states.
Known same-content source images remain in their original shared groups/folds;
packaging never changes the cohort by deduplicating it.

On the laptop, from the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python -m experiments.leaf_adaptation_rental.bundle inventory --output /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/rental/leaf_adaptation_20260925
```

Run once; an existing destination is refused. `preparation.json` records exact
bytes and manifest SHA. Later source changes require a new named inventory, not
editing the old one or silently transferring different bytes.

## After the user rents and supplies the new SSH address

Main first checks the new instance identity and reads `/etc/vast-agents-guide.md`.
Never reuse an old instance/IP/PID. Record actual start including setup/idle,
quoted total rate and cumulative prior obligations. Console balance is unknown
until actually observed. Resolve private-upload authority before transfer.

Set these operator values from that verified new instance, not from history:

```sh
DINO_SSH_HOST='root@NEW_INSTANCE_ADDRESS'
DINO_SSH_PORT='NEW_INSTANCE_PORT'
DINO_REMOTE_ROOT='/workspace/leaf_adaptation_20260925'
DINO_LOCAL_ROOT='/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification'
DINO_KIT="$DINO_LOCAL_ROOT/outputs/rental/leaf_adaptation_20260925"
ssh -p "$DINO_SSH_PORT" -o BatchMode=yes -o ConnectTimeout=15 "$DINO_SSH_HOST" 'mkdir -p /workspace/leaf_adaptation_20260925'
rsync -rtp --partial --progress --files-from="$DINO_KIT/payload.rsync-files" -e "ssh -p $DINO_SSH_PORT -o BatchMode=yes -o ConnectTimeout=15" "$DINO_LOCAL_ROOT/" "$DINO_SSH_HOST:$DINO_REMOTE_ROOT/"
rsync -rtp --partial -e "ssh -p $DINO_SSH_PORT -o BatchMode=yes -o ConnectTimeout=15" "$DINO_KIT/transfer_manifest.json" "$DINO_KIT/resource-input.template.json" "$DINO_SSH_HOST:$DINO_REMOTE_ROOT/"
```

Do not add `--delete`. Before retrying, confirm the old transfer exited. Do not
overwrite a different existing deployment. These commands are instructions,
not evidence that upload has happened.

## Environment on the new Linux x86-64 host

Use a Python3.11 virtual environment. These are direct runtime pins matching the
locally tested PyTorch API, with the CUDA12.6 variant explicitly selected from
the [official PyTorch distribution](https://pytorch.org/get-started/previous-versions/).
Remote driver compatibility, dependency install and actual CUDA execution remain
to be checked on the chosen instance. Do not install into the laptop environment.

```sh
cd /workspace/leaf_adaptation_20260925
python3.11 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir 'torch==2.11.0+cu126' --index-url https://download.pytorch.org/whl/cu126
.venv/bin/python -m pip install --no-cache-dir -r experiments/leaf_adaptation_rental/requirements-cuda.txt
.venv/bin/python -m pip check
```

No pretrained model download is needed. This is not a full transitive lock;
capture actual installed package versions (`pip freeze`) for the run. A missing
Python version/driver or install failure is a setup blocker, not permission to
silently change the model/training recipe. No live install has run during prep.

Before any CUDA profile, run the shipped generated process-tree check on the
actual Linux host. It creates only short-lived generated Python processes, no
model/image work. Both cases must pass, with zero skips, while the unrelated
sibling remains alive. Failure blocks launch; do not bypass it.

```sh
.venv/bin/python -B -m pytest tests/leaf_adaptation_rental/test_operator.py -k linux_subreaper_session_escape_cleanup -q -p no:cacheprovider
```

## Configure without inventing budget or time

Copy `resource-input.template.json` to a NEW `resource-input.json` and explicitly
fill every null. Keep execution false until the actual run is authorized.
Resource fields: original `started_at`, absolute `deadline`, original
`max_campaign_seconds`, per-fit `fit_seconds`, `evaluation_seconds`,
`preservation_seconds` (positive seconds/Unix timestamps); monetary fields are
decimal strings: `cumulative_ceiling`, `observed_spend`, `outstanding`, `reserve`,
`hourly_rate`, `storage_transfer`. Preserve USD300 ceiling/USD120 reserve and
previous obligations, including unreconciled costs. No fresh allowance or
account balance is inferred. This template is deliberately non-executable.

Use the manifest SHA retained on the laptop. `configure` verifies the transfer,
creates a separate translated admission and config, never rewrites originals.
Its default is disabled; resource input and explicit `--authorize` must agree
before it can write an enabled configuration. It still does not run anything.

```sh
DINO_MANIFEST_SHA='EXACT_SHA_FROM_LOCAL_PREPARATION_JSON'
.venv/bin/python -B -m experiments.leaf_adaptation_rental.bundle configure --manifest /workspace/leaf_adaptation_20260925/transfer_manifest.json --manifest-sha256 "$DINO_MANIFEST_SHA" --output /workspace/leaf_adaptation_20260925/run-configuration --resource /workspace/leaf_adaptation_20260925/resource-input.json
```

For the later authorized run use a fresh configuration directory, explicitly
enabled resource input and add `--authorize`. Record the returned config SHA.
Check enough absolute time for the profile plus all six configured fit bounds,
evaluation and preservation. The profile does not reset the original clock.

## Launch and backup

After explicitly authorized configuration and resource checks, use the returned
config SHA and a fresh sibling launch directory. Set the profile bound from the
recorded resource plan; it must fit before the full six-fit allowance, evaluation
and preservation. These unset variables deliberately prevent a ready-made paid
execution command:

```sh
: "${DINO_CONFIG:?absolute config path from configuration receipt}"
: "${DINO_CONFIG_SHA:?config SHA from configuration receipt}"
: "${DINO_PROFILE_SECONDS:?explicit bounded profile allowance in seconds}"
.venv/bin/python -B -m experiments.leaf_adaptation_rental.operator launch --config "$DINO_CONFIG" --config-sha256 "$DINO_CONFIG_SHA" --launch-dir /workspace/leaf_adaptation_20260925/launch --profile-seconds "$DINO_PROFILE_SECONDS" --execute
.venv/bin/python -B -m experiments.leaf_adaptation_rental.operator status --launch-dir /workspace/leaf_adaptation_20260925/launch
```

The launch returns immediately; running/completion are different states. Closing
SSH must not stop the detached Linux supervisor. Duplicate/uncertain launches
are not retried blindly. Profile failure or deadline stops owned work and
preserves failure evidence, never silently changes batch size/precision. The
Linux subreaper/pidfd support is checked before launch; local Mac tests cannot
establish actual Linux/GPU behavior. Preserve launch/status/profile/exit records.

Download only selected archive/receipt/completion and compact operator records.
Read actual remote file sizes and the export SHA first; record these alongside
the retained launch/configuration identities. Sum ALL incoming selected bytes,
not only the archive. Use a fresh laptop destination; if a prior partial transfer
exists, check its identity and writer before resuming, never overwrite a
different backup. A suggested future destination is
`outputs/vast_results/dino_adaptation_20260925` beneath the laptop project.

On the laptop, using explicit observed values:

```sh
: "${DINO_BACKUP:?existing fresh absolute laptop backup directory}"
: "${DINO_INCOMING_BYTES:?observed sum of all incoming selected files}"
: "${DINO_ARCHIVE_SHA:?expected SHA from the completed remote export receipt}"
: "${DINO_RESULTS:?absolute remote output_root from the configuration}"
DINO_PY="$DINO_LOCAL_ROOT/.worktrees/qwen-paired/.venv/bin/python"
"$DINO_PY" -B -m experiments.leaf_adaptation_rental.backup space --destination "$DINO_BACKUP" --incoming-bytes "$DINO_INCOMING_BYTES"
rsync -rtp --partial --progress -e "ssh -p $DINO_SSH_PORT -o BatchMode=yes -o ConnectTimeout=15" "$DINO_SSH_HOST:$DINO_RESULTS/selected.tar.gz" "$DINO_SSH_HOST:$DINO_RESULTS/export_receipt.json" "$DINO_SSH_HOST:$DINO_RESULTS/complete.json" "$DINO_BACKUP/"
"$DINO_PY" -B -m experiments.leaf_adaptation_rental.backup verify --archive "$DINO_BACKUP/selected.tar.gz" --receipt "$DINO_BACKUP/export_receipt.json" --completion "$DINO_BACKUP/complete.json" --expected-sha256 "$DINO_ARCHIVE_SHA" --output "$DINO_BACKUP/backup_verification.json"
```

Also retain `launch.json`, `profile.json`, `exit.json`, terminal `status.json`,
and the campaign-parent `.results.rental-claim.json` (for a campaign named
`results`), plus `configuration_receipt.json` and source transfer manifest/list.
Record `pip freeze` as the compact actual environment record. The exact config
and direct dependency record are already in the selected archive. Do not copy
locks, status temporaries or verbose logs. These sidecars are a separate
operator record copy, not a reason to duplicate the archive or entire run tree.
Before declaring backup complete, verify those selected records against the
observed remote hashes and confirm no required transfer/workload is active.
Keep15GiB laptop headroom after ALL incoming bytes. Required archive members
are checked once without full extraction. No deletion or provider stop is part
of this kit. Application exit does not stop provider billing. The six full
adapted states are necessary distinct results; their roughly0.53GB uncompressed
size is an estimate, not an observed export. Do not copy original base/data back
from the rental.

## Evidence and handoff

Binding spec: `docs/superpowers/specs/2026-09-25-dino-rental-kit-design.md`.
Method spec: `docs/superpowers/specs/2026-09-25-trainable-dino-core-design.md`.
Main verification and independent review are separate required readiness records.
TDD/generated tests prove software behavior, not a GPU fit, runtime guarantee,
accuracy improvement, external validity or novel regularization algorithm.
L2-SP and DINOv2 keep their original attribution. No demo work is included.
