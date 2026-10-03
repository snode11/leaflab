# Cross-source leaf representation study

This is a source-development training kit, not an improved trained model.
It contains code and the admitted source manifest, not image/model copies.

## Four matched conditions

| Arm | Encoder | Training objective |
|---|---|---|
| frozen | Fixed ImageNet features | Whole-image + crop-bag classification |
| finetune | Train feature blocks 8 onward | Same classification |
| supcon | Same late blocks | Classification + supervised contrastive bag loss |
| cross_source | Same late blocks | Classification + cross-dataset positives / same-dataset disease rivals |

Every arm predicts by equally averaging whole-image and crop-bag probabilities.
No gate, crop disease labels, test-set training or background/lesion annotation.
Contrastive learning and attention-based bag classification are prior methods;
the cross-source comparison rule is the hypothesis under test, not proven novelty.

Use the existing 580 source-training / 138 exposed-validation leaf records, unchanged.
Each arm has three group-held development fits and one final full-training fit:
16 fits total. This is not nested cross-validation and its folds are not independent
replications. The old frozen-head scores use a different recipe and cannot replace
the newly fitted frozen control. None of the 940 nonsource images is queued here.

## Inputs and environment

- Python 3.11 with matching PyTorch/torchvision builds, Pillow and numpy already
  installed. The preparation environment is recorded beside the kit. A future
  CUDA environment still needs its own source-only smoke and timing/memory check.
- Existing original-pixel image directory containing the paths in `inputs/source.json`.
- Existing `mobilenet_v3_small-047dcff4.pth`, SHA256:
  `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f`.
- At least 15 GiB free disk headroom plus 250 MiB output allowance. Do not copy VLM
  bases, old virtualenvs or image duplicates into this code kit.

From the extracted kit directory, set paths to your existing files:

```bash
LEAF_PY=/absolute/path/to/python
LEAF_IMAGES=/absolute/path/to/prepared_image_pair_v2
LEAF_ENCODER=/absolute/path/to/mobilenet_v3_small-047dcff4.pth
```

Read-only preflight (hash/decode/admission checks, no model or output):

```bash
"$LEAF_PY" -m experiments.leaf_reference.cross_source_run check \
  --source-manifest inputs/source.json --image-root "$LEAF_IMAGES" \
  --encoder-weights "$LEAF_ENCODER"
```

Bounded CPU engineering smoke: one deterministically selected source-training
photo, forward/backward for every arm, no retained weights or accuracy estimate:

```bash
"$LEAF_PY" -m experiments.leaf_reference.cross_source_run smoke \
  --source-manifest inputs/source.json --image-root "$LEAF_IMAGES" \
  --encoder-weights "$LEAF_ENCODER" --max-seconds 120
```

No GPU rental/start is authorized by this kit. After a later explicit decision
the same smoke command accepts `--device cuda` and records measured per-arm
setup/forward/backward time and peak allocated memory. It fails if CUDA is unavailable; it
never silently falls back to CPU. This one-image smoke does not measure a full
12-image training batch or predict whole-study duration. After CUDA smoke and
the required full-batch resource check, the fixed study command is:

```bash
"$LEAF_PY" -m experiments.leaf_reference.cross_source_run run \
  --source-manifest inputs/source.json --image-root "$LEAF_IMAGES" \
  --encoder-weights "$LEAF_ENCODER" --device cuda \
  --output /absolute/fresh/path/cross_source_study --max-seconds 21600
```

The six-hour value is a ceiling, not a runtime estimate. Each job has at most
one hour, bounded further by the cumulative deadline. Jobs advance immediately.
The command is foreground: for a future remote run use a detached terminal/session
and verify its process before closing SSH. No automatic provider STOP is included.

## Outputs and interpretation

Each fit retains final encoder/head weights, all held predictions, small history
and provenance receipt. No rolling optimizer archives. `queue-state.json` records
progress; `completion.json` exists only after all 16 jobs and evaluation succeed.
Failures preserve partial results; this version refuses to overwrite or silently
resume a different recipe. Resolve a failure before attempting further work.

`evaluation/report.json` separates group-held training development from exposed
validation and reports every arm, per-dataset/class results and repairs/harms.
Do not pool these populations, claim external superiority, or select a recipe
from repeatedly inspected external scores. CPU inference uses ten encoder views;
it is not a one-view latency claim. Raw scores are not calibrated confidence.
Only three known tomato-leaf diseases are in scope: no healthy, nonleaf, unknown
disease rejection or farmer-ready diagnosis is provided.

Next milestone is measured source development and a fixed-method matched external
comparison, not automatic deployment or claiming the method beats Qwen.
