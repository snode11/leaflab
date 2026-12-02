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
