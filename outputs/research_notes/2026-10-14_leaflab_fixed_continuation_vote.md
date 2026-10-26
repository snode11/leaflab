# Fixed continuation-checkpoint vote — 14 October 2026

## Outcome

At 22:44 Shanghai, Main completed the user-requested saved-prediction analysis.
The fixed ensemble is **not an overall improvement over its constituents**:
117/138 correct, one more than A17 and A29 but four fewer than A43. It is not
promoted. The unsuccessful crop-augmentation/consistency recipe is closed for
this iteration; no weight sweep, further training or paid run is queued.

## What was done

Used only the retained ordinary/matched-continuation A17, A29 and A43 predictions
from the completed Korea study. The rule was saved before calculation: majority
disease vote; if all three disagree, use A17. No weighting, truth-based selection
or voting-rule adjustment followed inspection. Each checkpoint uses the original
whole-photo-plus-two-crop greedy deployment input. No model/image/tensor execution,
GPU access, downloads or demo-default change occurred.

## Measured results

| Method | Correct / 138 | Accuracy | Macro recall | Early / 14 | Late / 101 | Mold / 23 |
| --- | --- | --- | --- | --- | --- | --- |
| A17 | 116 | 84.06% | 72.41% | 9 | 93 | 14 |
| A29 | 116 | 84.06% | 71.29% | 9 | 94 | 13 |
| A43 | 121 | 87.68% | 79.47% | 10 | 94 | 17 |
| Fixed vote | 117 | 84.78% | 72.74% | 9 | 94 | 14 |

Paired vote fixes/harms versus A17: **1/0**; A29: **1/0**; A43: **1/5**.
The vote is also below the 85.27% constituent mean, but that mean is not a
deployed model and is not the primary comparator.

The three models agree on **130/138 photographs**: 114 jointly correct and
16 jointly wrong. Only eight photographs have a two-to-one split; the vote gets
three of those correct, whereas A43 gets seven correct. There are no all-different
ties, so the pre-fixed A17 fallback is unused. Similar predictions and shared
errors leave little opportunity for hard voting; on these rows it also overrules
some correct A43 decisions. This is descriptive evidence, not a causal explanation
of training behavior.

## Evidence and reproducibility

- [Frozen rule](../leaf_recognition/continuation_vote_20261014/rule.json).
- [Byte/JSON-only evaluator](../leaf_recognition/continuation_vote_20261014/evaluate_saved_vote.py).
- [Actual result with all joined rows, source pins and paired errors](../leaf_recognition/continuation_vote_20261014/results.json).
- [Completed training, audit and custody](2026-10-14_leaflab_korea_crop_continuation.md).

Input archive: `outputs/preservation/leaflab_crop_continuation_55930472_20261014/crop-continuation-final1.tar.gz`,
SHA256 `7afd5f5c9203f8da947cce7783541850d7d6e0a02d5b36915f5bf1085e3fa450`.
The evaluator verified the archive and all three prediction-member sizes/hashes
against its inventory. Exact one-to-one image joins, labels, roles, datasets,
dimensions and crop regions agree across the three checkpoints; each has
138 valid predictions. Constituent metrics were recomputed and matched.
All 27 possible three-disease ballots passed a separate closed-form voting check.

A second implementation read the saved source rows and result, recomputed votes
using `b if b == c else a`, confusion matrices, accuracy, macro recall and paired
fixes/harms. It exited 0 with all assertions PASS: 138 unique rows, 117 correct,
130 unanimous, 16 shared errors and zero three-way ties. This is Main's independent
calculation check, not an independent-person/team review. No native suite replay.

Reproduction from the project root (JSON stdout, no model load):

```sh
.worktrees/qwen-paired/.venv/bin/python -B outputs/leaf_recognition/continuation_vote_20261014/evaluate_saved_vote.py
```

## Limits, decision and handoff

These are the same **138 exposed development photographs** (119 PlantVillage,
19 PlantSeg), not held-out or independent confirmation. Class counts are unequal;
both accuracy and macro recall are shown. No significance or generalization claim
is made, and A43 is not retrospectively promoted from this panel. Voting is an
established ensemble technique, not a new algorithm. Live use would require three
checkpoint predictions, not one prediction; no live latency or memory benchmark
was run and an exact threefold cost is not asserted.

Keep existing product models and all results. No automatic next experiment,
reweighting, GPU restart or model selection. Any future deployment claim requires
a separately decided independent-photo evaluation, not reuse of these exposed
photographs as final confirmation. Korea55930472 remains last verified stopped;
its prior backup and deleted monitor are unchanged.

Rubric: fair comparison, critical analysis, implementation and reproducibility.
Assumptions: the previously audited source predictions and labels define this
panel; no new label adjudication is performed. Main self-review: fixed rule,
exact joins, all-constituent comparison and negative result retained; A/B/C hold.
Files changed: rule, evaluator, actual results, this checkpoint and linked current,
decision, contribution, weekly and navigation records. Next handoff: these measured
findings to the Initiator; no new paid action requested or undertaken.
