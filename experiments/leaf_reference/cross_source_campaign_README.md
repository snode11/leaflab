# One-rental cross-source leaf study

This package prepares one continuous bounded study, not a proven more accurate model.
Do not rent merely to install dependencies or finish code. Keep the same running instance
through profiling, training, inference, export and verified download. Stopping releases
the GPU; this package does not assume the same GPU can be resumed later.

## Fixed scientific workload

| Stage | Work |
|---|---|
| Source-only hardware profile | Full12-image batches, all four objectives; discard profile models |
| Development | Four methods × three fixed group-held folds =12 fits |
| Repeated final training | Four methods × three seeds =12 fits |
| CPU-use check | Four primary-seed models; full image decode and ten-view inference |
| Matched comparison | All12 final models predict the same940 leaf photographs |
| Evaluation/export | Dataset-separated results, repeated-seed summaries, selected-only archive |

The four methods are frozen ImageNet features, ordinary late-block fine-tuning,
supervised contrastive learning, and cross-dataset positive/same-dataset rival learning.
All use MobileNetV3-Small, one whole image plus nine crops, image/bag labels only,
fixed BatchNorm statistics and the same equal-probability fusion. No seed voting,
confidence gate, test-selected checkpoint, hyperparameter search or new method arm.
The auxiliary projection is used during training, not for predicting disease.

Use the original580 training and138 exposed source-validation images. Development
folds use seed20260926. Final training seeds are20260926,20260927,20260928.
There are24 fits, not48: only final full-training fits are repeated across seeds.
The fixed training recipe is20epochs, batch12,224pixels, FP32, AdamW,
heads/projection lr0.001, late encoder lr0.0001, weight decay0.0001,
contrastive coefficient0.1 and temperature0.1. Do not change this recipe during the run.

The940 comparison images are39 PlantSeg same-dataset test,842 PlantCity external,
and59 Imtiaz external. These are reused exploratory benchmarks, not untouched
confirmation. Do not pool their scores into an external headline. Across-seed SD
describes training variation, not independence of datasets or disease cases.
Previously verified leaf-only Qwen4B/8B records may be compared only after exact
cohort/label/organ/provenance matching; no large-model training is needed here.

## What to stage before launching

- This code-only archive and receipt; verify them after transfer.
- Existing original source and heldout authorities bundled under `inputs/`.
- Existing admitted images under one mapped image root. No duplicate image tree.
- Existing `mobilenet_v3_small-047dcff4.pth` initializer, SHA256
  `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f`.
- Python3.11 with compatible PyTorch/torchvision, Pillow and NumPy; use a CUDA-enabled
  PyTorch build on the eventual GPU. Actual environment and CUDA availability must
  pass the source-only profile; local generated tests do not prove GPU readiness.
- Explicit rental start/rate, observed cumulative expenditure and time, bounded
  allowance, project ceilingUSD300, reserveUSD120 and prior/setup encumbranceUSD20.
  Unknown spending is not zero. No provider credit lookup or purchase is automated.

Do not stage Qwen/Gemma base weights, optimizer archives, old virtual environments,
caches or unrelated datasets. Keep15GiB free headroom plus campaign outputs.
The selected-only result export has a500MiB upper bound; the original images and
model initializer are referenced, not included. No provider token belongs in a file
or command argument here.

## Execution and recovery

The `cross_source_campaign` module provides the fixed queue; the
`cross_source_campaign_launch` module launches it detached from SSH. One configuration
file holds the absolute `source_manifest`, `heldout_manifest`, `encoder_weights`,
`image_root` and fresh `output_dir`, plus `device: cuda`, `synthetic: false`,
`epochs: 20`, `image_size: 224`, `max_seconds: 21600`, an optional admitted reference
manifest path, and the real rental record. The operator fills actual paths and billing
observations after selecting an instance; do not use invented zero spending.

Rental monetary fields are decimal strings: `rate_usd_per_hour`,
`observed_cumulative_usd`, `allowance_usd`, `reserve_usd` (120),
`prior_setup_usd` (20), and `cumulative_ceiling_usd` (300). `started_at_utc`
and `observed_at_utc` are UTC ISO timestamps. A configuration is bound on first run.

Once `LEAF_PY` names that environment's Python and `LEAF_CONFIG` names the validated
absolute configuration file, inspect then launch once:

```bash
"$LEAF_PY" -m experiments.leaf_reference.cross_source_campaign check --config "$LEAF_CONFIG"
"$LEAF_PY" -m experiments.leaf_reference.cross_source_campaign_launch --config "$LEAF_CONFIG"
```

Keep the returned PID/session/log paths. Closing SSH does not stop the detached queue.
For an interrupted process, first establish that no old worker remains. Resume with
the identical configuration:

```bash
"$LEAF_PY" -m experiments.leaf_reference.cross_source_campaign_launch --config "$LEAF_CONFIG" --resume
```

Only after diagnosing an incomplete attempt and confirming the old writer exited,
the one permitted retry is explicit (`--resume --retry-failed`); it preserves the old
attempt. A completed but corrupted artifact is an integrity failure, not a retry case.
Never pass that flag merely because progress is slow.

The campaign records its input/code identity,
original start and absolute deadline before work. The6-hour bound is a ceiling,
not a duration prediction. Setup, idle time and retries count; resume does not reset it.

Completed jobs are authenticated and skipped on explicit resume. An incomplete
attempt is preserved, not overwritten; any permitted retry is bounded and recorded.
Changed recipes, input identities or producer code are rejected. Never run a second
writer, delete a lock file, or restart blindly after uncertain SSH output. Detached
process state and queue receipts, not an open terminal, determine whether work runs.

The queue advances immediately between accepted phases. It does not wait for a
scheduled monitor or request routine approval. A genuine failure stops the queue
and preserves artifacts; continuous execution is not a promise that broken work
will be retried indefinitely. The package does not start/stop a provider instance.

## Finish and download once

Successful execution produces a selected-only `.tar.gz` plus `.tar.gz.json` receipt
and separate completion record. Keep all24 selected checkpoints, including controls,
all predictions/metrics, exact producer code/environment and both cohort authorities.
There is no model-promotion decision based on external results. Primary seed20260926
is predefined for a CPU demo; models may still be inaccurate on unfamiliar leaves.

Before transfer, read the actual archive size and check laptop headroom:

```bash
python -m experiments.leaf_reference.cross_source_campaign_export space \
  --destination /absolute/laptop/backup/directory --incoming-bytes ACTUAL_ARCHIVE_BYTES
```

Copy the single archive, its receipt and completion record using resumable transfer
to a fresh laptop destination. Do not make a second full extraction. Then verify:

```bash
python -m experiments.leaf_reference.cross_source_campaign_export verify \
  --archive /absolute/laptop/backup/directory/campaign.tar.gz
```

Only after verification, complete required provenance retention, and confirmation
that no workload or transfer remains should the authorized operator stop the rental.
Verify provider stopped state; SSH loss alone does not prove billing stopped.
Never destroy the sole copy. Storage charges can remain after compute stops.
No future launch or paid action is authorized by possessing this package.

## CPU use and claim limits

The selected checkpoint contains encoder and heads, so prediction does not require
the original ImageNet weights or a large VLM. The runtime CLI accepts a checkpoint
and image and returns three class scores; measure actual laptop timing separately
from rented-host CPU timing. Ten views cost more than one-view inference.
This is a three-known-disease leaf classifier: no healthy/unknown/nonleaf detector,
causal lesion localization, calibrated confidence or farmer-ready advice is claimed.
Contrastive learning and attention-based bag classification are established methods;
the cross-source rule is a hypothesis to compare, not an established invention.
