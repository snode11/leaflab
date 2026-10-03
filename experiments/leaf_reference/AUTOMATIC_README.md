# Automatic tomato-leaf source screen

This workflow takes a photograph, not drawn boxes. Existing leaf/non-leaf review and dataset labels are used. It does not need two annotators, disease-region masks, a healthy-reference selection, or the old reference pilot. The old manual workflow is retained separately and is not described as completed.

## What is tested

The same small MobileNetV3-Small classifier is trained three ways:

| Condition | Training | Deployment |
|---|---|---|
| whole_ce | Whole photograph, cross-entropy | One photograph/pass |
| two_view_ce | Whole photograph and a crop covering 80% of each side, mean cross-entropy | One photograph/pass |
| two_view_js | Same two views plus a 0.1 × JS prediction-agreement penalty | One photograph/pass |

The paired arms share architecture, initialization, view generation and batch handling. The ordinary arm uses less training computation. A crop may exclude symptoms; image labels are not certified crop labels. Consistency/cropping are established ideas, not claimed inventions. The question is whether this particular controlled small-model recipe helps transfer across independently collected sources. Improvement is not guaranteed.

The fixed source screen uses 10 epochs, seed 20260921, batches of 16 original images (32 view tensors for paired arms), 224 × 224 pixels and FP32. AdamW uses learning rate 0.001 and weight decay 0.0001. Source validation macro-F1 chooses each checkpoint, taking the earliest epoch on a tie. No external data select weights or view rules. Negative outcomes remain results; do not expand a search merely to obtain a positive result.

## Inputs

- Original 1,734-image inventory and complete human organ decisions: exclude 76, retain 1,658.
- Source manifest: 580 training and 138 validation images from PlantVillage/PlantSeg.
- The 940 remaining images are separate PlantSeg source-test (39), PlantCity (842) and Imtiaz (59) populations, not one interchangeable test set. They are not executed by this source-screen queue. Existing external results have been seen, so later claims remain exploratory.
- Existing official local MobileNet initializer: 10,306,551 bytes, SHA256 `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f`. Reuse it; no download is performed by the code.

Prepare metadata using `automatic_data`; images remain in the canonical store. A changed image root for a remote machine must be explicitly rebound and validated, not silently patched inside a completed run. Preserve the original data/splits/decision records. File/path safety is not disease-label verification.

The package includes the original prepared metadata, not another copy of the photographs. On the rental machine, first confirm that the existing image store is present. From the unpacked kit root, bind the two source-screen manifests to that store without changing the packaged originals:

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

These commands preserve record identities, splits and labels, and retain the original manifest digest. They check destination paths; training also verifies image bytes and decoding. Do not relocate or execute the held-out panel for this source screen. Put the existing verified initializer at `models/mobilenet_v3_small-047dcff4.pth`; do not substitute another weight file.

## Check and run

Run from the unpacked source kit root using the prepared Python 3.11 environment. Dependencies are recorded in `requirements.txt`; Mac checks alone do not prove CUDA compatibility. Paths in the config are relative to the config file, not the shell directory.

```sh
python -m experiments.leaf_reference.automatic_queue --config experiments/leaf_reference/automatic_gpu_config.json
```

Planning writes no results. `local_inputs_ready` concerns inputs, not model efficacy or CUDA verification. `ready_to_launch` additionally requires the actual current hourly rate, time limit, compute allowance, remaining total project budget and paid-run approval. The USD 300 ceiling includes previous spending and future API/storage/export costs; it is not a fresh GPU allowance. Leave unknown values null. A source-only CUDA smoke must cover both views before the paid batch; do not use test images for debugging or tuning.

After runtime paths, budget and the smoke are resolved:

```sh
python -m experiments.leaf_reference.automatic_launch --config experiments/leaf_reference/automatic_gpu_config.json
```

This launches 3 fits, 3 source-validation prediction streams and 3 reports sequentially, detached from SSH. A lock prevents competing queues; completed outputs and input/recipe identities are checked on resume. Training retains selected weights and one rolling state, not every epoch. Closing the terminal does not stop training. Timeout or job completion does not stop provider billing; cloud stop and backup remain separate operations.

Check `results/automatic_leaf_source_screen/state/queue-state.json` and the launch log. An exit-zero launch is not a completed experiment. Successful queue completion produces `automatic_leaf_results.tar.gz` plus a receipt with selected weights, histories, predictions, evaluation, producer source/config/environment and queue records. The results export excludes rolling optimizer state, images, base weights and virtual environments. Download and verify before any destructive cleanup.

## Scope and evidence

No web UI, hosted API, Qwen/Gemma adaptation, 15-fit grid or external confirmatory claim is included in this initial queue. Later automatic comparators must use the same admitted leaf IDs and labels; old mixed-organ predictions are not new results. The deployment target is a CPU laptop; trained accuracy and actual trained runtime remain unmeasured until experiments finish. The three supported disease classes do not provide an unknown/healthy-disease safety guarantee or treatment advice.

Development tests use generated fixtures and belong outside the submission kit. `automatic_export source` creates a small source archive with the required modules, config and instructions, plus prepared metadata when requested. Shared legacy utility modules are included as dependencies, not as a request for manual annotation. No images, large pretrained models, tests, UI or virtual environments are bundled.
