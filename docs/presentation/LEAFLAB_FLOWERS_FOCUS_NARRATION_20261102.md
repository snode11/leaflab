# LeafLab Flowers Focus narration

2 November 2026. Numbered source for the 32 editable slides, synchronized speaker notes, and three short scripts. Scope follows `docs/superpowers/specs/2026-11-02-flowers-presentation-focus.md`. Normal speech is the Say field. Point is an action.

Whole talk: **21:11–22:59**, including the five-minute demo, at 110 words per minute. Allow **4–7 seconds of pointing on each of the 31 non-demo slides** (2:04–3:37 total), plus 20–35 seconds for physical speaker changes. Spoken handovers are counted separately from those physical changes. This is a calculated plan, not measured rehearsal. Do not add filler or ask the audience to enter text to fill time.

## Member 1: slides 1–14

### 01 — LeafLab

**Remember:** Better teaching, small recognizer

**Say:** LeafLab asks how to improve a small flower recognizer without making it larger during use. We study one hundred and two flower classes. A large teacher helps during training, then leaves. We connect the recognizer, a controlled teaching experiment, and a workbench.

**Point:** Point to the flower photographs, then the teacher-guidance label.

### 02 — Can better teaching help the same student?

**Remember:** Change teaching, keep design

**Say:** We compare teaching methods while keeping the small student design fixed. Each student receives the same ten views of a photograph. The training methods produce different learned weights. Our question is whether more specific guidance improves recognition, without deploying the large teacher.

**Point:** Trace the matching student diagrams on both sides.

### 03 — One project, three connected outputs

**Remember:** Build, compare, inspect

**Say:** The recognizer turns a flower photograph into class scores. The controlled study tests how to teach that recognizer. The workbench lets us change its input and inspect its actual answers. We combine established components and evaluate the complete system, rather than claiming every component as a new invention.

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

**Say:** The overview and pooled details each produce class probabilities. We take an equal average for every class, then select the largest value as the answer. The branches may prefer different classes. Later, the demo can explore other mixtures, but those slider settings are outside the tested training recipe.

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

**Say:** A is our baseline and already learns from a teacher. It combines correct labels with whole-photo guidance for the final student answer. The student still receives all ten views. A does not receive separate teacher targets for each view, which gives us a clear starting point for comparison.

**Point:** Point to the single global teacher target above the ten inputs.

### 14 — B: guidance matched to every view

**Remember:** Add matched-view teaching

**Say:** B keeps A and adds a teacher target for each corresponding view. Teacher and student look at the same source region. The student design and ten inputs stay unchanged. We can therefore ask whether more specific guidance helps, rather than giving B a different recognition architecture to begin with.

**Point:** Point to an overview pair and one matching detail pair.

**Handover:** My teammate will explain the controls and show what the complete test found.

## Member 2: slides 15–28

### 15 — Match the source region, not the pixels

**Remember:** Same region, different sizes

**Say:** Matching means the same rectangle in the original photograph. The teacher uses a larger input size than the student, so we resize the region separately. Their processed pixels are not identical. What matches is the source content, allowing us to teach corresponding views without pretending that the preprocessing is identical.

**Point:** Point to the source region and the two input sizes.

### 16 — C: teaching changes between views

**Remember:** Learn changes between views

**Say:** C keeps B and adds a relative term. For each detail, we compare its scores with the overview scores. We ask the student to match that change in the teacher. This tests whether relationships between views add useful guidance beyond matching each individual view on its own.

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

## Member 3: slides 29–32

### 29 — Follow-ups on exposed validation

**Remember:** Keep follow-ups separate

**Say:** These follow-ups use validation photos we had already examined. Adaptive teaching did not meet all four benefit requirements. Bridge found higher scores with view guidance than Nested. Adding feature guidance did not establish a gain over C. Their separate protocols and exposed validation do not replace the official-test findings.

**Point:** Point to each follow-up, then the exposed-validation row.

### 30 — Demo: run or load exact Flowers answers

**Remember:** Same models, changed input

**Say:** I will compare the frozen Flowers students A seventeen and B seventeen on the laptop. We can run a new input or load its exact saved result. Editing the picture alone does not run either model. We will inspect what changed, then return to the whole-study evidence.

**Point:** Point to original input and changed view, then open the Flowers workshop.

### 31 — What the evidence supports

**Remember:** Keep each conclusion bounded

**Say:** Our strongest result is the official-test benefit of view-matched teaching. The relative-pairing explanation remains unresolved. The demo shows input sensitivity, not fresh test accuracy. Its library images are training references, edited-input truth may be unknown, and high scores are uncalibrated. Those limits remain even when an answer looks convincing.

**Point:** Point across the evidence table, then the demo limits at the bottom.

### 32 — Better teaching, compact deployment

**Remember:** Better teaching, same deployment

**Say:** More specific teaching improved the compact flower recognizer in this controlled study. The student still runs without the large teacher, and the workbench makes its actual inputs and outputs easier to inspect. We keep both the measured gain and the unresolved mechanism in our conclusion. Thank you for listening.

**Point:** Point to the gain, student-only deployment, and unresolved-pairing reminder.

## Five-minute Flowers demo

Open http://127.0.0.1:53800/demo. Flowers is the main presentation entry. The introduction on slide 30 is included in the five-minute budget. Keep the same source and selection as you move through supported tools.

Base speech, including the slide introduction: 236 words, about 2:09 at 110 words per minute. The remaining time covers real operation and conditional lines.

### Demo 1 — Identify the students and choose a source

**Budget:** 45 seconds

**Do:** Open the Flowers image workshop. Show A17 ordinary global teaching and B17 view-matched teaching. Choose one flower from the library or an existing saved trial. Confirm the source identity and input preview.

**Say:** These are the same frozen checkpoints throughout the demo. A17 has ordinary global teaching, and B17 adds matched-view teaching. Both are compact students. The large teacher is absent.

### Demo 2 — Compare one completed original input

**Budget:** 45 seconds

**Do:** Load an exact completed result for this original input, or explicitly Run if the operator has allowance. Read the execution status and verify both models answered the same submitted pixels.

**Say:** Both students answer the same input. The label here tells us whether this is a new run or a loaded result. I will compare their class scores without treating a high score as proof.

### Demo 3 — Change the visible input

**Budget:** 65 seconds

**Do:** Use an existing crop, edited view, or keep/remove painting. Show the draft preview. Explicitly load its exact completed result or Run within the current allowance. If no matching result exists and no run is allowed, show the draft honestly and continue with a completed trial.

**Say:** I have changed what the students can see. Editing alone does not run a model. After an explicit run or exact load, we can compare the completed response with the original.

### Demo 4 — Inspect the ten inputs and branches

**Budget:** 55 seconds

**Do:** Open the ten actual inputs belonging to the completed result. Inspect the overview and detail branch outputs. Keep the completed input identity visible. Use branch reweighting only if time allows.

**Say:** These are the ten actual inputs for this completed answer. The overview and detail branches can disagree. Changing their mixture is arithmetic exploration, not a newly trained model or a causal explanation.

### Demo 5 — Compare completed trials in Response Reel

**Budget:** 55 seconds

**Do:** Open Response Reel and compare the completed original and changed-input trials. Check input identity, model, completion state, predicted class, and score changes. Do not substitute a stale result for the current draft.

**Say:** Response Reel keeps the completed trials together. We can see whether the preferred class or its score changed. That shows sensitivity to this input, rather than proving that the edited answer became correct.

### Demo 6 — Return to the full-study evidence

**Budget:** 35 seconds

**Do:** Return to whole-study evidence and then slide 31. Do not start another run. Keep both successful and unsuccessful observations in the comparison.

**Say:** This demonstration uses two fitted students and selected images. It does not reproduce the full official test. Our overall result still comes from all test images and all three fitted seeds.

### Words for the actual state

Choose only the line that is true.

**If new:** This response came from the run we just requested.

**If saved:** This is an exact completed result loaded from an earlier run, not a fresh execution.

**If pending:** This input is queued or running. We do not have its completed answer yet.

**If failed:** This run failed, so it has no valid completed answer to compare.

**If changed:** The answer changed for this input. We have not established that it became correct.

**If unchanged:** The preferred class stayed the same. We can still inspect changes in the scores.

**If wrong input:** This completed result belongs to another input. I will restore that input before discussing it.

**Operator safety:** No automatic inference. Opening tools, replaying saved results, or editing a draft does not run the models. Respect the current allowance and never restart the server or clear saved state. A17 and B17 are actual frozen compact students. DINOv2 is used for training only. Branch reweighting is arithmetic, not a trained model. Library images are training references and high scores are uncalibrated. Never call a loaded result a fresh run.
