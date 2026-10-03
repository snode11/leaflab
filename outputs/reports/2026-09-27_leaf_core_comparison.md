# Leaf core comparison — retained evidence, 27 September 2026

Fifteen conditions on three separate matched panels. This adds ordinary DINO B and anchored DINO R to the accepted thirteen-condition comparison; it is reporting integration, not a new experiment or model promotion.

## Reading the results

Accuracy and macro-F1 below are percentages. “±” is three-training-seed sample SD, not a confidence interval. Single retained conditions have no seed SD. Invalid/error outputs remain in the full image denominator; macro-F1 includes all three labels with zero-denominator F1 set to zero.

Compact seeds: 20260926, 20260927, 20260928. DINO B/R base seeds: 20260926, 20261026, 20261126. Other specialist/OpenCLIP/Gemma conditions retain seed 20260921. Qwen summary rows do not supply a training seed; none is invented.

The JSON companion records original source file + JSON pointer for every row value, per-seed metric records, source digests and measured timing records. Sources are listed below; no new bootstrap or scientific test was run.

## PlantCity — 842 images (external)

Support in early_blight / late_blight / leaf_mold order: 318 / 214 / 310.

| Condition | Accuracy % | Macro-F1 % | Aggregation | Source key / pointer |
|---|---:|---:|---|---|
| Compact cross-source fine-tuning | 58.91 ± 2.11 | 56.28 ± 2.20 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantcity/three_seed_summary/cross_source/accuracy/mean` |
| Compact ordinary fine-tuning | 62.07 ± 1.84 | 60.02 ± 3.17 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantcity/three_seed_summary/finetune/accuracy/mean` |
| Compact frozen-encoder control | 62.98 ± 1.89 | 60.87 ± 2.15 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantcity/three_seed_summary/frozen/accuracy/mean` |
| Compact supervised-contrastive fine-tuning | 60.97 ± 2.79 | 59.60 ± 3.89 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantcity/three_seed_summary/supcon/accuracy/mean` |
| Qwen3-VL-4B pretrained | 38.00 | 19.21 | single retained | `comparison` `/dataset_panels/plantcity/individual/qwen_pretrained/accuracy` |
| Qwen3-VL-4B LoRA | 62.47 | 59.86 | single retained | `comparison` `/dataset_panels/plantcity/individual/qwen_lora/accuracy` |
| Qwen3-VL-8B pretrained | 38.60 | 20.83 | single retained | `comparison` `/dataset_panels/plantcity/individual/qwen8b_pretrained/accuracy` |
| Qwen3-VL-8B LoRA | 57.60 | 58.18 | single retained | `comparison` `/dataset_panels/plantcity/individual/qwen8b_lora/accuracy` |
| ResNet50 matched specialist | 56.29 | 55.84 | single retained | `presentation` `/added_condition_metric_details/resnet50/plantcity/accuracy` |
| EfficientNet-B0 matched specialist | 39.79 | 37.64 | single retained | `presentation` `/added_condition_metric_details/efficientnet_b0/plantcity/accuracy` |
| Handcrafted SVM | 36.94 | 27.22 | single retained | `presentation` `/added_condition_metric_details/handcrafted_svm/plantcity/accuracy` |
| OpenCLIP ViT-B-32 | 38.36 | 29.44 | single retained | `presentation` `/added_condition_metric_details/openclip/plantcity/accuracy` |
| Gemma-3-4B-IT pretrained | 42.64 | 34.87 | single retained | `presentation` `/added_condition_metric_details/gemma4b/plantcity/accuracy` |
| DINO ordinary B | 56.33 ± 2.56 | 55.59 ± 3.04 | 3-seed mean ± sample SD | `dino` `/summary/plantcity/B/accuracy/mean` |
| DINO anchored R | 55.03 ± 0.72 | 54.45 ± 0.42 | 3-seed mean ± sample SD | `dino` `/summary/plantcity/R/accuracy/mean` |

## PlantSeg — 39 images (test)

Support in early_blight / late_blight / leaf_mold order: 19 / 6 / 14.

| Condition | Accuracy % | Macro-F1 % | Aggregation | Source key / pointer |
|---|---:|---:|---|---|
| Compact cross-source fine-tuning | 82.91 ± 5.34 | 79.44 ± 7.10 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantseg/three_seed_summary/cross_source/accuracy/mean` |
| Compact ordinary fine-tuning | 84.62 ± 4.44 | 81.54 ± 4.54 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantseg/three_seed_summary/finetune/accuracy/mean` |
| Compact frozen-encoder control | 78.63 ± 3.92 | 76.06 ± 3.74 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantseg/three_seed_summary/frozen/accuracy/mean` |
| Compact supervised-contrastive fine-tuning | 85.47 ± 3.92 | 82.27 ± 4.32 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/plantseg/three_seed_summary/supcon/accuracy/mean` |
| Qwen3-VL-4B pretrained | 51.28 | 31.75 | single retained | `comparison` `/dataset_panels/plantseg/individual/qwen_pretrained/accuracy` |
| Qwen3-VL-4B LoRA | 97.44 | 96.20 | single retained | `comparison` `/dataset_panels/plantseg/individual/qwen_lora/accuracy` |
| Qwen3-VL-8B pretrained | 51.28 | 35.87 | single retained | `comparison` `/dataset_panels/plantseg/individual/qwen8b_pretrained/accuracy` |
| Qwen3-VL-8B LoRA | 87.18 | 84.36 | single retained | `comparison` `/dataset_panels/plantseg/individual/qwen8b_lora/accuracy` |
| ResNet50 matched specialist | 79.49 | 77.52 | single retained | `presentation` `/added_condition_metric_details/resnet50/plantseg/accuracy` |
| EfficientNet-B0 matched specialist | 76.92 | 72.81 | single retained | `presentation` `/added_condition_metric_details/efficientnet_b0/plantseg/accuracy` |
| Handcrafted SVM | 38.46 | 25.59 | single retained | `presentation` `/added_condition_metric_details/handcrafted_svm/plantseg/accuracy` |
| OpenCLIP ViT-B-32 | 66.67 | 48.64 | single retained | `presentation` `/added_condition_metric_details/openclip/plantseg/accuracy` |
| Gemma-3-4B-IT pretrained | 46.15 | 36.44 | single retained | `presentation` `/added_condition_metric_details/gemma4b/plantseg/accuracy` |
| DINO ordinary B | 90.60 ± 3.92 | 88.67 ± 4.52 | 3-seed mean ± sample SD | `dino` `/summary/plantseg/B/accuracy/mean` |
| DINO anchored R | 88.89 ± 2.96 | 85.91 ± 2.74 | 3-seed mean ± sample SD | `dino` `/summary/plantseg/R/accuracy/mean` |

## Imtiaz — 59 images (external)

Support in early_blight / late_blight / leaf_mold order: 36 / 22 / 1.

| Condition | Accuracy % | Macro-F1 % | Aggregation | Source key / pointer |
|---|---:|---:|---|---|
| Compact cross-source fine-tuning | 55.37 ± 5.95 | 45.72 ± 6.13 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/imtiaz/three_seed_summary/cross_source/accuracy/mean` |
| Compact ordinary fine-tuning | 49.72 ± 0.98 | 34.89 ± 3.46 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/imtiaz/three_seed_summary/finetune/accuracy/mean` |
| Compact frozen-encoder control | 56.50 ± 9.33 | 37.00 ± 10.65 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/imtiaz/three_seed_summary/frozen/accuracy/mean` |
| Compact supervised-contrastive fine-tuning | 48.59 ± 4.89 | 37.55 ± 2.77 | 3-seed mean ± sample SD | `comparison` `/dataset_panels/imtiaz/three_seed_summary/supcon/accuracy/mean` |
| Qwen3-VL-4B pretrained | 61.02 | 25.53 | single retained | `comparison` `/dataset_panels/imtiaz/individual/qwen_pretrained/accuracy` |
| Qwen3-VL-4B LoRA | 57.63 | 30.48 | single retained | `comparison` `/dataset_panels/imtiaz/individual/qwen_lora/accuracy` |
| Qwen3-VL-8B pretrained | 57.63 | 27.34 | single retained | `comparison` `/dataset_panels/imtiaz/individual/qwen8b_pretrained/accuracy` |
| Qwen3-VL-8B LoRA | 64.41 | 37.52 | single retained | `comparison` `/dataset_panels/imtiaz/individual/qwen8b_lora/accuracy` |
| ResNet50 matched specialist | 38.98 | 30.76 | single retained | `presentation` `/added_condition_metric_details/resnet50/imtiaz/accuracy` |
| EfficientNet-B0 matched specialist | 44.07 | 34.45 | single retained | `presentation` `/added_condition_metric_details/efficientnet_b0/imtiaz/accuracy` |
| Handcrafted SVM | 27.12 | 21.96 | single retained | `presentation` `/added_condition_metric_details/handcrafted_svm/imtiaz/accuracy` |
| OpenCLIP ViT-B-32 | 32.20 | 19.61 | single retained | `presentation` `/added_condition_metric_details/openclip/imtiaz/accuracy` |
| Gemma-3-4B-IT pretrained | 77.97 | 50.21 | single retained | `presentation` `/added_condition_metric_details/gemma4b/imtiaz/accuracy` |
| DINO ordinary B | 63.84 ± 4.27 | 35.87 ± 5.08 | 3-seed mean ± sample SD | `dino` `/summary/imtiaz/B/accuracy/mean` |
| DINO anchored R | 59.89 ± 3.53 | 34.21 ± 1.02 | 3-seed mean ± sample SD | `dino` `/summary/imtiaz/R/accuracy/mean` |

## Selectable primary checkpoints — not seed averages

Both explicit CLI choices use seed 20260926. Do not substitute the means above for these actual checkpoint scores. Compact selection: Source-fold mean macro-F1, before external score inspection; new engineering selection, not retrospectively prespecified science.

| Choice | Parameters | Full checkpoint bytes | SHA-256 |
|---|---:|---:|---|
| dino | 22,058,883 | 88,564,637 | `316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6` |
| compact | 1,223,465 | 5,073,159 | `cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad` |

These are retained full-checkpoint storage measurements, not adapter size or inference RAM; model names such as “4B” are not substituted for measured sizes.

| Choice | Dataset | Correct / n | Accuracy % | Macro-F1 % |
|---|---|---:|---:|---:|
| dino | plantcity | 499/842 | 59.26 | 59.09 |
| dino | plantseg | 37/39 | 94.87 | 93.10 |
| dino | imtiaz | 35/59 | 59.32 | 30.34 |
| compact | plantcity | 482/842 | 57.24 | 53.75 |
| compact | plantseg | 30/39 | 76.92 | 71.27 |
| compact | imtiaz | 36/59 | 61.02 | 44.00 |

## CPU timing — separate engineering scopes

No speed-ranking or claimed speedup is justified across these panels. These are retained measurements, not a benchmark of the new CLI. Actual B timing is not R timing. VLM CPU timing and other condition sizes: not measured/retained here.

- DINO **B** (`cpu_b`): two passes over 12 fixed source images, 24 observations per loop; model-only p50/p95 35.228/50.939 ms; preprocessing + forward p50/p95 36.505/38.800 ms. Separate measured loops: do not subtract or add these percentiles. Cold restore 1.148 s; peak process RSS 687,669,248 bytes. Scope: One fixed source panel and same-state parity, no model/accuracy selection or application integration.
- Compact classifier (`cpu_compact`): 20 repeats after 3 warmups; median/p95 105.632/107.349 ms; load 0.721 s. Scope: file hashes + decode + normalized ten views + FP32 forward + score validation; load and warmup excluded. Limitation: One fixed source-training image; not throughput or field accuracy.
- Compact reference-assisted application (`app_compact`): cold runtime load 1957.943 ms; worst-case p95 automatic/focus/search 365.190/223.461/12.242 ms. Scope: Automatic wall timer includes image read/integrity/upload/decode and baseline completion; report upload and event duration separately. Focus wall timer includes crop and focus prediction. Cold load and reference embedding/search and pair/session totals reported separately. Exclusions: HTTP/browser network, image-card serving and browser painting excluded; no accuracy scoring.

Runtime environment and panel identity are preserved verbatim in JSON `/timing`: local arm64 CPU FP32/two-thread records; they are not VLM/GPU estimates or universal latency guarantees.

## Retained negative evidence and interpretation

Anchoring R−B source primary E contrast: -0.172070 percentage points; retained 95% interval [-1.281432, 0.990815] pp (`dino_source` `/primary`). E averages correctness within group, equally across groups within source/class cell, then equally across six cells. The primary averages the three per-seed R−B differences. The accepted descriptive interval crosses zero; anchoring improvement is not established. This source-fold statistic is not a pooled external score. Its original 10,000-replicate cluster procedure retains all images and all B/R × seed observations within each sampled group (452 groups, 18 source/class/fold strata, bootstrap seed 20260925); repeats are not independent images. The accepted procedure is retained, not rerun.

Ordinary B is stronger on some retained panels, not uniformly across datasets/classes. Imtiaz has only one leaf-mold image; class imbalance and tiny support limit interpretation. The panels were already examined, so comparisons are diagnostic/transfer evidence, not untouched confirmation or broad field generalization.

The frozen-encoder control remains visible. Prior refinement stays `no_go`: retained source out-of-fold correct counts were incumbent 535/580, plain 493/580, matched control 508/580, candidate 524/580; nine source fits, zero final fits and zero target predictions. Source-cell follow-up remains negative/not promoted (`presentation` `/negative_evidence`). These are different source-stage populations, not extra comparison-panel rows.

No automatic model/default promotion, paired-significance claim between all fifteen conditions, pooled external headline, healthy/unknown-disease capability, or merger with the earlier mixed-organ/360-sample studies is implied.

Compact and DINO training-seed lists differ: their seed means are descriptive comparisons, not a fully matched optimization-seed contrast. Unknown pretraining overlap and exposed development history remain limitations.

## Sources and verification boundary

- `presentation`: [outputs/reports/2026-09-25_leaf_presentation_evidence.json](../../outputs/reports/2026-09-25_leaf_presentation_evidence.json) — small-record SHA-256 `a086c72c6262cfef32d3bc5408099bc5e42e55bde2d1670a418cb8fa0e56db29`.
- `comparison`: [outputs/reports/2026-09-24_leaf_model_comparison.json](../../outputs/reports/2026-09-24_leaf_model_comparison.json) — small-record SHA-256 `ec0dda9e44daad4b9a3bd14322950e422265e665645aeb36a8ce496d5ec7e406`.
- `dino`: [outputs/analysis/dino_followup_audit_20260926/comparison_audit.json](../../outputs/analysis/dino_followup_audit_20260926/comparison_audit.json) — small-record SHA-256 `882108b079c157a4dae294e46187fee3a57b53545b6ad8768d53ea484e334095`.
- `dino_source`: [outputs/analysis/dino_followup_audit_20260926/source_audit.json](../../outputs/analysis/dino_followup_audit_20260926/source_audit.json) — small-record SHA-256 `5b0c11391f42d38a630a710102a74c78426610f59d739258b8ff345e9aeb6232`.
- `dino_comparators`: [outputs/analysis/dino_followup_audit_20260926/comparator_audit.json](../../outputs/analysis/dino_followup_audit_20260926/comparator_audit.json) — small-record SHA-256 `6511be9658acbac5f22de1154427f1acf4f34ff54581ff9dce5d325c5ae160cd`.
- `dino_provenance`: [outputs/analysis/dino_followup_audit_20260926/provenance.json](../../outputs/analysis/dino_followup_audit_20260926/provenance.json) — small-record SHA-256 `ee2bad92e8e568afb8d58ccb69f53186ef218ac081c809d0fbe308f3ee3f87e7`.
- `cpu_b`: [outputs/leaf_adaptation/followup_laptop_b_20260926/cpu_b.json](../../outputs/leaf_adaptation/followup_laptop_b_20260926/cpu_b.json) — small-record SHA-256 `c0612e72a9569ffb78ffe3fbe3c0fd9be9b20dad04bca5670f64e4ba60418a8e`.
- `cpu_compact`: [outputs/leaf_reference/deployment_20260924/cpu_benchmark.json](../../outputs/leaf_reference/deployment_20260924/cpu_benchmark.json) — small-record SHA-256 `d6509702a8d3cd50e86c6f1901c3b575bd26ca4dfe374f4707d24e8c8e83f84a`.
- `app_compact`: [outputs/leaf_interactive/incumbent_20260925/engineering.json](../../outputs/leaf_interactive/incumbent_20260925/engineering.json) — small-record SHA-256 `5a4e22ceb2aef4d83535e61836a89b82f86ba74fab84541941ed828239f629a2`.

Source hashes cover small retained JSON only. Archive/model integrity is inherited from the accepted audits; no checkpoint, archive or image was reread. All table values are extracted, not re-estimated.

## Handoff

Rubric impact: implementation usability, reproducibility and experimental discussion, not a new accuracy/novelty/grade claim. Assumptions: accepted local audits and checkpoint receipts remain authoritative. Limitations: unequal training/architecture/precision/input transforms, exposed small panels, unmatched timing scopes and missing VLM CPU evidence.

Files changed in this reporting slice: this Markdown, its JSON companion, the dated builder, `tests/test_leaf_core_comparison.py`, and the Member C handoff. Historical reports/runtime/defaults are unchanged. Self-review: exact fifteen-by-three coverage; source-pointer reconciliation; primary/mean and timing separation; negative evidence retained. Next: Main/Member B integration and the single combined CV review; this report does not claim that review has passed.
