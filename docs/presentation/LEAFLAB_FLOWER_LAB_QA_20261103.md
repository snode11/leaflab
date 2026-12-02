# LeafLab Flowers: separate Q&A preparation

3 November 2026. This guide is outside the 32-slide presentation. Answer directly first, then add the evidence only if requested. Speaking roles are not authorship claims.

## Purpose and models

### Q01. What is the project trying to achieve?

**Say first:** We test whether better teacher guidance improves a small flower recognizer, without needing the large teacher when we use it.

The result concerns the same Compact design under four training recipes. Flower Lab helps us inspect the trained students and their mistakes. It is not a claim that we invented image recognition or solved all flower identification.

### Q02. What exactly is the small model?

**Say first:** Compact uses one shared MobileNetV3-Small encoder to read a whole photograph and nine overlapping details.

It produces overview and detail class scores. Class-specific attention weights the detail logits. After softmax, the final method averages the two probability vectors equally. We do not average only the top two labels.

### Q03. What is the teacher, and is it running now?

**Say first:** The teacher is frozen DINOv2 ViT-B/14 with a Flowers classifier head. It helped during training and is not running in this demo.

The Flower Lab uses trained A17 and B17 Compact students on the local CPU. A larger training teacher can provide guidance without becoming part of the deployed student's inference path.

### Q04. Why Flowers rather than a practical deployment claim?

**Say first:** Flowers gives us 102 classes and defined splits for a controlled teaching comparison.

It lets us test a focused research question. We do not claim reliable open-world identification, calibrated confidence, or a validated rejection rule for unsuitable images.

## Architecture and teaching

### Q05. Why ten views?

**Say first:** The overview keeps the full scene, while the overlapping crops retain closer details.

All recipes use the same ten-view procedure. B does not receive extra student crops. The windows are deterministic, not automatic flower-part detections. The controlled study tests teaching changes rather than proving ten is the best possible number.

### Q06. Is attention an explanation of the answer?

**Say first:** It shows how the model combines its detail scores, not a proven cause of the answer.

Weights depend on view features and vary by class. Occlusion and crop experiments also measure input sensitivity, not a biological or causal explanation. We can inspect the mechanism of computation without making a stronger interpretability claim.

### Q07. What changes from A to B?

**Say first:** A already learns from labels and a global teacher target. B adds teacher guidance for matching views.

The architecture, ten inputs and training budget remain fixed. We train separate students, so their learned weights differ. Switching an A/B display is selecting those trained models; it is not retraining one model.

### Q08. Are teacher and student given identical pixels?

**Say first:** B's added view targets use the same source rectangle, resized separately. A keeps its historical global target.

A's global teacher target uses the historical centre-crop preprocessing. B's added matching regions are resized to 448 pixels for the teacher and 224 for the student. Correspondence is spatial content, not byte-identical processed pixels. Never display a student capture as though it were an unavailable original teacher tensor.

### Q09. What does the relative term add?

**Say first:** It teaches how scores change between the overview and a detail, beyond matching each view separately.

C keeps B and adds this relative objective. The C-B comparison estimates the incremental recipe benefit. It is not correct to credit C-A's entire improvement to the relative term.

### Q10. What does the disrupted control remove?

**Say first:** D changes only the pairing inside the relative term. It keeps the matched-view guidance from B.

That distinction is essential. A close C-D result leaves the tested pairing explanation unresolved. It does not show that view matching is unnecessary, nor that C and D are equivalent.

## Evaluation and results

### Q11. How did you avoid using the test set to choose a model?

**Say first:** We used training data to fit and validation data to choose a checkpoint, then evaluated fixed choices on the official test.

The split sizes are 1,020 train, 1,020 validation and 6,149 test. The main A/B/C/D study has twelve 20-epoch fits across seeds 17, 29 and 43. No checkpoint was reselected using test outcomes. Recorded overlap sensitivities remained separate checks, not proof of no unknown overlap.

### Q12. Why macro recall, not just accuracy?

**Say first:** Macro recall gives each flower class equal weight, even when class sizes differ.

For each class, calculate the share of correct answers, then average the 102 values. Overall accuracy weights every image equally. The official-test class sizes differ, so the two scores are not interchangeable.

### Q13. What is the headline result?

**Say first:** View-matched teaching raised mean macro recall from 86.82% to 91.21%, a gain of 4.40 percentage points.

The exact B-A difference is +4.3956 points, with a prespecified 98.75% conditional interval of +3.6805 to +5.1030. The endpoints and difference are independently rounded. All three fitted seeds improve. These are means across separate fits, not an ensemble result.

### Q14. Why do the rounded endpoints subtract to 4.39 rather than 4.40?

**Say first:** We calculate the difference before rounding it.

The exact means are 86.8187% and 91.2143%. The retained exact difference is +4.3956 points, which rounds to +4.40. Subtracting already-rounded display values loses precision.

### Q15. What does the uncertainty interval cover?

**Say first:** It describes the declared paired analysis with the fitted models and flower classes held fixed.

The four main macro-recall comparisons use prespecified 98.75% individual basic-bootstrap intervals, using the four-comparison Bonferroni adjustment: 1 - 0.05/4 = 98.75%. The analysis does not estimate every possible future training run, biological grouping or unknown data shift. Three fitted seeds provide a useful consistency check, not unlimited generality.

### Q16. Did the new teaching make any answers worse?

**Say first:** Yes. B corrected 1,182 seed-photo records and created 417 regressions compared with A.

These counts repeat the same test photographs across three fitted seeds. They are not counts of unique corrected photographs. At the class-average level, 86 classes improve, 11 tie and 5 worsen. Both sides belong in the presentation.

### Q17. Did the relative term work?

**Say first:** C improved over B by about 0.48 points, but the specific pairing explanation remains unresolved.

C-B is +0.4756 points with interval +0.1001 to +0.8439. C-D is +0.1764 with interval -0.0692 to +0.4194 and fails the directional rule. Recipe improvement and mechanism evidence answer different questions.

### Q18. Is this a novel algorithm or the best Flowers model?

**Say first:** We claim an implemented controlled comparison and a measured recipe improvement, not a new state-of-the-art algorithm.

We use established pretrained architectures and teacher-guidance ideas with attribution. Our contribution is the explicit implementation, controls, repeated fits, full outcomes and inspectable behavior under the stated scope. We should not claim a hardware speed benefit without comparable measurements.

## Follow-ups and the demonstration

### Q19. Why not promote adaptive or feature teaching instead?

**Say first:** We kept the result with evidence rather than assuming more machinery must be better.

Adaptive teaching did not satisfy all four requirements. Feature F adds features to B, and F-C averaged -0.4575 points with a 95% interval from -1.1111 to +0.1961 on already-examined validation images. That recipe did not justify replacement. These negative outcomes do not prove all future versions must fail.

### Q20. What does Bridge add?

**Say first:** It checks view guidance against a different baseline in a separate validation comparison.

It is a supplementary comparison against Nested, with its own protocol and 60-epoch endpoint. It does not replace the 20-epoch main study or provide another untouched official test. Keep its exact results in the source report rather than mixing populations on one leaderboard.

### Q21. Are these real models or saved scores?

**Say first:** Both modes are available and labelled. Run executes A17 and B17. Load opens an exact result already completed.

Editing the image alone only makes a draft. Queued means submitted but not necessarily running. Completed means the actual response has arrived. No score is fabricated while waiting. CPU inference is still real inference; the device changes execution speed, not whether the model is real.

### Q22. Why does the live example differ from the headline score?

**Say first:** One photograph is one prediction. The headline averages the complete official test across three fitted seeds.

The demo compares only A17 and B17, and its photo library uses 204 training references rather than unseen test cases. Uploaded and altered views may have unknown labels. A selected live example is not an accuracy estimate or a repeat of the full test.

### Q23. Does a changed answer mean the crop improved recognition?

**Say first:** No. A changed label or score demonstrates sensitivity to the input. Whether it is better needs a valid reference for that exact input.

A whole-photo label may not apply to a crop containing background or another object. We keep the submitted pixels, all class scores and both students visible. We do not hide unchanged or unfavorable outcomes.

### Q24. Does Pull apart or the branch slider run another model?

**Say first:** Inspection reads the completed answer. The branch slider recalculates a mixture of stored scores.

The recorded model uses the 50/50 probability mixture. Other mixtures are clearly labelled what-if arithmetic, not retrained or newly validated models. Captured views show which pixels entered the calculation, not why the answer is biologically correct.

### Q25. What if the live request fails during the talk?

**Say first:** We keep the failed attempt visible and use a labelled completed result if needed.

Recover the same pending request rather than submitting it twice. Do not reset the service or budget during the presentation. Saved playback has a valid explanatory role as long as it is not described as fresh inference.

### Q26. What would you do next?

**Say first:** Test whether the supported teaching gain holds beyond this setup, and design a stronger experiment for the unresolved mechanism.

Any new experiment needs a separate protocol and held-out evaluation. For real use, calibration, unsuitable-input rejection, independent photographs and performance testing remain open. No new training is required to present the completed evidence honestly.

## Demo questions and useful next work

### Q27. Why show A17 and B17, rather than C and D?

**Say first:** A and B isolate our clearest teaching change and keep the demonstration understandable.

The whole-study view still reports A, B, C and D across all three fitted seeds. The live pair is not an ensemble, the best seed chosen on this picture, or a claim that B exceeds C. Each A17/B17 checkpoint has its own learned weights.

### Q28. Why do the two large scores describe different labels?

**Say first:** Each card shows that student's top class. To compare the same answer, use Follow one class.

A's 49% for one class is not directly better than B's 46% for another class. The common-class lens compares a chosen class on the same 0-100% scale. All 102 scores remain available. These scores are not calibrated probabilities of correctness.

### Q29. Why can it name a flower when only background is visible?

**Say first:** It is a closed-set recognizer. It must choose among its 102 known categories.

Neither deployed student has a trained unknown or background class. The demo exposes that limitation instead of inventing an unvalidated confidence threshold. A validated rejection mechanism needs separate data, calibration and evaluation; it is not a cosmetic UI fix.

### Q30. Are you cherry-picking this photograph?

**Say first:** It is a deliberately selected illustration, not our evidence for average accuracy.

We state the source and keep the whole-photo answer, edited failures, unchanged outcomes and all recorded trials visible. The complete 6,149-photo study and all paired gains and harms support the research claim. The 204-photo reference library is training data, and edited pixels have unknown reference truth.

### Q31. What makes this more than a slideshow?

**Say first:** We can change the pixels, inspect what was submitted, compare two actual models, and pull apart the recorded calculation.

The tools let a presenter investigate a question rather than reveal a fixed conclusion. New inputs can be explicitly run locally; exact saved trials can be loaded for a reliable rehearsal. Loading, playback and the branch calculator are labelled, and none is described as new inference.

### Q32. Which work really needs new training?

**Say first:** No new training is needed for this presentation or these image tools.

Claims about better open-world recognition, unsuitable-input rejection, stronger robustness or a new teaching method need a separate research protocol and fresh evaluation. Calibration may fit a separate calibrator without retraining the backbone, but still needs appropriate held-out data. Do not turn a changed demo score into a new research improvement.

## Full comparison reference

| Comparison | Difference (pp) | 98.75% interval (pp) | Corrections / regressions |
| --- | --- | --- | --- |
| B-A | +4.3956 | +3.6805 to +5.1030 | 1,182 / 417 |
| C-A | +4.8712 | +4.1566 to +5.5825 | 1,215 / 367 |
| C-B | +0.4756 | +0.1001 to +0.8439 | 341 / 258 |
| C-D | +0.1764 | -0.0692 to +0.4194 | 125 / 116 |

These are mean macro-recall differences. Correction/regression counts repeat 6,149 photographs across three seeds: 18,447 seed-photo outcomes. The intervals condition on the fitted models and class set; they do not estimate arbitrary future runs. C-A is the total added-recipe gain, not the isolated relative-term gain.

## Evidence to reopen if asked

S1. `FLOWERS102_VIEW_TRANSFER_METHODS.md`: source architecture, training objectives and attribution.

S2. `FLOWERS102_FINAL_TEST_METHODS.md`, `FLOWERS102_FINAL_TEST_FINDINGS.md`, `FLOWERS102_FINAL_TEST_CLASSES.md`: exact predictions, metrics, intervals and harms.

S3. `PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md`, `FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md`, `FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md`: distinct follow-ups and decisions.

S4. Current Flower Lab receipts: exact input, model identity, execution status and response. Internal code review is not independent scientific approval.
