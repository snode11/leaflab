# Evidence that can support the demo

The project studies compact multi-view recognition and teaching, with Tomato as a retrospective application and Flowers as the main controlled method benchmark. Original reports and compact source records are included under evidence/. This summary is not a replacement for their evaluation qualifications.

## Main completed Flowers result

Same Compact deployment architecture, ten deterministic views, 6,149 official-test photos, 102 unequally sized classes and separately fitted seeds 17/29/43. DINOv2 is a frozen vision-only teacher, not a language model. No teacher is required at student inference.

| Recipe | Mean macro recall | Mean overall accuracy |
|---|---:|---:|
| A: ordinary/global distillation | 86.818740% | 84.832222% |
| B: added view-matched distillation | 91.214335% | 88.979238% |
| C: B plus relative-view term | 91.689956% | 89.429175% |
| D: C with disrupted relative pairs | 91.513552% | 89.380387% |

Headline B−A is +4.395594499743916 percentage points: display **86.82% → 91.21%, +4.40 pp**, rounding each independently. The prespecified 98.75% conditional interval is [+3.680451,+5.103030] pp, conditional on the fitted seeds, not a universal guarantee.

B−A has 1,182 corrections and 417 regressions across three fits: seed–photo records, not unique independent photographs. There are 86 gaining, 11 zero-net and five losing classes. Canterbury Bells (source ID 2) loses 8.333333 pp, with four corrections/nine regressions. Fire Lily (ID 20) has zero net but one correction and one regression. Preserve all classes and outcomes.

C−B is +0.475621 pp, interval [+0.100097,+0.843894]. C−D is +0.176404 pp, interval [−0.069206,+0.419414]: the intended pairing mechanism remains unresolved. These are four different contrasts, not interchangeable wins.

## The current teaching illustration is not an interactive model

A keeps supervised branch learning plus global guidance; B adds mean-over-ten matching-view supervision at temperature 4. Shared global teaching remains in both. The final answer averages overview and pooled-detail probabilities, not ten teacher votes.

Ten historical B/17 student captures are available. They do not supply paired A/B recognition results, teacher distributions or individual-tile predictions for that photograph. Original 667×500 bytes are absent from that display projection; a 224×224 overview is not the original. Do not manufacture a teacher photo or promote these captures to official-test examples.

## Tomato evidence remains separate

- Historical exposed-development comparison: Compact 133/138 versus Qwen A43 121/138; paired 119 both correct, 14 Compact only, two Qwen only, three neither. Not independent field accuracy.
- Crop microscope: two selected examples, six saved responses. For E02 the original says Early blight and close crop says Late blight; the whole-photo reference is Leaf mold and crop truth is unavailable. The two leading crop scores differ by only about 0.03355 pp. A label change is not an established correction.
- Background check: 12 exposed photos × three conditions = 36 inputs; zero top-label flips, with raw-score changes. Not proof of background independence.
- Public diagnostic: ten uneven cases, Late blight 4/7, Early blight 1/1, community-labelled Mold 0/2. Not a reliable disease-rate estimate or a solved Late-blight problem.

All class scores are uncalibrated; a high score is not diagnostic certainty. Recorded crop/outline geometry is not a lesion annotation, causal explanation or physical second observation.

## Completed negative/supplementary work

- Adaptive teaching: separate 1,020-image exposed-validation study, Random/Additive/Nested/Cubic × three seeds. All benefit requirements were not met. Qualifying measurement counts 1/756, 0/1,020, 0/1,020 describe an interaction measurement gate, not recognition accuracy. Keep the result accessible without making it the default activity.
- Bridge: six supplementary VM/REL fits with compatible retained controls; separate population/procedure, not a repair of the adaptive gates and not the official-test result above.
- Feature transfer: separate 1,020-image exposed-validation B/C/F/F_shuffle experiment. Primary F−C mean −0.457516 pp, 95% paired interval [−1.111111,+0.196078], all three seed differences negative. No promotion, retry or hidden replacement by a favourable descriptive comparison.
- The compact catalog retains 38 historical stages; the later feature-transfer report is a separate addendum. A catalog entry is not a new model available for instant deployment.

## What new concepts may honestly claim

Recovered saved predictions can power a replay. A connected existing checkpoint can supply new inference; new outputs still need their own provenance and are not a new benchmark score. A small educational learner would be a separate new fit, not a recreation of the completed research. Treat exposed test/validation data as already observed; do not tune on it and claim fresh confirmation.

No new training or model execution was performed to create this expert package.
