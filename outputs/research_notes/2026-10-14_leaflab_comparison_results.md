# LeafLab — completed development comparison

All five conditions finished. Every condition used 580 Fit photos for three
epochs (1,740 exposures), then the same 138 development photos. No held-out test
was opened. All predictions parsed; all five checkpoints passed finite-tensor,
provenance and file-integrity checks.

| Condition | Correct | Accuracy | Mean class recall |
|---|---:|---:|---:|
| Whole photo | 116/138 | 84.06% | 68.68% |
| Fixed crops | 116/138 | 84.06% | 71.48% |
| Random crops | 113/138 | 81.88% | 69.75% |
| Learned crops | 116/138 | 84.06% | 66.26% |
| Guided regions | 114/138 | 82.61% | 61.68% |

**Finding:** spatial guidance has not improved recognition in this run. Do not
present it as a superior model or select a new deployment condition from this
small comparison without a separate decision. The prespecified guided checkpoint
and every control remain preserved.

## Where guidance loses

| Class | Whole | Fixed crops | Learned crops | Guided |
|---|---:|---:|---:|---:|
| Early blight | 5/14 | 8/14 | 6/14 | 3/14 |
| Late blight | 93/101 | 93/101 | 96/101 | 95/101 |
| Leaf mold | 18/23 | 15/23 | 14/23 | 16/23 |

Compared with learned crops, guidance fixes five photos and breaks seven; 109
are correct under both, 17 wrong under both. The net two-photo loss is not a
stable estimate of generalization. The specific early-blight regression deserves
attention, not a claim that guidance never works.

Training is class-imbalanced: 102 early blight, 373 late blight, 105 leaf mold.
Development is more imbalanced: 14/101/23. Always predicting late blight would
score 73.19% overall; that is why the demo also exposes class counts and mean
class recall. The 19 PlantSeg audit photos and 119 PlantVillage calibration
photos are shown separately. Dataset and role are confounded here; this is not
a clean cross-domain generalization experiment.

## What is known versus suspected

- The learned-crop and guided conditions share the frozen scorer, selected
  regions, image budget, seed, rank and training schedule. Their intended
  difference is spatial adapter weighting. The observed regression therefore
  points to that weighting/training interaction, not simply Qwen being 4B.
- The guided rule is `0.25 + 0.75 * score`; the visual control uses weight 1.
  Saved full-photo grids average 0.19247, so their mean gate is approximately
  0.39435. Guidance therefore attenuates these adapter residuals substantially.
  This is a measured mechanism and a candidate explanation, **not proof of the
  cause** or a measurement of all crop-token gradients.
- A scorer trained on 154 mask pairs may select imperfect regions. No new mask
  audit or held-test examination was run during closeout; localization quality
  remains unquantified here.
- Training losses alone do not establish robust recognition. One seed, small
  minority classes and development reuse limit conclusions.

## Next contribution to test, not a claimed improvement

Keep the whole-photo path intact. Test a residual evidence branch that can add
useful regional information without unconditionally suppressing the visual
adapter. Compare against uniform gating with a matched update scale, and address
class imbalance using Fit-only sampling/weighting. Freeze this design and its
ablations before another bounded run; assess macro/class metrics and paired
errors, then evaluate once on untouched data. Do not silently retune against the
138 development photos or advertise a win before it is measured.

## Delivery and provenance

- Actual saved results are integrated into LeafLab: all five conditions,
  audit/calibration filters, class breakdown, error-only prediction inspection,
  JSON download. Live upload inference is explicitly offline when no GPU backend
  is connected; saved predictions are never substituted for a new upload.
- The optimized four-condition queue completed in 799.35 seconds including
  loading/evaluation. Each new condition trained in 171.54–175.44 seconds. The
  original whole-photo baseline used the earlier slow execution kernel; these
  are operational timings, not a matched speed benchmark. BF16 kernel rounding
  differences and interrupted attempts are retained.
- Source: `outputs/leaf_recognition/automatic_20261013/completed/`, byte-pinned
  original JSON from the verified remote bundle. Manifest SHA-256:
  `bd43a01b35807f5937bd360eb3989a5b1b072a0a36fc4a0080b8740fded45089`.
- Independent Mac archive: `outputs/preservation/leaflab_recognition_55581615_20261014/leaflab-recognition-final7-20261014.tar`;
  1,074 payload files / 40,480,783 raw bytes, 1,075 tar members. Every size/hash
  passed destination readback; see `final-mac-readback.json`. Includes five
  checkpoints, source versions, predictions, operators and failed/interrupted
  history; excludes reacquirable public model/dataset bytes and a redundant
  earlier backup. No local model execution or image decoding.
- Rubric: controlled evaluation, implementation, critical analysis and
  reproducibility. Main-only implementation/self-review as requested, not an
  independent academic approval. Institutional disclosure and submission review
  remain required. This is neither a finished FYP nor a proven accuracy advance.
- Files changed: saved-comparison reader, API route, recognition UI/CSS, focused
  tests, custody scripts and current records. Next handoff: review the negative
  result and the narrowly scoped improvement design before further experiments.
