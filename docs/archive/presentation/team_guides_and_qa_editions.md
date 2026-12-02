# Presentation Archive — Team Guides and Q&A Preparation Editions

Superseded/edition-specific team story guides, demo guides, and Q&A preparation sets from `docs/presentation/` (Aligned 44-slide, Flowers Focus, and Flower Lab editions).

Merged from **7** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/presentation/LEAFLAB_ALIGNED_QA_PREPARATION_20261102.md`](#docspresentationleaflab_aligned_qa_preparation_20261102md)
- [`docs/presentation/LEAFLAB_TEAM_STORY_GUIDE_20261102.md`](#docspresentationleaflab_team_story_guide_20261102md)
- [`docs/presentation/LEAFLAB_FLOWERS_FOCUS_DEMO_GUIDE_20261102.md`](#docspresentationleaflab_flowers_focus_demo_guide_20261102md)
- [`docs/presentation/LEAFLAB_FLOWERS_FOCUS_QA_20261102.md`](#docspresentationleaflab_flowers_focus_qa_20261102md)
- [`docs/presentation/LEAFLAB_FLOWERS_FOCUS_TEAM_GUIDE_20261102.md`](#docspresentationleaflab_flowers_focus_team_guide_20261102md)
- [`docs/presentation/LEAFLAB_FLOWER_LAB_QA_20261103.md`](#docspresentationleaflab_flower_lab_qa_20261103md)
- [`docs/presentation/LEAFLAB_FLOWER_LAB_TEAM_GUIDE_20261103.md`](#docspresentationleaflab_flower_lab_team_guide_20261103md)

---
## docs/presentation/LEAFLAB_ALIGNED_QA_PREPARATION_20261102.md

# LeafLab Q&A preparation

Aligned team edition - 2 November 2026. Forty questions for the 44-slide talk. Detailed answers stay here, outside PowerPoint. Scientific values are unchanged.

## Start here

### How to answer

Read **Say first** aloud. It is the short answer. Stop there unless the question needs more detail. **If they ask more** gives one useful expansion. **Keep clear** marks the limit you must preserve. The evidence codes point to the source register at the end.

Use a simple pattern: answer the question, give one piece of evidence, then state the important limit. Do not start with every equation or every result. A direct 20-30 second answer is usually easier to follow.

### Who leads

| Member | First responsibility | Useful questions |
| --- | --- | --- |
| 1 | Purpose, compact model, views, teacher and practical value | Q01-Q10 |
| 2 | A/B/C/D, fair comparison, results, adaptive and Bridge | Q11-Q28 |
| 3 | Feature transfer, Tomato limits and the working demo | Q29-Q40 |

These are speaking leads, not claims about who personally implemented each part. Every member should understand the whole project. If a question crosses topics, one person starts and explicitly hands over.

### Three sentences everyone should know

We started with Tomato recognition and used Flowers for a separate controlled teaching question. Adding matching-view guidance improved the same small model's mean Flowers macro recall by 4.40 percentage points in the official test. The workbench makes its behavior inspectable, but does not establish better Tomato diagnosis or explain every source of the gain.

### When you do not know

Say: "We have not measured that, so I cannot give a reliable number." Then name the specific check needed. If you forget an exact figure, open this guide. Do not guess a label, timing, accuracy or cost.

## The model and method map

### Keep these identities separate

| Name | What it means | Where it belongs |
| --- | --- | --- |
| Tomato Compact | Specialist with three disease categories | Tomato image demonstration |
| Flowers A17 and B17 | Two separately fitted Compact students with seed 17 | Default Flowers image comparison |
| DINOv2-B/14 plus Flowers head | Frozen teacher that supplies training targets | Flowers training, absent from student deployment |
| Qwen A43 | Historical vision-language comparison condition | Saved Tomato study, not the Flowers teacher |

### What the teaching letters mean

| Recipe | What the student learns from | Main question |
| --- | --- | --- |
| A | Labels and global teacher guidance | Ordinary teaching reference |
| B | A plus corresponding-view teacher guidance | Does the added view-guidance recipe help? |
| C | B plus relative detail-to-overview guidance | Does that extra term help? |
| D | B plus disrupted pairing only in the relative term | Does C's particular relative pairing matter? |

A already has a teacher. All four deploy the same student architecture and ten-view procedure. They have different learned weights. D still keeps B's correctly matched view guidance.

### The recognition calculation

One photograph supplies one overview and nine overlapping details. A shared MobileNetV3 Small encoder processes them. A class-specific attention head weights the nine detail logits. Softmax follows the weighted sum. The final answer averages the overview and detail probabilities for every class equally.

## The numbers to keep ready

### Main Flowers official test

6,149 photographs, 102 classes, four recipes and three fitted seeds. These are three separate models per recipe, not an ensemble. The primary score is mean macro recall across the three seeds.

| Recipe | Mean macro recall | Mean overall accuracy |
| --- | ---: | ---: |
| A | 86.8187% | 84.8322% |
| B | 91.2143% | 88.9792% |
| C | 91.6900% | 89.4292% |
| D | 91.5136% | 89.3804% |

| Difference | Macro-recall gain | 98.75% conditional interval |
| --- | ---: | --- |
| B minus A | +4.3956 pp | [+3.6805, +5.1030] pp |
| C minus A | +4.8712 pp | [+4.1566, +5.5825] pp |
| C minus B | +0.4756 pp | [+0.1001, +0.8439] pp |
| C minus D | +0.1764 pp | [-0.0692, +0.4194] pp |

"pp" means percentage points. Display 86.82%, 91.21% and +4.40 pp. The difference was calculated before rounding. The intervals keep the trained models fixed and do not cover every future training run.

### Six backup topics, now in this guide

| Former backup | Where to look |
| --- | --- |
| 45: exact test results | This page, Q19-Q24 and exact-result reference |
| 46: objectives and coefficients | Q11-Q18 and technical reference |
| 47: adaptive and Bridge | Q27-Q28 |
| 48: feature transfer | Q29-Q30 |
| 49: Tomato populations | Q31-Q34 |
| 50: attribution and contribution | Q04 and source register |

## Purpose and contribution

### Q01. What is the project about?

**Remember:** Better teaching, small model

**Say first:** We ask whether a larger model can teach a smaller image model more effectively. The small model then works on its own. We test the teaching change on Flowers and explore practical recognition limits with Tomato.

**If they ask more:** The controlled comparison keeps the student design and input procedure fixed. Its main change is the guidance used during training. The image workbench lets us inspect actual inputs and answers from the trained students.

**Keep clear:** The Flowers improvement is not a measured Tomato improvement.

**Evidence:** S1-S3. Main slides 1-7. Member 1 leads.

### Q02. Why use Flowers in a project that starts with Tomato?

**Remember:** Application and controlled test

**Say first:** Tomato gives us the practical recognition problem. Flowers gives us a defined benchmark for comparing teaching methods. We keep their models, class labels and conclusions separate.

**If they ask more:** The Tomato development sets had been examined repeatedly. Flowers offered 102 classes and defined training, validation and test roles. It let us evaluate a frozen teaching comparison without pretending the old Tomato examples were fresh confirmation.

**Keep clear:** A shared architecture does not make the two tasks interchangeable.

**Evidence:** S1-S4. Main slides 2-5 and 38-40. Member 1 leads.

## Practical value and ownership

### Q03. What is this useful for?

**Remember:** Compact prediction, inspectable behavior

**Say first:** The trained student can recognize images without running its large teacher. Our workbench also lets us change the input and compare real model answers. This helps us understand both useful behavior and failures.

**If they ask more:** The Flowers study supports a better teaching recipe for this compact recognizer. The Tomato tool is useful for investigating recognition problems. It still needs independent reliability and rejection testing before any field-use claim.

**Keep clear:** We have not established safe disease diagnosis, universal robustness or a deployment speed advantage.

**Evidence:** S1-S4, S9. Main slides 6, 18 and 42-44. Member 1 leads.

### Q04. What did your team contribute, and what did you reuse?

**Remember:** Implement, compare, explain

**Say first:** We built the compact recognition pipeline, compared teaching recipes and created the image workbench. We also checked gains, regressions and failed follow-ups. MobileNet, DINOv2 and knowledge distillation come from earlier published work.

**If they ask more:** Our contribution is the implemented system and its controlled evidence in this setting. Matching teacher and student views is an established idea. Each member should describe only work they can explain and personally stand behind. Disclose AI assistance according to institutional rules.

**Keep clear:** We do not claim a world-first method or independent human approval from internal AI checks.

**Evidence:** S1-S3 and attribution register. Main slide 6. Member 1 leads, others explain their actual work.

## Models and the teacher

### Q05. Which models are actually involved?

**Remember:** Student, teacher, comparator

**Say first:** Our small recognizer uses MobileNetV3 Small. Flowers training uses DINOv2 with a flower-classification head as its teacher. Qwen belongs to the earlier Tomato comparison, not the Flowers teaching model.

**If they ask more:** The Flowers Compact has 1,114,194 parameters. Its original A/B/C/D fits trained 953,474 of them. The demo normally compares A17 and B17, separate trained checkpoints with the same student design and seed.

**Keep clear:** Those Flowers parameter counts do not describe every model or every later training setup.

**Evidence:** S2-S3, S9. Main slides 11, 17-18 and 27. Member 1 leads.

### Q06. Why use a small student instead of only the teacher?

**Remember:** Teacher helps before deployment

**Say first:** We want the smaller model to work without the large teacher. Distillation gives it extra guidance while training. Our comparison asks how to use that guidance while keeping the deployed student unchanged.

**If they ask more:** The teacher is frozen when supplying these targets. It is not fine-tuned along with the student. A larger model may still perform better, but that is a different deployment choice. We have not measured every hardware or latency trade-off here.

**Keep clear:** Removing the teacher from inference is supported. A specific speedup or energy saving needs a matched measurement.

**Evidence:** S1-S3. Main slides 16-18. Member 1 leads.

## Ten views and the final answer

### Q07. Why does one photograph become ten views?

**Remember:** Context plus closer details

**Say first:** The overview keeps the whole scene. Nine overlapping crops make smaller details easier to see. The same encoder reads all ten views, so this is not ten separate networks.

**If they ask more:** Each detail covers half the source width and half its height. The positions are fixed on a three-by-three grid. Every view is resized to the student input size of 224 by 224 pixels.

**Keep clear:** The windows are not detected petals, lesions or automatically selected important regions.

**Evidence:** S2-S3. Main slides 8-12. Member 1 leads.

### Q08. How do the views become one prediction?

**Remember:** Weight details, average branches

**Say first:** The model weights the nine detail scores separately for each class. It combines them into one detail answer. Then it equally averages the overview and detail probabilities for every class.

**If they ask more:** The attention head reads image features. Weighted raw detail logits are summed before softmax. The final class is the largest value in the averaged probability vector. We do not average only the two winning classes.

**Keep clear:** The demo's adjustable branch mix is an arithmetic exploration. The tested method keeps the equal mix.

**Evidence:** S2-S3. Main slides 12-15. Member 1 leads.

## Interpreting the inside view

### Q09. Does attention prove what caused the prediction?

**Remember:** Calculation is not causation

**Say first:** No. Attention weights describe part of the model's calculation. They do not prove which visible object caused the answer. Our input inspector shows actual captured pixels and recorded branch outputs.

**If they ask more:** Changing an input and comparing the result is a useful behavior test. It can change context, scale and several features together. That still does not isolate a biological cause. The current capture receipts do not provide per-tile predictions or retained attention weights.

**Keep clear:** Do not describe crop outlines or the inspector as a disease detector or a validated explanation map.

**Evidence:** S2-S4, S9. Main slides 10, 13 and 41. Member 1 leads.

### Q10. Why fixed crops? Could the view procedure be better?

**Remember:** A controlled starting point

**Say first:** Fixed crops give every method the same input procedure. That helps us compare teaching instead of mixing several changes together. They are a controlled starting point, not a claim of the best possible views.

**If they ask more:** Some crops contain background or miss identifying details. Direct square resizing can distort shape. Adaptive selection is a possible separate experiment, but it changes both behavior and cost. It needs its own controls and evaluation.

**Keep clear:** The failed adaptive study does not prove every possible view selector must fail.

**Evidence:** S2-S3, S5-S6. Main slides 10, 25 and 35. Member 1 leads.

## A and B

### Q11. Is A a model trained without a teacher?

**Remember:** A already has teaching

**Say first:** No. A learns from correct labels and whole-photo teacher guidance. Its student still reads ten views. We call it ordinary teaching because it lacks B's added guidance for individual matching views.

**If they ask more:** The global teacher target guides the student's fused answer. Both overview and pooled-detail branches also receive supervised label losses. Comparing B with A tests added view guidance beyond an existing distillation baseline.

**Keep clear:** Do not describe the main gain as teacher versus no teacher.

**Evidence:** S2-S3. Main slides 19-20. Member 2 leads.

### Q12. What exactly changes in B?

**Remember:** Add a matching lesson

**Say first:** B keeps A and adds teacher guidance for every matching view. The teacher and student look at the same source region. The student architecture and deployment procedure stay the same.

**If they ask more:** Student views are 224 by 224 pixels. Teacher targets use the corresponding region at 448 by 448. Matching means source content, not identical processed pixels. B adds a training loss, not extra deployed teacher calls.

**Keep clear:** B changes the learning objective and available guidance. It does not change the student's ten-view count.

**Evidence:** S2-S3. Main slides 20-21. Member 2 leads.

## C and its control

### Q13. What does the relative term in C do?

**Remember:** Teach the view change

**Say first:** C keeps B and adds a lesson about how scores change between overview and detail. It asks the student to match the teacher's corresponding change. C minus B measures that extra recipe effect.

**If they ask more:** The term compares temperature-softened detail-minus-overview logit vectors. It couples information that B already receives. It does not introduce a new teacher source. On the official test, C minus B is about 0.48 percentage points.

**Keep clear:** Do not credit the full C-minus-A gain to the relative term alone.

**Evidence:** S1-S3. Main slides 22 and 33. Member 2 leads.

### Q14. What is disrupted in D?

**Remember:** Disrupt only the extra pairing

**Say first:** D keeps B's correct matching-view guidance. It changes only the teacher-detail pairing inside the relative term. C versus D asks whether that particular pairing matters beyond the guidance both already have.

**If they ask more:** The disruption is a fixed rule with no detail paired to itself. It is deterministic by image and epoch and shared across seeds. D is therefore a targeted control, not a model with all teacher guidance removed.

**Keep clear:** Do not call D fully unmatched, random labels or a no-teacher baseline.

**Evidence:** S2-S3. Main slides 23-24. Member 2 leads.

## Fairness and what remains unseparated

### Q15. How did you make the comparison fair?

**Remember:** Match the starting conditions

**Say first:** We keep the student design, data, views, training budget and model-selection rule fixed. Within each seed, the methods share the starting setup and image order. We compare separate models after training.

**If they ask more:** The original study used 20 epochs, batch 12 and the same optimizer settings. Each arm had the same validation opportunities. It selected the earliest epoch with maximum validation accuracy. Test results did not choose the seed or checkpoint.

**Keep clear:** This is a controlled comparison, not proof that we found the best possible training recipe.

**Evidence:** S2-S3. Main slides 25-27. Member 2 leads.

### Q16. Could B improve simply because it gets more teacher guidance?

**Remember:** Recipe benefit, mechanism open

**Say first:** Yes, that is part of what B changes. B minus A tests the complete added view-guidance recipe. It does not separate every effect of extra teacher information from the effect of correspondence itself.

**If they ask more:** B uses more aligned teacher targets during preparation, although deployed student computation stays the same. D tests pairing only inside C's relative term. It is not an equal-information control that removes correspondence from B.

**Keep clear:** A stronger causal explanation needs an additional controlled study, not a stronger claim from the current numbers.

**Evidence:** S1-S3. Main slides 20, 23-25 and 34. Member 2 leads.

## Data roles and repeated fits

### Q17. What are training, validation and test used for?

**Remember:** Learn, choose, then test

**Say first:** Training photographs update the model. Validation photographs choose which trained version to keep. We fixed that choice before evaluating the official test. Test results were not used to choose a better version.

**If they ask more:** Flowers has 1,020 training, 1,020 validation and 6,149 official-test photographs. Validation had already informed development. The official test supplied a frozen outcome evaluation. After seeing its results, it cannot be reused as untouched confirmation for a revised method.

**Keep clear:** The later adaptive, Bridge and feature-transfer findings use exposed validation data, not new official-test confirmation.

**Evidence:** S1-S3, S5-S8. Main slides 26 and 35-37. Member 2 leads.

### Q18. Why three seeds? Is that twelve independent datasets?

**Remember:** Separate fits, same photographs

**Say first:** We train each of four recipes with three seeds. That gives twelve fitted students. It shows how the result varies across those runs, but the photographs are the same. They are not twelve independent datasets.

**If they ask more:** The seeds are 17, 29 and 43. We evaluate each checkpoint separately and average its score by recipe. We do not ensemble the twelve. Three runs cannot establish performance over every possible future training run.

**Keep clear:** Repeated predictions on the same photo do not create new independent photos.

**Evidence:** S1-S3. Main slides 27 and 30-31. Member 2 leads.

## Reading the headline

### Q19. Why macro recall rather than ordinary accuracy?

**Remember:** Each class counts equally

**Say first:** Macro recall first measures correctness within each flower class, then averages the classes equally. Ordinary accuracy gives every photograph equal weight. The test classes have different sizes, so we report both.

**If they ask more:** The main headline averages macro recall across the three fitted seeds. B's mean macro recall is 91.2143%. Its mean overall accuracy is 88.9792%. These answer different weighting questions and should not be swapped.

**Keep clear:** On the balanced validation set, the two coincide. That does not make them interchangeable on the test set.

**Evidence:** S1-S2. Main slide 28. Member 2 leads.

### Q20. Why does 91.21 minus 86.82 show 4.40 rather than 4.39?

**Remember:** Subtract before rounding

**Say first:** We calculate the difference using the full values, then round it. The mean gain is 4.3956 percentage points, which rounds to 4.40. The two displayed percentages were rounded separately.

**If they ask more:** The result compares B with A on the 6,149-photo official test. Each recipe's headline averages three fitted seeds. It is a percentage-point change, not a 4.40 percent relative improvement and not a single-photo confidence score.

**Keep clear:** Use the exact-results table when someone wants more precision.

**Evidence:** S1. Main slides 7 and 29. Member 2 leads.

## Uncertainty and the unresolved explanation

### Q21. What does the uncertainty interval mean?

**Remember:** Fixed models, sampled photos

**Say first:** It shows uncertainty from resampling the recorded test population under our analysis rules. The trained models stay fixed. It does not cover every new training run or every real-world photograph.

**If they ask more:** We used 20,000 paired, within-class bootstrap draws and kept known exact test duplicates together. Four primary comparisons use 98.75% individual intervals with a family adjustment. Unknown subject relationships and pretraining exposure remain limits.

**Keep clear:** Do not say there is a 98.75% chance that an individual prediction is correct.

**Evidence:** S1-S2. Main slides 29 and 34. Member 2 leads.

### Q22. Does the C-versus-D result mean the method failed?

**Remember:** Gain and explanation differ

**Say first:** It leaves one explanation unresolved. B clearly improves over A under our test rules, and C adds a smaller gain over B. But C and D are too close to confirm the intended relative-pairing advantage.

**If they ask more:** C minus D is +0.1764 percentage points with an interval from -0.0692 to +0.4194. One seed has a negative difference. An interval crossing zero does not prove that the methods are identical or that the true effect is exactly zero.

**Keep clear:** Do not erase the uncertainty or present the full recipe gain as proof of the pairing mechanism.

**Evidence:** S1-S2. Main slides 33-34 and 42. Member 2 leads.

## Complete evidence and mistakes

### Q23. Did you pick only favorable seeds or images?

**Remember:** Examples explain, all results evaluate

**Say first:** The main result includes all three seeds and all official-test classes. We did not choose the best test seed. Demo images are selected illustrations, so we also show an unfavorable example and the complete study.

**If they ask more:** All twelve checkpoints produced predictions for all 6,149 photos. The records preserve class scores, confusions, changed labels and correction/regression IDs. Source and checkpoint identities link predictions to the measured inputs. Automated audits support traceability, not independent human approval.

**Keep clear:** Never use a handful of successful live or saved examples as an accuracy estimate.

**Evidence:** S1-S2, S9-S10. Main slides 27 and 30-32. Member 2 leads.

### Q24. How many answers became worse?

**Remember:** Report both directions

**Say first:** B corrected 1,182 A errors and introduced 417 new errors across the three runs. Some photographs still became worse. Across average class recall, 86 classes improved, 11 stayed the same and five declined.

**If they ask more:** Those correction totals count seed-photo records. The same photo can contribute in more than one run. They are not counts of unique corrected photos. Net correctness explains accuracy changes, while macro recall also depends on class weighting.

**Keep clear:** A better mean score does not guarantee a better answer for every class or photograph.

**Evidence:** S1 and its class appendix. Main slides 31-32. Member 2 leads.

## Dataset limits and teacher results

### Q25. Are you sure there is no leakage or duplication?

**Remember:** Checked known risks, state unknowns

**Say first:** We checked the official split and known image overlaps. We also reported fixed sensitivity analyses that excluded recorded overlaps. We cannot guarantee that every image is biologically independent or absent from all model pretraining.

**If they ask more:** The main test has 6,149 photos. The exact and conservative candidate subsets contain 6,145 and 6,111. Positive B-minus-A and C-minus-B directions persist. Historical integrity checks had decoded test images, so outcome-held is more accurate than never accessed.

**Keep clear:** The candidate subset is not a newly certified clean dataset. Unknown related subjects remain a limitation.

**Evidence:** S1-S2. Main slides 26 and 29. Member 2 leads.

### Q26. Did the teacher get 99.61%? Why not compare that directly?

**Remember:** Same population before comparison

**Say first:** That number belongs to an earlier validation result for the frozen DINO recognizer. It is not a fifth arm in our final official-test table. Comparing it directly with the test headline would mix populations.

**If they ask more:** Validation informed teacher-head and later checkpoint choices. The final test evaluated the twelve selected A/B/C/D students. We did not run a new teacher test arm in that evaluation. The project's question concerns how to teach the compact student.

**Keep clear:** Do not claim the student beats the teacher or infer a matched speed comparison from unrelated runs.

**Evidence:** S2-S3, S11. Main slides 17-18 and 26. Member 2 leads.

## Adaptive and Bridge follow-ups

### Q27. Why did the adaptive chart show almost zero?

**Remember:** Qualification, not recognition accuracy

**Say first:** Those counts measured whether a teaching-interaction check passed. They were not recognition accuracy. Only one episode qualified in the first stage, and none in the later stages. The adaptive method did not meet its benefit requirements.

**If they ask more:** The counts were 1/756, 0/1,020 and 0/1,020. The rule required at least 20% in each stage and 30 distinct qualifying anchors. A saved-data audit found no arithmetic error. Saturated training probes suggest a weak measurement design, not a proven exclusive cause.

**Keep clear:** We do not lower the threshold after seeing results. A redesigned measurement needs a new predeclared test.

**Evidence:** S5-S6. Main slide 35. Member 2 leads.

### Q28. What did the Bridge comparison add?

**Remember:** Useful supplement, separate study

**Say first:** Bridge compared fixed view-matched and relative recipes with the adaptive study's baseline. They scored higher than Nested on the already-examined validation set. The extra relative accuracy gain remained uncertain.

**If they ask more:** Nested averaged 90.654%, VM 92.647% and REL 92.712%. REL minus VM was about +0.065 percentage points with an exploratory interval spanning zero. Bridge used 60-epoch fixed endpoints and reused completed adaptive endpoints.

**Keep clear:** Bridge does not repair the failed adaptive requirements or extend the main official-test claim. Its letters differ from A/B/C/D.

**Evidence:** S7. Main slide 36. Member 2 leads.

## Feature transfer and the next experiment

### Q29. Did feature transfer fix the result?

**Remember:** No supported replacement

**Say first:** No clear gain was established over C. F adds feature guidance to B, while C adds the relative term. F scored lower than C in all three fitted seeds on the exposed validation set.

**If they ask more:** F minus C averaged -0.457516 percentage points. Its 95% paired interval was [-1.111111, +0.196078]. All twelve B/C/F/F-shuffle fits finished. F-shuffle used a same-class, cross-image feature control. We did not promote F or retry until a favorable result appeared.

**Keep clear:** Student fitting used training data. These reported outcomes were evaluated on already-examined validation photos.

**Evidence:** S8. Main slide 37. Member 3 leads.

### Q30. What would you improve next? Do you need more training now?

**Remember:** Diagnose before retraining

**Say first:** We can present the completed work without more training. For Tomato reliability, the next priority is a stronger independent test and a way to reject unsuitable inputs. New training should address a measured problem, not improve a slide.

**If they ask more:** A candidate successor needs a fixed question, data roles, controls and stopping rules before outcomes. For adaptive work, calibrate the measurement first. For field diagnosis, reliable labels and suitable healthy or unknown examples may be needed. No improvement is guaranteed in advance.

**Keep clear:** A proposal is not a completed result or authorization to claim new accuracy.

**Evidence:** S4-S6, S8. Main slides 37, 39 and 43. Member 3 leads.

## The two Tomato evidence populations

### Q31. Did Compact really outperform Qwen on Tomato?

**Remember:** Historical result with conditions

**Say first:** In the historical 138-photo development comparison, Compact matched 133 labels and Qwen A43 matched 121. That is the recorded result under those conditions. It is not a general claim that small models beat vision-language models.

**If they ask more:** The images were already exposed during development, and the systems used different input pipelines. The counts correspond to about 96.38% and 87.68%. Keep the cohort and processing differences beside the result.

**Keep clear:** Do not call this a clean equal-input architecture experiment or independent field accuracy.

**Evidence:** S4. Main slide 38. Member 3 leads.

### Q32. Why did the public-photo screen get only five out of ten?

**Remember:** A useful warning, small sample

**Say first:** It shows a real limitation on those selected public photographs. We matched five source labels out of ten. The small, purposively chosen set does not estimate everyday field accuracy, and some source labels remain uncertain.

**If they ask more:** The photos span seven known groups. A different image source can expose conditions not represented by the development examples. We should investigate the failures and collect a better independent evaluation, rather than pool this screen with the historical 138-photo result.

**Keep clear:** Public availability does not prove that a pretrained model never saw a related image.

**Evidence:** S4. Main slide 39. Member 3 leads.

## High scores on unsuitable crops

### Q33. Why does background or a healthy-looking crop get a disease label?

**Remember:** Three choices force an answer

**Say first:** The Tomato classifier has only three disease choices. It has no validated healthy, background or unknown option. An unsuitable crop can therefore receive a disease label with a high score.

**If they ask more:** Whole-photo source labels are not verified crop diagnoses. Cropping changes context and scale, not only disease evidence. The result demonstrates a closed-set recognition limitation. It does not prove disease was detected in the selected patch.

**Keep clear:** Do not turn the crop's top class into a medical or plant-pathology diagnosis.

**Evidence:** S4, S9. Main slides 3 and 40. Member 3 leads.

### Q34. Could you fix this by rejecting low-confidence answers?

**Remember:** Thresholds need their own test

**Say first:** A threshold might help, but a high score can still be wrong. Our scores are not calibrated for diagnosis. A rejection rule needs separate validation on suitable and unsuitable inputs before we can claim it works.

**If they ask more:** We would measure how many unsafe answers it rejects and how many valid inputs it wrongly rejects. The threshold should be chosen before final evaluation. Adding a warning in the interface is useful communication, but it does not repair the model.

**Keep clear:** We have no validated healthy, background or unknown rejection system to demonstrate as a solved result.

**Evidence:** S4, S9. Main slides 3, 40 and 43. Member 3 leads.

## Real inference and CPU use

### Q35. Are you running real models or replaying a mock-up?

**Remember:** Run and load are different

**Say first:** The local demo can run real trained checkpoints on an explicitly submitted input. It can also load a completed response for those exact pixels. We label those actions separately so a saved result is never presented as a new run.

**If they ask more:** Tomato uses its own specialist. Flowers normally runs A17 and B17, two separate learned students. Drawing a draft changes only the preview. A completed response links the actual input, checkpoint identity and output scores.

**Keep clear:** Never claim a previous completed answer belongs to a different unfinished drawing.

**Evidence:** S9-S10. Main slide 41. Member 3 leads.

### Q36. Why CPU? Does the teacher still run during the demo?

**Remember:** Real model, local device

**Say first:** CPU is the device running the trained student, not a substitute for the model. It lets us operate locally without a rented GPU. The DINOv2 teacher does not run in this student demonstration.

**If they ask more:** Training used GPU resources, but prediction can use the fixed checkpoint on CPU. Device choice affects speed. We should show the actual completed state rather than promise an unmeasured response time or claim CPU and GPU have identical performance.

**Keep clear:** Qwen's earlier results remain saved comparison evidence, not a live Qwen call in this route.

**Evidence:** S9-S10. Main slides 18 and 41. Member 3 leads.

## What an image interaction establishes

### Q37. What happens when you click Run, Load or draw on the image?

**Remember:** Draft, request, completed response

**Say first:** Drawing creates a draft. Run explicitly submits an input to the fixed model. Load retrieves a completed response for that exact input. Only a completed response supplies the answer shown as measured.

**If they ask more:** A pending request has not finished and may not be actively executing yet. Keep its identity and check status. Use recovery for an uncertain request rather than submitting repeatedly. Saved fallback answers must keep their original image and input boundaries visible.

**Keep clear:** Animation, a highlighted button or an edited preview is not evidence that inference completed.

**Evidence:** S9-S10. Main slide 41. Member 3 leads.

### Q38. What do painting, cropping and Pull apart actually prove?

**Remember:** Behavior tests, not accuracy tests

**Say first:** They show how fixed models respond to controlled changes in the input. Pull apart shows actual view captures and recorded branch scores. These tools make model behavior inspectable, but a few examples do not measure overall accuracy.

**If they ask more:** Keep, Hide, crop and zoom can change several visual cues at once. The branch calculator combines saved probabilities without rerunning or retraining a model. Response Reel replays completed requests. It is not a new evaluation dataset.

**Keep clear:** Input geometry is not a lesion mask, and moving the branch slider does not reproduce the official method at every setting.

**Evidence:** S4, S9-S10. Main slides 13-15 and 41-43. Member 3 leads.

## Demo choices and difficult moments

### Q39. Why show A17 and B17 if C has the highest test mean?

**Remember:** Explain the largest controlled step

**Say first:** A17 versus B17 makes the main teaching change easy to see. The full study still reports A, B, C and D across all seeds. C has the highest observed mean, and its smaller incremental gain remains in the presentation.

**If they ask more:** A single demo pair is not a best-seed selection for the reported score. The Flowers library contains training references, and selected examples are illustrative. We include a regression and open the whole study rather than treating one image as the verdict.

**Keep clear:** Do not claim A17 and B17 alone establish the three-seed test result or that library images are unseen test cases.

**Evidence:** S1, S9-S10. Main slides 27, 33 and 41. Member 3 leads.

### Q40. What if a run fails, disagrees with the label or you cannot answer?

**Remember:** Show the state, state the limit

**Say first:** We keep the actual outcome visible. If the run fails, we say so and use a clearly labelled saved example. If the model is wrong, we explain the limitation. If we have not measured something, we do not guess.

**If they ask more:** A saved result must belong to the same completed input. A model disagreement does not automatically prove the source label is wrong. Separate a technical request failure from a scientific recognition error. Ask to consult the exact source when precision matters.

**Keep clear:** No invented results, hidden failures, new claims from cherry-picked examples or promises of guaranteed future gains.

**Evidence:** S9-S10. Main slides 39-44. Member 3 leads; the relevant member answers the follow-up.

## Exact-result reference

### Every fitted official-test model

| Recipe | Seed | Correct / 6,149 | Macro recall | Accuracy |
| --- | ---: | ---: | ---: | ---: |
| A | 17 | 5,202 | 86.3549% | 84.5991% |
| A | 29 | 5,213 | 87.0147% | 84.7780% |
| A | 43 | 5,234 | 87.0866% | 85.1195% |
| B | 17 | 5,466 | 91.0939% | 88.8925% |
| B | 29 | 5,478 | 91.3520% | 89.0877% |
| B | 43 | 5,470 | 91.1971% | 88.9576% |
| C | 17 | 5,475 | 91.1712% | 89.0389% |
| C | 29 | 5,512 | 91.8503% | 89.6406% |
| C | 43 | 5,510 | 92.0484% | 89.6081% |
| D | 17 | 5,469 | 91.0784% | 88.9413% |
| D | 29 | 5,519 | 91.8671% | 89.7544% |
| D | 43 | 5,500 | 91.5952% | 89.4454% |

### Paired gains and harms

| Comparison | Corrections | Regressions | Net correct records |
| --- | ---: | ---: | ---: |
| B minus A | 1,182 | 417 | +765 |
| C minus A | 1,215 | 367 | +848 |
| C minus B | 341 | 258 | +83 |
| C minus D | 125 | 116 | +9 |

These are seed-photo records across the same 6,149 photos and three seeds. They explain accuracy changes, not macro recall by simple subtraction. Exact class-level results remain in S1's class appendix. No subset above is an independent new dataset.

## Technical reference, only when asked

### Frozen original training settings

| Setting | Original A/B/C/D study |
| --- | --- |
| Updates | 20 epochs, batch size 12 |
| Optimizer | AdamW; heads learning rate 0.001, trainable encoder blocks 0.0001 |
| Regularization | Weight decay 0.0001; no random augmentation |
| Trainable subset | Encoder blocks indexed 8 onward; earlier weights and all BN running statistics fixed |
| Selection | Earliest maximum validation accuracy; same opportunities for every arm |
| Views | Overview plus nine half-width, half-height fixed regions |
| Teacher and student inputs | Corresponding regions at 448 x 448 and 224 x 224 |

### Objective dictionary

| Symbol | Meaning |
| --- | --- |
| H | Equal average of overview and pooled-detail supervised cross-entropy |
| K | Temperature-scaled global teacher distillation to the fused student answer |
| G | 0.75 H + 0.25 K |
| V | Mean teacher-to-student distillation over ten corresponding views |
| R | Mean distillation between nine detail-minus-overview logit differences |
| R_pi | Same relative term, with teacher-detail pairing disrupted only there |

Temperature T = 4. A = G. B = G + 0.25 V. C = G + 0.25 V + 0.10 R. D = G + 0.25 V + 0.10 R_pi. Distillation uses the T-squared scaling recorded in S2-S3. Explain the idea before quoting coefficients. The exact KL direction, transformations and permutation are specified in S2-S3.

The relative term supplies an additional coupling of existing view information. It is not a new source of teacher observations. Historical global targets and the new aligned targets have distinct preprocessing provenance; "global" and "aligned overview" should not be silently equated.

## Team practice

### Answer the question, not the whole project

For a question about the method, explain what changed and what stayed fixed. For a result question, name the population, comparison and metric before the number. For a demo question, name the actual model, input and Run-versus-Load state. For a limitation, acknowledge it and name the specific next check; do not promise a gain.

### One short rehearsal for all three members

First, each member answers their assigned questions using only the Remember cues. Then swap roles and ask one difficult question from another section. Keep the first answer short. Add detail only when the questioner asks for it. Practise one wrong model answer and one unfinished request without covering either up.

Use handovers such as: "I will answer the model part. My teammate can explain the test." Or: "The short answer is yes, under this study's conditions. Here is the important limit."

### Easy words

| Term | Plain explanation |
| --- | --- |
| Checkpoint | A saved set of learned model weights |
| Seed | A number controlling random choices in one training run |
| Logits | Raw class scores before softmax |
| Macro recall | Average correctness within classes, giving every class equal weight |
| Distillation | Training a student with guidance from a teacher model |
| Calibration | Checking whether stated confidence matches observed correctness |
| Regression | A case the reference got right but the candidate got wrong |

## Sources behind these answers

Paths below are repository-relative. The source documents, not the short spoken summaries, govern exact implementation and evidence. This guide uses existing results only. It does not add a model run, a new statistical analysis or external scientific approval.

S1. `docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md` and `FLOWERS102_FINAL_TEST_CLASSES.md`: every test result, contrast, class and limitation.

S2. `docs/research/FLOWERS102_FINAL_TEST_METHODS.md`: protocol, objectives, split roles, overlap sensitivities, bootstrap and audits.

S3. `docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md`: original training, target provenance, architecture and attribution.

S4. `docs/expert_demo_handoff/2026-10-30-ambitious/02_RESEARCH_AND_EVIDENCE.md`: separate Tomato populations, saved examples and inspectable-data boundaries.

S5. `docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md`. S6. `docs/research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md`: adaptive outcomes and bounded diagnosis.

S7. `docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md`. S8. `docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md`: separate exposed-validation follow-ups.

S9. `docs/WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md`. S10. `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md` and the aligned member scripts delivered in this pack: tested demo boundaries, member handovers and conditional speaking cues. The older audit's 50-slide references describe its historical delivery, not the current 44-slide main deck.

S11. `docs/research/FLOWERS102_DINOV2_FINDINGS.md`: historical teacher validation result, not the student official-test table.

### Attribution to retain

Credit the Oxford Flowers 102 dataset and the actual Tomato image sources. Credit MobileNetV3 (Howard and colleagues), DINOv2 (Oquab and colleagues), knowledge distillation (Hinton, Vinyals and Dean), and prior consistent-view distillation work (Beyer and colleagues). Related relative/logit work includes Jin, Wang and Lin. These references are recorded in the source methods and the original presentation notes. This is not a fresh exhaustive novelty review.

The assigned speaking leads do not establish personal authorship. Before presenting, all three members must verify their own contribution descriptions and follow the institution's rules on citation and AI assistance.

## docs/presentation/LEAFLAB_TEAM_STORY_GUIDE_20261102.md

# LeafLab: understand the whole project

Aligned team edition - 2 November 2026

This is the reading guide for our 44-slide presentation, three speaking scripts, five-minute demo and separate Q&A. It explains the connections between them. It does not change the demo or add a research result.

## 01. Start with the whole story

**Our question:** Can better teaching improve a small image recognizer without needing the large teacher when we use it?

**Our answer:** In the controlled Flowers study, adding view-matched guidance improved the same compact model's mean macro recall from 86.82% to 91.21%. The larger teacher was used for training guidance, not for the student's predictions in the demo.

**Why Tomato is here:** Tomato supplied the original practical problem: recognizing leaf conditions. Its reliability problems motivated careful evaluation. Flowers supplied a separate, defined benchmark for testing the teaching change. We did not measure that Flowers teaching improved Tomato diagnosis.

**What we built:** A compact recognizer, controlled teaching experiments, and an image workbench that exposes actual inputs, outputs and mistakes.

[DIAGRAM: story]

### Say it in one minute

We started by comparing small specialist models and larger vision-language models on Tomato leaves. The small model was useful in our development comparisons, but public images exposed important limits. We then used Flowers to ask a more controlled question: could a stronger teacher help the same small model learn better? Every student kept the same ten-view design. We changed its training guidance. Matching that guidance to each view improved the full Flowers test result. An extra relative term added a smaller gain, but its intended explanation remains uncertain. Our demo lets us change images and inspect real responses. It explains the models; the complete test, not a few demo images, supports the research claim.

**Remember:** Tomato motivates. Flowers tests. The workbench lets us inspect.

## 02. Why the project took this path

The project evolved. The table below is the reasoned path supported by its records, not a claim that every early experiment was planned as one sequence.

| Question we faced | What the evidence told us | Decision |
| --- | --- | --- |
| Can a general VLM replace or help the Tomato specialist? | Particular specialist/VLM, referral and voting comparisons did not establish a universal winner or a reliable automatic override. | Keep their conditions and failures. Do not promise that more model calls mean better answers. |
| Can the old Tomato examples confirm each new idea? | The development photographs had been examined repeatedly. Fresh data intakes also had unresolved suitability or integrity issues. | Keep Tomato as the application track; use a defined Flowers benchmark for the teaching experiment. |
| Can changing Compact's aggregation help? | Coverage and adaptive fusion candidates did not beat their matched reference under their advance rules. | Retain the original shared encoder and equal branch mixture. |
| Is stronger guidance available? | Frozen DINOv2 with a fitted head gave a strong separate validation result. Ordinary distillation improved its matched student control. | Study the teacher's guidance more directly. |
| Should each view get a matching lesson? | B exceeded A on the full official test across all three fitted seeds. | Keep the supported recipe result and report its harms too. |
| Does every more complex follow-up improve it? | Relative pairing remained unresolved; adaptive and feature-transfer candidates did not meet their own benefit requirements. | Keep the negative findings. Do not replace the stronger evidence with a more attractive story. |

**The research contribution is the implemented comparison and evidence, not a claim that we invented every component.** MobileNetV3, DINOv2, distillation and consistent-view teaching have prior work. Our contribution includes implementing the system, testing specific changes with controls, recording failures and making the model's behavior inspectable. [S1-S4, S8-S12]

## 03. Know which model we mean

| Name you hear | What it is | When it is used |
| --- | --- | --- |
| Tomato Compact | Our fixed three-category specialist: Early blight, Late blight, Leaf mold | Tomato recognition and input experiments |
| Flowers Compact | Small recognizer with a shared MobileNetV3-Small encoder and 102 flower classes | All main A/B/C/D student recipes |
| A17 / B17 | Two separately trained Flowers students, both using seed 17; A has ordinary teaching and B adds view-matched guidance | The default Flowers demo comparison |
| DINOv2 ViT-B/14 plus Flowers head | The frozen visual teacher and fitted class head | Supplies training guidance; absent from student inference |
| Qwen A43 | A particular historical vision-language comparison condition | Saved Tomato evidence, not the Flowers teacher or a live default demo call |

The Flowers student has 1,114,194 total parameters; 953,474 were trainable in the original A/B/C/D fits. These are not the parameter counts of Tomato, Qwen or DINO. The generic DINO encoder has 86,580,480 frozen parameters. Counts explain scale, not a guaranteed speed advantage. [S2-S4]

### Three distinctions to say clearly

**Architecture versus weights:** A and B use the same design, but their learned weights differ. Switching between them is not a cosmetic change to the same model.

**Teacher versus human presenter:** The teacher is a model supplying numerical guidance during training. It is not the teammate explaining the slides.

**Training versus deployment:** Training changes weights. Inference runs fixed weights on pixels. CPU inference is still a real model execution; it is not a mock-up.

## 04. Understand the data before the numbers

| Flowers population | Size | Job |
| --- | --- | --- |
| Training | 1,020 photographs; ten per class | Update the student; supply the image IDs for teacher targets |
| Validation | 1,020 photographs; ten per class | Development, declared setting choices and checkpoint selection |
| Official test | 6,149 photographs across 102 classes | Evaluate the already selected and frozen models |

[DIAGRAM: data]

There was no final train-plus-validation refit. The main four-recipe study trained for 20 epochs per fit. The selected checkpoint was the earliest epoch with maximum validation accuracy. Final testing added no training. [S2-S3]

Generic pretraining matters: Compact starts from ImageNet weights and DINO starts from generic pretrained weights. Ten labeled training images per class means limited downstream supervision, not that the models learned all vision from ten images.

The test images had been decoded during integrity checks, so say **held from model-outcome development**, not never accessed. Fixed sensitivity analyses also used 6,145 and 6,111 photos after recorded overlap exclusions. Those checks do not certify the absence of every related plant, unknown duplicate or pretraining exposure.

**Keep the populations separate.** The main official test, exposed validation follow-ups, historical Tomato development set, selected public-photo screen and demo library have different roles. Their scores must not become one leaderboard or one combined accuracy.

## 05. How one photograph becomes an answer

One photograph supplies **one overview and nine overlapping details**. Each detail covers half the source width and half its height, at fixed positions on a three-by-three grid. Each student view is resized directly to 224 x 224. These windows are not detected petals or diseased regions. [S3-S4]

[DIAGRAM: model]

**Overview:** The shared encoder turns the whole-photo view into features. A classifier turns them into scores for the 102 classes, then probabilities.

**Details:** The same encoder processes each of the nine views. Detail features feed two heads: one produces raw class scores, the other produces class-specific attention weights. The attention head does not receive the class scores as its input.

**Pool:** For each class, attention weights across the nine details sum to one. The model first combines the raw detail scores with these weights. Softmax is applied after pooling, not separately averaged from each tile.

**Fuse:** For every class, take half its overview probability and half its pooled-detail probability. The highest combined class is the final label. We average whole score vectors, not just two winning labels.

**Keep clear:** Attention is a calculation, not a verified explanation. The inspector shows captured inputs and branch outputs, not invented per-tile predictions or attention values.

## 06. What changes in the teaching

A already uses the teacher and all ten student views. B does not gain its result by receiving ten views while A receives one. The change is the training guidance attached to those views. [S2-S4]

[DIAGRAM: recipes]

| Recipe | Easy explanation | What it tests |
| --- | --- | --- |
| A - Ordinary | Learn from labels and the teacher's global answer | Existing distillation reference |
| B - View matched | Keep A; add teacher guidance for each corresponding view | Does the added view-guidance recipe help? |
| C - Relative | Keep B; add guidance about detail-to-overview score changes | Does the extra relative term help? |
| D - Disrupted control | Keep B; disrupt only the teacher-detail pairing in C's extra term | Does that relative pairing explain the increment? |

Teacher and student use corresponding source regions, but at different resolutions: 448 x 448 for the aligned teacher and 224 x 224 for the student. The earlier global teacher target has its own center-crop preprocessing. Same source region does not mean identical processed pixels.

The relative term teaches how class preferences change between a detail and the overview. It couples information already supplied by view guidance; it is not a new teacher source. D still receives B's correctly matched view guidance.

**Three questions, three comparisons:** B minus A tests the main recipe. C minus B tests the extra relative lesson. C minus D tests its particular pairing explanation. Do not answer all three with the same headline gain.

## 07. What makes the test a controlled comparison

Four recipes times three fitted seeds gives **twelve trained students**. Seeds 17, 29 and 43 produce separate fits, not twelve new datasets or a twelve-model voting system.

Within each seed, the methods shared initial common parameters and training order. They used the same images, student architecture, ten-view input procedure, optimizer settings, 20-epoch budget, batch size 12 and validation selection rule. Each fit had 1,700 optimizer updates. The initial shared setup was matched; the trained weights were allowed to differ. [S2-S4]

After selecting the twelve checkpoints, the evaluation reproduced their earlier validation outputs before admitting the official test. Then it produced predictions for every official-test photo, sealed the predictions and scored them. Test scores did not choose a preferred checkpoint or seed.

### Fair does not mean every effect is isolated

B adds more specific teacher guidance and a new loss. Its comparison with A does not isolate every effect of additional teacher information from correspondence itself. D is a control for the relative term, not an equal-information control that removes view correspondence from B.

Training preparation also costs work. Aligned teacher targets were prepared for 10,200 training views. The deployed student still uses the same architecture and inference procedure. That supports **no teacher call at student inference**, not a universal latency, energy or price advantage.

### Engineering success is not scientific success

Checks of model state, score reproduction, input identities and result files show that the experiment executed as intended. They do not turn a negative comparison into a positive finding. Internal AI reviews are not independent human or scientific approval.

## 08. Read the headline correctly

The headline is **mean macro recall over three fitted seeds on the 6,149-photo official test**. Macro recall measures recall within each class and averages the 102 classes equally. Overall accuracy instead weights every photograph equally. The test classes have unequal sizes. [S1-S2]

| Recipe | Mean macro recall | Mean overall accuracy |
| --- | --- | --- |
| A - Ordinary | 86.8187% | 84.8322% |
| B - View matched | 91.2143% | 88.9792% |
| C - Relative | 91.6900% | 89.4292% |
| D - Disrupted | 91.5136% | 89.3804% |

**The main gain: B minus A = +4.3956 percentage points, displayed as +4.40.** Calculate the difference before rounding the endpoint values. That is why 91.21 minus 86.82 on the slide appears to give 4.39.

| Comparison | Mean macro-recall difference | 98.75% conditional interval |
| --- | --- | --- |
| B minus A | +4.3956 pp | +3.6805 to +5.1030 pp |
| C minus A | +4.8712 pp | +4.1566 to +5.5825 pp |
| C minus B | +0.4756 pp | +0.1001 to +0.8439 pp |
| C minus D | +0.1764 pp | -0.0692 to +0.4194 pp |

The intervals use 20,000 paired within-class bootstrap draws under the recorded clustering rules, with four-comparison adjustment. They keep the trained models and class set fixed. They do not describe uncertainty over all new training runs, all future tasks or the correctness of one image prediction.

**Say:** Matching-view teaching improved the same compact recognizer under this test. The extra relative term gave a smaller increment, while its pairing explanation remained unresolved.

## 09. Keep gains, harms and uncertainty together

B improved over A in all three fitted seeds. Across the repeated seed-photo records, it corrected **1,182** A errors and introduced **417** new errors. Those are not 1,182 distinct photographs: the same photo can contribute in several runs. [S1]

Across mean class recall, **86 classes improved, 11 stayed the same and 5 worsened**. A better aggregate does not guarantee a better label for every flower or class.

### Why D is still strong

D keeps the powerful matched-view lesson from B. It only disrupts the extra relative pairing. Its strong result is therefore not evidence that it had no teacher or no view guidance.

C minus D has an interval crossing zero. We cannot confirm the planned relative-pairing explanation. We also cannot conclude that the methods are equivalent or that the true difference is exactly zero.

### Why the old 99.61% is not the headline

That number is DINO's earlier validation result: 1,016 of 1,020 labels matched. DINO was not a fifth arm in the official-test table. Comparing its validation score with a student's test score would mix populations and selection histories.

### How we avoid cherry-picking

The main finding uses all twelve selected checkpoints, all 102 classes and all official-test photos. The demo deliberately shows both a favorable and an unfavorable example. We identify them as examples and return to the complete study. Neither a successful live crop nor a replayed correction becomes an accuracy estimate.

**Remember:** A real improvement can still make some answers worse. Reporting that is part of the result, not an embarrassment to hide.

## 10. What the follow-ups asked

These are separate studies evaluated on already-examined validation photos, not extra arms of the official test. Adaptive teaching and Bridge used 60-epoch endpoints; feature transfer used its own matched 20-epoch B/C/F/F-shuffle fits. Keep their controls and results separate. [S8-S12]

| Study | Question and outcome | Decision |
| --- | --- | --- |
| Adaptive teaching | Could a controller select useful teaching-view sets? Random, Additive, Nested and Cubic completed twelve fixed trajectories and the required time-matched controls. The four benefit requirements were not met. | Do not promote the adaptive claim. |
| Bridge VM / REL | How do fixed view-matched and relative recipes compare at the adaptive study's 60-epoch endpoints? Nested 90.654%, VM 92.647%, REL 92.712% on exposed validation. REL minus VM was only about +0.065 pp with an interval crossing zero. | Keep it as a supplement, not a rescue of failed adaptive requirements. |
| Feature transfer | Would matching internal teacher features help? Twelve B/C/F/F-shuffle fits. F is B plus features, not C plus features. F minus C averaged -0.4575 pp, with all three seed differences negative and an interval spanning zero. | No supported replacement or retry for a favorable chart. |

### Explain the near-zero adaptive chart

The counts **1/756, 0/1,020 and 0/1,020** count episodes passing a measurement rule. They are not the model's classification accuracy. The requirement was at least 20% in each stage and 30 distinct qualifying anchors; only one anchor qualified. Fixed recognition scores were around 91%, not zero.

A later saved-data audit found no arithmetic or denominator error. Saturated training probes and a limited temporary-update measurement suggest a weak assay, not a proven exclusive cause. A redesigned assay needs a new fixed protocol; lowering the threshold after the outcome would not establish the old claim.

**Naming trap:** Adaptive A means Additive and C means Cubic. In the main teaching experiment A means Ordinary and C means Relative. Say the full study and name, not the letter alone.

## 11. What Tomato does and does not establish

| Population | Recorded finding | Correct interpretation |
| --- | --- | --- |
| Historical 138 development photos | Compact 133/138; Qwen A43 121/138 | Exposed development comparison with different input pipelines, not a universal small-versus-large model verdict |
| Selected public-photo screen | Five of ten source labels matched; seven known groups | A small diagnostic warning, not an estimate of field accuracy |
| Twelve-photo background check | 36 saved inputs; no category flips | Labels stayed fixed under those saved edits; scores could still move |
| Arbitrary crop or upload | Actual model output when a request completes | Behavior on that input; generally no verified crop-level truth |

The three supported classes are Early blight, Late blight and Leaf mold. There is no validated Healthy, Background or Unknown response. The model can assign a disease name to unsuitable pixels because it must choose among its available classes. A high score is not calibrated diagnostic certainty. [S7]

The public-photo screen included seven late-blight photos and matched four source labels. It is too small and selective to settle general late-blight reliability. Public availability does not guarantee absence from generic pretraining.

### What actually needs fixing

First check the problem: label mapping, preprocessing, image source, confusion pattern and reference-label quality. Then obtain an independent evaluation with clear suitable and unsuitable populations. Test any rejection rule separately. Training may be needed after diagnosis, but a prettier interface or an arbitrary confidence threshold does not repair the model.

**We do not need new training to explain the completed project.** A new claim of reliable disease recognition, better late-blight performance or validated refusal needs new evidence. Flowers teaching results alone cannot supply it.

## 12. The demo is an experiment bench, not a new test set

The audience should always know **what input changed, which model will run, and whether the answer is new or saved**. The active model names and request state are the authority; do not announce a result before it completes.

[DIAGRAM: states]

| Action | What happens | What to say |
| --- | --- | --- |
| Select, draw, paint or rearrange | Changes a draft input only | This is the input we are preparing. |
| Run | Explicitly submits pixels to the frozen checkpoint or paired Flowers checkpoints | This input has been submitted. We will inspect the answer once it completes. |
| Load completed input | Retrieves an existing answer for exactly those pixels | This result was saved earlier for this exact input. |
| Compare / Inside the answer | Inspects completed inputs, scores and captures | We are examining the measured response, not making a new prediction. |
| Branch calculator | Recombines recorded branch probabilities | This is arithmetic on saved numbers; the tested model used the equal mix. |

Tomato runs its three-class specialist. Flowers normally runs A17 and B17 on the same submitted input. DINO and Qwen do not secretly run behind that path. The local CPU executes real trained student weights. Device choice affects speed, not whether the model is real.

The Flowers library contains 204 training-reference photos. They are not an unseen test sample. User uploads generally have unknown truth. A teacher-free live demonstration and a complete benchmark answer different questions.

If a request is pending or uncertain, preserve its identity and use status/recovery rather than repeated submission. If it fails, say so. Use an explicitly labelled saved result only with its exact original input. Do not reuse an old answer as if it belonged to a new unfinished drawing. [S13-S14]

## 13. How all the tools fit one purpose

The tools change or inspect image evidence. They do not require seven independent stories. Choose one useful experiment, follow its actual result, then return to the complete comparison. [S13-S14]

| Tool | Operation | Useful question |
| --- | --- | --- |
| Image bench | Whole photo, crop or recorded input transformation | What happens when context or scale changes? |
| Pixel Reveal | Keep or hide hand-painted pixels | Can the models still answer with this visible information? |
| Keep / Remove | Complementary edits of the same rectangle | How do responses differ when this region is retained versus covered? |
| Region Scanner | Inspect measured covered-region inputs | Where did a specified intervention change the score? |
| Zoom Ladder | Inspect completed nested crops | How does changing crop size/context affect the response? |
| Tile Lab | Test a rearranged grid against its compatible intact-grid control | Does changing spatial arrangement affect these students? |
| Response Reel | Replay completed, source-bound experiments | Can we compare the sequence without rerunning it? |

**Compare changes** keeps two input versions and both model identities visible. **Inside the answer / Pull apart** follows the exact completed input into its overview, nine details and branch outputs. The chosen image and receipt should remain the same through these inspection steps.

A scanner is an intervention-response map, not a lesion or attention map. A tile preview is not a measured per-tile class prediction. A changed label does not prove that we isolated the biological reason. Some edits change scale, background and context at once.

The five-minute route should demonstrate a real input change, two student responses, an internal calculation and an unfavorable example. Do not fill time with unnecessary clicks, staged loading or a tour of every button. The longer workshop is available for questions, not compulsory during the short talk.

## 14. How to present it as one team

| Speaker | Slides | Their job in the story |
| --- | --- | --- |
| Member 1 | 1-18 | Explain the practical problem, why Flowers is separate, the small recognizer and the training-only teacher. |
| Member 2 | 19-36 | Explain A/B/C/D, the controlled test, gains/harms, the unresolved control and adaptive/Bridge follow-ups. |
| Member 3 | 37-44 plus demo | Finish feature-transfer and Tomato limits; operate the models; return to what the evidence supports. |

These are speaking roles, not automatically claims of personal implementation ownership. Each member must verify their own contribution statement and institutional citation/AI-assistance requirements.

### Handovers

After slide 18: **My teammate will compare four teaching methods while keeping this same student design.**

After slide 36: **We kept the supported view-guidance result. My teammate will connect the remaining limits to the workbench.**

Before the demo: **I will show the trained models working on the laptop. We can run a new input or load its exact saved answer. Changing the picture alone does not run the model.**

After the demo: **The workbench helps us inspect model behavior, not measure overall accuracy.** Return to slide 42 and its scoped conclusion. Use the exact Say text in your member script.

### Rehearsal that reveals gaps

First, each member explains section 01 without reading. Then swap roles: Member 1 explains B versus A; Member 2 explains the Tomato failure; Member 3 explains pooling. If a phrase is unclear, simplify the explanation before memorizing it.

Use the member PDF's short **Say** text, its memory cue and the visible slide. Do not read every technical note aloud. Time a complete rehearsal with the five-minute demo included. The planned 20-25-minute slot is a target, not evidence that the team has rehearsed it successfully.

## 15. The storyline across all 44 slides

| Slide block | Audience question | What they should leave knowing |
| --- | --- | --- |
| 1-7 | What did you build, and why? | One project: practical problem, controlled teaching and inspectable behavior. Preview the scoped gain. |
| 8-15 | How does the small model make one answer? | One overview, nine details, shared encoding, learned detail pooling and equal branch fusion. |
| 16-18 | What is a teacher, and is it needed later? | Training guidance is separate from student prediction. |
| 19-24 | What did you change? | A already has teaching; B adds matched guidance; C adds a relation; D tests only that relation's pairing. |
| 25-28 | Was the comparison fair? | Fixed data roles, settings, selection rule, three fits per recipe and the correct metric. |
| 29-34 | What did the evidence show? | Large recipe gain, smaller relative increment, harms retained and mechanism unresolved. |
| 35-37 | Why did you stop or retain later ideas? | Each follow-up had its own question and did not replace the main claim. |
| 38-40 | Does this solve Tomato recognition? | No: historical development success and public/crop limits remain separate. |
| 41 | What can the software really do? | Operate pixels, run or load exact responses, compare students and inspect the calculation. |
| 42-44 | What is useful, and what comes next? | Teacher-free compact inference and a supported Flowers recipe; independent Tomato reliability and stronger mechanism tests remain open. |

Detailed questions stay in the separate Q&A guide. The presentation contains 44 main slides and no hidden Q&A slides. The research-history index preserves all 38 retained catalogue entries and separately lists later work. It is a navigation record, not 38 independent positive experiments.

## 16. Keep these claims straight

| Say this | Do not replace it with |
| --- | --- |
| B improves mean macro recall by +4.40 pp on the official Flowers test. | We improved Tomato diagnosis by 4.40%, or every image got better. |
| A already has global teaching and ten student views. | A has no teacher, or B simply receives more input views. |
| D keeps correct matched guidance and disrupts the relative term. | D receives random labels or no matching guidance. |
| The selected models work without a teacher call at inference. | Compact is always faster or cheaper than every larger model. |
| The C-D contrast leaves the pairing explanation unresolved. | We proved a new mechanism, or C and D are equivalent. |
| These input tools expose real behavior and failures. | The highlighted rectangle is a detected lesion or a causal explanation. |
| New independent evidence is needed for stronger Tomato claims. | We can fix reliability by changing a warning, threshold or slide. |

### What is complete, and what is still open

**Complete:** the reported studies, their retained gains and harms, the editable presentation materials, and the implemented image tools within their documented tested scope.

**Still human work:** agree who did which work, rehearse out loud, check the actual projector, and follow the institution's rules. Automated checks cannot guarantee a grade or replace human scientific review.

**Still research work if pursued:** independent Tomato evaluation, validated unsuitable-input rejection and a properly controlled successor for unresolved teaching mechanisms. These are not silently solved by this pack.

## 17. Plain-English vocabulary

| Term | Meaning in this project |
| --- | --- |
| Architecture | The model's structure and calculation. |
| Weights / checkpoint | Learned numbers, and a saved copy of them. |
| Feature | A learned numerical description of visual patterns. |
| Logit | A raw class score before softmax. |
| Softmax | Converts a vector of raw scores into normalized class preferences. Not a guarantee of correctness. |
| Distillation | Training with a teacher's outputs as well as reference labels. |
| Loss | The penalty minimized during training. |
| Seed | Controls random choices in a fit; not a new dataset. |
| Epoch | One pass through the declared training set. |
| Macro recall | Average class recall, giving each class equal weight. |
| Percentage point | Difference between two percentages. |
| Regression | A correct reference answer that the candidate makes wrong. |
| Control | A comparison designed to test a particular explanation. |
| Conditional interval | Uncertainty under stated fixed-model and sampling assumptions. |
| Closed set | The model must choose among supported labels, even for unsuitable input. |
| Replay | Read an earlier completed result; no new model call. |
| Provenance | The recorded identity and origin linking input, model, settings and result. |

## 18. Sources and the complete record

Paths below are relative to the repository. The bundle includes the compact source reports in its `Evidence` folder so a teammate can inspect them offline. Exact source records govern details; simplified speaking text is not a substitute for the methods.

S1. `docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md` - all official-test results, contrasts and limitations; its companion class appendix retains all 102 classes.

S2. `docs/research/FLOWERS102_FINAL_TEST_METHODS.md` - split roles, controls, fixed evaluation, sensitivity and interval procedure.

S3. `docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md` - student architecture, objectives, view preprocessing and attribution.

S4. `docs/research/FLOWERS102_RESEARCH_REVIEW.md` - development sequence, failed alternatives and why the project moved to Flowers.

S5. `docs/research/FLOWERS102_DINOV2_FINDINGS.md` - the earlier teacher validation study.

S6. `docs/research/FLOWERS102_DISTILLATION_FINDINGS.md` - ordinary distillation and its own matched control.

S7. `docs/expert_demo_handoff/2026-10-30-ambitious/02_RESEARCH_AND_EVIDENCE.md` - separate Tomato populations, public screen, examples and data limitations.

S8. `docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md` - completed adaptive recognition, measurement, selection and cost outcomes.

S9. `docs/research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md` - saved-data measurement audit and remaining uncertainty.

S10. `docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md` - separate 60-epoch supplementary comparison.

S11. `docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md` - feature-transfer results and closeout.

S12. `catalog/research-studies.json` - 38 retained historical records, including negative findings, failed attempts and engineering resolutions. The accompanying research-history index retains their identities; later feature transfer and public/input demonstrations are listed separately.

S13. `docs/WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md` - the latest bounded actual-browser/native-model audit. Its old 50-slide delivery references are historical; this aligned pack has 44 slides with Q&A separate.

S14. `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md` - the common structure and boundaries for this refinement. The current member scripts govern the timed route; the app's current completed state governs what may be claimed during a demonstration.

Read the sources for precision, the guide for understanding, the scripts for practice, and the Q&A for questions. **Do not try to memorize every archive number. Understand the decision, know its evidence, and know the limit.**

## docs/presentation/LEAFLAB_FLOWERS_FOCUS_DEMO_GUIDE_20261102.md

# LeafLab Flowers: the five-minute demonstration

2 November 2026. Use with slide 30 of the 32-slide Flowers Focus presentation. The whole talk is planned for about 21-23 minutes, including this operation. This guide is for the presenter, not another set of slides to read aloud.

## Before the audience arrives

Open `http://127.0.0.1:53800/demo` on the presentation laptop. It now opens the full-page Flowers workshop. Keep the current service running; do not restart it or clear saved work. This local address is not a public website for another computer.

Open **Models & status**. Confirm A17 and B17 are available and read the remaining input allowance. A17 uses ordinary global teaching. B17 adds matched-view guidance. Both are real Compact checkpoints, running on the local CPU. DINOv2 is not running here.

Click the photograph name at the upper right to choose a source. **Browse 204 photos** opens the existing training-reference library; **Your photo** accepts a local file with unknown truth. Choosing a photo does not run either model. For the rehearsed route, start with Passion Flower (`flowers-74`) and keep it through the first five moves.

Keep the browser at a readable desktop scale. Check the projected view before the talk. If more space is needed, use browser full screen rather than shrinking all text. Leave the study tab and the PowerPoint deck ready to switch between.

**Remember:** Identify the models. Show the pixels. Use Run or Load accurately. Explain the change. Return to the complete study.

## The timed route

The introduction on slide 30 is inside the five-minute total. These are budgets, not instructions to wait unnecessarily. If a request takes longer, omit an optional inspection rather than rushing the conclusion.

| Time | Do this | Say this simply |
| --- | --- | --- |
| 0:00-0:45 | Switch from slide 30 to the workshop. Briefly show Models & status, then close it. Point to the chosen flower. | These are the two students from our comparison. Their weights are fixed. Only the photograph changes. |
| 0:45-1:30 | In Image bench, choose Load completed whole photo, or Run if the input is genuinely new. Read both actual returned labels. | They see the same photograph. Here are both answers, not just the one that looks better. |
| 1:30-2:35 | Open Pixel Reveal. Paint a meaningful part of the flower. Show What will be submitted. Press Run painted input once, or Load completed painted input if that exact input already exists. | Now I change the visible pixels. The preview is only a draft until I submit it. We can inspect how both students respond. |
| 2:35-3:30 | Open Inside the answer. Select an actual detail capture, then compare Whole view, Nine details and Final answer. | This is the actual input path: one overview and nine details. Detail scores are pooled; this is not a separate prediction for each tile. |
| 3:30-4:25 | Return to Image experiments, then Response Reel. Scrub the original, a crop or removed region, and the painted trial. Pause on an unchanged or unfavorable answer as well. | The recorded trail keeps the changes together. A score or label can move without proving the new answer is correct. |
| 4:25-5:00 | Open More, then Whole Flowers study. Point to the full-population result and harms. Return to slide 31. | These examples show behavior. The research claim comes from all test photos and all three fitted seeds. |

The full study is a brief closing anchor, not another presentation of every results table. Spend most of the demo operating images and inspecting actual responses.

## What each control does

**Image bench:** drag the rectangle to change framing. **Load completed region** reopens the exact saved crop and removed-window comparison. If the draft is different, the control names an explicit Run. The source photo stays pinned as a comparison.

**Pixel Reveal:** select Keep painted or Hide painted, then drag on the left photograph. The right pane shows the exact draft that will be submitted. The brush is a manual selection, not segmentation or model attention. A grey-filled edit can be unfamiliar to the model. Do not call the painted region a verified flower-part label.

**Compare changes:** put the original and a completed changed input beside each other. Click a recorded version to inspect it. Click a class name to follow that same class across the two students. Different top-class scores need not refer to the same class.

**Inside the answer:** select a captured tile to see its location in the submitted input. Whole view, Nine details and Final answer select stored branch outputs. Selecting a detail switches to the pooled-detail output and names it explicitly; it does not create a score for that tile alone.

**Response Reel:** play, pause or scrub completed trials. It runs no model. Its horizontal order is recorded input order, not training progress or time. The graph follows one selected class on the same 0-100% scale.

**More:** opens the complete study and supporting records. Image experiments returns to the chosen source. The older leaf-recognition task remains available here but is outside this Flowers-only talk.

**If you have extra time:** demonstrate Keep / Remove, Region Scanner, Zoom Ladder or Tile Lab on the same source. State the number of inputs before running a batch. Do not try all seven tools in the standard five minutes; one purposeful transformation plus inspection is easier to follow.

## A real rehearsal example, not a promised outcome

The browser check on 2 November used the original Passion Flower photograph and one fresh Keep painted input. The whole-photo reference matched B's top label but not A's. After the manually painted edit, both students preferred hard-leaved pocket orchid. The edit did not become a demonstrated improvement.

| Recorded input | A17 top class and raw score | B17 top class and raw score |
| --- | --- | --- |
| Whole-image PNG | hard-leaved pocket orchid: 49.31% | passion flower: 46.07% |
| Keep painted, 14.70% visible source pixels | hard-leaved pocket orchid: 45.80% | hard-leaved pocket orchid: 58.11% |

**Say:** The stronger teaching recipe does not make every edited input safe. Removing evidence can change its answer. That is why we keep the full test and the failures separate from a selected demonstration.

The painted input is request `fcfc0a85965b4d0da09c32fbcc124af9`, submitted-input SHA256 `84acc011c927cd09576bb2fb9ddba33a118b7006da10d0316522405a2d2ec0bf`. It completed two student forwards and zero teacher forwards. The trained checkpoints were unchanged. This is a UI/runtime acceptance test, not a new training experiment or accuracy study.

Your next painting can produce a different answer. Report what actually returns. If you replay this exact input, call it a loaded completed result. Never claim that selecting it reran the model.

## When the screen does something unexpected

| Visible state | What to do and say |
| --- | --- |
| Draft | The pixels changed, but there is no response for this draft yet. Use its explicit Run, or select an exact completed trial. |
| Queued or running | Wait for this request. Do not press another Run. A previous result is not the pending answer. |
| Completed | Check source, input and model names, then discuss the returned labels and scores. |
| Load | This input already completed. Loading is valid for explanation but is not fresh inference. |
| Failure or uncertain request | Use Recover existing request when offered. Do not submit the same work again or reset the server. Use a clearly labelled saved response if necessary. |
| No remaining allowance | Continue with saved trials. Do not reset or extend the allowance during the talk. |
| Unchanged label | Show its score changes and branch behavior. An unchanged label is a valid observation. |
| Unrelated image receives a flower label | Explain the closed 102-class choice. The system has no validated unknown-input rejection rule. |

End with the main research claim, not a dramatic single-image outcome: better view-specific teaching improved the compact recognizer in the declared full test, while failures and the unresolved pairing mechanism remain visible.

## docs/presentation/LEAFLAB_FLOWERS_FOCUS_QA_20261102.md

# LeafLab Flowers: separate Q&A preparation

2 November 2026. This guide is outside the 32-slide presentation. Answer directly first, then add the evidence only if requested. Speaking roles are not authorship claims.

## Purpose and models

### Q01. What is the project trying to achieve?

**Say first:** We test whether better teacher guidance improves a small flower recognizer, without needing the large teacher when we use it.

The result concerns the same Compact design under four training recipes. The workbench helps us inspect the trained students and their mistakes. It is not a claim that we invented image recognition or solved all flower identification.

### Q02. What exactly is the small model?

**Say first:** Compact uses one shared MobileNetV3-Small encoder to read a whole photograph and nine overlapping details.

It produces overview and detail class scores. Class-specific attention weights the detail logits. After softmax, the final method averages the two probability vectors equally. We do not average only the top two labels.

### Q03. What is the teacher, and is it running now?

**Say first:** The teacher is frozen DINOv2 ViT-B/14 with a Flowers classifier head. It helped during training and is not running in this demo.

The live workshop uses trained A17 and B17 Compact students on the local CPU. A larger training teacher can provide guidance without becoming part of the deployed student's inference path.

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

**Say first:** They use the same source region, resized separately to each model's input size.

The correspondence is spatial content, not byte-identical processed pixels. Never display a student capture as though it were an unavailable original teacher tensor.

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

The four main macro-recall comparisons use prespecified 98.75% individual basic-bootstrap intervals. The analysis does not estimate every possible future training run, biological grouping or unknown data shift. Three fitted seeds provide a useful consistency check, not unlimited generality.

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

## Evidence to reopen if asked

S1. `FLOWERS102_VIEW_TRANSFER_METHODS.md`: source architecture, training objectives and attribution.

S2. `FLOWERS102_FINAL_TEST_METHODS.md`, `FLOWERS102_FINAL_TEST_FINDINGS.md`, `FLOWERS102_FINAL_TEST_CLASSES.md`: exact predictions, metrics, intervals and harms.

S3. `PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md`, `FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md`, `FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md`: distinct follow-ups and decisions.

S4. Current workshop receipts: exact input, model identity, execution status and response. Internal code review is not independent scientific approval.

## docs/presentation/LEAFLAB_FLOWERS_FOCUS_TEAM_GUIDE_20261102.md

# LeafLab Flowers: the story every member should know

2 November 2026. Current presentation scope: Flowers only. Use the new 32-slide Flowers Focus deck and its matching scripts. Earlier decks remain historical copies.

## 1. The whole project in one minute

**Our question:** Can a large teacher help a small flower recognizer learn better, while leaving the small model able to work alone?

We built a compact recognizer that reads a whole photograph and nine closer views. Then we trained separate copies with different kinds of teacher guidance. Our main change gives the student guidance matched to each view, while keeping its architecture and input procedure fixed.

On the official Flowers test, mean macro recall increased from 86.82% to 91.21%. The extra relative term gave a smaller gain. Its disrupted-pair control left the proposed pairing explanation unresolved.

The demo lets us operate two trained students on the same image, change that image, and inspect the resulting answers. These selected examples explain behavior. The complete test provides the research result.

**Remember:** Better teaching for the same small design. Complete test for the claim. Image experiments for understanding.

## 2. Why this is useful

Flower recognition gives us a concrete task with 102 categories. Small visual differences matter, and a full photograph can contain both useful flower detail and distracting surroundings. A small recognizer is practical to run on the presentation laptop without a large teacher at inference time.

The research asks whether we can improve that fixed small design through training guidance. It does not claim that our model is the strongest possible flower classifier or ready for every real-world photograph.

The workbench has a different purpose: it makes model behavior inspectable. We can compare the same input across two students, investigate framing and occlusion, and see the actual ten inputs and branch scores. We do not turn one attractive example into a general accuracy claim.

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

A already has a teacher and already reads ten views. B does not get extra student input crops or a larger student. Matching means the same source region, resized separately for the teacher and student. It does not mean identical processed pixels.

**Remember:** B adds view guidance. C adds a relative term. D changes only that relative pairing.

## 5. How we kept the comparison fair

[DIAGRAM:data]

Use the exact split roles: 1,020 training photos teach the models; 1,020 validation photos select trained checkpoints; 6,149 official-test photos evaluate the fixed choices. All 102 classes remain in the main result.

The main study trains A, B, C and D for 20 epochs using seeds 17, 29 and 43. That is twelve separately fitted students. The student design, ten-view input recipe, budget and selection rule remain fixed. Within each seed, the comparison matches starting conditions and image order.

Macro recall first finds the correct-answer rate within each class, then averages the 102 class rates equally. Overall accuracy gives equal weight to photographs instead. Because test classes have different sizes, these metrics are not interchangeable.

The headline also averages across three fitted seeds. This is not an ensemble that combines twelve model answers.

## 6. What the completed test shows

| Comparison | Mean macro-recall difference | Prespecified 98.75% conditional interval |
| --- | --- | --- |
| B minus A | +4.3956 percentage points | +3.6805 to +5.1030 points |
| C minus B | +0.4756 percentage points | +0.1001 to +0.8439 points |
| C minus D | +0.1764 percentage points | -0.0692 to +0.4194 points |

A averages 86.8187%, B 91.2143%, C 91.6900% and D 91.5136% macro recall. The presentation rounds A and B to 86.82% and 91.21%, and independently rounds their difference to +4.40 points.

B improves over A in all three fitted seeds. It corrects 1,182 seed-photo records and regresses 417. These are paired decisions across three runs on the same photographs, not that many unique photographs. Across class-average outcomes, 86 classes improve, 11 tie and 5 worsen.

The intervals hold the fitted models and class set fixed. They do not describe all possible future training runs. The C-D interval includes zero and its directional rule fails, so the intended pairing explanation remains unresolved. This does not establish that C and D are identical.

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

The Flowers image workshop compares **A17** and **B17**, two real Compact checkpoints trained using seed 17. A uses ordinary global teaching. B adds matched-view guidance. Both use the same model design and ten-view input procedure, but their learned weights differ.

The local CPU executes those trained models. CPU does not mean a simulated answer. The large DINOv2 teacher is absent during this demonstration. No training or GPU rental is needed.

| Action or state | What it means |
| --- | --- |
| Choose, crop, paint or rearrange | Make a draft input; no model has run on that draft |
| Run | Explicitly submit the stated input to the two frozen students |
| Queued or running | A request is in progress; a previous answer is not its result |
| Completed | Show the actual returned scores for the named input |
| Load | Read an exact already-completed input and result; no new execution |
| Inside the answer | Inspect that completed input's captured views and branch scores |
| Response Reel | Compare completed trials without submitting new jobs |

The library contains 204 training-reference photographs, two per class. These are not unseen official-test cases. Local uploads have unknown labels. Crop, painted, covered or rearranged images may lack valid reference labels. Call a score change a score change, not automatically an improvement.

The five-minute route is in the separate Flowers Demo Guide and Member 3's script. Start with the named models, compare one whole photo, alter one view, inspect the complete answer, then compare the recorded trail. Keep a disagreeing or unchanged result visible if that is what happens.

## 9. How the presentation and demo fit together

**Member 1, slides 1-14:** explain the problem, compact recognizer and A/B teaching change. End with what B adds while the student stays fixed.

**Member 2, slides 15-28:** explain correspondence, the relative control, split roles, fair comparison, macro recall and the complete findings. Keep gains and harms together.

**Member 3, slides 29-32:** summarize later decisions, operate the Flowers demo, then give the limits and conclusion. The five-minute operation belongs inside the total talk, not after it.

Say one short point, point to its diagram or number, then advance. The new narration provides calculated pacing at 110 words per minute. Rehearse the actual laptop and projector to measure the real duration. Short scripts are prompts, not a reason to read every footnote aloud.

Learn these five answers together: what the student is; what B changes; why D keeps matched views; what +4.40 points measures; what the live demonstration can and cannot establish.

## 10. Sources and remaining checks

S1. `FLOWERS102_VIEW_TRANSFER_METHODS.md`: architecture and A/B/C/D objectives.

S2. `FLOWERS102_FINAL_TEST_METHODS.md` and `FLOWERS102_FINAL_TEST_FINDINGS.md`: official-test procedure, exact results, intervals, gains and harms.

S3. `PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md`, `FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md` and `FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md`: separate follow-ups.

S4. The current demo source, execution receipts and Flowers Focus browser review: exact operational behavior. Tests with generated fixtures are not fresh scientific experiments.

Before presenting, install the supplied Instrument fonts, set real member names and truthful contributions, rehearse the handovers, check projection readability and verify the local model status. Human rehearsal and assessment remain human checks. This pack does not promise a mark or independent scientific approval.

## docs/presentation/LEAFLAB_FLOWER_LAB_QA_20261103.md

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

## docs/presentation/LEAFLAB_FLOWER_LAB_TEAM_GUIDE_20261103.md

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
