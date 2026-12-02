# Phase II Adaptive Teaching Policy — Specs, Design Review & Core Readiness Archive

Consolidated proposal review, v1/v2 policy contracts, and implementation readiness records for Phase II teaching-policy experiments.

Merged from **5** unpinned intermediate research documents (full text preserved losslessly; SHA256-pinned primary findings remain unchanged at `docs/research/`).

## Contents

- [PHASE_II_TEACHING_POLICY_REVIEW.md — Phase II proposal review: Learning Which Views Teach](#phase_ii_teaching_policy_reviewmd-phase-ii-proposal-review-learning-which-views-teach)
- [PHASE_II_TEACHING_POLICY_SPEC.md — Phase II teaching-policy source specification v1](#phase_ii_teaching_policy_specmd-phase-ii-teaching-policy-source-specification-v1)
- [PHASE_II_TEACHING_POLICY_CORE_READINESS.md — Phase II teaching-policy core: implementation and verification](#phase_ii_teaching_policy_core_readinessmd-phase-ii-teaching-policy-core-implementation-and-verification)
- [PHASE_II_TEACHING_POLICY_V2_SPEC.md — Phase II teaching-policy v2 — correction contract](#phase_ii_teaching_policy_v2_specmd-phase-ii-teaching-policy-v2-correction-contract)
- [PHASE_II_TEACHING_POLICY_V2_READINESS.md — The controller and measurement repairs are verified; the image pilot is not released](#phase_ii_teaching_policy_v2_readinessmd-the-controller-and-measurement-repairs-are-verified-the-image-pilot-is-not-released)

---

## PHASE_II_TEACHING_POLICY_REVIEW.md — Phase II proposal review: Learning Which Views Teach

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_REVIEW.md`

## Phase II proposal review: Learning Which Views Teach

17 October 2026 · Main Supervisor · Research design review

### Decision and current status

The proposed direction is worth developing: test whether a training-only policy can select teacher-supervised view sets that improve a student's subsequent recognition. Preserve the completed Flowers study as Phase I and its measured contribution to the project. Its results do not establish algorithmic originality, and the proposed Phase II method has no measured result yet.

This review accepts the ambitious research question while identifying the work needed to turn it into a defensible experiment. Full-backbone training, a 200-epoch main schedule, Compact and a larger student, and additional fine-grained datasets are reasonable proposed components. Their value depends on matched controls and a specified learning rule. The 400-epoch extension and larger accelerator configurations remain contingent on development evidence and profiling.

**The immediate milestone is a precise, generated-testable teaching-policy design. This document is a review and proposed design direction, not a runnable package or an execution release.** No dataset/model acquisition, real-image processing, native model work, GPU operation, new rental or scientific run occurred in this review.

Source proposal: the Initiator's [pasted Phase II recommendation](/Users/virayatta/.codex/attachments/cc4d021a-6211-4987-a43d-34c8c4755339/Pasted%20text.txt). The current assessment incorporates the completed [research review](FLOWERS102_RESEARCH_REVIEW.md) and direct primary-source checks listed below. Main remains accountable; persistent A/B/C remain on hold.

### 1. Phase I is complete and remains intact

| Final-test condition | Mean macro recall (%) | Mean overall accuracy (%) |
| --- | ---: | ---: |
| A — ordinary distillation | 86.8187 | 84.8322 |
| B — view-matched distillation | 91.2143 | 88.9792 |
| C — relative transfer | 91.6900 | 89.4292 |
| D — disrupted relative control | 91.5136 | 89.3804 |

C−B is +0.4756 macro-recall percentage points, with the frozen 98.75% conditional interval [+0.1001, +0.8439]. C−D is +0.1764 points, with interval [−0.0692, +0.4194]; the pairing-specific explanation remains unresolved. These are completed results, not a reason to adjust the control until a desired outcome appears. All seeds, harms and overlap populations remain in the [final findings](FLOWERS102_FINAL_TEST_FINDINGS.md), [methods](FLOWERS102_FINAL_TEST_METHODS.md) and [classes](FLOWERS102_FINAL_TEST_CLASSES.md).

Flowers' test is now exposed. Phase II results on that population would be exploratory extensions. Changing the training scheme does not make the same test untouched again.

### 2. The most important changes to the proposal

| Issue | Review finding | Required design response |
| --- | --- | --- |
| Novelty | Learning from student feedback and post-update performance is established; the proposal omits a particularly close augmentation method | Include MetaAugment and compare actual optimization, information and selection rules |
| Set complementarity | The proposed one-step SGD utility is additive across independent view losses at leading order | Compare an additive predictor with a set-interaction predictor under the same feedback and search budget |
| Probe meaning | Different photographs in the current episode may already have trained both teacher and student | Describe rotating Q as training feedback, never as independent generalization evidence |
| Credit assignment | A utility measured after changing all view sets in a minibatch is a joint minibatch outcome | Do not label every individual image's selected set with that outcome as if its isolated utility had been observed |
| Probe contamination | Temporary forwards can alter buffers, random streams and optimizer state without changing parameter values | Fork and verify the full relevant state, not only model weights |
| Teacher transfer | A Flowers classifier cannot provide Aircraft or CUB class targets | Fit and validate a separate task head using each task's allowed training population |
| Stronger training | A longer schedule and full-backbone updates may explain a gain on their own | Train principal controls under the same recipe and give them comparable selection opportunities |
| Dataset confirmation | CUB lacks an official validation split; public test labels may ship in the download | Freeze development partitions and enforce label access in the actual package |
| Resource needs | Candidate scoring and temporary updates can dominate cost; 80 GB is not an established minimum | Measure the complete loop, then choose hardware and execution bounds |

### 3. Closest literature and what it actually changes

This is a focused primary-source check, not an exhaustive novelty certification. No claim that a matching method cannot exist follows from this search.

| Source | Verified overlap | Consequence for this proposal |
| --- | --- | --- |
| [Learning to Teach, ICLR 2018](https://www.microsoft.com/en-us/research/publication/learning-to-teach/) | A teaching strategy uses learner feedback to choose how to teach | Student-conditioned teaching is an established umbrella |
| [Learning to Reweight Examples, ICML 2018](https://proceedings.mlr.press/v80/ren18a/ren18a.pdf) | Example weighting uses the effect of a temporary learning step on a separate labeled batch; the analysis connects this to gradient directions | The utility's first-order form needs comparison with gradient-based weighting |
| [MetaAugment, AAAI 2021](https://arxiv.org/pdf/2012.12076) | Sample-aware augmentation weights are learned through temporary learner updates and performance on another batch; a sampler evolves with the policy | Add this missing close comparator. A frozen teacher and discrete crop sets are differences to test, not sufficient novelty by themselves |
| [MetaDistil, ACL 2022](https://aclanthology.org/2022.acl-long.485.pdf) | A copied student is updated and evaluated on a quiz set to adapt its teacher | Here the proposed controller changes view selection while the teacher stays frozen. The temporary-update/quiz idea already exists |
| [TeachAugment, CVPR 2022](https://arxiv.org/abs/2202.12513) | Augmentations challenge the learner while remaining recognizable to a teacher | Teacher-constrained difficulty is a relevant simpler selection signal |
| [Scale Decoupled Distillation, CVPR 2024](https://arxiv.org/html/2403.13512v1) | Local/global logit transfer distinguishes consistent and complementary knowledge | It is a relevant distillation control; its local outputs cannot automatically be treated as our independently encoded crops |
| [TGDA, 2025 preprint](https://arxiv.org/html/2507.12157v1) | A specialized teacher's part-attention augmentation supports distillation of students trained from scratch; reported student training uses 800 epochs | A generic frozen DINO teacher lacks that trained part-attention component. A common-teacher adaptation must be labeled and its differences disclosed |

Inspection depth: MetaAugment's method and Algorithm 1, Ren et al.'s one-step formulation, MetaDistil's method/quiz-set discussion, and the SDD/TGDA method text were inspected. TeachAugment's abstract and [author repository](https://github.com/DensoITLab/TeachAugment), plus the Learning to Teach author publication record, support the narrower descriptions above. Some direct CVF requests failed; accessible author/arXiv versions were used. No repository implementation was run or verified.

MetaDistil explicitly reserves its quiz population from direct student training. Rotating teaching/probe roles is therefore a substantive departure from that implementation. It can use the training labels legitimately, but it should be assessed for weak or memorized feedback rather than presented as the same independence guarantee.

The candidate claim should be specific: **does modeling interactions among selected teaching views improve recognition beyond an additive policy that receives the same learner state and learning-progress feedback?** A positive result would still require a broader equation-and-code comparison before an originality claim.

### 4. A mathematical issue to settle before scaling

This section is Main's analytical derivation from the proposed equation; it is not a new empirical result or a claim copied from a paper.

Write the supervised loss as H and a fixed-size selected-view loss as:

\[
K_S(\theta)=\frac1k\sum_{j\in S}\ell_j(\theta),\qquad
g_S=\nabla H(\theta)+\frac{\lambda}{k}\sum_{j\in S}\nabla\ell_j(\theta).
\]

For the proposal's plain one-step update, \(\theta'_S=\theta-\eta g_S\). Using a common random-set reference R:

\[
U(S)=L_Q(\theta-\eta g_R)-L_Q(\theta-\eta g_S).
\]

With smooth loss, fixed state, fixed Q, fixed k and view gradients that do not themselves depend on the other selected views, a first-order expansion gives:

\[
U(S)=\eta\nabla L_Q(\theta)^\top(g_S-g_R)+O(\eta^2).
\]

The supervised gradient cancels. Consequently the set-dependent leading term is:

\[
\frac{\eta\lambda}{k}\sum_{j\in S}
\nabla L_Q(\theta)^\top\nabla\ell_j(\theta).
\]

At this approximation, selecting the best k views reduces to selecting their individual gradient-alignment scores. Calling the selector a set encoder does not change this objective.

Genuine interactions can enter at higher order:

\[
U(S)=\eta g_Q^\top(g_S-g_R)
+\frac{\eta^2}{2}
\left(g_R^\top H_Qg_R-g_S^\top H_Qg_S\right)
+O(\eta^3).
\]

The quadratic term contains cross-view contributions. Their existence does not establish positive complementarity, a useful signal above noise, or improved final recognition. Multiple update steps, joint forward operations and adaptive optimizer dynamics can also change the structure.

The derivation has limits. It assumes an additive view loss with fixed normalization and no set-dependent BatchNorm or other coupled forward behavior. AdamW's update map is not the stated SGD step. If the real learner uses AdamW, measure utility using a fork of its actual state and update map; treat the SGD derivation as a diagnostic approximation. Do not enlarge the virtual step merely to manufacture detectable interactions.

The random reference is constant across candidate sets within one episode. It helps interpretation and paired measurement but does not by itself change the ordering of those sets. Use the same reference outcome and common random choices for all sets compared within the episode.

### 5. A concrete first design to develop

#### What the first version should predict

Use a utility predictor trained on bounded temporary-update observations. This avoids making a long differentiable optimization trajectory the first implementation dependency.

Three implementation routes were considered:

| Route | Advantage | Main cost or limitation |
| --- | --- | --- |
| Utility regression from temporary updates — recommended first | Explicit observed targets; finite-state replay is inspectable; candidate sets are discrete | Noisy and potentially stale labels; must control search and feedback cost |
| Differentiation through temporary updates | Direct optimization of the post-update loss | Higher memory cost, sensitive state handling and possible mismatch between relaxed and discrete selection |
| Bandit or reinforcement-learning policy | Can represent sequential choices and delayed feedback | Higher variance and difficult attribution with a small labeled population |

The first comparison uses two predictors trained on exactly the same recorded episodes:

\[
\hat U_{\mathrm{add}}(S,z)=b(z)+\frac1k\sum_{j\in S}a_\phi(x_j,z)
\]

and

\[
\hat U_{\mathrm{set}}(S,z)=
\hat U_{\mathrm{add}}(S,z)
+\frac{2}{k(k-1)}\sum_{i<j;\,i,j\in S}
h_\psi(x_i,x_j,z).
\]

Here \(x_j\) contains view geometry and permitted teacher/student descriptors; z summarizes the current learner and teaching episode. The interaction term is symmetric in its two views. This is an interpretable pairwise candidate, not a new algorithm claim or a promise that pairwise interactions suffice.

Give the additive control a comparable parameter/tuning budget. Both predictors receive the same information, targets and candidate-set menu. Otherwise a difference can arise from capacity, feedback volume or search rather than interaction modeling. Measure ranking quality on held-out training episodes and actual recognition on development data; predictor regression accuracy alone is insufficient.

#### Views and deployment

A proposed engineering starting point is 16 candidate detail views and k=4 selected details per photograph, plus the ordinary overview. These numbers are draft implementation choices, not frozen scientific settings. There are 1,820 possible four-view sets; a bounded common menu avoids requiring all 1,820 virtual updates.

Use the same automatically generated pool and candidate distribution for the random, additive and interaction-policy controls. Include context-preserving regions and random positions/scales. Define crop coordinates, clipping, interpolation, orientation and random seeds before any real run.

Keep Compact's ten-view recognition path and hard-label objective fixed within the new comparison. Selected candidate views supply an additional training loss through shared student parameters. This makes the intended unchanged deployment cost concrete. It also means recognition views and selected teaching views both cost training work and must be counted.

The historical nine-detail relative recipe remains a separate reference. If adapted to four selected details under the new recipe, label that as an adaptation. Do not call it an exact rerun or imply its information and compute match a historical nine-detail implementation.

#### One feedback episode

1. Select teaching photographs M and group-disjoint probe photographs Q from the permitted training pool.
2. Generate candidate views and obtain their actual frozen-teacher outputs. Match teacher/student geometry; do not substitute the whole-image target.
3. Snapshot the live student's parameters, buffers, optimizer, scheduler, mixed-precision scaler and random state.
4. For an initial unambiguous target, vary one anchor photograph's selected set while holding the other teaching photographs and their views fixed. Every compared fork starts from the same snapshot.
5. Run one declared temporary update per candidate/reference set and score Q with a fixed inference procedure.
6. Record the difference in Q loss, its episode identity and complete cost. The target belongs to that anchor set conditional on the fixed teaching batch.
7. Train the additive and interaction predictors from the same episode records. Retain random exploration so the predictor cannot collect labels only for sets it already favors.
8. Perform the one real student update under the declared selection rule. Discard temporary branches and verify that they did not mutate live state.

Changing every image's set simultaneously instead yields a joint minibatch target. That is another valid formulation, but it cannot be silently assigned to individual sets. The implementation must choose and test one unit of credit.

The policy must use information available before the temporary outcome it predicts. No current Q labels, Q logits or measured utility may be handed to the selector as if they were deployable selection inputs. Q labels supervise the controller; they are part of training.

Rotating roles preserves access to scarce training images, but an image excluded from this update may have influenced earlier updates and the teacher head. This is a within-training learning-progress surrogate. Report this limitation explicitly.

### 6. The comparison that would resolve the research question

The proposed long-training baselines should be competent before interpreting a curriculum gain. Full-backbone optimization and a 200-epoch schedule can be used consistently across the main study; optimizer, warm-up, decay, augmentation and checkpoint selection need a finite, shared development budget. The current 20-epoch historical result remains a separate reference.

The minimum principal method family is:

| Condition | Purpose |
| --- | --- |
| Strong supervised student | Establish what the new student recipe achieves without teacher supervision |
| Strong ordinary KD | Measure standard teacher transfer under that recipe |
| Random-view matched KD | Isolate the benefit of access to the new view distribution |
| Additive utility policy | Learn individual-view usefulness using the same episode feedback |
| Interaction utility policy | Test whether modeling joint usefulness adds value |

Retain the existing relative-transfer recipe as a historical and, where feasible, explicitly adapted control. Include a relevant published augmentation/local-distillation comparison after its information and architecture interfaces are mapped. An adaptation must not inherit a published result or a reproduction claim.

Mechanism comparisons should include teacher-only selection, difficulty-based selection, learner-state removal or carefully disrupted state association, and a fixed curriculum replay. These may be restricted to a declared development subset. Compare the interaction policy against the additive policy first; if it fails there, the set-specific claim has failed even if both improve over random views.

Two cost comparisons answer different questions:

- Match real student updates, labeled population, selected views, augmentation access and checkpoint opportunities.
- Match measured total training cost, including teacher candidate inference, all student candidate-scoring forwards, temporary updates, Q evaluations, controller fitting and search. Allow an ordinary distillation comparator useful additional training within that budget.

Candidate policies must also share feedback and search budgets. A budget comparison must not silently omit teacher-head fitting, preprocessing, tuning or failed attempts. Record these separately so both marginal and complete research costs remain visible.

Use all declared seeds; do not replace failed seeds. Publish harms and class-level changes. A conditional photograph bootstrap for three fixed checkpoints does not capture all training and controller variability. Phase II must predeclare its seed-level reporting, primary contrasts, multiplicity treatment and any practical-effect threshold before outcome evaluation. Do not inherit Phase I's acceptance rule without checking whether it answers the new question.

### 7. Dataset and architecture expansion

**Flowers:** development and historical comparison. Its 1,020 training images remain the source of teacher-head fitting, student learning and rotating probe feedback in the proposed limited-label setup. Official validation can select declared settings; it cannot supply continual controller targets while retaining that evaluation role.

**Aircraft:** a useful proposed first external task. The [official source](https://www.robots.ox.ac.uk/~vgg/data/fgvc-aircraft/) specifies non-commercial research use, separate development/test metadata, mean class accuracy and removal of the bottom 20-pixel copyright banner. Use class labels only in the main comparison; do not silently add boxes. The older page's category/count description must be reconciled with the actual chosen release and [maintained loader](https://docs.pytorch.org/vision/stable/generated/torchvision.datasets.FGVCAircraft.html) during admission. No files or counts have been locally admitted in this review.

**CUB-200-2011:** proposed replication after the method is stable. The [official page](https://www.vision.caltech.edu/datasets/cub_200_2011/) declares 200 categories and 11,788 images, research/educational restrictions and potential ImageNet overlap. The [maintained dataset catalog](https://tensorflow.google.cn/datasets/catalog/caltech_birds2011) lists 5,994 train and 5,794 test images. Reserve a documented, class-stratified, group-aware development subset inside training; there is no official validation population in that split. Both controller teaching and probe episodes must exclude this reserved development subset. Part/attribute/box annotations are excluded from principal training and selection.

For both new tasks, verify bytes, splits, duplicates and known groups; document remaining unknown subjects and pretraining exposure. Shipping public test labels in an archive does not justify loading them into development. Each task requires a properly fitted task-specific teacher head and measured teacher usefulness. The Flowers head is not transferable across label spaces.

**Students:** retain Compact as the small deployment track. ConvNeXt-Tiny is a plausible second family: [Torchvision documents](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.convnext_tiny.html) 28,589,128 parameters for its standard classifier. The task-specific head changes this count. Fix the larger student's inference procedure within its own comparisons. Cross-family gains are broader system evidence, not an isolated policy effect.

Benchmark replication and policy transfer are separate claims. Retraining a controller on Aircraft and CUB tests whether the learning procedure works there; using the same frozen Flowers-trained controller without adaptation would test a stronger transfer claim and needs a separately defined compatible interface.

Freeze the external-task protocol before test outcomes. If an Aircraft test result changes the method, that result becomes development evidence for the revised version; a subsequently untouched population is required for new confirmation. Do not retune between two test datasets and describe both as confirmation of one unchanged design.

### 8. Compute: keep the ambition, measure the implementation

The proposal's arithmetic is correct: 1,020 × 200 × 16 = 3,264,000 candidate teacher-view evaluations per fit if all 16 are refreshed for every photograph every epoch. These are repeated transformed observations, not independent images. They exclude the overview if it is evaluated separately.

At batch size 12, a full 1,020-image pass is 85 real updates; 200 epochs give 17,000 real updates, ten times the historical 1,700. Temporary updates and probe evaluations are additional. If episode sampling changes full-pass exposure, these counts no longer apply automatically.

A live student plus sequential temporary forks can use far less memory than retaining many forks or differentiating through a long trajectory. Conversely, activations and full-backbone training can dominate parameter storage. Candidate teacher inference can be chunked; caching is valid only when the exact views, transformations and teacher are unchanged.

No measured requirement for an 80-GB accelerator or two GPUs exists yet. Profile peak allocated/reserved memory and sustained complete-step time on the selected implementation before choosing a rental. Larger memory may enable useful batching but does not establish better scientific evidence.

Storage planning must include admitted source images, weights, selected/last checkpoints, optimizer/controller/random states, view recipes, logits or cache policy, episode observations, predictions, logs and preservation copies. Avoid retaining every intermediate crop or activation. The prior 50-GB rental capacity is not a verified Phase II requirement or guarantee.

### 9. Completion criteria for the next preparation milestone

The next source-design milestone should deliver a separate versioned specification and implementation plan with these acceptance checks:

- One chosen update rule, unit of credit, candidate distribution, k, feedback cadence and controller objective.
- A train-only access contract for teaching, probes and task teacher heads; official development/test roles explicit.
- Generated checks for state rollback, common random comparisons, distinct image/group sets, crop correspondence, no forbidden split access and exact work accounting.
- A synthetic additive-utility case in which the interaction model has no artificial informational advantage, plus an interaction case that the additive family cannot express.
- One declared failure rule for noisy/unpredictive utility or no interaction-policy advantage; no automatic 400-epoch rescue.
- A fair matched-feedback additive control and equal-cost ordinary distillation comparison.
- Separate readiness statements for source correctness, real-input admission, native fit/profile and final evaluation. Generated success cannot establish recognition quality.
- Exact run inventory and bounded preservation/shutdown procedure only after profiling supplies useful resource estimates.

The first scientific pilot should resolve utility quality and additive-versus-interaction performance on development data. Broader architecture/dataset replication follows that result. This sequence retains the proposed programme's ambition while making each additional run answer a defined question.

### 10. Evidence, provenance and handoff

**Evidence:** Phase I numbers above are transcribed from the completed audited reports; no new predictions were generated. External descriptions are limited to the cited primary sources accessed on 17 October 2026. The Taylor expansion and proposed controls are Main's analysis, not a peer-reviewed novelty result.

**Assumptions and limits:** candidate teacher quality on new crops/tasks, policy utility predictability, interaction value, full-backbone recipe, native memory, throughput, dataset admission and final generalization remain unmeasured. Source access is not license clearance for other uses. This focused comparison does not certify originality.

**Rubric impact:** literature positioning, methodological clarity, technical reasoning, experimental validity, reproducibility and critical discussion. No grade, institutional approval, human authorship or independent-person acceptance is claimed.

**Files changed:** this new review and concise entries in current status, next actions, contribution matrix and weekly reports. Prior protocols, scientific code, models, custody records and result reports remain intact.

**Self-review:** checked numerical transcription, workload arithmetic, first-order assumptions, the distinction between rotating training probes and held-out evaluation, local links and actual source-inspection scope. This is Main self-review only.

**Next handoff:** Initiator review of this concrete Phase II direction and corrections. A/B/C remain on hold. This review does not itself launch implementation, data acquisition or paid execution. The next preparation deliverable is the specified policy/controls package; no further result is implied.

---

## PHASE_II_TEACHING_POLICY_SPEC.md — Phase II teaching-policy source specification v1

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_SPEC.md`

## Phase II teaching-policy source specification v1

17 October 2026 · Approved direction, source milestone only · Main owns implementation

### Claim and scope

Test whether modeling interactions among teaching views improves selection and recognition beyond a budget-matched additive policy. This version implements the finite episode, mathematical checks, shared-record predictor comparison and generated demonstration. It does not launch the 200-epoch image study. Phase I remains complete; Flowers test is exposed. The ambitious full-backbone programme and future task replication remain as recorded in [the review](PHASE_II_TEACHING_POLICY_REVIEW.md).

The Initiator's latest correction is controlling: pairwise network coefficients do not identify interactions. The mathematical deduction below is credited to the Initiator's supplied analysis; Main implements and verifies its consequences. No originality or empirical benefit follows.

### Frozen source contract

- Candidate pool: 16 stable view IDs; exactly 4 selected detail views. Compact's separate ten-view recognition path remains unchanged.
- One anchor photograph per feedback episode; all non-anchor teaching items, their view assignments, labels and ordering remain fixed.
- Teaching and probe records must have split=train and disjoint image and known-group IDs. Validation/test entries fail before any model call.
- One temporary step of the live AdamW optimizer using its existing moments, parameter groups and current learning rate. No virtual-rate multiplier. Unsupported optimizer families fail closed in this version.
- Snapshot/fork parameters, all registered buffers including nonpersistent buffers, gradients, named parameter flags, module modes, optimizer, scheduler, scaler, Python/NumPy/Torch CPU and available CUDA RNG streams, and explicitly registered generators. Temporary forks restore caller RNG and live state on success/failure. External hidden mutable objects are outside the adapter contract and prohibited.
- Probe uses model.eval() and inference_mode, with a fixed adapter-defined recognition procedure. Teacher outputs and controller features are detached and fixed for the episode.
- Source cadence: feedback after every 20 real student updates; one initial random-teaching epoch before policy use; 200 epochs is the intended matched programme. These are engineering defaults, frozen for this source version, not selected scientific optima. The generated demonstration uses finite generated episodes rather than running that schedule.
- Menu: one fixed-size contrast quartet, then a reference four-set and four additional sets sampled uniformly without replacement from the remaining four-sets. Nine unique sets total. Quartet sampling is uniform over stable IDs using an isolated deterministic episode RNG; both policies get the exact menu. The reference draw is conditional on excluding the quartet, not an independent draw with collisions silently dropped.
- Two common-random repeats per menu from the same live snapshot. Repeat seeds are declared, not chosen after outcomes. Every candidate uses the same repeat seed; both repeats are charged. Utility is reference probe loss minus candidate probe loss.
- Policy scores for all nine sets are sealed before outcomes are observed. Lexicographically smallest sorted view-ID tuple wins exact ties. Current episode observations may enter fitting only after the real selection/update they inform has committed. `Observation.record` remains unavailable until `commit` applies the sealed selection to the same learner snapshot and batch. Failure restores state and does not release feedback or silently retry. This is an API ordering guard, not a security boundary against hostile Python. The core does not autonomously run a real-image student queue.
- All candidate features and episode state are computed before selection and immutable across the menu. Features may depend on the full pool, but cannot depend on the selected subset or current probe outcome.
- Offline partitioning groups all records sharing a learner snapshot together, even across repeated probes. No row-wise split. Train/assessment populations must also have distinct episode IDs.
- Online policies own separate learner trajectories. Utility labels cannot be copied from another learner as if they were freshly measured for the current one.
- No new loss component, added run matrix or expanded dataset acquisition.

### Fixed-size observed interaction

For disjoint T,a,b,c,d, with |T|=k−2:

\[
\Delta_T=U(Tac)+U(Tbd)-U(Tad)-U(Tbc).
\]

Every additive constant and individual-view contribution cancels. Under the normalized pairwise predictor, h(i,j)=u_i+u_j contributes (2/k)Σu_i and is additive; shifting h by u_i+u_j and a_i by −2u_i leaves predicted utility unchanged.

The implementation reports observed Δ, each paired repeat and repeat spread. A tolerance check is a numerical diagnostic, not a significance test or a practical-effect threshold. No semantic complementarity follows merely from a nonzero Δ. The random reference cancels from the contrast. A zero sampled contrast does not establish global additivity.

### Predictors and fairness

Use utility regression with fixed features. The additive predictor computes an intercept and a mean of per-view terms. The interaction predictor appends symmetric, elementwise pair-product features averaged over unordered pairs. Both use ridge regression from identical episode records and a common deterministic search menu. For the initial transparent source comparator, the additive model receives extra per-view squared features to match feature-column count: [1, mean(x), mean(x²)] versus [1, mean(x), mean(x_i*x_j)]. The per-view features x include permitted episode state by fixed broadcasting. Each has 1+2d trainable coefficients, the same ridge value, solver and feedback.

This finite feature comparator is the first executable baseline, not a claim that these feature families are universally equally expressive or that a nonlinear controller has been implemented. A future learned feature extractor would be a versioned change. Ridge defaults to 1e−6 with an unpenalized intercept; no grid is run in this milestone. Candidate IDs/order are never learnable features.

Broadcast episode state alone contributes set-constant terms in this transparent feature design. Learner-dependent ranking requires explicitly declared learner-conditioned per-view features from the later adapter; this core does not claim to implement that native feature extraction. Both predictors must receive the identical fixed features.

An offline report includes regression error, chosen-set observed utility and regret relative to the best set in the recorded menu. The latter is a labeled offline diagnostic; it is not an automatic oracle policy. All measures use held-out snapshot groups. Online student recognition remains a separate unmeasured milestone.

### Work accounting

Count teacher-view observations, student candidate-view observations, recognition examples, temporary-step attempts/completions, probe-forward attempts/completions and examples, policy set scores, pair evaluations during fitting and prediction, regression rows, controller fits, real-step attempts/completions, menu constructions/enumerated sets and failure events. Count actual calls rather than infer missing work. Common precomputation is recorded once with ownership; comparisons disclose shared versus per-policy costs. The generated command's outer wall time includes construction, observations, real steps and fitting; per-episode time covers score sealing and temporary observations only. Failed episode work remains charged. Counters are not rolled back with model state. Native cost parity is not established by matching coefficient counts or menu size.

An adapter must obtain counted teacher/student observations through the ledger; an arbitrary external model callback cannot be audited for hidden work by this core. This limitation prevents claiming full native cost verification before the actual image adapter exists.

### Generated acceptance and boundaries

Generated cases must reject: nonadditive labels fitted exactly by an additive model, pair coefficients mistaken for evidence, set-conditioned additive inputs, current-feedback fitting before score sealing, leaked snapshot partitions, forbidden image/group splits, non-anchor mutation, duplicate IDs/sets and nonfinite outputs. They must verify candidate-order invariance, gauge equivalence, zero additive contrasts, nonzero known interactions, live-state restoration after success and exceptions, genuine optimizer-moment use and all counted work.

Real data, teacher/native image adapter, full training loop, native CUDA/scaler parity, exact long-run optimization recipe and cost/profile remain separate. No asset-loader or rental command is included. A generated-only command produces an inspectable JSON result; it cannot load user images or checkpoints.

Temporary snapshots must be taken at completed-step boundaries. The source step uses ordinary AdamW without gradient clipping/accumulation; a registered scheduler advances per step. Full scaler restoration includes internal per-optimizer stage bookkeeping, which ordinary `state_dict` omits. This is verified with enabled CPU scaling on PyTorch 2.11.0, not guaranteed on other runtimes. Registered tensor values, gradients, flags and modes are protected; structural mutation, external hooks and hidden callback state are prohibited. The actual image-training adapter must pass admission before this state contract is relied upon with real models.

### Provenance and handoff

Evidence: [review and checked prior work](PHASE_II_TEACHING_POLICY_REVIEW.md), plus the Initiator's fixed-size contrast and gauge deduction in the current request. Rubric: technical depth, experimental validity, reproducibility, critical discussion. Main self-review only; A/B/C hold. Files: new isolated source/tests and plan/readiness/records, without changes to Phase I code or results. Handoff: generated implementation evidence and explicit remaining native-study requirements.

---

## PHASE_II_TEACHING_POLICY_CORE_READINESS.md — Phase II teaching-policy core: implementation and verification

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_CORE_READINESS.md`

## Phase II teaching-policy core: implementation and verification

17 October 2026 · Main-only source milestone · Generated CPU checks only

### Outcome

The approved mathematical corrections are incorporated, and a finite additive-versus-interaction core is implemented. **35 generated tests pass.** The source can run isolated temporary AdamW updates, record anchor-set utilities and fixed-size contrasts, and compare two predictors on common records with whole-snapshot assessment splits.

This is **not a complete image-training package or a GPU-run release**. No real teaching utility, Phase II recognition gain or originality has been demonstrated. No photographs, pretrained models, checkpoints or feature files were loaded; no dataset acquisition, SSH/provider operation or accelerator work occurred. Phase I and the tomato demo remain unchanged.

Read the [source specification](PHASE_II_TEACHING_POLICY_SPEC.md) alongside the earlier [research review](PHASE_II_TEACHING_POLICY_REVIEW.md). The Initiator supplied the additive-equivalence deduction and fixed-size interaction contrast; Main implemented the checks and the finite source comparator. Neither selecting sets nor learning from student feedback is presented as novel.

### 1. What was built

The isolated source is at:

`/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification/experiments/teaching_policy/`

| Source | Responsibility |
| --- | --- |
| `core.py` | Stable set IDs, fixed-size contrasts, pair-score additive-equivalence residual, immutable features, nine-set menu, equal-width ridge predictors and grouped assessment |
| `episode.py` | Connected learner/AdamW/scheduler/scaler forks, train-only anchor/probe validation, pre-outcome score sealing, temporary outcomes, rollback and feedback release after the real update |
| `generated_check.py` | A finite executable demonstration using random tiny tensors and a small random model; observed-update and separate analytic comparisons |
| `README.md` | Reproduction commands, runtime, prohibited adapter behavior and remaining native boundary |
| `tests/teaching_policy/` | Three focused test modules containing 35 generated checks |

No earlier experiment module was modified. Source work reused the existing isolated worktree without a reset, merge, commit or push. Main remained accountable; persistent A/B/C stayed on hold. This is Main self-review, not independent-person acceptance.

### 2. How the mathematical controls work

The contrast is measured from four equal-sized **observed** utilities:

\[
\Delta_T=U(T\cup\{a,c\})+U(T\cup\{b,d\})-U(T\cup\{a,d\})-U(T\cup\{b,c\}).
\]

Constants and all individual-view terms cancel. The tests cover both two-view algebra and the actual four-view normalization. They also verify that replacing pair scores by `u_i + u_j`, with the corresponding `−2u_i` main-effect adjustment, leaves predictions unchanged. A nonzero pair coefficient is never treated as interaction evidence.

The first comparator is intentionally inspectable: additive `[1, mean(x), mean(x²)]` versus interaction `[1, mean(x), mean(x_i*x_j)]`. Both use the same fixed episode features, identical records, an unpenalized intercept and ridge `1e−6`, with equal coefficient counts. Squared per-view terms do not break additivity. Symmetric pair-product terms give the second model non-additive capacity, not proof of a useful mechanism.

Features are frozen before subset scoring. Full-pool context can be supplied, but selected-set attention cannot be hidden inside the additive features. Broadcast episode-state values alone add set-constant terms in this finite design; a later image adapter must supply declared learner-conditioned per-view features for state-dependent rankings. A learned neural controller has not been implemented.

### 3. Episode and feedback contract

Each source-v1 episode has 16 candidate IDs, four selected views and nine unique candidate sets. Four sets form the contrast. A reference and four alternatives are sampled without replacement from the remaining sets. Both policies see this same menu. Exact ties use the lexicographically first canonical set.

One anchor's views vary. All other teaching records and view assignments stay fixed. The probe must contain different image IDs and known group IDs, all from the permitted training split. Validation/test metadata is rejected before any adapter forward. Declared metadata is checked; actual dataset provenance/admission remains future adapter work.

Every candidate receives one step of the current AdamW optimizer, including its existing moments, parameter groups and learning rate. There is no virtual-rate multiplier or SGD substitution. A registered scheduler advances once per step; no clipping or gradient accumulation is silently added.

The fork copies the connected object graph and restores parameters, gradients, named flags, registered buffers including nonpersistent buffers, module modes, optimizer/defaults, scheduler, full scaler bookkeeping and relevant random streams. Python, NumPy, Torch CPU, already-initialized CUDA streams and explicitly registered generators are covered by the source contract. Only CPU paths were executed here. Snapshots must be taken at completed-step boundaries. Hidden callback state, structural mutation and side-effectful hooks are prohibited, not magically audited.

Policy scores are copied before the first temporary outcome. Two predeclared common-random repeats are made per set; utility is reference probe loss minus candidate probe loss. Each repeat's contrast and spread are retained. Feedback records are released through the public API only after the already-scored choice commits a real update to the unchanged snapshot and batch. Failed updates restore state, do not release feedback and cannot be implicitly retried. This ordering guard is not a security boundary against deliberately hostile Python.

Offline assessment keeps all records sharing a learner snapshot together. The generated collection is one common trajectory with cold-start decisions; **separate diverging online policy trajectories are not implemented by this demonstration**. Future online utilities must be measured on each policy's own student, not copied from a different trajectory.

### 4. Verification evidence

Executed in Python 3.11.15, NumPy 1.26.4, PyTorch 2.11.0 and pytest 8.4.1, CPU float64. No installation was needed. Tests were written before the corresponding interfaces; initial missing-interface failures were observed, followed by focused implementation and regression checks.

Final focused command:

```sh
python -B -m pytest --import-mode=importlib tests/teaching_policy -q
```

Observed result: **35 passed in 4.46 seconds**. This duration is a test-suite observation, not an image-training throughput measurement.

| Requirement | Verified generated behavior |
| --- | --- |
| Exactly additive utility | Balanced fixed-size contrasts cancel to numerical tolerance; both predictors fit a shared representable additive fixture |
| Additive-equivalent pair scores | Checker detects `u_i+u_j`; normalized four-view gauge shift preserves every tested set score |
| Known non-additivity | Nonzero contrast; additive predictor cannot exactly fit the complete constructed outcome table |
| Permutation and ties | Input order leaves scores and selected membership unchanged; exact ties follow the declared rule |
| Fixed features and credit | Immutable features/assignments; no anchor-dependent change to non-anchor assignments |
| Split isolation | Validation/test, overlapping image/group IDs, invalid anchor assignments and cross-learner snapshot identities rejected |
| Feedback timing | Pre-scores exist before adapter calls; public record access blocked before real commit |
| Actual optimizer | Copied live moments yield the same next step as a connected AdamW clone; optimizer history is not reset |
| State rollback | Success, forward failure, probe failure, real-step failure, parameter-flag mutation and nonpersistent-buffer mutation restore registered state and RNG |
| Scaler failure | An enabled CPU scaler's mid-step nonfinite-gradient failure is rolled back; the next valid update succeeds |
| Work and assessment | Attempts/completions, probes, teacher/candidate work, menu enumeration, policy scoring, fitting pairs and whole-snapshot splits checked |
| Executable boundary | JSON-only generated command works, repeats reproduce numerical records, native checkpoint argument rejected |

#### Defects found and repaired during development

1. Ordinary scaler `state_dict` omits its per-optimizer mid-step stage. An injected nonfinite gradient left that stage set to `UNSCALED`, causing a subsequent update to fail. Inspection of installed PyTorch source confirmed the cause. Full scaler bookkeeping is now copied/restored, with a regression test that actually takes the next step. This relies on runtime internals and needs fresh admission on a different runtime.
2. Optimizer checkpoint loading did not restore the separate `defaults` mapping after injected mutation. Defaults are now restored and included in the state digest.
3. Pair calculations during fitting and menu enumeration needed explicit counters, not only scoring counters. They are now included. Ledger counts still depend on adapters reporting their work honestly; native cost verification is pending.

### 5. Generated outcomes—not recognition results

The retained demonstration contains eight episodes, 144 temporary updates, 144 probe evaluations over 288 generated probe examples, 160 synthetic teacher-view observations, and 11 live updates (three initialization updates plus eight committed choices). It records 1,216 candidate-view observations and 310 recognition-fixture examples. Menu construction enumerates 14,560 four-sets across eight menus; each policy scores the same nine choices per episode. Shared observations are charged once, with later per-policy fitting/search costs recorded separately.

Both predictors fit the same 54 recorded candidate outcomes from six snapshots and are assessed on 18 outcomes from two held-out snapshots. Each has five coefficients in this fixture. These snapshots come from one tiny generated trajectory and are not independent task-level generalization evidence.

| Generated observed-update measure | Additive | Interaction |
| --- | ---: | ---: |
| Utility-prediction MSE | 6.968054752e−7 | 4.753674363e−7 |
| Mean selected utility | 0.000279604271 | 0.000199162165 |
| Mean regret within recorded menu | 0.000739999484 | 0.000820441590 |

The interaction predictor has lower regression error in this fixture but **worse selected utility and regret**. Nothing was changed to make it win. This directly illustrates why regression accuracy, lesson quality and classification must remain separate checks. It is not evidence against—or for—the method on flowers or other real tasks.

A separate analytic pair-product fixture gives interaction MSE `1.929189254e−15` versus additive MSE `0.0644903180`, confirming representational behavior when the truth is constructed to contain that interaction. Those labels are analytic, not measured optimizer outcomes.

Actual generated-update contrasts vary across the two common-random repeats. For example, episode e01 has `−0.000294891592` and `+0.000000831325`. Two repeats and a nonzero number do not establish statistical significance, material real-data interaction or semantic complementarity. Every menu utility, pre-score, repeat seed and contrast is retained in the JSON rather than filtered to favorable examples.

### 6. Evidence and reproduction files

- [Generated results and all episode rows](../../outputs/phase_ii/teaching_policy_core_20261017/generated-results.json)
- [Machine-readable test receipt](../../outputs/phase_ii/teaching_policy_core_20261017/tests.xml)
- [Source archive](../../outputs/phase_ii/teaching_policy_core_20261017/teaching-policy-core-v1.tar.gz)
- [Archive/member verification receipt](../../outputs/phase_ii/teaching_policy_core_20261017/package-verification.json)
- [Implementation plan](../superpowers/plans/2026-10-17-teaching-policy-core.md)

The archive contains source, tests, specification/review/readiness, the plan and generated evidence—not datasets, pretrained weights or runtime packages. Its inventory records exact payload counts, sizes and SHA256 values. The separate receipt records actual member readback and archive identity; the source tests do not substitute for that byte verification.

### 7. What remains before a real pilot

1. Implement the actual Compact/teacher image adapter without changing Compact's ten-view recognition procedure; define the selected-view loss, exact candidate geometry and learner-conditioned features. Generated MSE fixtures are not that implementation.
2. Freeze the full-backbone optimization recipe, 200-epoch schedule, feedback cadence and admitted train/probe grouping. The source defaults of one random warm-up epoch and feedback every 20 updates are engineering choices, not validated optima.
3. Implement separate online learners and the two budget comparisons: equal real training versus equal total training cost. Ordinary/view-matched controls must receive competent training and useful extra compute where the cost protocol permits it.
4. Profile the complete native path and measure repeat/common-random variation with a declared practical/noise criterion, without inflating the temporary learning rate. Only then choose hardware and a bounded pilot.
5. Preserve Flowers as Phase II development/history. Aircraft and later CUB need separate permitted teacher heads and frozen evaluation protocols; CUB needs an internal training-development split. Retraining a controller is not zero-shot transfer.

No extra architectural module, expanded experimental matrix, retraining, test tuning or GPU rental was started. The three gates remain: observed non-additivity; better selection than the matched additive policy; better recognition at declared cost. Success at one cannot substitute for another.

### Review, rubric and handoff

Rubric impact: technical depth, mathematical reasoning, experimental validity, reproducibility and critical discussion. Evidence status: generated implementation behavior verified; native performance, cost parity, mechanism and originality unestablished. Assumptions: correct declared metadata, pure/counting adapters, registered state at completed-step boundaries and the verified local runtime. Files changed: only the new isolated module/tests/README, specification/plan/readiness, generated evidence/packaging and compact project records. Historical Phase I result files were not edited.

Main's combined self-review traced the requested controls to the tests and checked the explicit boundaries above. No independent reviewer or institutional acceptance is claimed. Next handoff is the image-adapter/profiling milestone, not an accelerator recommendation or execution release. Human review remains required before academic submission.

---

## PHASE_II_TEACHING_POLICY_V2_SPEC.md — Phase II teaching-policy v2 — correction contract

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_V2_SPEC.md`

## Phase II teaching-policy v2 — correction contract

17 October 2026 · Approved source-only milestone · No native release

### Purpose and ownership

The Initiator approved the proposed v2 package following the completed native profile. Main implements the nested comparison and higher-precision probe measurement, verifies them on generated fixtures, and prepares the staged training protocol. A/B/C remain on hold. No replacement agents, GPU operation, acquisition, native image/model work or long-study release is included. The v1 core/profile and their preserved evidence remain immutable.

This specification fixes source behavior; the companion pilot protocol fixes a prospective study design for review. It does not claim a useful interaction, originality or recognition improvement. The [profile findings](PHASE_II_TEACHING_POLICY_PROFILE_FINDINGS.md) remain unchanged, including the unfavorable offline outcome.

### 1. Nested controllers

Use the same eight pre-outcome features and fixed-size menu as v1. Scale raw per-view features using only controller-fitting episodes, before computing polynomial or pair terms. The scaling population contains each candidate once per fitting episode, not once per occurrence in a selected set. Use population mean/std; replace zero std with1. Copy/freeze the resulting vectors. Assessment records never update scaling. All records from a snapshot group remain together.

For standardized feature x, m=mean(x), q=mean(x²), p=mean over unordered pairs(x_i⊙x_j), c=mean(x³):

| Controller | Design | Width for8 features |
| --- | --- | ---: |
| Additive | [1,m,q] | 17 |
| Nested | [1,m,q,p] | 25 |
| Cubic additive | [1,m,q,c] | 25 |

Shared blocks have the same order and scaler. Setting the nested pair coefficients to zero reproduces an arbitrary additive coefficient vector exactly, without refitting. This is function-class nesting, not a promise that independently regularized fits match. Since p=(k m²−q)/(k−1), the candidate is a restricted quadratic set-summary extension, not an unrestricted learned pair table.

Use float64 ridge least squares with an unpenalized intercept. Record unregularized design singular values, numerical rank, nullity and the rank threshold. Report condition number only for full column rank; otherwise report null rather than an artificial finite number. A binary feature can create exact polynomial redundancy; coefficient count is not effective capacity.

The shared declared ridge grid is {1e−8,1e−6,1e−4}. Selection uses complete, group-disjoint training-feedback episodes only, with MSE followed by larger ridge as the deterministic tie rule. Each candidate's scaler is fit on the fitting side only. The returned selected estimator remains fit on that side; any later refit on all historical episodes is explicit. No current episode, development label or test observation enters ridge selection. All grid fits/scores/pair computations and SVDs are charged. Cold-start scores are0; menu ties are lexicographic.

The scalar comparator remains permutation invariant. Purely additive utility contrasts and pair-gauge equivalence tests remain required. The cubic model is coefficient-count matched, not claimed to be equally expressive.

### 2. Precision-preserving probe contract

Accept finite matching N×102 branch logits. Convert each branch to float64 **before** log-softmax. Compute the unchanged probability-mixture formula:

`logp = logaddexp(log_softmax(overview64), log_softmax(detail64)) − log(2)`.

Select each photograph's true-class negative log probability without reduction. Retain ordered image IDs and all float64 losses. Require nonempty unique IDs, integer class labels in[0,101], finite matching shapes and aligned probe IDs across every candidate/repeat. Never accept a rounded scalar as a replacement for the per-photograph vector. Models/optimizer updates remain float32; no changed deployment fusion, temporary LR, training objective or tolerance rewrite is implied.

Utility is the mean of paired per-photograph reference-minus-candidate losses. For quartet order(Tac,Tbd,Tad,Tbc), compute each photograph's contrast as `−Lac−Lbd+Lad+Lbc`, then reduce with a stable double-precision sum. Do not form the contrast from four reference-subtracted scalar utilities. The result should also agree with the algebraically equivalent utility contrast within the declared generated arithmetic tolerance, not necessarily bit-for-bit for every magnitude.

Retain both repeated per-photograph loss tables, direct contrasts, utilities and utility ranges. This supports later sampling/measurement assessment; it does not itself establish a noise floor or sampling independence. Higher-precision reductions cannot repair float32 forward/update errors. A native numerical/materiality gate belongs to the prospective pilot, not a reinterpretation of v1's two tiny contrasts.

### 3. Episode integration

Reuse v1's registered-state `StateFork`, real AdamW step, batch/split contract and guarded commit. Add a versioned episode observer accepting an ordered per-photograph probe-loss callback. Validate16candidates,9four-view sets,reference/quartet,two distinct common-random seeds and exact probe IDs. Seal all controller scores before any temporary update. Use actual optimizer moments and LR; retain non-anchor assignments. Count attempts before calls and preserve failed work.

Return the same commit-gated outcome record plus precision measurements accessible through the supported API only after successful commit. Failure restores live state/RNG and releases no fitting record. This ordering contract is not a security boundary against hostile callbacks. No change to v1 functions is permitted.

The v2 package will include a generated CPU integration demonstration with independent synthetic learner objects, multiple synthetic anchor/snapshot episodes, per-photograph probe losses and explicit work counts. It is not a Flowers pilot, native profile, cost benchmark or recognition gain. There is no real-data loader or GPU launcher in this correction package.

### 4. Acceptance

Generated tests must cover exact nested embedding; pair-product identity; cubic additivity; known non-additive labels; candidate-order invariance; cold starts and ties; fitting-only scaling; disjoint ridge-selection groups; binary-feature rank deficiency; finite-value and dimension rejection; early-float64 scoring versus late scalar casting; independent high-precision formula; aligned per-image pairing; direct quartet cancellation; state/RNG restoration on success and failure; no feedback release or retry after failed commit; and complete counted fitting/scoring/probe work.

Run the existing61generated checks once as baseline, targeted red/green tests during implementation, then one combined affected regression and combined Main source/control self-review. Do not replay real profile assets. Package source/tests/specification/protocol/generated evidence with every member count,size,SHA verified. Preserve the old source archive and historical report hashes.

### 5. Deliverable and handoff boundary

Deliver a verified correction-source archive and a staged-pilot protocol, not a deployable training-run claim. The full image-training queue, broader crop/augmentation adapter, teacher-cache lifecycle, recognition evaluation, native cost controls and execution admission require their own implementation/readiness evidence before renting. No automatic200/400-epoch extension.

Rubric: implementation depth, control validity, reproducibility and critical reasoning. Attribution: Initiator's nested/pair-product and precision corrections; original Compact/DINOv2/KD work remains credited in the [review](PHASE_II_TEACHING_POLICY_REVIEW.md). Assumptions: existing feature semantics/state contract are retained; generated fixtures do not certify native behavior. Files changed: new v2 namespace/tests, specification/protocol/plan/readiness and compact records only. Self-review and acceptance evidence are recorded in the readiness handoff; no independent-person approval or scientific benefit is claimed.

---

## PHASE_II_TEACHING_POLICY_V2_READINESS.md — The controller and measurement repairs are verified; the image pilot is not released

> Original path: `docs/research/PHASE_II_TEACHING_POLICY_V2_READINESS.md`

## The controller and measurement repairs are verified; the image pilot is not released

17 October 2026 · Source-only v2 milestone

### What is complete

The approved correction package is implemented and passes **91 generated CPU tests**: the 61 existing core/profile checks plus 30 v2 checks. The interaction candidate now genuinely contains the additive reference; probe scoring uses float64 before log-softmax, retains individual losses, and forms quartet contrasts directly. A staged pilot specification is prepared. No GPU, real-image, real-checkpoint or teacher-feature execution occurred in this milestone.

This is source readiness, **not readiness to rent and launch the full training pilot**. The broader crop/flip adapter, complete training queue, chronological assessments, cost-matched continuation and native admission still need implementation. The prior finite profile remains the only native Phase II result, and its unfavorable tiny offline outcome has not been changed.

### What changed and why

| Surface | V2 behavior | Verification |
| --- | --- | --- |
| Controller comparison | A `[1,m,q]`; I `[1,m,q,p]`; cubic A `[1,m,q,mean(x³)]` | Exact zero-pair embedding; 17/25/25 columns; pair identity; cubic additivity |
| Scaling and fitting | Raw per-view features scaled on fitting episodes only; common three-ridge allowance | Assessment cannot change scaling; snapshot/episode leakage rejected; deterministic ties |
| Effective capacity | SVD rank, nullity, threshold and conditional condition number | Binary redundancy and rank-deficient generated designs reported honestly |
| Random control | Seeded uniform selection from the same menu, without fitting outcomes | Deterministic replay and counted menu scoring/draws |
| Probe arithmetic | Cast both branch logits to float64 before log-softmax and probability-mixture NLL | Independent 60-digit decimal reference; a fixture distinguishes early precision from late casting |
| Interaction measurement | Per-photograph `−Lac−Lbd+Lad+Lbc`, then stable reduction | Reference/quartet IDs retained; loss/utility/contrast JSON independently auditable |
| Episode boundary | Original actual-AdamW state isolation and commit routine, versioned precision observer | Success/failure restoration; no pre-commit outcome access through public record/repeat/measurement APIs |
| Failure accounting | Failed fits retain the previous estimator and count attempted work | Injected SVD failure; failed probe/commit; no implicit native retry |

The [source contract](PHASE_II_TEACHING_POLICY_V2_SPEC.md) provides exact formulas and scope. V1 files were not edited. No learned feature extractor, new student loss or unrestricted pairwise network has been added. Fitting a nonlinear utility model does not identify semantic complementarity.

### How verification was performed

Main first ran the original 61 checks, then used generated failing tests before each new implementation surface. The final affected regression is **91 passed in 7.10 seconds**, using Python 3.11.15, NumPy 1.26.4, PyTorch 2.11.0 and pytest 8.4.1 on macOS ARM64. That duration is a local generated-test duration, not native throughput. No dependencies were installed.

The [final test receipt](../../outputs/phase_ii/teaching_policy_v2_20261017/tests.xml) and [complete generated output](../../outputs/phase_ii/teaching_policy_v2_20261017/generated-results.json) are retained. The first combined collection failed because v1/v2 test basenames collided; v2 tests now have their own package namespace. The [failed collection](../../outputs/phase_ii/teaching_policy_v2_20261017/tests.collection-failure.xml) is preserved. A prior passing receipt/output before adding reference/quartet metadata is retained as `pre-provenance`, not substituted for final evidence.

One combined Main source/control self-review also caught an omitted menu-enumeration counter, inherited pre-commit repeat-outcome access, estimator mutation after a failed fit, and missing reference/quartet provenance in exported precision measurements. Each was fixed with a focused failing check and the final regression. No prior native result was rerun or repaired retrospectively.

### What the generated integration actually did

Four fresh tiny linear CPU learners—random, additive, nested and cubic—start with identical registered-state hashes. Each gets three warm-up steps and four observed/committed episodes, with rotating synthetic anchors, two probe items, 16 synthetic candidate-feature vectors, nine candidate sets and two common-random repeats. Features are generated fixtures, **not** Compact/DINO features. The generated command does not implement the prospective 60-epoch pilot's schedule.

| Per trajectory | Random | Additive | Nested | Cubic additive |
| --- | ---: | ---: | ---: | ---: |
| Real updates, including warm-up | 7 | 7 | 7 | 7 |
| Temporary updates / probe calls | 72 / 72 | 72 / 72 | 72 / 72 | 72 / 72 |
| Probe-item evaluations | 144 | 144 | 144 | 144 |
| Candidate-view training observations | 632 | 632 | 632 | 632 |
| Menus / enumerated four-sets | 4 / 7,280 | 4 / 7,280 | 4 / 7,280 | 4 / 7,280 |
| Controller fits, including ridge trials | 0 | 10 | 10 | 10 |
| Policy-set scores, including fitting assessment | 36 | 90 | 90 | 90 |
| Pair products counted during fitting/scoring | 0 | 0 | 1,890 | 0 |

Totals: 16 episodes, 288 temporary updates/probes, 28 real updates, 576 probe-item evaluations and 2,528 candidate-view training observations. All 16 state and RNG restoration checks pass; zero failure events occur in the successful demonstration. Injected failures belong to the tests, not this successful-run count. There are zero teacher observations and zero real assets loaded. Offline assessment adds its own separately reported fitting/scoring counts, not included in the online table.

All online choices, utilities, both repeat loss tables and all contrasts remain in the JSON. The two repeats are identical in these deterministic fixtures; that is not a sampling-noise estimate. The learned policies share their first three committed choices here and differ on the fourth. This is an integration observation, not evidence of useful learning.

#### The common-record check does not favor the nested predictor

Identical snapshots across policy names are grouped by state content. The common offline split has five fitting snapshot groups (11 episodes/99 rows) and two assessment groups (five episodes/45 rows). This random grouped check exercises isolation; it is not the prospective chronological assessment or independent generalization evidence.

| Predictor | Assessment MSE | Mean selected utility | Mean menu regret | Design rank / columns |
| --- | ---: | ---: | ---: | ---: |
| Additive | 1.030363521e−9 | 5.086677691e−5 | 1.551036986e−6 | 17 / 17 |
| Nested | 1.149044451e−9 | −9.782691674e−7 | 5.339608307e−5 | 25 / 25 |
| Cubic additive | 2.508977419e−9 | 5.131163415e−5 | 1.106179750e−6 | 23 / 25 |

MSE measures prediction error on recorded scalar utilities; selected utility is reference-minus-selected probe loss; regret is best recorded menu utility minus selected utility. Lower MSE/regret and higher utility are favorable. Here the nested model has worse selection than both additive controls. Cubic has the highest MSE but the lowest menu regret: regression error and lesson choice are not interchangeable. None is a Flowers recognition result. Cubic's 25 columns have rank 23 in this fixture; equal nominal size does not mean equal effective capacity.

### The staged pilot is specified, not implemented

The [pilot protocol](PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md) now declares four arms × seeds 17/29/43, a 60-epoch full-backbone recipe with frozen BatchNorm statistics, common multi-scale teaching pools and flips, five-epoch warm-up/cosine decay, 233 scheduled anchor-feedback episodes per trajectory, chronological predictor assessments, a fixed epoch-60 recognition endpoint, precision/replay checks and explicit materiality/recognition hurdles. These are prospective Main engineering choices, not measured optima.

It keeps three separate hurdles: observed non-additivity, useful selection beyond both additive models, and recognition gain beyond competent controls. Thresholds and conditional uncertainty are declared before outcomes. Total-cost comparison gives random-view training useful additional updates within each learned policy's measured budget, capped in advance. A/I/C are equal-update comparisons with reported costs, not falsely labeled exactly cost-matched comparisons. No automatic extension of a failed interaction arm.

The proposal does not make Flowers test fresh again. External-task confirmation, novelty review, a second student family and the larger 200-epoch programme remain separate. A 4090 remains a plausible option from the completed profile; the 18.67-second finite timing is not extrapolated to this pilot or treated as a storage guarantee.

### Source custody, files and reproducibility

The [portable correction-source archive](../../outputs/phase_ii/teaching_policy_v2_20261017/teaching-policy-v2.tar.gz), [inventory](../../outputs/phase_ii/teaching_policy_v2_20261017/INVENTORY.json) and [all-member verification](../../outputs/phase_ii/teaching_policy_v2_20261017/package-verification.json) retain new code/tests, immutable historical dependencies, specifications and generated evidence. The receipt is authoritative for final counts, sizes and SHA256; it verifies every archived member against its recorded bytes. The [JSON-only outcome audit](../../outputs/phase_ii/teaching_policy_v2_20261017/generated-audit.json) recalculates every saved utility and direct contrast without loading a model. The [protected-artifact check](../../outputs/phase_ii/teaching_policy_v2_20261017/protected-artifacts.json) verifies previous core/profile archives and historical reports unchanged.

Implementation location: `/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification/experiments/teaching_policy_v2`, with sibling `tests/teaching_policy_v2`. No commit, merge, push or worktree cleanup was performed. The archive includes unchanged older native modules as dependencies/provenance; their presence is not permission to run the old profile instead of implementing the new pilot.

Changed files are the new five-file v2 Python namespace, its README and five test-package files; the new specification, protocol, implementation plan and this readiness report; the source/evidence kit and compact project records. Original Phase I findings, old profile reports, source packages and the tomato demo are preserved.

### Review, attribution and next handoff

Rubric relevance: implementation depth, reproducibility, control validity and critical interpretation—not a grade or contribution-result claim. Credit the Initiator's nested/pair-product and precision corrections; original Compact/DINO/KD and close prior work remain attributed in the [review](PHASE_II_TEACHING_POLICY_REVIEW.md). This is a restricted utility-regression candidate, not a novelty claim.

Main performed the combined review; A/B/C remain on hold. No independent-person acceptance is claimed. Test-first, debugging, verification and report skills guided focused fixes, preservation of failed evidence and separation of generated outcomes from scientific claims. The requested Markdown/source handoff takes precedence over an interactive-report surface.

**Next handoff:** implement and generated-verify the image-training pilot runner against the prepared protocol. Then bind a real resource window, runtime/input admission and custody/Stop controls. No GPU is active for this milestone, no old host was contacted or restarted, and no new rental/run is authorized by this source report. The two source issues are corrected; useful interaction and recognition improvement remain unmeasured.
