# LeafLab: does spatial guidance improve disease recognition?

**Completed: all 15 runs. This version does not demonstrate a clear overall
benefit from meaningful spatial guidance.** The primary class-balanced recall
improves slightly against its matched uniform control, but overall accuracy does
not improve and shuffled guidance performs slightly better.

## Results across all three diseases

Mean percentages across adapter seeds 17, 29 and 43. Each run evaluates the same 138
development photos: 14 Early Blight, 101 Late Blight and 23 Leaf Mold. Macro recall gives
the three diseases equal weight; overall accuracy weights every photo equally.

| Condition | Overall accuracy | Macro recall | Macro F1 | Early Blight recall | Late Blight recall | Leaf Mold recall |
|---|---:|---:|---:|---:|---:|---:|
| Equal loss, uniform control | 82.85 | 71.99 | 72.15 | 59.52 | 89.77 | 66.67 |
| Equal loss, guided | 82.61 | 71.19 | 71.26 | 57.14 | 89.77 | 66.67 |
| Balanced loss, uniform control | 78.26 | 74.19 | 69.16 | 66.67 | 80.53 | 75.36 |
| Balanced loss, guided | 78.02 | 74.76 | 69.17 | 69.05 | 79.87 | 75.36 |
| Balanced loss, shuffled guidance | 78.26 | 75.18 | 69.71 | 71.43 | 80.20 | 73.91 |

The uniform controls use the same three image views as guidance. They are not
the earlier v1 whole-photo baseline. The comparison above isolates the new
guidance and class-weighting changes within this v2 experiment.

## What guidance itself changes

Prespecified primary comparison: **balanced-guided minus balanced-uniform**.

| Metric | Mean difference, percentage points | Range across the three seeds |
|---|---:|---:|
| Macro recall, primary | +0.57 | −1.78 to +1.78 |
| Overall accuracy | −0.24 | −1.45 to +1.45 |
| Macro F1 | +0.005 | −1.94 to +1.87 |
| Early Blight recall | +2.38 | 0 to +7.14 |
| Late Blight recall | −0.66 | −1.98 to +0.99 |
| Leaf Mold recall | 0.00 | −4.35 to +4.35 |

| Seed | Uniform correct /138 | Guided correct /138 | Errors fixed | Correct answers broken |
|---|---:|---:|---:|---:|
| 17 | 110 | 112 | 2 | 0 |
| 29 | 104 | 103 | 3 | 4 |
| 43 | 110 | 108 | 0 | 2 |

Early Blight's incremental guidance gain is one extra correct photo in seed 29;
the other two seeds tie their balanced uniform control. Guidance is not a
consistent three-disease improvement.

**Spatial control:** meaningful guidance versus shuffled guidance has −0.24pp
overall accuracy, −0.42pp macro recall and −0.54pp macro F1 on average. It never
beats shuffled guidance on overall accuracy or macro recall in these three seeds.
That does not prove the region information is universally useless, but this
experiment does not support attributing a benefit to its meaningful placement.

## What class balancing changes

Balanced-uniform versus equal-loss uniform raises mean Early Blight recall
by 7.14pp and Leaf Mold recall by 8.70pp, while reducing Late Blight recall by 9.24pp.
Macro recall rises 2.20pp, but overall accuracy falls 4.59pp and macro F1 falls 2.99pp.
Thus much of the minority-class gain is explained by reweighting the loss, with
a clear trade-off, rather than by spatial guidance.

Compared with equal-loss uniform, the combined balanced-guided method gains
9.52pp Early Blight recall and 8.70pp Leaf Mold recall, loses 9.90pp Late Blight
recall, and loses 4.83pp overall accuracy. It is not an overall accuracy upgrade.

## Verification and scope

- One frozen Qwen 4B/scorer load; five conditions × three adapter seeds; no retries.
- Same 580 Fit photos, 3 epochs, batch 8, rank 8/alpha 16, learning rate 0.0001,
  source/geometry/kernel. Only prespecified loss weighting and guidance differ.
- All 15 checkpoints: 1,740 Fit exposures and 138 paired evaluation predictions each;
  zero invalid outputs. Exact-label parsing was independently checked.
- Independent remote checkpoint provenance/shape/dtype/finiteness PASS;
  every scorer equals the retained frozen scorer; all input crop/score geometry
  matches across all 15. Prediction-derived metrics, paired counts and aggregates
  recomputed on both the remote host and Mac (JSON only on Mac).
- Completed 14 October 2026 at 10:38:47 Shanghai, about 49m38s after the worker launch.
  Total measured training 2,621.84s, evaluation 333.96s; maximum CUDA allocation
  30,430,538,752 bytes. No additional GPU experiment was started.
- These are **exposed development results**, not an untouched held-out test.
  The same 138 photos are reused across seeds, not 414 independent photos. Only 14
  Early Blight photos are available. Seed ranges are descriptive, not confidence
  intervals; no statistical-significance or generalization claim is made.

## Preserved evidence

All 74 new payload files / 45,212,026 raw bytes, including every checkpoint,
prediction, source version, operator, control receipt and log, are preserved in
[the Mac archive](../preservation/leaflab_balanced_55581615_20261014/leaflab-balanced-final1-20261014.tar).
Every destination member's size/hash/count passed. Archive 45,281,280 bytes,
SHA256 `5d0c57e1144465e70de86872d3c5c0b16814a79dcd911534169ea0faccac6961`.

Sources: [all-class results JSON](../leaf_recognition/balanced_20261014/completed/comparison.json),
[independent native audit](../leaf_recognition/balanced_20261014/completed/independent-audit.json),
[native completed summary](../leaf_recognition/balanced_20261014/completed/completed.json),
[Mac preservation receipt](../preservation/leaflab_balanced_55581615_20261014/final-mac-readback.json).
Original v1 and anomaly evidence remain separate and unchanged.

**Compute stopped:** exact instance 55581615 was stopped once after verified
backup. A fresh provider page confirmed Current Status **Exited**, Intended Status
**Stopped**. Disk preserved; displayed storage-only rate $0.056/hour remains.
The monitoring schedule was deleted. [Stop record](../preservation/leaflab_balanced_55581615_20261014/compute-stop.json).

## Decision and handoff

Do not promote this guided model as the best model or claim that guidance
outperforms the controls. Keep these results, including the negative finding.
Any further method change needs a new prespecified experiment; no automatic
sweep, held-test tuning, GPU restart or extra spending follows this report.

Rubric: controlled experimental design, implementation, critical analysis and
reproducibility. Attribution: retained Qwen/scorer and LeafLab assets are reused;
this v2 experiment adds the approved context-preserving guidance, Fit-only loss
balancing and matched controls. Main self-review and independent computational
readback, not an independent human/team scientific review. Files changed are the
metadata auditor/tests, closeout operators, this report and project records;
active training sources were unchanged. Human review remains needed before
academic submission. Next handoff: use the actual trade-offs to decide the next
research design, without claiming a successful guidance contribution yet.
