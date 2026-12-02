# Presentation Archive — Flower Lab Member Scripts

Flower Lab Member 1–3 speaking scripts (3 November 2026 edition) from `docs/presentation/`.

Merged from **3** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/presentation/LeafLab_Member_1_Flower_Lab_Script_2026-11-03.md`](#docspresentationleaflab_member_1_flower_lab_script_2026-11-03md)
- [`docs/presentation/LeafLab_Member_2_Flower_Lab_Script_2026-11-03.md`](#docspresentationleaflab_member_2_flower_lab_script_2026-11-03md)
- [`docs/presentation/LeafLab_Member_3_Flower_Lab_Script_2026-11-03.md`](#docspresentationleaflab_member_3_flower_lab_script_2026-11-03md)

---
## docs/presentation/LeafLab_Member_1_Flower_Lab_Script_2026-11-03.md

# LeafLab Flower Lab — Member 1

3 November 2026. Slides 1–14. Read **Say** aloud, use **Remember** as a short cue, and make the **Point** action once. Member numbers describe speaking roles, not research authorship.

Shared story: more specific teaching can improve a compact flower recognizer without needing the large teacher during use. Keep the supported gain, mistakes, and unresolved pairing explanation together.

## Your pacing

Your non-demo Say text has **665 words**, about **6:03** at 110 words per minute, before pointing and handovers.

Whole talk: **21:08–22:56**, including the five-minute demo, at 110 words per minute. Allow **4–7 seconds of pointing on each of the 31 non-demo slides** (2:04–3:37 total), plus 20–35 seconds for physical speaker changes. Spoken handovers are counted separately from those physical changes. This is a calculated plan, not measured rehearsal. Do not add filler or ask the audience to enter text to fill time.

## Your slides

### 01 — LeafLab

**Remember:** Better teaching, small recognizer

**Say:** LeafLab Flower Lab asks how to improve a small flower recognizer without making it larger during use. We study one hundred and two flower classes. A large teacher helps during training, then leaves. We connect the recognizer, a controlled teaching experiment, and an image workshop.

**Point:** Point to the flower photographs, then the teacher-guidance label.

### 02 — Can better teaching help the same student?

**Remember:** Change teaching, keep design

**Say:** We compare teaching methods while keeping the small student design fixed. Each student receives the same ten views of a photograph. The training methods produce different learned weights. Our question is whether more specific guidance improves recognition, without deploying the large teacher.

**Point:** Trace the matching student diagrams on both sides.

### 03 — One project, three connected outputs

**Remember:** Build, compare, inspect

**Say:** The recognizer turns a flower photograph into class scores. The controlled study tests how to teach that recognizer. Flower Lab lets us change its input and inspect its actual answers. We combine established components and evaluate the complete system, rather than claiming every component as a new invention.

**Point:** Point across the three connected outputs.

### 04 — One photograph becomes ten views

**Remember:** One source, ten inputs

**Say:** We make ten views from one photograph. One overview keeps the whole scene, while nine closer views retain detail that shrinking can hide. These are actual saved inputs from a historical example. They illustrate the processing steps, rather than providing another official-test result for the teaching comparison.

**Point:** Point from the overview to the nine details.

### 05 — Nine overlapping regions retain detail

**Remember:** Fixed overlapping windows

**Say:** The nine windows follow fixed positions in a three-by-three arrangement. Each covers half the photograph’s width and half its height. They overlap, so a detail may appear in several views. Every region becomes a standard-size input. The system does not first detect or locate individual flower parts.

**Point:** Trace the highlighted source window to its matching detail.

### 06 — One shared encoder reads every view

**Remember:** One reader, reused ten times

**Say:** The same image reader processes all ten views. We call this reader an encoder, and use MobileNetV3 Small. Each view becomes a list of five hundred and seventy-six feature numbers. Reusing one encoder keeps the design compact. The model then turns those features into class scores and view weights.

**Point:** Trace the ten views through the shared encoder.

### 07 — Attention gives each view a weight

**Remember:** Features determine view weights

**Say:** A separate attention head gives each detail a weight for each flower class. Larger weights give that view more influence on that class. This head reads projected image features, rather than the class scores themselves. For each class, the nine weights add up to one before pooling.

**Point:** Follow the attention path from features to weights.

### 08 — Weighted scores form one detail branch

**Remember:** Weight scores before probabilities

**Say:** Each detail also has a raw score for every class. We multiply these scores by the matching attention weights and add across the nine views. Only then does Softmax turn the pooled scores into probabilities. This order matters because averaging probabilities would describe a different model from ours.

**Point:** Trace both inputs into the weighted sum and then Softmax.

### 09 — Two branches form the final answer

**Remember:** Equal branch average

**Say:** The overview and pooled details each produce class probabilities. We take an equal average for every class, then select the largest value. The branches may prefer different classes. Flower Lab can recombine stored branch scores. Fifty-fifty reproduces the deployed answer. Other balances are what-if arithmetic.

**Point:** Trace both branch arrows into the equal average.

### 10 — Labels and guidance teach different things

**Remember:** Two learning signals

**Say:** Correct labels tell the student which flower class should win. The larger teacher adds its preferences across all classes as extra guidance. These two learning signals act during training. The teacher’s scores supply a richer target, but they remain model outputs and should not be confused with perfect truth.

**Point:** Point to the correct-label signal and the teacher target.

### 11 — The Flowers teacher is a vision model

**Remember:** Frozen teacher, flower scores

**Say:** Our teacher is DINOv2, pronounced Dino vee two, with a Flowers classification head. It turns an image into scores across the same one hundred and two classes. We keep this teacher frozen while the student learns. DINOv2 serves training only and does not run in the student demonstration.

**Point:** Trace the frozen vision encoder through the classification head.

### 12 — The teacher stays out of deployment

**Remember:** Student runs on its own

**Say:** During training, the teacher supplies guidance and the small student updates its weights. During use, only the trained student processes the ten views. There is no teacher forward pass or training step. Different teaching methods therefore change what the student has learned, while retaining the same compact deployment design.

**Point:** Trace the training guidance, then the student-only deployment path.

### 13 — A: ordinary global teaching

**Remember:** A already has a teacher

**Say:** A already learns from a teacher. It combines correct labels with one retained global teacher target for the final student answer. That target uses the historical centre crop. The student still receives all ten views. A has no separate teacher targets for individual views. B will add those without replacing the retained target.

**Point:** Point to the single global teacher target above the ten inputs.

### 14 — B: guidance matched to every view

**Remember:** Add matched-view teaching

**Say:** B keeps A’s retained global target and adds a teacher target for each corresponding view. Teacher and student look at the same source region. The student design and ten inputs stay unchanged. We can therefore ask whether more specific guidance helps, without giving B a different recognition architecture.

**Point:** Point to an overview pair and one matching detail pair.

**Handover:** My teammate will explain the controls and show what the complete test found.

## Rehearse together

Learn the whole shared story, practise the handovers, and time the real tool operation. If a sentence is difficult, simplify its delivery without removing the scientific limit. Rehearsal must confirm the calculated pacing.

## docs/presentation/LeafLab_Member_2_Flower_Lab_Script_2026-11-03.md

# LeafLab Flower Lab — Member 2

3 November 2026. Slides 15–28. Read **Say** aloud, use **Remember** as a short cue, and make the **Point** action once. Member numbers describe speaking roles, not research authorship.

Shared story: more specific teaching can improve a compact flower recognizer without needing the large teacher during use. Keep the supported gain, mistakes, and unresolved pairing explanation together.

## Your pacing

Your non-demo Say text has **679 words**, about **6:10** at 110 words per minute, before pointing and handovers.

Whole talk: **21:08–22:56**, including the five-minute demo, at 110 words per minute. Allow **4–7 seconds of pointing on each of the 31 non-demo slides** (2:04–3:37 total), plus 20–35 seconds for physical speaker changes. Spoken handovers are counted separately from those physical changes. This is a calculated plan, not measured rehearsal. Do not add filler or ask the audience to enter text to fill time.

## Your slides

### 15 — Match the source region, not the pixels

**Remember:** Same region, different sizes

**Say:** Matching means the same rectangle in the original photograph. The teacher uses a larger input size than the student, so we resize the region separately. Their processed pixels are not identical. What matches is the source content, allowing us to teach corresponding views without pretending that the preprocessing is identical.

**Point:** Point to the source region and the two input sizes.

### 16 — C: teaching changes between views

**Remember:** Learn changes between views

**Say:** C keeps B and adds a relative term. For each detail, we compare its raw class scores with the overview scores. We ask the student to match that change in the teacher. This tests whether relationships between views add guidance beyond matching each individual view.

**Point:** Trace the two detail-minus-overview comparisons.

### 17 — D: disrupt only the relative pairing

**Remember:** Change only relative pairing

**Say:** D keeps all of B, including correctly matched view guidance. It disrupts only the pairings inside the extra relative term. Comparing C with D tests whether the intended pairing matters. The diagram shows three example links, but training permutes all nine detail changes within this control.

**Point:** Point to the disrupted relative links, then the retained-B statement.

### 18 — Three comparisons, three questions

**Remember:** Keep the questions separate

**Say:** B against A asks whether matching-view guidance helps. C against B asks whether the extra relative term adds value. C against D asks whether the intended relative pairing explains that value. These are different questions. A positive answer to the first does not automatically answer the third.

**Point:** Point down the three comparison labels under the table.

### 19 — What stays fixed

**Remember:** Same conditions, different guidance

**Say:** We keep the student architecture and ten-view input procedure fixed. Every fit receives the same training budget and checkpoint-selection rule. Within a seed, methods share initialization and training order. These controls focus the comparison on teaching guidance. They do not turn three fitted seeds into certainty about every future run.

**Point:** Point down the fixed-condition table.

### 20 — Three splits, three different jobs

**Remember:** Learn, select, then test

**Say:** Oxford Flowers102 has one thousand and twenty training images and one thousand and twenty validation images. The official test has six thousand one hundred and forty-nine images. Training fits the weights, and validation selects the checkpoint. We freeze that choice before evaluation, so test scores do not select our model.

**Point:** Trace the training, validation, and official-test rows.

### 21 — Four recipes across three fitted seeds

**Remember:** Twelve separate trained students

**Say:** Four recipes across three seeds give twelve separate trained students, each using twenty epochs. The seeds are seventeen, twenty-nine, and forty-three. We evaluate the selected checkpoint from every fit. The later demo uses only A seventeen and B seventeen, so it cannot reproduce the full three-seed study by itself.

**Point:** Point across one seed row and then all twelve fitted students.

### 22 — Macro recall gives each class equal weight

**Remember:** Every class counts equally

**Say:** Within each flower class, recall is the share of images recognized correctly. Macro recall averages those one hundred and two class results with equal weight. A class with more test photographs cannot dominate the score. We then report the mean across the three fitted seeds for each teaching recipe.

**Point:** Trace the class recalls into the equal average.

### 23 — View-matched teaching improves macro recall

**Remember:** B improves the main score

**Say:** A scores eighty-six point eight two percent, and B scores ninety-one point two one percent mean macro recall. The gain is four point four percentage points. We round the means and difference independently. The displayed conditional interval stays above zero, supporting view-matched teaching within this completed official-test comparison.

**Point:** Point to A, B, and the independently rounded gain.

### 24 — All three fitted seeds improve

**Remember:** Each fitted seed improves

**Say:** All three fitted seeds improve with B, although the gain differs between runs. That consistency is useful evidence within this study. The uncertainty calculations hold the fitted models and flower classes fixed. They do not describe general training-seed uncertainty, and three runs cannot establish the outcome of every future fit.

**Point:** Point down all three paired results, including the smallest gain.

### 25 — Gains come with regressions

**Remember:** Count corrections and new mistakes

**Say:** B makes one thousand one hundred and eighty-two corrections and four hundred and seventeen regressions relative to A. These are seed-photo pairs, because the same photographs appear across three fitted seeds. They are not counts of unique photographs. The net improvement matters, but the newly introduced mistakes matter too.

**Point:** Point to both bars and the seed-photo-outcome label.

### 26 — Improvement is not uniform across classes

**Remember:** Most classes improve, some worsen

**Say:** Eighty-six flower classes improve, eleven tie, and five get worse when we average class recall across the three fitted seeds. This is a description of direction, not a separate significance test for each class. It shows why the overall gain should not become a claim that every class benefits.

**Point:** Point across all three class groups, ending with the five declines.

### 27 — The relative term adds a smaller gain

**Remember:** A smaller gain beyond B

**Say:** C adds about half a percentage point beyond B, with its displayed conditional interval above zero. B already supplies most of the improvement over A. A useful extra term still leaves a mechanism question. We need the disrupted-pairing control before attributing that smaller gain to the intended relative pairing.

**Point:** Point to C minus B and its conditional interval.

### 28 — The pairing explanation stays unresolved

**Remember:** The interval includes zero

**Say:** C is only slightly ahead of D, and the conditional interval includes zero. We cannot confirm the pairing explanation or claim the two methods are identical. Remember that D keeps matching-view guidance. The evidence supports a better recipe, while leaving the intended relative-pairing mechanism unresolved for further investigation.

**Point:** Point to the interval crossing zero.

**Handover:** My teammate will separate the follow-ups and demonstrate what the trained students actually do.

## Rehearse together

Learn the whole shared story, practise the handovers, and time the real tool operation. If a sentence is difficult, simplify its delivery without removing the scientific limit. Rehearsal must confirm the calculated pacing.

## docs/presentation/LeafLab_Member_3_Flower_Lab_Script_2026-11-03.md

# LeafLab Flower Lab — Member 3

3 November 2026. Slides 29–32. Read **Say** aloud, use **Remember** as a short cue, and make the **Point** action once. Member numbers describe speaking roles, not research authorship.

Shared story: more specific teaching can improve a compact flower recognizer without needing the large teacher during use. Keep the supported gain, mistakes, and unresolved pairing explanation together.

## Your pacing

Your non-demo Say text has **139 words**, about **1:16** at 110 words per minute, before pointing and handovers. You also operate the five-minute Flower Lab demo.

Whole talk: **21:08–22:56**, including the five-minute demo, at 110 words per minute. Allow **4–7 seconds of pointing on each of the 31 non-demo slides** (2:04–3:37 total), plus 20–35 seconds for physical speaker changes. Spoken handovers are counted separately from those physical changes. This is a calculated plan, not measured rehearsal. Do not add filler or ask the audience to enter text to fill time.

## Your slides

### 29 — Follow-ups on exposed validation

**Remember:** Keep follow-ups separate

**Say:** These follow-ups use validation photos we had already examined. Adaptive teaching missed the full benefit standard. Bridge scored higher than its separate baseline. The feature variant adds feature guidance to B, but did not establish a gain over C. These separate protocols do not replace the official-test findings.

**Point:** Point to each follow-up, then the exposed-validation row.

### 30 — Flower Lab: same models, changed input

**Remember:** Same models, changed input

**Say:** Flower Lab compares A seventeen and B seventeen on the same image. We will load saved responses, inspect their inputs, and return to the complete study.

**Point:** Point to original input and changed view, then open http://127.0.0.1:53800/flower-lab.

## Five-minute Flower Lab demo

Open http://127.0.0.1:53800/flower-lab. This is the current LeafLab Flower Lab presenter entry. The slide 30 introduction is included in the first 40-second slot. Use exact saved original and edited responses for this route. Fresh Run remains available explicitly, but is not required. Keep the same source and completed input identity visible.

Base speech, including the slide introduction: 197 words, about 1:47 at 110 words per minute. The remaining time covers real operation and conditional lines.

### Demo 1 — Show the photograph and name A17/B17

**Budget:** 40 seconds

**Do:** Show the whole photograph and both named cards. Confirm A17 Ordinary teaching and B17 View-matched teaching. Read the completed input identity before discussing its answers.

**Say:** These students share one compact architecture. They learned different weights through different teaching. The teacher does not run here.

### Demo 2 — Keep / Remove and exact saved responses

**Budget:** 60 seconds

**Do:** Open Keep / Remove. Recall a selected window with saved outcomes. Use Load for the exact saved original and edited responses. Show the draft separately. If a changed draft has no matching saved result, restore a recorded input rather than claiming its scores belong to the draft.

**Say:** This control changes what the students can see. Editing creates a draft. Load opens the exact saved response. Each model keeps its learned weights. Neither editing nor replay runs a model.

### Demo 3 — Follow one common class and compare pixels

**Budget:** 45 seconds

**Do:** Choose the same class for both score tracks. Compare the corresponding completed answers. Use the pixel divider only for aligned, compatible full canvases. Crops keep their own dimensions.

**Say:** Both tracks now follow the same flower class. We compare its scores and the aligned pixels. Scores are uncalibrated. This selected example does not measure test accuracy.

### Demo 4 — Pull apart the actual ten inputs

**Budget:** 65 seconds

**Do:** Open Pull apart. Choose two of the ten actual captures, including the overview and a detail. Point to each capture’s source geometry and identify the completed record. Do not describe a capture as an individual prediction or a causal attention map.

**Say:** These are actual inputs for the selected answer: one overview and nine overlapping details. The outline shows where a capture came from. It does not tell us that this region caused the prediction.

### Demo 5 — Explore branch balance and restore 50/50

**Budget:** 50 seconds

**Do:** Show the overview and pooled-detail branch scores. Move branch balance once as labelled what-if arithmetic. Restore 50/50 and verify that it reproduces the recorded deployed answer. Main recorded answers remain unchanged.

**Say:** This slider recombines stored branch scores. It does not train or run another model. Other balances are what-if arithmetic. I will reset to fifty-fifty, which reproduces the deployed answer.

### Demo 6 — Response Reel and Whole study

**Budget:** 40 seconds

**Do:** Open Response Reel and retain every outcome, including unfavorable or failed attempts. Follow the selected record’s own pixels and answers. Open Whole study, then return to slide 31. Do not request another run.

**Say:** The Reel retains our completed attempts, including unfavorable answers. The selected demonstration shows input sensitivity. Whole study supplies the evidence for the average gain across all test images and three fitted seeds.

### Words for the actual state

Choose only the line that is true.

**If new:** This response came from the run we just requested.

**If saved:** This is an exact completed result loaded from an earlier run, not a fresh execution.

**If pending:** This input is queued or running. We do not have its completed answer yet.

**If failed:** This run failed, so it has no valid completed answer to compare.

**If changed:** The answer changed for this input. We have not established that it became correct.

**If unchanged:** The preferred class stayed the same. We can still inspect changes in the scores.

**If wrong input:** This completed result belongs to another input. I will restore that input before discussing it.

**Operator safety:** No automatic inference. This five-minute route uses exact saved results and needs no new model calls. Opening, editing, inspection, branch arithmetic and replay do not execute the models. Run is explicit execution of the existing students, never training. Never restart the service, reset the journal or call a loaded result fresh. A17 and B17 keep their own learned weights. DINOv2 is used for training only. Library images are training references. Edited-input truth is unknown, scores are uncalibrated, and neither student has an unknown class. All seven image tools remain available: Crop, Keep / Remove and Pixel Reveal ask what information is available; Region Scanner and Zoom Ladder ask about position and scale; Tile Lab and Stress ask about arrangement and degradation. These are optional extensions. Region Scanner is a bounded input-removal experiment, not an attention map. Never promise a label flip or improvement.

### 31 — What the evidence supports

**Remember:** Keep each conclusion bounded

**Say:** Our strongest result is the official-test benefit of view-matched teaching. The relative-pairing explanation remains unresolved. The demo shows input sensitivity, not fresh test accuracy. Library images are training references, edited-input truth is unknown, and scores are uncalibrated. Neither student has an unknown class.

**Point:** Point across the evidence table, then the demo limits at the bottom.

### 32 — Better teaching, compact deployment

**Remember:** Better teaching, same deployment

**Say:** More specific teaching improved the compact flower recognizer in this controlled study. The student still runs without the large teacher, and Flower Lab makes its actual inputs and outputs easier to inspect. We keep the measured gain and unresolved mechanism together in our conclusion. Thank you for listening.

**Point:** Point to the gain, student-only deployment, and unresolved-pairing reminder.

## Rehearse together

Learn the whole shared story, practise the handovers, and time the real tool operation. If a sentence is difficult, simplify its delivery without removing the scientific limit. Rehearsal must confirm the calculated pacing.
