# Trainable DINO source screen

Separate core-model preparation; not part of the demo and not an accuracy result.

Local preparation accepted on 25 September 2026: 130 focused tests pass and the
single independent review has no outstanding findings. One generated-image CPU
backward check also passed on the admitted encoder, without an optimizer update.
This does not establish CUDA fit/throughput or improved disease accuracy.

The fixed design compares **B**, ordinary adaptation, with **R**, the same
adaptation plus established L2-SP starting-point regularization. It trains the
last four blocks and final norm of the existing DINOv2-S/14, retaining a plain
linear classifier. The original author loader, preprocessing and admitted asset
are reused, not copied or modified. There is no new architecture download.

## Scope

- Six fixed terminal fits: B/R × the original three source group folds.
- Original 580 training images, 452 groups and ordered three disease labels.
- No 138-image exposed-validation selection, 940-image comparison inference,
  final fits, parameter search, extra seeds or automatic model replacement.
- All outcome states are preliminary development evidence. The source folds
  have already informed earlier designs; bootstrap intervals do not undo that.
- This is known regularization, **not an invented algorithm**. Whether it helps
  this particular model/data remains unmeasured.

## Code map

| File | Responsibility |
|---|---|
| `protocol.py` | Fixed recipe, exact source/fold/record identities, valid/invalid row checks |
| `admission.py` | Authenticate seven retained source metadata members without pixels/models |
| `model.py` | Differentiable suffix, ordinary pooling/head, original-weight anchor |
| `train.py` | Fold-contained pixel training, terminal checkpoint and strict reload |
| `evaluate.py` | Group/cell E, accuracy/F1, cell harms and paired conditional bootstrap |
| `campaign.py`, `runner.py` | Explicitly authorized finite fresh-only queue and deadline |
| `export.py` | Selected results and reproduction records, no redundant base assets |

Local validation command (from the project root):

```sh
PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python -m pytest tests/leaf_adaptation -q -p no:cacheprovider
```

Tests use generated networks/images for optimization; they are not real disease
fits. Metadata admission tests can read the already retained seven small source
records. No model/data download is needed. No actual execution authorization or
scientific results are supplied by this package's existence.

## Before a real run

The Main Supervisor must resolve source-only CUDA backward feasibility, actual
memory/runtime bounds, explicit execution authority and a cumulative spending
envelope; no provider lifecycle actions are embedded here. Existing admitted
weights/images remain read-only. Never edit the scientific recipe to fit a
partially observed outcome. Resource failure means stop and retain incomplete
records, not silent fallback or automatic relaunch.

Store one necessary full adapted state per fold, no optimizer/cache/base-model
copies. The six-state size is estimated around 0.53 GB, not a measured export.
Trained CPU latency and memory must be measured before deployment selection.

Controlling records:
`docs/superpowers/specs/2026-09-25-trainable-dino-core-design.md`,
`docs/superpowers/plans/2026-09-25-trainable-dino-core.md`,
`outputs/research_notes/2026-09-25_trainable_dino_implementation.md`.

Attribution: [L2-SP, Li et al.](https://proceedings.mlr.press/v80/li18a.html) and
[DINOv2, Oquab et al.](https://arxiv.org/abs/2304.07193). Their findings are not
evidence of better tomato accuracy here. Existing negative results and current
model remain preserved.
