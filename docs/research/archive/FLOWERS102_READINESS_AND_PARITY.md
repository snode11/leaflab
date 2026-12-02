# Flowers102 — Readiness Checks and Parity Diagnostics Archive

Consolidated package-readiness checklists, evaluator flag diagnostics, and batch-parity compatibility investigations for Flowers102.

Merged from **7** unpinned intermediate research documents (full text preserved losslessly; SHA256-pinned primary findings remain unchanged at `docs/research/`).

## Contents

- [FLOWERS102_DINOV2_READINESS.md — Frozen DINOv2 Flowers recognizer — run-package readiness](#flowers102_dinov2_readinessmd-frozen-dinov2-flowers-recognizer-run-package-readiness)
- [FLOWERS102_DISTILLATION_READINESS.md — Flowers 102 ordinary distillation — ready for a separately authorized GPU run](#flowers102_distillation_readinessmd-flowers-102-ordinary-distillation-ready-for-a-separately-authorized-gpu-run)
- [FLOWERS102_VIEW_TRANSFER_READINESS.md — Flowers 102 View-Conditioned Transfer — Source Readiness](#flowers102_view_transfer_readinessmd-flowers-102-view-conditioned-transfer-source-readiness)
- [FLOWERS102_FINAL_EVALUATION_READINESS.md — Flowers 102 final evaluation — package readiness](#flowers102_final_evaluation_readinessmd-flowers-102-final-evaluation-package-readiness)
- [FLOWERS102_PARITY_COMPATIBILITY_METHODS.md — Flowers 102 two-batch compatibility diagnostic: methods and provenance](#flowers102_parity_compatibility_methodsmd-flowers-102-two-batch-compatibility-diagnostic-methods-and-provenance)
- [FLOWERS102_PARITY_SOURCE_DIAGNOSIS.md — Flowers 102 parity source diagnosis: evaluator flags differ from parent validation](#flowers102_parity_source_diagnosismd-flowers-102-parity-source-diagnosis-evaluator-flags-differ-from-parent-validation)
- [FLOWERS102_EVALUATOR_V2_READINESS.md — Flowers 102 evaluator v2 — minimal flag repair ready](#flowers102_evaluator_v2_readinessmd-flowers-102-evaluator-v2-minimal-flag-repair-ready)

---

## FLOWERS102_DINOV2_READINESS.md — Frozen DINOv2 Flowers recognizer — run-package readiness

> Original path: `docs/research/FLOWERS102_DINOV2_READINESS.md`

## Frozen DINOv2 Flowers recognizer — run-package readiness

### Completion addendum — 16 October 2026

This prepared package has now completed its authorized run on56122874. All
seven heads converge, selected validation1016/1020 (99.61%) versus strongest
Compact902/1020 (88.43%); actual audits/verified Macbackup/exactStop allpass.
See [completed findings](FLOWERS102_DINOV2_FINDINGS.md) and
[methods](FLOWERS102_DINOV2_METHODS.md). All preparation/pending language below
is preserved history, not permission to launch again. Test/demo/Stage2 unchanged.

16 October 2026, Shanghai. Preparation began15October; the artifact directory
keeps that original date. **Prepared and source-tested; not yet executed on GPU.**

### What is ready

The approved frozen generic DINOv2 ViT-B/14 recognizer is implemented as an
isolated module. It extracts one448-pixel final-LayerNorm CLS feature per image,
fits the declared seven L2-regularized linear classifiers on the1,020 training
photographs only, selects using the1,020 validation photographs, and compares
against every retained Compact seed, including strongest29 at88.4314%.

The package contains the exact official backbone, pinned author source/license,
existing train/validation bytes, retained original Compact checkpoints and
predictions, fixed numerical/native workers, guarded launcher, independent
result audit, preservation tools and JSON-only full Markdown exporter.
No protected test image or student-distillation experiment is included.

- [Portable kit](../../outputs/flowers102/dinov2_20261015/dinov2-stage1-kit-v1.tar.gz)
- [Exact operational run guide](../../outputs/flowers102/dinov2_20261015/package-v1/code/experiments/flowers102_dino/RUN_GUIDE.md)
- [Approved scientific specification](FLOWERS102_DINOV2_RECOGNIZER_SPEC.md)
- [Preparation verification receipt](../../outputs/flowers102/dinov2_20261015/preparation-readback.json)

### Verification actually performed

**55 generated/affected-regression tests passed in16.59seconds**, including39
new DINO tests. Explicit failing tests preceded implementation. Coverage includes
finite-difference gradients, unpenalized bias, deterministic train-only fitting,
validation-label exclusion from fitting, complete seven-setting selection and
tie rules, bounded numerical continuation, generated EXIF/preprocessing,
cache binding/tamper checks, once-only OOM batch fallback, exact comparator joins,
retained nested checkpoint schema, complete/failure journaling, generated full
result audit, deliberate output corruption and report limitations.

The archive was read back member by member: **2,089 payload files plus its
custody inventory,491,906,478 raw bytes; compressed440,718,790 bytes**.
Every payload count, size and SHA passed. The package inventory itself covers
2,088 files and491,557,477 raw bytes; its additional inventory file explains the
difference from archive payload counts. Exactly2,040 photos are included; all
6,149 protected test photos remain excluded.

Archive SHA-256:
`fd80acc11e116c85d27de156e4ed6c03eec5626df7a8d9b4c6f51d1d4f0825b0`

Package inventory SHA-256:
`579dbb1db2a40c1c94d918337f89e5fc9c7f5559ecb567727404b19de0bf4374`

Official B/14 weights:346,378,731 bytes, SHA-256
`0b8b82f85de91b424aded121c7e1dcc2b7bc6d0adeea651bf73a13307fad8c73`.
This is a locally computed full-byte identity of the official HTTPS download,
not a publisher-signed authenticity assertion. All14 retained author-source
files match the previous pinned revision. The three Compact checkpoints and
six associated result/prediction files also match historical custody hashes.
No model or real tensor was loaded on the Mac.

### Engineering decisions and honest history

The numerical implementation uses unconstrained L-BFGS-B (SciPy's limited-memory
L-BFGS implementation with no bounds), float64, exact declared objective and
convergence limits. The encoder is FP32/TF32-off. CPU preparation is synchronous,
within the allowed at-most-four-worker limit. An OOM can reduce batch16→8 once;
an iteration/evaluation limit can continue the same head once. Both are explicit
and recorded, not hidden native retries or scientific setting changes.

The first byte-package assembly found no physical `experiments/__init__.py`
because the repository uses a namespace package. A generated empty marker now
exists only in the portable package. The same unsealed assembly was completed;
no second model/data acquisition was needed. The combined test command initially
hit duplicate test-module basenames and was rerun with pytest's importlib mode.
No failed test was removed. Original Compact source and the tomato demo were not
modified.

During generated audit checks, corrupted summary/baseline claims initially
escaped validation. Regression tests exposed these; the audit now reconstructs
and checks those claims too. Integer/class counts are exact; independent scalar
metric arithmetic permits1e-12 rounding differences. That tolerance is not a
change to encoder outputs or a claimed bitwise native parity result.

### Remaining boundary before real results

The new authorization approves source/package preparation, not a paid launch.
No GPU was started, no SSH/provider operation occurred and no old rental window
was reused. Before execution Main still needs the current instance identity and
fresh explicit time/spending/Stop authority. Native runtime/checkpoint/CUDA
compatibility, actual throughput, accuracy, class gains/losses and latency/memory
are **unmeasured**, not inferred from generated tests.

The real run performs one finite2,040-image extraction, seven head fits and four
same-host recognizer timings. It retains all head settings and paired outcomes,
requires independent result audit, then copies unique output bytes off-instance
and verifies custody before the exact authorized Stop. Local report writing
does not require a running GPU. Fresh failure means preserve/diagnose, not an
automatic native relaunch.

### Scientific scope and handoff

This is a stronger-pretraining system candidate, not a new linear-classifier
algorithm or an architecture-only experiment. Validation selects both historical
Compact epochs and the new classifier regularization, with unequal disclosed
selection budgets. Existing duplicate and DINO pretraining-retrieval exposure
limits remain. Published Flowers scores are motivation, not expected gains.
Coverage and soft fusion remain closed. Distillation stays deferred until a
useful local teacher advantage is demonstrated and the next study is defined.

Rubric impact: competent baseline development, implementation depth, fair
reporting, reproducibility and attribution. Main completed a combined source/
specification self-review; no independent-person acceptance is claimed. A/B/C
remain on hold. All code is additive in the existing worktree; no commit/push,
merge, cleanup, demo promotion or final-test release occurred.

Next handoff: fresh authorized GPU connection/window, then the fixed run—not
another design cycle or new sweep.

---

## FLOWERS102_DISTILLATION_READINESS.md — Flowers 102 ordinary distillation — ready for a separately authorized GPU run

> Original path: `docs/research/FLOWERS102_DISTILLATION_READINESS.md`

## Flowers 102 ordinary distillation — ready for a separately authorized GPU run

16 October 2026, Shanghai. Main Supervisor; source-only preparation approved by
the Initiator. **The package is prepared and source-tested. No student experiment
has run, no new accuracy is known, and the GPU remains off.** Existing instance
56122874 was independently verified Stopped at the preceding milestone; it has
not been contacted, started or otherwise operated during this preparation.

### What we will test

Can the demonstrated DINO recognizer improve Compact through ordinary output
distillation, without adding a teacher or changing the student at deployment?

The retained DINO result is 1016/1020 exposed-validation photographs correct
(99.6078%), versus the strongest retained Compact seed's 902/1020 (88.4314%).
That is motivation for a teacher, **not a forecast of student performance**.
See the completed [DINO findings](FLOWERS102_DINOV2_FINDINGS.md) and
[methods](FLOWERS102_DINOV2_METHODS.md). They remain unchanged.

| Condition | Temperature | KD weight alpha | Seeds | Fits |
|---|---:|---:|---|---:|
| Matched supervised Compact | Not applicable | 0 | 17, 29, 43 | 3 |
| Ordinary KD | 2 | 0.25 | 17, 29, 43 | 3 |
| Ordinary KD | 2 | 0.50 | 17, 29, 43 | 3 |
| Ordinary KD | 4 | 0.25 | 17, 29, 43 | 3 |
| Ordinary KD | 4 | 0.50 | 17, 29, 43 | 3 |

All 15 fits start fresh from the same ImageNet initializer and identical heads
within each seed. They use the same 1020 official training images, deterministic
whole-photo/nine-detail views, 224-pixel view size, batch12, 20 epochs, 1700
optimizer updates, AdamW, partial encoder training and frozen BatchNorm statistics.
The head/encoder learning rates stay 0.001/0.0001; weight decay stays 0.0001.
The primary comparison is **new KD versus new matched supervised controls**,
not extra training versus a weaker historical checkpoint.

The existing 1020 official validation images select epochs and the shared KD
setting. All 6149 protected test images remain excluded. No image acquisition,
new training images, random augmentation or per-crop teacher supervision is added.

### Exactly how the loss works

Compact's deployed prediction remains the arithmetic mean of overview and detail
softmax probabilities. It is not replaced by the softmax of mean logits.

- Hard-label supervision: `L_sup = 0.5 * (CE_overview + CE_detail)` in both arms.
- Student distribution at temperature T: `softmax(log(p_final) / T)`.
- Teacher distribution: `softmax(retained_teacher_logits / T)`.
- Distillation term: `T² * KL(teacher_T || student_T)`.
- Combined loss: `(1-alpha) * L_sup + alpha * distillation_term`.

The student mixture is computed with log-softmax/logaddexp, so very small
probabilities do not need an arbitrary clipping floor. Teacher targets are
detached, finite and joined by exact training image IDs. The real labels remain
in every update. Alpha is the convex mixture coefficient, not an unscaled extra
loss multiplier.

This is established knowledge distillation, credited to
[Hinton, Vinyals and Dean](https://arxiv.org/abs/1503.02531). It is not the proposed
custom view-conditioned contribution. The teacher sees its fixed 448-pixel
center crop; Compact sees its original ten views. This is whole-image output
transfer, not a claim of identical teacher/student pixels or view-matched KD.

### Reuse and leakage safeguards

The kit reuses the selected DINO lambda1e-6 linear head and 64 already retained
feature shards. **It contains no DINO encoder weights and does not reload or
retrain DINO.** The future remote worker reconstructs the train-only logits once
and checks the linear-map calculation with separate NumPy/Torch float64 arithmetic.

The archived boundary shard contains 12 training and four validation rows. This
is disclosed, not relabeled as train-only storage: those four rows are discarded
before classifier arithmetic. No validation targets enter the lookup table.
The training loop refuses any ID outside the exact 1020-image training population.
The selected-head archive contains coefficients only, not validation probabilities.

All actual feature/model arrays remained opaque storage bytes on this Mac.
Local execution used generated fixtures, code, JSON and byte hashing/copying only.
Remote array reconstruction and CUDA compatibility are still future checks.

### Selection, reporting and interpretation

Each fit selects maximum validation accuracy, with the earliest epoch winning a
tie. Select **one shared KD setting** by total correct predictions over all three
seeds; ties prefer lower alpha, then lower temperature. Never select a different
KD setting per seed or replace failed seeds. All 15 fit outcomes and all four
paired KD-minus-supervised comparisons remain reported.

The audit reports accuracy, macro recall, all 102 class outcomes, paired corrections
and regressions, matched initialization/batch-order evidence and selected epochs.
Batch-one latency and allocated memory are measured on the same future host for
each selected supervised/KD seed. Training elapsed time and peak GPU allocation
are also retained. The student has the same 1,114,194 total / 953,474 trainable
parameters and no teacher dependency at inference. Equal architecture is not a
substitute for actual timing; no new DINO-versus-student speed claim is inferred.

Important limitations:

- Four KD settings versus one supervised recipe means unequal family-level
  selection opportunities, even with matched per-fit training and epoch selection.
- The teacher and new student settings use the same exposed validation set.
  A selected improvement is development evidence, not independent confirmation.
- The fixed recipe is a controlled first comparison, not proof of optimal Compact
  training or optimal distillation. It does not test longer training or augmentation.
- Prior duplicate/pretraining-exposure disclosures remain. DINO's much broader
  pretraining and Flowers training-split retrieval source must still be credited.
- An accuracy gain, an efficiency trade-off and algorithmic novelty are separate
  claims. No gain, automatic promotion, grade or finished-FYP outcome is promised.

### Verification completed

**54 generated/affected tests passed in 25.21 seconds**, including 42 new tests
and 12 affected Compact model/engine regressions. Explicit failing tests preceded
the loss, target-loader, workflow/package and strengthened checkpoint checks.

Checks cover stable probability-mixture KD and T² scaling, teacher detachment,
extreme logits, train-only joins, invalid settings, exact finite queue/fail-stop
behavior, all-seed shared selection, generated full 15-result audit, corruption
rejection, output/metric reconciliation, changed initialization/order detection,
frozen weights/BatchNorm retention, optimizer step coverage, absolute timeout,
inactive/expired/wrong-host authority and byte-only custody. The generated report
contains every setting and the development limitations.

The sealed source imports and verifies from its own package directory. Every
directory and archive payload has its size and SHA checked. These are engineering
readiness checks, not actual student training or a native performance result.

The handoff is **package-v2**. A pre-release guide sentence was clarified to say
that teacher **encoder** weights are absent (the selected linear head is present).
All executable code is byte-identical to the tested v1 draft. Five focused package
checks passed again in0.20seconds; v1 is retained as draft history, not for release.

### Ready files and byte identities

- [Portable kit — about 100 MB](../../outputs/flowers102/distillation_20261016/ordinary-distillation-kit-v2.tar.gz)
- [Exact run guide](../../outputs/flowers102/distillation_20261016/package-v2/code/experiments/flowers102_distill/RUN_GUIDE.md)
- [Verification receipt](../../outputs/flowers102/distillation_20261016/preparation-readback.json)
- [Approved implementation plan](../../outputs/flowers102/distillation_20261016/implementation-plan.md)

Package directory: 2129 inventoried payloads / 102,837,857 raw bytes.
Archive: 2130 payloads including package inventory, plus custody inventory =
2131 regular members / 103,193,237 raw payload bytes. Compressed size:
**100,101,751 bytes**. Archive SHA256:

`8177057f084a05f35952cfc5b972fa071c16173d112acf007276abbb4719915d`

Package inventory SHA256:

`85a9c1effb5fade3d011ebda2b760392d8f7185da79a421fbb73b7df988ad334`

Selected teacher-head SHA256:

`c979e1ee70ff87a0a2670ce05d5e1a19e41758c3a144adc84818f3fe4e4411ec`

### What remains before and after launch

Only fresh run-specific authority, actual host identity and pinned CUDA-runtime
admission remain before launch. An available RTX4090 24GB / 50GB-storage instance
is the intended resource class; actual throughput/memory will be measured early.
No earlier deadline or spending window is renewed by this source preparation.

The launcher refuses inactive authority, wrong package/host/clock, existing output
directories and missing external timeout. A failure is preserved without automatic
native retry. Full completion requires the actual 15 fits, native target/checkpoint
audit, clean exit and owned-process absence. Then preserve unique outputs/source/
controls/failures, verify every off-instance count/size/hash, notify custody and
Stop the exact authorized instance once. Do not keep it running for local writing.

Tomato demo, original Compact, DINO reference, all previous positive/negative
studies and protected-test boundaries remain unchanged. No Git push or deployment.

### Project handoff

Affected rubric: implementation depth, controlled comparisons, reproducibility,
critical interpretation and academic attribution. Files added: isolated distillation
module/tests, sealed input/source package, run guide, implementation plan and this
readiness/checkpoint record; compact project/decision/contribution/weekly indexes
are updated without erasing history. Existing modules/results are reused unchanged.
Main performed the combined source/self-review; no independent-person approval is
claimed and registered A/B/C owners remain on hold. Next handoff is the Initiator's
GPU-run decision, not another data search or custom-method study.

---

## FLOWERS102_VIEW_TRANSFER_READINESS.md — Flowers 102 View-Conditioned Transfer — Source Readiness

> Original path: `docs/research/FLOWERS102_VIEW_TRANSFER_READINESS.md`

## Flowers 102 View-Conditioned Transfer — Source Readiness

**Completed execution update, 16 October:** the fixed study has now run, passed
native and destination checks, and been stopped after verified Mac custody.
Read the [final findings](FLOWERS102_VIEW_TRANSFER_FINDINGS.md),
[methods](FLOWERS102_VIEW_TRANSFER_METHODS.md) and
[class appendix](FLOWERS102_VIEW_TRANSFER_CLASSES.md). The preparation-only
status below is retained history, not a request to launch again.

16 October 2026 · Main Supervisor · Source preparation complete; native study not run.

### Decision

The approved four-condition comparison is implemented, tested and packaged. **It is ready for a fresh, bounded GPU release—not a completed experiment or a promised improvement.** No GPU was started or contacted, no new assets were downloaded, and no real image, pretrained model, checkpoint tensor or feature array was executed on the Mac. The tomato demo and completed studies remain unchanged.

The Initiator's “yes go ahead” approves this design and source preparation. It does not reuse an old instance's authorization, budget or clock. Fresh exact-host execution authority remains necessary before teacher extraction or training.

### What is ready

| Component | Prepared implementation |
|---|---|
| A — ordinary KD | Unchanged successful global T=4, alpha=.25 objective; hard-label coefficient .75 |
| B — view-matched KD | A plus .25 times corresponding teacher/student ten-view KL |
| C — relative-evidence KD | B plus .10 times overview-to-detail relative class-evidence KL |
| D — disrupted correspondence | Same as C; only the relative teacher/detail association is permuted |
| Fixed comparison | Four arms × seeds 17/29/43 = twelve fresh fits; twenty epochs, batch12, 1,700 updates each |
| Student/deployment | Original Compact, existing region logits and ten views; no new head, selector, gate or deployed teacher |
| Data | Pinned official 1,020 training + 1,020 validation images; all 6,149 test images absent |
| New teacher cache | One future extraction of 10,200 aligned **training-only** view outputs, shared by B/C/D |
| Results/audits | Every arm/seed/class, B−A/C−A/C−B/C−D corrections and regressions, selected/last/optimizer/RNG checks, same-host student timing |
| Release/closeout | Inactive exact-host authority template, absolute timeout, once-only output, explicit failure/partial custody and byte-verifiable archive |

The complete equations and fixed coefficients are in the [approved specification](FLOWERS102_VIEW_TRANSFER_SPEC.md). The [sealed run guide](../../outputs/flowers102/view_transfer_20261016/package-v1/code/experiments/flowers102_view_transfer/RUN_GUIDE.md) defines release, audit, preservation and Stop steps.

### How the implementation preserves the comparison

The existing global teacher targets still use the retained DINO center-crop features and selected lambda=1e-6 classifier. They are not replaced by a different teacher input. Four collateral validation feature rows in the retained boundary shard are excluded before global-target arithmetic.

The new teacher views use the original photograph's EXIF-corrected RGB coordinates: whole image plus the existing nine half-width/half-height rectangles, with floor/ceil bounds. Each rectangle is directly resized to square448 for the frozen teacher and square224 for the unchanged student, using bilinear interpolation and ImageNet normalization. There is no second center crop, stochastic augmentation or view search. Input tensor hashes, original-coordinate bounds, IDs, labels and model identities are recorded remotely.

The relative term compares distributions formed from each detail's class logits minus its overview logits. Teachers are detached; both student terms receive gradients. D uses a deterministic per-image/per-epoch SHA-256 nine-cycle, shared across seeds without consuming the student/data-order random streams. G and V remain untouched in D. Every fit starts fresh from the same pinned initialization, rather than continuing whichever historical checkpoint makes the comparison favorable.

The runner records separate supervised, global-KD, view and relative losses. The audit checks their weighted sum without weakening the .75 hard-label coefficient. It also checks identical initialization and training order within each seed, earliest-best validation selection, fixed updates, saved probability fusion and all class/paired metrics. Native execution must independently reconstruct actual teacher targets and read all 24 selected/last checkpoints; a JSON-only audit cannot substitute for that.

### Verification actually performed

**104 tests passed, zero failed**, in the final focused run (84.29 seconds). These cover new generated-fixture checks and existing ordinary-KD/Compact regressions—not a real-data rehearsal.

- Exact G/V/R arithmetic, relative-margin identity, finite extremes, zero-match and shift behavior, teacher detachment and student overview/detail gradients.
- Generated odd-size/EXIF images verify student pixel parity and teacher crop bounds/resize behavior.
- Closed target IDs, deterministic permutations without RNG consumption, fixed twelve-fit queue and terminal failure behavior.
- Complete synthetic result audit and report; deliberate prediction, target, crop, order, loss, timing, checkpoint and scope corruptions are rejected.
- Native entry points refuse Mac execution before opening real inputs; optimizer buffers are checked against the model's parameter shapes.
- Inactive/fresh authority, absolute timeout, closed package inventories, archive readback, non-overwrite and explicit partial preservation.

All 37 packaged Python source files parse. All 16 reused ordinary-KD source files and the three reused teacher core/loader/admission files match their retained packages byte-for-byte. New work is separate; no previous experiment implementation was edited.

During development, expected test-first failures were resolved. One test fixture supplied the wrong host-identity format and was corrected; the launch guard was not relaxed. Combined pytest discovery initially collided on identical module basenames, so the final run used isolated import mode. The source passed before the package was sealed. Full machine-readable evidence: [preparation verification](../../outputs/flowers102/view_transfer_20261016/preparation-verification.json).

This is Main self-review and generated verification, **not independent-person approval**. Existing A/B/C owners remain on hold. No native compatibility, throughput, new accuracy, confidence calibration or novelty claim is made.

### Sealed package and independent byte readback

Package directory: `outputs/flowers102/view_transfer_20261016/package-v1` in the primary project. It contains the required retained data/model bytes, unchanged dependencies, new source, generated tests, fixed recipe and inactive authority template. No acquisition was performed.

| Artifact | Verified identity |
|---|---|
| Package inventory | 2,171 payload files; 449,446,588 raw bytes, excluding inventory.json |
| Inventory SHA-256 | `7945aa584feaf983cba5a07600a844fdc7bf7811eb6aefa068b2099b79174bb3` |
| Transfer archive | 421,722,226 bytes (421.7 MB) |
| Archived payload | 2,172 files / 449,809,375 raw bytes, including package inventory; plus one custody inventory = 2,173 members |
| Archive SHA-256 | `d8bf2cc9b42b34125577f026ebdc83af7868982bcf5bde5005746703a46335f0` |
| Separate readback | Every member count, size and SHA verified; identical receipt |

[Run-package archive](../../outputs/flowers102/view_transfer_20261016/package-v1.tar.gz). The new aligned teacher cache is intentionally **not present**: producing it is part of the future authorized GPU run, not missing local preparation. The template remains inactive.

### What is still required before and during execution

1. Fresh GPU connection and bounded authority for the exact instance, teacher extraction, twelve fits, audits, backup and Stop; retain its original start and absolute deadlines.
2. Native pinned-runtime/CUDA and identity admission, package readback, independently bounded single launch. No automatic restart, retry, model/data download or scientific change.
3. Actual train-only aligned teacher extraction, twelve real fits, native and JSON audits, useful sustained-throughput observations and complete failure accounting.
4. Independently verified Mac custody of all unique results/targets/checkpoints/source/control records; notify exact inventory/destination before one exact Stop and independent provider-state verification. Never Delete.
5. Full price-free findings/methods written after Stop, with all controls and limitations. No test release or demo promotion follows automatically.

If launch fails before a worker is created, Main must document actual terminal/no-child evidence before using the partial-preservation path; never invent a successful wait or relaunch blindly. If an actual worker fails, preserve that failure and completed work rather than replace a seed or tune the design in place.

### Interpretation and academic limits

The earlier ordinary-KD mean 88.4314% is historical evidence, not the expected score of this new A. The fresh matched A is the primary baseline. C must exceed A on mean accuracy and exceed B in all three seeds to meet the declared minimum development floor; C−D is supporting evidence, not a substitute for beating B. Report magnitudes and regressions, not merely win counts. If only B helps, credit ordinary view matching and reject a contribution claim for R.

R adds no teacher information beyond V; perfect per-view matching already implies zero relative loss. Teacher reliability on the new detail crops and direct aspect-ratio warp is unmeasured. Previously disclosed duplicate candidates, unknown physical-subject independence, DINO pretraining/retrieval exposure and repeated validation use remain. There are 1,020 unique validation IDs, not three independent evaluation sets. Passing a development floor would not establish statistical significance, final-test generalization or originality.

**Affected rubric criteria:** controlled experimental design, implementation depth, reproducibility, critical discussion and attribution. Source readiness supports these engineering/methodology surfaces only; it does not establish a measured research contribution, institutional acceptance, authorship or grade. Prior-work attribution remains in the approved specification and completed DINO/KD methods.

**Files changed:** only the new `experiments/flowers102_view_transfer` and `tests/flowers102_view_transfer` in the existing isolated code worktree, this readiness/checkpoint/plan and current project records. The sealed primary-project package includes all needed source/tests. Dirty historical edits are preserved; nothing was merged, committed, pushed or discarded.

**Next handoff:** source-ready package to Main for a fresh separately authorized exact-host release. Human review of future findings and academic submission remains required.

---

## FLOWERS102_FINAL_EVALUATION_READINESS.md — Flowers 102 final evaluation — package readiness

> Original path: `docs/research/FLOWERS102_FINAL_EVALUATION_READINESS.md`

## Flowers 102 final evaluation — package readiness

### Later execution outcome — 16 October 2026

The first authorized native attempt is now closed: twelve validation forward
files completed and all labels matched, but two internal scores failed the
fixed numerical gate. Protected test stayed closed; full custody passed and
56251240 is verified stopped. This does not alter the historical source/package
checks below. It does supersede a claim that native execution is ready to
continue without a compatibility/recovery decision.
[Findings](FLOWERS102_FINAL_EVALUATION_FINDINGS.md) ·
[Methods](FLOWERS102_FINAL_EVALUATION_METHODS.md).

16 October 2026 · Main Supervisor · `leaflab_flowers102_final_eval_v1`

### Outcome

**The evaluation package is built and verified for the next bounded GPU
validation-replay gate. The test set remains closed and execution is locked.**
No GPU was started, no provider/SSH action was taken, and no retained model or
real photograph was executed on the Mac. This is engineering readiness—not a
test result or proof that CUDA parity has already passed.

The Initiator explicitly authorized: “build and verify the evaluation package.
keep the test set closed and the gpu off.” Main implemented that scope. The
[original protocol](FLOWERS102_FINAL_EVALUATION_PROTOCOL.md) and its
[v1 lock](../../outputs/flowers102/final_evaluation_preparation_20261016/protocol-lock-v1.json)
remain byte-identical historical freezes. Their earlier “runner not implemented”
status describes protocol preparation; this later readiness record supersedes
that engineering status without altering the scientific rules or opening a gate.

### Deliverables

- [Portable evaluation archive](../../outputs/flowers102/final_evaluation_preparation_20261016/flowers102-final-evaluation-v1.tar.gz)
- [Detailed run guide](../../outputs/flowers102/final_evaluation_preparation_20261016/package-v1/code/experiments/flowers102_final_eval/RUN_GUIDE.md)
- [Package verification receipt](../../outputs/flowers102/final_evaluation_preparation_20261016/package-verification.json)
- [Complete payload inventory](../../outputs/flowers102/final_evaluation_preparation_20261016/package-v1/inventory.json)
- [Generated unit checks](../../outputs/flowers102/final_evaluation_preparation_20261016/generated-tests.json),
  [end-to-end integration](../../outputs/flowers102/final_evaluation_preparation_20261016/generated-integration.json),
  [portable-code check](../../outputs/flowers102/final_evaluation_preparation_20261016/portable-checks.json)

| Retained item | Verified quantity |
|---|---:|
| Original selected A/B/C/D checkpoints, three seeds each | 12 / 54,996,612 bytes |
| Saved validation prediction records | 12 complete files |
| Validation photographs, copied as opaque original bytes | 1,020 |
| Code/test/guide files | 22 |
| Total inventoried payload | 1,075 files / 221,541,490 bytes |
| Archive members including inventory | 1,076 files / 221,721,458 unpacked bytes |
| Compressed archive | 139,593,967 bytes, about 140 MB |
| Held-test images, held-test label rows, training image bytes | 0 / 0 / 0 |

The package also includes the original development manifest, pinned MobileNet
initializer, parent recipe/binding/custody references, unchanged inference model,
protocol and a deliberately disabled authority template. Training identities and
labels in the development manifest are retained solely for split disjointness;
their image bytes are not included. No teacher cache, optimizer state, full public
corpus archive or installed runtime is bundled.

Package inventory SHA256:

    9f90a935b7a8e24dcc73cdff45fd6be3e8500bb6e6a902ab223bf505474d690a

Compressed archive SHA256:

    6d9ca57d6b1841f257412054df92b1d1e4af3c8ecccffb23a18b454599859737

Every archive member was streamed back and compared with its original package
size and SHA. No unsafe paths, symlinks, missing members or extra files passed.

### What was implemented

The new `experiments.flowers102_final_eval` module is separate from the existing
training code. The parent model, preprocessing and train/validation split guard
were not edited. Implementation lives in the existing attached preparation
worktree; its complete runnable copy is sealed inside the archive.

1. **Frozen inputs and authority.** All twelve selected checkpoint byte identities
   and original selected epochs are mandatory. Wrong host, source, package,
   deadline, phase, checkpoint or manifest is refused. The shipped template has
   GPU/test authority disabled and no host or clock filled in.
2. **Native development replay.** Future remote-only code strictly reloads every
   selected state, verifies task/seed/condition/epoch/recipe/binding and the
   1,114,194-parameter architecture, freezes gradients, then compares all 1,020
   saved validation outputs per checkpoint. Exact argmax and the protocol's
   numerical tolerances are required; state digests must remain unchanged.
3. **Separate protected admission.** Only after an explicit test release and a
   successful same-host/package/window parity receipt may the future remote
   admission read original held-test/official-label records. It checks the
   original archive/MAT identities and official membership, then writes separate
   image-input and label-scoring manifests. This admission has not been run.
4. **Label-blind prediction.** The fixed twelve-checkpoint queue retains the
   original ten views, batch12, float32 and probability-mixture inference. The
   forward dataset has no label field. Files are durable per checkpoint, with
   image/checkpoint hashes, branch logits, probabilities and predictions. Progress
   contains counts—not interim test accuracy.
5. **Complete seal before scoring.** Missing, duplicate, reordered, modified or
   substituted outputs prevent the complete seal. Only then does the scorer open
   label rows, derive all three fixed populations and compute every seed/class
   metric and B−A/C−A/C−B/C−D contrast.
6. **Fixed uncertainty and audit.** The specified paired within-class exact-group
   bootstrap uses 20,000 repetitions, the fixed population RNG seeds and draw
   order, basic intervals, primary-family Bonferroni adjustment and separately
   labeled descriptive intervals. Literal count/recall reconstruction checks the
   saved metric reports; a second deterministic resampling pass checks the saved
   distributions and intervals.
7. **Bounded failure and preservation.** Separate one-shot phase claims, original
   absolute deadlines, GNU timeout with INT/KILL, process-birth/exit receipts,
   exposure journals and no automatic retry. The terminal preservation helper
   retains unique records and partial failures while excluding duplicate image,
   checkpoint and runtime payloads. Main still owns actual host admission,
   monitoring, verified off-instance custody and exact provider Stop.

### Verification actually performed

**46 distinct generated checks passed:** 45 focused tests plus one complete
all-class/all-arm integration. The 45 focused tests also passed when imported
from the sealed package rather than the working source tree.

The end-to-end fixture used **104 generated records covering all 102 classes**,
all twelve condition/seed positions, three generated sensitivity populations,
full 20,000-repetition distributions and a second complete audit replay. It is
not a sample of real Flowers test records and its output is not recognition
evidence. Smaller hand-checkable fixtures independently verified unequal class
support, macro versus micro denominators, paired corrections/regressions,
duplicate cluster sampling, draw order and interval arithmetic.

Generated image/tensor tests exercised view preprocessing, strict generated
state reload, frozen evaluation mode and the unchanged branch/fusion formula.
No retained checkpoint was deserialized. No real image was decoded. The final
verification process installed a read guard against the original held-test,
official MAT and full integrity-inventory paths; it recorded no protected read
attempt. All three native entry points refused execution on the Mac before
host/model/data access or output creation.

The final source check found no training calls or implicit acquisition imports
in the evaluator. Actual parent source hashes and completed scientific report
hashes still match their frozen values. No source guard was weakened to make
test access pass.

#### Combined Main self-review and corrections

Test-first work and the final source review caught and corrected:

- An inventory rule that could otherwise overlook a nested file named
  `inventory.json`.
- Placement of the one-shot claim inside the sealed package; claims now live in
  a durable sibling directory so the worker's package check remains valid.
- Authority-file reserialization changing its byte identity; launch preserves
  the exact approved bytes.
- Missing early admission exposure journaling; failed metadata reads now retain
  an explicit conservative exposure record.
- A fixed full-study count in the generic audit receipt; counts now come from
  actual sealed coverage, while native admission still requires the frozen full
  population and queue.

The initial generated tests failed before these behaviors were implemented or
corrected. A temporary-path assertion was adjusted for macOS's canonical
`/private/var` path, and the standalone integration invocation was corrected to
use module discovery. Final recorded checks have zero errors, failures or skips.
No scientific rule, endpoint, checkpoint, tolerance or test sample was changed.

This is **Main's combined engineering/statistical self-review**, not an
independent person's acceptance. Existing A/B/C owners remain on hold; no
replacement agents or routine external messages were used.

### Remaining execution gates

1. Fresh explicit resource authority, exact host identity, original provider clock,
   bounded deadline and preservation destination.
2. Actual remote runtime admission and successful all-checkpoint validation
   parity. Generated CPU checks do not certify CUDA behavior or throughput.
3. Explicit protected-test release. Only then may the original held records be
   staged and their exact manifest identity admitted. No test identity was guessed
   or inspected during this preparation.
4. Complete test inference, scoring/audit, destination custody verification and
   an independently verified exact Stop. Markdown findings are written locally
   afterward, without keeping compute running for documentation.

The package is ready for those gates; **no GPU run or test opening is authorized
by this readiness file itself**. If a run is approved without test release,
perform validation parity only, then preserve and Stop rather than idle. Do not
restart an old stopped instance, silently repeat a failed phase or reset a clock.

### Scientific and academic limits

No final accuracy or improvement exists yet. A/B/C/D validation findings and their
unresolved C−D mechanism remain unchanged. Known duplicate relations, repeated
development exposure, unknown subjects and pretraining overlap remain disclosed.
Conditional bootstrap intervals are not proof of physical independence or
training-seed population effects. Ordinary distillation/view matching retain
their established-work attribution; implementation is not a novelty claim.

Affected rubric: controlled design, implementation depth, reproducibility,
critical discussion and attribution. Assumptions: retained official source and
checkpoint custody remain valid; actual native parity is still required.
Human authorship, understanding, submission and institutional approval are not
inferred from these AI-role artifacts.

Files added/updated: isolated evaluator/tests/run guide; sealed package/archive
and verification receipts; this readiness record; implementation plan/checkpoint
and compact project/current/next/contribution/weekly records. Previous reports,
protocol, model source, checkpoints and tomato demo are unchanged. The existing
worktree is retained; no commit, merge, push or external publication was made.

---

## FLOWERS102_PARITY_COMPATIBILITY_METHODS.md — Flowers 102 two-batch compatibility diagnostic: methods and provenance

> Original path: `docs/research/FLOWERS102_PARITY_COMPATIBILITY_METHODS.md`

## Flowers 102 two-batch compatibility diagnostic: methods and provenance

16 October 2026 · Main Supervisor · Completed on instance 56255665

### 1. Purpose, authority and exclusions

This diagnostic investigated the two numerical violations in the preserved first final-evaluation attempt. It was not a repeat of the full experiment. The Initiator approved the finite two-batch diagnostic, supplied a fresh SSH endpoint, and then answered “yeah” to the explicitly bounded setup/diagnostic/verified-backup/Stop request. Resource limits are retained in the operational authority record; this research report contains no rental prices.

The scope admitted only the A17 and A43 selected ordinary-distillation checkpoints and their original twelve-image validation batches. It excluded training, new parameter settings, tolerance changes, the full twelve-checkpoint replay, protected-test access, demo changes, new rentals and old-host operations. Main operated this milestone; A/B/C remained on hold.

The [original failed-attempt findings](FLOWERS102_FINAL_EVALUATION_FINDINGS.md), [source-only diagnosis](FLOWERS102_PARITY_SOURCE_DIAGNOSIS.md) and [frozen protocol](FLOWERS102_FINAL_EVALUATION_PROTOCOL.md) remain historical evidence. The present diagnostic does not replace their recorded outcomes.

### 2. Inputs and exact batches

Both selected checkpoints were epoch 15, from the retained ordinary-distillation condition. No reselection was performed.

| Checkpoint | SHA-256 |
|---|---|
| A17 | `4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e` |
| A43 | `4aa5acd2e21225077395e2d10c2815f106e52a1dcbc4589e2ef9d93ca5b414b4` |

| Checkpoint | Original batch, one-based | Ordered image IDs |
|---|---:|---|
| A17 | 16 | 2678, 2694, 2696, 2709, 2720, 2730, 2738, 2745, 2753, 2782, 2802, 2803 |
| A43 | 85 | 8119, 8121, 8133, 8138, 8157, 8173, 8174, 8176, 8179, 8182, 8185, 8187 |

These are validation rows from the unchanged development manifest. The failing records occupy positions 10 and 8 respectively, zero-based. The full batches were retained because single-image replay would change matrix dimensions. No held-test or training photograph was included in the kit.

The minimal kit contained 53 payload files / 20,674,457 bytes: 24 original image files, two selected checkpoints, the original MobileNet initializer, original source and necessary JSON/provenance. Source/checkpoint/image copies were checked against their existing inventories before and after byte copying. Reference JSON was a recorded subset in original order, not a replacement reference.

Kit archive: 18,875,099 bytes; SHA-256 `2346cebf8dc12a713f75644f87523f32a0fed2784e6b760f67397cfa2655ebe7`. Inventory SHA-256: `f24842e1b8e51ed8eb361a091ea183036fcf2a71b3313fb5f7d563b03e3172c8`.

Mac assembly and all post-run work used only code, JSON and opaque byte storage. Photograph decoding, model execution and tensor deserialization occurred only on the authorized remote host.

### 3. Unchanged recognizer and controlled paths

The archived Compact model constructs ten fixed 224 × 224 views: one overview and nine detail views. Shared encoder outputs are reshaped to `[batch,10,576]`. The overview head consumes the first view; the detail branch consumes the remaining nine. Its projection is 576→128, followed by class-specific attention and 102-class region scores. Attention-weighted region scores form the detail logits. The final prediction uses the original equal mixture of overview and detail class probabilities.

The model/preprocessing source SHA-256 is `d588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1`. The failed evaluator source SHA-256 is `45c5ce8fb1eb0abd6343ad15ab129fc4ffdfd9d65a8edd8bce1a0421cdd18b8a`. Both files were copied unchanged; the diagnostic wrapped their calls at runtime.

#### Parent path

Use the archived constructor, strict selected-state load, then archived `experiments.flowers102.run.evaluate_model`. Preserve its original partially enabled parameter flags. Use its `Images` dataset, batch 12, shuffle false, four persistent workers and seed-specific loader generator. This reconstructs the parent evaluation path; it does not invoke the training loop.

#### Failed evaluator path

Use archived `experiments.flowers102_final_eval.native.run_forward` and its original restore routine. That routine clears every parameter flag after loading. Its loader and sealed-prediction workflow are preserved. Record its own native checkpoint/state readback.

#### Restored evaluator path

Call the same failed evaluator and restore routine, but record the constructor’s per-name flag map and restore that map immediately after original restore. This is the only change relative to the failed evaluator. Do not modify tensor values, contiguous layouts, batches, pooling, precision, environment, tolerance or decoder.

The parent and evaluator loader implementations differ; that difference was not removed. Causal isolation is provided by **failed versus restored evaluator**, which retain the same evaluator loader and differ only in the flag restoration. Their matching parent result supplies the reference check.

Restored execution was conditional: parent within tolerance, failed evaluator outside tolerance, both uninstrumented repetitions exact, and tracing output identical. Those prerequisites passed for each checkpoint.

### 4. Repetitions and instrumentation

For each checkpoint, run parent 1/2/3, failed 1/2/3, then conditionally restored 1/2/3. Runs 1 and 2 have no forward hooks or profiler. Run 3 uses read-only pre/post hooks and a single-cycle CPU operator profiler. Compare run 2 against run 1, and run 3 against run 1. No discarded repetition or hidden native retry occurred.

The instrumented call records exact named-parameter shapes/flags at construction, restore and forward; actual inference/gradient/training state; all-BatchNorm-eval status; tensor shapes, strides, offsets and value hashes; and detail-projection operator names/shapes/parent chains.

Captured boundaries:

1. Rendered `[12,10,3,224,224]` model input, retained as metadata/value hash only.
2. Pooled encoder output `[120,576]`.
3. Detail slice `[12,9,576]`.
4. Detail projection `[12,9,128]`.
5. Overview logits `[12,102]`.
6. Attention `[12,9,102]`.
7. Region logits `[12,9,102]`.
8. Pooled detail logits `[12,102]`.
9. Final probabilities `[12,102]`.

The eight intermediate/output tensors other than the large rendered input were saved natively for each instrumented path. That avoids storing duplicate rendered image tensors while preserving unique intermediate evidence. Hooks capture existing values; they do not replace the projection with a recomputed equivalent. The comparison reports the first non-exact recorded boundary, not every possible internal operation.

The profiler emitted its standard single-cycle event-clearing warning. Each invocation used one cycle, and actual event records were present and audited; the warning is retained in the logs. CPU dispatch identifies `aten::mm` versus `aten::bmm`, not individual GPU kernel internals.

### 5. Runtime and independent guards

| Item | Recorded value |
|---|---|
| Instance / provider host / machine | 56255665 / 566749 / 137510 |
| Hostname | 976a3b4f2205 |
| Boot ID | 6f01bd39-36b3-4018-ba9e-20d26ff61d2e |
| GPU UUID | GPU-c9a171e3-9fc0-78cb-e625-fa20aefff701 |
| Hardware | RTX 4090, 24,564 MiB; 50 GB disk |
| Python | 3.11.16 |
| Torch / torchvision | 2.11.0+cu126 / 0.26.0+cu126 |
| NumPy / SciPy / Pillow | 1.26.4 / 1.17.1 / 12.2.0 |
| CUDA runtime / driver | 12.6 / 570.172.08 |
| cuDNN version API result | 91002 |
| TF32 / cuDNN benchmarking | Disabled / disabled |
| Deterministic algorithms | Enabled |
| CPU thread settings | 2 |
| CUBLAS_WORKSPACE_CONFIG | `:4096:8` |
| TORCH_LINEAR_FLATTEN_3D / NVIDIA_TF32_OVERRIDE | Unset / unset |

Hostname, boot, instance ID, GPU and original deadline were checked before native work. The original provider start was **14:13:13.479913 UTC**; research cutoff **14:53:13.479913 UTC**, absolute Stop **15:13:13.479913 UTC**. These clocks were not reset at release.

Setup ran once under an independent timeout, completing in about 77.27 seconds. Diagnostic release was at 14:26:32.995 UTC; its inner timeout started at 14:26:33.134, with a 300-second INT limit and KILL after 10 seconds, inside a separate 340-second outer limit. Worker results completed at 14:27:08.747; the supervisor reaped its child with exit zero at 14:27:10.649. No heartbeat was needed to enforce those bounds.

Owned process records: setup outer 1428/SID1428/startticks147867873 and child 1432/SID1432/startticks147867888; diagnostic outer 1570/SID1570/startticks147885601 and child 1574/SID1574/startticks147885615. Preservation later verified those owned groups had no live non-zombie processes.

The entire native diagnostic took roughly 36 seconds after worker release, including model construction, repeated loading, rendering, execution, tracing and output writes. Individual invocation times are retained in `postrun-json-audit.json`. These are diagnostic timings with cold-start and instrumentation effects, **not a fair latency or cross-version performance benchmark**.

### 6. Numerical audit and unchanged protocol

The scalar rule remained `abs(actual − reference) ≤ 1e-5 + 1e-5 × abs(reference)`. Array sizes, finite values, record ordering and class decisions were checked before interpretation. Both detail-score failures were reproduced without relaxing that rule. Restored outputs were exact, not merely just inside the threshold.

Remote audit reopened all six native trace files using the installed runtime. It checked 48 tensors against captured shapes, finite-value checks and contiguous-value SHA-256s. Model state digests before/after all 18 forwards matched. Audit made no additional model forward.

After Stop, a separate standard-library-only local checker recomputed output/reference comparisons, repetition equality, flag counts and operator selections from retained JSON; verified all opaque payloads again; checked native-readback receipts, trace byte equality and original protocol/source pins. Two initial checker invocations stopped on incorrect local source-path assumptions; correcting those paths to the original sealed package completed the audit. This changed no evidence and reran no native computation.

Unchanged protocol SHA-256: `b6fe7dc6e8de7bfd2295e70809b7e4f4a82a9859499cd699e5aa47bac8da1fb1`.

Unchanged protocol-lock SHA-256: `4a9e60010acb96a4d8eca8dbab2dc57d9c2eefa2de546562d61620833963998a`.

Nine generated control tests passed before native release, after observed test-first failures. They cover identity/deadline/scope, exact batches, comparison validity, conditional restored-path admission, Mac native-execution rejection and absence of forward hooks in ordinary passes. They do not substitute for native evidence or independent-person review.

### 7. Source rationale and attribution

PyTorch’s pinned linear code distinguishes matrix input layouts and can route higher-dimensional inputs to `matmul`. Its matrix code can fold a higher-dimensional operand based on the other operand’s gradient flag or layout. The observed noncontiguous slice and weight metadata explain why these two paths dispatched differently in this runtime. [Linear.cpp v2.11.0](https://github.com/pytorch/pytorch/blob/v2.11.0/aten/src/ATen/native/Linear.cpp) · [LinearAlgebra.cpp v2.11.0](https://github.com/pytorch/pytorch/blob/v2.11.0/aten/src/ATen/native/LinearAlgebra.cpp).

PyTorch explicitly distinguishes mathematical equivalence from bitwise equality in floating-point batched calculations. This diagnostic checks a specific application of that issue; it is not a newly invented numerical algorithm. [Numerical accuracy documentation](https://docs.pytorch.org/docs/2.11/notes/numerical_accuracy.html).

### 8. Custody, Stop and evidence locations

Remote root: `/workspace/flowers102_compatibility_56255665_20261016`.

Local controls: [compatibility control directory](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/compatibility_56255665_20261016).

Off-instance custody for this task: [Mac preservation directory](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_compatibility_56255665_20261016). This is a verified local archive, not a claim of cloud redundancy or guaranteed future access to the stopped disk.

The preserved 230 payloads total 10,481,901 bytes. Archive SHA-256 is `d112757cc4802932dc7675b4ad5cdd027f0cd94a97af3927badd189d982efe54`; inventory SHA-256 is `c2660d6ee5869798b8919bcd2533bfb61d50bc4667e96317e8b9a4728ac48fe9`. Every payload size/hash and archive membership passed Mac readback before Stop. Duplicate public inputs, runtime and already-preserved checkpoints were excluded from the return transfer.

Main notified the Initiator of the exact instance, inventory, destination and passed readback. Mac-side API inspection was refused with HTTP 401; no API Stop was attempted. The authenticated provider UI issued one Stop and its confirmation. A fresh provider page subsequently showed instance 56255665, host566749/machine137510, Current Exited and Intended Stopped at 14:31:40 UTC. No Delete, Start or restart was issued. Reports and the local-only supplemental inventory were completed after verified Stop.

Key retained files, relative to the preservation directory:

- `mac-readback.json`, `preservation-readback.json`, `retained/inventory.json`.
- `retained/results/summary.json`, `comparison-17.json`, `comparison-43.json`.
- `retained/results/{parent,failed,restored}-{17,43}-{1,2,3}/`: predictions, flags, timings and state receipts.
- The six `*-3/` folders additionally contain `tensor-metadata.json`, `detail-operator-events.json`, and opaque `intermediates.pt` files.
- `retained/operator/audit.json`, `preserve-claim.json`, both supervisor exit records and logs.
- `retained/operator/diagnostic.py` and other executed controls; `retained/kit-evidence/code/` contains the unchanged scientific sources.
- `local-closeout/` retains local-only build/tests/verification/Stop/report evidence with a separate byte inventory.

### 9. Review and next handoff

Affected rubric criteria: implementation quality, controlled experimental reasoning, reproducibility, verification, critical discussion and academic integrity. Main self-review checked scope, original references, two independent repetitions, instrumentation equivalence, state invariance, trace evidence, custody and shutdown. No separate person/team performed independent review; no novelty or institution-level approval is asserted.

Files changed are confined to the diagnostic controls/evidence, these two Markdown reports, plan completion and compact project records. Original model/evaluator/protocol/result archives are unchanged. Assumptions and limits are explicit: two selected development batches, one current runtime, ATen-level traces, no test evaluation and no general hardware guarantee.

Next handoff is human review of the [findings](FLOWERS102_PARITY_COMPATIBILITY_FINDINGS.md), then a separately scoped minimal evaluator-package correction and full validation gate. The diagnostic success itself neither authorizes that execution nor opens the protected test set.

---

## FLOWERS102_PARITY_SOURCE_DIAGNOSIS.md — Flowers 102 parity source diagnosis: evaluator flags differ from parent validation

> Original path: `docs/research/FLOWERS102_PARITY_SOURCE_DIAGNOSIS.md`

## Flowers 102 parity source diagnosis: evaluator flags differ from parent validation

16 October 2026 · Main Supervisor · Source/JSON-only investigation

**Later evidence:** the separately approved [two-batch native diagnostic](FLOWERS102_PARITY_COMPATIBILITY_FINDINGS.md)
has now reproduced both violations and restored exact outputs by restoring only
the constructor flags. GPU56255665 is stopped and test remains closed. The source-only
statements below describe this earlier investigation, not the later native result;
they are preserved as the pre-execution reasoning record.

### Conclusion

**The proposed parameter-flag mismatch is confirmed in the retained code.** The parent validation path kept the constructor’s partially trainable parameter flags. My final evaluator added `model.requires_grad_(False)` immediately after loading each selected checkpoint.

Both paths used `model.eval()` and `torch.inference_mode()`. The mismatch is therefore in parameter metadata, not a missing inference-mode context or an intentional change to the recognition formula.

This is a concrete execution-path difference to isolate first. **It is not yet a demonstrated explanation of the two numerical violations or a verified fix.** No model was run, checkpoint deserialized, photograph decoded, GPU contacted/restarted, protected test opened, or tolerance changed for this investigation. The failed attempt and its preserved reports remain unchanged.

### 1. Scope and evidence

The Initiator supplied the numerical-reproduction note and requested the parent-versus-evaluator inspection it describes. This investigation used only the archived Python sources, development manifests, saved validation JSON and runtime records, plus official PyTorch v2.11.0 source. It did not infer new native-execution authority.

Eleven selected source/runtime/manifest files were checked against their original custody inventories by count entry, size and SHA256. The [machine-readable comparison](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_compatibility_20261016/source-comparison.json) records their identities, all twelve original/reference comparisons, and both failure batches. A fresh [source/JSON verification receipt](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/final_evaluation_compatibility_20261016/source-verification.json) confirms those checks and unchanged original protocol/lock identities; it is not a native compatibility result.

Relevant archived files:

- [Parent model, preprocessing, parameter flags and pooling](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/source/experiments/flowers102/model.py:52).
- [Parent view-transfer construction and validation loader](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/source/experiments/flowers102_view_transfer/run.py:51).
- [Parent validation function](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/source/experiments/flowers102/run.py:186).
- [Failed evaluator restore](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/operator/source/experiments/flowers102_final_eval/native.py:53).
- [Failed evaluator forward loop](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_final_evaluation_56251240_20261016/retained/parity/operator/source/experiments/flowers102_final_eval/native.py:78).

The model/preprocessing source is **byte-identical** between parent and evaluator, SHA256:

    d588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1

### 2. Parameter flags: confirmed source difference

The parent constructs the Compact model, freezes the encoder, then enables encoder blocks 8 onward. Its heads retain the normal trainable flag. Training and validation do not reset that map. The selected state dictionary contains tensor values, while the constructor establishes the flags.

The evaluator calls the same constructor, loads the selected state strictly, and then explicitly resets every parameter flag to false. Loading values does not itself justify that reset: PyTorch preserves the module’s parameter `requires_grad` properties during state loading. [PyTorch v2.11.0 module implementation](https://github.com/pytorch/pytorch/blob/v2.11.0/torch/nn/modules/module.py).

The exhaustive **source-derived rule for existing named parameters** is:

| Name or name family | Parent validation | Failed evaluator |
|---|---|---|
| `encoder.0.<block>.*`, block below 8 | false | false |
| `encoder.0.<block>.*`, block 8 onward | true | false |
| `preview_head.0.weight`, `preview_head.0.bias` | true | false |
| `preview_head.2.weight`, `preview_head.2.bias` | true | false |
| `detail_features.0.weight`, `detail_features.0.bias` | true | false |
| `detail_classifier.weight`, `detail_classifier.bias` | true | false |
| `detail_attention.weight`, `detail_attention.bias` | true | false |

Pooling/flattening modules have no learned parameters. BatchNorm buffers are not parameter flags. All twelve parent result records report 953,474 trainable scalar parameters out of 1,114,194 total, consistent with this constructor rule. The evaluator makes the trainable-flag count zero by source construction.

**Evidence limit:** neither run retained a complete live `named_parameters()` flag dump at the precise validation call. The table is derived from the verified constructor and call path, not a fabricated runtime trace. A future compatibility check should record every exact name, shape and flag before and after loading and device transfer.

Keeping the parent flags does not require training: validation still runs in inference mode without backward or optimizer steps. State-value digests alone do not test flag equivalence.

### 3. The detail slice exists; its historical strides were not recorded

The actual retained model performs:

    encoder(input.flatten(0, 1)).reshape(batch, 10, 576)
    overview = preview_head(x[:, 0])
    features = detail_features(x[:, 1:])
    attention = detail_attention(features).softmax(1)
    region_logits = detail_classifier(features)
    detail = (attention * region_logits).sum(1)

For both failing original batches, batch size is 12. The source therefore specifies pooled features of shape **[12,10,576]**, an overview input **[12,576]**, and a detail input **[12,9,576]**. Detail projection is 576→128; attention and region classifiers are 128→102. There is no explicit contiguous copy between the nine-view slice and its first linear layer.

If the pooled feature tensor is standard contiguous, its strides are [5760,576,1]. The detail slice retains those strides with storage offset 576, so its leading dimensions do not flatten as a view: 5760 differs from 9×576=5184. These stride values are a **conditional layout derivation**, not measured historical values. The actual stride/contiguity and operator trace are missing from both archives.

The overview input is two-dimensional even if its row stride contains gaps. The detail input is three-dimensional. PyTorch v2.11.0’s linear implementation sends biased 2-D inputs through `addmm`, uses a fused flattened path for eligible contiguous higher-dimensional inputs, and otherwise reaches `matmul` unless a force-flatten environment option applies. [Pinned Linear.cpp](https://github.com/pytorch/pytorch/blob/v2.11.0/aten/src/ATen/native/Linear.cpp).

Within `matmul`, `should_fold` examines the smaller operand’s `requires_grad` flag and returns a flattened matrix path when that flag is true and no output argument is supplied. That branch is not guarded by GradMode. Otherwise stride conditions can prevent folding and lead to batched multiplication. This supports a specific hypothesis at the first detail linear layer, conditional on the actual operand flags/layout and dispatch. [Pinned LinearAlgebra.cpp](https://github.com/pytorch/pytorch/blob/v2.11.0/aten/src/ATen/native/LinearAlgebra.cpp).

**Leading hypothesis:** changing the detail projection weight’s flag changes the chosen matrix operation on the sliced three-dimensional input, while the two-dimensional overview keeps its path. Actual operator traces are still needed; the fact that the overview matches does not prove the pooled features themselves match. Mathematically equivalent batched and unbatched operations can differ numerically, as documented by [PyTorch numerical accuracy](https://docs.pytorch.org/docs/2.11/notes/numerical_accuracy.html).

No contiguous conversion, flattening rewrite, driver change or backend sweep was applied.

### 4. The finite comparison

| Check | Verified result | Remaining limit |
|---|---|---|
| Parameter flags | Parent partial map versus evaluator all-false is confirmed by source | Exact live per-name and transposed-operand flags were not logged |
| Evaluation context | Both use eval and inference mode; parent BatchNorm override keeps statistics in eval | Native context assertion still belongs in a future trace |
| Detail layout | Identical source; [batch,10,576] then nine-view slice, no explicit contiguous copy | Historical strides/operator dispatch absent |
| Pooling and fusion | Byte-identical attention, multiplication, sum and 50/50 probability mixture | No saved intermediate trace to identify first divergence |
| Batch construction | All 1,020 ordered IDs and path/size/hash fields match; all twelve reference-file contents match the parent | Rendered input tensors were not logged in this replay |
| Backend | Same recorded Python 3.11.16, torch 2.11.0+cu126, torchvision 0.26.0+cu126, CUDA 12.6, NumPy 1.26.4, SciPy 1.17.1, Pillow 12.2.0 | Different recorded driver and unrecorded inherited environment |

Both launchers explicitly set CUBLAS_WORKSPACE_CONFIG=:4096:8, CPU thread environment values to 2, and their sealed code path. Both workers disable TF32/cuDNN benchmarking and enable deterministic algorithms. This establishes equality of those declared settings, not complete binary/kernel equivalence.

The parent used persistent loader workers and an explicitly seeded loader generator; the evaluator used nonpersistent workers and no explicit generator. Validation shuffle is false in both, and JSON confirms identical actual ordering and batch partition. Fixed preprocessing is byte-identical and contains no random transform. These loader differences are recorded, not asserted to cause or cure the numerical error.

Parent and evaluator methods record driver **580.142 versus 550.120**, respectively. These are historical admission reports; no live driver re-query occurred. Both hosts were RTX 4090s but not the same machine. Neither a version match nor this driver difference establishes the numerical cause. Full inherited values such as TORCH_LINEAR_FLATTEN_3D, effective cuBLAS/cuDNN details and dispatch traces were not archived. [Parent runtime/methods](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md:142) · [Failed-attempt methods](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_EVALUATION_METHODS.md:29).

### 5. Exact batches for a later authorized check

The retained parent manifest and the evaluator’s image-input rows match exactly. Their common development-manifest SHA is:

    ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de

The saved original prediction order is also identical for all twelve references.

| Checkpoint / failing image | Original batch (one-based) | Position within batch (zero-based) | Full ordered batch IDs |
|---|---:|---:|---|
| A17 / 2802 | 16 | 10 | 2678, 2694, 2696, 2709, 2720, 2730, 2738, 2745, 2753, 2782, 2802, 2803 |
| A43 / 8179 | 85 | 8 | 8119, 8121, 8133, 8138, 8157, 8173, 8174, 8176, 8179, 8182, 8185, 8187 |

Both batches contain twelve images; even the final batch is full because 1,020 is divisible by 12. Replaying just one image would change the matrix shapes and is not the specified diagnostic.

### 6. Proposed bounded compatibility check — not implemented or run

The first native comparison should use these two selected checkpoints and their original batches on a single freshly authorized host:

1. Run the archived parent validation function with constructor flags retained.
2. Run the failed evaluator path with its all-false flags.
3. Repeat identical invocations to distinguish repeatability from cross-path differences.
4. Capture actual named-parameter flags, eval/inference state, tensor shapes/strides/contiguity and the selected operator path.
5. Compare rendered inputs, pooled crop features, detail projection outputs, attention weights, region logits, pooled detail logits and final probabilities. Capture existing outputs/hooks without substituting mathematically equivalent recomputation. Preserve hashes/comparison summaries for large rendered inputs; keep unique intermediate evidence bounded.
6. Only if evidence supports it, test the evaluator with the parent’s original flag map restored as the single controlled change. Keep eval/inference mode, checkpoint values, images, batch shape, precision and all scientific settings fixed.

The candidate repair is **preserve constructor parameter flags when restoring**, not unfreeze all parameters indiscriminately. It has not been applied to the immutable v1 evaluator or a new package. Instrumentation must itself be checked not to alter ordinary outputs.

| Native observation | Interpretation |
|---|---|
| Parent path matches historical reference and failed evaluator diverges; restoring only flags removes the first divergence | Supports a flag-dependent evaluator defect on that host |
| Parent and evaluator agree with each other but both miss the reference | Wrapper difference alone does not explain historical reproduction |
| Repeated identical path calls differ | Investigate within-host repeatability first |
| Restored flags still fail or divergence precedes the detail head | Do not claim this hypothesis is sufficient; retain trace and stop the bounded check |

Two passing batches would not pass the original gate. After a verified, documented repair, all twelve checkpoints must pass the full 1,020-image replay with the original tolerance before a separately admitted final-test phase. No automatic native retry, stopped-host restart, test release or compatibility amendment is authorized here.

### 7. Current status, integrity and next handoff

The original status remains **validation decisions reproduced; numerical gate failed; test not run**. This investigation strengthens one candidate explanation; it neither invalidates the previous validation gains nor confirms a new scientific result.

GPU 56251240 remains at its last verified Exited/Stopped state; this turn made no provider or SSH request. No image/model/feature/tensor execution occurred locally. No held-test data, prior model checkpoints, saved references, protocol, scientific package or original failure archive were modified.

Files added: this diagnosis, source-comparison JSON, source-verification receipt and research checkpoint. Additive status/next/contribution/weekly records link this finding. Affected rubric criteria: implementation diagnosis, reproducibility, experimental control and transparent limitations. Self-review used complete relevant call paths, primary upstream source and eleven inventory-backed file checks; no independent-person review or experimentally verified causal claim is made. Existing-method attribution remains unchanged.

**Next handoff:** human review of this confirmed source difference, followed—only with a separately scoped approval—by the two-batch native compatibility check. A fresh recovery window and exact host admission must be defined; the stopped attempt’s budget and authority do not renew.

---

## FLOWERS102_EVALUATOR_V2_READINESS.md — Flowers 102 evaluator v2 — minimal flag repair ready

> Original path: `docs/research/FLOWERS102_EVALUATOR_V2_READINESS.md`

## Flowers 102 evaluator v2 — minimal flag repair ready

16 October 2026 · Main Supervisor · Package preparation, not native parity success

### Outcome

**The corrected evaluator package is built and verified for the complete
twelve-checkpoint validation replay.** It preserves the archived constructor's
exact parameter-flag map by name and keeps inference mode enabled. No training,
arithmetic change, reference replacement or tolerance relaxation was introduced.

All **47 distinct generated checks** pass in the preparation source and again
from the sealed package. Every archive member passes size/SHA readback. No GPU
was started, no provider/SSH action occurred, and no retained model or real
photograph was executed on the Mac. Protected test stayed closed.

The [two-batch diagnosis](FLOWERS102_PARITY_COMPATIBILITY_FINDINGS.md) remains
evidence for those two batches in the tested runtime. **The complete corrected
12 × 1,020 replay has not run or passed.** It is the next check, not another
model experiment. The original failed full gate remains failed and preserved.

### What changed

The Initiator requested the specific repair supported by the controlled
diagnosis, without another diagnostic campaign. V2 removes the evaluator-only
`model.requires_grad_(False)` call. It does not replace it with all-true flags or
an enabled-parameter-count test.

For each freshly constructed model, the evaluator captures `{parameter_name:
requires_grad}`. It requires the identical complete Boolean map after strict
checkpoint loading and evaluation-mode selection, after CUDA transfer, before
each forward batch, and at completion. A missing, extra, renamed or changed flag
is rejected. Native readbacks retain the constructor, post-load, post-device and
final maps, alongside the number of forward batches checked.

The original partial map is defined by the byte-pinned archived constructor,
not by a newly invented list. Parameter metadata is separate from gradient
recording: the existing `torch.inference_mode()` block remains intact, as do
`model.eval()`, BatchNorm evaluation and before/after state digests.

Only these three payloads differ from v1:

| File | Change |
|---|---|
| `experiments/flowers102_final_eval/native.py` | Remove reset; add exact named-map assertions and readback fields |
| `tests/flowers102_final_eval/test_native_admission.py` | Regression for original map, equal-count swaps, eval/inference and unchanged generated state |
| `experiments/flowers102_final_eval/RUN_GUIDE.md` | Identify package v2 and document correction, full replay and separate test-release gate |

The other **1,072 payloads are byte-identical**. This includes every checkpoint,
all twelve original validation-reference files, all 1,020 validation image byte
copies, initializer, parent model/preprocessing, protocol/lock, development
manifest, fusion/parity contracts, scoring, admission, launch and preservation
modules. The protocol ID remains `leaflab_flowers102_final_eval_v1`; v2 is an
evaluator-package revision, not a scientific protocol revision.

See the [exact source diff](../../outputs/flowers102/final_evaluation_flag_repair_20261016/v1-to-v2-source.diff)
and [payload comparison](../../outputs/flowers102/final_evaluation_flag_repair_20261016/revision-comparison.json).
The v1 archive/inventory and prior scientific/diagnostic reports retain their
original hashes. No failure record was overwritten.

### Verification performed

The test-first workflow first ran the corrected expectation against the old
evaluator: the generated-model test failed because the original named map had
been erased. After the minimal repair, all seven focused admission/native tests
passed. The new regression rejects two equal-sized parameters whose flags are
swapped despite an unchanged enabled-scalar count. It also rejects missing,
extra, renamed and non-Boolean map entries.

The generated forward check verifies gradients remain disabled, outputs carry
no gradients, the model and BatchNorm modules remain in evaluation mode, strict
loading rejects a missing state key, and generated state digests stay unchanged.
These are engineering assertions, not a CUDA numerical reproduction result.

| Completed verification | Result |
|---|---|
| Generated unit suite | 46 passed, 0 failures/errors/skips |
| Generated all-class/all-arm integration | 1 passed; complete sealing, three populations and fixed 20,000-replicate statistical audit |
| Same suite/integration from sealed package | 46 + 1 passed again; not 94 distinct tests |
| Native Mac entry-point refusals | 3; no output directory created |
| Protected-source open attempts | 0 |
| Real local checkpoint loads / image decodes | 0 / 0 |
| GPU/provider/SSH operations | 0 |

Generated checks used the existing Python 3.11.15 / PyTorch 2.11.0 CPU test
environment. They do not certify the separate pinned Linux/CUDA runtime or its
speed. The verification driver refuses protected-source reads and real project
checkpoint deserialization. Real validation images and checkpoint files were
handled only as original bytes; no new assets were downloaded.

Evidence: [red/green record](../../outputs/flowers102/final_evaluation_flag_repair_20261016/regression-red-green.json),
[source tests](../../outputs/flowers102/final_evaluation_flag_repair_20261016/tests.json),
[integration](../../outputs/flowers102/final_evaluation_flag_repair_20261016/integration.json),
[sealed-code verification](../../outputs/flowers102/final_evaluation_flag_repair_20261016/portable-verification.json),
[complete receipt](../../outputs/flowers102/final_evaluation_flag_repair_20261016/package-verification.json).

### Sealed deliverable

[Download/local archive](../../outputs/flowers102/final_evaluation_flag_repair_20261016/flowers102-final-evaluation-v2.tar.gz)
· [Run guide](../../outputs/flowers102/final_evaluation_flag_repair_20261016/package-v2/code/experiments/flowers102_final_eval/RUN_GUIDE.md)
· [Inventory](../../outputs/flowers102/final_evaluation_flag_repair_20261016/package-v2/inventory.json).

| Inventory item | Verified amount |
|---|---:|
| Selected checkpoints | 12 / 54,996,612 bytes |
| Original saved validation-reference files | 12 |
| Validation images, opaque byte copies | 1,020 |
| Inventoried payload | 1,075 files / 221,545,671 bytes |
| Archive members including inventory | 1,076 / 221,725,640 unpacked bytes |
| Compressed archive | 139,594,908 bytes |
| Protected-test images / labels | 0 / 0 |

Inventory SHA256:
`00f4b3643140d4633aaa367fa37a567338e7cb822bb9fd85d7dbbc7a758e4c5f`

Archive SHA256:
`764b192647c146ea4fe4e01daf472b6175af82134f8302cf7acfee71e32eeb9a`

Corrected native source SHA256:
`b4f59baae2632521824a321c69272c059665055e74808bf85c3a160951765a09`

The shipped authority template is false/unbound. The kit contains no installed
runtime, teacher cache, optimizer, training-image bytes or protected-test data.

### Next gate and decision boundary

On a separately admitted available GPU under fresh original-start limits, run
the complete fixed A/B/C/D × 17/29/43 validation queue: **12,240 checkpoint–image
predictions on 1,020 distinct already exposed photographs**. For every checkpoint
require original byte/provenance identity, exact saved predicted labels, correct
fusion, unchanged model state, and all branch logits/final probabilities under:

    abs(actual - reference) <= 1e-5 + 1e-5 * abs(reference)

References are the original retained outputs—not outputs produced by v2.
Exact floating-point equality is welcome but is **not** a new requirement.
No checkpoint, seed, epoch, image or failing scalar may be omitted or replaced.
The added named-map receipts must agree; batch12 over 1,020 images should record
85 checked forward batches per checkpoint.

No old stopped instance is restarted and no closed clock is reused by this
preparation. The latest saved diagnostic closeout remains instance 56255665
Exited/Stopped at 14:31:40 UTC; it was not contacted again here. Full validation
success would establish reproduction, not independent recognition performance.
Protected-test release remains a **separate human decision after that success**.
Preserve and Stop within the admitted bounds; do not idle compute for approval
or local writing, silently retry, or change the tolerance if the gate fails.

### Review, limitations and records

Main performed the combined source/verification self-review; A/B/C remain on
hold. There is no independent-person acceptance claim. The test-first workflow
made the regression precede the repair; the verification workflow required sealed
code and archive readback before declaring package readiness.

Affected rubric surfaces: implementation correctness, reproducibility,
methodological validity and critical reporting. This correction adds no learned
method, accuracy gain, novelty evidence or institutional approval. The relative
transfer mechanism question and existing subject/duplicate/pretraining limits
remain unchanged. The tomato demo is unchanged.

Files changed: the three source payloads listed above, the new local build/diff/
verification records and this readiness note; compact project checkpoint,
status, decisions, next actions, source-of-truth, risks/open questions, rubric,
contribution and weekly records were updated without removing history.
Next handoff: review this ready package, then obtain fresh bounded execution
authority for the full validation gate. No further model experiment is proposed.
