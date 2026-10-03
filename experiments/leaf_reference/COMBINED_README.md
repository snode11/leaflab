# Leaf-only source experiment

This package compares the five compact classifiers described in `BLINDFOLD_README.md`, optionally trains a single-pass student, and compares Qwen3-VL-4B before and after ordinary LoRA fine-tuning. It does not run hosted APIs or external datasets. No drawings or further disease labels are required.

## What runs

| Part | Work |
|---|---|
| Compact models | Five fits, five validation streams and five reports |
| Student eligibility | Compare the predeclared blindfold-combined model with ordinary whole-image CE on source validation |
| Conditional student | Only if teacher macro-F1 is strictly higher: one fit, one validation stream and a comparison report; otherwise a recorded skip |
| Qwen4B | One ordinary LoRA fit; pretrained and selected-adapter predictions on exactly the same validation photographs; two reports |

There are 23 sequential command jobs: six definite fits and at most one additional student fit; seven definite prediction streams and at most one additional student stream. No GPU jobs run concurrently. A student skip is a valid experimental outcome, not a broken run.

All learning uses 580 admitted leaf training photographs. Checkpoint selection and the student decision use 138 source-validation photographs. The 940 nonsource records are not included in this execution. Source validation is development evidence; repeatedly using it does not create an independent test. Previously examined external datasets cannot be presented as newly unseen confirmation.

## The student

The teacher is the fixed `blindfold_combined` arm, not whichever model happens to score best. The student uses the existing ordinary whole-image MobileNet architecture and training schedule. Its loss combines label cross-entropy with a fixed temperature-2 teacher-score KL term, equal weighted with squared-temperature scaling. Teacher targets are cached only for source-training images and their two fixed flip states; validation images never supply training targets.

The deployment model takes one whole-image pass. It needs no reconstruction decoder, teacher or Qwen at inference. It is intended to save computation, not necessarily parameters: the current whole-image architecture has about 1.52M parameters compared with about 1.10M for the sixteen-tile reconstruction model. Its decisions are its own logits; they are not certified by the teacher's explanation.

The source report checks whether student macro-F1 is at least the ordinary baseline and within one percentage point of its teacher. Deployment qualification also needs matched end-to-end CPU timing, which is not inferred from accuracy. Proposed CPU targets are at most 1.1 times the ordinary model's p95 and half the teacher's p95. No speed or accuracy improvement is promised. If the teacher or student fails its test, keep the simpler model rather than starting a tuning sweep.

Knowledge distillation is established prior work ([Hinton et al.](https://arxiv.org/abs/1503.02531)). This experiment tests the project's particular hidden-patch teacher and deployment tradeoff, not a new general distillation theorem. The optional progressive certificate is not implemented by this package.

## Assets and setup

Use the retained Python 3.11 environment where available. `combined_requirements.txt` records locally exercised dependencies, including the Qwen runtime, not a claim of verified GPU compatibility. The kit deliberately excludes models, photographs, environments, tests and logs. Reuse the already-retained assets:

- The admitted whole-image store and its source/validation metadata.
- MobileNetV3-Small initializer `mobilenet_v3_small-047dcff4.pth` (about 10.3 MB).
- Qwen3-VL-4B-Instruct snapshot `ebb281ec70b05090aa6165b016eac8ec08e71b17`, including its retained HuggingFace config receipt. No 8B substitution or automatic download.

From the unpacked kit root, rebase the small metadata files to the actual image-store location. The example path must exist on the target machine:

```sh
python -m experiments.leaf_reference.automatic_data relocate \
  --manifest prepared/source.json \
  --image-root /workspace/tomato_image_pair_20260917/data/prepared_image_pair_v2 \
  --output prepared/runtime/source.json
python -m experiments.leaf_reference.automatic_data relocate \
  --manifest prepared/validation.json \
  --image-root /workspace/tomato_image_pair_20260917/data/prepared_image_pair_v2 \
  --output prepared/runtime/validation.json
```

These commands preserve IDs, labels, splits and image hashes. Point the configuration at the existing weights/snapshot instead of making duplicate copies. Configuration paths resolve relative to the configuration file. Original prepared records remain unchanged.

## Plan and later launch

Read-only admission:

```sh
python -m experiments.leaf_reference.combined_queue \
  --config experiments/leaf_reference/combined_gpu_config.json
```

Before paid-run settings are reconciled, expect `ready_to_launch:false`, exit 2 and no results created. `local_inputs_ready` checks data, pinned config provenance and required model-file structure; it does not establish successful CUDA model loading or trained performance. The actual run hashes weight files into its producer record once, not on every monitoring check.

Do not rent/resume/upload or fill in invented rates/credit. First notify the user, reconcile the current GPU rate, bounded duration, remaining cumulative project funds and allocated GPU allowance, and perform a short source-only CUDA smoke on the intended machine. The total USD 300 ceiling includes previous spending, storage/transfers and future APIs. It is not a fresh USD 300 allowance. Only then set the paid fields and `paid_run_approved:true` in the machine-specific configuration.

On that already-approved machine:

```sh
python -m experiments.leaf_reference.combined_launch \
  --config experiments/leaf_reference/combined_gpu_config.json
```

The process detaches from SSH, so closing the terminal does not stop it. Read the returned log and `results/combined_leaf_source/state/queue-state.json`. The existing queue lock prevents competing fits; the cumulative deadline does not reset on resume. Identity changes refuse reuse instead of overwriting results. Completed jobs remain authenticated and are not rerun just for the same queue restart.

## Retain results

After successful completion, `combined_leaf_results.tar.gz` and its receipt retain selected compact models and Qwen adapter, histories, prediction/binding files, evaluation, student eligibility/skip records, small teacher-score cache if produced, and the exact producer source/config/input/environment records. No rolling optimizer states, base models, photographs or environments are included. Keep the necessary originals separately; avoid redundant copies of large snapshots.

Download and verify results before any cleanup. Application completion or timeout does not stop rental billing. This launcher cannot stop, destroy or change a cloud instance. No trained model from this three-disease closed-set experiment is a validated diagnosis/treatment system, and healthy/unknown inputs are not supported classes.
