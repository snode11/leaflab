# Leaf Investigator — GPU run

Prepared for a single Linux NVIDIA GPU. Nothing starts merely by extracting the kit.

## What runs

1. Verify kit, reviewed leaf cohort, disk and GPU. Check both training stages on generated images, reload the selected model on CPU, then profile one disposable real training-image CUDA batch.
2. Train the compact Investigator: 10 classifier epochs, then 5 selector epochs.
3. Compare learned, random, fixed-order and preview-contrast selection on 138 source-validation images.
4. Run the same four policies on the unchanged 940-image external panel.
5. Evaluate every image and export the selected model and complete result records.

The model uses one shared MobileNetV3-Small, nine candidate regions and at most three paired inspections. Training uses 580 leaf images. Labels: early blight, late blight, leaf mold. Non-leaf exclusions and prior unsuccessful controls are retained as provenance.

One seed (20260924), batch 8, size 224, FP32, AdamW 0.001, weight decay 0.0001, acquisition cost 0.02. This is a fixed experiment, not a search for the best test score. No Qwen retraining or paid API is included. Earlier Qwen/Gemma/baseline results remain separate evidence.

## Tomorrow's setup

Use a Python 3.11 Linux GPU template with an NVIDIA driver compatible with CUDA 12.6. A single GPU is enough; CUDA memory/performance is checked on the actual machine before training. No promise of full VRAM occupancy or a fixed finishing time.

Upload the kit and its JSON receipt; compare its SHA256 before extraction. Extract into a fresh directory, then:

```bash
cd investigator_gpu_20260923
bash experiments/leaf_reference/investigator_rental/setup.sh
```

Setup installs the pinned PyTorch 2.11.0 / torchvision 0.26.0 CUDA 12.6 pair used by the previous L40S run, plus NumPy/Pillow. It does not download base VLMs or access Hugging Face. The small pinned encoder and necessary leaf images are already included.

## Start once, safely detached

Pass these three real values to the launcher: original rental-start Unix timestamp, current all-in hourly rental rate, and cumulative project spending/commitments before this rental. Prior/setup spending cannot be lower than USD20. Do not use the launch time as the rental start; setup and idle time count.

```text
bash experiments/leaf_reference/investigator_rental/launch.sh \
  --started-at <original-rental-start-unix> \
  --hourly-rate <actual-all-in-hourly-rate> \
  --spent-usd <cumulative-prior-project-spending>
```

The default maximum is six hours from the original rental start. `--max-hours` can shorten it. The guard retains USD120 for other project expenses and refuses a window exceeding the cumulative USD300 ceiling. It never buys credit, changes an instance or stops provider billing.

The launcher returns a PID and log path. It uses a separate session, so closing SSH does not interrupt it. The queue advances immediately between phases; no manual next command is needed.

```bash
cat state/queue-state.json
cat state/launch.json
tail -n 20 state/fit.log
nvidia-smi
df -h .
```

Policy logs are named `state/validation-learned.log`, `state/external-learned.log`, etc. Prediction JSONL files grow during inference. A quiet log or one low GPU-utilization sample is not a stall.

Completed jobs are skipped only after receipt/output verification. A partial or failed job is preserved and blocks automatic restart. Intra-fit resume is **not implemented**; do not delete partial outputs or repeatedly relaunch after an error. Keep the original rental clock when continuing completed phases.

## Bring back only the result bundle

After `state/completion.json` says complete, download:

```text
investigator_results.tar.gz
investigator_results.tar.gz.json
state/completion.json
```

The archive contains the selected CPU-loadable model, all eight prediction streams and metrics, summary, recipes, exact producer code, environment and cohort/organ-decision provenance. It excludes base models, images already retained in the kit, virtual environments, verbose logs, generated-smoke weights and rolling optimizer state. Check laptop free space first and retain at least 15 GiB headroom. Verify archive SHA256 and all member hashes against the JSON receipt; extraction is not needed for verification:

```bash
python3.11 -m experiments.leaf_reference.investigator_rental verify-results /path/to/investigator_results.tar.gz
```

Only stop the rental after the local backup is verified. Exiting the program does not stop GPU billing. Stopping preserves the disk; destroying it does not. This kit does not issue provider lifecycle actions.

## Interpretation

Source validation is used for checkpoint selection and is development evidence. The external panel has appeared in earlier project experiments; it is not a newly blind confirmation. Report external results by dataset/split, including errors, and retain controls even when learned selection loses. No claim of improved accuracy, biological lesion localization, healthy/unknown detection or expert diagnosis follows from software readiness.

The existing local demo remains unchanged. The new checkpoint can be loaded on CPU with `investigator_gpu_train.load_investigator_checkpoint`; the earlier demo loader intentionally rejects this different producer until an explicit integration is made. Tonight's Mac checks do not establish CUDA execution or exact cross-hardware reproducibility.
