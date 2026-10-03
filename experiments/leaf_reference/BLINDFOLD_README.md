# Blindfolded tomato-leaf examiner

A small classifier that predicts hidden image patches under three disease hypotheses, then compares them with the real pixels. This is an experimental method, not a verified diagnosis tool. It supports early blight, late blight and leaf mold only; it has no healthy/unknown-disease or treatment capability.

No drawing is needed. The existing human leaf/non-leaf decisions and dataset labels are reused. The current automatic classifier remains a separate baseline; its code and results are not replaced.

## How the decision works

The oriented RGB photograph is resized to 224×224 and divided into sixteen 56×56 tiles. Each tile's central 28×28 square is replaced with RGB 0.5 before the encoder sees it. A shared MobileNetV3-Small encoder and small class-conditioned decoder predict a 16×16 version of the missing square for each disease. The real square is used only to score those predictions.

For each class, average the absolute RGB error over the sixteen squares. The smallest computed class error wins; exact error ties take the first label in the fixed label order. Validation, prediction and reporting use that same saved error vector. Recomputed means are checked within numerical tolerance; rounded normalized-score ties cannot change the error-based decision. There is no separate prediction head that can override this rule. Normalized scores use `softmax(-error / 0.05)` and are not calibrated disease probabilities. All patches count equally, including background patches. The method does not establish that an error map identifies biological symptoms.

| Condition | Training objective | Prediction |
|---|---|---|
| `whole_ce` | Ordinary whole-image cross-entropy | One whole-image classification |
| `tile_ce` | Cross-entropy on averaged unmasked tile logits | Sixteen-tile classification |
| `blindfold_reconstruction` | Correct-disease reconstruction error | Lowest reconstruction error |
| `blindfold_discriminative` | Cross-entropy on negative reconstruction errors | Lowest reconstruction error |
| `blindfold_combined` | Reconstruction + 0.1 × discriminative loss | Lowest reconstruction error |

The tile classifier is the main matched control. Report actual parameter count and runtime because the decoder and classification head differ. The discriminative-only control checks whether reconstruction provides anything beyond a differently shaped classifier. Wrong-class predictions are not guaranteed to depict realistic alternative diseases.

The first source screen uses seed 20260921, 10 epochs, batches of 16 original photographs, AdamW learning rate 0.001 and weight decay 0.0001, FP32 and two CPU threads. Only a common deterministic horizontal flip augments training; the first best validation macro-F1 selects the checkpoint. The initial queue is five fits, five validation streams and five reports, not a tuning sweep.

## Data and interpretation

Existing admitted source metadata contains 580 training and 138 validation photographs from PlantVillage/PlantSeg. Source validation is development evidence, not an independent final test. The 39 PlantSeg source-test, 842 PlantCity and 59 Imtiaz photographs are not executed by this queue. Existing external results have already been examined; future cross-dataset comparisons remain exploratory.

The diagnostic cyclically swaps visible masked neighbourhoods within each photograph while leaving its hidden targets fixed. It reports whether errors and decisions change. The source-screen flag requires mean absolute class-error change >=0.001 and label changes >=5%; this is a declared engineering threshold, not a statistical or biological guarantee. It does not choose checkpoints. Accuracy gains, reconstruction quality, and context dependence are separate questions.

Targets: fewer than 3 million model parameters and warm laptop CPU p95 under 2 seconds. These are not measured trained-model results. Stop and reconsider if the method loses to the matched tile control, reconstruction adds no benefit, or CPU cost is unsuitable. Background predictability, blurry average reconstructions and small training support may make this experiment fail.

## Prepare the existing assets

The transfer kit contains source/configuration and small source/validation metadata, not photographs, base weights, tests, logs, UI or a virtual environment. Reuse the existing canonical image store and the existing 10.3 MB MobileNet file. Its SHA256 is `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f`. Code never downloads weights automatically.

From the unpacked kit root on the already-approved machine, bind paths without editing original manifests:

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

Use the real image-store path if different, preserving labels, splits and identities. Place the existing initializer at `models/mobilenet_v3_small-047dcff4.pth`. The `automatic_data` name refers only to the reused no-drawing input admission, not to the previous method's training queue.

## Plan, launch and retain results

Use the existing prepared Python 3.11 environment. `requirements.txt` records locally exercised versions, not a claim that CUDA has already passed. Paths are relative to the configuration file. First run the read-only plan:

```sh
python -m experiments.leaf_reference.blindfold_queue \
  --config experiments/leaf_reference/blindfold_gpu_config.json
```

Expected before paid-run reconciliation: five training/prediction/evaluation jobs, `ready_to_launch: false`, exit 2, no results created. `local_inputs_ready` only describes input admission. Do not invent hourly rates or remaining credit. The USD 300 project ceiling includes historical spending and storage, transfers and future APIs; it is not a fresh budget for this experiment.

Only after notifying the user, confirming the existing instance/current budget/runtime paths and completing a short source-only CUDA smoke should the actual current rate, time limit, allowance, remaining project funds and `paid_run_approved` be filled in. Then:

```sh
python -m experiments.leaf_reference.blindfold_launch \
  --config experiments/leaf_reference/blindfold_gpu_config.json
```

The launcher detaches from SSH. Closing a terminal does not terminate training. One queue lock prevents competing fits, and resuming verifies recipe/input/checkpoint identities. Read `results/blindfold_leaf_source_screen/state/queue-state.json` and the returned log. A successful launch is not a completed experiment.

Completed results export to `blindfold_leaf_results.tar.gz` with a receipt: selected checkpoints, histories, predictions, evaluation and producer source/config/environment records. Rolling optimizer states, datasets, pretrained weights and environments are excluded. Preserve the existing run if any identity mismatch occurs; do not delete it to force a resume. Download and verify before cleanup. **Completing or timing out the program does not stop provider billing.**

## Research ownership and limits

This project-specific design builds on [Context Encoders](https://arxiv.org/abs/1604.07379), [generative classification](https://arxiv.org/abs/2303.16203) and existing [plant inpainting work](https://openaccess.thecvf.com/content/WACV2023/html/Bhugra_AnoLeaf_Unsupervised_Leaf_Disease_Segmentation_via_Structurally_Robust_Generative_Inpainting_WACV_2023_paper.html). It does not claim to invent those ingredients. Local generated-image tests establish software behavior only; disease accuracy, cross-dataset benefit and publication-level novelty require separate evidence.
