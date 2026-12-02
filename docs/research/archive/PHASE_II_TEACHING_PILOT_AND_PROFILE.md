# Phase II Adaptive Teaching Policy — Profiling and Pilot Study Archive

Consolidated profiling readiness/methods/findings and staged pilot readiness/runbook/methods/findings/class-appendix records (the pinned pilot protocol and normalized study outcomes remain at `docs/research/`).

Merged from **8** unpinned intermediate research documents (full text preserved losslessly; SHA256-pinned primary findings remain unchanged at `docs/research/`).

## Contents

- [PHASE_II_TEACHING_POLICY_PROFILE_READINESS.md — Phase II image adapter and bounded profiling package](#phase_ii_teaching_policy_profile_readinessmd-phase-ii-image-adapter-and-bounded-profiling-package)
- [PHASE_II_TEACHING_POLICY_PROFILE_METHODS.md — Phase II teaching-policy profile — methods and provenance](#phase_ii_teaching_policy_profile_methodsmd-phase-ii-teaching-policy-profile-methods-and-provenance)
- [PHASE_II_TEACHING_POLICY_PROFILE_FINDINGS.md — Phase II teaching-policy profile — findings](#phase_ii_teaching_policy_profile_findingsmd-phase-ii-teaching-policy-profile-findings)
- [PHASE_II_TEACHING_POLICY_PILOT_READINESS.md — Phase II teaching-policy pilot — implementation and readiness](#phase_ii_teaching_policy_pilot_readinessmd-phase-ii-teaching-policy-pilot-implementation-and-readiness)
- [PHASE_II_TEACHING_POLICY_PILOT_RUNBOOK.md — Phase II teaching-policy pilot — bounded execution handoff](#phase_ii_teaching_policy_pilot_runbookmd-phase-ii-teaching-policy-pilot-bounded-execution-handoff)
- [PHASE_II_TEACHING_POLICY_PILOT_METHODS.md — Teaching-policy pilot — methods and verification](#phase_ii_teaching_policy_pilot_methodsmd-teaching-policy-pilot-methods-and-verification)
- [PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md — Teaching-policy pilot: completed three-seed study without demonstrated adaptive benefit](#phase_ii_teaching_policy_pilot_findingsmd-teaching-policy-pilot-completed-three-seed-study-without-demonstrated-adaptive-benefit)
- [PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md — Teaching-policy pilot — all 102 validation classes](#phase_ii_teaching_policy_pilot_classesmd-teaching-policy-pilot-all-102-validation-classes)

---

## PHASE_II_TEACHING_POLICY_PROFILE_READINESS.md — Phase II image adapter and bounded profiling package

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PROFILE_READINESS.md`

## Phase II image adapter and bounded profiling package

17 October 2026 · Main-only preparation · No native execution

### Outcome

The real-image/teacher adapter and finite native profiling entry are implemented. **61 generated checks pass**: the existing 35 core checks plus 26 image-adapter, teacher, trajectory and launch checks. This establishes source behavior under generated fixtures—not actual CUDA compatibility, measured hardware requirements, useful teaching interactions or readiness for the full 200-epoch study.

No real photograph was decoded, no pretrained tensor/model was loaded on the Mac, no GPU/provider/SSH operation occurred, and no acquisition or installation was performed. Byte hashing of retained inputs and JSON cohort construction were the only real-data operations. Phase I result reports, the original Phase II review, core-v1 archive and tomato demo were preserved.

### What was built and how

A new isolated `experiments/teaching_profile` namespace connects existing components without modifying their scientific code:

| File | Responsibility |
| --- | --- |
| `views.py` | Sixteen fixed original-image crop rectangles and corresponding 224/448 tensors |
| `adapter.py` | Counted ordinary-plus-selected-view loss, ten-view probe recognition and fixed learner-conditioned features |
| `teacher.py` | Frozen teacher calls, bounded four-view chunks, 768-dimensional features and float64 retained head |
| `runner.py` | Separate student/optimizer trajectories, delayed feedback, observed contrasts, grouped offline checks and timing |
| `contracts.py` | Train-only cohort, exact metadata/path checks and finite exact-host authority |
| `native.py` | Sealed source/runtime/input admission, real loaders, profile outputs, state readback and failure records |
| `launch.py` | One exclusive-create release under independent GNU timeout; no retry/provider action |

Code remains in the existing isolated leaf-reference-preparation worktree and is included in the source archive. The [implementation plan](../superpowers/plans/2026-10-17-teaching-policy-image-profile.md) fixes the finite profile choices. The original [source specification](PHASE_II_TEACHING_POLICY_SPEC.md), [core verification](PHASE_II_TEACHING_POLICY_CORE_READINESS.md) and [proposal/prior-work review](PHASE_II_TEACHING_POLICY_REVIEW.md) remain authoritative for their respective scopes.

#### Image and loss contract

The candidate menu uses sixteen half-width/half-height windows with top-left x/y in {0,1/6,1/3,1/2}. Bounds use floor left/top and ceil right/bottom after EXIF orientation. Each chosen rectangle is resized bilinearly to student224 and teacher448. Compact's original whole-image overview plus nine detail tiles, attention, branch heads and equal probability fusion are unchanged at recognition time.

The profile's training objective is:

`ordinary T4, alpha .25 final-mixture distillation + .25 × mean selected-view T4 KL`.

Exactly four candidate views per teaching image contribute to the added term. Their logits reuse the existing detail projection and classifier; no new head, relative loss, coverage correction or gate is added. The teacher is the generic frozen DINOv2-B/14 encoder with the retained training-fitted Flowers head, not a refitted teacher. Its separate global target uses the existing 448 short-edge bicubic resize/center crop.

The profile trains all encoder parameters with the existing constructor's frozen BatchNorm statistics. AdamW uses head LR .001, encoder LR .0001 and weight decay .0001, float32, constant LR and no scaler. These are explicit **short-profile engineering settings**, not a frozen claim that this is the final competent 200-epoch recipe. The actual student optimizer moments are copied into temporary branches; no virtual-rate amplification or SGD substitute is used.

#### Features and feedback

Each candidate receives eight pre-outcome values: crop x/y; teacher entropy; current-student entropy; teacher top-two probability margin; student's probability of the teacher's top class; KL(teacher||student); and class agreement. Entropies are divided by log102; the prediction-derived features use temperature1. Both policies receive the same fixed values. Neither sees the current probe outcome, labels as features, selected-set attention or a different candidate-information budget.

Each online controller fits only its own trajectory's committed historical episodes. Both predictors also score the common menu for diagnostics; that extra work is counted. Separate offline assessment groups identical model/optimizer/flag/buffer/gradient snapshots across policy names together. Thus naming two identical initial students differently cannot create a false assessment split. Offline labels never become the observed utility for another online student.

### The bounded profile—not the full study

The prepared cohort is deterministic and fixed before pixels are opened. It contains **24 official training images: 12 teaching and 12 probe, zero validation/test**. All endpoints from the retained exact/near-duplicate candidate metadata are excluded before SHA256-based selection. No photographs were visually screened to improve outcomes.

Teaching IDs: 6480, 4970, 4238, 401, 7059, 5718, 1602, 3555, 5755, 3719, 6550, 6845. Probe IDs: 4059, 2927, 2901, 3440, 6989, 7113, 6335, 4851, 3101, 5431, 5670, 7803. Anchor: 6480. This is not a balanced benchmark or a replacement official split. Image identities are disjoint and known duplicate candidates excluded; physical-subject independence remains unknown. Probe photographs previously participated in teacher-head fitting, so their loss is training feedback, not independent generalization.

Each fresh student receives three warm-up steps and two feedback/commit episodes. Every episode measures nine four-view sets twice from the same snapshot. Two separate trajectories therefore require 72 temporary updates/probes and ten real updates. Each begins from matched initialization, then commits its own pre-scored choices. This is enough to exercise the path, not to compare learned policy quality.

The teacher stage requires 204 views (17 per teaching image: global plus16 candidates), in60 forward calls at the fixed maximum chunk of4. Native expected student accounting per trajectory is2,000 candidate-view observations including32 feature views,9,240 recognition views,36 temporary updates/probes and5 real updates. Actual counters, not just these arithmetic expectations, must be reconciled after native execution.

The [input inventory](../../outputs/phase_ii/teaching_profile_20261017/input-pins.json) identifies42 existing files /358,527,869 bytes. These include24 image payloads, retained initializer/head and the pinned DINO source/weights/admission files. Every required byte identity was checked locally; none was decoded or loaded as a model. The source kit does not duplicate those large assets or include validation/test images.

### Verification and problems found

Final focused regression: **61 passed in4.84 seconds** under the existing local environment. This is generated suite duration, not GPU throughput. [Test receipt](../../outputs/phase_ii/teaching_profile_20261017/tests.xml).

Tests cover corresponding geometry on generated pixels, an independent loss calculation, detached/copied teacher targets, gradient flow, exact ten-view probe NLL, immutable feature inputs, state/RNG preservation, malformed/split/group/path rejection, source tamper and authority/deadline refusal, teacher chunk accounting including failed calls, separate student/optimizer objects, delayed own-history fitting, identical-snapshot grouping and no retry after a failed step. The original35 tests retain additive-equivalence, observed-interaction, optimizer-state and failure-rollback checks.

Development caught and repaired event-counter integration and cohort lookup errors, plus generated-fixture mismatches with the archived model/loss dictionary keys. A final control review caught a more substantive issue: the first offline split treated identical snapshots from differently named students as distinct groups. It now groups by complete registered snapshot content without learner identity. The earlier generated output/test receipt is retained with `pre-split-fix` in its name and is explicitly superseded; no real-data result was involved.

The [current generated demonstration](../../outputs/phase_ii/teaching_profile_20261017/generated-results.json) has four episodes and72 temporary steps/probes. Each two-example trajectory records360 candidate observations,1,540 recognition views and5 real updates. All four live-state/RNG restoration checks pass. The generated offline interaction predictor happens to select better in this tiny corrected fixture; this is not a recognition finding, useful-interaction claim or reason to select the method. All outcomes are retained, not only favorable summaries.

Both common-random repeats produce identical contrasts here: about1.90735e−6 for the first snapshot and4.76837e−7 for the second. These small float32 quantities are not evidence of material interaction. Zero repeat spread in a deterministic fixture is not an estimate of sampling variation. The offline record has only two distinct snapshots, with both policy copies of each grouped together; it is an isolation check, not a generalization study.

### Native release safeguards and remaining work

The source refuses Mac execution before asset access, inactive/stale/wrong-host authority, altered source, existing output paths and unsupported runtime. The sole launcher binds inventory/cohort hashes and exact host identity, then uses an independent absolute-remaining-time GNU timeout. A one-hour original-start ceiling with at least five minutes after research is a conservative package guard—not a claim that the human has approved a numeric rental budget. Main must establish fresh bounded authority and custody/Stop supervision before any launch.

The native path measures teacher and complete student episodes, including snapshot copying and digest checks; saves teacher targets/features and final model/optimizer/RNG artifacts; verifies checkpoint tensor/optimizer readback; and records failure work without retry. It unloads the teacher before profiling students. A state fork has live, saved and branch copies—three student states, not one. Peak allocated/reserved CUDA memory and whole-process peak RSS must be observed remotely; the generated suite cannot provide these numbers.

Remaining requirements:

1. Execute this finite profile on an admitted host and verify runtime, memory, timing, all counters and failure/custody behavior. No host was contacted in this preparation.
2. Set the actual long-run augmentation, optimizer schedule, feedback cadence, material/noise criteria and total-cost comparisons using measured costs. Two short episodes and fixed crops do not implement the200-epoch programme.
3. Implement competent ordinary/view-matched controls and useful extra training under matched total cost. The current profile includes both-predictor diagnostics, so its wall time is not a clean single-policy production cost.
4. Keep the three research gates separate: non-additive outcomes; better lessons than the additive control; better recognition at declared cost. Flowers remains development/history. Aircraft/CUB admission and independent protocols are not released here.

No native gain, novelty, deployment promotion, hardware minimum or full-study execution readiness is claimed.

### Evidence, rubric, self-review and handoff

Rubric impact: implementation depth, controlled experimentation, reproducibility, mathematical reasoning and limitations. Attribution: Initiator's fixed-size contrast/additive-gauge correction; archived Compact/DINO/KD implementations and literature credited in the linked reviews. Files changed: new isolated image-profile module/tests/README, implementation plan, this report, source/metadata/evidence kit and compact project records. Historical source modules and Phase I findings were not edited.

Main performed one combined source/control review after stabilization; no independent-person acceptance is claimed and A/B/C remain on hold. Skills influenced the work through tests-first implementation, targeted failure diagnosis, existing worktree reuse and evidence-before-completion checks. The next handoff is **bounded native profiling**, not another model experiment or permission to run the full programme. Human academic review remains required before submission.

Source custody: [archive](../../outputs/phase_ii/teaching_profile_20261017/teaching-profile-v1.tar.gz), [all-member verification receipt](../../outputs/phase_ii/teaching_profile_20261017/package-verification.json), [cohort](../../outputs/phase_ii/teaching_profile_20261017/cohort.json), [input-byte verification](../../outputs/phase_ii/teaching_profile_20261017/input-verification.json). The receipt—not this narrative—is the source of exact final archive size, count and SHA256.

---

## PHASE_II_TEACHING_POLICY_PROFILE_METHODS.md — Phase II teaching-policy profile — methods and provenance

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PROFILE_METHODS.md`

## Phase II teaching-policy profile — methods and provenance

17 October 2026 · One finite native release · Companion to the [findings](PHASE_II_TEACHING_POLICY_PROFILE_FINDINGS.md)

### Question and frozen scope

The scientific candidate is whether modeling interactions among teaching views improves learning beyond an additive policy with comparable information and budgets. This run asked a narrower engineering question: can the prepared teacher/image adapter, actual-optimizer forks, controllers, state isolation, work accounting and preservation execute correctly, and what resources does that finite path consume?

The user approved the prepared profile and supplied the fresh RTX 4090 SSH endpoint. Main performed one exact-host setup, one source/input transfer, one profile release and one terminal preservation. No scientific modification, tuning, repeated native attempt, recognition evaluation, long-run training or additional acquisition was included. The earlier [profile preparation](PHASE_II_TEACHING_POLICY_PROFILE_READINESS.md), [source specification](PHASE_II_TEACHING_POLICY_SPEC.md) and [review](PHASE_II_TEACHING_POLICY_REVIEW.md) retain their original scope and attribution.

### Data, teacher and student

The cohort was fixed from metadata before image inspection: SHA256 ordering of `profile-v1:image_id`, restricted to official training records, excluding endpoints of the retained exact/near-duplicate candidate metadata. It is not class-balanced and does not prove physical-subject independence.

| Role | Image IDs |
| --- | --- |
| Teaching, 12 | 6480, 4970, 4238, 401, 7059, 5718, 1602, 3555, 5755, 3719, 6550, 6845 |
| Probe, 12 | 4059, 2927, 2901, 3440, 6989, 7113, 6335, 4851, 3101, 5431, 5670, 7803 |
| Anchor | 6480 |

Teaching and probe identities/known groups are disjoint within this profile. Probe images were permitted training-population images previously available to teacher-head fitting; probe loss is not independent task generalization. No validation/test image payloads were staged or used. Flowers remains Phase II development/history, not a new untouched confirmation dataset.

The frozen teacher is generic DINOv2 ViT-B/14 with the retained training-fitted 102-class head. The encoder and head were not trained or refitted here. Teacher features use the archived extraction path and float64 head arithmetic. Each teaching image supplies one global target plus 16 candidate targets: 204 observations total, processed in 60 calls with at most four views per call. Teacher state was digested before/after and verified unchanged; the encoder was unloaded before student trajectories.

Both students use the archived Compact constructor and MobileNetV3-Small initializer. Fresh model and AdamW objects are created separately with seed 17 and matching initial-state digests. All encoder parameters are enabled for training, while the archived model keeps BatchNorm statistics frozen. The initial shared model-state digest was `d64b6399eb22c7141dac0c4c72fc40832d371578ef584e26374ec58575b5d6cf`.

#### Views and loss

Candidates are sixteen half-width, half-height windows with top-left coordinates on the Cartesian grid `{0,1/6,1/3,1/2}`. Pixels are EXIF-oriented RGB; bounds use floor on left/top and ceil on right/bottom. The same rectangle is bilinearly resized to student 224 and teacher 448. The separate global teacher input follows the archived 448 short-edge bicubic resize and center crop. Geometry is retained in `run1/geometry.json`.

The loss is ordinary final-probability-mixture distillation at temperature 4 and alpha 0.25, plus `0.25 × mean selected-view temperature-4 KL`, including the usual temperature-squared factor of 16 in that KL term. Four candidate crops per teaching photograph contribute to the latter term. Candidate logits reuse the existing detail projection/classifier; no new head, relative-transfer loss, coverage correction or fusion gate was added.

Recognition and probe scoring preserve Compact's whole-image overview plus nine detail tiles, attention, branch classifiers and equal probability mixture. Probe utility uses this ten-view recognition procedure. Candidate views add training work, not deployment views.

AdamW uses head learning rate 0.001, encoder learning rate 0.0001 and weight decay 0.0001. Computation is float32, with a constant learning rate and no scaler or scheduler. These are disclosed short-profile settings, not the final 200-epoch recipe. CUDA TF32 and cuDNN benchmarking are disabled, deterministic algorithms are enabled, and Torch CPU threads are set to two. No virtual-step learning-rate amplification was used.

### Controllers and observable interactions

Eight features per view are computed before current outcomes: crop x/y; teacher entropy; student entropy; teacher top-two margin; student probability for the teacher's top class; KL(teacher||student); and class agreement. Entropies are normalized by log(102); predictive features use temperature 1. Features are fixed across candidate sets within the episode. No selected-set attention or current probe outcome enters the additive features. The separate episode-state vector is empty in this implementation; learner dependence comes from the current student features.

For a selected set S of size k=4 and fixed feature vector x_i, the actual equal-width ridge designs are:

`Additive: [1, mean_i x_i, mean_i (x_i ⊙ x_i)]`

`Interaction: [1, mean_i x_i, mean_{i<j} (x_i ⊙ x_j)]`.

Both have 17 coefficients, an unpenalized intercept, ridge coefficient 1e-6 and the same augmented least-squares solver. The additive design remains additive in selected membership despite its nonlinear per-view terms. The pair model has symmetric product interactions. It is **not** the additive quadratic design with an extra pair block appended: equal width controls coefficient count but does not make the two function classes nested. This distinction must remain explicit in a future contribution test.

The Initiator's additive-equivalence observation is retained: a pair table `h_ij=u_i+u_j` contributes `(2/k) sum_i u_i` under mean-pair normalization. Nonzero pair coefficients alone therefore do not prove complementarity. The source checker tests complete pair tables for this equivalence; generated tests established that behavior before the native run. No learned-pair visualization is used as evidence here.

The direct fixed-cardinality contrast uses a common fixed set T of k−2 views and four distinct additional views:

`Δ = U(T∪{a,c}) + U(T∪{b,d}) − U(T∪{a,d}) − U(T∪{b,c})`.

Every additive contribution cancels. The nine-set menu contains these four sets, one distinct reference and four other distinct sets. It is constructed from the 1,820 possible four-of-sixteen combinations using seed 900+episode index. Candidates are canonical sorted IDs; score ties resolve lexicographically. The mean-pair normalization is `2/[k(k−1)]`.

Utility is `probe_NLL(after reference update) − probe_NLL(after candidate update)`. Every set uses one actual AdamW update with the copied current moments, not an SGD surrogate. One anchor's selected set changes while the remaining teaching batch and its assignments stay fixed. This defines conditional anchor credit; it is not a minibatch reward incorrectly assigned independently to every photograph.

### Episode order and complete state isolation

Each trajectory starts with three real warm-up steps, using declared random sets from seeds 800, 801 and 802. It then runs two episodes. Each measures all nine sets twice, using common-random repeat seeds 1000/1001 and 1002/1003 respectively.

Policy scores and choices are sealed before current temporary outcomes. Each committed choice is the appropriate trajectory controller's pre-outcome choice. Only after commit is the observed episode added to that trajectory's history and both diagnostic predictors refitted. Episode 0 consequently has zero prior fit episodes; episode 1 has one. No other student's observed utility is treated as this student's online feedback.

The state-fork contract preserves parameters, buffers, gradients, named parameter flags, module modes, optimizer state/defaults and relevant Python/NumPy/Torch CPU/CUDA/registered-generator random streams. Registered scheduler/scaler state is covered by the core, although both are absent in this profile. All four native state/RNG digest comparisons around temporary branches passed. Failure restoration was covered by retained generated tests, not a native failure injection in this run.

Separate offline fitting uses the same recorded episodes for both predictors. All menu rows from one complete snapshot are grouped together. Group identity derives from registered model/optimizer/flag/buffer/gradient snapshot content with learner identity removed, preventing two differently named identical learners from crossing the fit/assessment boundary. The split uses seed 43 and fraction 0.5. There are only two unique groups, one on each side; duplicated policy copies do not create independent evidence. This assessment is not a chronological forecasting test.

### Admission, timing and verification

The sealed native entry verifies Linux/CUDA, source inventory, input hashes, cohort, exact hostname/boot/GPU identity, original authority deadlines and the independent timeout parent. It refuses altered source, wrong/stale host, Mac fallback and a repeated output/release path. The approved source archive was not restaged after release.

Runtime: Python 3.11.16; torch 2.11.0+cu126; torchvision 0.26.0+cu126; NumPy 1.26.4; Pillow 12.2.0; SciPy 1.17.1; CUDA 12.6; driver 580.173.02. Runtime install/check and a generated CUDA operation passed. The source's 61 generated checks were already retained from preparation and were not rerun as a native scientific stage.

Exact target: instance 56353164, host 513356, machine 139183; hostname `199dc464d9f0`; boot `0a5d21f2-a5de-45bc-aa98-b0ad0390f148`; GPU `GPU-bbd3fbd0-97c2-f8a0-0290-d1dbb77acb1c`; RTX 4090 with 24,564 MiB reported memory; provider disk allocation 50 GB. The remote root was `/workspace/teaching_profile_56353164_20261017`.

| Event | 17 October 2026, UTC |
| --- | --- |
| Original provider start | 06:01:24.440 |
| Setup issued once | 06:07:13.622 |
| Setup complete | 06:10:53.984 |
| Sole profile release | 06:11:09.539 |
| Native complete | 06:11:31.473 |
| Supervisor clean exit / child reaped | 06:11:31.943 |
| Mac custody verification | approximately 06:17:24.947 |
| Successful single Stop response | 06:20:06.121 |
| Independent provider Exited/Stopped readback recorded | 06:22:43 |

Original research cutoff was 06:51:24.440 UTC; hard Stop was 07:01:24.440 UTC. These were Main's conservative operational ceilings, not a fabricated numerical human approval, and were never reset or extended. Setup and run had independent GNU timeout guards. Run process births and owned groups were checked; preservation verified their absence. No monitor or sleep inhibitor was needed for this completed short run.

CUDA synchronization brackets timings. The total native timer starts after imports/admission and includes input checks/preparation, teacher stage, student trajectories, offline diagnostic and output work. Each complete episode includes temporary forks, digest checks, probes, real commit and controller fitting. Output readback loads real tensors only on the remote host. The local audit uses retained JSON and hashes only.

Native artifacts include teacher logits/features, crop geometry, every menu utility/repeat/pre-score, two final student model/optimizer checkpoints and RNG records, memory/counter/timing summaries, source and all operator/setup/exit/custody receipts. Checkpoint model and optimizer equality were checked natively. The Mac independently reconstructed quartet contrasts and means from JSON, reconciled counters and identity/provenance, checked grouped-split separation and matched checkpoint bytes to native readback hashes.

### Immutable inputs and custody

| Artifact | SHA256 |
| --- | --- |
| Source archive, 142,971 bytes | `0f77b67b6c6cf996f9b9e7dc43fe852fcd4644944947f20bbee243686babf96d` |
| Source inventory | `fc39e48f7aef24374fc4096325025b9bacc4936266d546faf8a3de850457c2f3` |
| Cohort | `ad5a756327f6485eeffcae2692c466700024551cfad159da0ea8cae29cc3ab5d` |
| Input-transfer archive, 333,745,438 bytes | `f2335db18ee50bc8ac4bf0e3c33fd2cbe215796f068d3f6c9a1464d74b8dacd0` |
| MobileNet initializer | `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f` |
| DINO encoder weights | `0b8b82f85de91b424aded121c7e1dcc2b7bc6d0adeea651bf73a13307fad8c73` |
| Retained teacher head | `c979e1ee70ff87a0a2670ce05d5e1a19e41758c3a144adc84818f3fe4e4411ec` |
| Result archive, 25,890,700 bytes | `80683c62b8df19506b8dd968a1b04a049e05b45226a52fecd758687be35da581` |
| Result inventory | `ad5e8e44ba86b1de29307345c62ec5bef1c04eea81f8f4775f788f8d13dfb357` |

The source inventory has 73 payloads / 528,592 bytes. The input transfer has 42 already-retained files / 358,527,869 raw bytes, including only the 24 training photographs and required existing model/source/license assets. There was no new image/model acquisition. Runtime installation is distinct from acquisition of new experimental data.

Final native custody has 113 payloads / 28,729,793 bytes, with 114 archive members including inventory. The Mac verified every destination file count, size and SHA256 before the pre-Stop notification. Duplicate public inputs and disposable runtime were excluded from result custody. Teacher features and checkpoints remain stored bytes locally; no real model/image/tensor/feature execution occurred on the Mac.

The original native archive is immutable. The local closeout supplement adds reports, verification and Stop evidence without repacking or changing native outcomes. [Byte receipt](../../outputs/preservation/teaching_profile_56353164_20261017/byte-custody.json), [JSON audit](../../outputs/preservation/teaching_profile_56353164_20261017/json-audit.json), [Stop response](../../outputs/preservation/teaching_profile_56353164_20261017/stop-response.json) and [independent readback](../../outputs/preservation/teaching_profile_56353164_20261017/provider-stop-readback.json) identify their distinct checks. The failed Mac read-only API attempt and successful in-instance Stop are described in the [access note](../../outputs/preservation/teaching_profile_56353164_20261017/stop-access-note.json); only one Stop mutation was issued.

### Source map, limitations and review

Preserved scientific source is under `outputs/preservation/teaching_profile_56353164_20261017/retained/package/code/`:

- `experiments/teaching_policy/core.py`: canonical sets, menus, contrast, additive-equivalence checker, ridge designs and grouped assessment.
- `experiments/teaching_policy/episode.py`: actual optimizer update, state fork, delayed observation/commit and accounting.
- `experiments/teaching_profile/views.py`, `teacher.py`, `adapter.py`: matching geometry, frozen teacher, fixed features and counted losses/probes.
- `experiments/teaching_profile/runner.py`: separate trajectories, feedback timing and content-grouped offline diagnostic.
- `experiments/teaching_profile/contracts.py`, `native.py`, `launch.py`: data/host/source/deadline admission, finite execution, receipts and timeout.

Exact-host operators are retained under `outputs/phase_ii/profile_56353164_20261017`; they handle setup, allowlisted byte transfer, single issuance, preservation, Mac byte/JSON verification and Stop, not changes to the learned method. The complete native [inventory](../../outputs/preservation/teaching_profile_56353164_20261017/retained/RESULTS_INVENTORY.json) is the authoritative source map.

Assumptions and limits: the existing asset and label provenance is inherited, not independently re-established; known duplicate exclusions do not prove physical-subject separation or pretraining absence; fixed early snapshots do not characterize mature training; there is no native failure injection, new task, long-run cost matching or recognition measurement. Small nonzero contrasts and architecture alone do not establish meaningful interaction, complementarity or novelty. Findings preserve the unfavorable offline result and the identical online choices.

Rubric impact is implementation depth, methodological control, reproducibility and critical discussion. Attribution is preserved through the source review, including the Initiator's fixed-size contrast/additive-equivalence correction and the original Compact/DINOv2/distillation work. Files changed are execution operators/receipts, the two reports and compact project records; no frozen scientific source or Phase I result was changed. Main's combined evidence/claim self-review is not independent-person acceptance. The reporting and verification workflows were used to keep every result tied to retained evidence and distinguish implementation success from scientific benefit. Human academic review and the next study's source/protocol decision remain separate handoffs; A/B/C stay on hold.

---

## PHASE_II_TEACHING_POLICY_PROFILE_FINDINGS.md — Phase II teaching-policy profile — findings

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PROFILE_FINDINGS.md`

## Phase II teaching-policy profile — findings

17 October 2026 · Instance 56353164 · Engineering profile, not a recognition experiment

### Outcome

The complete prepared profile ran successfully on one RTX 4090 with a 50 GB disk allocation. It exercised real training-image preparation, frozen-teacher extraction, two separate full-backbone Compact learners, actual-AdamW temporary updates, probe scoring, controller fitting, state restoration and checkpoint readback. The scientific source was not changed during execution and there was no native retry.

The native timed region took **18.6723 seconds**. Peak student CUDA memory was **2.663 GiB allocated / 3.143 GiB reserved**. This answers the immediate hardware question: **the supplied 4090 and 50 GB allocation were sufficient for this exact finite profile**. It does not establish a hardware minimum, a 200-epoch completion time or full-study readiness.

There is **no measured recognition improvement** from this milestone. Both policies chose the same online sets. In the tiny grouped offline check, the interaction predictor was worse than the additive predictor. Observed interaction contrasts were below one millionth of a probe-NLL unit; their scientific materiality is not established.

All unique outputs were copied to the Mac and verified before Stop. The provider independently showed **Current Status: Exited; Intended Status: Stopped** for instance 56353164 at the closeout readback recorded at 06:22:43 UTC. It was not deleted or restarted. No GPU is being kept on for report writing.

### What actually ran

The sealed profile used 24 official Flowers training photographs: 12 teaching and 12 probe images, with one fixed anchor. No validation or test images were accessed by this profile. Flowers already serves as development/history for Phase II; this is not a claim that its test split has never been evaluated by the project.

There were two fresh, separately instantiated student/optimizer trajectories, both initialized with seed 17. Each received three real warm-up updates, followed by two feedback-and-commit episodes. Each episode tested nine sets of four teaching views twice from the same learner snapshot. Both controllers scored the same menu before that episode's utilities were revealed. Each online fit used only that trajectory's earlier observations.

The frozen DINOv2 teacher was observed once and then unloaded before student profiling. Selected crops add a training loss; Compact's ten-view recognition path remains unchanged. The [methods report](PHASE_II_TEACHING_POLICY_PROFILE_METHODS.md) gives the complete recipe, mathematical controls and provenance.

#### Measured work

These are actual counters, reconciled against the finite contract—not projected workload.

| Operation | Shared teacher stage | Additive trajectory | Interaction trajectory | Separate offline check |
| --- | ---: | ---: | ---: | ---: |
| Teacher-view observations | 204 | 0 | 0 | 0 |
| Teacher forward calls | 60 | 0 | 0 | 0 |
| Temporary updates completed | 0 | 36 | 36 | 0 |
| Probe evaluations completed | 0 | 36 | 36 | 0 |
| Probe photograph observations | 0 | 432 | 432 | 0 |
| Real updates completed | 0 | 5 | 5 | 0 |
| Student candidate-view observations | 0 | 2,000 | 2,000 | 0 |
| Recognition-view observations | 0 | 9,240 | 9,240 | 0 |
| Policy set scores | 0 | 36 | 36 | 36 |
| Pair evaluations | 0 | 270 | 270 | 216 |
| Regression rows processed | 0 | 54 | 54 | 36 |
| Controller fits | 0 | 4 | 4 | 2 |
| Menu combinations enumerated | 0 | 3,640 | 3,640 | 0 |
| Failures | 0 | 0 | 0 | 0 |

Each trajectory's candidate count includes 32 feature-extraction views. Both predictors were scored and fitted within each trajectory for diagnostics, explaining why even the additive trajectory includes pair evaluations. This is not a clean production-cost comparison between one additive controller and one interaction controller. The offline check used retained records and performed no additional student or teacher inference.

All four live-state and random-state restoration checks passed. Both initial model-state digests matched. Both final model/optimizer checkpoints passed native tensor readback; their saved bytes matched those receipts after transfer. The teacher-state digest was unchanged. Native and supervisor exits were clean, and owned process groups were absent before preservation.

### Timing, memory and storage

| Timed component | Seconds |
| --- | ---: |
| Complete native timed region | 18.6723 |
| Teacher/input-preparation stage | 5.0848 |
| Trajectory orchestration, including offline diagnostics | 13.2294 |
| Additive trajectory | 6.5562 |
| Interaction trajectory | 6.5036 |
| Additive model construction/warm-up region | 0.4053 |
| Interaction model construction/warm-up region | 0.3334 |

The teacher-stage timer includes input verification and image preparation; it is not pure encoder latency. Trajectory timers include their warm-up and episodes. The complete timer includes additional output work; these rows must not be summed as disjoint costs. Runtime installation, asset upload, imports/admission before the timer, backup and provider closeout are outside the 18.6723-second region. Native process start-to-exit was approximately 21.62 seconds. Setup took approximately 220.33 seconds while input upload overlapped it.

| Memory observation | Allocated bytes | Reserved bytes |
| --- | ---: | ---: |
| Teacher CUDA peak | 532,987,904 | 637,534,208 |
| Additive student CUDA peak | 2,859,225,088 | 3,374,317,568 |
| Interaction student CUDA peak | 2,859,225,088 | 3,374,317,568 |

Whole-worker peak resident memory was 2,268,200 KiB, approximately 2.163 GiB. CUDA values describe PyTorch's allocator, not total GPU memory used by every process. The teacher and student stages were sequential; temporary branching includes live, saved and branch student states, not one model alone.

The remote working tree measured 7,163,268,251 logical bytes after completion. That includes its staged inputs, runtime and outputs, but is not an inventory of every container/global cache. The provider later reported 6.9/50.0 GB disk use. Host filesystem capacity and host RAM totals are shared-host observations, not allocation guarantees. Fifty GB was sufficient here; larger datasets, feature caches, more checkpoints or long training require a separate storage budget.

This was one short run, not a repeated hardware benchmark. Small trajectory-time differences do not establish that the interaction policy is faster. No full-program runtime is extrapolated from these two early episodes.

### All online outcomes

Utility is **reference-set probe NLL minus candidate-set probe NLL**, after the corresponding temporary update. Positive values mean a lower probe loss than the reference; they are not accuracy points. The fixed-size contrast is the signed sum of four measured utilities, not a learned pair score.

| Episode | Earlier episodes available | Complete seconds | Controller-fit seconds | Contrast, repeat 1 = repeat 2 | Committed utility |
| --- | ---: | ---: | ---: | ---: | ---: |
| additive-e0 | 0 | 3.045225 | 0.000752 | -4.76837158203125e-7 | -8.20159912109375e-5 |
| additive-e1 | 1 | 3.102954 | 0.001012 | -9.5367431640625e-7 | 2.9087066650390625e-5 |
| interaction-e0 | 0 | 3.065191 | 0.000675 | -4.76837158203125e-7 | -8.20159912109375e-5 |
| interaction-e1 | 1 | 3.102043 | 0.000894 | -9.5367431640625e-7 | 2.9087066650390625e-5 |

Both predictors chose `{v00,v02,v04,v09}` at episode 0 and `{v04,v09,v11,v15}` at episode 1, on both trajectories. Episode 0 is a shared zero-score cold start with the declared deterministic tie rule, not evidence of learned policy agreement. Episode 1 has only one prior episode of feedback.

The first snapshot's nine-set utilities ranged from -0.0001468658447265625 to 0; the second snapshot's ranged from -0.0000553131103515625 to +0.000029087066650390625. All alternatives, not just the chosen ones, are retained in the four episode JSON files. The first committed choice was worse than the reference on this probe measure; the second was better. Neither is an independent recognition result.

Both repeats were identical, giving zero contrast repeat spread. This is a deterministic common-random reproducibility observation, **not a sampling-noise estimate or evidence of a material interaction**. Float32 numerical effects, optimizer behavior and other coupled computation remain possible explanations for such small nonzero contrasts. No virtual learning rate was amplified to make them larger.

### Grouped offline diagnostic, including the unfavorable result

The four named episodes contained only **two distinct snapshot-content groups**. Identical snapshots from differently named learners stayed together. One complete group was used for fitting and one for assessment; the two assessment episode rows therefore are not two independent replications.

| Predictor | Utility MSE | Mean selected utility | Mean regret |
| --- | ---: | ---: | ---: |
| Additive | 1.7192887628392762e-10 | 0 | 0 |
| Interaction | 7.3459310829641495e-9 | -2.288818359375e-5 | 2.288818359375e-5 |

Regret is the best measured utility in the episode menu minus the utility selected by the predictor. Lower is better. This tiny check favored the additive model on both regression error and selection. It demonstrates that the pipeline can report an unfavorable interaction result; it does not establish general superiority of the additive model or reject every interaction-aware method. The grouped split is not chronological prospective validation and all probe data remain training feedback.

### Problems, limits and next boundary

No native training, state-restoration, checkpoint-readback or transfer failure occurred. The pinned DINO path reported expected xFormers-disabled/unavailable warnings; it still completed correctly.

During closeout, a read-only provider request from the Mac returned HTTP 401 before any Stop request was sent. A fresh exact-instance request from inside the instance succeeded, followed by one successful Stop. An independent authenticated provider-console readback confirmed Exited/Stopped. The access-context difference is recorded; its underlying authorization mechanism was not diagnosed or guessed. No credential was printed or saved, and no uncertain Stop was blindly repeated.

The substantive limits are more important:

- Only one anchor, 24 training images, one initialization and two feedback episodes per learner were exercised. There is no learning curve, recognition accuracy, held-out task result or statistical claim.
- The probe photographs were in the teacher-head training population. Their utility is training feedback, not independent generalization.
- Successful native branches were restored and audited. Native failure injection was not part of this run; failure rollback remains supported by the previously retained generated tests, not a newly observed CUDA failure.
- Equal-width regressors do not implement a fully general learned set policy. The interaction design replaces the additive model's per-view quadratic block with pair products; it is not a nested “same additive model plus extra pairs” comparison.
- The 200-epoch augmentation/schedule, feedback cadence, stronger ordinary/view-matched controls and matched-total-cost study remain unfrozen or unimplemented. No such study was launched.

The next useful milestone is a **source/protocol specification for the actual training study**, informed by these complete-path costs. It must define materiality/noise criteria, genuinely comparable additive/interaction function classes and budgets, competent ordinary/view-matched controls, and a total-cost comparison that permits useful additional ordinary training. This is a planning boundary, not automatic permission for another rental, dataset acquisition or long run.

The three research gates remain separate: meaningful non-additive outcomes; better selected lessons than an additive control; better recognition at declared cost. **This profile passes the engineering gate only.**

### Evidence, preservation and review

Primary evidence: [native summary](../../outputs/preservation/teaching_profile_56353164_20261017/retained/run1/summary.json), [JSON audit](../../outputs/preservation/teaching_profile_56353164_20261017/json-audit.json), [byte-custody receipt](../../outputs/preservation/teaching_profile_56353164_20261017/byte-custody.json), [independent Stop readback](../../outputs/preservation/teaching_profile_56353164_20261017/provider-stop-readback.json). Full native archive: 113 payloads / 28,729,793 bytes; 114 archive members including inventory; compressed size 25,890,700 bytes. SHA256: `80683c62b8df19506b8dd968a1b04a049e05b45226a52fecd758687be35da581`.

Destination: `outputs/preservation/teaching_profile_56353164_20261017` in the project. Every destination payload size/hash and count was checked. Mac work was JSON, source and byte storage only; checkpoints were not executed locally. A separate inventoried closeout supplement preserves these reports, Stop evidence and compact records without changing the sealed native archive.

Affected rubric areas: implementation depth, controlled methodology, reproducibility, critical discussion and honest limitations. Attribution remains with the Initiator's contrast/additive-equivalence correction and the Compact, DINOv2 and distillation sources credited in the [Phase II review](PHASE_II_TEACHING_POLICY_REVIEW.md). This is no novelty, authorship, grade or institutional-approval claim.

Files changed: exact-host operators and receipts, this report, the companion methods report, execution checkpoint and compact source/status/decision/next/contribution/weekly/registry/rubric records. Sealed scientific code, Phase I reports and tomato demo were not changed. Main performed the evidence and claim self-review; no independent-person acceptance is claimed, and A/B/C remain on hold. Next handoff: human review of these findings before choosing the subsequent study scope.

---

## PHASE_II_TEACHING_POLICY_PILOT_READINESS.md — Phase II teaching-policy pilot — implementation and readiness

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PILOT_READINESS.md`

## Phase II teaching-policy pilot — implementation and readiness

17 October 2026 · Main Supervisor · Source and generated-data verification only

### 1. Decision

The complete pilot runner is implemented, packaged and verified on generated CPU fixtures. It is ready for fresh, bounded native-host admission. No GPU was started, rented or contacted during this milestone. No real image was decoded, and no retained model, checkpoint or feature tensor was executed on the Mac. The package contains no test photographs.

This supersedes the **runner-not-yet-implemented** status in the historical prospective [pilot protocol](PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md); its scientific choices and bytes remain unchanged. Execution authority is still required. The authority template is deliberately unapproved and has no instance or deadlines.

There is still **no Phase II recognition result or demonstrated useful interaction**. This milestone establishes an executable comparison with generated acceptance evidence, not a successful learning method. Phase I findings, the original profile and v1/v2 source remain preserved.

### 2. What was built

The new `experiments/teaching_pilot` namespace connects the verified teaching-policy core and image adapter to a complete training, analysis and preservation path. The historical implementations are imported unchanged; 68 historical code members match the sealed v2 package byte for byte.

| Component | Implemented behavior |
| --- | --- |
| Inputs | Strict train/validation admission and hashes; explicit retained `val` to `validation` spelling conversion; test rejection; conservative transitive duplicate-group exclusion for probes |
| Views and targets | Fixed 16-position/scale crop pool, keyed horizontal flips, corresponding teacher/student geometry, train-only teacher cache, identity and native readback |
| Student | Fresh original Compact, full-backbone AdamW, frozen BatchNorm statistics, unchanged ten-view recognition and declared KD objective |
| Policies | Random, additive, nested interaction and cubic-additive; independent trajectories and pre-outcome information |
| Feedback | One-anchor credit with other teaching inputs fixed; actual optimizer-state temporary steps; common/same-random repeats; restoration on success and failure |
| Controller | Scores retained before outcomes; commitment before fitting; own completed history; chronological whole-snapshot groups; fit-only scaling, ridge selection/refitting and rank diagnostics |
| Assessment | Direct float64 per-photo contrasts, materiality/leave-one-out checks, prospective shadow choices, all-seed/class recognition, harms and conditional paired bootstrap |
| Cost | Separate physical, required-method, shared-teacher and diagnostic work; endpoints sealed before random continuation; actual last-below-budget checkpoints |
| Retention | Last, endpoint, cost-budget and failed states; tensor/optimizer/RNG readback, JSON audit and terminal-only inventory/archive |
| Native boundary | Linux/CUDA and pinned runtime/input/source checks, exact host/boot/GPU binding, independent timeout, exclusive output directory, no installation/download/retry/provider action |

The question remains whether interaction-aware selection helps beyond additive, extra-flexibility cubic-additive and random teaching under the declared budgets. A pairwise architecture or lower regression error alone is not success.

### 3. Frozen run scope

| Item | Prepared native configuration |
| --- | --- |
| Arms and seeds | R=random, A=additive, I=nested, C=cubic; seeds 17, 29, 43; 12 separate trajectories |
| Images | 1,020 official train; 1,020 official validation; 6,149 test images excluded |
| Matched-update training | 60 epochs, batch 12, 85 updates/epoch, 5,100 updates/trajectory; 61,200 across the queue |
| Teacher observations | 1,020 × 17 whole/candidate views × 2 flip states = 34,680, computed once and reused |
| Feedback | 233 episodes/trajectory; 2,796 across the queue |
| Temporary updates | 4,194 ordinary + 27 same-seed diagnostic = 4,221/trajectory; 50,652 across the queue |
| Probe work | 24 train photographs/temporary step; 1,215,648 probe-photograph evaluations including same-seed repeats |
| Recognition readout | Epochs 0, 5, …, 60; primary checkpoint is epoch 60, never best-validation selection |
| Cost continuation | Existing random student continues at final LR to each same-seed A/I/C budget; at most 200 total random epochs |

These are planned counts, not measured runtime or evidence that a rental window will suffice. Candidate feature inference, fitting, preparation, storage and extra random continuation also cost work. The earlier finite profile cannot supply a reliable end-to-end duration for this queue.

All arms receive the same declared full-backbone recipe, augmentation access, inference path and learning population. This is not a long-trained candidate versus a short-trained Phase I baseline. A/I/C are update-matched, not exact-cost-matched. The total-cost control is useful additional **random-view** training, not an equal-cost I-versus-A/C comparison.

### 4. Verification performed

| Evidence | Observed outcome |
| --- | --- |
| Working-source suite | 125 passed; zero failure/error/skip; 26.73 seconds |
| Fresh unpacked sealed kit | The same 125 passed; zero failure/error/skip; 26.22 seconds |
| New versus retained tests | 34 new pilot checks + 91 historical checks; not 250 distinct checks |
| Generated full orchestration | 12 tiny trajectories; 120 feedback episodes; 288 matched real optimizer updates; 2,484 temporary updates |
| Generated feedback readback | All 120 episode JSON audits passed |
| Generated cost crossing | Three random continuations completed; nine A/I/C budget states retained and verified |
| Generated scientific decision | `all_hurdles_passed=false`; no favorable outcome manufactured |
| Conservation | 68 historical code members, nine protected historical artifacts, protocol and v2 specification unchanged |
| Input admission | 1,020 train + 1,020 validation; zero test; bytes/hashes only |

The integration uses artificial arrays and tiny randomly initialized networks through the actual optimizer/runner path. Its shortened configuration has eight training examples, six epochs, batch two, two probes and 50 bootstrap draws. Its cost clock is injected for deterministic tests. These outputs are **not** Flowers accuracy, Compact throughput, hardware memory measurements or evidence of useful teaching. The native entry rejects this shortened configuration.

The 288 count covers matched endpoints; continuation adds useful generated training. The nine budget readbacks retain actual completed step-30 states in this fixture, not interpolated predictions. Full fixture evidence, including unfavorable assessment and earlier development output, remains available. No failed seed was replaced.

Evidence: [working tests](../../outputs/phase_ii/teaching_pilot_20261017/tests-final.xml), [portable tests](../../outputs/phase_ii/teaching_pilot_20261017/package-tests.xml), [generated readback](../../outputs/phase_ii/teaching_pilot_20261017/generated-final-verification.json), [generated assessment](../../outputs/phase_ii/teaching_pilot_20261017/generated-final/assessment.json), [final verification](../../outputs/phase_ii/teaching_pilot_20261017/final-verification.json).

### 5. Problems caught before sealing

Test-first implementation and focused review exposed accounting/admission errors, not scientific findings:

1. Random-arm feedback preparation was initially inseparable from required standalone work. Required preparation is now timed separately; duplicate feedback preparation remains real physical diagnostic overhead, without inflating hypothetical random-method cost.
2. Initial trajectory construction and between-stage orchestration were omitted from the first accounting pass. Initialization and between-segment gaps are now charged. Setup/platform/input admission remain separately reported, not hidden as free rental time.
3. The retained manifest spells validation `val`. The first preparation attempt rejected that spelling before creating a package. The explicit tested alias does not move images between populations, remap labels or admit test data.
4. Assessment initially emphasized I's cost contrast. It now reports A/I/C versus random at each own budget, while applying the candidate hurdle to I as declared.

Final source passed both complete suites after these repairs. Earlier generated evidence is retained, not substituted for the final receipt. No historical scientific implementation was overwritten.

### 6. Conventions fixed before outcomes

The [runbook](PHASE_II_TEACHING_POLICY_PILOT_RUNBOOK.md) and packaged README disclose stable SHA256-derived keys, integer crop boxes without replacement, retained teacher 448 aspect-preserving resize/center crop per view, student 224 bilinear views, probe chunks of 12, transitive known-candidate groups, chronological floor-based 80/20 splitting with at least one group each side, and deterministic ties.

Features never depend on the selected set being scored. The nested model embeds the additive predictor but is a restricted set-summary extension, not an unrestricted pairwise network. Every ridge-grid fit and final refit retains rank diagnostics. Current outcomes cannot enter current choices.

The numerical floor is global across same-seed checks. Leave-one-out removes the probe's contrast contribution while retaining the original episode threshold. Stage qualification is pooled across scheduled trajectories and also reported by arm/seed. These are prospective disclosed conventions, not outcome-selected explanations.

Native checkpoints retain model/optimizer/RNG tensors and receive readback. Episode/fit files retain policy history; checkpoint metadata pins completed IDs, sampler and costs. There is no automatic resume implementation or authorization. A checkpoint alone does not restore a controller without its accompanying history.

### 7. Sealed inventory

Destination: this project's `outputs/phase_ii/teaching_pilot_20261017`. Archives were checked member by member when built; archive hashes and source/generated inventories were checked again at final verification.

| Artifact | Payloads | Payload bytes | Archive bytes |
| --- | ---: | ---: | ---: |
| Source kit v1 | 98 | 1,965,328 | 547,511 |
| Retained train/validation inputs v1 | 2,058 | 443,878,566 | 418,003,298 |
| Final generated evidence | 385 | 18,692,157 | Inventoried directory |

Archives have one extra inventory member: 99 source and 2,059 input members. Inputs comprise 2,040 images and 18 retained asset/source/license/head payloads. This is private local custody, not public image redistribution or a new license claim. No environment or duplicate historical result archive is bundled.

Source archive SHA256: `d2bb33fbd46e548e04731ab710d7cb79ab6c655b8b6dadac97d06c09d9daa4e1`.

Input archive SHA256: `d964a762a6b70975eac41ad3dabea64b1b3a14107317ad469968bc52dcee6672`.

Source inventory SHA256: `bc7a0b3ea89b0eccd6860e8045ffa66f8e6205ee50e1dca12046279fabdb0469`.

Input inventory SHA256: `d9e8d25f3d23808c341a67314647f4ef5bd6278fae8cfa68481551c6bf951337`.

The local closeout supplement preserves final generated evidence, source archive, reports, record snapshots and verification controls. It references rather than duplicates the 418 MB input archive. Exact counts/digest are recorded in the adjacent `closeout-verification.json` receipt.

### 8. Remaining limits and next handoff

Next is **fresh bounded native admission of this integrated pilot**, not another tiny diagnostic campaign or main-runner implementation. Bind exact instance, original provider start, research/Stop deadlines, scope including cost continuation, package/input identities and preservation destination before one launch. No numeric spending approval or fresh host is inferred from source-only “go ahead.”

Actual native runtime/CUDA behavior, full-model state isolation, teacher arithmetic/cache provenance, memory and sustained full-path cost still need verification. Generated tests do not establish them. The independent timeout limits research execution; provider Stop and spending supervision remain Main responsibilities. The monetary template field is not a billing meter or autonomous spending guarantee.

Admission requires at least 8,820,000,000 free bytes after staging/runtime, based on conservative three-million-parameter checkpoint retention plus evidence/headroom. Raw teacher logits are 14,149,440 bytes; metadata, checkpoints, predictions and logs are additional. These are allowances, not measured storage peaks or a guarantee for an arbitrary disk.

At failure or a resource cap, preserve partial work without retry, extension or a total-cost success claim. Verify all unique bytes off-instance, notify exact instance/inventory/destination/readback, then Stop once and independently verify Stopped. Never Delete or automatically restart. Reporting afterward is local JSON work.

Flowers is development/history, including the exposed Phase I test. This pilot's test exclusion does not make historical test outcomes unseen. Known duplicate groups are conservative candidates, not complete subject identities. Teacher pretraining/head-selection exposure, conditional seed uncertainty, unequal expressive capacity, diagnostic overhead and absent new-task confirmation remain limitations.

### 9. Accountability and self-review

Main owns implementation, combined self-review, verification and handoff. A/B/C stay hold; no replacement agent or independent-person acceptance is claimed. The Initiator's fixed-size contrast/additive-equivalence correction, prior [review](PHASE_II_TEACHING_POLICY_REVIEW.md), [v2 specification](PHASE_II_TEACHING_POLICY_V2_SPEC.md) and unchanged Compact/DINO provenance remain credited. No new novelty claim is made.

Affected rubric: controlled methodology, implementation depth, reproducibility, critical interpretation and reporting—not a grade or institutional approval. Files added: pilot namespace/tests in the existing isolated worktree; sealed source/inputs and generated receipts; readiness/runbook/checkpoint. Compact records and implementation plan were updated without removing history. Protected source/reports are unchanged.

Self-review covers split isolation, selection-before-feedback, whole-snapshot grouping, optimizer restoration, fixed endpoints, retained harms, all cost contrasts, failed-work preservation and honest authority. Next owner: Main for bounded host admission. Human scientific/submission review remains necessary.

---

## PHASE_II_TEACHING_POLICY_PILOT_RUNBOOK.md — Phase II teaching-policy pilot — bounded execution handoff

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PILOT_RUNBOOK.md`

## Phase II teaching-policy pilot — bounded execution handoff

17 October 2026 · Prepared source v1 · No current native execution authority

### Scope

Use the unchanged [protocol](PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md), [readiness and inventories](PHASE_II_TEACHING_POLICY_PILOT_READINESS.md), and sealed configuration. The protocol's old “not yet implemented” wording is historical; scientific settings remain frozen. The source now exists. No extra arm/loss/dataset, replacement seed, test access or automatic longer study follows.

R/A/I/C mean random/additive/nested/cubic, not Phase I arms. Twelve fresh students use seeds 17/29/43 and 60 epochs. Teacher targets are train-only. Validation readouts are development measurements, not targets or independent final tests.

### 1. Admission

Bind fresh exact-host and bounded resource authority including random cost continuation. The template is intentionally non-executable: approval/continuation false, identity/clocks unset. Never recycle old instance authority, clocks or SSH addresses.

Record instance ID, hostname, boot ID, GPU UUID, original provider start, research deadline and hard Stop deadline. Leave at least five minutes between research and Stop, and more where custody requires it; the minimum does not guarantee transfer completion. Record the actual resource ceiling without inventing numeric human approval. The clock never resets after setup or failure.

Source inventory identity: `bc7a0b3ea89b0eccd6860e8045ffa66f8e6205ee50e1dca12046279fabdb0469`. Input inventory identity: `d9e8d25f3d23808c341a67314647f4ef5bd6278fae8cfa68481551c6bf951337`. These differ from compressed archive identities.

Verify every source/input member on the admitted host. Pins: Python 3.11, Torch 2.11.0, torchvision 0.26.0, NumPy 1.26.4, Pillow 12.2.0. Check CUDA identity and free storage after staging/environment. The entry installs/downloads nothing. Any required setup remains inside the fresh window; do not reopen old hosts or acquire another model.

Use only the sealed 2,040-image population and retained assets. Test files are absent. All real image/model/tensor work remains remote; Mac work is bytes, JSON, code and generated fixtures only.

### 2. Sole integrated launch

Entry: `python -B -m experiments.teaching_pilot.launch` from the unpacked `code` directory. Required arguments: `--package`, `--inputs`, `--authority`, `--out`, bound to verified remote paths. Use a new exclusive output directory. Do not invoke the worker directly or duplicate a launch after an uncertain response.

The launcher checks authority, seals its receipt, starts an independent GNU timeout session with INT then KILL after ten seconds, records process birth and reaps the worker. The worker requires that guard. It rejects altered scientific configuration, wrong inputs/source/runtime, macOS and non-CUDA execution.

Fixed sequence:

1. Admit source/runtime/inputs/population and retain identity/resource receipts.
2. Produce 34,680 teacher observations with chunking, raw-input identities, head arithmetic and cache readback. Unload teacher before students.
3. Run 12 fresh independent trajectories; preserve initialization, selections, actual temporary outcomes, precision repeats, fits, progress, curves and checkpoints.
4. Seal every epoch-60 endpoint and cost record before continuation.
5. Continue existing random students to A/I/C own budgets, bounded by 200 total epochs and original cutoff. Preserve actual last-below states/residuals.
6. Audit feedback/metrics and save assessment/terminal receipts. Preserve partial failures; no hidden retry.

Routine native admission belongs inside this run, not a new research arm. Do not repeat completed teacher/training work or old experiments to fill idle time.

### 3. Progress and resource protection

Inspect new progress, current trajectory, completed outputs and worker/supervisor state before actions. Verify boot/process births before process actions. Estimate remaining work from sustained complete-path teacher, training, temporary/probe and fitting throughput, not one early batch or old profile timing.

Record actual CUDA peaks/free storage. The program includes 61,200 matched real updates and 50,652 temporary updates before extra cost-control work. A timeout does not make a partial queue complete. If custody/time/cost is at risk, begin terminal preservation rather than extend.

The monetary template field is not a billing enforcer. Main supervises spending and exact Stop; the OS timeout bounds worker research only. All physical diagnostics and failed work still consume resources even if excluded from hypothetical standalone method cost.

### 4. Acceptance

Require 12 complete trajectories, fixed endpoints/curves, native tensor/optimizer/RNG readbacks, train-only targets, all episode audits and all-seed/class/contrast reporting. Preserve unfavorable results. Require reaped clean exit and fresh owned-group absence before complete terminal archiving.

Keep four decisions separate:

- Measurement: direct contrasts, repeat tables, global floor, each-stage materiality, anchor coverage and leave-one-probe-out dominance.
- Selection: prospective common-record shadows, I versus A/C, whole-snapshot history and no current-outcome access.
- Recognition: fixed epoch-60 I versus R/A/C, every seed/class, harms and frozen conditional bootstrap.
- Cost: I versus random at I's budget, plus all A/I/C-versus-random results. A cap/unmatched budget is incomplete, not success.

Better regression is not better recognition; non-additivity is not semantic complementarity. Flowers is development, not new-task confirmation or originality. All arms deploy identical Compact; extra training cost is not an inference-efficiency gain.

### 5. Custody and Stop

Terminal entry: `python -B -m experiments.teaching_pilot.preserve`, arguments `--run` and `--archive`. Run once after fresh process inspection. It supports honest complete/failed closeout, rejects active owned work and performs no provider action.

Retain unique targets/geometry, policy history, checkpoints/optimizer/RNG, predictions, timings, logs, source/authority/provenance and failure receipts. Source/input archives already exist locally; do not duplicate public inputs or environments as results. Verify downloaded archive count/size/SHA and every inventoried destination member. Local checkpoint bytes remain storage only.

Before Stop, notify exact instance ID, payload inventory, destination and verification. Stop that instance once; independently verify provider Stopped/Exited. Never Delete/restart. Uncertain Stop means inspect, not repeat. Stopped provider disks are not guaranteed permanent storage.

Finish price-free findings/methods/classes locally after shutdown, including negative/partial results and costs. Release only positively identified owned local inhibitors. No follow-up may extend the original window.

### Provenance and handoff

Main prepared this from the frozen protocol and source verified by 125 generated tests in working and unpacked form. Main self-review only; A/B/C hold. No native result, provider action or spending approval is asserted. Exact-package native behavior and resources remain unmeasured.

Rubric: controls, implementation depth, reproducibility and critical interpretation. Files added: this handoff and linked readiness; source/evidence paths are in that report. Next owner: Main for fresh bounded admission. No new routine approval loop is needed for completed source work.

---

## PHASE_II_TEACHING_POLICY_PILOT_METHODS.md — Teaching-policy pilot — methods and verification

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PILOT_METHODS.md`

## Teaching-policy pilot — methods and verification

2026-10-20 09:22:50 UTC: final frozen protocol, reductions and custody are complete; historical progress below is retained.

The frozen R/A/N/C × 17/29/43 design completed 60 epochs and 5100 real updates per fixed run (61,200 total), with batch 12, 233 feedback episodes and 13 curve epochs per trajectory. Retained four seed-17 runs were restored and challenged sequentially on CUDA; eight seed-29/43 trajectories were fresh. Matched initialization, 148 parameter/gradient tensors, 296 optimizer moments, full learner/optimizer/RNG receipts, endpoint and budget-checkpoint sizes/SHA, saved episode bindings and cost arithmetic were checked. There were 2796 feedback episodes and 156 curve prediction sets. No new teacher forward or test-image access occurred.

The three original random continuations finished at 17: 12803 total updates; 29: 12805 total updates; 43: 12790 total updates. Each stopped during epoch 151, below the 200-total-epoch cap; the stored loop counter 152 is not an additional trained epoch. They added 23,098 updates: 84,298 logical updates including retained work, or 63,898 newly executed here. All nine learned-budget comparisons satisfy random predecessor cost ≤ learned budget < next-update cost, with verified saved checkpoints. Continuations include their fixed-random costs cumulatively and must not be added again to the corresponding fixed costs. Diagnostic costs are reported separately; standalone cost is shared teacher/preparation plus non-diagnostic buckets. This is time accounting, not a price or end-to-end operational savings claim.

Main reran the exact source-pinned frozen JSON/NumPy reductions without training or tensor deserialization, capturing the result in memory rather than overwriting assessment.json. An audit-reader residual-field mismatch and sorted-JSON object order were diagnosed; restoring the runner's explicitly required R/A/N/C-by-seed execution order made the complete assessment exactly equal. This is a Main post-hoc rerun of the same implementation, not an independent algorithmic or human review. Earlier separate fixed-endpoint arithmetic checks remain retained. The complete live-memory and registered-worker/stage receipts also reconcile.

Paired inference uses 10,000 within-class photograph bootstraps with seed 20261017, carrying the three trained-seed outcome vector together. Intervals are conditional on these three trained seeds. The adjusted one-sided lower percentile is 0.05/3 within each three-comparison family; nominal two-sided 95% intervals are shown separately. No inference treats 3060 image-seed outcomes as 3060 independent photographs.

[Final evidence and custody](PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md). Main's audit is not independent human review; no positive scientific approval is inferred.

20 October 06:15 UTC: cubic43 completed the unchanged 60-epoch/5100-update schedule,
233 feedback episodes and 13 curve epochs. One strict summary read and one opaque
endpoint hash matched the saved native CUDA receipt. Eleven checks passed,
including matched seed43 initial parameters, cost arithmetic and zero new teacher
forwards. Evidence: release4/cubic43-milestone.json. All 12 fixed endpoints are
verified; earlier receipts are retained. The same worker has entered the original
random-only cost continuations, without changing the frozen training recipe.
Full prediction/metric/continuation/scientific and terminal audits remain pending.

20 October 04:52 UTC: nested43 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. One strict summary read and opaque endpoint
hash matched its saved native CUDA receipt. Eleven checks passed, including matched
seed43 initial parameters, cost arithmetic and zero new teacher forwards. Evidence:
release4/nested43-milestone.json. Total11/12 fixed endpoints; full prediction/metric,
continuation and terminal audits remain pending. Earlier receipts remain retained.

20 October 03:11 UTC: additive43 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. One strict summary read and opaque endpoint
hash matched its saved native CUDA receipt. Eleven checks passed, including matched
seed43 initial parameters, cost arithmetic and zero new teacher forwards. Evidence:
release4/additive43-milestone.json. Total10/12 fixed endpoints; full prediction/metric,
continuation and terminal audits remain pending. Earlier receipts remain retained.

20 October 01:41 UTC: random43 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. One strict summary read and opaque endpoint
hash matched its saved native CUDA receipt; ten checks passed, including cost
arithmetic and zero new teacher forwards. Seed43 initial hash is recorded for later
same-seed comparison. Evidence: release4/random43-milestone.json. Total9/12 fixed
endpoints; full prediction/metric/continuation/terminal audits remain pending.

20 October 00:27 UTC: cubic29 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. One strict summary read and opaque endpoint
hash matched its saved native CUDA receipt. Eleven checks passed, including matched
seed29 initial parameters, cost arithmetic and zero new teacher forwards. Evidence:
release4/cubic29-milestone.json. Total8/12 fixed endpoints; full prediction/metric,
continuation and terminal audits remain pending. Earlier receipts remain retained.

19 October 22:57 UTC: nested29 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. One strict summary read and opaque endpoint
hash matched its saved native CUDA receipt. Eleven checks passed, including matched
seed29 initial parameters, cost arithmetic and zero new teacher forwards. Evidence:
release4/nested29-milestone.json. Total7/12 fixed endpoints; full prediction/metric,
continuation and terminal audits remain pending. Earlier receipts remain retained.

19 October 21:22 UTC: additive29 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. One strict summary read and opaque endpoint
hash matched its saved native CUDA receipt. Eleven checks passed, including matched
seed29 initial parameters, cost arithmetic and zero new teacher forwards. Evidence:
release4/additive29-milestone.json. Total6/12 fixed endpoints; full prediction/metric,
continuation and terminal audits remain pending. Earlier receipts remain retained.

19 October 19:54 UTC: random29 completed the unchanged60epoch/5100update schedule,
233feedback episodes and13curve epochs. A one-time strict summary read and opaque
endpoint hash matched the saved native CUDA receipt; ten milestone checks passed,
including cost arithmetic and zero new teacher forwards. Evidence: release4/
random29-milestone.json. Total5/12 fixed endpoints; no checkpoint deserialization or
completed replay. Full-study prediction/metric/continuation/cost audits remain due.

19 October18:39UTC: the reviewed operational recovery now runs on the same host.
All four completed seed17 learner/optimizer/fullstate/RNG endpoints were restored
and challenged on CUDA without replay; fresh random29 reached38/5100updates,
0newteacherforwards. Total fixed endpoints complete remains4/12. Engineering and
state-preservation gates passed; final measurement/selection/recognition/cost and
continuation audits remain open. This is no new novelty/new-task or Flowers
recognition-benefit claim; old failed random29CostBook stays unknown, not inferred.
Evidence:telemetry-gap-review/release4/{actual-startup,first-progress}.json.

19 October18:29UTC: reviewed monitor-stage and exact-worker cancellation repairs
passed their affected Linux engineering gates once; all generated workers reaped,
new small evidence copy byte/strictJSON verified. See telemetry-gap-review/release4/
linux-results/copy-proof.json. Study still4/12fixed/no newtraining; retained4/fresh8
await fresh actual admission and four native CUDA/fullstate/RNG challenges. This
adds no selection/recognition/novelty/new-task proof, does not close the unknown
failed random29CostBook, and changes neither the102classrows nor scientific gates.

19 October17:58UTC: controlled LinuxCPU-only cancellation experiments are new
ENGINEERING evidence only: wrapper-signalled modes ended-9at5s; exact worker-only
SIGINT allowed clean7s drain/parent0/allownedabsent. Their two unique small
source/log/summary copies are size/SHA/strictJSONverifiedonce; see telemetry-gap-
review/{timeout-signal-main-result,worker-signal-main-result}.md. Parallel isolated
recovery4/cancellation4/monitor4 remain undeployed and do not change science.
4/12fixed endpoints complete; failed random29partial4972 is not an audited exact
resume or closed failed CostBook. All102historicalclassrows, final scientific
hurdles and price-free cost distinctions remain unchanged; no selection/recognition/
novelty/new-task benefit, historicalsender or GPUfault is established. Flowers is
still development only. Next: proportional composed verification/independent
review and actual fresh admission, retaining all4completed without replay.


19 October17:23UTC: Main boundbytecustody preserve/copy/verify all0 once;
2666payloadfiles/2667closedreadbacks/2482strictJSON/69710JSONLrows. Actualarchive,
authority, operatorinventory, terminalfailure and destination bindings reconcile
without scientificassetsdeserialization; proofc39882c4c9f4846bbf09666e62b1838bfc7573e1351fa1e6ccf5c620c519c756.
Generated diagnostic module executes exact frozen telemetry with fakeboundary/
clocks only; Main15checks0.38s/internalreview ACCEPT, not a productionfix or native
evidence. No stage attribution/exactpartialresume/completefailedCostBook inferred.
Cancellation-topology testing is separate, no science or3s/10s policychange.

19 October16:54UTC: Main observed actual outputfix2 failure, then read terminal,
progress and selected telemetry fields via pinned remote Python without tensors.
4/12fixed endpoints retained; random29 progress4972/5100epoch59feedback227 remains
partial. Timeoutparent-9/controller1 and all_reapedtrue are recorded, GPU currently
idle/responsive.16.35s recovery age is measured from accepted full/RAM evidence,
not command start. Failure handler was interrupted and lacks current/state:
no exact partial learner/optimizer/RNG/episode/cost recovery claim. Source science
unchanged; no native retry/hotpatch. Failure-only byte custody and audits pending;
engineering, measurement, selection, recognition and cost gates stay distinct.

19 October15:44UTC: Main read cubic17's strict JSON summary/opaque endpoint once:
5100updates/60epochs,233episodes at445..5085 by20,13curve epochs0..60. Endpoint
18169127B SHA872dda667287b6cf9776541fc536ba7d3aba8b2d74c5c578ceacaaf175e83c81
matches native verified readback; summary9260824B SHA
e1ecb21cdfc2157e04c994033fc7759d41fb0adefb9566c1aefaa256da53cba5.
Matched initialization, CUDA/noCPUfallback, real-completion counts and cost
arithmetic pass; recorded new teacher forwards0. This records4/12fixed endpoints.
Random29 continues; final full-state/RNG/prediction/metric/cost/continuation and
custody audits remain. No model load or scientific replay was performed.

19 October14:11UTC: Main read nested17's strict JSON summary and opaque endpoint
bytes once:5100updates/60epochs,233episodes at445..5085 by20,13curve epochs0..60.
Endpoint18169127B SHA80bd1301ed3888a06b75f23b6eaeaa637bd41a67d6470809601872ba084073f1
matches native verified readback; summary9261302B SHA
32bbe0d259f9be373da6ab65955f187bdf2a71627607ad1f25d1aab9ec6b7878.
Matched initialization, CUDA/noCPUfallback and cost arithmetic pass; all buckets
record0newteacher forwards. This bounded inspection records3/12fixed endpoints.
Cubic17 continues; final full-state/RNG/prediction/metric/cost/continuation and
custody audits remain. No model load or scientific replay was performed.

19 October12:39UTC: Main inspected additive17's completed summary and opaque
endpoint bytes once:5100updates/60epochs,233episodes at445..5085 by20,13curve
epochs0..60, endpoint18169127B SHAa0331a84bbcffb063ce13ec65115f7bfcd4c644954259d140d1250b29a7d022b
matching its native verified readback. Cost bucket sums reconcile and all recorded
new teacher forwards are zero. This was JSON/byte inspection, not another model
load, training replay or complete scientific audit. Nested17 continues unchanged;
final full-state/RNG/prediction/metric/cost/continuation and custody gates remain.

19 October11:03UTC: distinct outputfix2 was issued once with unchanged scientific
settings and a0.272s-old resource/context observation. The reviewed continuous
observer→authority→readback→launcher sequence enforces60s helper freshness and
retains native120s admission; these are not healthy runtime cutoffs. Exact original
random17 CUDA learner/optimizer/RNG readback passed before45 fresh additive updates.
Strict second-failure lineage is authority/decision/context bound, preserving both
failed physical costs. No completed-run replay, exact partial-resume claim,
new teacher forwards/test access or changed scientific protocol occurred.

19 October10:43UTC: a second operational failure at4516updates is retained in
verified custody. The new isolated file scanner anchors no-follow directory
generations, tolerates only vanished descendants during atomic replacement and
retains real nonregular/error/cap rejection.26 actual Linux tests pass; the native
offending pathname was unlogged, so exact causality is not claimed. Any next entry
must bind both failed attempts and reuse only completed random17; no exact partial
resume, changed science, teacher extraction or test access is authorized. On a
different host, old physical timings cannot silently serve as its cost control.

19 October08:48UTC recovery addendum: human-authorized telemetryfix1 was issued
once at08:44:26UTC. Its reviewed operational change permits recovery from ordinary
GPU-query timeouts within the existing10s fresh-evidence gap, without accepting
partial/stale evidence or weakening identity/resource checks.95 combined tests
and3 launch-helper regressions passed. A distinct recovery authority binds exact
custodied random17 reuse plus eleven fresh trajectories. Native complete learner,
optimizer and RNG restore/readback passed onCUDA before additive17's new updates.
Interrupted additive17 is restarted, not claimed exactly resumed; its old partial
work remains separate physical failed-work accounting. R/A/I/C×17/29/43,
60epochs, batch12,5100updates each and the original random-only cost continuation
are unchanged. No new teacher forwards/test access or Mac tensor execution.
Current188updates/epoch3 are progress, not final scientific acceptance/custody.

19 October08:11UTC terminal addendum: scientific settings remained frozen, but
the single study ended after the monitor treated one3s nvidia-smi query timeout
as fatal. Exact negative process statuses, partial checkpoints and nullsummary
are retained;1087Macreadbacks verify preservation without tensor execution, not
scientific acceptance. No monitor patch, exact resume or replay was implemented.
The [failure report](PHASE_II_TEACHING_NORMALIZED_STUDY_FAILURE_20261019.md)
separates observed cause, unknown SSH/return120 causes and prospective recovery.

19 October06:45UTC partial-execution addendum: random-17 is the first and only
completed trajectory in the new12-trajectory normalized-cache study. It followed
the declared60 epochs/5,100 updates/233 feedback episodes and wrote13 curves
covering epochs0,5,…,60. Its measured physical, diagnostic-subset and standalone-
accounting durations are4,353.126424338901s,1,508.2898240380455s and
4,145.238825222856s, respectively. Standalone accounting retains the historical
shared-teacher charge; the actual trajectory reused teacher observations and
records zero new teacher forwards. The normalized cache contains3,060 entries /
38,077,562,880 bytes with zero evictions. The first CUDA audit places148 model
parameters,148 gradients and296 optimizer-moment tensors on CUDA and reports no
CPU fallback.

Main independently matched the current-host endpoint hash to its native readback
declaration and separately recorded the closed summary's size and hash, without
comparison to a prior independent summary pin. Whole-study custody has not been
issued. Additive-17 was still active
at epoch1/update64 under the same worker lineage, without a terminal summary.
These are partial execution facts, not an all-arm timing estimate: random-17
must not be extrapolated over the remaining11 trajectories. No method setting,
historical result or scientific acceptance rule is changed.

19 October05:34UTC Main release update: actual dual-custody consumer, positive
ordinary-path assessment and fresh same-container hardware/RAM/disk observation
preceded distinct hash-bound engineering decision and authority; study23375 was
issued once. R/A/I/C×17/29/43,60epochs,batch12 and original random cost continuation
are unchanged. Real updates and CUDA JSON audits confirm active training, not
scientific completion. Current admission uses76GiB conservative construction,
actual cgroup-aware headroom and8GiB live outside reserve; old44GiB planning/RSS
labels below are historical, not the current policy or a healthy-work kill rule.

19 October native-timing addendum: the normalized CPU-float32 preparation cache
retained the fixed source/settings and passed the completed37-prefix-plus-nine
continuation as46 accepted cases/47 physical receipts,20 exact comparisons,46
checkpoint readbacks and180 CUDA audits with no CPU fallback. The old physical
case38 remains a failed, excluded receipt. Two orderings measured warm complete
paths of13.35342845087871s and13.54303748998791s for v1 and10.408556561917067s
and10.765774925006554s for the candidate. The predeclared price-free assessment
uses the observed0.143053361348575s ordinary-update saving and charges the full
57.36792207835242s extra cold preparation once: `57.36792207835242 /
0.143053361348575 = 401.02463540556215` ordinary updates to break even, and
`5100 * 0.143053361348575 - 57.36792207835242 = 672.20422079938` seconds modeled
net saving for one5,100-update ordinary path. This arithmetic does not estimate
the whole twelve-trajectory study or subtract feedback, diagnostic, fitting,
evaluation, storage or orchestration work. No historical timing is rewritten,
and no custody or new study launch is claimed by this methods addendum.

19 October local-candidate addendum: normalizedCPUfloat32 banks replace repeated
preparation using the exact original arithmetic; whole26teaching/10validation
views are cached, probes uncached, every trajectory/continuation starts cold.
No batch/precision/thread/model/optimizer/sampler/policy/metric/teacher/split/RNG
setting changes. A36GiBcache+8GiBreserve is admitted from44GiB effectiveRAM;
no normalized disk cache or serialized-cache timing subsidy. Only generated
local parity/wiring and byteclosure are verified so far. Future new-host native
fullstate/CUDA/peakRAM/cold-amortized timing must pass before a uniform fresh12.
The preserved old partial is not resumed or spliced into new cost measurements;
historical methods/results below remain unchanged. See the local handoff in
[engineering findings](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

19 October02:47Shanghai addendum: the prospective12-run attempt was intentionally
cancelled by the user after1964 random17updates; no new fixed endpoint completed.
Its checkpoint/optimizer/RNG and all unique evidence are verified off-instance,
and exact56556307 is providerInactive after one authorizedStop. The preserved
method/source/settings and old176case checks are not retroactively altered.
The next preparation optimization is a separate local/generated-only version:
exact normalized CPU tensors cached in boundedRAM, uncached probes and cold
reset pertrajectory. No actual new native source/equivalence/speedup is yet
claimed. A future fresh uniform study must pass separate native input/fullstate,
CUDA, resource and whole-path timing gates; partial old/new timings are not mixed.

17 October 2026 · Methods actually used by sealed v1; partial study

18 October18:07UTC addendum: explicit human acceptance of uncertain runtime
changes only prospective launch admission, not the method or saved timing test.
The approved12 remain R/A/I/C×17/29/43,60epochs,batch12, identical splits/metrics/
RNG and original conditional cost-continuation200-epoch cap. Teacher observations
are reused, not extracted. Real-progress stall/resource protection replaces
healthy elapsed-time termination. The disk budget fits the retained32GiB host;
native release admission is active, not a new scientific result. [Evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

18 October17:29UTC current-host addendum: the unchangedv1/optimizedv3 engineering
validation now covers all176 cases using verified170-prefix reuse plus six new
cases. All20 exact comparisons,176 checkpoint readbacks and1,662 CUDA audits
pass, with a clean new parent exit. Real callback progress replaces elapsed
planning-time termination in the operational wrapper. Scientific methods below,
including source pins, batch12,60epochs, splits, metrics and RNG behavior, remain
unchanged. No new teacher extraction or12-run study occurred. The complete timing
forecast fails stability/calibration; [current engineering evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md)
separates that limitation from successful correctness and backup verification.

18 October15:50UTC current-host addendum: the unchangedv1/optimizedv3 check on
56556307 ended at170/176 with20 exact comparisons. Deadline cleanup and an
unattributed-9 worker exit prevent the prepared continuation; no12-run study,
teacher extraction or scientific-setting change occurred. GPU retained, failure
custody pending. [Current engineering evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

### VM engineering closeout — 18 October,09:35UTC

The newer3090VM diagnosis repairs pre-work pidfd admission and strict shutdown
monitoring without changing any scientific method below. ActualLinux coverage
is303 originalpasses plus one separately repaired portable-fixture pass; the
original303/1 failed suite remains preserved. Three tiny owned CUDA-context
fixtures and exact integer-driver readback pass, but no real model/image or
scientific runtime was run. Both4090/3090 are now independentlyStopped after
verifiedMac custody. Older running-state addenda describe their historical
timestamps. No new endpoint, class row, measured speedup or full-study forecast.
See [VM methods, diagnosis and closeout](PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md).

### Retained-host recheck addendum — 18 October, 08:16 UTC

The later v11 engineering check on retained instance56505236 failed after147
accepted/148written cases, with20exact v1/v2comparisons and1,452CUDAaudits.
Its byte/JSON failure evidence is preserved; the original Mac verifier's four
checkpoint-path assumptions are separately disclosed, not recoded as success.
The GPU stays running. A fresh human decision authorizes a local monitor repair
and one new optimized check, not a scientific-settings change or a passed study.
All methods below remain unchanged and no new endpoint/cost continuation exists.
See the [retained-host report](PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md).

### Engineering recheck addendum — 18 October

The later v2preparation revision retained scientific settings and was checked
against v1under the pinned Linux/CUDA runtime. Thirty equivalence cases yielded
20exact comparisons;45native state-readback receipts and227CUDA audits are retained.
The monitor failed before complete timing/trace/forecast acceptance, so the
separate teacher-reuse study wrapper was not deployed. No new teacher extraction,
cost continuation or fixed endpoint occurred. These checks do not alter the
methods or results of the historical study described below. The separate
[check methods and custody report](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md) records
the failed gate, exact source/runtime scope and verified shutdown.

### Design and populations

The prospective [pilot protocol](PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md) and archived executable configuration govern this report. Four independent policies were scheduled for seeds 17, 29 and 43: seeded random (R), additive (A, 17 coefficients), nested interaction (I, 25), and cubic-additive control (C, 25). Initial weights, epoch order, augmentation, menus and optimizer schedule match within seed. This is not an ensemble. Only seed 17 completed all four arms; random-29 is partial.

Official train and validation splits each contain 1,020 photographs over 102 labels; validation support is ten/class. The 6,149 test photographs were excluded from pilot inputs. Train-only duplicate-group exclusions use transitive components of known exact and near-candidate duplicate edges; these are conservative image groups, not known subject identities. Validation labels do not enter training probes or controller selection. Flowers remains previously used development/history, not a new independent task.

### Student and teacher

The student is original ten-view Compact with pinned ImageNet MobileNetV3-small initialization and fresh 102-class heads. All encoder/head parameters train; BatchNorm running statistics remain frozen. Ten-view recognition uses a whole-image overview and nine spatial detail views, direct PIL bilinear resize to 224, fixed normalization, and the arithmetic mean of branch probabilities. The reported NLL is independently reconstructed in float64 from the stored branch logits.

The fixed endpoint is 60 epochs, batch 12, 85 updates/epoch and 5,100 real updates/trajectory. AdamW uses head LR 1e−3, encoder LR 1e−4, weight decay 1e−4, betas (0.9,0.999), epsilon 1e−8. Five-epoch linear warmup lasts 425 updates, followed by cosine decay to 1% peak. There is no mixed-precision scaler, clipping or gradient accumulation. Forward/update arithmetic is float32; per-photo probe loss/contrast reduction is float64.

The unchanged objective combines ordinary global KD at temperature 4 and alpha 0.25 with 0.25 times the mean same-view temperature-4 KD over four selected crops. No policy-regression term enters the student loss.

Frozen generic DINOv2-B/14 and its retained train-fitted task head provide teacher targets. Sixteen candidate crops per training photograph comprise four distinct positions at each square side fraction 0.35, 0.50, 0.65 and 0.80 of the shorter decoded side. Geometry is committed before teacher scoring and keyed by photograph ID with seed 20261017. Train-seed/epoch/photo-keyed horizontal flips are shared by teacher and student, with mapped coordinates. Teacher inputs use the retained 448-pixel transform per whole/candidate image. Both flip states yield 1,020 × 17 × 2 = 34,680 train-only observations, computed once and identity-pinned. The teacher is unloaded before student trajectories. Its state-unchanged and target/head checks passed.

### Selection and real feedback

Each teaching image has a nine-set menu, each set containing four of sixteen candidates. Eight features describe normalized crop position and teacher/student uncertainty/agreement; learner-conditioned features are recomputed from the current pre-outcome state. Cold/warmup selection is matched random. After five completed feedback episodes, learned policies fit their own earlier history; divergent learners never borrow another learner's observed utility.

Feedback occurs every 20 post-warmup real updates, starting at 445, for 233 episodes per complete trajectory. One least-used eligible anchor receives credit while the other eleven teaching choices remain fixed. Twenty-four training probes are sampled without replacement, excluding every teaching photograph and duplicate group; probe class order is seed-keyed. Probe recognition is unaugmented and chunked at 12.

Every candidate is evaluated by one actual AdamW step from the identical snapshot under each of two common-random seeds: 18 temporary steps/probes per episode. The first episode in each of three stages repeats one seed for numerical diagnostics, adding 27 temporary steps/trajectory. Total temporary steps: 4,194 + 27 = 4,221 per complete arm. Registered parameters, gradients, modes, buffers, optimizer/scheduler and RNG are restored on success or failure. The selected live update is committed once; outcomes become available to fitting afterward.

Controller ridge choices are 1e−8, 1e−6, 1e−4. Earliest 80% of complete snapshot groups fit; latest 20% select, with at least one group on each side. Lower MSE wins, then larger ridge; the selected model refits all earlier completed history. Shadow A/I/C models share the same recorded history for prospective predictor comparisons. They are diagnostic models, not substituted online learners. Retained ranks/nullities are reported rather than equating nominal parameter counts with capacity.

### Predeclared assessment

Recognition curves are saved at epochs 0,5,…,60. Epoch 60 is always the endpoint; no best-epoch selection. Macro recall is the unweighted mean of 102 class recalls, accuracy the fraction of 1,020 correct predictions, and NLL the mean negative log fused probability of the true label.

Quartet contrast is the mean direct per-photo expression −Lac−Lbd+Lad+Lbc. Utility is reference loss minus candidate loss. The numerical floor ε is the maximum observed same-seed per-photo contrast discrepancy with minimum 1e−8. Qualification requires same nonzero repeat sign and minimum absolute contrast exceeding max(10ε, 5% of the larger repeat menu range). Measurement requires at least 20% qualifying in each stage (epochs 6–20,21–40,41–60), at least 30 distinct anchors overall, and no one probe controlling more than half the qualifications under leave-one-out analysis.

Selection requires I to reduce mean prospective menu regret against A and C by at least 5% of mean menu range with positive direction for every seed. Recognition requires I−R, I−A and I−C mean macro recall at least +0.5 percentage points and positive per-seed direction. The declared uncertainty uses 10,000 class-stratified paired photograph bootstraps carrying all three seed predictions, seed 20261017, ordinary 95% intervals and one-sided 98.333…% lower bounds. Missing matched seeds make that procedure unavailable; no substitute one-seed interval is reported. The observed negative seed-17 direction itself fails the required sign condition.

### Cost accounting and incompleteness

Synchronized wall-time buckets retain preparation, features, selection, feedback, fitting, real training, evaluation, storage, initialization, orchestration and diagnostics. Physical time includes every bucket. Standalone method time excludes diagnostic-only feedback for random, shadows and same-seed repeats, and charges the full shared teacher computation once per hypothetical method. Physical teacher extraction occurs only once. Setup/admission/provider lifetime and backup are not algorithm runtime.

All twelve fixed endpoints were required before continuing each existing random student to actual learned-arm time budgets. The declared continuation uses final LR, real updates, last completed states at/below each budget and a 200-total-epoch cap. No interpolation or invented cost-matched predictions is permitted. The present study never reached that phase. A/I/C are update-matched, not exact-total-cost matched.

The historical implementation repeatedly decoded/resized/normalized inputs, prepared unused probe candidates, and duplicated random teaching preparation for diagnostics. The new approved source-only cache/transfer revision is a different engineering revision with identical scientific settings; none of its anticipated savings is retroactively subtracted from v1 timings.

### Execution, custody and verification

The sole native release was 08:09:17.931 UTC on exact instance 56353164, RTX 4090. Teacher extraction completed before students. A planned 13:10:17 interruption saved random-29 at update 1,590; the supervisor reaped the nonzero exit and all owned process groups were absent. Full checkpoint receipts cover model parameters/gradients, flags/modes, optimizer moments/defaults, scheduler and RNG. Four fixed endpoints and the partial failure state passed native readback.

All 4,226 unique payload files were copied to the approved local archive and checked for exact count, size and SHA256 before the single Stop. Public input/environment duplicates were excluded. Provider Exited/Stopped was independently verified at 13:22:42 UTC. Stopped storage was retained; restart availability is not assumed. No further native work or real-image/model/tensor execution occurred on the Mac.

The [report reducer](../../outputs/phase_ii/pilot_56353164_20261017/report_json.py) imports only the Python standard library and reads archived JSON. It does not load tensor checkpoints, images or model code. It independently reconstructs branch-probability fusion and NLL, class totals, corrections/regressions, every retained utility/contrast/range, score/choice ordering, chronological history, group-disjoint probes, selected ridge and retained rank bookkeeping. It checks 56 prediction files (57,120 rows), 990 episodes (430,488 probe losses), 21,990 selection rows and 3,597 fit receipts. This is arithmetic/structural verification, not re-estimation of controller coefficients or another native test. A local helper-import-path collision and two report-schema corrections were resolved before the successful reduction; no remote action or scientific retry occurred.

Raw native archive, source, authority, logs, failures, observations and receipts remain immutable. [Numerical reduction](../../outputs/phase_ii/pilot_56353164_20261017/partial-json-analysis.json), [custody receipt](../../outputs/preservation/teaching_pilot_56353164_20261017/mac-custody-verification.json), [provider readback](../../outputs/preservation/teaching_pilot_56353164_20261017/provider-stopped-readback.json) and [execution history](../../outputs/research_notes/2026-10-17_phase_ii_teaching_pilot_execution.md) provide provenance.

#### 18 October retained-host engineering addendum

The later v11 validation on retained instance 56505236 used the same scientific
settings and existing train-only targets, without a new full study or teacher
extraction. It failed at 07:17:35 UTC on an uncaught procfs ProcessLookupError during
worker exit reconciliation: 147 cases accepted, 148 receipts written, 20 exact v1/v2
comparisons and 1,452 recorded CUDA training audits. These short engineering fixtures
are not fixed endpoints or replacements for missing seeds. Timing/trace coverage
and a stable whole-study forecast remain incomplete; no savings are subtracted
from historical method costs. The local v3 preparation revision was not deployed.
GPU 56505236 remains running under the latest human instruction; the old exit
record's Stop wording is not current authority. See the
[retained-check methods/findings](PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md)
for source pins, lifecycle evidence, custody and the no-retry decision boundary.

### Limitations and review

The cutoff yields incomplete replication, not zero-valued missing runs. Probe feedback is training data, not generalization evidence. Small training-probe improvements need not improve validation; negative interaction criteria do not prove global additivity. Memory peaks do not measure sustained GPU utilization. Runtime extrapolation is conditional on observed cadence. Flowers reuse, retained teacher/head exposure and lack of an external task prohibit novelty/new-task/pairing-proof claims.

Rubric: methods rigor, experimental-results discussion, technical depth and implementation/reproducibility. Main performed a combined report/validation self-review; no independent-person or institutional approval is claimed. Files changed: new Markdown reports, JSON reducer/evidence and compact closeout records, not the frozen run. Handoff: [findings](PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md), [all-class appendix](PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md), human review before any separately authorized GPU check.

---

## PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md — Teaching-policy pilot: completed three-seed study without demonstrated adaptive benefit

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md`

## Teaching-policy pilot: completed three-seed study without demonstrated adaptive benefit

2026-10-20 09:22:50 UTC: completed three-seed study, final audits and verified off-instance custody. All positive benefit hurdles are not met; this supersedes historical partial progress below, not its provenance.

| Policy | Seed 17 (%) | Seed 29 (%) | Seed 43 (%) | Mean ± sample SD (%) | Mean NLL |
|---|---:|---:|---:|---:|---:|
| Random | 90.980 | 91.176 | 90.784 | 90.980 ± 0.196 | 0.321463 |
| Additive | 90.784 | 91.078 | 90.196 | 90.686 ± 0.449 | 0.324206 |
| Nested | 90.490 | 90.686 | 90.784 | 90.654 ± 0.150 | 0.326136 |
| Cubic | 90.980 | 91.078 | 90.490 | 90.850 ± 0.315 | 0.322592 |

Nested versus fixed Random: −0.327 pp, nominal 95% interval [−0.686, 0.033] pp. Nested versus cost-matched Random: −0.065 pp, interval [−0.425, 0.294] pp. Random is descriptively highest, not proven generally superior. Measurement has only one qualifying episode/anchor; overall selection fails despite a positive Nested-versus-Additive shadow-regret contrast. Flowers remains development only.

[Full final report](PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md) · [Main terminal audit](../../outputs/preservation/teaching_normalized_study_56653769_20261019_retain4fix1/payload/run/main-terminal-audit.json) · [native assessment](../../outputs/preservation/teaching_normalized_study_56653769_20261019_retain4fix1/payload/run/run/study/assessment.json) · [custody proof](../../outputs/preservation/teaching_normalized_study_56653769_20261019_retain4fix1/custody-proof.json)

20 October 06:15 UTC: all 12 fixed endpoints are verified complete after cubic43.
The original random-only cost continuations are now active. Evidence: release4/
cubic43-milestone.json. This is execution completion of the fixed matrix, not a
measurement, selection, recognition or cost-benefit conclusion. Full reductions
and scientific/continuation/terminal audits remain open; earlier findings below
remain historical. Flowers remains development evidence, not new-task or novelty proof.

20 October 04:52 UTC: nested43's verified endpoint brings fixed completion to11/12;
cubic43 is active. Evidence: release4/nested43-milestone.json. This execution
milestone leaves measurement, selection, recognition, continuation and cost gates
open. Earlier class-wise findings remain historical pending full prediction and
metric reductions; Flowers remains development evidence.

20 October 03:11 UTC: additive43's verified endpoint brings fixed completion to10/12;
nested43 is active. Evidence: release4/additive43-milestone.json. This execution
milestone leaves measurement, selection, recognition, continuation and cost gates
open. Earlier class-wise findings remain historical pending full prediction and
metric reductions; Flowers remains development evidence.

20 October 01:41 UTC: random43's verified endpoint brings fixed completion to9/12;
additive43 is active. Evidence: release4/random43-milestone.json. This execution
milestone leaves measurement, selection, recognition, continuation and cost gates
open. Earlier class-wise findings remain historical pending full prediction and
metric reductions; Flowers remains development evidence.

20 October 00:27 UTC: cubic29's verified endpoint brings fixed completion to8/12;
random43 is active. Evidence: release4/cubic29-milestone.json. This execution
milestone leaves measurement, selection, recognition, continuation and cost gates
open. Earlier class-wise findings remain historical pending full prediction and
metric reductions; Flowers remains development evidence.

19 October 22:57 UTC: nested29's verified endpoint brings fixed completion to7/12;
cubic29 is active. Evidence: release4/nested29-milestone.json. This execution
milestone leaves measurement, selection, recognition, continuation and cost gates
open. Earlier class-wise findings remain historical pending full prediction and
metric reductions; Flowers remains development evidence.

19 October 21:22 UTC: additive29's verified endpoint brings fixed completion to6/12;
nested29 is active. Evidence: release4/additive29-milestone.json. This execution
milestone leaves measurement, selection, recognition, continuation and cost gates
open. Earlier class-wise findings remain historical pending full prediction and
metric reductions; Flowers development supplies no new-task or novelty conclusion.

19 October 19:54 UTC: fixed-endpoint completion advances to5/12 after verification
of random29 (5100updates, epoch60); additive29 is active. Evidence: release4/
random29-milestone.json. This is an execution milestone only, not a measurement,
selection, recognition, novelty or new-task conclusion. Full prediction/metric,
continuation and cost audits remain open; failed-attempt costs remain separate.

19 October18:39UTC: the reviewed operational recovery now runs on the same host.
All four completed seed17 learner/optimizer/fullstate/RNG endpoints were restored
and challenged on CUDA without replay; fresh random29 reached38/5100updates,
0newteacherforwards. Total fixed endpoints complete remains4/12. Engineering and
state-preservation gates passed; final measurement/selection/recognition/cost and
continuation audits remain open. This is no new novelty/new-task or Flowers
recognition-benefit claim; old failed random29CostBook stays unknown, not inferred.
Evidence:telemetry-gap-review/release4/{actual-startup,first-progress}.json.

19 October18:29UTC: reviewed monitor-stage and exact-worker cancellation repairs
passed their affected Linux engineering gates once; all generated workers reaped,
new small evidence copy byte/strictJSON verified. See telemetry-gap-review/release4/
linux-results/copy-proof.json. Study still4/12fixed/no newtraining; retained4/fresh8
await fresh actual admission and four native CUDA/fullstate/RNG challenges. This
adds no selection/recognition/novelty/new-task proof, does not close the unknown
failed random29CostBook, and changes neither the102classrows nor scientific gates.

19 October17:58UTC: controlled LinuxCPU-only cancellation experiments are new
ENGINEERING evidence only: wrapper-signalled modes ended-9at5s; exact worker-only
SIGINT allowed clean7s drain/parent0/allownedabsent. Their two unique small
source/log/summary copies are size/SHA/strictJSONverifiedonce; see telemetry-gap-
review/{timeout-signal-main-result,worker-signal-main-result}.md. Parallel isolated
recovery4/cancellation4/monitor4 remain undeployed and do not change science.
4/12fixed endpoints complete; failed random29partial4972 is not an audited exact
resume or closed failed CostBook. All102historicalclassrows, final scientific
hurdles and price-free cost distinctions remain unchanged; no selection/recognition/
novelty/new-task benefit, historicalsender or GPUfault is established. Flowers is
still development only. Next: proportional composed verification/independent
review and actual fresh admission, retaining all4completed without replay.


19 October17:23UTC: outputfix2 terminal failure custody is verifiedoff-instance
(2666payloads/1.17GBraw/399MBarchive), not scientificacceptance.4/12fixed endpoints
complete, random29partial4972/5100. Generated timingexperiments/15Mainchecks and
internalreview show different stage delays can yield the same16.35s recoveryrow;
historicalcause unresolved, no productionfix/recognition/selection/costbenefit.
No exactpartialstate or completefailedCostBook claim. Earlierresults/costs retained.

19 October16:54UTC: optimized study stopped after4/12fixed endpoints (allseed17).
Random29 is incomplete4972/5100, not a fifth result; seven fixed trajectories
unstarted. Monitor telemetry failure does not establish any method benefit,
selection/recognition/cost outcome or novelty. Completed endpoint milestone
evidence retained; full comparisons/continuations/custody remain pending.
No historical findings or failed-work costs are relabelled as successful.

19 October15:44UTC: cubic17 is complete, bringing fixed endpoints to4/12 and
covering all four seed17 arms.60epochs/5100updates,233episodes/13curves, cost
arithmetic and endpoint byte hash pass the bounded milestone check. Random29 is
training. Complete scientific comparison and selection/recognition/cost conclusions
await the remaining trajectories and audits. Historical findings and separate
failed-work costs retained. Evidence: output-race-repair/release2/cubic17-milestone.json.

19 October14:11UTC: nested17 is the third completed optimized fixed endpoint,
following random17 and additive17. Its60epochs/5100updates,233episodes/13curves,
cost arithmetic and endpoint byte hash pass the bounded milestone inspection.
Cubic17 is training; all-arm/seed comparison, selection, recognition and cost
conclusions await full audits. Earlier findings and separate failed-work costs
remain retained. Evidence: output-race-repair/release2/nested17-milestone.json.

19 October12:39UTC: additive17 has now completed60epochs/5100updates; its endpoint
and summary are verified at the bounded milestone level. Together with retained
random17,2/12optimized fixed endpoints are complete and nested17 is training.
No new complete all-arm/seed comparison, selection, recognition or cost finding
is established. Historical conclusions below and separate failed-work costs remain
unchanged; exact milestone evidence is output-race-repair/release2/additive17-milestone.json.

19 October11:03UTC: selective outputfix2 recovery is active after reviewed
operational repair. Completed random17 is reused, additive17 has45 new updates,
and all other fresh trajectories remain queued. Both interrupted additive attempts
stay failed/separately costed; the pre-native freshness refusal ran no science.
No new completed all-arm/seed, recognition, selection or cost finding is made.

19 October10:43UTC: the recovery failed operationally at additive17 step4516,
epoch54; its1127payload backup is verified. Random17 remains the only completed
optimized fixed endpoint. The file-monitor repair passes26 Linux checks, which
are engineering evidence only. Both interrupted additive attempts stay failed
and separately costed; no new all-arm/seed, recognition or cost finding is made.

19 October08:48UTC recovery addendum: the authorized repaired execution retains
completed random17 after native CUDA full-state/optimizer/RNG verification and
restarts only interrupted additive17; ten previously unstarted trajectories follow.
Additive17 has188updates/epoch3 with no reported failure or CPUfallback. The old
failed attempt and its costs remain preserved, not retroactively accepted.
No completed all-arm/seed comparison, new recognition result or cost benefit is
claimed; the historical findings below remain unchanged.

19 October08:11UTC terminal addendum: only random17 completed in the new optimized
study. Additive17 stopped at4404updates/epoch52 after a3s telemetry-query timeout;
ten trajectories are unrun. Verified failure byte custody covers1086payloads,
not a complete scientific result or exact-resume proof. No new all-arm/seed/
recognition/cost claim supersedes the historical findings below. See the
[failure diagnosis](PHASE_II_TEACHING_NORMALIZED_STUDY_FAILURE_20261019.md).

19 October06:45UTC partial-execution addendum: the new normalized-cache study
has completed random-17 only (1/12):60 epochs,5,100 updates,233 feedback episodes
and13 scheduled curves. It records4,353.126424338901s physical time,
1,508.2898240380455s in the diagnostic subset and4,145.238825222856s standalone
accounting. The standalone value includes the historical shared-teacher charge;
teacher reuse recorded zero new teacher forwards. The cache retained3,060
entries /38,077,562,880 bytes with zero evictions, and the first CUDA audit
records148 parameters,148 gradients and296 optimizer-moment tensors on CUDA,
with no CPU fallback.

Main's fresh endpoint hash matched its native readback declaration. Main
separately recorded the closed summary's size and hash, without comparison to a
prior independent summary pin. No whole-study/off-instance custody is claimed.
Additive-17 had only reached
epoch1/update64 when observed, with no reported failure or terminal summary.
No recognition metric was supplied for this update. The first arm is not a
basis for extrapolating all12 trajectories and does not establish the full
scientific hurdle, novelty, a class result or a completed study.

19 October05:34UTC Main release update: actual dual custody, engineering parity,
CUDA/resources/cleanreap and positive ordinary-path benefit permit one unchanged
optimized12 sequence23375. Random17 has140 real updates onCUDA; no trajectory
endpoint is complete and no new selection/recognition/cost claim is established.
The historical completed-seed finding and all older failure records remain intact.

17 October 2026 · Partial native study, terminally preserved and stopped · Main-only analysis

19 October normalized-preparation addendum: the prospective engineering check
now has46 accepted cases from47 physical receipts (the original failed physical
case38 remains excluded),20 exact comparisons,46 checkpoint readbacks and180
passing CUDA audits with no CPU fallback. The candidate's two warm complete paths
are10.408556561917067s and10.765774925006554s, versus13.35342845087871s and
13.54303748998791s for v1. A price-free ordinary-path model measures
0.143053361348575s saved per update and57.36792207835242s additional cold work:
break-even is401.02463540556215 ordinary updates and the modeled net saving at
5,100 ordinary updates is672.20422079938s. This is an eligible engineering
assessment, not a whole-study ETA or a scientific result. It excludes other
study buckets, leaves both historical failures failed and changes none of the
selection, recognition, class or cost-matching conclusions below. Custody and
the new twelve-trajectory study are later gates and are not claimed started here.

18 October17:29UTC: the later unchangedv1/optimizedv3 engineering validation is
complete at176 cases, with20 exact comparisons,176 checkpoint readbacks and1,662
passing CUDA audits. Complete Mac custody is verified. The sampled paths improve
by1.21–1.26×, but the full runtime forecast fails stability/calibration and no new
twelve-run study or scientific endpoint was launched. All historical selection,
recognition, class and cost-matching conclusions below remain unchanged. The
current GPU is retained. [Current engineering evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

18 October15:50UTC: the newer56556307 engineering check ended at170/176 with
20 matching exact comparisons but no complete timing/trace/forecast clearance.
Its deadline-time-9 worker exit is outside accepted continuation modes; no new
12-run study or scientific result is claimed. This current GPU remains running,
and failure custody is pending. Historical scientific conclusions below are
unchanged. [Current engineering evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

18October09:35UTC closeout: subsequentVMmonitor repair andLinux/tinyCUDA
ownershipdiagnostics do not change any scientificfinding below. BothlaterGPU
instancesStopped withverifiedcustody; no newendpoint/class/selection/costmatch
orfullstudyduration claim. [VMengineeringreport](PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md).

### Engineering recheck addendum — 18 October

The later conservative preparation revision passed20exact native comparisons
and227CUDA training audits on instance56424804, but its corrected check failed
in process monitoring after44accepted cases. No fullstudy or new fixed endpoint
was launched, and no complete speedup/12run forecast was established. All new
evidence is verified off-instance and that GPU is independently Exited/Stopped.
The numerical findings below remain the original v1partialpilot, not re-estimated
optimized results. See [the corrected-check report](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

### Summary

Only the four seed-17 trajectories reached the fixed 60-epoch endpoint. Nested selection obtained **90.49%** validation macro recall, below random and cubic (**90.98%**) and additive (**90.78%**). None of the completed seed's **932 feedback episodes** met the predeclared interaction-materiality rule. Shadow-predictor regret favored nested on that seed, but that did not translate into improved recognition.

Random-29 stopped at 1,590 of 5,100 updates, with 58 complete feedback episodes; seven trajectories never started. This is not a complete three-seed experiment. The predeclared per-seed positive recognition direction is already violated by seed 17; neither missing seeds nor a later pooled average can repair that requirement without changing the protocol. No cost-matched continuation was reached. The overall scientific hurdle is not established.

The planned cutoff, not an observed GPU failure or OOM, ended the run. Repeated CPU image preparation consumed about half of measured student runtime. The 4090 did execute the models; memory allocation alone does not establish sustained GPU utilization. Later source-only optimization is **not** part of these measurements.

### Fixed endpoint recognition

All rows use the identical 1,020 validation photographs, ten per class; macro recall and accuracy therefore coincide. These are seed-17 outcomes, not three-seed means, independent-test results or best-checkpoint selections.

| Policy | Correct | Macro recall / accuracy | Mean NLL |
|---|---:|---:|---:|
| R — random | 928/1,020 | 90.98% | 0.318812 |
| A — additive | 926/1,020 | 90.78% | 0.321745 |
| I — nested | 923/1,020 | 90.49% | 0.323985 |
| C — cubic | 928/1,020 | 90.98% | 0.319206 |

Paired comparisons use each photograph's two predictions, with I as candidate. A correction is I correct/control wrong; a regression is I wrong/control correct.

| Comparison | Recall difference (percentage points) | Corrections | Regressions |
|---|---:|---:|---:|
| I − random | -0.4902 | 2 | 7 |
| I − additive | -0.2941 | 5 | 8 |
| I − cubic | -0.4902 | 3 | 8 |

The requested three-seed paired bootstrap is **not computed**: seeds 29 and 43 lack matched endpoints. No confidence interval is fabricated from one seed. See [all 102 classes](PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md) for harms as well as gains and [the numerical evidence](../../outputs/phase_ii/pilot_56353164_20261017/partial-json-analysis.json) for exact photo IDs.

### Four distinct scientific gates

| Gate | Retained evidence | Conclusion |
|---|---|---|
| Measurement | Seed 17: 0/252 qualifying in epochs 6–20; 0/340 in 21–40; 0/340 in 41–60; zero qualifying anchors | The completed seed does not establish the required usable interaction signal. |
| Selection | 912 prospective shadow assessments in completed trajectories; nested lowers mean regret against A and C | Positive single-seed predictor evidence only; the all-three-seed selection gate remains incomplete. |
| Recognition | I is lower than R, A and C at the fixed seed-17 endpoint | Observed direction is negative and violates the all-seeds-positive criterion. |
| Total cost | All 12 endpoints were required before random cost continuation; only four completed | Not evaluated; no efficiency superiority claim. |

All 13 retained same-seed checks reproduce per-photo contrasts exactly; the prospective floor remains ε = 1e−8 and the minimum absolute threshold 10ε = 1e−7. That is an engineering floor, not a sampling-confidence statement. No menu utility range was exactly zero. Across all 990 retained episodes, including partial random-29, one of 310 first-stage episodes qualifies (0.323%); later stages remain 0/340. Only one anchor qualifies, and at least one probe's removal eliminates that qualification (maximum control fraction 1.0). Including the partial trajectory therefore does not establish the measurement gate. It also must not be presented as a balanced second-seed comparison.

### Shadow selection and capacity

Shadow models are scored on the same unseen snapshot record using earlier history; these decisions are not the executed online choices. Mean regret is oracle menu utility minus selected utility; lower is better. Selected utility is relative to the fixed reference.

| Shadow | Mean regret | Mean selected utility | Mean MSE |
|---|---:|---:|---:|
| additive | 2.372553e-6 | -8.093834e-7 | 3.704683e-9 |
| nested | 1.155484e-6 | 4.076861e-7 | 4.333094e-9 |
| cubic | 1.820142e-6 | -2.569724e-7 | 2.186435e-7 |

The mean menu range is 3.805584e-6. I's regret reductions are 31.98% of that range against A and 17.47% against C. There are 409 selection disagreements among 912 evaluated records. Better regret and lower recognition can coexist: the shadow metric concerns a small local training-probe menu, not validation generalization.

All retained refit rank receipts show additive rank 16/17, nested 24/25, cubic 23/25. Nominal coefficient equality is not equal functional capacity. Each complete trajectory uses 233 distinct anchors across 89 classes; 1,019 distinct training photographs appear as probes. This is broad training-feedback coverage, not independent held-out validation.

### Entire declared learning curves

Validation macro recall (%), fixed epochs. No best epoch is selected.

| Epoch | R | A | I | C |
|---:|---:|---:|---:|---:|
| 0 | 1.67 | 1.67 | 1.67 | 1.67 |
| 5 | 76.67 | 76.67 | 76.67 | 76.67 |
| 10 | 88.92 | 87.94 | 88.14 | 88.43 |
| 15 | 89.22 | 89.71 | 89.61 | 90.00 |
| 20 | 89.61 | 89.61 | 89.80 | 90.00 |
| 25 | 90.10 | 90.10 | 90.10 | 90.10 |
| 30 | 90.78 | 90.78 | 91.18 | 91.08 |
| 35 | 91.18 | 91.37 | 91.27 | 91.37 |
| 40 | 91.08 | 91.08 | 90.98 | 90.98 |
| 45 | 90.78 | 90.88 | 90.88 | 90.69 |
| 50 | 90.78 | 90.78 | 90.49 | 90.49 |
| 55 | 90.98 | 90.98 | 90.78 | 91.18 |
| 60 | 90.98 | 90.78 | 90.49 | 90.98 |

Random-29 has only scheduled curves at epochs 0, 5, 10 and 15: 1.67%, 72.65%, 88.24%, 89.61%. The last of these is **not** a prediction readout of the final interrupted state at update 1,590. That state is preserved but no extra evaluation was run.

### Runtime and why the queue did not fit

Teacher extraction completed 34,680 train-only observations in 1300.402 seconds (21.67 minutes). Each completed student made 5,100 real updates and 4,221 temporary optimizer/probe steps, including same-seed diagnostics.

| Policy | Physical student minutes | Preparation | Real-training bucket | Diagnostic subset | Standalone-accounting minutes |
|---|---:|---:|---:|---:|---:|
| R — random | 60.89 | 30.84 | 8.55 | 18.46 | 64.10 |
| A — additive | 67.56 | 33.37 | 8.51 | 1.27 | 87.96 |
| I — nested | 67.45 | 33.29 | 8.49 | 1.28 | 87.85 |
| C — cubic | 67.56 | 33.30 | 8.52 | 1.26 | 87.97 |

Physical student time includes diagnostics. Standalone time includes the whole shared teacher computation once per hypothetical independent method and excludes diagnostic-only work; it is not rental duration and cannot be added across rows as physical usage. Preparation, real training and diagnostic columns are selected subsets, not a complete additive decomposition. Full bucket totals are retained in the numerical evidence.

For I, 33.29 of 67.45 student minutes were preparation (49.36%); real training was 8.49, features 7.73, feedback 12.95, and other work 4.99 minutes. Model work also occurs in features, feedback and validation, so the training bucket is not total GPU time. Four physical trajectories sum 15,807.681 seconds. Extrapolating this four-arm cadence to three seeds plus the teacher gives about **13.53 hours**, before setup, custody and cost continuation. This is a scenario, not an observed completion time. The actual student window was roughly 08:31–13:10 UTC, about 4h39.

The prior 18.67-second finite profile established a small-path capacity check, not this full queue's feasibility. Main did not establish a representative full-path completion estimate before release. The fixed cutoff was honored instead of extending or silently altering the experiment. Peak student allocated/reserved CUDA memory was about 2.66/3.14 GiB; no observed OOM or GPU fault explains the shortfall. No sustained utilization trace was retained.

### Terminal status, provenance and limitations

The planned interrupt at 13:10:17 UTC produced a nonzero KeyboardInterrupt exit, saved/read back the full partial learner state, and was reaped by the supervisor. All owned processes were absent before preservation. This is an orderly **partial custody closeout**, not a clean successful study exit.

The [custody verification](../../outputs/preservation/teaching_pilot_56353164_20261017/mac-custody-verification.json) covers 4,226 payload files / 998,754,741 bytes. The compressed archive is 395,161,650 bytes, SHA256 `0849c28d24fbfd76f109a1dcd21e3ac31d428960e621bb4c8ab4925ad2d71a1b`. One Stop was issued only after notification and verified off-instance custody; [independent provider readback](../../outputs/preservation/teaching_pilot_56353164_20261017/provider-stopped-readback.json) showed Exited/Stopped at 13:22:42 UTC. No restart/Delete or new compute occurred for analysis.

The post-Stop JSON reduction reconciles 56 prediction files / 57,120 rows, 990 episodes / 430,488 saved probe losses, 21,990 selection rows and 3,597 retained fit receipts. It verifies score-based choices, step/epoch/history ordering, group-disjoint probes, probability fusion, NLL and all class totals. Full tensor/optimizer/RNG readbacks are native receipts preserved before shutdown; no trained tensor or real image is executed on the Mac. The original archive and sealed v1 source are unchanged.

Flowers is development/history, including prior exposure in Phase I. These results neither establish novelty, semantic complementarity, external-task performance nor a general theorem of additivity. Incomplete replication and the negative observed gates rule out a positive overall teaching-policy claim. Preparation optimization addresses engineering throughput only and does not repair these scientific findings.

### Handoff and self-review

Read [methods](PHASE_II_TEACHING_POLICY_PILOT_METHODS.md), [classes](PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md), the [prospective protocol](PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md), and [source-only optimization readiness](PHASE_II_TEACHING_PREPARATION_READINESS.md). No automatic rescue experiment, new task or native rerun is authorized.

Affected rubric areas: experimental results/discussion, implementation effort, reproducibility and technical depth; no grade guarantee or novelty claim. Attribution: frozen project methods and Main's independent arithmetic reduction of retained records; no new external citation or independent-person approval is invented. Main's report/validation self-review separates observations, extrapolation and missing evidence. Files created: these three Markdown reports and report-reduction source/JSON; historical evidence untouched. Next handoff is human review of the negative/partial evidence and future source; any GPU parity or timing check needs fresh bounded resource authority.

---

## PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md — Teaching-policy pilot — all 102 validation classes

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md`

## Teaching-policy pilot — all 102 validation classes

2026-10-20 09:22:50 UTC: complete three-seed fixed-epoch-60 class readout. This new table supersedes historical seed-17-only readouts below without deleting them. R/A/N/C correct counts are summed over three seeds, denominator 30 image-seed outcomes per class: the same ten photographs are repeated, not 30 independent photographs. Pair counts sum Nested corrections/regressions over seeds. Frozen zero-based labels 0–101 are used; no class names or biological explanations are inferred. The 102 rows are descriptive and not 102 confirmed effects. Budget-specific class contrasts remain in the full native assessment.

| Class index | R /30 | A /30 | N /30 | C /30 | N vs R corrections / regressions | N vs A | N vs C |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 28 | 28 | 28 | 28 | 0 / 0 | 0 / 0 | 0 / 0 |
| 1 | 21 | 22 | 21 | 22 | 0 / 0 | 0 / 1 | 0 / 1 |
| 2 | 24 | 23 | 25 | 23 | 1 / 0 | 2 / 0 | 2 / 0 |
| 3 | 13 | 12 | 12 | 13 | 0 / 1 | 0 / 0 | 0 / 1 |
| 4 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 5 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 6 | 27 | 28 | 27 | 27 | 0 / 0 | 0 / 1 | 0 / 0 |
| 7 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 8 | 24 | 25 | 25 | 25 | 1 / 0 | 0 / 0 | 0 / 0 |
| 9 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 10 | 23 | 24 | 22 | 23 | 0 / 1 | 0 / 2 | 0 / 1 |
| 11 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 12 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 13 | 30 | 29 | 30 | 30 | 0 / 0 | 1 / 0 | 0 / 0 |
| 14 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 15 | 29 | 29 | 28 | 29 | 0 / 1 | 0 / 1 | 0 / 1 |
| 16 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 17 | 26 | 26 | 26 | 26 | 0 / 0 | 0 / 0 | 0 / 0 |
| 18 | 28 | 30 | 28 | 29 | 0 / 0 | 0 / 2 | 0 / 1 |
| 19 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 20 | 30 | 29 | 29 | 29 | 0 / 1 | 0 / 0 | 0 / 0 |
| 21 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 22 | 21 | 21 | 21 | 21 | 0 / 0 | 0 / 0 | 0 / 0 |
| 23 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 24 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 25 | 20 | 20 | 21 | 20 | 1 / 0 | 1 / 0 | 2 / 1 |
| 26 | 30 | 29 | 29 | 29 | 0 / 1 | 0 / 0 | 0 / 0 |
| 27 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 28 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 29 | 24 | 24 | 24 | 24 | 0 / 0 | 0 / 0 | 0 / 0 |
| 30 | 22 | 23 | 22 | 23 | 0 / 0 | 0 / 1 | 0 / 1 |
| 31 | 29 | 27 | 27 | 27 | 0 / 2 | 0 / 0 | 0 / 0 |
| 32 | 28 | 28 | 28 | 28 | 0 / 0 | 0 / 0 | 0 / 0 |
| 33 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 34 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 35 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 36 | 28 | 28 | 28 | 28 | 0 / 0 | 0 / 0 | 0 / 0 |
| 37 | 30 | 30 | 29 | 29 | 0 / 1 | 0 / 1 | 0 / 0 |
| 38 | 23 | 23 | 23 | 24 | 0 / 0 | 0 / 0 | 0 / 1 |
| 39 | 28 | 26 | 27 | 27 | 0 / 1 | 1 / 0 | 0 / 0 |
| 40 | 30 | 29 | 29 | 29 | 0 / 1 | 0 / 0 | 0 / 0 |
| 41 | 29 | 29 | 30 | 29 | 1 / 0 | 1 / 0 | 1 / 0 |
| 42 | 16 | 16 | 16 | 16 | 0 / 0 | 0 / 0 | 0 / 0 |
| 43 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 44 | 29 | 30 | 29 | 30 | 0 / 0 | 0 / 1 | 0 / 1 |
| 45 | 28 | 29 | 29 | 29 | 1 / 0 | 0 / 0 | 0 / 0 |
| 46 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 47 | 28 | 28 | 28 | 28 | 0 / 0 | 0 / 0 | 0 / 0 |
| 48 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 49 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 50 | 19 | 19 | 19 | 19 | 0 / 0 | 0 / 0 | 0 / 0 |
| 51 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 52 | 21 | 21 | 21 | 20 | 1 / 1 | 1 / 1 | 1 / 0 |
| 53 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 54 | 29 | 30 | 30 | 29 | 1 / 0 | 0 / 0 | 1 / 0 |
| 55 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 56 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 57 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 58 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 59 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 60 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 61 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 62 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 63 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 64 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 65 | 27 | 27 | 27 | 27 | 0 / 0 | 0 / 0 | 0 / 0 |
| 66 | 21 | 21 | 21 | 21 | 0 / 0 | 0 / 0 | 0 / 0 |
| 67 | 27 | 27 | 27 | 28 | 0 / 0 | 0 / 0 | 0 / 1 |
| 68 | 27 | 27 | 27 | 27 | 0 / 0 | 0 / 0 | 0 / 0 |
| 69 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 70 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 71 | 24 | 24 | 24 | 24 | 0 / 0 | 0 / 0 | 0 / 0 |
| 72 | 27 | 27 | 27 | 27 | 0 / 0 | 0 / 0 | 0 / 0 |
| 73 | 29 | 29 | 28 | 29 | 0 / 1 | 0 / 1 | 0 / 1 |
| 74 | 30 | 30 | 29 | 30 | 0 / 1 | 0 / 1 | 0 / 1 |
| 75 | 23 | 23 | 23 | 24 | 0 / 0 | 0 / 0 | 0 / 1 |
| 76 | 29 | 28 | 29 | 29 | 0 / 0 | 1 / 0 | 0 / 0 |
| 77 | 23 | 23 | 24 | 22 | 1 / 0 | 2 / 1 | 2 / 0 |
| 78 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 79 | 26 | 26 | 26 | 26 | 0 / 0 | 1 / 1 | 0 / 0 |
| 80 | 27 | 27 | 26 | 27 | 0 / 1 | 0 / 1 | 0 / 1 |
| 81 | 24 | 22 | 23 | 24 | 0 / 1 | 1 / 0 | 0 / 1 |
| 82 | 27 | 27 | 27 | 27 | 0 / 0 | 0 / 0 | 0 / 0 |
| 83 | 21 | 20 | 21 | 20 | 0 / 0 | 1 / 0 | 1 / 0 |
| 84 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 85 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 86 | 29 | 30 | 30 | 30 | 1 / 0 | 0 / 0 | 0 / 0 |
| 87 | 24 | 24 | 24 | 24 | 0 / 0 | 0 / 0 | 0 / 0 |
| 88 | 24 | 23 | 23 | 23 | 0 / 1 | 1 / 1 | 0 / 0 |
| 89 | 21 | 15 | 19 | 16 | 0 / 2 | 4 / 0 | 3 / 0 |
| 90 | 27 | 28 | 27 | 27 | 0 / 0 | 0 / 1 | 0 / 0 |
| 91 | 28 | 28 | 28 | 28 | 0 / 0 | 0 / 0 | 0 / 0 |
| 92 | 24 | 25 | 25 | 25 | 1 / 0 | 0 / 0 | 0 / 0 |
| 93 | 29 | 28 | 29 | 29 | 0 / 0 | 1 / 0 | 0 / 0 |
| 94 | 28 | 28 | 28 | 29 | 0 / 0 | 0 / 0 | 0 / 1 |
| 95 | 24 | 24 | 24 | 24 | 0 / 0 | 0 / 0 | 0 / 0 |
| 96 | 22 | 22 | 22 | 23 | 1 / 1 | 1 / 1 | 0 / 1 |
| 97 | 28 | 27 | 25 | 27 | 0 / 3 | 0 / 2 | 1 / 3 |
| 98 | 28 | 29 | 29 | 29 | 1 / 0 | 0 / 0 | 0 / 0 |
| 99 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |
| 100 | 21 | 21 | 21 | 21 | 0 / 0 | 0 / 0 | 0 / 0 |
| 101 | 30 | 30 | 30 | 30 | 0 / 0 | 0 / 0 | 0 / 0 |

[Full final report and limitations](PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md) · [Main terminal audit](../../outputs/preservation/teaching_normalized_study_56653769_20261019_retain4fix1/payload/run/main-terminal-audit.json) · [native assessment](../../outputs/preservation/teaching_normalized_study_56653769_20261019_retain4fix1/payload/run/run/study/assessment.json) · [custody proof](../../outputs/preservation/teaching_normalized_study_56653769_20261019_retain4fix1/custody-proof.json)

20 October 06:15 UTC: all 12 fixed endpoints are verified complete after cubic43;
original random-only cost continuations are active. Evidence: release4/
cubic43-milestone.json. This milestone performed no class-wise metric reduction:
the 102 class rows below remain historical. Full prediction/metric/continuation/
scientific audits remain open; Flowers remains development evidence.

20 October 04:52 UTC:11/12 fixed endpoints complete after nested43 verification;
cubic43 is active. Evidence: release4/nested43-milestone.json. This milestone
performed no class-wise metric reduction: the102class rows below remain historical.
Full prediction/metric/continuation/scientific audits remain open; Flowers remains
development evidence.

20 October 03:11 UTC:10/12 fixed endpoints complete after additive43 verification;
nested43 is active. Evidence: release4/additive43-milestone.json. This milestone
performed no class-wise metric reduction: the102class rows below remain historical.
Full prediction/metric/continuation/scientific audits remain open; Flowers remains
development evidence.

20 October 01:41 UTC:9/12 fixed endpoints complete after random43 verification;
additive43 is active. Evidence: release4/random43-milestone.json. This milestone
performed no class-wise metric reduction: the102class rows below remain historical.
Full prediction/metric/continuation/scientific audits remain open; Flowers remains
development evidence.

20 October 00:27 UTC:8/12 fixed endpoints complete after cubic29 verification;
random43 is active. Evidence: release4/cubic29-milestone.json. This milestone
performed no class-wise metric reduction: the102class rows below remain historical.
Full prediction/metric/continuation/scientific audits remain open; Flowers remains
development evidence.

19 October 22:57 UTC:7/12 fixed endpoints complete after nested29 verification;
cubic29 is active. Evidence: release4/nested29-milestone.json. This milestone
performed no class-wise metric reduction: the102class rows below remain historical.
Full prediction/metric/continuation/scientific audits remain open; Flowers remains
development evidence.

19 October 21:22 UTC:6/12 fixed endpoints are complete after additive29 verification;
nested29 is active. Evidence: release4/additive29-milestone.json. This milestone
performed no class-wise metric reduction: the102class rows below remain historical.
Full prediction/metric/continuation/scientific audits remain open; Flowers development
continues to be development evidence.

19 October 19:54 UTC:5/12 fixed endpoints are complete after the random29 endpoint
milestone; additive29 is active. Evidence: release4/random29-milestone.json. No new
class-wise metric reduction was performed at this milestone: the102class rows below
remain historical, not new full-study findings. Prediction/metric/continuation and
scientific acceptance gates remain open; Flowers development is not new-task proof.

19 October18:39UTC: the reviewed operational recovery now runs on the same host.
All four completed seed17 learner/optimizer/fullstate/RNG endpoints were restored
and challenged on CUDA without replay; fresh random29 reached38/5100updates,
0newteacherforwards. Total fixed endpoints complete remains4/12. Engineering and
state-preservation gates passed; final measurement/selection/recognition/cost and
continuation audits remain open. This is no new novelty/new-task or Flowers
recognition-benefit claim; old failed random29CostBook stays unknown, not inferred.
Evidence:telemetry-gap-review/release4/{actual-startup,first-progress}.json.

19 October18:29UTC: reviewed monitor-stage and exact-worker cancellation repairs
passed their affected Linux engineering gates once; all generated workers reaped,
new small evidence copy byte/strictJSON verified. See telemetry-gap-review/release4/
linux-results/copy-proof.json. Study still4/12fixed/no newtraining; retained4/fresh8
await fresh actual admission and four native CUDA/fullstate/RNG challenges. This
adds no selection/recognition/novelty/new-task proof, does not close the unknown
failed random29CostBook, and changes neither the102classrows nor scientific gates.

19 October17:58UTC: controlled LinuxCPU-only cancellation experiments are new
ENGINEERING evidence only: wrapper-signalled modes ended-9at5s; exact worker-only
SIGINT allowed clean7s drain/parent0/allownedabsent. Their two unique small
source/log/summary copies are size/SHA/strictJSONverifiedonce; see telemetry-gap-
review/{timeout-signal-main-result,worker-signal-main-result}.md. Parallel isolated
recovery4/cancellation4/monitor4 remain undeployed and do not change science.
4/12fixed endpoints complete; failed random29partial4972 is not an audited exact
resume or closed failed CostBook. All102historicalclassrows, final scientific
hurdles and price-free cost distinctions remain unchanged; no selection/recognition/
novelty/new-task benefit, historicalsender or GPUfault is established. Flowers is
still development only. Next: proportional composed verification/independent
review and actual fresh admission, retaining all4completed without replay.


19 October17:23UTC: failure byte custody verifiedoff-instance; all102historical
classrows unchanged.4/12fixed endpoints and incomplete random29 do not supply an
audited complete all-arm/seed classcomparison. Generated diagnostic evidence is
operational, not recognition/selection/cost/novelty/newtask proof. Sciencegates open.

19 October16:54UTC: optimized study failed with4/12fixed endpoints and incomplete
random29(4972/5100). All102historical class rows remain unchanged; no new audited
all-arm/seed prediction/class comparison is supplied. Operational telemetry
failure is not novelty/new-task evidence or a recognition/selection/cost outcome.
Full scientific/continuation/custody gates remain pending.

19 October15:44UTC: cubic17 completes the fourth optimized fixed endpoint;
all seed17 arms have reached their fixed endpoints and random29 is training.
All102historical class rows remain unchanged. Audited all-arm/seed prediction and
class comparisons await the full scientific checks; recognition/selection/cost
and novelty gates remain open.

19 October14:11UTC: nested17 completes the third optimized fixed endpoint and
cubic17 is training. All102historical class rows remain unchanged. An audited
all-arm/seed prediction and class comparison awaits the full scientific checks;
recognition/selection/cost and novelty gates remain open.

19 October12:39UTC: additive17 is the second completed optimized fixed endpoint
alongside retained random17; nested17 is active. This bounded endpoint milestone
does not supply an audited all-arm class comparison. All102historical rows remain
unchanged; recognition/selection/cost and novelty claims await the complete audits.

19 October11:03UTC: outputfix2 is actively training after operational repair,
with retained random17 native-verified and additive17 at45updates. This supplies
no new audited all-arm predictions or class comparison. All102 historical rows
remain unchanged; measurement/selection/recognition/cost and novelty gates stay open.

19 October10:43UTC: telemetryfix1 is failed at additive17 step4516 and its backup
is verified. The tested file-monitor repair adds no predictions or class results.
All102 historical rows remain unchanged; only original random17 is a completed
optimized fixed endpoint. Full scientific comparison and claim gates remain open.

19 October08:48UTC recovery addendum: the repaired selective recovery is active,
with completed random17 native-verified for reuse and restarted additive17 at
188updates/epoch3. This operational milestone provides no new audited all-arm
prediction or class comparison. All102 historical class rows and claim limits
remain unchanged; final recognition/selection/cost hurdles are still pending.

19 October08:11UTC terminal addendum: the new study ended during additive17;
only random17 reached its fixed endpoint. Failurecustody is complete, but no
new complete all-arm/class comparison exists. All102historical rows below remain
unchanged; the partial optimized attempt does not establish recognition gains,
new task/novelty or the scientific acceptance hurdles. See the
[failure report](PHASE_II_TEACHING_NORMALIZED_STUDY_FAILURE_20261019.md).

19 October06:45UTC partial-execution addendum: random-17 completed the first of
12 normalized-cache trajectories, while additive-17 had only reached
epoch1/update64 and the whole study had no terminal summary or custody. No
recognition metric or per-class prediction was supplied for this update.
Therefore the completed trajectory is not inserted into the historical102-class
table, cannot be extrapolated to the remaining11 arms, and establishes neither the full
scientific hurdle nor a novelty/class-result claim. All rows below remain the
historical seed-17 evidence already documented.

19 October05:34UTC Main release update: optimized12 sequence23375 is active after
actual engineering/dual-custody/benefit/resource gates. Random17 real CUDA updates
are not complete endpoints or class-result additions. All102 historical class
rows below remain unchanged pending audited final scientific outputs.

19 October native-timing addendum: the normalized preparation check completed
its exact37 accepted-prefix plus nine fresh cases (46 accepted/47 physical), with
20 exact engineering comparisons,46 checkpoint readbacks and180 passing CUDA
audits. Its price-free assessment supports an ordinary-path preparation model;
it does not produce validation predictions, fixed endpoints or a whole-study
completion result. The original failed physical case38 remains failed/excluded,
and neither closeout custody nor the twelve-trajectory study is claimed started
here. Therefore all102 class rows, seed coverage and recognition conclusions
below remain unchanged.

19 October local-fix addendum: the normalized-preparation candidate and tiny
generated12-study fixture add no real class observations, seed endpoints,
recognition gains or cost-matched contrasts. All102historical rows below stay
unchanged. Actual new-host native engineering validation and complete audited
scientific trajectories are still required; local readiness is not a result.

19 October02:47Shanghai: the new12-run attempt was cancelled at random17step1964,
before its60-epoch endpoint; all partial work is preserved and56556307 is stopped.
This adds no class-result row, seed29/43 endpoint, recognition gain or completed
cost-matched contrast. Local preparation-cache tests are engineering fixtures,
not new observations for these102classes. Historical rows below stay unchanged.

17 October 2026 · Seed 17 only; fixed epoch 60

18 October18:07UTC: the Initiator accepts uncertain runtime for an unchanged
twelve-run study after the completed correctness/CUDA checks. This admission
decision adds no endpoint or class row. All102rows below remain the historical
seed17 observations until new trajectories and final audits actually complete.
[Engineering evidence and admission limits](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

18 October17:29UTC: all176 engineering checks and all20 exact comparisons are
complete and preserved. They add no fixed endpoint or class-result row. The102
rows below remain historical seed17 results; seeds29/43 and a new optimized
twelve-run study are still absent. The timing-forecast admission gate remains
unmet. [Current engineering evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

18 October15:50UTC: the latest56556307 engineering check ended incomplete at
170/176; it adds no endpoint or class-result row. All102rows remain historical
seed17 values. The GPU is retained; failure custody is pending, not study success.
[Engineering evidence](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

18October09:35UTC VM-closeout addendum: no new model/image/recognition work
occurred. The Linux/CUDA ownership fixtures do not add any of the102class rows
or replace missing seeds29/43. Both laterGPU instances are nowStopped after
verifiedpreservation; older running-state notes below are historical.
[Engineering evidence and limits](PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md).

Later18October retained-host addendum: instance56505236's failed engineering
check and approved repair/revalidation add no endpoint or class-result row.
All102rows remain unchanged; no fixture or missing seed is substituted. This
GPU remains running. See the [retained-host report](PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md).

18 October engineering-check addendum: the corrected CUDA equivalence check
produced no new fixed endpoint or class-result row. All102rows below remain the
original seed-17results; validation fixtures are not substituted for missing
seeds29/43. Timing validation failed, evidence was preserved and the GPU stopped.
See [the corrected-check report](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md).

Each policy cell is the number correct out of the **same ten validation photographs**. Class indices are frozen zero-based labels 0–101 (publisher class number = index + 1). R/A/I/C mean random/additive/nested/cubic. No class names are inferred from image appearance.

Pair columns are **I corrections / I regressions** versus each control. A correction is I correct/control wrong; a regression is the reverse. Both counts are retained even when net class recall ties. These are descriptive single-seed differences, not 102 confirmed effects, biological explanations or label adjudications.

| Class index | R /10 | A /10 | I /10 | C /10 | I vs R corrections / regressions | I vs A | I vs C |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 1 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 2 | 8 | 8 | 8 | 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| 3 | 3 | 3 | 3 | 4 | 0 / 0 | 0 / 0 | 0 / 1 |
| 4 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 5 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 6 | 9 | 10 | 9 | 9 | 0 / 0 | 0 / 1 | 0 / 0 |
| 7 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 8 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 9 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 10 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 11 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 12 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 13 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 14 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 15 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 16 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 17 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 18 | 9 | 10 | 9 | 10 | 0 / 0 | 0 / 1 | 0 / 1 |
| 19 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 20 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 21 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 22 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 23 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 24 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 25 | 6 | 6 | 6 | 6 | 0 / 0 | 0 / 0 | 0 / 0 |
| 26 | 10 | 9 | 9 | 9 | 0 / 1 | 0 / 0 | 0 / 0 |
| 27 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 28 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 29 | 8 | 8 | 8 | 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| 30 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 31 | 10 | 9 | 9 | 9 | 0 / 1 | 0 / 0 | 0 / 0 |
| 32 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 33 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 34 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 35 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 36 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 37 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 38 | 8 | 8 | 8 | 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| 39 | 9 | 8 | 9 | 9 | 0 / 0 | 1 / 0 | 0 / 0 |
| 40 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 41 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 42 | 6 | 6 | 6 | 6 | 0 / 0 | 0 / 0 | 0 / 0 |
| 43 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 44 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 45 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 46 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 47 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 48 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 49 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 50 | 6 | 6 | 6 | 6 | 0 / 0 | 0 / 0 | 0 / 0 |
| 51 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 52 | 7 | 7 | 6 | 6 | 0 / 1 | 0 / 1 | 0 / 0 |
| 53 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 54 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 55 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 56 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 57 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 58 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 59 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 60 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 61 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 62 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 63 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 64 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 65 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 66 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 67 | 9 | 9 | 9 | 10 | 0 / 0 | 0 / 0 | 0 / 1 |
| 68 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 69 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 70 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 71 | 8 | 8 | 8 | 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| 72 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 73 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 74 | 10 | 10 | 9 | 10 | 0 / 1 | 0 / 1 | 0 / 1 |
| 75 | 8 | 8 | 8 | 9 | 0 / 0 | 0 / 0 | 0 / 1 |
| 76 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 77 | 8 | 7 | 8 | 7 | 0 / 0 | 1 / 0 | 1 / 0 |
| 78 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 79 | 9 | 10 | 9 | 9 | 0 / 0 | 0 / 1 | 0 / 0 |
| 80 | 9 | 9 | 8 | 9 | 0 / 1 | 0 / 1 | 0 / 1 |
| 81 | 8 | 7 | 8 | 8 | 0 / 0 | 1 / 0 | 0 / 0 |
| 82 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 83 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 84 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 85 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 86 | 9 | 10 | 10 | 10 | 1 / 0 | 0 / 0 | 0 / 0 |
| 87 | 8 | 8 | 8 | 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| 88 | 8 | 8 | 7 | 7 | 0 / 1 | 0 / 1 | 0 / 0 |
| 89 | 6 | 4 | 6 | 4 | 0 / 0 | 2 / 0 | 2 / 0 |
| 90 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 91 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 92 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 93 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 94 | 9 | 9 | 9 | 10 | 0 / 0 | 0 / 0 | 0 / 1 |
| 95 | 8 | 8 | 8 | 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| 96 | 8 | 8 | 7 | 8 | 0 / 1 | 0 / 1 | 0 / 1 |
| 97 | 9 | 9 | 9 | 9 | 0 / 0 | 0 / 0 | 0 / 0 |
| 98 | 9 | 10 | 10 | 10 | 1 / 0 | 0 / 0 | 0 / 0 |
| 99 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| 100 | 7 | 7 | 7 | 7 | 0 / 0 | 0 / 0 | 0 / 0 |
| 101 | 10 | 10 | 10 | 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| Total /1,020 | 928 | 926 | 923 | 928 | 2 / 7 | 5 / 8 | 3 / 8 |

Class net comparisons: I versus R improves 2, worsens 7, ties 93; versus A improves 4, worsens 8, ties 90; versus C improves 2, worsens 8, ties 92 classes.

The resulting overall differences are −0.4902, −0.2941 and −0.4902 percentage points, respectively. Seeds 29 and 43 have no comparable fixed endpoints; no entries or confidence intervals are filled in for them. Partial random-29 learning curves are separate in [findings](PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md).

Evidence: [exact class counts, paired photo IDs and all saved curves](../../outputs/phase_ii/pilot_56353164_20261017/partial-json-analysis.json), derived from the verified archive's four `predictions-60.json` files by the [stdlib-only reducer](../../outputs/phase_ii/pilot_56353164_20261017/report_json.py). Every class support is ten, class totals reconcile to endpoint accuracy/macro recall, and paired corrections minus regressions reconcile to the endpoint count differences. No real image/model execution occurred locally.

Rubric: complete evaluation, harms/discussion and reproducibility. Assumptions and limitations: development validation, one completed seed, no multiplicity-adjusted per-class claims, no independent test or novelty inference. Main arithmetic self-review, not independent-person acceptance. Files changed: this new appendix and linked report/evidence artifacts; original predictions unchanged. Next handoff: human review alongside [methods](PHASE_II_TEACHING_POLICY_PILOT_METHODS.md), not another experiment.

18 October retained-host addendum: the later 56505236 engineering check failed
in procfs exit monitoring after 147 accepted/148 written cases. It creates no new
fixed scientific endpoint, seed replication, class prediction or confidence
interval. All 102 class rows and totals above remain unchanged. Exactness and
CUDA check receipts must not be substituted for recognition results. See the
[retained-check report](PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md); the GPU
remains running, while repair/revalidation and study release are held pending
the material human decision.
