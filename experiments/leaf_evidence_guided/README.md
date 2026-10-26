# Automatic LeafLab

Upload one tomato-leaf photo → automatic regions → early blight, late blight or
leaf mold prediction. No drawing, reference photo, label hint, account or sign-in.
The overlay shows **regions used**, not confirmed diseased tissue. Healthy/nonleaf
rejection and calibrated confidence are not yet validated.

## What is trained

- Tiny12×12 evidence scorer:154 existing source-training disease masks,20epochs.
- Frozen Qwen3-VL-4B with rank8 value-projection LoRA:580 source-training images,
  3epochs per condition, effective batch8. Physical batches of8 preserve equal
  per-image answer loss, including unequal answer lengths. Same base and initial
  adapter each time. Raw outputs record the batched execution version.
- Fixed controls: whole image; grid crops; random crops; predicted crops with
  uniform visual adaptation; predicted crops with spatially weighted adaptation.
- 19PlantSeg audit +119other source-validation images are evaluation only.
  This is development evidence, **not an untouched final test**.

Existing classifiers, prior results and the separate evidence audit remain intact.
No accuracy improvement or novelty priority is assumed.

## Run once on an authorized Linux GPU

Use the existing pinned snapshot and verified package. No automatic install or
download. From the staged package, with its `src` and project root on PYTHONPATH:

```sh
python -u -B -m experiments.leaf_evidence_guided run --execute \
  --manifest manifest.json --source-root assets/source --native-root assets/native \
  --snapshot /ABSOLUTE/PINNED/QWEN/SNAPSHOT --output /ABSOLUTE/FRESH/OUTPUT
```

Main wraps this in an independent process-group timeout using the current
approved resource window. An existing output is not resumed/overwritten. Read
the sibling `.preparation.json`, `progress.json` and full log; failures are kept,
never automatically retried. The current operator and exact identities are in
`outputs/research_notes/2026-10-13_leaflab_automatic_recognition.md`.

Completion produces all five checkpoints, raw predictions, timing/peak memory,
manifest and per-file inventory. The prespecified demo model is `region_lora`;
do not choose a winner post hoc and call it prespecified.

### Explicit continuation after a completed condition

If an engineering change is needed, keep the active package immutable and first
let the current condition finish both training and evaluation. Main must verify
and reap its exact owned worker before sealing a completed subset:

```sh
python -B -m experiments.leaf_evidence_guided seal-completed \
  --source /ABSOLUTE/OLD/RUN --condition whole_lora \
  --output /ABSOLUTE/FRESH/completed-handoff.json
```

Run the same command above with a **fresh output** and the additional arguments
`--completed-from /ABSOLUTE/OLD/RUN --completed-receipt /ABSOLUTE/FRESH/completed-handoff.json`.
This verifies exact configuration, manifest, full training/evaluation counts,
checkpoint identity and byte pins. It copies the completed condition unchanged,
reuses its frozen scorer, and trains only missing conditions with fresh seed-17
adapters. There is no partial-epoch/optimizer resume, repeated scorer fit or hidden
retry. Old failures and partial conditions remain in the old run. Per-condition
execution versions disclose different engineering implementations; timing is not
a like-for-like benchmark across those versions. A real full bundle still requires
all five complete conditions. The next native execution is a separate explicit
Main release under its resource guard, not a side effect of sealing.

## Use the trained demo

Only a fully validated real bundle is accepted:

```sh
python -B -m experiments.leaf_evidence_guided serve \
  --bundle /ABSOLUTE/COMPLETED/OUTPUT --snapshot /ABSOLUTE/PINNED/QWEN/SNAPSHOT \
  --workspace /ABSOLUTE/DEMO/WORKSPACE --legacy-root /ABSOLUTE/PROJECT --port 8765
```

Use a private SSH tunnel to port8765 and open its localhost page. The app starts
directly; its browser cookie is automatic and not a user account. Inference stays
on the GPU. The normal Mac preview will honestly remain unavailable until a
trained remote backend is connected; it never fabricates a prediction.

Before stopping paid compute, archive new results/source/logs, copy to the approved
Mac storage destination, and verify every file's size/hash/count. Keep old failure
records. Notify custody, then Stop exact compute and verify provider state. A
stopped provider disk is not a permanent backup.
