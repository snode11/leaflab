# Superpowers Archive — Flowers Feature Transfer and Final Paper Plans

Research design specifications and plans from `docs/superpowers/` covering the Flowers feature-transfer follow-up experiment and the Flowers102 final research paper.

Merged from **3** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/superpowers/specs/2026-10-27-flowers-feature-transfer.md`](#docssuperpowersspecs2026-10-27-flowers-feature-transfermd)
- [`docs/superpowers/plans/2026-10-27-flowers-feature-transfer.md`](#docssuperpowersplans2026-10-27-flowers-feature-transfermd)
- [`docs/superpowers/plans/2026-11-19-flowers102-final-paper.md`](#docssuperpowersplans2026-11-19-flowers102-final-papermd)

---
## docs/superpowers/specs/2026-10-27-flowers-feature-transfer.md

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

## docs/superpowers/plans/2026-10-27-flowers-feature-transfer.md

# Flowers feature transfer — implementation plan

> **For agentic workers:** use the executing-plans and test-driven-development
> workflows. Reuse the current isolated worktree and registered persistent
> owners; do not create substitute agents or touch the running demo.

**Goal:** deliver a tested, source-bound preparation plus current GPU/cost
recommendation. No rental, upload, native model execution or training.

**Architecture:** additive `experiments/flowers_feature_transfer/` modules that
reuse authenticated original frozen source by explicit location, with synthetic
mechanics tests under `tests/flowers_feature_transfer/`. Do not fork an entire
old experiment or load real scientific assets locally. Compact preparation
reports belong in `docs/research/`; large assets remain canonical only.

**Specification:** [preparation contract](../specs/2026-10-27-flowers-feature-transfer.md).

## Task 1 — Member A: feature method and bounded runner

- [x] Read the supplied primary protocol and retained source (text only).
- [x] Write failing generated tests for feature normalization/reduction/detach,
  projector/base RNG isolation, shuffle semantics, lambda-zero equivalence,
  base-only export and native/authority fail-closed entry.
- [x] Implement `model.py`, `objective.py`, `protocol.py`, `run.py`, `README.md`
  (and small source-binding utility if necessary), without editing upstream.
- [x] Wire the 12-fit queue, source optimizer/selection, correct feature shards,
  diagnostics (five batches at epochs 1/5/10/20), selected/last state and explicit native preconditions. Native
  execution remains unperformed, not simulated by a passing unit test.
- [x] Observe RED→GREEN; provide a concise source/test handoff.

## Task 2 — Member C: assets and paired analysis

- [x] Inventory required canonical source/cache/image/initializer assets using
  strict metadata and byte hashes only. No NPZ/checkpoint/image deserialization.
- [x] Own only `assets.py`, `analysis.py`, matching `test_assets.py` /
  `test_analysis.py`, and `docs/research/FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md`.
- [x] Tests first for immutable source binding, train-only target IDs, metadata
  rejection, paired full-seed-vector resampling, per-class metrics/gains/harms,
  and promotion criteria. Use generated fixtures only.
- [x] Expose asset-check and analysis helpers with documented interfaces; tell
  A their names. Distinguish present/hash-authenticated from native-verified.

## Task 3 — Main: pricing and integration

- [x] Read design and record preparation-only authority; 8 MiB storage preflight.
- [x] Verify historical runtime/memory basis and current official GPU pricing.
- [x] Integrate disjoint owner files and run the affected generated suite.
- [x] Obtain one combined independent CV review; fix material issues and rerun
  affected checks. No unrelated demo suite or old custody replay.
- [x] Publish a concise preparation/readiness/cost report and update latest
  project/next/contribution/weekly/registry records once, preserving history.
- [x] Report exact recommendation, estimated duration/spend and pending native
  gates. Wait for a training start instruction; do not rent or run automatically.

Final preparation evidence: 77 generated tests passed in 22.62 seconds;
same combined internal CV review accepted C0/I0/M0 after count-tie and short
identity-timeout corrections. Native execution, actual new runtime/gain and
spending remain unperformed; the GPU recommendation is a planning estimate.

## docs/superpowers/plans/2026-11-19-flowers102-final-paper.md

# Flowers102 final manuscript implementation plan

> **For agentic workers:** when manuscript construction is separately requested, use superpowers:executing-plans for inline execution, or superpowers:subagent-driven-development only if authorized and compatible with the project's existing-team routing. The boxes below record future work, not work done by preparing this plan.

**Goal:** Turn the existing official-test experiment into a focused empirical research manuscript and reproducible supplement fit for human submission review.

**Architecture:** Follow the [nine-part editorial plan](../../research/archive/FLOWERS102_PAPER_PREPARATION.md). Generate all primary exhibits from the retained test results, keep published reference scores and development studies separate, and preserve the historical October manuscript.

**Tech stack:** Editable LaTeX and textual references; standard-library Python for JSON/CSV arithmetic; vector figures with their data; a local TeX engine and PDF text/render checks. Publication does not depend on the demo, GPU, weights or a running server.

## Global constraints

No fitting, inference, new dataset, test-based tuning, paid work, remote push, deposit or submission is part of this plan. The historical manuscript is a read-only donor. Propose a separate working directory under the original project: `output/pdf/leaflab_flowers102_submission_v1/`. Keep portable editable sources in authorized project locations; do not put raw assets or model archives in Git. Run the project storage preflight before material writes. Human sign-off is not an automated test.

## Task 1: Lock the claim and the numbers

- [ ] Inputs: [scope and sources](../../research/archive/FLOWERS102_PAPER_PREPARATION.md#docsresearchflowers102_publication_comparison_20261119md), [statistical specifications](../../research/FLOWERS102_FINAL_TEST_METHODS.md) and the retained `canonical.json`, `exact_sensitivity.json`, `candidate_sensitivity.json`, `predictions/seal.json` and `decisions.json`. Find these under the original project's `outputs/preservation/flowers102_final_test_56274021_20261017/retained/test/run/`.
- [ ] Create `evidence/claims.csv`: claim, population, arm(s), metric, unit, point, interval type, source and field, limitation, checker. Use fractional source values times 100; round only for the final table. The following command reads **one** small summary; run it from the retained test/run directory:

~~~sh
python3 -B -c 'import json; j=json.load(open("canonical.json")); print([(k,round(100*v["mean_macro_difference"],4)) for k,v in j["metrics"]["contrasts"].items()]); print(j["metrics"]["contrasts"]["B-A"]["seed_photo_totals"]); print(j["uncertainty"]["contrasts"]["C-D"]["macro_recall"]["bounds"])'
~~~

Expect B-A 4.3956, C-A 4.8712, C-B 0.4756, C-D 0.1764 pp; 1,182 corrected / 417 regressed; the stored C-D bounds are fractions with opposite signs. Report all four intervals at 98.75%, not an unadjusted 95%.

- [ ] Create `evidence/arms.csv`, `contrasts.csv` and `classes.csv` from the same inputs. Cross-check that 102 supports sum to 6,149 for each arm/seed. For each class, sum its three B correct counts minus its three A correct counts: positive/zero/negative classes must total 86/11/5. Their net correct count sums to 765, not the macro difference.
- [ ] Exit: have a second reader reproduce the counts from saved prediction IDs or the independent all-class appendix, and one reported interval from stored resamples using the specified basic-interval formula. Record what they actually checked; mismatches block prose using that value.

## Task 2: Build Methods and the primary exhibits

- [ ] Create `main.tex`, `supplement.tex`, `figures/fig1-method.pdf`, `figures/fig2-paired.pdf` and `figures/fig3-classes.pdf` with editable vector sources and the input data or generating commands. Reuse content, not the entire October folder or any weights.
- [ ] Figure 1 test: the same ten student inputs feed the same probability fusion for every arm. The two softmax axes are distinguished; the historical global target differs from the aligned overview; no deployment arrow originates at the teacher. In D only the R teacher-detail edge is permuted.
- [ ] Figure 2 and Table 2 test: reproduce four arm means, both metrics, three paired seed gains and all four canonical intervals. The zero line is visible for C-D. Figure 3 includes each class once and does not convert seed-photo events to unique photos.
- [ ] Supplement: attach 12 selected checkpoints' ID/epoch/hash table, both predeclared overlap sensitivities, all-class summaries, configuration, and clearly separated development-only adaptive/bridge/feature results. Use [all-class appendix](../../research/FLOWERS102_FINAL_TEST_CLASSES.md) and [feature study](../../research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md).

## Task 3: Write the contribution and make it portable

- [ ] Write the Results before the Abstract; use the section budgets and reviewer objections in the editorial plan. Keep the 2022 Beyer Flowers102 result and differences in schedule/student visible. Use [existing reference shortlist](../../research/FLOWERS102_PUBLICATION_REFERENCES_20261119.bib); merge rather than duplicate existing entries. Cite primary sources at the borrowed method or reported number.
- [ ] Create `README.md` with split acquisition, figure/table regeneration and compile commands (pin actual versions). Create `availability.md` mapping reproducibility materials to permissions and access routes. Separate code, benchmark images, pretraining weights, user photographs and project-generated predictions. Missing public permission is not cleared by a private Git link.
- [ ] In the manuscript directory run `latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex` and the same command for `supplement.tex` once those files are authored. Check undefined bibliography or cross-reference warnings, render every page, and inspect figure labels at print size. Provide a compiled PDF alongside editable sources, not images of text.

## Task 4: Human decision

- [ ] Assemble one internal review copy with the manuscript, supplement, data and code statement, ledger, proposed cover letter and the list of unresolved reviewer objections. The cover letter should say what this comparison establishes beyond same-view distillation prior art; it must not advertise a new algorithm.
- [ ] Ask the methods reader to check A-D and the statistics reader to reproduce the primary result. Ask all prospective human authors to agree on contributions, order, disclosures, permitted sharing and the candidate venue. No fees, release or submission without the relevant approval.
- [ ] If a reviewer needs causal evidence about matching in B, offer the separate within-image permutation control from the editorial plan; the present test is already exposed. If a second dataset is necessary for the selected venue or the intended claim, write a prospective protocol before acquiring data. Neither branch changes the current official-test record.

**Handoff:** this checklist and the companion editorial plan concern planning only. No new manuscript version, clean-room reproduction, independent sign-off, author assignments or publication approval is claimed.
