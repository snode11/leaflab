# Tomato leaf reference experiment

A small, local experiment: mark a concern area and a comparison area on the same leaf, then test whether relative appearance helps recognition across datasets.

**Priority: GPU preparation first; the interactive website is deferred.** The sample GPU configuration is deliberately blocked until actual data, protocol and remaining budget are ready. No instance restart is authorized by this file.

The comparison area is ordinary-looking tissue, not confirmed healthy tissue. The supported disease menu is early blight, late blight and leaf mold. This is not a field diagnosis or treatment tool.

## Headless workflow before renting a GPU

1. Prepare the existing images as small manifests. Image files are referenced, not copied.
2. Have two people independently mark the same 60 pilot photographs. They may use any suitable marking tool and supply the documented annotation JSON; a custom website is not required.
3. Check reference availability, agreement and local CPU runtime.
4. Only if that is useful, finish the larger annotation set and lock the training/evaluation protocol. Review remaining budget before restarting the instance.

Leaf/non-leaf filtering and region marking are separate inputs. A confirmed review of the complete image folder may supply eligibility through an exclusion list; preserve its exact filenames and confirmation rather than asking the reviewer to repeat that work. Generic non-leaf exclusions need not be guessed as fruit, stems or whole plants. Region boxes and reference availability still require genuine entries.

For a source-only screen, import full-inventory eligibility decisions together with region annotations for the retained **source train/validation** images. External/test region annotations can wait until that later evaluation stage. Do not use a trimmed pilot as the full training inventory. Pilot annotation files bind to the exact pilot; expanded source annotations bind to the original full inventory. The importer creates the correctly bound training derivatives.

Completing software tests is not proof that the method improves accuracy. Pilot markings and leaf-only decisions must be genuine human work, not generated placeholders.

The five controlled conditions are `raw_crop`, `gray_world`, `raw_pair`, `rgb_relative` and `log_relative`. These use concern selections and must not be presented as unassisted whole-image methods. A first source-only screen uses one seed; the later 15-fit three-seed study is conditional on feasibility, protocol and budget. Additional ResNet/Qwen/Gemma comparisons are downstream work, not silently included in this first screen.

Planning creates no outputs and does not load a model:

```sh
python -m experiments.leaf_reference.queue --config experiments/leaf_reference/gpu_config.json
```

Exit 2 lists unresolved inputs/approvals, rather than starting a job. The template's ten epochs, batch size and learning rate are proposed screen settings, not a locked scientific protocol. Set the image root and input paths for the machine where they will actually run. Keep original IDs, labels, split roles and image hashes.

The configured `pilot_manifest` must be the exact panel used to generate `readiness_report`. A passing report for an older panel is refused. Keep that pilot with the run's producer records.

Only after the data and budget checks pass, on an already-started CUDA instance:

```sh
python -m experiments.leaf_reference.launch --config experiments/leaf_reference/gpu_config.json
```

This starts a sequential detached process, not a rental. Closing SSH will not send it a terminal hangup. The queue has one output lock, skips verified completed jobs, retains failed-attempt logs, and keeps its original elapsed-time clock across resumption. Do not change its scientific configuration or code midway through a run.

**The timeout stops computation, not provider billing.** Count setup, storage, transfer, prior experiments and the API reserve when deciding the remaining GPU allowance. Stop the instance only after the required results have been safely backed up; this launcher does not perform provider lifecycle actions.

When the queue is complete, export selected checkpoints for every reported condition/seed, predictions and small producer records:

```sh
python -m experiments.leaf_reference.export results --run results/leaf_reference_source_screen --output leaf_reference_results.tar.gz
```

The export excludes rolling resume checkpoints, copied images, virtual environments and large base models. Keep the existing canonical image store; model/data identifiers alone are not an offline backup. Report generation and APIs need not keep a GPU rented.

## Local environment and deferred website

Use Python 3.11 with the dependencies in `requirements.txt`. The existing project environment can be reused; do not install another environment merely to duplicate it. Run commands from the checkout root, the directory containing `experiments`.

The UI is a retained draft, **not part of the headless package**. Browser integration and end-to-end verification are deferred. Use `ANNOTATION_INSTRUCTIONS.md` and its JSON contract with a suitable local marking tool. Two pseudonyms must represent two actual independent people, not two sessions by the same person.

Dependency pins were checked on the Mac CPU environment, not on a new Linux/CUDA runtime. Before a paid batch, the chosen rental image still needs a short source-only CUDA smoke. ImageNet encoder weights must be obtained separately and declared locally; the package includes no pretrained model. Relative RGB/log maps are not passed through the RGB controls' ImageNet channel normalization.

## Scientific boundaries

- Newly prepared inventories start with pending eligibility. A separately recorded complete human review establishes leaf-only eligibility; it does not establish reference availability.
- The pilot is selected before checking whether a reference exists. If organ filtering changes its eligible population, declare a new pilot version before region marking and preserve the original. Once region marking starts, do not replace difficult or unavailable cases.
- Existing PlantCity and Imtiaz results have already been examined. New follow-up on those sources is exploratory, not an untouched confirmatory test.
- PlantSeg disease masks do not prove that their complement is healthy leaf tissue.
- The pilot is a usability/selection screen, not enough training annotations for the full study.
- The compact model and all controls must be trained/evaluated on the new admitted cohort. Old predictions are not reused.

## Storage

Keep one original image store, small annotation/manifests, and selected weights for each reported condition and seed. During training keep only the selected checkpoint and one rolling resume checkpoint. Do not package environments, base VLM copies or every epoch. Nothing here deletes historical files.

Development tests remain in `tests/leaf_reference`; they are not required in a later student submission. The preparation contract records component ownership and the later experimental gates. The source package deliberately excludes the deferred app and browser assets.

---

## Package Documentation Index

The following specialist READMEs remain at their exact filenames because they are packaged or verified by `experiments/leaf_reference/*_export.py` and `tests/leaf_reference/`:

- `ANNOTATION_INSTRUCTIONS.md` — Independent human pilot concern/comparison region annotation rules
- `PREPARATION.md` — Local preparation contract
- `AUTOMATIC_README.md` — Automatic tomato-leaf source screen
- `BLINDFOLD_README.md` — Blindfolded tomato-leaf examiner
- `COMBINED_README.md` — Leaf-only source experiment
- `MATCHED_README.md` — Leaf-only matched continuation
- `cross_source_README.md` — Cross-source leaf representation study
- `cross_source_campaign_README.md` — One-rental cross-source leaf study
- `full_refinement_rental/README.md` — Sequential full leaf refinement rental
- `investigator_rental/README.md` — Leaf Investigator GPU run

The two standalone sub-method notes (`INVESTIGATOR_README.md` and `RELATIVE_README.md`) are merged below.

---

## Merged Note: `INVESTIGATOR_README.md`

## Leaf Investigator

A small tomato-leaf classifier that chooses where to look next. The interactive demo uses the same inference routine as the source-validation experiments.

### What it does

1. Read a whole-image preview.
2. Score 36 possible pairs of overlapping regions, using only the preview and current evidence.
3. Acquire the chosen pair from the original photograph. Reuse regions already encoded.
4. Update all three disease scores. Repeat for at most three pairs.

The model has **1,014,116 parameters**. A shared MobileNetV3-Small encoder feeds a recurrent evidence state and an action-value head. No large language model or API is needed at inference.

The proposed contribution is learning useful paired inspections, not claiming that active zoom or counterfactual explanations are new. Whether our pairing policy helps is an experimental question.

### Training

The admitted leaf-only source cohort stays unchanged: 580 training images and 138 validation images from PlantVillage and PlantSeg. The three labels are early blight, late blight and leaf mold.

- Classifier stage: random pair trajectories; supervise the overview and accumulated decisions with the image label. Do not label individual crops as diseased or healthy.
- Selector stage: freeze the classifier and predict the reduction in correct-label cross entropy, minus a fixed 0.02 pair cost. Training may inspect candidate outcomes to create targets; inference cannot.
- Select checkpoints on source validation. Report this repeated selection exposure. The separate 940-image evaluation panel is not used by these development commands.

Compare learned selection with random pairs, fixed order and preview contrast on the **same checkpoint**, with three pairs each. Report accuracy, macro-F1, rescued/harmed cases, unique crops and time. Equal pair budgets do not guarantee equal compute. Adaptive stopping and manual branches remain separate.

### Open the demo on this Mac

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

### Commands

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

### Evidence and limits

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

---

## Merged Note: `RELATIVE_README.md`

## Relative leaf model

A compact classifier that compares spatial image features with nearby context.
The learned reference is not a labelled healthy region or a disease annotation.
This implementation does not establish an accuracy improvement.

### Four matched conditions

| Condition | Local evidence |
|---|---|
| `attention` | Absolute spatial features with attention pooling |
| `uniform` | Differences from the unweighted mean of valid neighboring features |
| `shuffled` | Learned reference weights on a fixed rewired spatial graph |
| `learned` | Learned reference weights on the actual eight-neighbor graph |

All use one MobileNetV3-Small encoder, 448-pixel images, the same absolute-feature
branch, source/class/group-balanced cross-entropy, ten epochs and seed 20260923.
Only the local-reference operation changes. Optional reference parameters mean
parameter counts differ slightly; report measured counts.

### Run locally

Use the existing Python environment from the project root. First inspect the
source-only dry run:

```bash
python -m experiments.leaf_reference.relative_pilot --config /absolute/path/to/pilot.local.json
```

After source admission, code review and runtime/storage checks, add `--run` to
execute the fixed four-condition pilot. It accepts only CPU execution and the
580-training/138-validation leaf cohort. It never starts a rented machine,
downloads weights, reads an external-test manifest or runs an API.

The JSON configuration names the source manifest, exact validation derivative,
pinned local ImageNet initializer and a new output directory. The run uses a
single lock and a shared two-hour wall-clock ceiling. Calling it again validates
the existing state; completed work is reused without refitting. An interrupted
run does not receive a new time allowance. Do not edit a live recipe or reuse an
output directory for a different experiment.

### Outputs

- `fits/`: selected weights, history and one rolling resume checkpoint per mode.
- `predictions/`: full source-validation probabilities and identity bindings.
- `evaluation/`: pooled and per-source validation metrics.
- `decision.json`: whether learned references beat the ordinary and simpler controls.
- `producer.json`, `state.json`: exact recipe, code, input and execution records.

The decision is about development evidence only. It does not authorize external
testing or fresh Qwen8B training. A failed control comparison is retained as a
negative result. Do not report the source-validation score as test accuracy.

This design builds on established relational reasoning and attention pooling;
the particular reference operation and its evaluation are the project work,
not a claim to have invented attention or MobileNet.
