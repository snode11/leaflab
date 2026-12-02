# Flowers102 — Methods, Protocols, and Design Specs Archive

Consolidated methodology, protocol, and design specifications across Flowers102 DINOv2, coverage, soft-fusion, distillation, view-transfer, and validation-replay stages.

Merged from **11** unpinned intermediate research documents (full text preserved losslessly; SHA256-pinned primary findings remain unchanged at `docs/research/`).

## Contents

- [FLOWERS102_DINOV2_RECOGNIZER_SPEC.md — Flowers 102: a frozen DINOv2 recognizer before distillation](#flowers102_dinov2_recognizer_specmd-flowers-102-a-frozen-dinov2-recognizer-before-distillation)
- [FLOWERS102_DINOV2_METHODS.md — Flowers 102 frozen-DINO recognizer: methods and reproducibility](#flowers102_dinov2_methodsmd-flowers-102-frozen-dino-recognizer-methods-and-reproducibility)
- [FLOWERS102_COVERAGE_PROPOSAL_REVIEW.md — Coverage-aware Compact: ZIP review and proposed next build](#flowers102_coverage_proposal_reviewmd-coverage-aware-compact-zip-review-and-proposed-next-build)
- [FLOWERS102_COVERAGE_METHODS.md — How the Flowers 102 coverage comparison was run](#flowers102_coverage_methodsmd-how-the-flowers-102-coverage-comparison-was-run)
- [FLOWERS102_SOFT_FUSION_PILOT_SPEC.md — Flowers 102: one frozen-branch soft-fusion pilot](#flowers102_soft_fusion_pilot_specmd-flowers-102-one-frozen-branch-soft-fusion-pilot)
- [FLOWERS102_SOFT_FUSION_IMPLEMENTATION.md — Soft-fusion pilot implementation and execution](#flowers102_soft_fusion_implementationmd-soft-fusion-pilot-implementation-and-execution)
- [FLOWERS102_DISTILLATION_METHODS.md — Flowers 102 ordinary DINO-to-Compact distillation — methods and reproducibility](#flowers102_distillation_methodsmd-flowers-102-ordinary-dino-to-compact-distillation-methods-and-reproducibility)
- [FLOWERS102_VIEW_TRANSFER_SPEC.md — Flowers 102 view conditioned transfer design proposal](#flowers102_view_transfer_specmd-flowers-102-view-conditioned-transfer-design-proposal)
- [FLOWERS102_FINAL_EVALUATION_PROTOCOL.md — Flowers 102 final evaluation — protocol v1](#flowers102_final_evaluation_protocolmd-flowers-102-final-evaluation-protocol-v1)
- [FLOWERS102_FINAL_EVALUATION_METHODS.md — Flowers 102 final evaluation — methods and execution record](#flowers102_final_evaluation_methodsmd-flowers-102-final-evaluation-methods-and-execution-record)
- [FLOWERS102_VALIDATION_REPLAY_V2_METHODS.md — Flowers 102 corrected validation replay: methods and execution record](#flowers102_validation_replay_v2_methodsmd-flowers-102-corrected-validation-replay-methods-and-execution-record)

---

## FLOWERS102_DINOV2_RECOGNIZER_SPEC.md — Flowers 102: a frozen DINOv2 recognizer before distillation

> Original path: `docs/research/FLOWERS102_DINOV2_RECOGNIZER_SPEC.md`

## Flowers 102: a frozen DINOv2 recognizer before distillation

15 October 2026 · Stage 1 design for review · Not implemented or run

**16 October update:** Initiator approved this design with “Yes, go ahead.”
Implementation, generated tests, B/14 byte admission and the portable kit are
now complete; actual GPU execution remains unrun. See
[verified readiness](FLOWERS102_DINOV2_READINESS.md). The original design wording
below is retained as the preimplementation contract, not the latest status.

### Decision

Treat original Compact as the baseline to beat, not an architecture restriction.
Build one alternative recognizer: **generic pretrained DINOv2 ViT-B/14 → one
102-class regularized linear classifier**. Preserve the existing tomato demo
and all prior studies. Coverage and soft fusion remain closed.

The Initiator supplies this direction and the two-stage strategy. This document
makes Stage 1 concrete. It proposes the preprocessing details, seven-value
regularization grid, solver/selection rules and measurement contract below;
those details have not been fitted or selected using candidate results.
Review precedes implementation. No paid-compute authority is inferred from
accepting a model design, and old rental windows do not reopen.

Alternatives considered:

1. **Frozen DINOv2-B/14 + linear head — selected direction:** changes the
   representation with a modest downstream fitting task and inspectable outputs.
2. **Fine-tune DINOv2 immediately:** larger optimization and compute scope;
   unnecessary before measuring the frozen representation.
3. **Start student distillation immediately:** premature without a locally
   demonstrated useful teacher. Deferred, not bundled into Stage 1.

### 1. Published evidence checked against primary sources

The DINOv2 paper's Table 8 reports Flowers results of **99.6% / 99.6% / 99.7%**
for frozen ViT-S/14, ViT-B/14 and ViT-L/14 features with linear classifiers.
Section 7.2 identifies logistic regression on precomputed features following
the SimCLR transfer protocol. These are published transfer results, **not
LeafLab measurements or forecasts**. [Oquab et al., DINOv2](https://arxiv.org/pdf/2304.07193).

The cited SimCLR protocol uses validation to select regularization, then refits
on training plus validation for test reporting; Flowers uses mean per-class
accuracy. Its transfer implementation specifies a 224-pixel short-side resize
and center crop and a much larger regularization search. Our train-only,
448-pixel development experiment below is not an exact reproduction.
[Chen et al., Appendix B.8](https://arxiv.org/pdf/2002.05709).

The DINOv3 report uses 448-square inputs for patch-size-14 models in its
frozen-feature evaluation, including short-side resizing followed by a central
square crop. This supports 448 as a documented operating point, not a claim
that it reproduces the original DINOv2 Flowers table.
[Siméoni et al., Appendix D.7](https://arxiv.org/html/2508.10104v1).

The official release provides a generic, non-register ViT-B/14 with roughly
86 million parameters and 768-dimensional features. Use the backbone, **not
its ImageNet classifier or a third-party Flowers-trained head**.
[Official release](https://github.com/facebookresearch/dinov2),
[model card](https://github.com/facebookresearch/dinov2/blob/main/MODEL_CARD.md).

Pretraining caveat: DINOv2 Table 15 lists Flowers' 1,020 training images as a
retrieval source for pretraining-data curation. It is not an encoder trained
only on our ten labeled photographs per class. A comparison changes architecture,
pretraining and input processing together; it cannot isolate an architecture-only
or novel-algorithm effect. [DINOv2 data construction](https://arxiv.org/pdf/2304.07193).

### 2. Exact recognizer and inputs

| Component | Proposed fixed treatment |
| --- | --- |
| Encoder | Official generic `dinov2_vitb14`, no register tokens |
| Encoder optimization | None; evaluation mode, gradients disabled throughout |
| Image view | EXIF-corrected RGB; preserve aspect ratio; resize shorter side to 448; center crop 448 × 448 |
| Resampling | torchvision bicubic resize, antialias enabled; pinned implementation/version |
| Pixel normalization | Float32 RGB /255; mean (0.485,0.456,0.406), SD (0.229,0.224,0.225) |
| Feature | `forward_features(...)["x_norm_clstoken"]`, 768 values |
| Feature normalization | Encoder's final LayerNorm only; no added L2 normalization, PCA or fitted scaler |
| Head | `W x + b`, 102 outputs; 78,438 fitted parameters including bias |
| Deployment prediction | One view, one encoder pass, one linear head, deterministic first-index argmax |

The term “normalized CLS” means the official final LayerNorm output, not an
unspecified additional normalization. No concatenated intermediate layers,
patch pooling, crop-pair search, router, reference voting or language model.

Reuse the admitted Flowers manifest and original image hashes. Include only
the official **1,020 train + 1,020 validation** records, ten images per class
in each split. Exclude every protected test payload from the run package.
No new task photographs, train/validation relabeling or test access.

Extract features once for these 2,040 unique images and retain them with IDs,
labels, image hashes, source/model/preprocessing identities and split. Feature
extraction must not receive labels as input to the encoder. Validation features
are for classifier assessment/selection, not backbone fitting or an unlabeled
teacher/student training pool.

### 3. Linear-classifier development budget

Train all seven candidates on **training features and training labels only**.
Use the objective

`mean_train[-log softmax(W x + b)[y]] + (lambda / 2) * sum(W**2)`.

Bias is not penalized. Equal class weights match the balanced training set.
The objective definition avoids ambiguity between summed and mean losses or
library-specific meanings of an inverse regularization parameter.

**Declared lambda grid:** `1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1`.

Fit each candidate from zero using float64 L-BFGS with analytic gradients and
stable log-sum-exp; use the existing SciPy implementation, with no new optimizer
dependency. Proposed settings: `maxiter=2000`, `maxfun=10000`, `ftol=1e-12`,
`gtol=1e-7`, `maxls=50`. No arbitrary weight bound or early stopping based on
validation outcomes.

A numerical iteration/evaluation limit can receive **one explicitly recorded
continuation from the same coefficients with the same objective/settings and
the same maximum budget**, without changing lambda. That is convergence work,
not another candidate or validation-driven restart. Non-finite inputs, source
conflicts or other numerical failures must be diagnosed and preserved; do not
quietly drop that candidate and call the grid complete. No automatic solver,
feature, resolution, tolerance or grid expansion.

After all seven fits converge, select by:

1. Highest validation correct count.
2. Lowest validation NLL on an exact accuracy tie.
3. Largest lambda on an exact tie in both quantities.

Retain every candidate's coefficients, convergence evidence and train/validation
predictions, not just the winner. No extra “seed” replicates of the same
deterministic fitting problem and no training-plus-validation refit in Stage 1.
The selected validation result is explicitly **development-selected**, not an
out-of-fold or untouched evaluation estimate.

### 4. Comparison and interpretation

Compare the one selected DINO recognizer against **each** retained original
Compact checkpoint from the coverage run, using exact image/hash/label joins:

| Compact seed | Selected epoch | Correct / 1,020 | Validation accuracy |
| --- | ---: | ---: | ---: |
| 17 | 19 | 883 | 86.5686% |
| 29 | 16 | 902 | **88.4314%** |
| 43 | 10 | 881 | 86.3725% |
| Mean | — | — | 87.1242% |

Primary reporting: DINO accuracy and macro recall, paired corrected/regressed
case counts and net change against all three. Explicitly emphasize the comparison
with the **strongest observed Compact, seed 29**, rather than only the mean.
Also retain per-class recall, full confusion matrices, all probabilities,
NLL/Brier and the complete regularization selection curve. No artificial
three-seed DINO mean or pooling of the same photos as independent samples.

Compact selected among 20 epochs per seed; DINO selects among seven head fits.
Both use the same validation population but **not identical selection budgets**.
Pretraining, parameter count, input resolution and number of views also differ.
This is a practical system comparison, not a matched architectural ablation.

An accuracy gain above 88.4314% is an observed development improvement over the
strongest retained Compact. Report the actual magnitude and class-level losses;
do not invent a significance claim or preannounce a target such as 99.6%.
Whether that advantage is large enough to justify teacher/student work is a
human decision from the complete accuracy–cost results, not an automatic launch.
If no clear advantage appears, report it without opening another sweep.

### 5. Runtime, reuse and cost measurement

Existing source for DINOv2 is already retained at author revision
`7764ea0f912e53c92e82eb78a2a1631e92725fc8`; its model implementation includes
`vit_base` and the final normalized CLS output. Reuse verified author source,
the Flowers train/validation package and existing audit/backup patterns where
appropriate. Do **not** reuse the tomato-adapted weights or three-class head.
The admitted local base weight is ViT-S/14, not the required ViT-B/14; substituting
it silently is forbidden. ViT-B weight acquisition/admission remains preparation
work, not completed evidence.

The official weight route is the backbone link in the author repository:
`https://dl.fbaipublicfiles.com/dinov2/dinov2_vitb14/dinov2_vitb14_pretrain.pth`.
Before execution, retain its actual size/SHA-256, source revision, model card and
license notice in a separate B/14 admission. Reuse byte-identical admitted assets
if available. An unversioned `torch.hub` pull during execution is not the plan.
No asset was downloaded during this design turn.

Proposed extraction: float32 encoder/inference mode, TF32 disabled, pinned
PyTorch scaled-dot-product-attention path without an xFormers installation,
batch 16, up to four data-loader workers and two framework CPU threads. An
OOM may receive one logged batch-only reduction to eight without changing
precision, inputs or weights. Preserve valid completed feature rows; avoid
rerunning all images or changing the scientific recipe to conceal a failure.
Actual throughput and peak memory must be observed before extrapolating timing.

Keep all real feature extraction, model/tensor readback and classifier fitting
on the authorized Linux host. Mac work remains code/generated fixtures, JSON
reporting and byte-storage custody; no real image/model execution is needed.

Measure GPU batch-one recognizer latency for **DINO and each retained Compact**
on the same host: a fixed label-independent set of the first 100 sorted training
IDs, ten warm-up examples then one timed pass, CUDA synchronization and identical
timing boundaries. Report p50/p95 forward latency, separately timed image
decode/preprocess plus inference, and peak allocated/reserved GPU memory.
Model load time is separate. Use each system's actual inference inputs (one
448 view versus ten 224 views); no accuracy-driven timing sample or model change.
These finite timing passes are measurement, not repeat training or a new search.

No claim that DINO is faster follows from “one view.” Same-host timings are
required; if unavailable, report the cost comparison missing rather than use
historical fit-duration numbers as inference latency.

Fresh instance identity, fixed spend/deadline authority and independent remote
process guards are still needed for any paid execution. A source-ready package
does not authorize Start/rental/purchase. Preserve unique features, heads,
predictions, sources, logs and receipts on the Mac; verify every file count,
size and hash before notifying exact inventory/destination and stopping the
authorized instance. Do not keep a GPU running for local report writing.

### 6. Implementation acceptance and deliverables

The intended source is an isolated Flowers DINO module in the existing worktree;
do not edit original Compact or the tomato demo. The package should expose one
bounded workflow: admit inputs/assets → extract/cache → fit seven heads → select
and compare → measure → audit/export. Extraction/cache, classifier and reporting
must be independently testable and restart-aware without duplicate scientific fits.

Before the paid run, generated tests must cover preprocessing shape/EXIF rules,
102-class label mapping, train-only objective/gradients, complete candidate
accounting, deterministic selection/ties, validation-label changes not affecting
fitted coefficients, cache/provenance rejection, exact baseline joins and failure
preservation. Validate the remote tensor/model interface on the authorized host,
not by claiming generated tests establish real compatibility or accuracy.

Deliverables after execution: the trained 102-class head and complete inference
recipe; train/validation feature cache; all seven candidate records; selected
validation predictions; paired/per-class comparisons; actual latency/memory;
an independently checked result inventory; full Markdown findings and methods.
Keep failure and numerical-continuation history visible if either occurs.

Current checklist:

- [x] Review local baseline, closed soft-fusion evidence and original sources.
- [x] Verify published task evidence and distinguish its evaluation protocol.
- [x] Specify Stage 1 without implementing or launching Stage 2.
- [x] Human review of these concrete fitting/selection/measurement choices.
- [x] Implement, generated-test and seal the source/run package and B/14 asset admission.
- [ ] Fresh bounded GPU authority and real execution, audit and preservation.

### 7. Stage 2 is a separate research proposal, not a promised contribution

If Stage 1 establishes useful local teacher performance, the later comparison
should separate supervised small-model training, ordinary output distillation,
ordinary view-matched distillation and the proposed cross-view discrimination
transfer. Student cost, image access, augmentation and optimization-selection
budget must be matched; all distillation controls must receive equivalent
teacher-view information. Training initially uses official training images only.

The same-view control must distinguish “teacher information for each view” from
the added relation/difference objective. A stronger whole-image teacher does not
by itself prove its crop predictions are useful targets. No exact new loss,
teacher-crop cache or student run is specified or authorized here.

Distillation is established work. LEAD (ICCV 2025) is a related **unsupervised,
LLM/VLM-assisted** fine-grained distillation framework, not evidence that this
specific supervised cross-view candidate is new or effective. A later novelty
review must go beyond that one citation and include view/relational distillation.
[Dong et al., official paper page](https://openaccess.thecvf.com/content/ICCV2025/html/Dong_LLM-assisted_Entropy-based_Adaptive_Distillation_for_Unsupervised_Fine-grained_Visual_Representation_Learning_ICCV_2025_paper.html).

### 8. Provenance, limits and handoff

Local evidence: [Compact methods](FLOWERS102_COVERAGE_METHODS.md),
[closed soft-fusion findings](FLOWERS102_SOFT_FUSION_FINDINGS.md), existing
DINO source admission and retained original validation prediction JSON.
Existing duplicate/candidate-overlap limitations remain; no prolonged new-data
search or post-result split repair is proposed. A final test needs a separately
frozen selection and overlap/sensitivity policy before outcomes are opened.

Rubric impact: stronger baseline selection, competent model development,
reproducibility, practical cost comparison and cautious attribution. No local
DINO Flowers result, improved teacher, novel algorithm or finished-FYP claim.

Main self-review: representation/normalization, objective scale, seven-candidate
budget, label boundary, strongest baseline, selection exposure, operational
limits and Stage 2 deferral are explicit. Existing owners remain on hold; no
replacement team or independent-person review is claimed.

Files changed this turn: this proposed specification and additive project
status/decision/next-action/contribution/weekly/owner records only. No experiment
source, data, checkpoint, demo or provider state changed; no commit/push.

Next handoff: review this Stage 1 design, then source preparation. The design
skill's approval checkpoint is why this turn does not silently implement a new
fitting recipe or launch paid compute. **This is a reviewed direction, not yet
a runnable or GPU-ready package.**

---

## FLOWERS102_DINOV2_METHODS.md — Flowers 102 frozen-DINO recognizer: methods and reproducibility

> Original path: `docs/research/FLOWERS102_DINOV2_METHODS.md`

## Flowers 102 frozen-DINO recognizer: methods and reproducibility

Completed 16 October 2026 (Shanghai). Companion: [full findings](FLOWERS102_DINOV2_FINDINGS.md).

### 1. Question and scope

Does a substantially different frozen pretrained visual representation produce
a stronger Flowers recognizer than retained original Compact under the declared
downstream train/validation protocol?

Stage 1 builds a complete alternative recognizer: one deterministic image view,
generic DINOv2 ViT-B/14 and a fitted 102-class linear classifier. It does not
train a student, fine-tune DINO, use an oracle crop, change Compact or alter the
tomato demo. The linear algorithm is established, not a novelty claim.

### 2. Data, labels and split integrity

We reused the official Flowers 102 split: **1,020 training and 1,020 validation
photographs**, ten per class in each population. All **6,149 protected test
photographs were excluded from the execution package**. Class indices are 0–101.
Training and validation were joined by exact image ID, bytes/hash and label;
no evaluation photographs were moved into training.

The earlier CPU intake had decoded all 8,189 images before these experiments.
It recorded no exact train–validation duplicates. Four same-class exact pairs
were recorded: train 7307/test 7309; validation 8077/test 8067; test 7323/test
7328; and test 7885/test 7886. Perceptual-hash screening flagged 22 candidate
pairs, including one train–validation candidate; these were not adjudicated as
confirmed duplicates. Physical-subject independence is unknown. This run did
not inspect protected-test outcomes or retrospectively remove difficult cases.
A future final-test protocol needs an overlap/sensitivity policy fixed first.
See the [historical intake](../../outputs/research_notes/2026-10-15_leaflab_flowers102_preparation.md)
and [previous methods](FLOWERS102_COVERAGE_METHODS.md).

These validation photographs are already exposed development data and select
regularization here. They cannot also be called independent final confirmation.

### 3. Encoder and deterministic input

- Official **generic DINOv2 ViT-B/14**, not tomato-adapted or a third-party
  Flowers-fine-tuned checkpoint: 12 blocks, width 768, **86,580,480 frozen
  parameters**. Strict checkpoint loading and no register tokens.
- Evaluation/inference mode with no encoder updates. FP32 encoder, TF32 off;
  no xFormers dependency. Original author positional-embedding configuration.
- Read and hash-check original bytes; apply EXIF orientation, convert to RGB,
  aspect-preserving resize to short side **448**, bicubic/antialiased, then
  center crop **448 × 448**.
- Pixels scaled to [0,1]; means `(0.485, 0.456, 0.406)`, standard deviations
  `(0.229, 0.224, 0.225)`.
- Feature: `x_norm_clstoken`, final LayerNorm CLS token, 768 dimensions. No extra
  unit normalization, feature standardization, PCA or crop search.

The once-only cache has 2,040 rows bound to model, code, recipe, image identity
and split. Extraction used batch 16, two numerical threads and synchronous
preprocessing with zero loader workers. The predeclared OOM-only reduction to
batch 8 was **not used**. Extraction completed in 49.3308 seconds. Arrays were
later retained as archive bytes on Mac, not loaded for local model execution.

### 4. Classifier objective, fitting and selection

For frozen feature `z_i`, label `y_i`, weight matrix `W` (102 × 768), and bias
`b` (102), minimize using training examples only:

\[
L(W,b)= -\frac{1}{1020}\sum_i
\log\operatorname{softmax}(Wz_i+b)_{y_i}
+\frac{\lambda}{2}\lVert W\rVert_F^2.
\]

The bias is unpenalized. There are **78,438 fitted classifier parameters**.
Each setting starts independently from zero coefficients. The seven fixed
penalties were `1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1`.

Fitting uses float64 and analytic gradients with unbounded SciPy L-BFGS-B:
`maxiter=2000`, `maxfun=10000`, `ftol=1e-12`, `gtol=1e-7`, `maxls=50`.
Validation labels never enter the objective. An iteration/evaluation limit could
receive one logged same-budget continuation. **All seven fits converged on the
first attempt**, so no continuation occurred. Larger penalties converged by
relative objective reduction; not every final gradient was below `gtol`.

After all fits, select highest validation correct count, then lowest validation
NLL, then largest penalty. Winner: index 0, lambda `1e-6`, 1,016 correct; every
other setting had 1,015. No train+validation refit, grid extension or artificial
seed repetition. All coefficients, convergence traces and train/validation
probability arrays are retained, not just the winner.

Accuracy and macro recall are accompanied by NLL and multiclass Brier score.
Macro recall averages the 102 class recalls and equals accuracy for this
balanced validation split. NLL averages negative log true-class probability;
Brier averages the sum of squared errors across all 102 class probabilities.
These are not separately validated user-facing confidence percentages.

### 5. Comparators and fairness

All three retained **original Compact** seeds 17, 29 and 43 from the completed
coverage comparison were included—not dense/coverage/gate variants. No baseline
was retrained, replaced or selected to flatter DINO. Seed 29 was strongest at
902/1,020. Checkpoint hashes and exact ID/hash/label joins were checked. Accuracy
comparison uses historical audited validation predictions; strict native
checkpoint loading was also checked for the timing pass.

Compact keeps its original ten 224-pixel views: whole photograph plus nine
detail crops, original preprocessing and equal branch fusion. Its checkpoint
was selected over 20 epochs per seed; DINO selects seven head settings.
Architecture, pretraining, processing and selection budgets differ. This is a
**practical system comparison**, not an architecture-only causal comparison or
a claim that the retained Compact recipe is its best possible recipe.

All paired corrected/regressed IDs and class counts are retained. The same
1,020 images occur in all three comparisons, not 3,060 independent cases. No
post-hoc significance claim is made from this development-selected population.

### 6. Measured latency, memory and runtime

On the same RTX 4090, all recognizers used the first **100 sorted training
image IDs**, chosen without outcome labels, at batch one after ten warm-ups.
One synchronized pass measured forward and full pipeline on the same invocation.
Full pipeline includes byte reading/hash, decode, preprocessing, CPU-to-GPU
transfer and model/head forward. Loading is measured separately. Network, UI
and service concurrency are excluded. Median and p95 are recomputed from all
100 saved observations. DINO's forward includes its float64 classifier.

Peak allocated memory is PyTorch's allocator high-water mark, not total device
memory or model-download size. Reserved memory is retained too, but depends on
allocator history. Measurements describe this host/pass, not multi-device or
cross-version training benchmarks. All four cost records appear in Findings.

Actual runtime: Python **3.11.16**, PyTorch **2.11.0+cu126**, torchvision
**0.26.0+cu126**, NumPy **1.26.4**, SciPy **1.17.1**, Pillow **12.2.0**; driver
**560.35.03**. GPU RTX 4090, 24,564 MiB; CPU Xeon E5-2680 v4. Provider displayed
14 CPU/32.1 GB RAM while cgroup limits differed; both observations remain in the
execution record. The task used two numerical threads, not host-wide resources
as an entitlement.

### 7. Execution and honest failure history

Times below are UTC on **15 October 2026**; Shanghai is eight hours later.

| Event | Observed time |
| --- | --- |
| Original provider start | 16:27:12.978678 |
| Guarded setup issued | 16:35:12 |
| Setup clean completion | 16:39:23 |
| Sole outer run release | 16:40:32 |
| Sole native worker release | 16:40:36 |
| Run and final audit clean completion | 16:42:10.908 |
| Mac member-by-member readback | 16:51:48 |
| Single authorized Stop submitted | 16:52, minute precision |
| Refreshed provider Exited/Stopped | 16:53, minute precision |

No OOM, optimizer continuation, hidden native retry, model substitution or
scientific change occurred. Worker summary elapsed was 76.78 seconds, excluding
setup, final audit and backup. Supervisor exit was zero after the audit.
Independent OS timeouts bounded the original approved execution window;
scheduled checks were not the only safety control.

One read-only status SSH connection hung; a bounded read succeeded and the
exact owned local client was reaped. An initial small receipt transfer used
unsupported brace expansion and failed; a bounded root-JSON transfer succeeded.
Neither repeated native work. Final archive transfer was unusually slow; the
alternate relay failed before identity. Main retained the 9,139,200-byte prefix,
terminated only exact owned local transfer clients, fetched four disjoint
remaining byte ranges, and reconstructed the exact archive. Every full/member
hash passed. Network root cause remains unknown; no system-network settings or
credentials changed. This recovery and its partial files remain recorded.

### 8. Audit, backup and compute Stop

Before execution, **55 generated/affected tests passed** in 16.59 seconds and
the input package passed member-by-member readback. These completed checks were
not replayed or substituted for real native results.

The remote audit independently reconstructs all seven heads' probabilities from
features/coefficients and checks selection, all class metrics, paired comparisons,
native checkpoint provenance and timing. It confirms 2,040 features, seven heads,
three comparisons and four cost records; no test access.

After all owned live groups were independently absent, one preservation operation
archived unique artifacts, source, operators, logs, authority and control history.
Destination readback on Mac verified **213 payload files / 214 archive members**,
**35,947,250 raw bytes**, **23,645,466 compressed bytes**, and every member SHA.
Archive SHA-256:
`8c007f06449801752234514a3f7f92f9049007446e869e9dc8a388ebfa0cc060`.

The archive includes features, heads, predictions, predictor, source and logs;
public data/backbone/runtime were not redundantly copied. Required input/model
bytes are already in the prepared local kit. Seventy-six readable files were
extracted. Mac result work used bytes and JSON only—no real image, model or
tensor execution.

A separate standard-library JSON check recalculated all 1,020 selected rows,
metrics, three paired joins/case lists, per-class counts, seven setting records
and four timing percentiles. It passed. This is separate arithmetic, **not an
independent-person review**.

The human received exact instance/inventory/destination/readback notification
before Stop. Main submitted **one Stop** for **56122874**, reloaded the provider
page, and verified **Current: Exited / Intended: Stopped**, host 97910, machine
29430. No Destroy or other-host action. Stopped overlay is not permanent backup
or guaranteed restart. Reports were written locally after compute was off.

### 9. Integrity and reproduction evidence

| Artifact | SHA-256 or source revision |
| --- | --- |
| Official DINO author revision | `7764ea0f912e53c92e82eb78a2a1631e92725fc8` |
| Generic B/14 weights, 346,378,731 bytes | `0b8b82f85de91b424aded121c7e1dcc2b7bc6d0adeea651bf73a13307fad8c73` |
| Package inventory | `579dbb1db2a40c1c94d918337f89e5fc9c7f5559ecb567727404b19de0bf4374` |
| Train/validation manifest | `ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de` |
| Compact 17 checkpoint | `cacd4e074daa2130d31897a599ef046a1177b3a197e26890952b94c744676fb8` |
| Compact 29 checkpoint | `9fae664099b34893e1ef75f717c857f24e7a48db4b487dd22f34dff2a645c0ec` |
| Compact 43 checkpoint | `bb99ef71e4c49982f11fbc5551b4acae7327436a06b9792c01e710f1043e264f` |

Hashes are byte-integrity records, not publisher signatures. Author license/source
are retained. The [readiness record](FLOWERS102_DINOV2_READINESS.md) links the
portable kit/run guide. Its pre-execution pending statements are historical;
the completion addendum and this record govern.

- [Sealed scientific source](../../outputs/flowers102/dinov2_20261015/package-v1/code/experiments/flowers102_dino/):
  `core.py` (fitting/metrics), `native.py` (image/model/timing), `cache.py` (bound
  features), `run.py` (queue), `audit.py` (reconstruction), `launch.py` (guard),
  `assets.py`/`package.py` (integrity), `report.py` (JSON-only Markdown).
- [Retained run JSON](../../outputs/preservation/flowers102_dinov2_56122874_20261016/retained/run1/run/).
- [Complete output archive](../../outputs/preservation/flowers102_dinov2_56122874_20261016/results-final1.tar.gz).
- [Mac receipt](../../outputs/preservation/flowers102_dinov2_56122874_20261016/mac-readback.json)
  and [Stop evidence](../../outputs/preservation/flowers102_dinov2_56122874_20261016/provider-stop.json).
- [Local JSON-check source](../../outputs/flowers102/dinov2_56122874_20261016/verify_report_json.py)
  and [readback](../../outputs/flowers102/dinov2_56122874_20261016/report-json-readback.json).
- [Actual execution history](../../outputs/research_notes/2026-10-16_flowers102_dinov2_execution.md).

### 10. Attribution, limits and next handoff

[DINOv2](https://arxiv.org/pdf/2304.07193) and its [official release](https://github.com/facebookresearch/dinov2)
supply the representation. [SimCLR Appendix B.8](https://arxiv.org/pdf/2002.05709)
documents frozen-feature transfer evaluation; this train-only fit/validation
report is not an exact reproduction of its refit/test protocol. Published
Flowers results motivate the approach, not an expected-gain calculation.
DINOv2 curation used Flowers training images for pretraining-data retrieval;
broad pretraining is not learning a representation from 1,020 labels alone.

This result supports a stronger development recognizer and prospective teacher,
not a new classifier algorithm, protected-test success, distillation gain,
calibrated real-world reliability or finished FYP. Original Compact, previous
negative studies and tomato demo stay unchanged. No automatic promotion,
follow-on study or test release.

Rubric relevance: baseline strength, implementation depth, reproducibility,
critical evaluation and attribution. Main performed source/result self-review;
human academic and submission review remains required. This handoff adds the
methods/findings, receipts and JSON check and updates project records without
changing sealed scientific source. Next handoff is review of these measured
results before defining a separate student-transfer study.

---

## FLOWERS102_COVERAGE_PROPOSAL_REVIEW.md — Coverage-aware Compact: ZIP review and proposed next build

> Original path: `docs/research/FLOWERS102_COVERAGE_PROPOSAL_REVIEW.md`

## Coverage-aware Compact: ZIP review and proposed next build

**Later15October update:** the supplied v2 repairs were verified and the isolated
source design below is now implemented/generated-tested. See the
[new checkpoint](../../outputs/research_notes/2026-10-15_leaflab_coverage_source_integration.md).
The original review/failures below are preserved history, not current open defects.

15 October 2026. Main-only source/mathematical review; no model or GPU execution.

**Recommendation:** develop the dense coverage-aware candidate as an isolated
experimental module, keeping original full Compact unchanged. The supplied
mathematics is a valid starting point. The package is a research prototype,
not a ready training package or evidence of improved recognition.

### What was verified

The original ZIP and all five members are preserved in
[research intake](../../outputs/research_intake/2026-10-15_finegrained_proposal/).
ZIP: 12,887 bytes; SHA256
`f736a8f17ca7d2d66f3afbd57572eedfc019b89843d3028a5575ef3c31c786c0`.
All member CRCs/sizes and the four payload hashes in its manifest passed.
There were no duplicate names, traversal paths, links or encrypted members.
Five extracted files total 29,633 bytes. The supplied files remain unchanged.

The unmodified NumPy checker ran successfully in a separate reproduction folder.
Its [new output](../../outputs/research_intake/2026-10-15_finegrained_proposal/reproduction/synthetic_math_checks.json)
records 100 randomized arrangements:

| Check | Maximum absolute error |
|---|---:|
| Geometric weight sum equals union area | 3.33e-16 |
| Density–evidence covariance identity | 8.33e-16 |
| Permutation invariance | 4.44e-16 |

The duplicate-region example also reproduces. Crucially, so does the supplied
counterexample: duplicating one of two conflicting, co-located observations
changes corrected pooling from 0 to 1/3. **Universal duplicate invariance is
not established and must not be claimed.** The covariance identity describes
score differences; it does not prove that either prediction is more accurate.

### Concrete corrections before integration

1. **Numerical diagnostic:** on disjoint half-image boxes, scores `[0,-1000]`
   and values `[1,-1]`, ordinary/corrected pooling both return 1, but the
   covariance diagnostic returns NaN. Global exponent scaling underflows the
   low-score region, producing a local 0/0. Implement attention in log space;
   compute the diagnostic with stable local normalization or equivalent
   weighted moments, not an arbitrary epsilon that changes the operator.
2. **Input validation:** `arrangement(np.empty((0,4)))` is accepted and returns
   malformed empty arrays despite its advertised nonempty contract. Explicitly
   reject empty/degenerate inputs and bound support/arrangement sizes.
3. **Actual crop coordinates:** Compact uses floor/ceil pixel crop bounds after
   EXIF orientation. Derive supports from those bounds, not just nominal
   normalized boxes. Cache by actual dimensions, layout and feature-grid shape.
   The rectangles are assigned sampling supports, not exact CNN receptive fields.
4. **Keep learned position in the core experiment.** The pasted proposal makes
   it condition E; ZIP section 8 calls it additional. Follow the stronger
   five-condition design. Otherwise a fixed positional preference could explain
   the alleged geometric benefit.
5. **Do not reinterpret old heads as trained dense heads.** Current Compact
   applies nonlinear detail heads after spatial average pooling. Applying them
   at each spatial location changes the computation. A frozen dense probe can
   inspect that new computation, but is not the original model's recovered
   behavior or a substitute for matched training.

Additional geometry-only checks used generated coordinates, not photographs.
For nine nominal half-width crops with a proposed 7×7 grid per crop, all 441
weights are positive, sum to 1 and have a maximum/minimum ratio of 4. An example
fixed permutation (seed 20261015) changes 310 weight locations while preserving
the multiset. Thus scrambling is a meaningful control on this layout.
Generated 301×227 pixel-rounded bounds give ratio 4.12989 and maximum absolute
weight difference 0.000134379 versus nominal geometry. These are geometry
calculations, not measured CNN feature shapes, inference latency or accuracy.

### Proposed source-only build

Use a separate `experiments/flowers102_coverage/` module. Preserve original
Compact, all existing checkpoints/results, tomato demo and protected test data.

- Keep the same overview plus nine 224-pixel detail crops, MobileNetV3 Small
  backbone family, class labels, loss and final 50:50 probability fusion.
- Retain detail maps before global pooling; assert the actual grid shape.
  Share the same feature/value/attention heads and initial shared parameters
  across the dense conditions. The overview remains globally pooled.
- Compute positive coverage weights from the assigned supports and apply
  `softmax(attention + log(weight))` across spatial descriptors, per class.
- Precompute/cache geometry outside the training step. No new crop selector,
  teacher, retrieval system, loss, extra images or adaptive fusion gate.
- Add generated geometry, extreme-score, gradient, checkpoint and control-
  identity tests. No real feature extraction is part of local source checks.

| Condition | Purpose |
|---|---|
| A: original full Compact | Baseline the candidate must beat |
| B: dense ordinary attention | Isolate access to spatial descriptors |
| C: B + aligned coverage weights | Proposed correction |
| D: B + fixed scrambled weights | Test meaningful geometric alignment |
| E: B + learned positional bias | Test an ordinary positional-prior explanation |

Proposed concrete E: one zero-initialized scalar per spatial slot, shared across
classes, added to attention; disclose its extra parameters. Proposed D: one
fixed seed-20261015 permutation in crop/row/column order, independent of training
seeds, applied to each image's actual weight vector. Assert that it changes the
weights. These are prospective defaults for review, not selected from outcomes.

Keep seeds 17/29/43, original training/validation roles and matched optimization.
Reuse original A only if its initialization/training/selection protocol matches;
otherwise it needs a matched rerun. Never compare extra candidate training only
against an older, less-trained baseline. B–E should start with identical shared
parameter values, not merely rely on equal seed numbers after different RNG calls.
Record extra spatial-head cost; equal view count does not establish equal compute.

Alternative choices considered: crop-level weights are simpler but cannot account
for partial spatial overlap; adaptive branch fusion addresses a different
question and is already well represented in prior work. Dense aggregation with
the controls above is the recommended focused implementation.

### What would justify the contribution

Primary objective: native-layout recognition accuracy above matched full Compact.
To attribute the gain to coverage alignment, C must also improve beyond B, D and
E across the declared seeds. Report paired corrections/harms, per-class outcomes
and compute. If B explains the gain, credit dense features; if E is sufficient,
do not claim a distinctive geometric advantage.

Existing 1,020 validation images are development data, already used for checkpoint
selection and case inspection. The same images across three seeds are not 3,060
independent examples. Keep all 6,149 test outcomes protected; freeze the method,
selection and duplicate policy before final confirmation. Retain known overlap
limitations. Low-shot expansions and Aircraft remain later proposals, not queued
work or automatic acquisitions.

The saved Compact outputs contain branch scores and nine-crop attention, **not
dense spatial maps or dense attention**. A real fixed-feature mechanism screen
therefore needs separately authorized extraction. Exact-copy interventions and
new crop-layout inputs are different experiments; the latter also change visual
context/resampling. Neither lower flip rates nor a synthetic example establishes
an accuracy gain.

### Attribution and novelty boundary

Attention aggregation is established in [Ilse et al., ICML 2018](https://proceedings.mlr.press/v80/ilse18a.html).
Frequent-descriptor dominance was addressed by [Generalized Max Pooling](https://arxiv.org/abs/1406.0312).
Quadrature weights inside attention already appear in [Attention on the Sphere](https://arxiv.org/abs/2505.11157).
The retrieved publisher abstract for [MSAF-Net](https://www.mdpi.com/2076-3417/16/19/9840)
also explicitly describes an image-conditioned fusion gate; its early-access
page is dated 4 October 2026. These primary-source checks support the proposal's
caution about broad novelty claims, not an exhaustive equivalence/prior-art review.

The potential contribution is a demonstrated crop-density limitation, a carefully
attributed treatment, and recognition gains surviving the controls—not invention
of attention, integration weights or a universal invariance theorem.

### Handoff and limits

- **Status:** ZIP intake and Main mathematical/source review complete; production
  implementation, training, real mechanism results and run readiness are pending.
- **Rubric:** technical reasoning, experimental design, reproducibility and honest
  attribution. No grade, publication, firstness or performance guarantee.
- **Self-review:** checked equations against code, reproduced successes and two
  edge failures, reconciled the positional-control conflict and actual crop
  rounding. This is Main's review, not separate-person approval.
- **Files changed:** preserved intake/reproduction files; this review; current
  status, next actions, decisions, contribution and weekly records. No Compact,
  training, demo or checkpoint files changed.
- **Next handoff:** approve the source-only implementation contract above, then
  build/test the isolated module and freeze a bounded run package. GPU execution
  remains a separate decision. The design-review workflow pauses implementation
  at that approval boundary; it does not block the completed ZIP review.

---

## FLOWERS102_COVERAGE_METHODS.md — How the Flowers 102 coverage comparison was run

> Original path: `docs/research/FLOWERS102_COVERAGE_METHODS.md`

## How the Flowers 102 coverage comparison was run

15 October 2026 · Task `leaflab_flowers102_coverage_v1`

This document records the completed experiment, not a proposed run. For the outcome and every fit, see [Findings](FLOWERS102_COVERAGE_FINDINGS.md). **Aligned coverage averaged 84.84% validation accuracy versus 87.12% for original Compact; the proposed improvement was not supported.**

### 1. Research question and scope

Does explicitly accounting for overlap among detail-crop spatial supports improve flower recognition beyond original full Compact, ordinary dense attention, shuffled geometry and learned positional preference?

The intervention was confined to detail aggregation. The whole photograph, crop layout, pretrained backbone family, supervised labels, training loss and final overview/detail fusion remained fixed. No Qwen model, teacher, crop selector, new dataset, augmentation policy or additional objective was introduced. The existing tomato demo and earlier experiments remained unchanged.

The five conditions and three seeds were fixed before this run. All 15 fits were completed; no condition was removed or replaced after seeing its score.

### 2. Data and evaluation roles

| Item | Actual treatment |
| --- | --- |
| Dataset | Oxford Flowers 102, existing verified local intake |
| Classes | 102; model labels 0–101 map to official IDs 1–102 |
| Training | Official 1,020 images, ten per class |
| Validation | Official 1,020 images, ten per class |
| Test | Official 6,149 images; zero test payloads in the GPU package |
| Labels/splits | Official assignments preserved; no outcome-driven relabeling or removal |
| Checkpoint selection | Highest validation accuracy, earliest epoch on a tie |
| Reported population | The same 1,020 validation image IDs across all arms and seeds |

Each training read checked the image's expected byte count and SHA-256 against the admitted manifest. Prediction records bind image ID, original image hash, class, split, geometry and checkpoint identity. These joins prevent accidental comparison of different image sets.

The earlier CPU intake checked all 8,189 images for decoding and duplicate candidates. That historical preparation did not use model predictions. This training package included only train/validation payloads; this comparison performed no test inference, test tuning or test case inspection.

#### Existing data-quality limitations

The prior intake recorded four same-class exact duplicate pairs: train image 7307/test 7309; validation 8077/test 8067; test 7323/test 7328; and test 7885/test 7886. There were **no exact train–validation duplicates**. Perceptual-hash screening also flagged 22 candidate pairs, including one train–validation candidate; these were not adjudicated as confirmed duplicates. Physical-subject independence and overlap with pretraining data remain unknown.

These limitations were disclosed, not repaired after observing accuracy. The official split stayed intact. A future final-test protocol needs a frozen overlap/sensitivity policy before accessing outcomes. See the [original intake record](../../outputs/research_notes/2026-10-15_leaflab_flowers102_preparation.md) for source attribution and screening details.

### 3. Image inputs and geometry

Every image produced ten views:

1. The entire photograph.
2. Nine overlapping rectangular detail crops: horizontal and vertical starting positions each in `{0, 0.25, 0.5}`, with nominal width and height `0.5` of the image.

The renderer applies EXIF orientation, converts to RGB, then uses the actual oriented width and height. Left/top crop coordinates are rounded down and right/bottom coordinates rounded up. Every view is resized to **224 × 224** with bilinear interpolation, scaled to `[0,1]`, and normalized using means `(0.485, 0.456, 0.406)` and standard deviations `(0.229, 0.224, 0.225)`.

The feature grid was measured from the encoder rather than assumed. It was **7 × 7**, with 576 channels. The dense variants therefore aggregate **9 × 7 × 7 = 441 detail descriptors**. Original Compact aggregates nine descriptors after spatial average pooling within each crop.

For coverage calculations, each crop's actual integer pixel rectangle is partitioned into a continuous 7 × 7 grid and mapped back to normalized image coordinates. The resulting rectangles are **assigned sampling supports, not exact CNN receptive fields**. Receptive fields can extend beyond a cell; the method does not claim to measure their actual overlap.

Geometry is cached outside the model forward pass, keyed by oriented image dimensions, integer crop bounds and measured grid. Rounded geometry can differ slightly between image sizes. The geometry cache is bounded; it does not use image labels or validation outcomes.

### 4. Model and five aggregation conditions

The Flowers model reuses the Compact architecture pattern with an **ImageNet-pretrained MobileNetV3 Small** encoder and fresh 102-class heads. It does not reuse a trained tomato disease classifier.

The overview head is `576 → 128 → 102` with SiLU. The detail feature head is `576 → 128` with SiLU; separate linear heads produce 102 classwise attention scores and 102 classwise values. The encoder is shared between views.

#### A — Original full Compact

Each detail crop's 7 × 7 map is globally averaged before the nonlinear detail feature head. For class `c`, attention normalizes over the nine crop descriptors, and the detail logit is their attention-weighted value sum.

This is the unchanged original full-Compact computation and the baseline the candidate must beat.

#### B — Dense ordinary attention

The same nonlinear feature, score and value heads are instead applied pointwise to all 441 detail descriptors. For slot `i` and class `c`, let the outputs be score `a_ic` and value `v_ic`:

\[
\alpha_{ic}=\frac{\exp(a_{ic})}{\sum_j\exp(a_{jc})},\qquad
z_c=\sum_i\alpha_{ic}v_{ic}.
\]

Changing the order of spatial pooling and nonlinear heads changes the computation. B is therefore a newly trained dense model, not a claim to have recovered hidden spatial behavior from the original model.

#### C — Aligned coverage weighting

For assigned support rectangle `R_i`, define its uniform sampling density and total density:

\[
d_i(u)=\frac{\mathbf{1}[u\in R_i]}{|R_i|},\qquad
D(u)=\sum_j d_j(u).
\]

The fixed weight assigned to descriptor `i` is:

\[
w_i=\int_{\cup_j R_j}\frac{d_i(u)}{D(u)}\,du.
\]

Weights are computed by an axis-aligned rectangular arrangement: densities are constant within each arrangement cell, so the implementation sums cell area multiplied by the local normalized density share. Computation uses stable float64 geometry arithmetic; positive finite weights are required, with no arbitrary epsilon repair. Their sum equals the union area up to numerical rounding.

The attention becomes:

\[
\alpha^{C}_{ic}
=\frac{w_i\exp(a_{ic})}{\sum_j w_j\exp(a_{jc})}
=\operatorname{softmax}_i(a_{ic}+\log w_i),\qquad
z^{C}_c=\sum_i\alpha^{C}_{ic}v_{ic}.
\]

The prior is shared across classes and depends on geometry, not disease/flower labels or learned image content. Its purpose is to test whether this particular coverage correction provides a useful recognition prior.

#### D — Shuffled coverage

D uses the same positive weight multiset as C but permutes its positions with one fixed permutation, generated using seed **20261015** in crop/row/column order. This permutation is independent of training seeds 17/29/43 and is checked to change each image's weight assignment. All other dense computations are unchanged.

This tests whether aligning weights to the actual geometry is useful, rather than merely imposing some fixed nonuniform positional preference.

#### E — Learned positional bias

E uses ordinary dense scores plus a trainable scalar `b_i` for each of the 441 slots:

\[
\alpha^{E}_{ic}=\operatorname{softmax}_i(a_{ic}+b_i).
\]

The bias is shared across classes, initialized to zero, and receives the same learning rate and weight decay as other head parameters. It adds **441 trainable parameters**.

For any fixed geometry, setting `b_i = log(w_i)` represents C's attention prior. This is why E is an important control against a claim of unique expressivity. A single shared bias need not exactly match every image's slightly different pixel-rounded weights; the implementation retains those actual geometry differences.

#### Numerical and mathematical limits

Attention scores are centered before adding geometry or position, then pooled using stable softmax. Training used float32. Generated numerical tests support the implemented formula, not a claim of universal duplicate invariance or improved classification. The supplied counterexample to universal duplicate invariance remains acknowledged. The coverage supports are not exact receptive fields, and a valid weighting identity does not prove that its output is more accurate.

### 5. What was matched during training

| Setting | Frozen value |
| --- | --- |
| Conditions × seeds | A–E × 17, 29, 43 = 15 fresh fits |
| Initialization | One shared initial model state per seed, copied across A–E |
| Optimizer | Fresh AdamW for every fit |
| Head / trainable encoder learning rates | 0.001 / 0.0001 |
| Weight decay | 0.0001 |
| Trainable encoder blocks | MobileNet feature blocks 8 onward |
| BatchNorm running statistics | Frozen in every condition |
| Epochs / batch size | 20 / 12 |
| Updates | 85 per epoch; 1,700 per fit |
| Training image presentations | 20,400 per fit; 306,000 over all 15 fits |
| Data order | Same seeded training order within each seed; checked by epoch hashes |
| Precision | Float32; TF32 disabled |
| Augmentation | None beyond the original fixed views and normalization |
| Data loading | Four workers, pinned memory, two framework CPU threads |
| Selection | Earliest maximum validation accuracy among 20 epochs |

A–D each have **1,114,194 total / 953,474 trainable parameters**. E has **1,114,635 total / 953,915 trainable parameters**. Matching parameter values and update budgets does not make the computations identical: A pools spatially before the detail heads, while B–E apply those heads at 441 positions. E's extra parameters are explicitly counted.

Each fit reset its optimizer, framework RNGs and loader generators. Checkpoints record shared-initialization digests, training-order hashes, selected epoch, source/input bindings and actual grid shape. The audit checked these matches rather than relying only on equal seed names.

### 6. Loss, prediction and checkpoint selection

The unchanged training loss is:

\[
\mathcal{L}=\tfrac12\operatorname{CE}(z^{overview},y)
+\tfrac12\operatorname{CE}(z^{detail},y).
\]

Prediction uses fixed equal probability fusion:

\[
p=\tfrac12\operatorname{softmax}(z^{overview})
+\tfrac12\operatorname{softmax}(z^{detail}),\qquad
\hat y=\arg\max_c p_c.
\]

There is no calibrated confidence claim, learned fusion gate, class-score offset or label-informed crop selection. Validation ran after every epoch. The first strictly highest accuracy checkpoint was saved as `selected.pt`; `last.pt` retained the epoch-20 model plus optimizer, CPU/CUDA/loader RNG states and history. No partial-run stitching or automatic retry was used.

Selected validation prediction files retain all 102 overview/detail logits and fused probabilities, plus attention and values for the **predicted class only**. They do not retain all 102 classes' full spatial attention tensors. The audit reconstructs fusion and the saved predicted-class pooling without claiming a new inference run.

### 7. Measurement and reporting calculations

Accuracy is correct predictions divided by 1,020. Class recall is correct predictions in that class divided by ten. Macro recall averages the 102 class recalls. Equal class supports make accuracy and macro recall numerically equivalent here.

Condition means are arithmetic means across the three seeds. Reported seed standard deviations use the sample denominator `n−1`. They describe observed seed variability, not uncertainty from three independent datasets.

For each seed and control, C's correction count is `control wrong AND C correct`; its regression count is `control correct AND C wrong`. Their difference must equal C's correct-count advantage, and dividing by 1,020 gives the accuracy difference. Joins require identical image IDs, hashes and labels.

Class-level summaries average recall across seeds. Tables of largest class changes are descriptive selections made after seeing results; they are not new confirmatory hypotheses. The report performs no bootstrap, significance test, sweep, model execution, image review or relabeling.

All reporting arithmetic is reproduced by the [JSON-only analysis script](../../outputs/flowers102/coverage_56068662_20261015/analyze_results.py). Its [output](../../outputs/flowers102/coverage_56068662_20261015/findings-analysis.json) includes source-JSON hashes, every fit, all pairwise case IDs and all 102 class summaries. It reads retained predictions; it does not load checkpoint tensors or decode images.

### 8. Actual execution and resource observations

The sole run used **RTX 4090 instance 56068662**, with 24 GB-class VRAM and 50 GB provisioned storage. Source, data and initializer were packaged before execution. No new public image/model acquisition occurred on this instance.

Runtime: Python **3.11.15**, PyTorch **2.11.0+cu128**, torchvision **0.26.0+cu128**, CUDA **12.8**, cuDNN runtime code **91900**, NumPy **1.26.4**, Pillow **12.2.0**, SciPy **1.17.1**, driver **580.159.03**. The retained inventory contains the exact installed package list.

| Event | Actual record, UTC on 15 October |
| --- | --- |
| Sole training release | 08:46:03 |
| Worker finished, exit 0 | 10:07:28 |
| Native audit completed | 10:07:51 |
| Mac full byte/JSON verification | 10:13:22 |
| Exact provider Exited / Stopped confirmed | By 10:14:46 |

The sum of recorded fit elapsed times is **4,871.98 seconds**. Setup previously completed once in **66.10 seconds**. Independent OS timeouts bounded the worker and audit against the original, nonrenewing resource window. No timeout fired during this completed run; no fit needed a retry.

| Condition | Mean fit seconds | Peak PyTorch allocated memory |
| --- | ---: | ---: |
| A — Original | 318.49 | 588.10 MiB |
| B — Dense | 324.44 | 615.15 MiB |
| C — Coverage | 327.41 | 615.20 MiB |
| D — Shuffled | 326.47 | 615.20 MiB |
| E — Position | 327.19 | 615.16 MiB |

These are observed end-to-end fit measurements, including data loading, validation and checkpoint work. They are not isolated inference latency, proof of maximal GPU utilization, or a fair cross-version hardware benchmark. Single utilization snapshots were not interpreted as stalls; actual epoch progress established continued work.

### 9. Verification, backup and exact Stop

Before release, the affected generated suite had **51 passing checks** and the sealed package passed complete byte readback. Those prior source tests were not replayed during this completed run and are not substituted for native results.

After training, the existing audit verified:

- Exactly all five conditions and all three seeds, with no missing or duplicate fit.
- Twenty epochs, 1,700 updates and 20,400 training presentations per fit.
- Input/label/split/geometry joins, probability fusion and saved predicted-class pooling.
- Recomputed accuracy, class metrics, earliest checkpoint selection and cross-arm initialization/order matches.
- Both selected and last checkpoint hashes; native tensor keys, shapes, dtypes and finiteness.
- Model metadata, fixed permutation, optimizer treatment and last-checkpoint RNG/history records.

The worker exited cleanly. Main independently confirmed the released processes and owned groups were absent. The one-shot preservation operator then assembled **124 payload files**, totaling **739,854,726 raw bytes**, into an archive of **394,581,347 bytes** with **125 members** including its inventory.

Archive SHA-256:

```text
4e93a5709cb03429d0c6e3febe410e69fb51af1e4f7e97379b404ecc5eee63b7
```

Destination: `outputs/preservation/flowers102_coverage_56068662_20261015/` in this project. It includes the archive, safely extracted retained files, remote readback, local readback and exact Stop record. Both archive members and extracted files were checked for every count, size and hash. The Mac independently recomputed JSON metrics and compared them with the retained native audit. Real checkpoint tensors were loaded only on the remote Linux instance.

The backup covers unique results, selected/last models, optimizer/RNG state, predictions, histories, logs, sources and operator controls. It deliberately excludes the already-retained input package, public pretrained initializer, installed runtime and caches. Those exclusions are not missing experimental results.

After the user was notified of exact instance, inventory, destination and successful readback, Main submitted **one Stop** through the authenticated Vast console. A separate page reload and expanded exact-instance card confirmed **Current Status: Exited / Intended Status: Stopped**. No Destroy, restart, other-host operation or credential transfer occurred. A stopped provider disk is not the backup; verified Mac custody is.

### 10. Source provenance and reproduction

Use the retained executed source rather than assuming a later working-tree version is identical:

- [Executed source directory](../../outputs/preservation/flowers102_coverage_56068662_20261015/retained/source/)
- `experiments/flowers102/model.py`: unchanged original model, views and loss.
- `experiments/flowers102_coverage/coverage_math.py`: preserved supplied v2 numerical reference.
- `views.py`, `pooling.py`, `model.py`: actual geometry joins, stable pooling and A–E definitions.
- `run.py`, `audit.py`, `package.py`, `launch.py`: fixed queue, accounting, audits and bounded release.
- [Executed recipe](../../outputs/preservation/flowers102_coverage_56068662_20261015/retained/run1/run/recipe.json) and [runtime/input binding](../../outputs/preservation/flowers102_coverage_56068662_20261015/retained/run1/run/binding.json).
- [Preparation and generated verification](../../outputs/research_notes/2026-10-15_leaflab_coverage_run_preparation.md).
- [Supplied-proposal review, prior-art references and mathematical limitations](FLOWERS102_COVERAGE_PROPOSAL_REVIEW.md).

Key scientific identities:

| Artifact | SHA-256 |
| --- | --- |
| Executed input/source archive | `0e53a83b6ab132985eb99ec2b4ed3f00741491b3857ae29f26862456a29cea61` |
| Package inventory | `a223be56397335b296f124763fda601e23c5b286f0e737615f18c2689bd1b574` |
| Input manifest | `ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de` |
| MobileNet initializer | `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f` |
| Original Compact source | `d588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1` |
| Supplied v2 mathematics | `63b1bf6438053058b47a7a2c75c1819d0afb17c221353b904349a35b1e6eac12` |

The proposal and v2 reference were supplied by the user and are preserved with attribution. This work integrated and tested that proposal; it does not claim invention of attention, integration weights, positional priors or a universally invariant algorithm. Main performed source/result self-review, not independent-person peer review. No publication-firstness, grade or institutional approval claim is made.

### 11. Handoff

The completed evidence supports retaining original full Compact and rejecting promotion of this coverage variant. It does not authorize another GPU run or opening the test set. The next action is human review of [Findings](FLOWERS102_COVERAGE_FINDINGS.md), not an automatic new experiment.

Affected rubric criteria: methodology and controls, implementation depth, evaluation and discussion, reproducibility, attribution. Files changed for this closeout: the two requested reports, reporting script/output, custody/Stop receipts and compact project records. Trained source/results, original tomato demo, prior experiment records and test access policy are unchanged. Self-review checks numerical agreement, all-seed coverage, negative outcomes, provenance and the distinction between implementation success and contribution success.

---

## FLOWERS102_SOFT_FUSION_PILOT_SPEC.md — Flowers 102: one frozen-branch soft-fusion pilot

> Original path: `docs/research/FLOWERS102_SOFT_FUSION_PILOT_SPEC.md`

## Flowers 102: one frozen-branch soft-fusion pilot

15 October 2026 · Proposed protocol v1 for review · No fitting performed

### Decision and scope

**Preserve original full Compact and test only its probability-level combination.** Keep the trained encoder, overview head, pooled-crop detail pathway, ten input views, three retained checkpoints and all recognition parameters unchanged. Coverage remains closed. This is one small saved-score development experiment, not another representation-training campaign or a claimed new algorithm.

Question: **can a small automatic mixing rule correct more baseline errors than it creates, beyond simpler global calibration?** The proposal targets the observed correct-branch/lost-final pattern without claiming to solve all joint branch failures.

This document specifies the next experiment; it does not authorize or report execution. No CPU gate has been fitted, no model/image loaded, no test outcome opened and no GPU restarted. The next review is of this fixed protocol, not another descriptive audit.

### 1. Evidence and alternatives considered

The [saved-logit audit](FLOWERS102_COVERAGE_BRANCH_FINDINGS.md) found 112 correct-branch/lost-final records, 402 successes with exactly one correct branch, six successes with both branch top labels wrong, 282 joint failures and 2,258 all-correct records. These sum to 3,060 evaluations of the same 1,020 photographs across three seeds.

Three possible scopes were considered:

1. **Only fit a global weight:** simplest, but cannot answer whether per-image adaptation adds value. Retain it as a control.
2. **The four-condition saved-score pilot below — recommended:** tests one small gate against equal fusion, a fitted weight and temperature calibration, without additional image-model inference.
3. **Retrain recognition or stack a gate on calibrated branches:** larger or additional candidate families; excluded from this pilot. The existing evidence does not justify reopening representation changes.

The calculated “correct all 112 without any damage” scenario is not a target, prediction or attainable ceiling. No fitting uses the identities of those 112 cases.

### 2. Exact input contract

Use only `original-17`, `original-29` and `original-43` from the completed coverage run's retained `run1/run/` directory. Their selected epochs are 19, 16 and 10. They are the fresh matched A fits, not dense controls, seed ensembles, last-epoch substitutes or newly selected checkpoints.

For each of the three checkpoints, consume the existing 1,020 validation records containing image ID/hash, label, 102 overview logits, 102 detail logits and saved final probabilities. Preserve the original JSON and custody inventory. Verify source bytes against that inventory before a run. Checkpoint files remain unopened storage; their identities are checked using retained receipts.

Let `u` and `v` be the overview and detail logit vectors. Use stable float64 numerical calculations on saved values:

- `p = softmax(u)` and `q = softmax(v)`.
- Baseline `r0 = (p + q) / 2` must reconstruct the saved probabilities within the existing tolerance and reproduce **every saved final top label**. A mismatch is a terminal input failure, not a tolerance-adjustment opportunity.
- Predictions use deterministic first-index argmax for exact ties. All probabilities must be finite and normalized.
- Only the saved label is the fitting target; class IDs, filenames, image IDs, seed IDs, correctness flags and case-group labels are never gate features.

No new photographs, crop rendering, spatial-attention reconstruction, downloads or backbone forward passes are required. In particular, the retained predicted-class attention does not authorize analysis of unavailable rival-class spatial maps.

### 3. Four conditions, one fixed family

Here `sigmoid(a) = 1 / (1 + exp(-a))`. Every method returns a full 102-class probability distribution, never merely a chosen branch's top label.

| ID | Condition | Formula | Fitted parameters per checkpoint/fold |
| --- | --- | --- | ---: |
| F0 | Original equal fusion | `r = 0.5 p + 0.5 q` | 0 |
| F1 | Global weight | `r = sigmoid(a) p + (1-sigmoid(a)) q` | 1 |
| F2 | Temperatures + global weight | `r = sigmoid(a) softmax(u/T_o) + (1-sigmoid(a)) softmax(v/T_d)` | 3 |
| F3 | Small image-dependent gate | `r = sigmoid(b + beta·f(x)) p + (1-sigmoid(b + beta·f(x))) q` | 7 |

F2 has one global positive temperature per branch, not per class. Parameterize `T_o = exp(t_o)` and `T_d = exp(t_d)`.

F3 has six class-shared inputs and one intercept, with no hidden layer:

1. Overview entropy divided by `log(102)`.
2. Detail entropy divided by `log(102)`.
3. Overview top-one minus top-two probability margin.
4. Detail top-one minus top-two probability margin.
5. Jensen–Shannon divergence of `p` and `q`, divided by `log(2)`.
6. Whether their top labels disagree, encoded as zero or one.

All six features lie in `[0,1]`. No data-dependent scaling is needed. Entropy and margins are potential predictors, **not assumed correctness indicators**. Features use raw branch probabilities, not fitted temperatures; F3 is not an extra F2-plus-gate condition. No confidence threshold, hard router, class-specific offsets or additional feature subset is searched.

All parameters initialize at zero, so F1/F2/F3 begin at exactly equal fusion and F2 begins with temperatures one. Every fitted non-temperature parameter is bounded to `[-4,4]`; each log-temperature is bounded to `[-log(2), log(2)]`, giving temperatures `[0.5,2]`. These are proposed design choices fixed before the pilot, not values selected from its accuracy.

#### Limited agreement safeguard

If both branches have the same unique top class `c`, then for any rival `j`, both `p_c-p_j` and `q_c-q_j` are positive. Thus any scalar convex mixture has

`r_c-r_j = w(p_c-p_j) + (1-w)(q_c-q_j) > 0`.

Positive temperature scaling also preserves each branch's unique top class. Therefore all four conditions preserve shared unique-top agreement in exact arithmetic. Test this property and report numerical/tie exceptions explicitly. It does **not** protect disagreement cases or guarantee improvement. Six existing correct final answers have neither branch's top label correct; probability-level mixing can preserve such behavior whereas hard top-label selection cannot.

### 4. Fitting and assessment boundaries

Use **one deterministic five-fold, class-stratified, photograph-grouped split**, shared by all methods and all three checkpoint seeds. Fit each checkpoint's fusion parameters separately; do not pool seeds to create extra apparent training photographs or an ensemble.

Group construction uses only the already-retained image hashes and duplicate/candidate-pair metadata. Take connected components of those historical links, conservatively treating candidate links as grouping constraints rather than confirmed duplicates; intersect components with the validation population. The current metadata contains 26 historical edges and produces **1,020 singleton validation components**—including transitive links through other IDs. No new image or test-outcome inspection is needed for this check. Physical-subject grouping beyond those recorded links is unknown.

For the current singleton groups, within each of the 102 classes sort image IDs by SHA-256 of UTF-8 `flowers102-soft-fusion-v1|<decimal image_id>`; assign sorted rank modulo five. Each fold then has two photographs per class: **204 assessment / 816 fitting**. The same photograph has the same fold under all seeds. Save and hash the fold manifest before any optimizer runs. If changed source metadata produces a multi-validation component, stop for a protocol amendment rather than silently splitting or discarding it.

For each seed and fold:

- F1/F2/F3 see exactly the same 816 fitting labels and scores.
- Optimize only on those fitting records; do not pass the 204 assessment labels to an optimizer, parameter-selection rule or early-stopping callback.
- Apply the fitted parameters once to the held-out fold's scores. Assemble one out-of-fold prediction per photograph and condition for each checkpoint.
- F0 uses the unchanged saved baseline on exactly the same assessment IDs.

There is **no hyperparameter selection, inner accuracy search, alternate fold split or best-seed selection**. Every optimizer setting below is fixed now. No post-pilot fit on all 1,020 records or deployable gate is included in this authorization scope.

Important limitation: the backbone checkpoints were already selected on the full validation population, and that population informed this proposal. These folds hold out labels from the **fusion fit only**, not from the complete system's development history. The result is exploratory out-of-fold evidence, not independent generalization or final test confirmation. The existing train–validation similarity candidate also remains a disclosed historical limitation; this pilot does not silently change official splits.

### 5. One bounded fitting procedure

For F1/F2/F3, minimize mean multiclass negative log likelihood plus `0.01 × sum(theta²)` over all fitted parameters. In F2, the temperature penalty acts on log-temperatures. The gate's zero-centered penalty shrinks coefficients toward the equal-fusion initialization. The strength is fixed, not swept; this experiment evaluates this particular regularized family.

Use one deterministic zero-start L-BFGS-B optimization per fit, float64, analytic gradients, maximum 500 iterations and 5,000 objective evaluations, `ftol=1e-12`, `gtol=1e-8`. A stable log-sum-exp mixture calculation avoids changing the objective with an arbitrary probability floor. Gradients must pass generated finite-difference checks before actual fitting.

This is **45 small numerical fits**: three fitted conditions × five folds × three existing checkpoints. F0 requires no fit. The same maximum optimizer budget and termination rules apply to every fitted condition; retain actual iterations, evaluations, convergence status, objective and elapsed time. These are not 45 backbone fits and are not claimed to have identical compute cost.

Execution is prospective CPU-only on saved numerical arrays, with a ten-minute total wall-clock guard and at most two numerical-library threads. Existing environment metadata reports NumPy 1.26.4 and SciPy 1.17.1; actual import/numerical checks remain implementation acceptance work. No dependency installation or GPU fallback is authorized.

A non-finite value, source mismatch, fold leakage, unsuccessful optimizer status, failed property check or elapsed-time limit terminates the pilot. Preserve completed/failed fit records honestly. Do not switch solvers, loosen tolerances, reinitialize, tune the penalty or rerun a failed fit automatically.

### 6. Outcomes and predeclared interpretation

Primary endpoint: **out-of-fold top-one accuracy difference from F0**, reported separately for seeds 17/29/43 and as their arithmetic mean. For every method pair, report corrections, regressions and their net, on the full 1,020-image population for each seed. Also report F3−F1 and F3−F2; beating F0 alone does not establish adaptive value.

Secondary reporting: per-class recall and changes, negative log likelihood, Brier score, fitted parameters, temperature/weight distributions, convergence and runtime. Macro recall equals accuracy on this balanced population. Do not present softmax or calibrated scores as validated user-facing confidence percentages.

Report corrections and regressions separately for these **F0-defined** groups, constructed only in the assessment/reporting stage:

1. Both branches correct, final correct.
2. Exactly one branch correct, final correct.
3. Exactly one branch correct, final wrong.
4. Both branch top labels wrong, final correct.
5. Both branch top labels wrong, final wrong.

Those groups are never used to select fitting records, weight training examples, build features or tune parameters. Preserve every assessment case ID, fold and full output distribution so net changes and harmful regressions can be audited.

Proposed advance/close rule, fixed before seeing results:

- **F3 merits a later confirmation proposal only if it has positive net accuracy change against F0, F1 and F2 in each of the three seeds.** Report per-class and protected-success losses even when that rule passes. This is a conservative development criterion, not a significance claim or automatic promotion.
- If a simpler fitted condition beats F0 in all three seeds but F3 does not meet that rule, prefer discussing the simpler condition; do not credit adaptation for its result. If both simple controls qualify, prefer higher mean accuracy, then fewer parameters on an exact tie.
- Otherwise retain F0. A mixed, null or harmful result closes this fixed gate pilot; do not add complexity or try another feature/weight sweep to rescue it.

The three seeds reuse the same photographs and folds. Do not calculate a binomial confidence interval pretending there are 3,060 independent photos or claim statistical significance from the seed mean. A passing exploratory criterion still needs a separately frozen final-confirmation protocol. All 6,149 test outcomes remain closed, with the previously documented overlap/sensitivity policy resolved before any later test release.

### 7. Implementation acceptance and deliverables

Before fitting, use generated score fixtures to test:

- exact equal-fusion initialization and reconstruction of the retained baseline;
- normalization, stable extreme-logit calculations, feature ranges and analytic gradients;
- unique-top agreement preservation, probability-level recovery of a class that is neither branch's top label, and deterministic ties;
- no dependence of fitted parameters on assessment-label changes;
- identical group folds across seeds/methods, group integrity and exact once-only out-of-fold coverage;
- tamper/NaN/missing-row rejection, timeout/failure preservation and no automatic retry;
- paired and five-group totals from an independent set-based calculation.

After approval, implement an isolated saved-score worker and generated tests; do not edit Compact or the demo. One proportional source verification precedes the single finite pilot. Retain source/recipe pins, fold manifest, parameters, optimizer histories, out-of-fold probabilities, paired case IDs, full-population/group/class metrics and any failure receipt. Provide a Markdown findings report distinguishing outcomes from speculation. No deployment or full-data refit follows automatically.

### 8. Provenance, prior work and review status

Local evidence: [branch audit](FLOWERS102_COVERAGE_BRANCH_FINDINGS.md), [completed experiment methods](FLOWERS102_COVERAGE_METHODS.md), [earlier branch analysis](FLOWERS102_PAIRED_BRANCH_FINDINGS.md), and [historical duplicate metadata](../../outputs/datasets/flowers102_official_20261015/duplicate-candidates.json). The prior fusion design discussion is reused and narrowed to this explicit four-condition proposal; earlier study results and sources remain unchanged.

The Initiator's attachment `4fba480e-1445-4598-9633-01c8a358f105` supplies the proposed direction and controls. The seven-parameter gate, fixed regularization/solver, five-fold schedule and advance rule are Main's proposed concrete choices for review—not empirically optimized settings or instructions attributed to the cited papers.

Adaptive gating is established prior work, not a novelty claim: Jacobs, Jordan, Nowlan and Hinton, *Adaptive Mixtures of Local Experts*, Neural Computation 3(1), 79–87 (1991), [author-hosted paper](https://www.cs.toronto.edu/~hinton/absps/jjnh91.pdf). This supports the historical attribution, not predicted LeafLab improvement.

Repeated selection on finite evaluation data can bias performance estimates: Cawley and Talbot, *On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation*, JMLR 11, 2079–2107 (2010), [publisher page](https://www.jmlr.org/papers/v11/cawley10a.html). The exposure limitation applies here even with new fusion folds.

Main self-review: the four controls, parameter counts, fold arithmetic, shared-encoder preservation, class-shared inputs, assessment-label boundary, probability-level operation, failure limits and no-test/no-GPU scope are specified. Historical group metadata was checked without image execution; no candidate result is available. This is not independent-person approval. Existing owners remain on hold.

Rubric impact: fair experimental design, technical reasoning, reproducibility, attribution and leakage-aware interpretation. A useful new method or academic novelty is unproven. Changed files: this proposed specification and additive project status/decision/next-action/contribution/weekly/owner records. No source, checkpoint, data split or tomato-demo change.

Next handoff: review and approve this CPU-only saved-score pilot before implementation and fitting. The design skill's approval boundary is why this turn stops at a specification rather than silently running a new fitted method.

---

## FLOWERS102_SOFT_FUSION_IMPLEMENTATION.md — Soft-fusion pilot implementation and execution

> Original path: `docs/research/FLOWERS102_SOFT_FUSION_IMPLEMENTATION.md`

## Soft-fusion pilot implementation and execution

15 October 2026. Human “go ahead” approves the preceding fixed specification
and CPU-only fitting. Main only; existing owners hold. No GPU, model/image
loading, installs, test outcomes, demo edits, commits or pushes.

### Plan

Goal: execute the approved four-condition, five-fold, three-checkpoint study
once and report complete out-of-fold corrections/regressions.

Architecture: isolated `experiments/flowers102_soft_fusion/` in the existing
leaf-reference-preparation worktree; `core.py` owns score math and fitting,
`data.py` owns authenticated JSON/folds, `run.py` owns the finite queue and
metrics, `launch.py` owns the independent 600-second process-group guard.
Main repository holds outputs and findings; original trained sources stay intact.
Tech: existing Python, NumPy 1.26.4, SciPy 1.17.1, generated pytest fixtures.

Fixed constraints: F0 equal; F1 one weight; F2 two log temperatures + weight;
F3 six features + intercept. Ridge0.01; zero start; L-BFGS-B500iterations /
5000evaluations, ftol1e-12, gtol1e-8; weights' parameters[-4,4], logT±log2.
45fits, no retry; 204assessment/816fit per fold; max2numerical threads.

- [x] Generated RED tests for the exact core, folds and failure boundaries.
  Interfaces: `features(u,v)`, `predict(method,theta,u,v)`,
  `objective(theta,method,u,v,y)`, `fit(method,u,v,y)`.
  Finite differences check each gradient; zero parameters reproduce `(p+q)/2`;
  a three-class fixture preserves a correct mixture even with two wrong tops.
- [x] Implement the core and immutable JSON reader/grouped-fold joins.
  Fit gradient uses `w - responsibility_overview` for the mixing logit;
  log-temperature gradients use responsibility times `(z_y-E_p[z])`.
  Fitting receives training slices only. No metadata/correctness gate inputs.
- [x] Add queue/one-shot launcher and generated integration/failure tests.
  Each fit is written once; failed optimizer status stops without another call.
  Fresh output directory reserves the only run, source/fold pins precede fits.
  Parent terminates only its own new process group on timeout and records exit.
- [x] Run one proportional affected suite; self-review mathematical,
  leakage, provenance, scope and process boundaries. No independent-person
  review claim; no new owner wakes under Main-only direction.
- [x] Execute actual saved-score run once under guard; no fitted retry.
- [x] Independently reconcile JSON predictions, metrics and paired groups;
  write full findings and update project records. No full-data refit/promotion.

Source tests use generated fixtures only. Retained JSON input verification and
the actual 45fits are a distinct release after those checks pass. Any real-run
failure is preserved and reported instead of silently repaired and retried.

### Verification / execution log

Generated source verification: initial20intentional RED failures, then20passed;
seven additional integration/intake/failure checks exposed a duplicate-key bug
in the generated failed-fit receipt path. Fixed before real fitting; final
27passed in2.07s. AST/import scope checks passed. No historical suite replay,
real images/tensors, installation or native model work occurred. Main self-review
covers gradients, fold isolation, full probability preservation and one-shot
guard/failure paths; no independent-person review is claimed.

Actual release was authorized once under the independent600s guard. The approved
[specification](FLOWERS102_SOFT_FUSION_PILOT_SPEC.md) remains the scientific
contract; this record tracks execution without rewriting the original proposal.

Actual release15October13:58:31UTC:45/45fits converged, worker6.447s,
supervisor6.763s/exit0/no timeout/ownedgroupabsent. No retries. Independent
reconstruction of all12,240probability distributions differs by at most
1.78e-15; all18paired comparisons,1,224class cells, fold/source seals and
decision rule reconcile.67payloads/13,930,249rawB inventoried locally, plus
the inventory itself. No neural model, image, tensor or protected-test outcomes
were loaded; no GPU/provider action occurred.

Final mean accuracy F0/F1/F2/F3=87.1242/86.4052/86.7647/86.4379%.
F3 corrects24 and regresses45 repeated seed-photo records, losing to F0 in
everyseed. Neither simpler control qualifies. RETAIN_F0_CLOSE_PILOT; no
automatic retry/refit/tuning/promotion. [Full findings](FLOWERS102_SOFT_FUSION_FINDINGS.md).

Rubric: controlled design, numerical implementation, provenance and honest
negative-result discussion; no proven accuracy improvement/novelty claim.
Files: isolated package/tests in the existing worktree, inventoried local
outputs, findings and additive project records. Assumptions/limitations:
saved logits faithfully represent retained checkpoints; existing validation
exposure and incomplete subject grouping remain. Main self-review and separate
arithmetic readback are not independent-person approval. Next handoff: human
review; original Compact and demo unchanged, no GPU work queued.

---

## FLOWERS102_DISTILLATION_METHODS.md — Flowers 102 ordinary DINO-to-Compact distillation — methods and reproducibility

> Original path: `docs/research/FLOWERS102_DISTILLATION_METHODS.md`

## Flowers 102 ordinary DINO-to-Compact distillation — methods and reproducibility

16 October 2026 · Main Supervisor · Task `leaflab_flowers102_ordinary_distillation_v1`.

The fixed 15-fit comparison is complete. Its [findings](FLOWERS102_DISTILLATION_FINDINGS.md) report a selected mean validation gain of 1.6667 percentage points. This document explains exactly what ran, what was held fixed, how the results were checked and what was preserved. No protected-test conclusion or novel-method claim is made.

### 1. Question and experimental boundary

**Can an already stronger DINO recognizer improve the original small Compact model through ordinary output distillation, while leaving student deployment unchanged?**

The prior frozen DINOv2-B/14 plus linear classifier produced 1,016/1,020 correct validation predictions. That established a useful teacher candidate; it did not imply that a small student would attain the same result. This study tested ordinary knowledge distillation before any custom cross-view mechanism.

The intervention is the training objective. We did not alter Compact’s architecture, crop geometry, supervised labels, inference fusion, training population or training length. We did not load or retrain the DINO image encoder, run a crop-search diagnostic, add a fusion gate, train on validation labels, open test outcomes or change the tomato demo. All earlier failed experiments and original results remain retained.

### 2. Conditions, matching and selection

| Condition identifier | Temperature T | KD coefficient α | Seeds | Fresh fits |
|---|---:|---:|---|---:|
| `supervised` | Not used | 0 | 17, 29, 43 | 3 |
| `kd_t2_a025` | 2 | 0.25 | 17, 29, 43 | 3 |
| `kd_t2_a050` | 2 | 0.50 | 17, 29, 43 | 3 |
| `kd_t4_a025` | 4 | 0.25 | 17, 29, 43 | 3 |
| `kd_t4_a050` | 4 | 0.50 | 17, 29, 43 | 3 |

Every condition starts fresh from the same pinned ImageNet initializer and new 102-class heads. Within a seed, the full initial state digest and all 20 training-order digests must agree across conditions. The audit checks this rather than assuming that a matching seed argument is sufficient. No old trained Compact checkpoint is continued, no partial optimizer state is stitched in, and no failed seed is replaced.

Every fit completes 20 epochs. The selected checkpoint is the epoch with highest validation accuracy; an exact tie keeps the earlier checkpoint. After all 15 fits finish, a **single shared KD setting** is selected by the sum of correct predictions over the three seeds. Ties prefer lower α and then lower T. There is no per-seed setting selection or ensemble. The observed winner, T=4 / α=0.25, has a unique highest total.

This matches the per-fit optimization and checkpoint-selection budgets, but not the family-level hyperparameter budgets: four KD settings compete against one supervised recipe. That asymmetry is disclosed alongside every outcome, not hidden by reporting only the winner.

### 3. Dataset, labels and exposure

We reused the official [Oxford Flowers 102](https://www.robots.ox.ac.uk/~vgg/data/flowers/102/) data and split metadata. The execution package contains:

| Population | Images | Per class | Role in this study |
|---|---:|---:|---|
| Official training | 1,020 | 10 | Supervised updates and teacher targets |
| Official validation | 1,020 | 10 | Epoch selection, shared-setting selection and development reporting |
| Official test | 6,149 | Unequal | Excluded from package and execution |

Class indices remain the fixed zero-based labels 0–101. Image IDs, labels, split roles, byte sizes and SHA256 hashes are bound in the admitted train/validation manifest. There is no new image acquisition, relabeling, split reshuffle, train+validation refit or extra unlabeled teacher-training pool.

The earlier CPU intake decoded all 8,189 source images before these experiments. It found no exact train–validation duplicates, but recorded four same-class exact pairs: train 7307/test 7309, validation 8077/test 8067, test 7323/test 7328, and test 7885/test 7886. Perceptual hashing flagged 22 candidate pairs, including one train–validation candidate; these were not adjudicated as confirmed duplicates. Physical-subject independence is unknown. These are historical preparation findings, not fresh test inspection in this run. See [earlier preparation](../../outputs/research_notes/2026-10-15_leaflab_flowers102_preparation.md).

The validation population has already informed multiple development decisions, including teacher selection. It is not independent final confirmation. A future final-test protocol must fix its overlap/sensitivity policy before examining test outcomes; this run does not authorize that release.

### 4. The unchanged student and its image inputs

The student is the original Flowers Compact port, not a tomato checkpoint:

- ImageNet-pretrained MobileNetV3 Small feature encoder, followed by global average pooling to a 576-dimensional feature per view.
- An overview head: 576→128, SiLU, then 128→102.
- For the detail branch: 576→128 with SiLU, a 102-class classifier and a separate 102-class attention scorer. Attention is normalized across the nine detail views for each class; it weights the corresponding crop-class logits.
- Final probabilities are the arithmetic average of the overview and detail softmax distributions.

Each photo is EXIF-oriented and converted to RGB. Its ten deterministic inputs are the full photo plus nine half-width/half-height boxes at normalized upper-left coordinates from `{0, 0.25, 0.5} × {0, 0.25, 0.5}`. Crop boundaries use floor for the upper-left and ceil for the lower-right. Every view is resized directly to 224×224 with bilinear interpolation, converted to float32 in [0,1], and ImageNet-normalized with mean `(0.485, 0.456, 0.406)` and standard deviation `(0.229, 0.224, 0.225)`.

This student resizing is not claimed to preserve aspect ratio; the same original preprocessing is used in every arm. There is no stochastic augmentation. The shared encoder’s feature blocks indexed 8 onward are trainable; earlier blocks remain frozen. All BatchNorm running statistics remain frozen. The final model has **1,114,194 total parameters / 953,474 trainable parameters** in every condition.

### 5. Teacher targets without rerunning the teacher encoder

The teacher is the previously selected generic DINOv2 ViT-B/14 frozen-feature recognizer with the retained λ=10⁻⁶ linear head. Its earlier input was one fixed 448-pixel center-cropped view; its representation and classifier provenance remain in the [DINO methods](FLOWERS102_DINOV2_METHODS.md). DINOv2 is credited to [Oquab et al.](https://arxiv.org/abs/2304.07193).

The new package reuses the retained 768-dimensional feature shards and linear-head coefficients. It contains **no teacher image-encoder weights**. On remote Linux, we reconstruct training logits as:

\[
z_t(x) = f_t(x)W^\mathsf{T} + b.
\]

The existing features and head are fixed. No teacher parameter is updated. Separate NumPy and PyTorch float64 calculations agree with declared relative/absolute tolerances of 10⁻¹⁰. The saved target table contains exactly **1,020 training IDs × 102 class scores**. The training lookup uses float32 scores, detached from the student gradient.

One retained boundary shard contains 12 training feature rows and four validation feature rows. This is explicitly acknowledged as storage collateral. The four validation rows are discarded **before classifier arithmetic**; they never become targets or an unlabeled training pool. Strict ID/label/split/hash joins and lookup checks reject non-training or duplicate target requests. The audit reconstructs and compares the saved training targets again on the remote host.

Teacher-head selection itself used this exposed validation population in the earlier study. Excluding validation targets from gradient updates does not erase that model-selection exposure.

### 6. Exact loss and numerical implementation

Let `a` and `b` be the overview and detail logits, `y` the true training label, and `z_t` the fixed teacher logits. The original deployed student probabilities remain:

\[
p_s = \tfrac12\bigl[\operatorname{softmax}(a)+\operatorname{softmax}(b)\bigr].
\]

Hard-label supervision is retained for both branches:

\[
\mathcal L_{sup} = \tfrac12\bigl[\operatorname{CE}(a,y)+\operatorname{CE}(b,y)\bigr].
\]

The softened teacher and student distributions are:

\[
q_T = \operatorname{softmax}(z_t/T),\qquad
p_{s,T} = \operatorname{softmax}(\log p_s/T).
\]

The training loss for a KD condition is:

\[
\mathcal L = (1-\alpha)\mathcal L_{sup}
 + \alpha T^2\operatorname{KL}(q_T\,\|\,p_{s,T}).
\]

For supervised, α=0 and only the original supervised loss is used. α is a convex mixing coefficient; it reduces the hard-label term as the distillation term is added. The comparison therefore tests this complete ordinary-KD recipe, not an isolated change with identical hard-label weight.

Implementation details that matter:

1. `log(p_s)` is computed with `logaddexp(log_softmax(a), log_softmax(b)) − log(2)`. It is **not** the log-softmax of averaged branch logits, and does not require clipping probabilities to an arbitrary floor.
2. KL uses teacher-to-student direction, batch-mean reduction and explicit T² scaling.
3. Teacher targets are detached; no gradient or optimizer parameter belongs to the teacher.
4. Training loss, logits and gradients must be finite. The audit reconciles epoch-average total loss against its weighted components.
5. Deployment uses the ordinary untempered `p_s`, with no teacher and no extra inference loss or gate.

This is an implementation of established temperature-scaled output distillation, attributed to [Hinton, Vinyals and Dean (2015)](https://arxiv.org/abs/1503.02531). It is not a new algorithm. The teacher’s center crop and student’s ten views differ; this is not same-view or per-crop distillation and does not test the proposed view-conditioned transfer mechanism.

### 7. Training and runtime

| Item | Fixed value |
|---|---|
| Epochs / batch size | 20 / 12 |
| Training batches per epoch | 85, no partial batch |
| Updates / image presentations per fit | 1,700 / 20,400 |
| Optimizer | AdamW |
| Head / trainable encoder learning rates | 0.001 / 0.0001 |
| Weight decay | 0.0001 |
| Precision | Float32; TF32 disabled for matrix multiplication and cuDNN |
| Determinism controls | Deterministic PyTorch algorithms enabled; cuDNN benchmark disabled |
| Loader | Four workers, pinned memory, persistent workers, seed-specific generators |
| CPU compute threads | Two |
| Validation | Every epoch, same fixed views, no gradients |
| Training augmentation | None beyond fixed views and normalization |

All fits ran on the same exact RTX 4090 instance. Runtime was Python **3.11.16**, PyTorch **2.11.0+cu126**, torchvision **0.26.0+cu126**, NumPy **1.26.4**, SciPy **1.17.1**, Pillow **12.2.0**, driver **595.104.02**. The model loop used CUDA, with no local-Mac or CPU-model fallback.

| Condition | Fit seconds, seed 17 / 29 / 43 | Mean seconds | Peak allocated training memory (bytes) |
|---|---|---:|---:|
| Supervised | 271.227 / 287.026 / 285.170 | 281.141 | 631,360,512 |
| T2 / α0.25 | 285.484 / 293.298 / 288.584 | 289.122 | 631,366,144 |
| T2 / α0.50 | 291.006 / 291.124 / 291.283 | 291.138 | 631,366,144 |
| T4 / α0.25 | 285.399 / 291.561 / 282.548 | 286.502 | 631,366,144 |
| T4 / α0.50 | 287.198 / 283.871 / 280.749 | 283.939 | 631,366,144 |

Fit timers include model setup, training, per-epoch validation and checkpoint writes. Summed fit time is **4,295.526 seconds**. Sequential condition order is supervised, T2/.25, T2/.50, T4/.25, T4/.50 within seeds 17, then 29, then 43. This was not a randomized hardware benchmark; differences of a few seconds must not be treated as isolated loss-computation effects.

Independent operating-system timeouts retained the original absolute deadline. The provider start was **00:02:44.286 UTC**, release **00:12:25.897 UTC**, and clean supervisor exit **01:24:52.656 UTC** on 16 October. Research and Stop ceilings were fixed at 03:42:44 and 04:02:44 UTC; neither was reset. The run completed early, so no extension was used.

### 8. Inference measurement

For each seed, the selected supervised and selected shared-KD checkpoints were loaded and measured on the same host. The first 100 training images sorted by image ID were used, after ten warm-up observations. Batch size was one and CUDA synchronization bracketed measurements.

Two times are retained for every observation: model forward alone; and decode/hash/preprocess/transfer/forward. The model-loading duration is recorded separately. Median and 95th percentile are interpolated from the 100 observations and independently recalculated by the audit. Peak CUDA allocated memory is recorded, not total context/driver memory.

All six measurements use identical student architecture and image IDs. Forward medians are approximately 7.05–7.08 ms; allocated inference memory is **98,816,000 bytes** in every measurement. The [findings](FLOWERS102_DISTILLATION_FINDINGS.md#5-what-happened-to-speed-and-model-size) show every median/p95. These sequential measurements support unchanged deployment structure, not a claim of lower latency, guaranteed application response time or a fresh DINO-versus-student benchmark.

### 9. Metrics and paired analysis

Accuracy is correct predictions divided by 1,020. Class recall is correct predictions for a class divided by its ten validation photographs. Macro recall averages the 102 recalls; here it equals accuracy except for floating-point summation noise.

We report each seed and condition, three-seed arithmetic means, descriptive sample standard deviations, and every KD-minus-supervised paired difference in percentage points. Pairing is by exact image ID and seed. Corrections and regressions are independently counted from saved labels and predictions; their difference must reconcile to the net correct-count change.

The [class appendix](FLOWERS102_DISTILLATION_CLASSES.md) contains all 102 classes and all 15 condition/seed counts. The native audit retains all four KD settings’ per-seed class changes and exact correction/regression IDs. The independent JSON analysis reproduces all confusion matrices and paired results without invoking the training code’s metric functions.

The 15,300 prediction records are not 15,300 distinct images. The independent validation population is only 1,020 photo IDs, with repeated conditions and seeds. No claim of statistical significance, confidence interval for future data, label-adjudicated error cause or causal per-class mechanism is made.

### 10. Verification actually completed

#### Before release

The preparation record reports **54 generated/affected tests passing**: 42 new tests and 12 affected Compact regressions. The sealed package-v2 guide clarification also passed five focused package checks. These established source readiness, not real accuracy. They were not replayed during healthy execution.

The host/runtime and every staged package payload were verified before one native release. Exact source location, manifest, initializer, teacher head, feature journal, runtime versions, authority and GPU identity are checked by the worker. The immutable package-v2 contains 2,129 inventoried files; its portable archive has 2,130 payload files including package inventory, plus the custody inventory. No test images or DINO encoder weights are present.

#### Native completion audit

The actual remote audit verified:

- All 15 unique conditions/seeds, 20 epochs, 1,700 updates and 20,400 training presentations per fit.
- The exact validation ID/label population, finite branch scores, final probability mixture, selected predictions, metrics, histories and selection rules.
- Both selected and last checkpoint keys, shapes, dtypes, finite values, recipe/seed/source binding and initial-state provenance.
- Frozen encoder parameters and BatchNorm buffers unchanged from the pinned initialization.
- Last checkpoints’ optimizer parameter coverage, learning rates, weight decay, Adam step 1,700, moments, CPU/CUDA/loader RNG state and history.
- Matched initial weights and epoch training order across conditions within each seed.
- The 1,020 train-only teacher targets reconstructed from the retained head/features, with no teacher encoder loaded.
- All six inference measurement records and recomputed percentiles.

`run/exit.json` records 15 complete fits. `supervisor-exit.json` records exit code zero and completed waiting. `completion.json` records `audited_preserve_before_stop`; no failure receipt exists. Fresh process inspection found the owned outer supervisor/launcher/worker-timeout/worker PIDs **1755 / 1756 / 1760 / 1761 absent** before preservation and again before Stop.

#### Independent Mac custody and JSON readback

One preservation operation archived all unique closed run files and operator records. The Mac verification checked the compressed archive against the server’s complete receipt, checked every member’s size/SHA and safe regular-file paths, extracted to a new storage directory, and checked every extracted payload again.

The package’s JSON-only audit reproduced the native comparisons and paired outcomes. An additional **standard-library-only** calculation independently joined all 15 prediction files to the manifest, rebuilt all 15 confusion matrices, recomputed accuracy/macro recall, and reconciled all 12 paired comparisons and class changes. This processed JSON, not images, features or checkpoint tensors. Exact saved tensors and feature arrays remained opaque bytes on the Mac.

This is independently implemented arithmetic and destination readback, not a claim that a separate person or persistent project reviewer approved the result. Main remained the sole owner, with A/B/C on hold.

### 11. Preservation inventory and exact Stop

Local destination:

`outputs/preservation/flowers102_distillation_56172914_20261016/`

| Artifact scope | Verified result |
|---|---|
| Result archive | `results-final1.tar.gz` |
| Inventoried payload files | 123 |
| Total archive members | 124, including custody inventory |
| Raw payload bytes | 401,306,719 |
| Compressed archive bytes | 279,792,546 |
| Archive and extracted payload checks | Every count, size and SHA matches |
| Checkpoints | 15 selected + 15 last; last includes optimizer/RNG recovery state |
| Other unique outputs | Predictions, histories, summaries, teacher targets, timing, audits, source, launch/setup/operator records and logs |

The archive excludes already-retained public inputs/initializer, original teacher-feature input package, installed runtime and caches. Those are not missing newly generated results. Post-archive Mac verification and provider Stop receipts are separate local records, not falsely claimed to be inside the earlier archive.

Archive SHA256:

`7dbba2c4bd71153e81d3f5c2f6e06917a64f19929ae1b2c738b509f017d076cb`

Before stopping, Main notified the Initiator of exact instance **56172914**, the inventory, destination and successful verification. Stop was confirmed **once** in the authenticated Vast Console. A separate refresh and expanded instance panel showed **Current Status: Exited / Intended Status: Stopped** by **01:32:30 UTC / 09:32:30 Shanghai**. No Destroy, restart or other-host operation occurred. A retained stopped disk is not treated as permanent backup; the verified Mac copy is the off-instance custody.

Evidence: [Mac readback](../../outputs/preservation/flowers102_distillation_56172914_20261016/mac-readback.json), [independent JSON calculation](../../outputs/flowers102/distillation_56172914_20261016/independent-json-readback.json), [Stop intent](../../outputs/flowers102/distillation_56172914_20261016/stop-intent.json), [provider readback](../../outputs/flowers102/distillation_56172914_20261016/stop-readback.json), and [execution checkpoint](../../outputs/research_notes/2026-10-16_flowers102_distillation_execution.md). Reports were written locally after Stop; no GPU was retained for writing.

### 12. Source and artifact identities

| Item | SHA256 |
|---|---|
| Portable package-v2 archive | `8177057f084a05f35952cfc5b972fa071c16173d112acf007276abbb4719915d` |
| Package inventory | `85a9c1effb5fade3d011ebda2b760392d8f7185da79a421fbb73b7df988ad334` |
| Official train/validation manifest | `ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de` |
| ImageNet MobileNet initializer | `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f` |
| Selected teacher head | `c979e1ee70ff87a0a2670ce05d5e1a19e41758c3a144adc84818f3fe4e4411ec` |
| Teacher feature journal | `462a048373e6b8f01538b211a74c374ad9cbeea64480caad4865ef6d73b8c336` |
| Reconstructed training-target table | `b95bc2be984885361bcb512bf65e57bda285ec5890d8668e726796b45f6b5eb0` |

Exact resource: instance 56172914; hostname `5ad268a278fb`; boot `5b8e6e41-dc9c-40a7-a5e4-1f02f3e5bfc4`; GPU `GPU-fc3028d9-8a8c-08b7-bca5-ec97761b378a`; provider host 86991 / machine 153585. Original remote root: `/workspace/flowers102_distill_56172914_20261016`. It is stopped; these identifiers are provenance, not instructions to restart it.

The sealed source is under [package-v2/code](../../outputs/flowers102/distillation_20261016/package-v2/code). Relevant files:

| Source | Responsibility |
|---|---|
| `experiments/flowers102/model.py` | Original Compact architecture, fixed views, supervised loss |
| `experiments/flowers102/run.py` | Data loader/evaluation and baseline utilities |
| `experiments/flowers102_distill/core.py` | Fixed grid, final-mixture KD, finite queue and shared selection |
| `experiments/flowers102_distill/targets.py` | Pinned teacher-feature/head reconstruction and train-only joins |
| `experiments/flowers102_distill/run.py` | Actual training, selected/last saves and same-host inference timing |
| `experiments/flowers102_distill/audit.py` | Native tensor, provenance, prediction, timing and paired audits |
| `experiments/flowers102_distill/launch.py` | Identity, original-clock authority, process supervision and timeout |
| `experiments/flowers102_distill/package.py` | Closed input package and byte-verifiable result preservation |
| `experiments/flowers102_distill/report.py` | JSON-only initial scientific report export |

The final archive also contains its source snapshot and operator scripts. The local [custody verifier](../../outputs/flowers102/distillation_56172914_20261016/verify_mac_custody.py) and [independent arithmetic helper](../../outputs/flowers102/distillation_56172914_20261016/reconcile_results.py) document the post-transfer checks. These are not instructions to rerun training or repeat a once-only preservation operation.

### 13. Assumptions, limitations and handoff

Observed class labels are treated as dataset reference labels, not newly verified botanical judgments. The teacher’s much broader pretraining remains an additional source of information. The DINOv2 curation used Flowers training images as a retrieval source; the [prior teacher methods](FLOWERS102_DINOV2_METHODS.md) retain that disclosure. This is not a representation trained only from ten labeled examples per class.

Validation selection, unequal four-versus-one setting opportunities, three-seed variability, ten-photo class samples and historical duplicate candidates limit the interpretation. The protocol establishes the result of this specific training intervention, not the best possible student, an isolated architectural cause, or a final held-test advantage. The local historical Compact results are kept separate from these fresh matched controls.

Affected rubric criteria: baseline strength, controlled methodology, implementation depth, reproducibility, complete evaluation, critical discussion and accurate attribution. Verification status: native audit and two local JSON/byte checks passed; no independent-person acceptance is claimed. Files added in closeout are the findings/methods/class reports and local verification/control records; current status, next actions, contribution, weekly and execution records are updated without erasing history. No scientific source was changed during the native run.

Next handoff: human review of the full findings and methods. Ordinary KD is a useful measured control for any later separately approved contribution study. No further fitting, test release, demo promotion or resource action is implied. Institutional submission and any required AI-assistance disclosure remain human responsibilities.

---

## FLOWERS102_VIEW_TRANSFER_SPEC.md — Flowers 102 view conditioned transfer design proposal

> Original path: `docs/research/FLOWERS102_VIEW_TRANSFER_SPEC.md`

## Flowers 102 view conditioned transfer design proposal

**Completed execution update, 16 October:** this approved fixed design has now
been executed and closed. C meets the development floor but nearly ties D;
correct relative correspondence is not established as the mechanism. See
[final findings](FLOWERS102_VIEW_TRANSFER_FINDINGS.md) and
[methods](FLOWERS102_VIEW_TRANSFER_METHODS.md). Proposal/readiness statements
below remain chronological history; no new run is authorized.

16 October 2026 · Main Supervisor · Proposed for human review, not an approved run.

**Preparation update:** The approved source work is now complete:104generated/affected checks pass and a sealed, independently byte-verified package is available. [Current readiness](FLOWERS102_VIEW_TRANSFER_READINESS.md) supersedes the historical “not implemented/not runnable” wording below. No teacher-view extraction, native fit or GPU action has occurred; fresh bounded execution authority remains separate.

**Approval update:** The Initiator subsequently replied “yes go ahead”, approving this design and source preparation, including the fixed auxiliary coefficients. Native extraction/training and GPU authority remain separate. The proposal wording below is retained as design history; the [implementation plan](../superpowers/plans/2026-10-16-flowers102-view-transfer.md) governs preparation.

### Decision and current evidence

Keep ordinary final-output distillation at **T=4, α=0.25** as the established small-model reference. Its three-seed mean validation accuracy is **88.4314%**, compared with matched supervised Compact at **86.7647%**. The next candidate must beat ordinary KD and ordinary view-matched KD, not merely the supervised model.

This proposal adds one training-only component: transfer the teacher's **change in relative class preference from overview to detail**. It does not change the student architecture, deployment views or final fusion. No implementation, target extraction, model execution or GPU restart has occurred for this proposal. The previous run is complete, backed up and Stopped; it will not be reopened.

Sources: completed [findings](FLOWERS102_DISTILLATION_FINDINGS.md), [methods](FLOWERS102_DISTILLATION_METHODS.md), [class appendix](FLOWERS102_DISTILLATION_CLASSES.md) and [teacher findings](FLOWERS102_DINOV2_FINDINGS.md). The Initiator's supplied review motivates this specification; the equations and numerical choices below are Main's proposed design, not an already approved mechanism.

The supplied lower bound is valid: 110 regressions minus at most 3 × 4 teacher-wrong seed–photo records leaves **at least 98 regressions on teacher-correct photographs**. This uses aggregate counts, not a fresh per-photo join. It does not diagnose training-target quality, crop informativeness, optimization or capacity. No confidence filter follows from this deduction.

### Options considered

| Approach | Advantage | Limitation | Disposition |
|---|---|---|---|
| Ordinary view-matched KD only | Direct, established supervision of corresponding inputs | Does not isolate a custom transfer mechanism | Mandatory control and usable outcome if it wins |
| Squared matching of cross-view logit changes | Simple, explicit relative evidence target | Sensitive to logit scale and introduces a differently scaled loss | Not selected for this first proposal |
| KL matching of distributions formed from cross-view logit changes | Uses the same detached logits and KL machinery as ordinary KD; ignores class-independent logit offsets | Still scale-sensitive; may emphasize changes in implausible classes | Recommended candidate, subject to review |

The third option is a relational loss formulation, not a demonstrated novel algorithm. It supplies no new teacher information beyond the matched-view control; it changes how the student is penalized for failing to reproduce that information.

### 1. Data and targets

Use the existing official 1,020 training photographs and 1,020 validation photographs. The 6,149 test images remain excluded. No new task images, training on validation, teacher refit or tomato-demo change is proposed.

Keep two distinct teacher target sets:

1. **Existing global target:** the retained DINO center-crop logits used by the successful ordinary-KD study. Reuse these unchanged for global KD.
2. **New aligned-view targets:** exactly ten teacher outputs per training photograph: the complete EXIF-oriented photograph and the nine existing Compact detail rectangles. These require **10,200 new DINO forward observations**, extracted once and shared across all new arms and seeds. No validation or test teacher-view extraction is proposed.

The new cache must not be synthesized from old whole-image features. The generic frozen DINOv2-B/14 encoder and retained λ=10⁻⁶ classifier stay fixed. Use the same final LayerNorm CLS feature (`x_norm_clstoken`, 768 dimensions) and retained linear-head calculation, without added unit normalization or feature standardization. Their outputs on these new inputs are teacher predictions, not verified crop labels; the earlier 99.61% validation result does not certify crop-level accuracy.

#### Exact visible-region correspondence

After EXIF orientation and RGB conversion, compute the nine rectangles on the original photograph. Upper-left coordinates are `{0, 0.25, 0.5} × {0, 0.25, 0.5}`, with width and height each one half of the image. Use floor for upper-left and ceil for lower-right, matching existing Compact.

Crop once. Resize that complete rectangle directly to 224×224 for Compact and 448×448 for DINO, using bilinear interpolation and the declared ImageNet normalization. Apply **no second center crop, padding, or stochastic augmentation**. This preserves corresponding visible regions, not identical pixels or spatial resolution. Aspect ratio is distorted equally by the two direct-square recipes. This is a deliberate new teacher-input recipe, separate from the unchanged center-crop global cache.

Retain image ID, source byte hash, oriented dimensions, integer crop bounds, view index, resize/normalization recipe, encoder/head identities and logits. Cache admission must reject missing/duplicate views, wrong split IDs, wrong class ordering and nonfinite scores. No skip-and-continue replacement of failed views.

### 2. Exact proposed objective

Let K=102. For one photograph, let s₀ be the student's existing overview logits and sⱼ, j=1…9, its existing pre-attention region-classifier logits. Let b be its attention-pooled detail logits. These outputs already exist; no new prediction head is needed.

Let t₀ and tⱼ be the newly computed teacher logits for the corresponding overview and detail regions. Let tᵍ be the retained, distinct center-crop teacher logits. All teacher values are detached. Fix T=4 throughout.

The unchanged deployed student distribution is

\[
p=\tfrac12[\operatorname{softmax}(s_0)+\operatorname{softmax}(b)].
\]

Keep the complete successful ordinary-KD objective:

\[
H=\tfrac12[\mathrm{CE}(s_0,y)+\mathrm{CE}(b,y)],\qquad
G=0.75H+0.25T^2\mathrm{KL}\!\left(
\operatorname{softmax}(t^g/T)\,\|\,
\operatorname{softmax}(\log p/T)\right).
\]

As before, compute log p through logaddexp of the branch log-softmax values. Do not replace the probability mixture by averaged logits. The hard-label coefficient remains **0.75 in every arm**; adding an auxiliary loss does not renormalize G.

#### Ordinary matched-view control

\[
V=\frac{T^2}{10}\sum_{j=0}^{9}
\mathrm{KL}\!\left(\operatorname{softmax}(t_j/T)
\,\|\,\operatorname{softmax}(s_j/T)\right).
\]

This supervises actual region logits, not attention weights or the pooled detail prediction repeated nine times. It does not give every crop the full-photo teacher answer or a new hard disease/category label.

#### Proposed relative-evidence component

For each detail view define

\[
r^S_j=\operatorname{softmax}((s_j-s_0)/T),\qquad
r^T_j=\operatorname{softmax}((t_j-t_0)/T),
\]

\[
R=\frac{T^2}{9}\sum_{j=1}^{9}\mathrm{KL}(r^T_j\,\|\,r^S_j).
\]

These are **relative-evidence distributions**, not probabilities that the detail crop belongs to a flower class and not application confidence percentages. For any classes c and d,

\[
T\log(r_{j,c}/r_{j,d})
=(z_{j,c}-z_{j,d})-(z_{0,c}-z_{0,d}).
\]

Thus the target describes how a class margin changes when moving from the overview to that detail. It can ask the student to become less certain, reverse a preference or preserve one; it does not require all views to agree. Use all 102 classes: no evaluation-informed competitor selection or confidence gate.

Use stable log-softmax arithmetic. Gradients flow through both sⱼ and s₀; neither student term is detached. All teacher terms are detached. Average each KL over photographs, sum over classes, then average over the declared number of views.

**Important mathematical limitation:** perfect per-view probability matching already implies R=0. R is an additional coupling of the same prediction errors, not independent information or an automatically novel supervisory signal. It can also overemphasize relative changes among unlikely classes. Testing whether this emphasis helps is the experiment.

### 3. Four proposed conditions

| Arm | Objective | Question |
|---|---|---|
| A: ordinary KD | G | Does the established recipe reproduce under the new matched execution? |
| B: ordinary view-matched KD | G + 0.25 V | Do corresponding teacher targets alone improve recognition? |
| C: proposed relative-evidence KD | G + 0.25 V + 0.10 R | Does the relative component improve on ordinary view matching? |
| D: disrupted relative correspondence | G + 0.25 V + 0.10 Rπ | Does correct pairing matter for the extra component? |

The new coefficients 0.25 and 0.10 are **proposed fixed engineering choices**, not values selected from results or proven optimal. There is one declared recipe per arm, no coefficient sweep. C and D have identical loss structure and weights; B is the no-relative-term ablation. Equal scalar weights do not guarantee equal gradient norms or compute, so both loss components and measured resource use must be reported.

All B/C/D receive exactly the same teacher information, student views, hard-label coefficient and global KD targets. A intentionally omits the new view supervision. D leaves both G and V completely unchanged; only the teacher association inside R is disrupted.

#### Exact disrupted mapping

For each training image and epoch, generate a deterministic permutation π of the nine detail indices with no fixed points. Sort the indices by SHA256 of the UTF-8 string `flowers102-relative-evidence-v1|image_id|epoch|detail_index`, replacing the last three fields with unpadded decimal integers (epochs 1–20, detail indices 1–9). Break a hypothetical hash tie by index. Map each index in this order to the next, cycling the last to the first. Store the complete mapping schedule before training.

This is a nine-cycle permutation, not a claim of sampling uniformly from every possible derangement. The schedule is the same across all student seeds and does not consume their model/data-order random streams. In Rπ use softmax((tπ(j)−t₀)/T) for student view j. Every detail target is used once per photograph, the overview anchor is untouched, and no other photograph's information is introduced. Image/epoch-dependent mapping avoids prescribing a single fixed inverse association; it does not prove that every possible shortcut is absent.

C beating D alone would not establish usefulness: a deliberately mismatched target may simply be harmful. C must also beat A and B. This control tests the association in this particular loss, not a causal explanation of the historical 110 regressions.

### 4. Matching and selection

Propose **four conditions × seeds 17, 29, 43 = 12 fresh fits**. These are a new controlled study, not another ordinary-KD temperature grid. Preserve the historical selected result unchanged and report it alongside the new A; do not choose whichever historical baseline makes the new method look best.

All four arms start from the same pinned ImageNet initializer and fresh heads, not from trained KD checkpoints. Match full initial-state and per-epoch order digests within each seed. Keep Compact's existing 20 epochs, batch 12, 1,700 updates, optimizer, learning rates, trained encoder blocks, frozen BatchNorm statistics, deterministic views and final fusion. No extra hard-label crop supervision, augmentation, schedule, backbone or selector change is bundled into the treatment.

Each arm has the same 20 validation checkpoint opportunities; highest accuracy wins, ties keep the earlier epoch. No new hyperparameter selection or per-seed recipe choice. If a recipe fails numerically, preserve the failure and do not replace it silently. A clear implementation defect requires separate correction and documented disposition before any future rerun.

Identical student forward counts do not mean equal training time. Record extraction time once, all fit times, peak memory and inference equivalence. No teacher or extra R/V computation is used at deployment.

### 5. Findings required before claiming benefit

Report all 12 fits, all 102 classes and exact paired C−A, C−B and C−D outcomes. Include B−A so a simpler successful method receives credit. For each contrast report accuracy/macro recall, net correct counts, corrections, regressions and class changes per seed; repeated seed evaluations are not independent photographs.

The proposed minimum development evidence is a positive mean C−A and C−B, with C−B positive in all three seeds. Report effect sizes rather than equating a one-photo gain with a large practical improvement. C−D is supporting correspondence evidence, not a substitute for beating B. If only B improves, retain B and reject a contribution claim for R. If C does not beat the appropriate controls, close this formulation without another unapproved sweep.

These criteria do not yield statistical significance, independent confirmation or novelty by themselves. The validation set has informed teacher selection, KD selection and this design. Final test access remains a separate decision after method, selection and overlap policy are fixed. Previously recorded duplicate candidates and pretraining-exposure limitations remain in force.

### 6. Checks before any native release

Preparation, if this design is approved, should use generated fixtures to verify:

- Exact EXIF/original-coordinate crop parity, including odd image dimensions; no nested center crop.
- Closed train-only target IDs, all ten views, encoder/head provenance and source hashes.
- A reproduces the existing G; V weight zero reduces B to A; R weight zero reduces C to B.
- Class-independent logit shifts leave R unchanged; perfect matching gives zero KL; an identical overview/detail produces a uniform relative distribution.
- R permits different view predictions, and its class-margin identity holds numerically.
- Teacher gradient absence, intended student gradients, finite stable reductions and unchanged inference/state-dict keys.
- The disrupted mapping preserves every within-photo target exactly once, changes no overview/global/ordinary-view target, has no fixed points and does not alter data order.
- Matched initialization, data order, checkpoint selection, all-seed accounting and failure/custody behavior.

The future remote stage must independently verify actual teacher-view extraction and real tensor outputs; generated tests cannot certify crop-teacher quality or CUDA readiness. Preserve new targets, selected and last checkpoints, optimizer/RNG, predictions, histories, source and control receipts with destination count/size/hash readback before a separately authorized Stop.

**Not runnable yet:** the design needs review, source implementation/generated verification, a sealed package, and fresh bounded resource authorization covering extraction, fitting, audit and backup. Existing stopped hosts are not automatically restarted. No real images, models, tensors or feature arrays are executed on the Mac for this proposal.

### 7. Attribution and limits

- [Beyer et al., Knowledge distillation: A good teacher is patient and consistent, CVPR 2022](https://arxiv.org/html/2106.05237v2) explicitly study corresponding teacher/student views, including Flowers 102. Their settings differ substantially from this bounded Compact study. View matching is a control, not our invention.
- [Jin, Wang and Lin, Multi-Level Logit Distillation, CVPR 2023](https://openaccess.thecvf.com/content/CVPR2023/html/Jin_Multi-Level_Logit_Distillation_CVPR_2023_paper.html) align predictions at instance, batch and category levels. The publisher abstract establishes related relational work; this proposal does not claim an exhaustive novelty review or that its equation is absent from prior literature.
- The unchanged global objective retains established temperature-scaled KD attribution in the completed methods. DINO's stronger pretraining and Flowers retrieval-source disclosure remain explicit.

The proposed contribution would be empirical evidence for a specific additional transfer objective at unchanged student deployment cost, contingent on matched-control gains and a fuller literature comparison. No firstness, guaranteed gain or representation-bottleneck diagnosis is asserted.

### 8. Review and handoff

**Affected rubric:** experimental design, implementation depth, reproducibility, evidence-based critical discussion and accurate attribution. This document supports design quality only, not a new measured result or institutional approval.

**Ownership:** Main-only specification; registered A/B/C remain on hold. This is Main self-review, not independent-person acceptance.

**Self-review:** separates old global targets from new aligned-view targets; holds hard-label weight fixed; exposes the relative loss's redundancy at exact matching; isolates within-photo disruption; discloses new teacher preprocessing and unknown crop reliability; retains all historical findings and test exclusion. New numerical coefficients and success floor are explicitly proposals.

**Files changed in this milestone:** this specification; current headers in PROJECT.md, idea_brief.md, docs/source_of_truth.md, docs/decisions.md, docs/project_status.md, docs/next_actions.md, docs/contribution_matrix.md and docs/weekly_reports.md. No experimental source, result, checkpoint, demo or provider state changed.

**Next handoff:** human review of the proposed equations, four conditions and fixed coefficients. Approval would permit a source-preparation plan; it would not by itself authorize teacher extraction, a GPU start or protected-test use.

---

## FLOWERS102_FINAL_EVALUATION_PROTOCOL.md — Flowers 102 final evaluation — protocol v1

> Original path: `docs/research/FLOWERS102_FINAL_EVALUATION_PROTOCOL.md`

## Flowers 102 final evaluation — protocol v1

16 October 2026 · Main Supervisor · Protocol ID: leaflab_flowers102_final_eval_v1

**Status: prepared for human review; execution locked.** The Initiator's “yes go ahead” authorizes preparing this protocol after the analytical review. It does not authorize test inference, a GPU start, new training, acquisition or deployment. The rules below are the fixed v1 handoff proposed by Main. They are recorded before any Flowers test prediction has been produced for these models; human review and a separately admitted evaluation package precede execution.

### 1. Decision and scope

Evaluate the **existing twelve selected Compact checkpoints**, A/B/C/D × seeds 17/29/43, once on the official test population. Do not train again, refit with train+validation, search coefficients, replace seeds, reselect epochs or ensemble their predictions.

The question is whether the measured validation improvements persist on outcome-held test photographs under a frozen inference procedure:

| Contrast | Question | Interpretation boundary |
|---|---|---|
| B−A | Does corresponding-view supervision improve the ordinary-KD student? | Tests the complete added V objective, not correspondence in isolation from all auxiliary supervision. |
| C−A | What is the total improvement of the relative candidate over ordinary KD? | Do not credit the whole difference to R. |
| C−B | Does adding R improve on ordinary view matching? | Incremental recipe benefit, not proof of new information or novelty. |
| C−D | Does correct pairing inside R improve on disrupted pairing? | Both arms retain correctly matched V; not a test of removing all correspondence. |

All four contrasts are mandatory. All four form the single primary macro-recall comparison family; no comparison is promoted or removed after seeing test results.

**Alternative designs considered:** a B/C-only evaluation is smaller but drops the ordinary baseline and decisive mechanism control; a train+validation refit would use more labels but changes the trained systems and requires a new study. This protocol instead preserves the original A/B/C/D checkpoints so it answers the current question directly.

The historical DINO recognizer remains a high-accuracy **validation reference**, not a fifth arm or a claimed test result. No DINO encoder, teacher-target cache or teacher fitting is required for this evaluation. A future teacher test comparison needs its own explicit scope amendment before results; it is not silently added here.

### 2. What is already established

The completed [view-transfer findings](FLOWERS102_VIEW_TRANSFER_FINDINGS.md) report A/B/C/D mean validation accuracy 88.4314/92.2222/92.9739/92.9085%. All twelve fits finished twenty epochs, with selection by earliest maximum validation accuracy. The same 1,020 validation photographs were repeatedly exposed; these are not independent confirmation.

The [methods](FLOWERS102_VIEW_TRANSFER_METHODS.md) preserve training, preprocessing, source, checkpoint and custody details. Ordinary KD and view matching retain their existing-work attribution.

The supplied relative-control analysis is consistent with the implementation: at identical detached teacher/student logits and equal view weights, the R and Rπ direct overview-logit gradients agree. Detail gradients and the shared-encoder update need not agree. This elementary identity does not explain the observed C/D near-tie, prove equivalence, or establish novelty. No real teacher-cache analysis is added to this final-evaluation scope.

### 3. Exact checkpoint freeze

The machine-readable [protocol lock](../../outputs/flowers102/final_evaluation_preparation_20261016/protocol-lock-v1.json) lists every full path, size, SHA256, arm, seed and original selected epoch. Each selected file is **4,583,051 bytes**; twelve files total **54,996,612 bytes**.

All twelve byte hashes and actual file sizes were checked during this preparation against both the completed summary and original custody inventory. No checkpoint was deserialized or executed locally.

Paths are relative to the project root:

    outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/run/<condition>-<seed>/selected.pt

A=ordinary, B=view_matched, C=relative, D=disrupted.

| Arm | Seed | Original selected epoch | Selected checkpoint SHA256 |
|---|---:|---:|---|
| A | 17 | 15 | 4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e |
| B | 17 | 20 | b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd |
| C | 17 | 18 | 1e1d71b1b6e14e75ce9a741a87fda7bca489b125cfa417a1182b5478a7036d3a |
| D | 17 | 18 | 203476465d85d3bbe8d82fc868837fb0c67360f3b556cc48e061a80f38a3c1b8 |
| A | 29 | 10 | ac1e0cd9b3fb7ba1e02abe48f9bd5dca340f786d0175ff4756377cd7c610ecad |
| B | 29 | 20 | 1735f91e61638d19737a00965bc1979cd7424afb1259f2e926c8af61eff1f5f8 |
| C | 29 | 20 | d9b2f79db30011b277a449eb6046f9deaa8ad7d051ad7a534c19d00bc7a0fa5a |
| D | 29 | 20 | d35b62ffa6f336f95ed36648ea2d80f7c0fef527228427973a8ad5d71c6661d2 |
| A | 43 | 15 | 4aa5acd2e21225077395e2d10c2815f106e52a1dcbc4589e2ef9d93ca5b414b4 |
| B | 43 | 19 | 6192f9a580bfe533c9ce089f579cc4dc1c127f3c0f723991a96318ff9ccb9f07 |
| C | 43 | 20 | 89c6a6b9ffb34abc46ce8304233302db3174cf1ca978226fe51e051e45e51b6f |
| D | 43 | 19 | e82ea7ed830ebb8d0929bccc2c9d48681833d05d4463cff0f30e017d90fb6354 |

These are **selected.pt**, never last.pt or an earlier historical run's matching name. Last checkpoints and optimizer/RNG records remain preserved but are not evaluation candidates. Test accuracy cannot select one “best seed”; report all seeds and the arithmetic mean. The mean is a summary of three separate recognizers, not a deployed voting ensemble.

Native loading must use strict state-dictionary matching and verify the checkpoint metadata, task, condition, seed, epoch, architecture and byte identity. Missing or mismatched files stop admission; there is no substitution.

### 4. Data identity, exposure and access separation

Use the original Oxford Flowers 102 split: 1,020 train, 1,020 validation, **6,149 test**, 102 zero-based labels. Do not alter labels or the official partition.

The existing preparation record pins these original assets:

| Asset | Bytes | SHA256 recorded at original intake |
|---|---:|---|
| 102flowers.tgz | 344,862,509 | 2d01ecc807db462958cfe3d92f57a8c252b4abd240eb955770201e45f783b246 |
| imagelabels.mat | 502 | 4903e94206bac23bf772aadf06451916df56b58fc483a62db32a97b82656651d |
| setid.mat | 14,989 | 46b8678f91fd95d3c8f4feab80d271a6c834a1dd896fe29fd3e6ad9ce5c8dccd |

These are retained intake identities, not a claim that the original archive was downloaded or reverified in this turn. The train/validation manifest hash is ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de.

The held-test inventory exists at outputs/datasets/flowers102_official_20261015/held-test.json. **It was not opened in this preparation.** No test labels, pixels, model outputs or visual cases were inspected. Only the already-exposed CPU-audit/duplicate metadata and development manifest were used to specify membership rules. The existing duplicate ledger hash is 28f9cff20e9cedaf98bb1f85fa348fcad71e537c8f65dd19de7c3a10b1ab3aa5.

Before a later authorized run, the admission step must bind all 6,149 IDs, image byte hashes/sizes and official labels to the original intake, record the exact test-manifest hash, and verify zero ID overlap with development. This is a **future release prerequisite**, not completed data admission today.

Create separate image-input and label-scoring manifests. The forward path receives IDs, bytes and hashes, not labels. Labels enter the scorer only after all twelve prediction files are sealed and coverage-checked. This is procedural outcome isolation, not a claim of an independent blinded human custodian.

Historical CPU intake decoded all 8,189 images for integrity/signature checks. Thus “outcome-held official test” is accurate; “never accessed photographs,” “guaranteed physically independent samples” and “known pretraining-free test” are not. Broad DINO/ImageNet pretraining exposure, repeated development selection and unknown photographic subjects remain limitations.

### 5. Frozen overlap policy

The original [CPU preparation record](../../outputs/research_notes/2026-10-15_leaflab_flowers102_preparation.md) documented four exact same-byte/same-class pairs and twenty-two unadjudicated perceptual candidates. No new duplicate search, threshold tuning, visual adjudication, relabeling or selective deletion is authorized here.

Compute all three populations from the **same complete prediction files**, with identical rules for every arm and seed:

| Population | Images | Fixed rule | Role |
|---|---:|---|---|
| Canonical | 6,149 | All official test IDs | Primary benchmark; disclose known overlap. |
| Exact sensitivity | 6,145 | Exclude 7309, 8067, 7328, 7886 | Secondary overlap/de-duplication sensitivity. |
| Candidate sensitivity | 6,111 | Exact exclusions plus all 34 test endpoints of the frozen near-candidate edges | Conservative secondary sensitivity; not a newly certified clean dataset. |

Exact exclusions are predetermined without model outcomes:

- 7309 duplicates training image 7307.
- 8067 duplicates validation image 8077, which influenced checkpoint/model selection.
- Within test-only pair 7323/7328, retain lower ID 7323.
- Within test-only pair 7885/7886, retain lower ID 7885.

The candidate policy excludes **both test endpoints** of every flagged test/test candidate, including cross-label candidates. For train/test or validation/test candidates, exclude the test endpoint. It makes no claim that a flag is a true duplicate. Removing all incident test endpoints also removes every test member of a connected chain containing such an edge; no favorable representative is selected from a near-candidate cluster.

The final candidate exclusions are:

    842, 926, 1186, 1757, 1774, 1827, 1844, 1858, 1862, 1867, 1870, 1887, 1889, 1906, 1933, 1941, 1959, 2009, 2056, 2135, 2154, 2570, 2575, 3285, 3293, 3311, 3351, 5125, 5128, 6539, 7040, 7303, 7304, 7309, 7328, 7886, 8067, 8080

The 34 near-candidate test IDs were derived by subtracting the known development IDs from the existing edge endpoints, not by reading test labels. Their union with the four exact exclusions is 38 IDs. The lock records both lists.

After authorized label admission, publish per-class support for each population before outcome scoring. All 102 classes must remain represented; if not, stop and report the protocol inconsistency rather than silently averaging fewer classes.

Do not designate a sensitivity subset as primary because its result is better. Publish canonical and both sensitivity outcomes together. These exclusions address recorded relations only, not unknown subjects or pretraining overlap.

### 6. Frozen inference procedure

Use the archived Compact102 architecture and input code, identified in the lock. The parent source remains immutable; a later evaluation-only wrapper must not relax or replace the existing train/validation guard in place.

- One complete overview plus nine half-width/half-height detail crops at offsets {0,0.25,0.5}², row-major.
- EXIF orientation correction, RGB, floor/ceil crop bounds, direct bilinear resize of each full rectangle to 224×224.
- ImageNet normalization: mean (0.485,0.456,0.406), standard deviation (0.229,0.224,0.225).
- Float32, no mixed precision or TF32, deterministic algorithms, evaluation mode, no gradients or optimizer.
- Batch size 12; sorted ascending image IDs; no shuffle, random augmentation, crop search or test-time augmentation.
- Model output is 0.5 × [softmax(overview logits) + softmax(attention-pooled detail logits)].
- Predict maximum final probability; exact ties choose the smallest zero-based class index. No abstention, calibration, threshold fitting or seed ensemble.
- Loader workers 4, torch CPU threads 2. Use the parent's pinned runtime unless a separate pre-test compatibility amendment is reviewed.

The parent runtime was Python 3.11.16, PyTorch 2.11.0+cu126, torchvision 0.26.0+cu126, NumPy 1.26.4, SciPy 1.17.1 and Pillow 12.2.0. An admission failure is not permission to silently change versions or precision.

A future native parity gate must reload every selected checkpoint and reproduce its complete **1,020 saved validation predictions** before any test inference: identical predicted labels; final probabilities and branch logits within atol=1e-5, rtol=1e-5; correct fusion; unchanged model-state digest. Any discrepancy is investigated before test release, without tolerance tuning against test outputs. This is verification, not another validation-based selection opportunity.

Fixed test queue: seed 17 A/B/C/D, then seed 29 A/B/C/D, then seed 43 A/B/C/D. Required coverage is **73,788 checkpoint–photo predictions** on **6,149 distinct photographs**. The ten input views are not ten independent evaluation samples.

### 7. Metrics and units

For arm a, seed s and population P:

    Accuracy(a,s,P) = correct photographs / number of photographs.
    Recall(a,s,c,P) = correct class-c photographs / class-c support.
    MacroRecall(a,s,P) = (1/102) × sum over classes of Recall(a,s,c,P).

**Primary endpoint:** arithmetic mean of macro recall over seeds 17/29/43 on the canonical population. **Secondary endpoint:** arithmetic mean of micro accuracy over the same seeds. Unlike validation, test classes have unequal support; never substitute one endpoint for the other.

For each contrast and seed, report candidate minus reference in percentage points for both endpoints. Then report the mean of the three paired differences. For every arm/population, publish all seed values, mean, sample standard deviation (ddof=1) and range. The three-seed standard deviation describes these runs; it is not a confidence interval over every possible training seed.

Mandatory supporting output:

- Per-seed 102×102 confusion matrices, every class's support and recall.
- Class-level recall changes, corrections and regressions for all four contrasts.
- Per-seed paired corrections, regressions, net correct and exact changed image IDs.
- Totals over seeds clearly labeled “seed–photograph records”; never claim 18,447 independent photographs.
- Invalid/missing outputs and failures, even if the complete-result gate fails.

Correction = candidate correct/reference wrong; regression = reverse. Correct−regressed equals the change in correct count and determines **micro accuracy**, not macro recall under unequal class support. Class-averaged recalls are required for the primary contrast.

### 8. Prespecified conditional uncertainty

This section is a Main-selected analysis rule for review, not an already computed interval or a promise of population-level significance.

Use **20,000 paired, within-class cluster bootstrap replicates**. The cluster is an exact-byte duplicate component within test; canonical clusters include {7323,7328} and {7885,7886}; all other test IDs are singletons. Exact and candidate sensitivities leave singleton units. Do not treat three seed outcomes on the same image as separate sampling units.

Algorithm:

1. Keep the twelve fitted models fixed. For a given population, sort classes 0–101, then clusters by minimum image ID, with members sorted ascending.
2. Within each class, sample its original number of clusters with replacement. Include every member of each sampled cluster, with multiplicity.
3. Apply the **same sampled clusters to every arm and every seed**. Recompute class recalls, average classes equally for macro recall, then average the three seeds equally. For micro-accuracy uncertainty, weight sampled class recalls by that population's original class proportions.
4. Use NumPy Generator(PCG64), seed 20261016 for canonical, 20261017 for exact sensitivity and 20261018 for candidate sensitivity. Consume draws in replicate-major, class-major order. Save the resampling recipe and output distribution.
5. Use a two-sided **basic bootstrap interval**: [2θ−Q(1−α/2), 2θ−Q(α/2)], with NumPy linear quantiles. Do not switch interval methods after observing results.

For the four canonical primary macro-recall contrasts, use α=0.05/4=0.0125: **98.75% individual intervals**, tails 0.00625 and 0.99375. This applies a Bonferroni family adjustment. Its coverage is only as good as the underlying approximate bootstrap intervals and sampling assumptions; it is not an exact finite-sample guarantee.

Use ordinary 95% intervals for each arm's metric, secondary micro-accuracy contrasts and both sensitivity analyses, clearly labeled **descriptive, unadjusted and not additional confirmatory tests**. Do not run post-hoc significance tests on 102 classes or change the primary family. If a resampled distribution is degenerate, disclose that fact; a zero-width interval is not proof of universal certainty. No observed test p-values exist yet.

This pairing follows the principle documented by [SciPy's bootstrap reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html); the family adjustment follows [NIST's Bonferroni explanation](https://itl.nist.gov/div898/handbook/prc/section4/prc473.htm). The particular class/cluster scheme above is this protocol's design, not a claim that a default library call automatically implements it.

Intervals are conditional on these selected checkpoints, the recorded class population, and independence of units beyond the known exact relations. Unknown subject/near-duplicate dependence and training-seed uncertainty are not solved by this bootstrap. The candidate sensitivity is a robustness check, not a proof of those assumptions.

### 9. Decision rules and permissible conclusions

Separate the observed effect, uncertainty, practical value and mechanism.

| Result | Permissible conclusion |
|---|---|
| Positive mean contrast but interval crosses zero or seed directions differ | Observed test gain with uncertainty/seed dependence; do not call the improvement consistently confirmed. |
| Positive primary mean, adjusted conditional lower bound >0 and positive primary difference in all three seeds | Directionally supported improvement for these fixed models under the declared conditional analysis. |
| Canonical gain but an exact/candidate sensitivity mean reverses or loses all-seed positive direction | Report the canonical gain with overlap sensitivity; do not call it overlap-robust. |
| C−B supported but C−D unresolved | Retain the incremental empirical benefit, without a demonstrated pairing-specific advantage. |
| C−D supported | Evidence for incremental correct pairing inside R, given unchanged matched V; not full causal identification or a novelty proof. |
| C−D close to zero / interval includes zero | Insufficient separation; not proof of equivalence or that view correspondence is unnecessary. |
| Zero or negative primary difference | Report it without a rescue sweep or replacement endpoint. |
| Incomplete coverage, source mismatch or failed audit | Incomplete evaluation, no full-test success claim. |

No minimum practically important effect or equivalence margin has been justified by the Initiator. None is invented retrospectively. Always report effect size and all harms; statistical direction alone does not establish a useful deployment trade-off.

For B, the key comparison remains B−A. For C, report both C−B and C−A, while C−D constrains the mechanism explanation. A favorable C−A cannot compensate for an unresolved C−B or C−D claim.

No result automatically promotes a checkpoint into LeafLab, alters the tomato demo, establishes field validity, earns an institutional grade, or authorizes submission.

### 10. Execution gates — all still prospective

No evaluator is implemented or launched by this document. The next engineering milestone, if approved, is an **evaluation-only** module in the existing isolated project worktree, with generated fixtures and JSON/byte checks. It must preserve the original twelve-fit package and all existing guard behavior.

Before real execution, require:

1. Human review of this protocol and any explicitly versioned pre-outcome amendment.
2. A separate evaluation-only source/package with fail-closed authority: explicit test release, exact manifest/checkpoint/source hashes, exact host identity, fixed original-start deadline and backup/Stop plan.
3. Generated checks for unequal class support, duplicate groups, sample pairing, all four contrasts, metric denominators, all-seed completeness, fixed exclusions, checkpoint substitution rejection, safe archive paths and failure journaling.
4. A native reload/parity gate using development data, with all twelve checkpoint identities verified on the admitted remote host.
5. Image-only forward manifests and a separately sealed scoring-label manifest; exact 6,149-row membership/hash readback before inference.
6. One finite queue with durable per-checkpoint prediction files. Progress displays counts/resources only; no partial test accuracy, case inspection or adaptive stopping.
7. Complete prediction sealing before label-based scoring. A second JSON-only audit independently reconstructs fusion/argmax, counts, supports, means, contrasts, subset membership and uncertainty from retained rows.

The runner must not call training functions, load an optimizer, compute teacher targets, perform test adaptation or make network acquisitions implicitly. Reuse existing lawful source assets; any missing asset, new destination or additional acquisition is a separate scoped decision.

An infrastructure/data failure preserves all completed and partial artifacts with its exact exposure record, then closes within the approved bounds. There is **no automatic retry, restart, omitted-image repair or replacement run**. Any later recovery requires a documented decision that retains the original attempt and does not exploit exposed outcomes.

No old host is started, stopped again or deleted. Future exact-instance execution authority and allowance are separate; previous clocks and budgets do not renew.

### 11. Required final outputs and preservation

The future complete run must retain:

- Original protocol/lock and exact approval/authority receipts, source inventory and runtime.
- The twelve checkpoint identities (existing files need not be redundantly archived), test input/label-manifest identities and split/overlap policy.
- All twelve prediction files with image ID/hash, checkpoint hash, branch logits, final probabilities and argmax; labels joined only in scoring artifacts.
- Complete canonical/exact/candidate metrics, all seeds/classes/contrasts, bootstrap distributions/recipe, audit and failure records.
- Counts/timings/resource observations, without inferring a cross-host speed advantage or claiming new latency benchmarks.

Expected future Markdown deliverables are FLOWERS102_FINAL_EVALUATION_FINDINGS.md, FLOWERS102_FINAL_EVALUATION_METHODS.md and FLOWERS102_FINAL_EVALUATION_CLASSES.md under docs/research. They are **not created as empty result placeholders now**.

Preserve new unique results in a modest inventoried Mac archive; verify every destination file count, size and SHA before notifying the exact-instance inventory/destination/verification and issuing its authorized Stop once. Independently verify Stopped/Exited. Never delete automatically. Do not retain a running GPU while writing local reports. Mac scope remains JSON, generated tests and byte storage—no real image/model/tensor/feature execution.

### 12. Preparation verification and handoff

**Completed now:** reviewed parent methods/source/results and original intake limitations; byte-verified twelve selected checkpoints totaling 54,996,612 bytes; matched all SHA/size records to the summary/custody; pinned inference source and already-exposed metadata; derived the 4-ID and 38-ID exclusions without reading the held-test manifest or labels; wrote this protocol and machine-readable lock.

**Not completed:** evaluation runner/package, fresh test admission, remote parity pass, test predictions, test metrics or test-based claims. No provider action, acquisition, model execution or promotion occurred. The latest saved closeout records instance 56207047 Exited/Stopped.

The preparation verification is Main's self-review, not independent-person acceptance. A routine read-only inventory query initially had a syntax typo; it was corrected before creating the lock. It changed no source, model, data or experiment.

**Affected rubric:** experimental design, reproducibility, technical verification, results/discussion and academic attribution. **Assumptions:** official labels accepted; known relations captured by the frozen ledger; unknown physical subjects and pretraining overlap remain. Human authorship, citation checks, understanding and institutional submission approval are not inferred from AI work.

**Files changed:** this protocol; the protocol-lock and preparation receipt/checkpoint; current project/navigation/decision/status/next/contribution/weekly records. Completed findings/methods/classes, sealed sources, checkpoints and the demo remain unchanged.

**Next handoff:** Initiator reviews this written protocol. A/B/C persistent owners stay on hold; Main owns this bounded preparation. A later “build the evaluation package” authorizes generated-tested source preparation only unless protected-test execution and resource authority are explicitly included. This document by itself opens neither gate.

---

## FLOWERS102_FINAL_EVALUATION_METHODS.md — Flowers 102 final evaluation — methods and execution record

> Original path: `docs/research/FLOWERS102_FINAL_EVALUATION_METHODS.md`

## Flowers 102 final evaluation — methods and execution record

16 October 2026 · Main Supervisor · Attempt 1 on instance 56251240

### Scope and actual outcome

This was an evaluation-only attempt using twelve already-trained Compact checkpoints. **Setup succeeded; all validation forward passes completed; numerical parity failed; the protected test was never released.** No new model was trained. The GPU is now verified stopped, with all unique remote evidence in Mac custody.

Read [findings](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_EVALUATION_FINDINGS.md) for the numerical failure and all-seed outcomes. This record distinguishes executed steps from the unexecuted final-test plan.

### 1. Authorization and safeguards

The Initiator’s “ok” approved the explicit bounded sequence: pinned-runtime setup, validation first, conditional protected-test evaluation only after validation passed, verified Mac preservation, and Stop—not Delete. The resource window was anchored to the original provider start, not to upload or inference time. No retry, new training, tuning, replacement models, new rental, old-host action or demo change was included.

Main alone operated this attempt; A/B/C remained on hold. No independent-person review or approval is fabricated. Source and package hashes protected scientific identity; single-use phase claims prevented accidental duplicate execution. Independent operating-system timeouts bounded setup and worker execution, with interrupt/kill escalation. Identity and process-birth records were checked before process actions; owned live process groups were absent before preservation.

Original provider start: **2026-10-16 13:28:41.756 UTC**. The original research and compute-Stop bounds were 17:08:41.756 and 17:28:41.756 UTC. The actual failure was closed and provider Stop verified by the 13:43 UTC observation, well before either deadline.

### 2. Hardware and pinned runtime actually used

| Property | Observed value |
|---|---|
| Instance / provider host / machine | 56251240 / 102063 / 18166 |
| GPU | NVIDIA RTX 4090, 24,564 MiB |
| RAM / effective CPU cores / allocated disk | 32,071 MiB / 10 / 50 GB |
| Hostname | b51fdff2e4c2 |
| Boot ID | 7176e6e0-7406-497f-9d09-78614b51417d |
| GPU UUID | GPU-d4264995-9dfe-138e-4277-14979ed2a5f3 |
| Driver observed during admission | 550.120 |
| Python / CUDA runtime | 3.11.16 / 12.6 |
| PyTorch / torchvision | 2.11.0+cu126 / 0.26.0+cu126 |
| NumPy / SciPy / Pillow | 1.26.4 / 1.17.1 / 12.2.0 |

A separate run environment was installed once. Runtime versions and a generated CUDA operation were checked. The host driver was not modified. Runtime success is distinct from the later failed real-data parity gate.

Remote execution root:

    /workspace/flowers102_final_evaluation_56251240_20261016

Local operator source: [controls](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_56251240_20261016).

### 3. Frozen inputs and provenance

The [original protocol](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_EVALUATION_PROTOCOL.md) and [protocol lock](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_preparation_20261016/protocol-lock-v1.json) fix the twelve selected checkpoints, conditions, seeds, selected epochs, input recipe, numerical gate, test populations and future scoring rules.

| Identity | SHA256 |
|---|---|
| Protocol v1 | b6fe7dc6e8de7bfd2295e70809b7e4f4a82a9859499cd699e5aa47bac8da1fb1 |
| Lock v1 | 4a9e60010acb96a4d8eca8dbab2dc57d9c2eefa2de546562d61620833963998a |
| Package inventory | 9f90a935b7a8e24dcc73cdff45fd6be3e8500bb6e6a902ab223bf505474d690a |
| Uploaded package archive | 6d9ca57d6b1841f257412054df92b1d1e4af3c8ecccffb23a18b454599859737 |

The single upload contained **1,075 inventoried payloads / 221,541,490 bytes**; its compressed archive was 139,593,967 bytes. All destination payload identities were verified before inference. The twelve selected checkpoint files total 54,996,612 bytes. They are original selected checkpoints, not last checkpoints or newly chosen epochs.

The package included 1,020 validation images and twelve saved validation-output references. It contained **zero protected-test images or test-label rows**. Development metadata was retained for identity/split checks; no training image bytes or teacher cache were required. Neither the original full Flowers image archive, held-test inventory, nor protected MAT files were opened or transferred in this attempt.

Earlier preparation’s 46 generated checks are recorded in [readiness](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_EVALUATION_READINESS.md); they were not rerun here and do not constitute real-data parity acceptance.

### 4. Native validation procedure

The fixed queue was A/B/C/D for seed 17, then 29, then 43. A=ordinary, B=view_matched, C=relative, D=disrupted. Every selected checkpoint underwent byte verification, strict state-dictionary loading, metadata/provenance checks, and verification of the 1,114,194-parameter architecture. The selected epoch for every arm/seed appears in the findings.

The model and preprocessing came from the unchanged archived Compact source:

- MobileNetV3-small visual encoder.
- One complete overview and nine half-width/half-height crops at offsets {0, 0.25, 0.5}², row-major.
- EXIF correction, RGB conversion, fixed floor/ceil crop bounds, bilinear resize to 224×224.
- ImageNet mean/standard-deviation normalization.
- Overview classifier plus class-specific attention-pooled detail classifier.
- Final probability = 0.5 × [softmax(overview logits) + softmax(detail logits)].
- Maximum final probability supplies the predicted class; equal values choose the first zero-based index.

The native worker used float32, inference mode, evaluation mode, disabled gradients, no optimizer, deterministic algorithms, no mixed precision or TF32, and disabled cuDNN benchmarking. Batch size was 12, workers 4, torch CPU threads 2, sorted ascending image IDs, no shuffle or augmentation. Each validation image’s bytes and SHA were checked before decoding. The forward inputs had IDs and image identities, not labels.

For each checkpoint the worker retained all 1,020 rows with image/checkpoint hashes, both 102-class logit vectors, final probabilities and argmax. It also retained before/after model-state digests, selected epoch, checkpoint hash, measured elapsed time and peak GPU allocation. All twelve state digests were unchanged.

After all forward files were complete and sealed, the comparator required exact argmax identity and this scalar rule for all three vectors:

    |actual − saved| <= 0.00001 + 0.00001 × |saved|

The native comparator raised ValueError: “validation numeric parity failed.” A success receipt was not written, so conditional test admission could not proceed.

### 5. Timeline and process ownership

All times are UTC on 16 October 2026; add eight hours for Shanghai.

| Time | Evidence-backed event |
|---|---|
| 13:28:41.756 | Original provider start |
| 13:35:08.754 | Sole bounded setup issued |
| 13:37:10.948 | Setup clean exit 0; runtime/input/package checks complete |
| 13:37:46.408 | Sole parity release |
| 13:37:48.662 | Worker timeout issued |
| 13:39:42.466 | Parity worker failure recorded after complete twelve-file forward seal |
| 13:39:43.554 | Supervisor failure/wait record; worker exit 1 |
| 13:41:23.515 | Mac archive and every extracted payload verified |
| 13:43, minute-resolution observation | Fresh provider UI confirms Exited / intended Stopped |

Setup timeout: PID/PGID/SID 1107, birth ticks 154604788, 900-second independent limit. Parity outer timeout: PID/PGID/SID 1272, birth ticks 154620553. Worker timeout: PID/PGID/SID 1286, birth ticks 154620778. Exact birth records and logs are retained; these historical PID values must not be reused to act on a later process.

Preservation ran once after terminal failure and absence of owned live process groups. There was no restart, reissued parity phase or patched scientific source.

### 6. Observed resources, not a speed comparison

Each row below is the retained elapsed interval for a 1,020-image validation pass, including loader iteration and the worker’s post-pass state readback. It is not a standalone deployment-latency measurement.

| Checkpoint | Observed pass seconds |
|---|---:|
| A17 | 8.700 |
| B17 | 8.041 |
| C17 | 7.926 |
| D17 | 8.208 |
| A29 | 8.250 |
| B29 | 8.036 |
| C29 | 8.581 |
| D29 | 8.563 |
| A43 | 8.493 |
| B43 | 8.029 |
| C43 | 7.814 |
| D43 | 7.961 |

Peak PyTorch allocated GPU bytes were 353,716,224 for each pass (about 337.3 MiB). This is not total device memory consumption, reserved memory, or a complete serving footprint. The interval and allocation are observations of this evaluator only; they do not demonstrate speed or memory superiority over earlier runs on other hosts or code paths.

### 7. Post-Stop diagnostic: JSON only

After verified Stop, [diagnose_parity.py](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_56251240_20261016/diagnose_parity.py) checked the retained seal and prediction hashes, joined validation references by image ID, and compared the three score fields, label choices and state receipts. The further [closeout analysis](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/closeout-analysis.json) reconstructs correct counts, all classes, paired changes and the exact violating coordinates.

No checkpoint was deserialized, no real photograph was decoded, and no image/model/tensor/feature computation ran on the Mac. Local work used JSON arithmetic, source inspection and byte verification only.

The diagnostic found two detail-logit violations, zero probability violations, exact overview-logit agreement, and zero changes to any class prediction. This local analysis does not convert the native failure into a pass.

Source inspection identifies possible execution differences to investigate, not a verified cause. No controlled native experiment was performed to isolate arithmetic, driver/kernel, batch-layout or configuration effects. A recovery decision must address compatibility without exploiting held-test outcomes or quietly weakening the frozen rule.

### 8. Test plan deliberately not executed

The immutable protocol intended a single twelve-checkpoint evaluation on 6,149 official test images, followed by canonical and fixed 6,145/6,111 overlap sensitivities. It fixes mean three-seed macro recall as primary, micro accuracy as secondary, and B−A/C−A/C−B/C−D contrasts. It also fixes 20,000 paired within-class cluster-bootstrap repetitions, PCG64 draws, 98.75% primary-family intervals and 95% descriptive intervals.

**None of those test results or intervals was produced here.** Protected admission, label-blind test inference, test scoring and bootstrap replay were not started. The absence of final-result files means “not run,” not zero accuracy or zero effect. The class appendix is explicitly validation-only.

The test remains outcome-held under the project’s documented history, not guaranteed physically independent or pretraining-free. Existing exact/candidate duplicate and broad-pretraining limitations remain in the original protocol; this attempt did not resolve or alter them.

### 9. Verified preservation and exact Stop

Destination: [Mac archive](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016).

The remote archive contains 68 unique payloads / 83,418,796 bytes, plus its inventory as the 69th member. The compressed archive is 35,447,284 bytes, SHA256:

    8539dea2cc96a394a869691f2fed71c45dd4b5f4b6f4198b3f467b78e690865e

Payload inventory SHA256:

    85d07f4a423dd2492b8e3dd91b0618292f7ee33029e8794d896c506c8a47e4ba

The [Mac readback](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/mac-readback.json) confirms every payload count/size/hash, archive membership and safe extraction. Checkpoint bytes were already preserved locally in the sealed kit; public image/runtime assets were not redundantly archived. A separate supplement inventories local operators, diagnostics, Stop evidence and these reports without rewriting the original remote archive.

Main notified the Initiator of the exact instance, inventory, destination and passed readback before Stop. One confirmed Stop was issued through the existing authenticated provider UI. A fresh page reload and exact-instance expanded details independently showed Current Exited and Intended Stopped. No Delete was used. A read-only local API attempt had returned HTTP401 before any write; no API Stop was issued. No credentials were saved in these artifacts.

The [provider receipt](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/provider-stop-readback.json) records the observed UI outcome and its minute-level timestamp. GPU shutdown did not depend on finishing local prose. No new monitor, restart or recurring follow-up was created for this completed closeout.

### 10. Source map, verification and handoff

The immutable [native evaluator](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/operator/source/experiments/flowers102_final_eval/native.py) owns remote inference and state verification. [contracts.py](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/operator/source/experiments/flowers102_final_eval/contracts.py) defines the unchanged numerical comparison. The sealed source tree also retains launch, workflow, admission, scoring, statistics, package and preservation modules; the last three test-analysis stages were not executed.

Executed-result evidence includes the [seal](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/run/predictions/seal.json), [native readbacks](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/run/native-readbacks.json), [failed worker exit](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/run/exit.json), [preservation readback](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/preservation-readback.json) and local custody/Stop records. Historical attribution is retained in [view-transfer methods](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md); ordinary KD and view-matched distillation are not renamed as new algorithms.

Affected rubric criteria: experimental control, implementation depth, reproducibility, integrity and critical discussion. Self-review reconciled all-seed/class counts, every violating coordinate, source identity, failure status and custody; it is not independent-person review, novelty proof or final-test confirmation. No submission, grade or institutional approval is claimed.

Files changed for this attempt were exact-host operator/control files, local analysis and closeout reports, and additive project records. Frozen scientific source/protocol/checkpoints and prior reports remain unchanged. Next handoff is Initiator review of this failed-gate report and any separately authorized compatibility investigation—not automatic retry.

---

## FLOWERS102_VALIDATION_REPLAY_V2_METHODS.md — Flowers 102 corrected validation replay: methods and execution record

> Original path: `docs/research/FLOWERS102_VALIDATION_REPLAY_V2_METHODS.md`

## Flowers 102 corrected validation replay: methods and execution record

16 October 2026 · Main Supervisor · Package v2, unchanged scientific protocol v1

### 1. Purpose and scope

The task was to execute the already verified minimal evaluator correction across the full validation gate, preserve its evidence and stop the exact fresh GPU instance. It was not a model-development experiment.

The user supplied fresh SSH and accepted the proposed finite setup/replay/backup/Stop scope. The window remained anchored to the original provider start, with a one-hour total ceiling and a twenty-minute preservation reserve. Protected-test release was explicitly excluded. No further routine approval was requested within that scope.

Main performed this execution; existing A/B/C owners stayed on hold. No replacement agents or independent-person review were used.

### 2. Frozen inputs and minimal correction

The [v2 readiness record](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_EVALUATOR_V2_READINESS.md) documents the completed preparation, 47 distinct generated checks and source difference. Those completed tests were not rerun during this execution.

Only the native evaluator, its regression tests and run guide differ from v1. The other 1,072 payload files are byte-identical, including all twelve checkpoint files, original validation references, image copies, model/preprocessing code and numerical contracts.

V2 removes the evaluator-only all-false flag reset. It captures the constructor's exact `{parameter_name: requires_grad}` map, then verifies it after strict loading, after device transfer, before every forward batch and at completion. It does not force all parameters true. The existing `eval()` and `torch.inference_mode()` contexts remain enabled; preserving parameter metadata does not enable gradient recording or training.

| Pinned item | SHA-256 |
|---|---|
| Package-v2 inventory | 00f4b3643140d4633aaa367fa37a567338e7cb822bb9fd85d7dbbc7a758e4c5f |
| Uploaded v2 archive | 764b192647c146ea4fe4e01daf472b6175af82134f8302cf7acfee71e32eeb9a |
| Corrected native evaluator | b4f59baae2632521824a321c69272c059665055e74808bf85c3a160951765a09 |
| Frozen protocol lock | 4a9e60010acb96a4d8eca8dbab2dc57d9c2eefa2de546562d61620833963998a |
| Frozen protocol document | b6fe7dc6e8de7bfd2295e70809b7e4f4a82a9859499cd699e5aa47bac8da1fb1 |

The upload was 139,594,908 bytes. Remote readback verified all 1,075 payload files / 221,545,671 raw bytes and 1,076 archive members including inventory. It admitted 12 checkpoints and 1,020 validation image files, with zero test images/labels.

Original selected epochs in seed-major A/B/C/D order were: seed17=15/20/18/18; seed29=10/20/20/20; seed43=15/19/20/19. The [unchanged protocol lock](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_flag_repair_20261016/package-v2/protocol-lock.json) supplies every byte hash and path. No checkpoint was reselected or substituted.

### 3. Data and inference procedure

The original official split remains 1,020 training, 1,020 validation and 6,149 protected test images. Only validation image bytes were used here. Training metadata is retained for provenance; no training images were loaded for fitting. No protected test manifest, labels or image bytes were released in this execution.

Each validation photograph uses the archived Compact preprocessing: EXIF correction, RGB conversion, one full overview plus nine half-width/half-height detail crops at offsets {0, 0.25, 0.5}², row-major, floor/ceil bounds, each resized directly to 224×224 using bilinear interpolation and ImageNet normalization.

The recognizer has 1,114,194 parameters. Its final output remains:

    p = 0.5 * (softmax(overview_logits) + softmax(detail_logits))

Predictions are the maximum final probability, with the original tie behavior. No calibration, voting, crop search, mixed precision, augmentation or new teacher execution was added.

Inputs are sorted by image ID; batch size12, four loader workers, two torch CPU threads, no shuffle. Float32, deterministic algorithms, TF32 disabled and cuDNN benchmarking disabled were retained. There are 85 batches per checkpoint. Input hashes are checked before preprocessing; strict checkpoint metadata and model-state matching precede inference.

The scientific procedure and existing attribution remain in the [frozen protocol](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_EVALUATION_PROTOCOL.md) and [original view-transfer methods](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md).

### 4. Exact host and runtime

| Identity | Observed value |
|---|---|
| Instance | 56263010 |
| GPU | NVIDIA GeForce RTX4090, 24,564 MiB |
| Disk allocation | 50 GB |
| Hostname | 912c71279399 |
| Boot ID | 7e3553bc-6699-4664-a3f4-271c883f0c49 |
| GPU UUID | GPU-b30a4f42-7367-b43f-35fb-bb7561f7f4e6 |
| Provider host / machine | 55116 / 59301 |
| Driver | 595.104.02 |
| Python / CUDA runtime | 3.11.16 / 12.6 |
| PyTorch / torchvision | 2.11.0+cu126 / 0.26.0+cu126 |
| NumPy / SciPy / Pillow | 1.26.4 / 1.17.1 / 12.2.0 |

Read-only SSH/provider identity checks preceded task-root creation. The isolated pinned environment was installed once; dependency checking and one generated CUDA operation passed. The host driver was not changed. The newer driver was recorded, not assumed compatible: the real full gate supplied the evidence.

Remote root: `/workspace/flowers102_final_evaluation_v2_56263010_20261016`.

### 5. Bounded execution and chronology

All times are 16 October UTC. The original clock was never reset.

| Event | Time |
|---|---|
| Original provider start | 15:22:39.839 |
| Sole guarded setup release | 15:35:18.267 |
| Setup complete | 15:38:53.900 |
| Sole outer parity release | 15:39:13.822 |
| Inner worker release | 15:39:16.281 |
| Native gate complete | 15:41:12.844 |
| Supervisor exit0, wait complete | 15:41:14.499 |
| Remote owned-group custody check | 15:41:35.469 |
| Mac byte-custody verification | 15:48:57.702 |
| Pre-Stop record / notification | 15:49:12 |
| Provider Exited/Stopped observed | 15:50:33 |
| Original research cutoff, not reached | 16:02:39.839 |
| Original compute Stop deadline, not reached | 16:22:39.839 |

Setup used a 900-second GNU timeout with INT/KILL10. The outer parity timeout was PID/PGID/SID1737, startticks13283094. Its inner timeout was PID/PGID/SID1741, startticks13283340, with 1,393 seconds to the original research deadline minus safety margin. The sealed launcher used a persistent one-shot package claim and reaped the worker. There was no restart, duplicate release, hidden retry or source patch during execution.

Setup took215.578s. The inner-worker release-to-supervisor-exit interval was118.218s, including evaluation, JSON sealing/comparison and process exit. No live owned process remained before preservation.

### 6. Verification and numerical readback

The remote native gate required complete input/checkpoint coverage, original predicted labels, correct final fusion, unchanged model-state digests and the original per-scalar rule:

    abs(actual - reference) <= 1e-5 + 1e-5 * abs(reference)

Both branch-logit vectors and final probabilities were compared against the **original saved references**, not newly manufactured v2 references. A discrepancy would terminate the gate without retry or test release.

The native gate passed for all twelve checkpoints and wrote a success receipt. Every named map retained148 entries,65 enabled names, across constructor/post-load/post-device/final snapshots; each checkpoint also recorded85 checked forward batches. Counts summarize the result but did not replace map-by-name equality.

After transfer, a separate local JSON-only audit reopened the sealed output files, verified their hashes, coverage, provenance and probability fusion, and repeated the original-reference comparison. It checked native state/map receipts and counted exact versus nonidentical scalar values. It found12,240 matching labels,3,745,440 compared scalars,zero tolerance violations and zero unequal numerical values.

This local audit used no image decoding, tensor deserialization, feature execution or model inference. It is a separate arithmetic readback by Main, not an independent blinded evaluator.

### 7. Observed resources, not a speed benchmark

| Checkpoint | Validation-pass seconds |
|---|---:|
| A17 | 8.222 |
| B17 | 7.866 |
| C17 | 7.727 |
| D17 | 7.545 |
| A29 | 8.018 |
| B29 | 8.626 |
| C29 | 8.515 |
| D29 | 8.888 |
| A43 | 8.615 |
| B43 | 8.761 |
| C43 | 7.522 |
| D43 | 7.478 |

Mean observed pass interval:8.149s; sum:97.782s. Peak PyTorch allocated GPU memory was353,716,224bytes (337.330MiB) for each pass. These intervals include loader iteration and state readback and exclude portions of loading/setup. Allocated tensor memory is not total GPU/system memory. These are operational observations, not deployment latency or a fair cross-version/model throughput comparison.

### 8. Custody, shutdown and retained evidence

Preservation executed once after clean terminal receipts and owned-group absence. It retained69unique payload files/84,070,311bytes. The archive has70members including inventory,84,082,764unpackedbytes and35,457,554compressedbytes.

All unique predictions, source/operator files, claims, authority, state/map/provenance receipts and logs were copied. Duplicate public images, installed runtime and unchanged original checkpoints were excluded because their sealed source copies already remain on the Mac.

Every destination file count, size and SHA-256 matched. The original archive was retained unchanged; later local audit/reports/shutdown evidence are preserved separately in the local closeout supplement.

The Mac-origin instance-scoped API GET returned401 before any mutation. The existing authenticated Safari page independently matched instance56263010/host55116/machine59301. After verified custody and an explicit inventory/destination notification, Main used the exact Stop control once and accepted its Stop warning. A refreshed provider read transitioned from Running/Stopped to **Exited/Stopped**. No Delete, restart, new rental or other-host action occurred. Stopped storage remains retained; future restart is not guaranteed.

Primary evidence:

- [Input/runtime/operator receipts](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/retained/parity/operator)
- [Sealed prediction inventory](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/retained/parity/run/predictions/seal.json)
- [Native maps/state/provenance readbacks](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/retained/parity/run/native-readbacks.json)
- [Worker exit](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/retained/parity/run/exit.json) and [clean supervisor completion](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/retained/parity/completion.json)
- [Remote preservation](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/preservation-readback.json) and [Mac custody](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/mac-readback.json)
- [Local numerical audit](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/local-parity-audit.json) and [provider Stop readback](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_v2_56263010_20261016/provider-stop-readback.json)
- [Local verification controls](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_v2_56263010_20261016/verify_mac_custody.py) and [execution checkpoint](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/research_notes/2026-10-16_flowers102_final_evaluation_v2_execution.md)

### 9. Limits, self-review and next handoff

The full gate demonstrates reproducibility on this fixed validation set and admitted runtime. It is not held-test confirmation, additional training, a novel algorithm, a universal kernel guarantee or resolution of the C−D mechanism question. The original failed v1 evidence and earlier controlled diagnosis remain intact. No new profiling campaign was run.

Affected rubric criteria: implementation correctness, reproducibility, methodological validity and critical reporting. Main self-review checks complete queue coverage, original references/tolerance, exact named flags, clean exit, byte custody and provider shutdown. Human research/submission review remains necessary; no institutional approval is asserted.

Files changed are the new exact-host control/authority records, preserved execution evidence, local verification scripts, findings/methods and compact status/contribution/weekly records. The sealed scientific package and protocol/lock were not modified.

Next handoff: [findings](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_VALIDATION_REPLAY_V2_FINDINGS.md) and the retained evidence for human review. Protected-test release remains separate. No active compute, automatic restart or further experiment is queued.
