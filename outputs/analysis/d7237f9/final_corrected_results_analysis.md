# Corrected Results Analysis — Referral Experiment and Exact-12 Primary Benchmark

## Technical summary

**Assessment: share with the stated provenance and inference caveats.** The corrected
artifact chain reports a cost–automation trade-off rather than a universal winner. In
the predeclared primary slice (EfficientNet-B0, `full`), `learned_referral` has the
lowest equal-concept mean realized action cost (3.502), but it also abstains on 41.41%
of records and has 85.25% known-concept macro-F1. The threshold and always-specialist
comparators preserve substantially higher automated coverage and known-concept F1 at
higher action cost. The declared paired primary comparison reports lower learned than
threshold cost by -0.654733, with a 10,000-draw paired bootstrap 95% interval of
[-0.706323, -0.603817] and paired sign-flip p=0.00009999.

On the separately defined, exact-12 primary benchmark, four accepted local conditions
share the exact 360 keyed records, truth labels, label order, manifest, and vocabulary.
The completed Qwen condition is fully parseable (360/360 valid) but reaches 158/360 =
43.89% accuracy and 39.52% macro-F1, compared with SVM (69.17% / 69.22%),
EfficientNet-B0 (99.44% / 99.44%), and OpenCLIP ViT-B-32 (33.61% / 31.48%). Qwen's
paired accuracy delta is -25.28 percentage points versus SVM, -55.56 versus
EfficientNet-B0, and +10.28 versus OpenCLIP. These descriptive paired comparisons are
deliberately separate from the six-concept referral experiment because their
populations, systems, action costs, and estimands differ.

These are **verified artifact results**, not a claim of clinical utility, deployment
readiness, or generalization to another dataset, disease vocabulary, image source, or
cost schedule. They replace neither the frozen protocol nor human statistical review.

## Scope, provenance, and evidence status

| Item | Verified record / status |
|---|---|
| Corrected result root | `outputs/fyp_research_d7237f9/results/research/disease_concept_referral_v1_d7237f9` |
| Correcting code identity | `d7237f909e95ef5103a6109ec4735b8bdfa8a040`, supplied by Main Supervisor as the specialist label-order provenance correction |
| Common protocol ID | `3cbf47831bb9c09e8e7e5ba375bd53bd48979a4e39c6645b949915c63ac19d33` in evidence, referral, evaluation, and demo envelopes |
| Artifact envelopes inspected | `build-evidence`, `train-referral`, `evaluate`, and `demo-record`; each parsed as `disease-concept-research-artifact-v1` with `status: complete` |
| Envelope payload identifiers | evidence `76a827b4…ef725`; referral `508ca337…038f0`; evaluation `0f177ff3…437f6`; demo `a0aef899…56e1b` |
| Integrity precondition | Main supplied a successful checksum verification for 1,525 files (exit 0). It was deliberately not repeated for this analysis. |
| Qwen prediction source | `outputs/fyp_qwen_5546bf0/results/qwen_5546bf0/predictions/qwen3_vl_4b.jsonl`; 360 records / 360 unique request IDs |
| Qwen metadata source | `outputs/fyp_qwen_5546bf0/results/qwen_5546bf0/metadata/qwen3_vl_4b.repeat-0.json`; `run-metadata-v1`, code `5546bf056e86e400e7524f2aedf6519a9b6120e7` |
| Qwen integrity precondition | Main supplied independent post-transfer verification of 363/363 files from `outputs/fyp_qwen_5546bf0/qwen_5546bf0.SHA256SUMS.txt`; it was not repeated here. |
| Reconciled primary-condition sources | `outputs/primary_conditions/predictions/{handcrafted_svm,efficientnet_b0,openclip_vit_b32}.jsonl` with corresponding repeat-0 metadata; Main supplied these copied outputs as read-only and exact-comparable to Qwen. |
| Common primary authority | 360 ordered `(run_id, repeat_id, sample_id)` records, manifest SHA-256 `7b011323fc1f8bd6bc1fa213941902858df7747f876d606606687d88eb1f682e`, vocabulary SHA-256 `dceb3a9bffca9cf3905d7283ab3525c174fac6c060c1dc8e2ca30534d567941e`; record-by-record key, truth-label, group, domain, and label-order equality was checked here. |
| Copied primary-output hashes | SVM `b94d193b80ed04070d372cad19f82a53582f1643b6e8f1480980726d079e5aba`; EfficientNet-B0 `b0b5bbcbe63167212f37b0cd9b0eacc4cb3d27eb1b3f15a05f84712782a9abbb`; OpenCLIP `3ed4555e7119c30fa5068acb0383091ce8a407f9c5ecfe89d7493c8f868ab167`; copied-condition metadata code commit `e9549aabb15b22e4bd5f35f3b599fbb240d31203`. |
| Review activity in this handoff | Read-only JSON/envelope, count, aggregation, and field-consistency checks only. No image bytes, model, checkpoint, API, GPU, or experiment was run. |

The evaluation envelope has 40 unique metric bundles: 2 architectures × 4 variants ×
5 systems. Its 364,560 outcome records form 80 exact
architecture–variant–system–role groups, each with 4,557 records. The evidence
envelope likewise contains 4,557 records per architecture and role. There are 1,519
unique sample IDs at that evidence grain; a record is therefore the correct
denominator for the emitted cross-concept analysis, not an assertion that 4,557
source-image identities are distinct.

## Definitions used below

- **Equal-concept mean** means the unweighted arithmetic mean across the six target
  concepts: `early_blight`, `late_blight`, `bacterial_spot`, `leaf_mold`,
  `septoria_leaf_spot`, and `mosaic_virus`. It is intentionally not a pooled,
  image-count-weighted score.
- **Heldout top-1** is the report's heldout outcome top-1 field; **known macro-F1**
  is the unweighted mean of the six known-concept F1 values derived from the emitted
  confusion counts.
- **Referral, abstention, and coverage** are equal-concept means of their
  concept-level rates. Costs are realized action-cost units from the frozen protocol,
  not currency.
- **Latency** is the emitted mean end-to-end latency in milliseconds. It is a
  descriptive runtime measure; this handoff does not attach an interval or a hardware
  generalization claim.
- **Exact-12 primary benchmark** means the distinct 360-record, one-repeat benchmark
  keyed by `(run_id, repeat_id, sample_id)`. Qwen, `handcrafted_svm`,
  `efficientnet_b0`, and `openclip_vit_b32` have identical key sets, true labels,
  group IDs, domains, manifest, vocabulary, and ordered label IDs. This makes their
  paired deltas meaningful; it does not make any of them comparable to referral costs
  or coverage.

## Exact-12 primary-condition panel: Qwen and three reconciled local baselines

### Qwen condition identity and run status

| Field | Verified value |
|---|---|
| Condition / kind | `qwen3_vl_4b` / `instruction_vlm` |
| Exact resolved snapshot | `Qwen/Qwen3-VL-4B-Instruct@ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| Dataset authority | `plantvillage-9e97599868962bd0079b8db4b7f1efa9185fa1e7-candidate`; vocabulary `plantvillage_exact12_v1`; parser `exact-label-v1`; prompt `instruction_exact_label_v1` |
| Runtime metadata | CUDA 12.6, BF16, Python 3.11.15, Transformers 4.57.6, NVIDIA GeForce RTX 3080 |
| Condition state | `synthetic: false`; `live: false`; local non-API condition, with no API cost recorded |
| Execution evidence supplied by Main | Full condition runtime 192.82 s; byte-identical resume 35.921 s; peak smoke memory 8,523.73046875 MiB |
| Static record checks in this handoff | 360 records, 360 distinct request IDs, constant exact-12 ordered labels, 360/360 valid parse status, predictions in the declared vocabulary, and `correct` matching the label equality on every record |

The complete local comparison set consists of Qwen and the three read-only, accepted
copied primary outputs: `handcrafted_svm`, `efficientnet_b0`, and `openclip_vit_b32`.
All use `run_id` `64d8bea3…da34a`, repeat 0, and the same immutable 360-key authority.
The copied specialized/OpenCLIP metadata records code commit
`e9549aabb15b22e4bd5f35f3b599fbb240d31203`; Qwen records code commit
`5546bf056e86e400e7524f2aedf6519a9b6120e7`. This comparison establishes paired
benchmark alignment, not source-code identity across conditions.

### Exact-12 aggregate and paired result

| Condition | Valid outputs / denominator | Correct / accuracy | Macro-F1 | Condition identity |
|---|---:|---:|---:|---|
| Qwen3-VL-4B | 360 / 360 (100.00%) | 158 / 360 (43.89%) | 39.52% | `instruction_vlm` |
| Handcrafted SVM | 360 / 360 (100.00%) | 249 / 360 (69.17%) | 69.22% | `specialized` |
| EfficientNet-B0 | 360 / 360 (100.00%) | 358 / 360 (99.44%) | 99.44% | `specialized` |
| OpenCLIP ViT-B-32 | 360 / 360 (100.00%) | 121 / 360 (33.61%) | 31.48% | `clip_zero_shot` |

| Exact paired comparator | Qwen-only / comparator-only correct | Both correct / both incorrect | Qwen accuracy delta | Qwen macro-F1 delta |
|---|---:|---:|---:|---:|
| Handcrafted SVM | 39 / 130 | 119 / 72 | -25.28 pp | -29.69 pp |
| EfficientNet-B0 | 1 / 201 | 157 / 1 | -55.56 pp | -59.92 pp |
| OpenCLIP ViT-B-32 | 81 / 44 | 77 / 158 | +10.28 pp | +8.05 pp |

Every pair is exact at the 360 primary record keys. These deltas are descriptive: no
Qwen-specific confidence interval, hypothesis test, or new comparison family is
claimed from this single repeat. SVM, EfficientNet-B0, and OpenCLIP prediction rows
record `elapsed_ms: 0.0`, so this artifact does not support cross-condition speed
comparison; Qwen's recorded runtime evidence is reported only as a condition-local
operational observation.

### Qwen class-level metrics

All classes have support 30, so macro-F1 is the unweighted mean of the 12 displayed
F1 values.

| Exact label | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| `apple_scab` | 30 | 39.19% | 96.67% | 55.77% |
| `corn_gray_leaf_spot` | 30 | 100.00% | 80.00% | 88.89% |
| `grape_black_rot` | 30 | 81.08% | 100.00% | 89.55% |
| `potato_early_blight` | 30 | 61.11% | 36.67% | 45.83% |
| `potato_late_blight` | 30 | 57.89% | 36.67% | 44.90% |
| `squash_powdery_mildew` | 30 | 100.00% | 96.67% | 98.31% |
| `tomato_bacterial_spot` | 30 | 0.00% | 0.00% | 0.00% |
| `tomato_early_blight` | 30 | 14.73% | 63.33% | 23.90% |
| `tomato_late_blight` | 30 | 18.18% | 6.67% | 9.76% |
| `tomato_leaf_mold` | 30 | 9.09% | 3.33% | 4.88% |
| `tomato_septoria_leaf_spot` | 30 | 100.00% | 6.67% | 12.50% |
| `tomato_mosaic_virus` | 30 | 0.00% | 0.00% | 0.00% |

The largest Qwen confusion pairs are `tomato_leaf_mold` → `tomato_early_blight` (29),
`tomato_septoria_leaf_spot` → `tomato_early_blight` (20),
`tomato_bacterial_spot` → `tomato_early_blight` (18),
`tomato_late_blight` → `tomato_early_blight` (17), and
`tomato_mosaic_virus` → `tomato_early_blight` (14). Valid parsing therefore reflects
interface compliance, not classification reliability.

### One recommended bounded stretch milestone

**Recommendation: a preregistered, two-arm frozen-label-definition prompt ablation for
the same local Qwen snapshot.** The precise question is: *does adding the frozen
canonical definition text for every exact-12 label to the instruction prompt improve
paired exact-label accuracy and macro-F1 over the existing label-only prompt, without
changing model, parser, vocabulary, image set, or decoding policy?* This tests prompt
dependence of the local VLM result rather than adding models or tuning to its observed
errors.

| Criterion | Assessment |
|---|---|
| Frozen non-leaky design | Before any new output, hash and register exactly two prompts: the existing label-only prompt and one definition-augmented prompt generated verbatim from the already frozen vocabulary resource. Run repeat IDs 1 and 2 for both arms on the same 360 records, exact snapshot, greedy decoding, parser, and primary keys. Do not alter definitions, add a third arm, or select wording/classes/thresholds from primary outcomes. |
| Confirmatory analysis | One declared paired family: definition-augmented minus label-only accuracy and macro-F1, calculated per repeat then summarized without treating 720 rows as independent. Keep per-class/error analysis descriptive and report all four fixed runs, including failures. |
| Professor-facing value | Moderate but substantive: it tests whether the local-VLM conclusion is robust to a fully specified semantic-prompt intervention, separating prompt sensitivity from model-count inflation. |
| Expected work / RTX 3080 feasibility | Four fixed condition runs plus metadata/paired tables; the recorded 8,523.73 MiB peak fits within a 10 GiB RTX 3080 and a full run took 192.82 s, so nominal wall time is about 13 minutes before setup/recovery overhead. This remains subject to a separate local preflight and execution authorization. |
| Stopping rule | Stop after the four registered runs, or stop early only for a recorded environment/resource failure that prevents a declared run. No replacement prompts, extra repeats, or result-triggered changes are permitted; incomplete arms are reported as incomplete, not silently dropped. |
| Effect on the research answer | It can establish whether the observed local-Qwen result is sensitive to one reproducible semantic prompt choice. It cannot repair the current result post hoc, replace the specialist comparison, or establish broader VLM generalization. |

No stretch execution is authorized by this recommendation.

## Separate six-concept referral experiment: structural and arithmetic checks

| Check | Result |
|---|---|
| Bundle coverage | Exactly 40 unique architecture–variant–system keys; architectures `{efficientnet_b0, resnet50}`, variants `{full, cyclic_text, without_semantic_features, without_specialist_uncertainty}`, and five declared systems are all present. |
| Outcome coverage | 80 role-specific groups × 4,557 records = 364,560 outcomes; each group has 1,519 unique sample IDs. |
| Primary report denominator | Six unique concept rows; heldout counts sum to 4,557 and known counts sum to 4,557. |
| Equal-concept cost | Recomputed from the six primary concept means: 3.501954597355041, exactly matching both the primary report and its matching metric bundle. |
| Primary F1 link | Primary report known macro-F1 0.8524747517798429 exactly matches its `efficientnet_b0/full/learned_referral` metric bundle. |
| Primary inference fields | Bootstrap and sign-flip both carry observed difference -0.6547328815790102, seed 20260813, and 10,000 replicates. |
| Result schemas | Evaluation primary report is `referral-report-v1`; outcome records are `referral-outcome-v1`; every inspected output record carries the common protocol ID. |

The paired contrast is intentionally reported separately from the displayed rounded
bundle means: it is the canonical paired, equal-concept block statistic emitted by
the primary report. It must not be replaced by a subtraction of rounded table cells.

## All architectures, variants, and systems

The following two chart-ready tables give the requested complete 2 × 4 × 5 matrix.
Every entry is an equal-concept mean; F1 values are percentages. Variant names are
preserved exactly as emitted and are not retrospectively redefined here.

### Equal-concept mean realized action cost

| Architecture | Variant | Learned referral | Threshold | Forced specialist | Always OpenCLIP | Equal average |
|---|---|---:|---:|---:|---:|---:|
| EfficientNet-B0 | `full` | 3.502 | 4.157 | 5.000 | 4.647 | 4.999 |
| EfficientNet-B0 | `cyclic_text` | 3.197 | 4.163 | 5.000 | 4.278 | 4.990 |
| EfficientNet-B0 | `without_semantic_features` | 3.657 | 4.157 | 5.000 | 4.647 | 4.999 |
| EfficientNet-B0 | `without_specialist_uncertainty` | 2.287 | 4.157 | 5.000 | 4.647 | 4.999 |
| ResNet50 | `full` | 3.550 | 3.956 | 5.000 | 4.647 | 4.999 |
| ResNet50 | `cyclic_text` | 3.228 | 3.927 | 5.000 | 4.278 | 4.970 |
| ResNet50 | `without_semantic_features` | 3.348 | 3.956 | 5.000 | 4.647 | 4.999 |
| ResNet50 | `without_specialist_uncertainty` | 2.344 | 3.956 | 5.000 | 4.647 | 4.999 |

### Known-concept macro-F1 (%)

| Architecture | Variant | Learned referral | Threshold | Forced specialist | Always OpenCLIP | Equal average |
|---|---|---:|---:|---:|---:|---:|
| EfficientNet-B0 | `full` | 85.25 | 99.27 | 99.83 | 9.77 | 99.86 |
| EfficientNet-B0 | `cyclic_text` | 74.32 | 98.50 | 99.83 | 6.78 | 99.84 |
| EfficientNet-B0 | `without_semantic_features` | 99.18 | 99.27 | 99.83 | 9.77 | 99.86 |
| EfficientNet-B0 | `without_specialist_uncertainty` | 15.73 | 99.27 | 99.83 | 9.77 | 99.86 |
| ResNet50 | `full` | 93.01 | 97.48 | 99.58 | 9.77 | 99.63 |
| ResNet50 | `cyclic_text` | 84.26 | 96.31 | 99.58 | 6.78 | 99.58 |
| ResNet50 | `without_semantic_features` | 95.92 | 97.48 | 99.58 | 9.77 | 99.63 |
| ResNet50 | `without_specialist_uncertainty` | 15.21 | 97.48 | 99.58 | 9.77 | 99.63 |

**Interpretation, bounded to this artifact:** the learned systems' lower costs occur
with materially different error/abstention behavior. In particular, the very low-cost
`without_specialist_uncertainty` rows also have very low F1, so cost alone is not a
quality result. The `full` variants are the only predeclared primary slice discussed
inferentially below; the remaining rows are descriptive ablation/comparator evidence,
not additional confirmatory tests.

## Primary full EfficientNet-B0 operating trade-off

| System | Cost | Heldout top-1 | Refer | Abstain | Automated coverage | Known macro-F1 | Mean latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Learned referral | 3.502 | 0.63% | 14.39% | 41.41% | 44.21% | 85.25% | 135.24 |
| Threshold baseline | 4.157 | 3.45% | 46.32% | 0.00% | 53.68% | 99.27% | 134.43 |
| Forced specialist | 5.000 | 0.00% | 0.00% | 0.00% | 100.00% | 99.83% | 130.45 |
| Always OpenCLIP | 4.647 | 7.06% | 0.00% | 0.00% | 100.00% | 9.77% | 8.55 |
| Equal average | 4.999 | 0.01% | 0.00% | 0.00% | 100.00% | 99.86% | 139.00 |

The learned system is not an accuracy substitute for the specialist baselines. Its
observed role in this configuration is to reduce realized action cost by abstaining
and selectively referring, with a corresponding reduction in automated coverage and
known-concept macro-F1. Always OpenCLIP is fast in this runtime record but has very
low known-concept F1; speed therefore does not establish a comparable classification
system.

## Per-concept primary behavior: EfficientNet-B0 / full / learned referral

| Target concept | Heldout / known records | Cost | Heldout top-1 | Refer | Abstain | Coverage | Known F1 | Mean latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `early_blight` | 900 / 900 | 3.436 | 0.11% | 16.78% | 35.22% | 48.00% | 89.31% | 132.63 |
| `late_blight` | 1,308 / 1,308 | 3.680 | 0.38% | 1.76% | 41.74% | 56.50% | 92.64% | 120.92 |
| `bacterial_spot` | 957 / 957 | 3.481 | 0.00% | 27.48% | 41.07% | 31.45% | 76.10% | 133.34 |
| `leaf_mold` | 429 / 429 | 3.061 | 3.26% | 30.30% | 48.72% | 20.98% | 74.78% | 143.66 |
| `septoria_leaf_spot` | 795 / 795 | 3.742 | 0.00% | 8.81% | 35.85% | 55.35% | 96.55% | 133.11 |
| `mosaic_virus` | 168 / 168 | 3.613 | 0.00% | 1.19% | 45.83% | 52.98% | 82.11% | 147.79 |

This heterogeneity is why the report uses equal-concept aggregation: a pooled metric
would allow the larger `late_blight` group to dominate the summary. It also shows why
the learned policy needs an error/coverage discussion rather than a single
cost-minimization claim.

## Primary contrast and uncertainty record

| Declared comparison | Estimate / result | Evidence status |
|---|---:|---|
| `learned_referral` minus `threshold_baseline` realized action cost | -0.6547328815790102 | Canonical paired primary contrast in `primary_report_json` |
| 95% paired bootstrap interval | [-0.7063233486088478, -0.6038169734401843] | 10,000 draws; seed 20260813; seed-averaged `analysis_block_id` clusters stratified by concept |
| Two-sided paired sign-flip p-value | 0.00009999000099990002 | 10,000 draws; seed 20260813; seed-averaged `analysis_block_id` clusters stratified by concept |
| Comparison family | One named primary learned-versus-threshold comparison | Other systems, architectures, and ablations are descriptive here; no extra confirmatory p-values are claimed. |

The resampling unit is not an individual row or repeat. It is the seed-averaged
`analysis_block_id` cluster, stratified by concept, with block support 300
(`early_blight`), 435 (`late_blight`), 319 (`bacterial_spot`), 143 (`leaf_mold`),
265 (`septoria_leaf_spot`), and 56 (`mosaic_virus`): 1,518 clusters in total. The
interval is wholly below zero for the declared cost difference. The p-value is a
10,000-draw Monte Carlo paired sign-flip estimate, not an exact enumeration. Together
they support a within-artifact, protocol-specific statement that the emitted paired
cost statistic is lower for learned referral than threshold baseline. They do **not**
establish an unconditional accuracy, safety, causal, external-validity, or deployment
claim.

## Corrected specialist label-order boundary

The earlier incident is a hard lineage boundary, not a cosmetic reanalysis. Main's
confirmed incident evidence states that all 18,228 prior evidence rows used a label
order different from the immutable fold manifest, although there were zero checkpoint
identity mismatches. The unchanged probability vectors therefore decoded to materially
different known-concept accuracy after correction: EfficientNet-B0
4,548/4,557 = 99.8025% and ResNet50 4,539/4,557 = 99.6050%.

For the corrected root, the evidence records carry each specialist's
`known_label_ids` alongside logits and probabilities. Read-only checks found one
stable ordered vector for each architecture/target-concept pairing and zero
label/logit/probability dimension mismatches across all 18,228 evidence rows. Two
targets have 10 retained labels (the two-label concepts); the other four have 11.
The `d7237f9` correction requires predictor `ordered_label_ids` to equal the
independently derived canonical fold order before probability decoding or publication.
This review checks recorded order and dimensional coherence; it does not replay
checkpoint loading or independently prove the training-time label mapping.

**Publication rule:** old evidence, referral, evaluation, and demo outputs from the
label-order-affected root must remain quarantined and must not be pooled, resumed,
or cited as corrected results. The current analysis is bound to the fresh corrected
evidence → referral → evaluation → demo chain under `d7237f9`; the reused protocol
and specialist checkpoints are not, by themselves, proof that the old decoded outputs
are usable.

## Demonstration trace

The supplied rescue sample
`20805e1c8414ede691a57189f50870cfe008f27761b78c4250a8ed20e60acdb4`
has three EfficientNet-B0 / full / learned-referral **heldout** rescue records for
seeds 20260808, 20260809, and 20260810. All three have `action: refer`, predict
`leaf_mold`, and are marked `prediction_correct: true`; their specialist outcome is
false. This is a traceable demonstration example, not a frequency estimate or proof
of robust rescue performance.

## Assumptions, limitations, and required claim boundaries

- This handoff assumes the Main-supplied 1,525-file checksum verification and the
  stated `d7237f9` correction provenance; neither was rerun here.
- Counts, rates, costs, and inference values were reconciled from canonical JSON
  artifacts, not recomputed from raw images, model weights, or training code. No new
  experiment was performed.
- The artifact identifier for the data manifest retains a `-candidate` suffix. This
  handoff treats it as an immutable artifact identity, not as a new dataset, label,
  split, Gate, rights, or institutional approval.
- Equal-concept summaries deliberately answer a six-concept comparison question. They
  are not interchangeable with pooled per-image performance; the number of unique
  source sample IDs is smaller than the number of analysis records because records
  recur across the protocol design.
- The primary inferential result is one predeclared cost contrast. No multiplicity
  adjustment or confirmatory significance claim is made for the other 39 bundle
  comparisons, per-concept values, latency, F1, or demo sample.
- Qwen is one completed local repeat on a balanced 360-record exact-12 benchmark.
  Its valid-output rate, accuracy, macro-F1, class metrics, and paired descriptive
  deltas to SVM, EfficientNet-B0, and OpenCLIP are verified from prediction records,
  but no repeat-level uncertainty interval, inferential comparison, or cross-condition
  latency comparison is available. The supplied byte-identical resume demonstrates
  storage/recovery reproducibility, not independent model-repeat stability.
- The Qwen and referral panels must remain separate. They answer different questions:
  exact-label accuracy on the 360-record primary benchmark versus a six-concept
  referral/action-cost experiment. Neither panel may be pooled into one score,
  denominator, or primary claim.
- Results are limited to the recorded conditions, hardware/runtime metadata, fixed
  vocabulary, action costs, and frozen data/protocol lineage. They do not establish
  field, clinical, cross-dataset, or temporal generalization.

## Rubric impact

This provides provenance-bound evidence for the **Experimental Results and
Discussion**, **Technical Depth / Novelty**, **Implementation / Demo explanation**,
and **reproducibility/error-analysis** portions of the FYP-1 work. The Qwen panel adds
one local VLM condition with exact-label parsing and paired primary-benchmark evidence;
it changes no rubric score, grade, approval state, protocol freeze, or Gate decision.

## Files changed and self-review

- Updated: `outputs/analysis/d7237f9/final_corrected_results_analysis.md`.
- No code, test, model, checkpoint, raw image, result artifact, or project record was
  modified. No chart file was added: the two complete matrix tables and the
  per-concept/Qwen-class tables are chart-ready audit tables, and a separate figure
  would add presentation surface without adding traceability.
- Self-review completed: common protocol ID, stage status/schema fields, bundle
  cardinality, record denominators, equal-concept arithmetic, primary F1 linkage,
  bootstrap/sign-flip metadata, both architectures, all variants/systems,
  per-concept outcomes, latency/cost/coverage, demo trace, and incident quarantine
  boundary are explicitly distinguished from interpretation. The Qwen addition also
  checks its 360 unique requests, exact-label schema/parse validity, class metrics,
  all four primary-condition key/truth/group/domain/label-order alignments, paired
  correctness deltas, comparator restriction, and panel separation.

## Next handoff

Route this artifact to `[Main Supervisor] — FYP-1 Integration` for the integrated
results narrative and to `[Support Supervisor] — Experimental Design and Statistics`
for any human-facing statistical interpretation. Preserve the label-order incident
quarantine, Qwen/referral panel separation, and the requirement for separate approval
before the recommended repeatability milestone. Do not promote these descriptive
results to a submission, general-performance, or institutional claim without the
applicable review and human approval.
