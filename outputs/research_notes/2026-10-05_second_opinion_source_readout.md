# A-041 — source-only second-opinion readout

Main Supervisor · 5 October 2026 · LOCAL result interpretation.
Status: **COMPLETE / ACCEPTED** — the single independent Statistics review
returned ACCEPT, C0 / I0 / M0. Acceptance covers this bounded descriptive
interpretation, not model promotion, novelty or generalization.

## Decision supported by this study

Do not enable automatic Qwen overrides or promote a learned router from this
run. Retain the specialist-only app default. No new GPU run is recommended as
an automatic next step. The study completed operationally; its empirical
routing result is negative. These are different conclusions.

The practical question was whether information available before a Qwen call
could identify useful corrections rather than merely difficult images. Under
the frozen recipes, the benefit learner avoided many harmful calls, but did
not establish an improvement over making no second-opinion calls.

## Observed findings

All figures below concern the same 580 source-development images in 452 groups,
not the 940 previously examined comparison images or a new test population.

| Fixed reference strategy | Actual Qwen calls | Corrections | Harmful overrides | Net correct change | Correct / 580 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Specialist only | 0 | 0 | 0 | 0 | 535 |
| Low confidence, 20% ceiling | 115 | 12 | 54 | -42 | 493 |
| Cheap benefit learner S, 20% ceiling | 3 | 0 | 3 | -3 | 532 |
| Full benefit learner S+D+A+T, 20% ceiling | 10 | 2 | 5 | -3 | 532 |
| Always Qwen reference | 580 | 12 | 442 | -430 | 105 |

The fixed 20% ceiling is applied within folds (39 + 38 + 38 = 115), not rounded
once over all 580 images. Benefit learners use at most that ceiling and refuse
nonpositive predicted benefit. Thus the full router's smaller loss than
confidence is not a matched-call or matched-total-cost improvement. The cheap
benefit learner ends with the same pooled correct count using fewer calls and
without the full extra feature collection; this is not a latency measurement.

The full router has 2 corrections/4 harms on PlantSeg and 0/1 on PlantVillage
at the reference ceiling. Neither source has positive net image change. Its
group-then-source-weighted gain is -0.005098 (-0.510 percentage points), whereas
its pooled image gain is -3/580 (-0.517 percentage points). These weights are
not interchangeable. C's complete tables preserve all fixed arms, budgets,
source/class metrics and fold panels; the short table is not a winner search.

The raw Qwen stream is unusually concentrated: 558 `early_blight`, 10
`late_blight`, 12 `leaf_mold` predictions, all parser-valid. Raw and operational
fallback Qwen accuracy coincide because no invalid attempt triggers fallback.
This observation does not diagnose a hardware, prompt, model or label-mapping
defect. No repair, alternative prompt or replacement model was tested here.

## What the evidence cannot establish

- Cached expert-training ancestry crosses selector evaluation folds; historical
  selection is exposed. These are exploratory held-selector diagnostics, not
  leakage-free nested evaluation, confirmatory inference or generalization.
- The run generated no bootstrap intervals. Counts and differences are observed
  descriptions; no statistical significance, equivalence or powered pass follows.
- Cost records are incomplete estimated component replays. Missing timing
  components and unmeasured router cost prevent a complete total-cost comparison.
  Dispatch wall and component sums must not be added together. No interleaved
  end-to-end routed latency or numerical cost-success gate was established.
- The predefined pretrained Qwen condition is not the retained LoRA condition.
  Do not substitute LoRA after observing this outcome or generalize this result
  to all VLMs, images, sources or applications.
- Harm avoidance through fewer calls is not useful selective correction by
  itself. The full method's added complexity is not justified by a net gain in
  this study; theoretical novelty and deployable policy quality remain unproven.

## Evidence and verification

- [Frozen source-only protocol](../../docs/superpowers/specs/2026-10-04-source-only-second-opinion-design.md).
- [Native execution and closeout](2026-10-05_second_opinion_exit_repair_execution.md).
- [Already verified selected archive](../vast_results/second_opinion_source/20261005_54263159/selected.tar),
  [backup receipt](../vast_results/second_opinion_source/20261005_54263159/backup_verification.json),
  [closeout](../vast_results/second_opinion_source/20261005_54263159/closeout.json).
- [C's owner readout](2026-10-05_second_opinion_source_readout_member_c.md),
  [aggregate summary](../analysis/second_opinion_source_20261005/summary.json),
  [all-arm panel table](../analysis/second_opinion_source_20261005/all_arms_by_panel.csv),
  [reproducible local readout](../analysis/second_opinion_source_20261005/readout.py).
- [Independent Statistics review](2026-10-05_second_opinion_source_readout_review.md):
  ACCEPT, C0 / I0 / M0, with independent five-contrast count/weighting checks.

Main independently recomputed the displayed correction/harm/correct counts
from the retained decisions' specialist, final prediction and truth fields;
all five rows agree with stored metrics. Main inspected the complete all-panel
metric set and found no positive pooled correct-count change at any frozen
policy/budget. C reports full decision/panel reconciliation and production raw
text checks. Neither report rehashes the archive, extracts it, loads tensors,
refits a selector or changes the original evidence. Receipt hashes remain
inherited integrity anchors, not newly recomputed claims. Main also checked all
six plotted correction/harm values against recorded reference metrics, parsed
the minimal readout script, and visually inspected the rendered comparison.
The data-analysis workflow enforced correction-versus-harm accounting and
source/cost limits; verification-before-completion required the fresh numerical
and rendered-value checks before this acceptance statement.

Operational completion is independently supported by the final live ACK,
native exit 0 and zero remaining workers; the durable earlier candidate's false
writer-confirmation flag is intentionally unchanged. Instance 54263159 was
confirmed Inactive and its monitor deleted before this local readout began.

## Academic value, self-review and next handoff

Affected rubric: controlled implementation/technical depth, experimental
results and discussion, reproducibility and honest limitations. The contribution
is a bounded empirical comparison of specialist confidence, benefit versus
difficulty targets, extra feature blocks and harmful VLM overrides. A negative
finding can support discussion; it is not a new-algorithm or publication claim.
The established routing idea still requires proper attribution in the thesis.

Self-review: exact cohort; immutable baseline; every frozen arm retained;
actual calls distinguished from ceiling; corrections minus harms reconciled;
raw versus fallback convention; source/group weighting; exposure and cost gaps;
negative result preserved; no app/promotion/resource authority inferred.

Files: this integration note; C's owner note and three small readout artifacts;
the independent review; Main's inline count comparison and source receipt;
`docs/RESULTS.md` and `docs/ACADEMIC_HANDOFF.md`; Coordinator's scoped operating
records. No application code, models, datasets, native archive or experiment
recipe is changed; no Git operation was performed.

Main has integrated the accepted finding into results/discussion; Coordinator
records actual contributions and closes this local milestone.
Any causal diagnosis, new model/recipe, nested study or deployment policy needs
a separate explicit scope; no immediate GPU rerun is planned.
