# Scientific and speaking locks for the theme designer

This is a design pass. The current Flowers-only deck, narration and supplied evidence govern facts. Earlier generated references govern visual inspiration only. If two supplied materials conflict, report it and use the current source reports rather than inventing a reconciliation.

## Model and diagrams

- Compact102 uses one shared MobileNetV3-Small encoder. Ten input views are one overview plus nine fixed overlapping detail regions, not ten independent encoders or lesion detections.
- Every view produces 576 features. The attention head reads projected features. Nine weights per class sum to one.
- Detail pooling weights **raw logits**, sums across views, then applies softmax. It is not an average of per-view probabilities.
- Deployment averages the overview and pooled-detail probability vectors 50/50. The demo's other branch balances are arithmetic on stored scores, not new measured model outputs.
- DINOv2 ViT-B/14 with the retained Flowers head is a frozen **training-only teacher**. Do not draw it as a live deployment dependency.
- A combines labels and one retained global teacher target based on the historical centre crop. A is not a labels-only baseline.
- B keeps A and adds ten corresponding-region targets. Teacher input 448×448 and student input 224×224 use the same source rectangle, not identical pixels.
- C keeps B and adds the relative-view term. D preserves B's correctly matched guidance and disrupts only pairing inside that relative term.
- No unsupported attention heatmaps, invented neural connections, crop disease truth or causal explanations.

## Study and results

Official study: 102 classes, 1,020 training images, 1,020 validation images, 6,149 official-test images. Four recipes A/B/C/D × three fitted seeds 17/29/43, at a 20-epoch budget. Validation selected each checkpoint before test evaluation. These are 12 fitted students, not an ensemble or 18,447 independent test photographs.

| Contrast | Mean macro-recall difference (pp) | Individual 98.75% interval (pp) | Corrections / regressions |
| --- | ---: | --- | ---: |
| B−A | +4.3956 | +3.6805 to +5.1030 | 1,182 / 417 |
| C−A | +4.8712 | +4.1566 to +5.5825 | 1,215 / 367 |
| C−B | +0.4756 | +0.1001 to +0.8439 | 341 / 258 |
| C−D | +0.1764 | −0.0692 to +0.4194 | 125 / 116 |

Sources: `Evidence/FLOWERS102_FINAL_TEST_FINDINGS.md` and `Evidence/FLOWERS102_FINAL_TEST_METHODS.md`. The intervals use a four-contrast Bonferroni adjustment and are conditional on the fixed fitted models and class population. They are not a guarantee about arbitrary future training seeds. Corrections/regressions count paired seed–photo outcomes; the same 6,149 images appear across three seeds.

Headline: **86.82% A versus 91.21% B, +4.40 percentage points**. These are independently rounded from the source precision. Do not subtract the displayed rounded means to replace +4.40 with +4.39. B−A improves mean class recall in 86 classes, ties 11 and declines in five. C−D crosses zero and leaves the intended pairing explanation unresolved. Unresolved is not equivalent.

Adaptive, Bridge and feature-transfer follow-ups use already exposed validation with different protocols. Do not pool them into the official-test comparison. Feature F is B plus feature alignment, compared against C; it did not establish a gain and is not the deployed winner.

## Demo and scripts

- Current Flower Lab compares fixed A17 ordinary and B17 view-matched students on the same submitted image. Both are real local Compact102 checkpoints, using CPU float32 in this setup.
- Load opens an exact saved measured result; Run explicitly evaluates an input. Image editing, replay and branch arithmetic do not train a model.
- Selected examples are deliberate demonstrations. They are not a new accuracy estimate. Whole-study results supply the aggregate evidence.
- A high class score is uncalibrated and is not diagnostic certainty. An edited input does not automatically inherit a verified label.
- Keep the 32-page speaking order, three member scripts and five-minute demo slot. Q&A stays in its own preparation file, not hidden slides.

## Photographs and rights

`Assets/PHOTO_PROVENANCE.json` preserves the supplied provenance statements for the two included authentic images. Rights for private educational review do not automatically establish public redistribution permission. Other photographs already embedded in the current PPTX remain separate picture objects; they may be reused for the same explanation without relabelling their scientific role.

`References/Generated/` contains older image-generated design references. They may contain concept reconstructions or older labels. Do not extract a generated flower as a new research photograph or copy numerical content from those boards.
