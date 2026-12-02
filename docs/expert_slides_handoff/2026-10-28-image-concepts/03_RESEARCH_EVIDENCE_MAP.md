# Research facts and source map

## The research in plain language

LeafLab investigates how image inputs and teacher guidance affect compact visual recognition. Tomato provides an application and diagnostic setting. Flowers supplies the main controlled method comparison. A useful presentation explains that connection without treating flower-species recognition as evidence of tomato-disease reliability.

The engineering includes compact multiview recognition, teacher-target matching, controlled recipe comparisons, paired error analysis and an evidence-backed demonstration. Distillation and view matching are established methods. The work demonstrates implementation and evaluation, not an automatically novel algorithm or clinical service.

## Never mix these populations

| Study | Population and role | Main evidence | Main-deck use |
|---|---|---|---|
| Tomato historical | 138 exposed development photos, uneven class support, different pipelines | Compact 133/138; Qwen A43 121/138 | Application comparison, slides 06–07 |
| Tomato public screen | 10 purposively sourced photos in 7 groups, three publishers | 5/10 total; Late blight 4/7 | Failure/generalisation warning, slide 08 |
| Tomato backgrounds | 12 exposed photos, 36 saved inputs | Zero top-label flips | Optional bounded demo/background reference |
| Tomato crops | Two selected cases, six saved responses | Label/score changes, no crop truth | Illustrative input-sensitivity demonstration |
| Flowers official test | 6,149 photos, 102 unequal-support classes, three seeds | A/B/C/D frozen earlier fits | Main scientific result, slides 09–17 |
| Adaptive policy | 1,020 exposed validation photos, R/A/N/C, three seeds | Benefit gates not met | Negative follow-up, slide 18 |
| Bridge supplement | Same exposed 1,020 validation population; six VM/REL fits with retained controls | VM/REL above Nested; REL versus VM uncertain | Separate follow-up, slide 19 |
| Feature transfer | Separate 1,020 exposed-validation run, B/C/F/F_shuffle, three seeds | F−C negative mean, interval spans zero | Separate negative follow-up, slide 19 |

Letters are local to each study. Official-test A/B/C/D are NOT adaptive R/A/N/C. Official-test C's test score is NOT feature-run C's validation score. Use full recipe names and the population beside numbers. Do not create a pooled ranking across rows.

## Exact official-test result

Sources: [findings](evidence/reports/FLOWERS102_FINAL_TEST_FINDINGS.md), [methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [canonical JSON](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [plot-ready values](chart-data/flowers_official_arms.csv), [contrasts](chart-data/flowers_official_contrasts.csv).

| Arm | Plain name | Mean macro recall (%) | Mean accuracy (%) |
|---|---|---:|---:|
| A | Ordinary global distillation | 86.81874004494983 | 84.83222204152437 |
| B | Added view-matched distillation | 91.21433454469375 | 88.97923781644712 |
| C | B plus relative-view term | 91.68995597417156 | 89.42917547568711 |
| D | C with disrupted relative pairs | 91.51355152103151 | 89.38038705480565 |

Display B−A as **+4.40 percentage points**, and the independently rounded arm means as **86.82% and 91.21%**. Their rounded subtraction need not equal the separately rounded delta. Macro recall averages class recalls equally. Accuracy weights photos equally; supports range from 20 to 238, so the two metrics differ.

| Contrast | Mean macro difference (pp) | Prespecified 98.75% conditional interval (pp) | Correction/regression records |
|---|---:|---|---:|
| B−A | +4.395594499743916 | [+3.6804510308843894, +5.10303035992096] | 1,182 / 417 |
| C−A | +4.871215929221725 | [+4.156635950261812, +5.582490526549539] | 1,215 / 367 |
| C−B | +0.475621429477809 | [+0.10009713282542413, +0.8438941404993908] | 341 / 258 |
| C−D | +0.17640445314004067 | [−0.06920594050758145, +0.4194140543081934] | 125 / 116 |

These are four prespecified comparisons. The 98.75% individual intervals account for the family and are conditional on the fitted seeds. They are not a confidence guarantee over all possible future training runs. Accuracy intervals are different 95% descriptive intervals. Do not replace all with “95% CI.”

B−A improves all three fitted seeds. Across classes, 86 gain, 11 have zero net change and five lose. Corrections/regressions count three seed–photo records over the same 6,149 photos, NOT unique independent people/plants/photos. Show losses as well as gains. C−D is unresolved, not proof of equivalence or that view matching does nothing. D retains correctly matched view supervision and disrupts only the relative term.

Training used 1,020 training photographs; 1,020 validation photos selected checkpoints. This test evaluated frozen selected checkpoints without new fits, test reselection, calibration, ensemble or teacher inference. Means average three models, not a three-model deployment ensemble. Outcome-held test does not mean its photos were never decoded: prior integrity/overlap checks existed. Predetermined overlap sensitivity analyses are in the source.

## Method diagram guardrails

One overview plus nine detail views enter the same Compact architecture. Shared image encoding and learned detail pooling feed overview/detail branches. The final probability is 0.5 × (overview probability + pooled-detail probability), not ten teacher votes. Teacher training targets come from frozen DINOv2 plus the retained Flowers head; DINOv2 is vision-only, not a language model. The student does not need the teacher at deployment.

A has supervised learning plus global teacher guidance. B keeps both and adds corresponding targets for all ten views. The images do not change when explaining this teaching difference: the additional supervision connections do. C adds a relative term; D disrupts pairing only in that term. Equations and coefficients are in the original methods. Label illustrative diagrams as schematics; do not invent per-view predictions or measured teacher images.

## Tomato: do not overclaim the application

[Historical summary](evidence/frozen-source-data/tomato_historical/summary.json): class support 14 Early blight / 101 Late blight / 23 Leaf mold. Paired A43 comparison is 119 both correct, 14 Compact only, two Qwen only, three neither. It is a retrospective pipeline comparison with exposed photos and different input procedures, not architecture causality or universal Compact superiority.

[Public screen](evidence/frozen-source-data/tomato_public/summary.json): total 5/10, Late blight 4/7, Early blight 1/1, community-labelled Leaf mold 0/2. Related source/leaf groups are not independent biological samples. Publisher labels are not new pathology confirmation; pretraining exposure cannot be excluded. Healthy/unknown rejection is unsupported.

[Crop records](evidence/frozen-source-data/tomato_regions/records.json): E02/T013 changes from Early blight on the full image to Late blight on the close crop. The whole-photo reference is Leaf mold and crop truth is unavailable. Do not call this a successful correction. Scores are uncalibrated. Recorded regions are not lesion annotations or saliency.

## Completed work that must not disappear

- [Adaptive results](evidence/reports/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md): measurement, selection, fixed-recognition and matched-cost requirements were not all satisfied. Measurement counts 1/756, 0/1,020 and 0/1,020 are qualifying interaction episodes, not accuracy. One qualifying anchor versus 30 required; each-stage threshold 20%. Keep this technical gate in backup, with the negative research conclusion visible in the main story.
- [Bridge](evidence/reports/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md): Nested 90.654%, VM 92.647%, REL 92.712% on exposed validation; N−VM −1.993 pp and N−REL −2.059 pp (97.5% conditional intervals below zero). REL−VM +0.065 pp, nominal95% interval [−0.458,+0.588]. Do not present a confirmed extra REL benefit or claim this repairs the adaptive gates. Historical VM means view-matched, not virtual machine.
- [Feature transfer](evidence/feature-transfer/feature-transfer-report.md): F is B plus features, NOT C plus features. Primary selected F−C = −0.45751633986928103 pp, 95% paired interval [−1.1111111111111112,+0.19607843137254888]. All seed differences negative; no promotion/retry. New feature recipe did not establish a benefit over C in this run.
- [38-stage catalogue](evidence/frozen-source-data/research_inventory.json) and [readable catalogue](chart-data/study_catalogue.md): historical stages have different protocols. Later feature transfer is a separate addendum. Catalogue coverage is not 38 successful algorithms or 38 independent confirmations.
- Historical coverage/fusion/DINO/distillation/validation and implementation reports are included in evidence/reports. Historical 99.61% DINO validation is not a competing final-test result or a score of the new student. Discuss only if useful and label the population.

## Rules for every quantitative slide

Use the source value, unit, evaluation population, direction of difference and uncertainty level. Every number gets a path/field reference in its specification. Screenshots and generated boards never override recorded data. Do not crop an axis deceptively, omit harms, advertise a general deployment speedup from an unrelated host, or label a high softmax score diagnostic certainty. No new model/data acquisition is part of this pack.
