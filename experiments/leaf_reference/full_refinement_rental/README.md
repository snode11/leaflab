# Full leaf refinement: one sequential rental

Preparation only: these commands have not been run on a rental. Obtain the
separate rental/upload/spend authorization and reconcile cumulative costs first.
Use a Linux NVIDIA Python 3.11 machine. A 48 GB-class GPU is a planning
recommendation, not a measured fit guarantee. No automatic precision, model,
batch-size or recipe fallback is allowed. Expose one GPU as CUDA device 0;
both producers must use that same device. CUDA and BF16 must pass preflight.

## Before starting the clock-dependent queue

Verify the upload archive and its adjacent receipt using Main's package verifier
before extraction. Work from the extracted `full_leaf_refinement_20260923` root.
`FULL_MANIFEST.json` authenticates the combined files and the byte-identical
historical `KIT_MANIFEST.json`; the old manifest's root name is historical.
Do not modify either manifest or any pinned source/recipe to force a check.

Record the ORIGINAL rental start as Unix seconds, actual hourly rate, and total
prior spending/committed charges including setup/storage/transfer/taxes. Never
replace the rental start with launch time. Installation, asset transfer and idle
time consume the SAME maximum six hours. USD300 is the cumulative project
ceiling, with USD120 reserved and at least USD20 prior/setup encumbrance—not a
fresh allowance for each phase. Shorten the window if the reconciled balance
requires it. Shell variables below are examples to fill from actual records:

```bash
export RENTAL_STARTED_AT='ACTUAL_ORIGINAL_UNIX_SECONDS'
export RENTAL_HOURLY_RATE='ACTUAL_USD_PER_HOUR'
export PROJECT_PRIOR_USD='ACTUAL_SPENT_AND_COMMITTED_AT_LEAST_20'
bash experiments/leaf_reference/full_refinement_rental/setup.sh
```

Setup installs the fixed dependency pins and prepares host-local manifests; it
does not fetch Qwen weights or run training. Wheel/driver compatibility remains
unverified until this setup and CUDA smoke succeed. Retain 15 GiB free after
staging the approximately 17.5 GB base snapshot. Never put it inside the result
archive, commit it, or create redundant copies of existing dataset images.

## Explicit asset staging (not automatic queue behavior)

Use this exact public model revision and an absolute real nonsymlink directory
whose basename is the revision. No token or credentials are embedded/required
by the pinned public fetch. This download is for the authorized rental only;
it has NOT been performed during local preparation.

```bash
export QWEN8_SNAPSHOT='/workspace/models/0c351dd01ed87e9c1b53cbc748cba10e6187ff3b'
export QWEN8_PINS='experiments/leaf_reference/full_refinement_rental/qwen8_snapshot.json'
# Only if the exact assets are not already staged:
.venv/bin/python -m experiments.leaf_reference.full_refinement_assets fetch \
  --snapshot "$QWEN8_SNAPSHOT" --pins "$QWEN8_PINS"
.venv/bin/python -m experiments.leaf_reference.full_refinement_assets verify \
  --snapshot "$QWEN8_SNAPSHOT" --pins "$QWEN8_PINS"
.venv/bin/python -m experiments.leaf_reference.full_refinement_rental preflight \
  --snapshot "$QWEN8_SNAPSHOT" --device cuda
```

All shard/file hashes are checked on first transfer. Later verification reuses
only an exact path/pin/stat-bound receipt plus config provenance; monitoring
does not repeatedly rehash 17.5 GB. Fetch/verify failures stop preparation.
The queue never fetches a missing asset. Keep the asset receipt and pin JSON.

## Launch once; no competing GPU job

```bash
bash experiments/leaf_reference/full_refinement_rental/launch.sh \
  --snapshot "$QWEN8_SNAPSHOT" --device cuda \
  --started-at "$RENTAL_STARTED_AT" --hourly-rate "$RENTAL_HOURLY_RATE" \
  --spent-usd "$PROJECT_PRIOR_USD" --max-hours 6
```

The launcher detaches from the terminal and prints its PID/log path. Closing SSH
does not terminate it. Do NOT run the old standalone Investigator launcher or
start a second Qwen process. One outer lock prevents duplicate full queues;
each Qwen GPU phase shares the original Investigator GPU lock. A live prior
launch PID refuses a duplicate launch. This conservative PID check requires
manual diagnosis if an unrelated later process reuses the PID.

Order: source-training-only Qwen CUDA smoke → original Investigator queue
(generated two-stage CUDA/CPU-reload smoke, source-training minibatch profile,
one 10+5 fit, eight streams) → one Qwen8B LoRA fit (3 epochs, seed 20260921) →
pretrained and LoRA validation streams → pretrained and LoRA evaluation streams
→ compact export. The same absolute deadline is passed to every phase.
No external/evaluation image selects a checkpoint or smoke setting. Historical
matched leaf-only baselines are reused as provenance, not refitted.

Investigators use the unchanged 580 training/138 validation/940 evaluation
identities. Evaluation separates PlantCity 842, Imtiaz 59 and PlantSeg 39; the
last is same-source held-out, not an independently collected external dataset.
All evaluation cohorts have prior exposure. No fresh-blind-test or superiority
claim follows from this preparation, and single-seed runs do not measure seed
variability. Qwen's ordinary LoRA recipe is closed in its producer; no extra
arms, epochs, seeds, distillation or grid search is queued.

## Monitor, failures and recovery

```bash
cat full_state/state/queue-state.json
cat full_state/launch.json
# Use the exact log path printed by launch.json:
tail -n 40 full_state/launch-*.log
```

`full_state/` is the new namespace; original Investigator `state/` and `results/`
are retained. Qwen outputs are under `full_state/qwen8_results/`. Failure blocks
every later phase. Completed jobs are adopted only after their fingerprint and
EXACT required output hashes match; changed code/inputs/snapshot/clock refuse.
Partial jobs are retained and refuse automatic overwrite. Do not delete/stash
them, manufacture receipts, edit deadlines, or request fresh start times to
bypass a failure. This launcher promises completed-job continuation only, not
automatic recovery of partial fits/predictions. Diagnose through Main first.
After a diagnosed safe interruption, rerun the identical launch command only
when its previous PID no longer exists and the original window is still open.

Each outer phase runs in its own process group/session, including the nested
Investigator worker. On timeout or SIGTERM/SIGINT cancellation, the supervisor
sends TERM to that owned group, allows at most one second of grace, escalates
to KILL, reaps its direct worker and checks that no group member is executing
before returning failure/releasing the outer queue locks. It never signals the
launcher's group. Cleanup time is teardown, not an extended work deadline.
Keep the supervisor alive for cleanup; SIGKILL or host loss cannot run Python
cleanup. Generated tests cover normal and TERM-resistant grandchildren and
SIGTERM cancellation; zombies awaiting OS reaping are not executing workers.

## Return the compact archive, verify, then STOP

Success is `full_state/completion.json`, not merely a process exit or selected
checkpoint. Download BOTH `full_refinement_results.tar.gz` and its adjacent
`.json` receipt. Verify after transfer:

```bash
.venv/bin/python -m experiments.leaf_reference.full_refinement_rental verify-results \
  full_refinement_results.tar.gz
```

The full archive includes the original selected-only Investigator archive once,
not a second copy of its members. Qwen exports selected adapter/history, four
prediction/binding/metric streams, source authority via the nested archive,
new code/recipe/pins/reuse provenance, dependency/environment and asset records,
and exact job receipts. Base weights, dataset pixels, `last.pt`, optimizer state,
caches and virtual environments are excluded. CUDA-smoke diagnostic state is
not result evidence. Preserve prior negative results and ordinary baselines.

After local backup verification, explicitly STOP the rental using the provider's
authenticated control. Application completion/deadline does NOT stop billing.
No blind shutdown/provider-lifecycle command is included here. Confirm actual
compute stop; retained storage can still incur fees.
