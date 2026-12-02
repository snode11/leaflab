# Scientific and data contract

Exact source reports in `Evidence/` govern numbers. Design prose and images are not authority to alter them.

## Research question and methods

Can additional view-specific teacher guidance improve a fixed compact flower-recognizer design?

- Student: Compact102, shared ImageNet-pretrained MobileNetV3 Small encoder, 576-dimensional features, one overview and nine overlapping detail inputs, 224 × 224 per view.
- One shared encoder, not ten independent backbones. Class-specific attention weights use projected features. Detail logits are weighted and pooled, then softmaxed. Final probabilities are the equal average of overview and pooled-detail probability vectors.
- Teacher: frozen DINOv2 ViT-B/14 plus Flowers102 head. Training guidance only; absent from the current live demo.
- A: labels and ordinary global teacher guidance. Already has ten student views and a teacher.
- B: A plus corresponding-view guidance. Same student architecture and deployment inputs, different trained weights.
- C: B plus the relative overview-to-detail term.
- D: keeps B intact, disrupts only the teacher/detail pairing inside the relative term.

Do not rename B as an architecture upgrade, C as an adaptive controller, or D as a model without matched-view guidance.

## Complete official-test study

1,020 training photos; 1,020 validation photos for checkpoint selection; 6,149 official-test photos; 102 classes. Four recipes × seeds 17/29/43 = twelve separately fitted students. Twenty training epochs per fit. The evaluation uses frozen selected checkpoints, not a seed ensemble.

| Recipe | Mean macro recall |
| --- | ---: |
| A | 86.8187% |
| B | 91.2143% |
| C | 91.6900% |
| D | 91.5136% |

| Comparison | Mean difference, percentage points | Prespecified 98.75% conditional interval |
| --- | ---: | --- |
| B − A | +4.3956 | [+3.6805, +5.1030] |
| C − B | +0.4756 | [+0.1001, +0.8439] |
| C − D | +0.1764 | [−0.0692, +0.4194] |

Display **86.82% → 91.21%, +4.40 pp**, with the difference independently rounded from the exact values. These are macro recall, not accuracy or top-class score. The intervals hold the fitted models and class set fixed; they do not cover every possible future training run.

B−A improves in all three fitted seeds. Across the paired seed–photo records there are 1,182 corrections and 417 regressions. Those counts reuse the same photographs over three seeds; do not call them unique corrected photographs. Class-average outcomes are 86 improved, 11 tied and 5 worse.

The C−D interval includes zero and the required directional rule fails. The pairing explanation remains unresolved; neither equivalence nor universal failure is proven. B−A is evidence for the complete added objective, not isolated proof that correspondence alone caused all improvement.

## Current live pair

| Card | Frozen identity | Selected epoch | Role |
| --- | --- | ---: | --- |
| Ordinary · A17 | `flowers_fixed:ordinary:17` | 15 | Ordinary teacher-guided Compact |
| View-matched · B17 | `flowers_fixed:view_matched:17` | 20 | Compact with corresponding-view guidance |

A checkpoint SHA256: `4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e`.

B checkpoint SHA256: `b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd`.

Class-map SHA256: `ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9`.

These are two of the fitted students, not the three-seed mean and not DINOv2. Their real local CPU output is legitimate inference, not simulated output. CPU is the current runtime, not evidence that CPU is optimal or faster than a GPU.

## Source and input limits

- The 204-photo library is a training-reference catalogue, two per class. It is not an unseen test set and not nearest-neighbor retrieval.
- The supplied Passion Flower example is a previously examined, deliberately selected official-test photo. It can illustrate the frozen output but is not fresh confirmation or a newly sampled test.
- Local uploads have unknown truth. Crops, occluded images, brush edits and rearrangements do not automatically inherit a verified class label.
- Scores are uncalibrated class preferences. A large value is not diagnostic certainty. There is no validated unknown/non-flower rejection rule.
- The recorded detail branch is pooled. The UI cannot invent a per-tile score or actual teacher capture absent from the record.
- Original-byte, whole-image PNG and intact-grid controls are not interchangeable. Tile tests use their matching intact-grid control.

## Later studies

Adaptive teaching did not meet its joint benefit requirements. Bridge is a separate validation comparison, not another official-test result. Added feature transfer did not support promoting its tested recipe: the primary F−C mean was −0.4575 percentage points, with an interval spanning zero. Do not pool these protocols or present the near-zero adaptive qualification rate as recognition accuracy.

The final demo can focus on A/B while retaining these findings under Research. It does not need to narrate every historical experiment. It must not erase unfavorable findings to make the demonstration impressive.

## New proposals

New controls, linked motion, replay, spatial capture inspection and response-map presentation need engineering, not new training. New segmentation, abstention, robustness gains, C/D runtime support or teacher inference need separate assets/runtime/evaluation work. New training requires an explicit bounded protocol and cost decision. None is launched by this handoff.
