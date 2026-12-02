# Evidence map and interpretation rules

Scientific source reports are included under evidence/reports. The current
frontend and API snapshots preserve more detailed values, identities and source
pins. This brief does not replace the original reports or their qualifications.

## 1. Tomato: three different evidence scopes

| Evidence | Scope | Safe use | Not established |
| --- | --- | --- | --- |
| Historical Compact vs Qwen A43 | 138 already-exposed development photos; Compact133/138, A43121/138; paired119 both correct,14 Compact only,2 Qwen only,3 neither | Explain pipeline comparison and inspect gains/harms | Independent field accuracy, architecture-only causality, clinical/agronomic diagnosis |
| Saved crop microscope | Two selected illustrative cases; six saved responses; exact original/recorded crop inputs | Trace pixels and compare actual scores/labels | Representative accuracy, crop disease truth, per-tile prediction, causal explanation |
| Context/background check | Twelve exposed photos,36 saved inputs; all labels unchanged; some raw scores change | Bounded input sensitivity; show all cases/conditions | Background independence, calibrated certainty, field robustness, new performance gain |
| Public-photo diagnostic | Ten admitted public photos: Late4/7, Early1/1, community-Mold0/2 | Honest exploratory generalization warning; keep all outcomes | Reliable field rates from tiny/uneven counts, qualified disease diagnosis, solved Late blight |

The original/crop/background scores are uncalibrated classifier outputs. A high
score is not diagnostic certainty. Approximate preserved outlines are not
symptom masks. The hypothetical branch-weight lens changes an arithmetic
illustration, never the saved measured response.

## 2. Flowers fixed teaching: the strongest completed presentation result

Same Compact deployment architecture and ten deterministic views in A/B/C/D.
Teacher: frozen vision-only DINOv2 ViT-B/14 plus a Flowers classifier, not a VLM.
No teacher required at student inference. Seeds17/29/43 are three separate fits,
not an ensemble. Canonical test:6,149 photographs,102 classes with unequal
support. Macro recall weights classes equally; overall accuracy weights photos.

| Recipe | Mean macro recall % | Mean overall accuracy % |
| --- | ---: | ---: |
| A · ordinary/global distillation | 86.8187 | 84.8322 |
| B · A plus view-matched distillation | 91.2143 | 88.9792 |
| C · B plus relative-view term | 91.6900 | 89.4292 |
| D · C with disrupted pairs in the relative term | 91.5136 | 89.3804 |

| Contrast | Mean macro delta pp | Prespecified98.75% conditional interval pp | Corrections/regressions, across three seeds |
| --- | ---: | --- | --- |
| B−A | +4.3956 | [+3.6805,+5.1030] | 1182 / 417 |
| C−A | +4.8712 | [+4.1566,+5.5825] | 1215 / 367 |
| C−B | +0.4756 | [+0.1001,+0.8439] | 341 / 258 |
| C−D | +0.1764 | [−0.0692,+0.4194] | 125 / 116 |

B−A mean source precision: A86.81874004494983%, B91.21433454469376%,
delta4.395594499743916pp. Round each independently:86.82%,91.21%,+4.40pp;
do not recompute the delta from rounded display numbers.

B−A seed macro differences:+4.7389,+4.3374,+4.1105pp. All102 classes remain:
86gain,11zero net,5loss. Class2 loses8.333333pp (4corrections/9regressions);
class20 has zero net but one correction and one regression. All changed records
are included, not only favourable examples. Counts over three seeds are
seed–photo records, not18,447 independent photos or unique corrected cases.

The complete added B recipe is supported in this study. B−A does not isolate
correspondence from all added supervision. C−D remains unresolved, not proven
equivalent or proven useless. Original fixed overlap sensitivities and conditional
bootstrap interpretation remain in the full findings report.

### Method diagram boundaries

A =0.75H+0.25K_global. B=A+0.25V. K_global supervises the fused final answer in
both; V averages matching teacher/student view supervision over all10 individual
view outputs at temperature4. H retains supervised branch learning. The final
answer averages overview and pooled-detail probabilities, not10 teacher votes.

The available flower captures are a historical B/17 example, not the official
test cases. We do not have an admitted paired A/B score comparison, measured
teacher distributions or individual-view predictions for that displayed flower.
Do not duplicate a student picture as the teacher input. Do not add invented
confidence bars, a fabricated learning curve or new class-specific explanation.

## 3. Flowers adaptive teaching: completed negative investigation

Separate exposed-validation study:1020 photos/102 balanced classes; R/A/N/C
×3seeds,60epochs and5100fixed updates each. These letters are policy names,
not the fixed-study A/B/C/D arms. Fixed means:Random90.980%, Additive90.686%,
Nested90.654%, Cubic90.850%. Overall benefit criteria not met.

Measurement:1/756,0/1020,0/1020 qualifying episodes, versus20% in each stage;
one distinct qualifying anchor versus30. This is not recognition accuracy.
Selection does not meet both controls. Recognition/cost hurdles fail. For
Nested−budget-matched Random, mean−0.065pp, nominal95% interval[−0.425,+0.294].
Keep all gates and original thresholds accessible. Negative findings can show a
research decision; they do not establish that every adaptive method fails.

## 4. Bridge supplement

Six supplementary VM/REL fits reuse compatible original controls without
rerunning R/A/N/C. Its exposed-validation population and procedure differ from
the fixed official-test study. Read the included bridge report for exact means,
intervals, budgets and all gains/harms. It does not repair failed adaptive gates
or justify a pooled cross-study leaderboard.

## 5. Latest feature-transfer attempt: not a new winning model

Separate1020-photo exposed-validation experiment, B/C/F/F_shuffle×3seeds.
F=B plus features, not C plus features. Selected means:B92.287582%, C92.875817%,
F92.418301%, F_shuffle92.352941%. Primary F−C=−0.457516pp,
95% paired interval[−1.111111,+0.196078], all3seed differences negative.
F−B and F−F_shuffle are descriptive; intervals include zero. No promotion/retry.
Do not substitute these validation numbers for official-test A/B/C/D results.

## 6. Archive and omitted materials

The research catalog contains38 retained stages with scope/source records.
The recent feature-transfer result is supplied as a separate addendum, not
silently renumbered into that catalog. Model checkpoints, teacher-target caches,
full datasets and GPU runtime are deliberately excluded. No public publication
right is implied by this private review packet; see06_RIGHTS_AND_RUN.md.
