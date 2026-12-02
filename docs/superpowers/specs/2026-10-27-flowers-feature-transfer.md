# Flowers feature transfer — preparation contract

27 October 2026. User requests preparation and a GPU/cost recommendation **before
training**. Preparation is authorized; rental, remote transfer, native inference,
teacher extraction and training are not. Existing demo, studies and GPU history
remain unchanged. This implements the primary proposal in the user-supplied
Flowers Repair handoff; its adaptive successor is out of scope.

## One experiment, four conditions

Use the authenticated original 20-epoch Flowers view-transfer source, not the
later 60-epoch fully trainable bridge code. Four conditions × seeds 17/29/43:

| Condition | Objective | Role |
| --- | --- | --- |
| B | G + 0.25 V | View-matched logits control |
| C | G + 0.25 V + 0.10 R | Current stronger fixed recipe |
| F | G + 0.25 V + 0.25 min(1,epoch/5) F | Candidate |
| F_shuffle | F with within-class cross-image feature targets | Matching control |

F is **B plus features**, not C plus features. Only feature targets are shuffled;
global/view logits, view index and labels remain correct. Shuffle is a circular
derangement within each class, sorted by SHA256 of
`flowers-feature-repair-v1|class_id|epoch|image_id`, numeric ID tie-break, identical
across seeds. Cross-image is not proof of independent biological subjects.

1020 official train / 1020 exposed validation photographs, ten fixed views,
224×224 student input, batch 12, 20 epochs, 1700 updates per fit; 12 matched fresh
fits (20,400 total updates). Old B/C results remain historical references, not
new matched executions; no R/A/N/C replay. No augmentation, test access, target
regeneration, coefficient sweep, replacement seed or automatic retry.

Native Compact: 576-D encoder before the 128-D branches; encoder blocks 8 onward
train, earlier weights and all BN running statistics stay frozen. Shared
bias-free 576→768 projector exists only during training (442,368 parameters).
Feature objective is the mean over photographs/views of half squared distance
between norm-clamped projected student and detached teacher vectors, epsilon
1e-6. Exact source G/V/R and deployment fusion stay unchanged. Projector RNG is
isolated; base initial state and all data orders match within seed. AdamW uses
the authenticated source defaults, head/projector lr .001, encoder lr .0001,
weight decay .0001; float32, deterministic algorithms, no TF32/cuDNN benchmark.
Retain earliest best-validation checkpoint and epoch 20, full optimizer/RNG,
curves, predictions, cost and failures. Removing the projector must preserve
predictions exactly. No validation feature diagnostic is invented.

## Readiness gates and analysis

Source/cache authentication is byte-only on Mac. Native numerical/image checks
and CUDA training are future separately authorized work. Never deserialize real
arrays/checkpoints, run real images, or load models on Mac for this preparation.
Synthetic tests must explicitly identify generated data. Do not conflate them
with actual training or native export parity.

Before a native run: authenticate source/initializer/images/targets/geometry and
IDs; validate feature/logit shard shape and consistency; check target detach,
encoder gradients, positive distance sign, once-only reduction, normalization,
lambda-zero equivalence to B, isolated RNG, optimizer groups and export parity.
Log gradient norms/cosines on the first five training batches of epochs 1, 5,
10 and 20 (20 predetermined batches), without changing the frozen coefficients.
This fixes the proposal's batch-choice detail before results. Native checks must fail closed on
wrong platform/device, missing assets, nonfinite values or missing authority.

Primary comparison: F−C validation macro recall. Promotion requires mean gain
at least +0.5 percentage points, all three seed differences nonnegative, paired
95% interval lower bound >0, and native export parity. Secondary F−B and
F−F_shuffle are prespecified descriptive comparisons. Report all seeds and all
corrections/regressions, selected and last outcomes, per-class recall, NLL and
training/deployment costs. Use 20,000 within-class paired photograph/group
bootstrap draws, RNG 20261027, carrying every photograph's full three-seed
vector together. Honor adjudicated duplicates; unknown biological grouping is
disclosed. Inference is conditional on fitted seeds and exposed validation,
not independent final-test confirmation or proof of a +0.5 pp lower bound.

## Resources and scope

Plan at most 3 GPU-hours for checks/training/verification/export plus at most
1 paid setup/transfer hour, subject to an actual quote and later start request.
This is not a spending authorization or a measured runtime. New experiment
working outputs ≤5 GB, excluding existing dataset/runtime. Current-price
recommendation and the remaining native gates are Main's handoff deliverable.
No teacher model download is needed if the authenticated aligned feature cache
is complete. Do not duplicate the preserved archive or acquire fresh models.

## Owners and acceptance

Existing Member A owns additive experiment source and synthetic tests. Existing
Member C owns asset admission/analysis utilities and their generated tests.
Main integrates the plan, runtime/cost recommendation, focused verification and
records. One combined CV review follows stabilization. Existing persistent
owners only, Sol 6.1 Max for substantive scientific implementation/review.

This milestone supports methodology, controlled comparison, implementation and
reproducibility rubric criteria. The expert proposal, AI implementation and
internal review are attributed separately; no student-authorship, human
scientific approval, novelty or grade is inferred.

Accept preparation only with passing generated tests, an honest asset report,
source-bound protocol, practical execution instructions and an explicit native
pending checklist. Do not claim an improved model or launch readiness before
the future CUDA gates. Preserve all unrelated dirty demo work.
