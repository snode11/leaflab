# LeafLab Flowers: the story every member should know

3 November 2026. Current edition: LeafLab Flower Lab. Use the matching 32-slide editable deck, three scripts and five-minute Demo Guide. Earlier editions remain historical copies, not the current speaking order.

## 1. The whole project in one minute

**Our question:** Can a large teacher help a small flower recognizer learn better, while leaving the small model able to work alone?

We built a compact recognizer that reads a whole photograph and nine closer views. Then we trained separate copies with different kinds of teacher guidance. Our main change gives the student guidance matched to each view, while keeping its architecture and input procedure fixed.

On the official Flowers test, mean macro recall increased from 86.82% to 91.21%. The extra relative term gave a smaller gain. Its disrupted-pair control left the proposed pairing explanation unresolved.

The demo lets us operate two trained students on the same image, change that image, and inspect the resulting answers. These selected examples explain behavior. The complete test provides the research result.

**Remember:** Better teaching for the same small design. Complete test for the claim. Image experiments for understanding.

## 2. Why this is useful

Flower recognition gives us a concrete task with 102 categories. Small visual differences matter, and a full photograph can contain both useful flower detail and distracting surroundings. A small recognizer is practical to run on the presentation laptop without a large teacher at inference time.

The research asks whether we can improve that fixed small design through training guidance. It does not claim that our model is the strongest possible flower classifier or ready for every real-world photograph.

Flower Lab has a different purpose: it makes model behavior inspectable. We can compare the same input across two students, investigate framing and occlusion, and see the actual ten inputs and branch scores. We do not turn one attractive example into a general accuracy claim.

## 3. How the compact recognizer works

[DIAGRAM:model]

One photograph creates one overview and nine overlapping detail crops. The same MobileNetV3-Small encoder processes all ten views. There are not ten independent backbones.

The overview branch produces scores for the 102 flower classes. Each detail also produces class scores. A separate attention head assigns a weight to each detail for each class. It uses the view features. The nine weights sum to one for each class.

The model combines weighted detail logits, then applies softmax. It averages the overview and detail probability vectors equally. The largest final score gives the predicted class.

**Keep clear:** The model uses fixed crop positions, not automatic flower-part detection. Attention weights describe a calculation; they do not prove which biological feature caused a prediction. The branch calculator in the demo explores other mixtures as arithmetic, outside the tested 50/50 method.

## 4. What changes during teaching

[DIAGRAM:recipes]

The frozen teacher is DINOv2 ViT-B/14 with a Flowers classifier head. It supplies class-score guidance during student training. The teacher is not running inside the student at deployment.

| Method | What it learns from | Question it helps answer |
| --- | --- | --- |
| A: ordinary global teaching | Correct labels and global teacher guidance | What does a teacher-guided baseline achieve? |
| B: view-matched teaching | A plus teacher guidance for matching source regions | Does added view-specific guidance help? |
| C: relative teaching | B plus guidance about overview-to-detail score changes | Does this extra term help beyond B? |
| D: disrupted relative pairing | B remains intact; only relative pairing is disrupted | Does the chosen relative pairing explain C's gain? |

A already has a teacher and already reads ten views. B does not get extra student input crops or a larger student. A retains its historical centre-crop global teacher target. B's added targets use matching source rectangles, resized separately to 448 pixels for the teacher and 224 for the student. That correspondence is not identical processed pixels. B-A tests the complete added objective, not correspondence alone.

**Remember:** B adds view guidance. C adds a relative term. D changes only that relative pairing.

## 5. How we kept the comparison fair

[DIAGRAM:data]

Use the exact split roles: 1,020 training photos teach the models; 1,020 validation photos select trained checkpoints; 6,149 official-test photos evaluate the fixed choices. All 102 classes remain in the main result.

The main study trains A, B, C and D for 20 epochs using seeds 17, 29 and 43. That is twelve separately fitted students. The student design, ten-view input recipe, budget and selection rule remain fixed. Within each seed, the comparison matches starting conditions and image order.

Macro recall first finds the correct-answer rate within each class, then averages the 102 class rates equally. Overall accuracy gives equal weight to photographs instead. Because test classes have different sizes, these metrics are not interchangeable.

The headline also averages across three fitted seeds. This is not an ensemble that combines twelve model answers.

## 6. What the completed test shows

| Comparison | Mean difference (pp) | 98.75% interval (pp) | Corrections / regressions |
| --- | --- | --- | --- |
| B minus A | +4.3956 | +3.6805 to +5.1030 | 1,182 / 417 |
| C minus A | +4.8712 | +4.1566 to +5.5825 | 1,215 / 367 |
| C minus B | +0.4756 | +0.1001 to +0.8439 | 341 / 258 |
| C minus D | +0.1764 | -0.0692 to +0.4194 | 125 / 116 |

A averages 86.8187%, B 91.2143%, C 91.6900% and D 91.5136% macro recall. The presentation rounds A and B to 86.82% and 91.21%, and independently rounds their difference to +4.40 points.

B improves over A in all three fitted seeds. It corrects 1,182 seed-photo records and regresses 417. These are paired decisions across three runs on the same photographs, not that many unique photographs. Across class-average outcomes, 86 classes improve, 11 tie and 5 worsen.

These are individual basic-bootstrap intervals using a four-comparison Bonferroni adjustment: 1 - 0.05/4 = 98.75%. The paired correction/regression counts cover 18,447 seed-photo outcomes, not independent photographs. The intervals hold the fitted models and class set fixed. They do not describe all possible future training runs. The C-D interval includes zero and its directional rule fails, so the intended pairing explanation remains unresolved. This does not establish that C and D are identical.

**The defensible conclusion:** The complete added view-guidance recipe helps this compact recognizer in the stated test. The relative term adds a smaller gain. We have not isolated a pairing-specific mechanism.

## 7. Why the later studies stay secondary

| Follow-up | What happened | Decision for this talk |
| --- | --- | --- |
| Adaptive teaching | Did not meet all four prespecified benefit requirements | Show as a bounded negative result, not recognition accuracy near zero |
| Bridge comparison | Examined view guidance against a different baseline | Separate validation supplement, not another official-test confirmation |
| Feature transfer | F added features to B; F-C was -0.4575 points, with an interval spanning zero | No supported reason to replace C under that recipe |

These use already-examined validation photographs and distinct protocols. Adaptive and Bridge use 60-epoch endpoints; the feature-transfer study uses 20 epochs. Do not merge their numbers with the official-test table.

One slide summarizes why we kept the supported result and did not promote every later idea. The detailed source reports remain in the pack for questions. We do not need to narrate every historical run.

## 8. What the demonstration actually runs

LeafLab Flower Lab compares **A17** and **B17**, two real Compact checkpoints trained using seed 17. A uses ordinary global teaching. B adds matched-view guidance. Both use the same model design and ten-view input procedure, but their learned weights differ.

The local CPU executes those trained models. CPU does not mean a simulated answer. The large DINOv2 teacher is absent during this demonstration. No training or GPU rental is needed.

| Action or state | What it means |
| --- | --- |
| Choose, crop, paint or rearrange | Make a draft input; no model has run on that draft |
| Run | Explicitly submit the stated input to the two frozen students |
| Queued or running | A request is in progress; a previous answer is not its result |
| Completed | Show the actual returned scores for the named input |
| Load | Read an exact already-completed input and result; no new execution |
| Pull apart | Inspect that completed input's captured views and branch scores |
| Response Reel | Compare completed trials without submitting new jobs |

The library contains 204 training-reference photographs, two per class. These are not unseen official-test cases. Local uploads have unknown labels. Crop, painted, covered or rearranged images may lack valid reference labels. Call a score change a score change, not automatically an improvement.

Open http://127.0.0.1:53800/flower-lab on the presentation laptop. The five-minute route is in the Demo Guide and Member 3's script: named models and whole photo; Keep / Remove; one common class score; Pull apart; branch balance and 50/50 reset; Response Reel and Whole study. The rehearsal path loads exact completed responses without spending a new inference allowance. The models remain real, and explicit fresh Run is still available.

The chosen Passion Flower is a deliberately selected, reviewed official-test example. The separate 204-photo library uses training references. Neither is a new unseen evaluation. Neither student has an unknown class, so even a background-only input returns a flower category.

**Remember:** Do not compare confidence using different top classes. Follow one class on the same 0-100% scale. A pixel divider is only valid for compatible aligned canvases; crops keep their own dimensions.

## 9. Why every tool belongs here

| Question | Tools | What the result can show |
| --- | --- | --- |
| How much information is available? | Crop, Keep / Remove, Pixel Reveal | Sensitivity to framing, selected content and context |
| Where and at what scale? | Region Scanner, Zoom Ladder | Responses to covered areas or nested windows |
| Does structure or image quality matter? | Tile Lab, Stress test | Sensitivity to rearrangement, blur and other declared edits |
| What actually entered the calculation? | Pull apart, branch calculator | Exact captures and stored branch probabilities |
| Are we hiding inconvenient examples? | Response Reel, Whole study | The recorded trail and the complete test, kept separate |

No tool retrains a student. A scan is a removal experiment, not an attention map. Tile and mask edits may be outside the training distribution. More buttons are not the contribution; the contribution is a controlled comparison whose behavior can be inspected through these tools.

## 10. How the presentation and demo fit together

**Member 1, slides 1-14:** explain the problem, compact recognizer and A/B teaching change. End with what B adds while the student stays fixed.

**Member 2, slides 15-28:** explain correspondence, the relative control, split roles, fair comparison, macro recall and the complete findings. Keep gains and harms together.

**Member 3, slides 29-32:** summarize later decisions, operate the Flowers demo, then give the limits and conclusion. The five-minute operation belongs inside the total talk, not after it.

Say one short point, point to its diagram or number, then advance. The new narration provides calculated pacing at 110 words per minute. Rehearse the actual laptop and projector to measure the real duration. Short scripts are prompts, not a reason to read every footnote aloud.

Learn these five answers together: what the student is; what B changes; why D keeps matched views; what +4.40 points measures; what the live demonstration can and cannot establish.

## 11. Sources and remaining checks

S1. `FLOWERS102_VIEW_TRANSFER_METHODS.md`: architecture and A/B/C/D objectives.

S2. `FLOWERS102_FINAL_TEST_METHODS.md` and `FLOWERS102_FINAL_TEST_FINDINGS.md`: official-test procedure, exact results, intervals, gains and harms.

S3. `PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md`, `FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md` and `FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md`: separate follow-ups.

S4. The current demo source, execution receipts and Flowers Focus browser review: exact operational behavior. Tests with generated fixtures are not fresh scientific experiments.

Before presenting, install the supplied Instrument fonts, set real member names and truthful contributions, rehearse the handovers, check projection readability and verify the local model status. Human rehearsal and assessment remain human checks. This pack does not promise a mark or independent scientific approval.
