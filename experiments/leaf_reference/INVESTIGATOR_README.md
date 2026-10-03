# Leaf Investigator

A small tomato-leaf classifier that chooses where to look next. The interactive demo uses the same inference routine as the source-validation experiments.

## What it does

1. Read a whole-image preview.
2. Score 36 possible pairs of overlapping regions, using only the preview and current evidence.
3. Acquire the chosen pair from the original photograph. Reuse regions already encoded.
4. Update all three disease scores. Repeat for at most three pairs.

The model has **1,014,116 parameters**. A shared MobileNetV3-Small encoder feeds a recurrent evidence state and an action-value head. No large language model or API is needed at inference.

The proposed contribution is learning useful paired inspections, not claiming that active zoom or counterfactual explanations are new. Whether our pairing policy helps is an experimental question.

## Training

The admitted leaf-only source cohort stays unchanged: 580 training images and 138 validation images from PlantVillage and PlantSeg. The three labels are early blight, late blight and leaf mold.

- Classifier stage: random pair trajectories; supervise the overview and accumulated decisions with the image label. Do not label individual crops as diseased or healthy.
- Selector stage: freeze the classifier and predict the reduction in correct-label cross entropy, minus a fixed 0.02 pair cost. Training may inspect candidate outcomes to create targets; inference cannot.
- Select checkpoints on source validation. Report this repeated selection exposure. The separate 940-image evaluation panel is not used by these development commands.

Compare learned selection with random pairs, fixed order and preview contrast on the **same checkpoint**, with three pairs each. Report accuracy, macro-F1, rescued/harmed cases, unique crops and time. Equal pair budgets do not guarantee equal compute. Adaptive stopping and manual branches remain separate.

## Open the demo on this Mac

Use the existing environment; no installation or download is required:

```bash
cd /Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification
INVESTIGATOR_PY=/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python
INVESTIGATOR_OUT=/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/leaf_reference/investigator_20260923
"$INVESTIGATOR_PY" -m experiments.leaf_reference.investigator_app \
  --checkpoint "$INVESTIGATOR_OUT/source_engineering/fit/selected.pt" \
  --source-manifest /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/leaf_reference/automatic_20260922/prepared/source.json
```

Open `http://127.0.0.1:8767`. This checkpoint completed **one classifier epoch and one selector epoch on real source leaves**. The interface displays that limited training budget; it is not a validated field model. With no `--checkpoint`, the interface remains usable but predictions are disabled.

For the generated-image engineering checkpoint, use `$INVESTIGATOR_OUT/generated_check/fit/selected.pt` and omit `--source-manifest`; its scores test software execution, not disease accuracy. An incomplete checkpoint is refused. Closing the serving terminal stops the local demo; restart with the same command.

The demo supports photo upload, trace replay, manual pair selection, return to the automatic run and four-policy comparison. Photos stay in memory on this laptop. Region rectangles are acquisition windows, **not lesion segmentation**. Step buttons replay recorded computation, not new camera observations.

## Commands

The short real-source check uses one epoch per stage and a 15-minute CPU deadline. It is not the planned longer efficacy pilot. Outputs must be fresh; automatic resume is unsupported.

```bash
"$INVESTIGATOR_PY" -m experiments.leaf_reference.investigator_cli fit \
  /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/leaf_reference/automatic_20260922/prepared/source.json \
  "$INVESTIGATOR_OUT/source_engineering/fit" \
  --encoder /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/ubuntu_assets/fyp_model_store/mobilenet_v3_small-047dcff4.pth \
  --epochs 1 --policy-epochs 1 --minutes 15
```

Produce a source-validation stream for one policy and its descriptive metrics:

```bash
INVESTIGATOR_VAL=/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/leaf_reference/automatic_20260922/prepared/validation.json
"$INVESTIGATOR_PY" -m experiments.leaf_reference.investigator_cli predict \
  "$INVESTIGATOR_VAL" "$INVESTIGATOR_OUT/source_engineering/fit/selected.pt" \
  "$INVESTIGATOR_OUT/source_engineering/learned" --policy learned
"$INVESTIGATOR_PY" -m experiments.leaf_reference.investigator_cli evaluate \
  "$INVESTIGATOR_VAL" "$INVESTIGATOR_OUT/source_engineering/learned/predictions.jsonl" \
  "$INVESTIGATOR_OUT/source_engineering/learned/metrics.json"
```

Repeat in distinct output directories for `random`, `fixed` and `preview_contrast`. `--adaptive` is optional exploratory early stopping, not a replacement for the fixed-budget comparison. Add `--synthetic` only for generated fixtures.

`python -m experiments.leaf_reference.investigator_check NEW_DIRECTORY` runs the generated end-to-end check. Focused tests live under `tests/leaf_reference/test_investigator*.py`.

## Evidence and limits

The completed short check used one classifier epoch plus one selector epoch. On the **138 source-validation images**, all four streams completed without errors:

| Inspection policy | Accuracy | Macro-F1 |
|---|---:|---:|
| Initial whole-image view | 74.64% | 62.91% |
| Learned pairs | 78.26% | 67.87% |
| Random pairs | 78.26% | 63.33% |
| Fixed order | 79.71% | 65.15% |
| Preview contrast | 78.99% | 61.81% |

Learned pairs rescued six initially wrong predictions and harmed one correct prediction. They had the highest macro-F1 here, **not the highest accuracy**. The checkpoint was selected using source validation; this is a short development result, not independent evidence of generalization or superiority to Qwen. Full per-source metrics, prediction traces and bindings are in `outputs/leaf_reference/investigator_20260923/source_engineering/` in the main project. The selected model is about 4 MiB; all new retained check artifacts total about 25 MiB.

- A/B/C implementation handoffs and the accepted combined review are retained in the main project's `outputs/research_notes/2026-09-23_investigator_*.md` files.
- Source manifests, checkpoint metadata, image hashes and prediction bindings preserve model/data/recipe identity. Errors and inconclusive predictions remain in accuracy denominators.
- Existing relative-pilot negative results are unchanged. This model has not yet established superiority over its controls, Qwen or external APIs.
- Scores are uncalibrated. The 0.15 ambiguity gap is a heuristic; it does not detect healthy, fruit, unknown or out-of-distribution images. Use tomato-leaf photographs only; the interface is not an automatic organ filter.
- Source development is small and imbalanced. Three classes, a fixed candidate grid, single-seed engineering checks and validation exposure limit conclusions. Real field performance still needs evaluation.
- Keep attribution to MobileNetV3 and dataset authors. Originality lies in our proposed combination and measured study, not an unsupported world-first claim. See the project plan for related work.

Implementation remains in the isolated preparation checkout; no merge, publication, GPU restart or paid API was performed. Rubric relevance: model implementation, controlled experiments, local demo and reproducibility. Main integrates; Members A/B/C own fitting, model and metrics respectively. Self-review and verification evidence are in the implementation checkpoint.
