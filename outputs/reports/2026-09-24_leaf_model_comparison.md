# Leaf-only model comparison — 24 September 2026

## Decision and scope

Deployment is **cross_source**, primary seed **20260926**, selected before external-score inspection by mean source-held fold macro-F1. The failed source-cell diagnostic is excluded. This is a new engineering selection rule, not a retrospectively prespecified experiment.

All comparisons below use the identical authenticated leaf-only IDs, labels, image-content and group identities: PlantSeg test 39, PlantCity external 842, Imtiaz external 59. No pooled external headline. Source training comprises 580 images; the 138 source-validation images and external panel have already been exposed. These are exploratory benchmark comparisons, not fresh independent tests.

## Source-only selection

| Arm | Fold 0 F1 % | Fold 1 F1 % | Fold 2 F1 % | Unweighted mean % |
|---|---:|---:|---:|---:|
| cross_source | 90.5693 | 84.4266 | 94.2119 | 89.7359 |
| finetune | 86.7333 | 83.4462 | 91.9344 | 87.3713 |
| frozen | 87.3036 | 78.3132 | 85.7315 | 83.7828 |
| supcon | 86.5961 | 82.5030 | 94.2773 | 87.7921 |

Fold supports are 197, 193 and 190; each arm covers all 580 source-training images once, with fit/held group separation and identical held membership across arms. Tie priority within 1e-12: finetune, cross_source, supcon, frozen. Final checkpoint selection uses seed 20260926, never an externally best seed.

## Dataset-separated results

Small-model values are mean ± sample SD across seeds 20260926/27/28. Qwen references are single retained training-seed conditions; no SD is inferred. Macro-F1 averages all three frozen labels, including zero for unsupported classes. Invalid/error outputs remain in accuracy and recall denominators. JSON retains every seed, class support/TP/FP/FN, confusion matrix and paired correctness counts.

### imtiaz — n=59

| Condition | Accuracy % | Macro-F1 % |
|---|---:|---:|
| finetune | 49.718 ± 0.979 | 34.895 ± 3.457 |
| cross_source | 55.367 ± 5.952 | 45.718 ± 6.126 |
| supcon | 48.588 ± 4.893 | 37.551 ± 2.766 |
| frozen | 56.497 ± 9.335 | 37.002 ± 10.648 |
| qwen_pretrained | 61.017 (36/59; valid 59/59) | 25.532 |
| qwen_lora | 57.627 (34/59; valid 59/59) | 30.483 |
| qwen8b_pretrained | 57.627 (34/59; valid 59/59) | 27.343 |
| qwen8b_lora | 64.407 (38/59; valid 59/59) | 37.518 |

| Paired change (after − before) | Rescued | Harmed | Accuracy Δ pp | Macro-F1 Δ pp |
|---|---:|---:|---:|---:|
| cross_source.seed-20260926 minus finetune.seed-20260926 | 7 | 0 | +11.864 | +7.016 |
| qwen_lora minus qwen_pretrained | 3 | 5 | -3.390 | +4.951 |
| qwen8b_lora minus qwen8b_pretrained | 6 | 2 | +6.780 | +10.175 |

### plantcity — n=842

| Condition | Accuracy % | Macro-F1 % |
|---|---:|---:|
| finetune | 62.074 ± 1.841 | 60.021 ± 3.170 |
| cross_source | 58.907 ± 2.111 | 56.276 ± 2.197 |
| supcon | 60.966 ± 2.791 | 59.605 ± 3.890 |
| frozen | 62.985 ± 1.894 | 60.875 ± 2.153 |
| qwen_pretrained | 38.005 (320/842; valid 842/842) | 19.211 |
| qwen_lora | 62.470 (526/842; valid 842/842) | 59.859 |
| qwen8b_pretrained | 38.599 (325/842; valid 842/842) | 20.830 |
| qwen8b_lora | 57.601 (485/842; valid 842/842) | 58.179 |

| Paired change (after − before) | Rescued | Harmed | Accuracy Δ pp | Macro-F1 Δ pp |
|---|---:|---:|---:|---:|
| cross_source.seed-20260926 minus finetune.seed-20260926 | 55 | 78 | -2.732 | -2.768 |
| qwen_lora minus qwen_pretrained | 251 | 45 | +24.466 | +40.649 |
| qwen8b_lora minus qwen8b_pretrained | 294 | 134 | +19.002 | +37.349 |

### plantseg — n=39

| Condition | Accuracy % | Macro-F1 % |
|---|---:|---:|
| finetune | 84.615 ± 4.441 | 81.540 ± 4.537 |
| cross_source | 82.906 ± 5.338 | 79.436 ± 7.096 |
| supcon | 85.470 ± 3.917 | 82.267 ± 4.318 |
| frozen | 78.632 ± 3.917 | 76.057 ± 3.741 |
| qwen_pretrained | 51.282 (20/39; valid 39/39) | 31.746 |
| qwen_lora | 97.436 (38/39; valid 39/39) | 96.201 |
| qwen8b_pretrained | 51.282 (20/39; valid 39/39) | 35.869 |
| qwen8b_lora | 87.179 (34/39; valid 39/39) | 84.357 |

| Paired change (after − before) | Rescued | Harmed | Accuracy Δ pp | Macro-F1 Δ pp |
|---|---:|---:|---:|---:|
| cross_source.seed-20260926 minus finetune.seed-20260926 | 3 | 4 | -2.564 | -5.069 |
| qwen_lora minus qwen_pretrained | 18 | 0 | +46.154 | +64.455 |
| qwen8b_lora minus qwen8b_pretrained | 16 | 2 | +35.897 | +48.488 |

## Size and CPU evidence

| Arm | Total parameters | Selected checkpoint bytes | Archived CPU mean ms |
|---|---:|---:|---:|
| cross_source | 1,223,465 | 5,073,159 | 40.269 |
| finetune | 1,223,465 | 5,073,159 | 39.934 |
| frozen | 1,223,465 | 5,073,159 | 51.016 |
| supcon | 1,223,465 | 5,073,159 | 42.619 |

These timings are retained rental-host **CPU**, not laptop measurements: Linux x86_64, two threads, FP32, five repeats, zero warmups, one predetermined source-training image; image decode + normalized ten-view construction + forward, with integrity checks. Model-load time is separate in JSON. The lack of warmup and one-image sample prohibit general latency claims. Member A owns the separate actual-laptop deployment benchmark. Qwen 4B/8B are nominal model-family sizes, not independently recounted parameters or matched CPU/compute conditions; no fabricated latency/cost comparison is supplied.

## Interpretation and boundaries

The source-selected small model is a practical deployment candidate, not proof of universal superiority. Cross-source mean macro-F1 exceeds ordinary fine-tuning on Imtiaz (45.718% vs 34.895%) but trails it on PlantCity (56.276% vs 60.021%) and PlantSeg (79.436% vs 81.540%). Qwen4B LoRA improves PlantSeg and PlantCity strongly, but Imtiaz accuracy falls while macro-F1 rises. Qwen8B LoRA is not uniformly better than 4B LoRA. These are descriptive observations, not a reason to revise the locked deployment choice.

Class supports in frozen label order (early blight, late blight, leaf mold) are PlantSeg 19/6/14, PlantCity 318/214/310, Imtiaz 36/22/1. Each target image has a distinct recorded group (39/842/59); recorded uniqueness does not establish absence of unrecognized dependence. The single Imtiaz leaf-mold example makes its class F1 and macro-F1 particularly unstable. Across-seed SD measures optimization variability on the same images, not sampling uncertainty or a confidence interval. No significance test, fresh-independent-test or causal generalization claim is made.

Only three known tomato diseases are supported: early blight, late blight, leaf mold. Healthy/unknown/non-leaf rejection, field-ready diagnosis and calibrated confidence are unvalidated. Whole-image plus nine-tile processing is not a learned Investigator region policy or saliency explanation. Existing source-cell failure remains negative evidence and is not silently deployed. No paid provider comparison was performed.

## Provenance, verification and handoff

Archive: `outputs/vast_results/cross_source_campaign_20260924/cross_source_campaign.tar.gz`; inherited verified SHA-256 `3a5b4056bc9e57519de9fdcee0bd5ce8b113b0b60b392a0664b43fb658cf78ef`. The retained verification records 191 verified archive members and 24 selected checkpoints. This analysis reauthenticated only the small members listed in JSON against the authenticated receipt, without extracting/re-hashing the full archive, reading images, loading models, or rerunning inference.

Selection record: `outputs/research_notes/2026-09-24_deployment_selection.json` (SHA-256 `75e573d1d69b7f04109823abc720775e16492b517b111e073da081a2ba364c08`). Qwen admission, original archive lineage, exact model revisions/snapshot/adapter/prompt/parser bindings, native config/code/checkpoint hashes and environments are retained in the companion JSON.

Reproduce: `python outputs/reports/2026-09-24_build_leaf_model_comparison.py select`, then the same command with `compare`. Existing identical artifacts are accepted; conflicting artifacts refuse. The selection phase reads source-fold predictions only. Metric arithmetic is independently implemented with standard-library confusion counts, not copied from archived evaluation summaries.

Rubric impact: evidence for Technical depth / Novelty (controlled adaptation comparison and honest negative evidence), Evaluation / Results (matched denominators, paired errors and seed variability), Reproducibility (authenticated lineage), and Prototype Demo / Implementation Efforts (source-selected compact deployment). No grade or rubric-status change is claimed.

Assumptions: retained independent full-archive verification and frozen label/organ/group authority are trusted; producer training provenance is not replayed. Self-review: checked exact 940-ID coverage for all 16 streams, source-fold isolation, receipt/output/checkpoint bindings, three-label parsing and argmax, per-dataset denominators, sample SD, CPU mean reconstruction, and no external-dependent selection. Files created: source-only selection JSON; this Markdown; companion comparison JSON; reproducible builder script. No producer/source-code changes or commits.

Next handoff: Main Supervisor integrates one combined review; Member A retains the selected checkpoint and supplies the local CPU measurement; Main/Member B keep the deployment demo clearly distinct from Investigator mode.
