# LeafLab aligned story narration

2 November 2026. Complete 44-slide source for the synchronized notes and three scripts. Authority: `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md`. Results and the five-minute demo remain unchanged. Only Say is normal timed speech; Point is an action and If asked is optional.

## Member 1: slides 1–18

### 01 — LeafLab

**Remember:** One connected project

**Say:** LeafLab connects a small recognizer, a teaching study, and an image workbench. We started with Tomato, then used Flowers to test better teaching. Can a large teacher improve the small model, without joining it during use?

**Point:** Point to the two project photographs.

### 02 — Tomato: the practical recognition task

**Remember:** One leaf, three choices

**Say:** Tomato gives us a practical starting point. Our small model chooses early blight, late blight or leaf mold. It has no healthy or background choice. That makes reliability a question we still need to test.

**Point:** Point to the three disease names.

### 03 — What does a model score mean?

**Remember:** High scores can fail

**Say:** The largest score is the model’s preferred answer. It may still be wrong, even when that score is high. Our model also tries to label photographs it cannot handle. So we need to examine mistakes, as well as good answers.

**Point:** Trace the path from photograph to model scores.

### 04 — Tomato motivates, Flowers tests teaching

**Remember:** Problem, then controlled test

**Say:** Tomato raised the practical problem. We needed a controlled test of how teaching changes the same small model. Flowers provides fixed splits and many classes for that test. A Flowers gain does not prove better Tomato recognition.

**Point:** Point to the boundary between the two tasks.

### 05 — Can better teaching help the same student?

**Remember:** Same design, different teaching

**Say:** That leads to our main question: can better teaching help the same small design? We train separate students using different guidance. Each student still uses the same ten image views. We compare their answers after training.

**Point:** Point to the shared student design.

### 06 — One project, three connected outputs

**Remember:** Three connected outputs

**Say:** We built three connected outputs. The compact recognizer turns a photo into an answer. The teaching study tests how to improve that recognizer. The workbench lets us inspect its inputs, answers and mistakes.

**Point:** Point across the three contributions.

### 07 — The result we will explain

**Remember:** The main gain

**Say:** These Flowers scores give every class equal importance. Ordinary teaching scores eighty-six point eight two percent. Teaching with matching views scores ninety-one point two one percent. That is four point four percentage points better.

**Point:** Point to the difference between A and B.

### 08 — One photograph becomes ten views

**Remember:** Whole picture, nine details

**Say:** We make ten views from one photograph. One view shows the whole scene. Nine closer views make small details easier to see. They are different parts of the same photograph.

**Point:** Point from the overview to the nine details.

### 09 — The overview keeps the full scene

**Remember:** Keep the whole scene

**Say:** First, we shrink the full photograph to the model’s input size. This gives it the whole scene. Small parts can become hard to see after shrinking. That is why we also add closer views.

**Point:** Trace the resize sequence.

### 10 — Nine overlapping regions retain detail

**Remember:** Fixed windows, closer details

**Say:** We use nine crop windows in fixed positions. Each covers half the photo’s width and half its height. The windows overlap, so nearby details can appear in more than one view. We do not automatically locate flower parts.

**Point:** Trace the highlighted window to its matching capture.

### 11 — One shared encoder reads every view

**Remember:** One shared image reader

**Say:** The same image reader processes all ten views. This reader is called an encoder. It turns each view into a list of numbers. We reuse one reader, so we do not need ten separate networks.

**Point:** Trace the ten views through the single encoder.

### 12 — Each detail produces class scores

**Remember:** Each detail gives scores

**Say:** Those numbers describe patterns in each detail view. Another small part of the model turns them into class scores. Each detail gives a score for every flower class. Next, the model combines the details.

**Point:** Trace the feature numbers into the class scores.

### 13 — Attention gives each view a weight

**Remember:** Some details count more

**Say:** The attention head gives each detail a weight for each flower class. A bigger weight gives that detail more influence. It uses image patterns, not the class scores. For each class, the nine weights add up to one.

**Point:** Point to the separate attention path.

**If asked:** These weights describe the model’s calculation. They do not prove which flower part caused the answer.

### 14 — Weighted scores form one detail branch

**Remember:** Combine scores, then probabilities

**Say:** We multiply each detail score by its weight. Then we add the weighted scores together. Softmax turns those combined scores into probabilities across the classes. This produces the answer from the nine details.

**Point:** Trace the weighted sum into Softmax.

### 15 — Two branches form the final answer

**Remember:** Average the two branches

**Say:** The whole scene and the details each produce class probabilities. For every class, we take an equal average of the two. Then we choose the class with the largest average. The demo slider explores other mixes, outside our tested method.

**Point:** Trace both branches into the equal average.

**If asked:** The two branches may choose different classes. We average every class’s probabilities, not just the two winning scores.

### 16 — Labels and guidance teach different things

**Remember:** Teach the same recognizer

**Say:** We have explained how the student makes an answer. Now we need to teach it. Correct labels tell it which flower class is right. The larger teacher adds scores across all classes as extra guidance.

**Point:** Point to the two learning signals.

### 17 — The Flowers teacher is a vision model

**Remember:** Teacher and comparator differ

**Say:** Dino vee two is a large image model. We add a part that gives flower class scores. It helps the small Flowers model during training. Qwen is a different model used in our earlier Tomato comparison.

**Point:** Point to DINOv2 as the Flowers teacher.

### 18 — The teacher stays out of deployment

**Remember:** Student works without teacher

**Say:** The teacher gives guidance but does not change during student training. After training, the small student works on its own. We can now test which kind of teaching helps most.

**Point:** Trace the student-only deployment path.

**Handover:** My teammate will compare four teaching methods while keeping this same student design.

## Member 2: slides 19–36

### 19 — A: ordinary global teaching

**Remember:** A is our baseline

**Say:** First, we need a baseline that already learns from a teacher. A uses correct labels and whole-photo guidance. Its student still uses all ten views. The next step asks whether more specific guidance helps.

**Point:** Point to A’s global teacher guidance.

### 20 — B: guidance matched to every view

**Remember:** Add view-specific guidance

**Say:** B keeps A and adds guidance for each matching view. Teacher and student see the same source region. This lets us test more specific teaching without changing the student. The ten inputs also stay the same.

**Point:** Point to the matched teacher and student views.

### 21 — Match the source region, not the pixels

**Remember:** Same region, different sizes

**Say:** Matching means the same part of the original photograph. The teacher and student use different image sizes. So we resize that region separately for each model. The content matches, although the processed pixels are not identical.

**Point:** Point to the two sizes for one region.

### 22 — C: teaching changes between views

**Remember:** Teach change between views

**Say:** B matches individual views. C also asks how scores change from the overview to a detail. It keeps B and compares that change in the student with the teacher. This is the relative term.

**Point:** Trace the detail-minus-overview comparison.

### 23 — D: disrupt only the relative pairing

**Remember:** D changes only pairing

**Say:** Method D keeps all of B, including the matching-view guidance. It changes only the pairing inside the extra relative term. We compare C and D to test whether that pairing helps. The rest of the teaching stays the same.

**Point:** Point to the changed relative links.

### 24 — Three comparisons, three questions

**Remember:** Three separate questions

**Say:** Each comparison answers a different question. B against A asks whether matching views help. C against B asks whether the extra relative term helps. C against D asks whether the chosen pairing matters.

**Point:** Point down the three comparison labels.

### 25 — What stays fixed

**Remember:** Keep the comparison fair

**Say:** We keep the student design and ten views the same. We also keep the training budget and the rule for choosing a model. Across methods in each run, we match the starting setup and image order. This focuses the comparison on the teaching method.

**Point:** Point down the fixed-condition table.

### 26 — Three splits, three different jobs

**Remember:** Learn, choose, then test

**Say:** Training photographs help the model learn. Validation photographs help us choose which trained version to keep. We fix that choice before using the official test photographs. The test score does not decide which version we keep.

**Point:** Trace the three sets in order.

### 27 — Four recipes across three fitted seeds

**Remember:** Twelve fits, one comparison

**Say:** Four methods across three seeds give twelve trained students. Each fit runs for twenty epochs. We select one trained version from each fit before the official test. The demo later shows A seventeen and B seventeen, not all twelve.

**Point:** Point across the three seed rows.

**If asked:** A seed controls random choices during training. We evaluate each trained student separately, rather than combining all twelve.

### 28 — Macro recall gives each class equal weight

**Remember:** Every class counts equally

**Say:** Within each flower class, we find the share of correct answers. Then we average these class results. Every class counts equally, even if it has fewer photographs. This measure is called macro recall.

**Point:** Trace the class results into the equal average.

**If asked:** Our headline also averages the result across the three training runs.

### 29 — View-matched teaching improves macro recall

**Remember:** Gain within this test

**Say:** On the official Flowers test, B gains four point four percentage points over A. Its uncertainty range stays above zero. This range keeps the trained models and flower classes fixed. It does not cover new training runs.

**Point:** Point to the gain and its uncertainty range.

### 30 — All three fitted seeds improve

**Remember:** All three runs improve

**Say:** All three runs improve with matching views. The size of the gain differs between runs. We show the smallest gain as well as the largest. Three runs still cannot describe every possible future training run.

**Point:** Point down all three paired results.

### 31 — Gains come with regressions

**Remember:** Gains come with mistakes

**Say:** B corrects more mistakes than it creates. There are one thousand one hundred and eighty-two corrections. There are four hundred and seventeen new mistakes. These counts include the same photographs across three runs.

**Point:** Point to both bars in the chart.

### 32 — Improvement is not uniform across classes

**Remember:** Some classes get worse

**Say:** We also check the flower classes separately. Eighty-six improve, eleven stay the same, and five get worse. These changes use the average result across the three runs. The overall gain does not help every class.

**Point:** Point across all three class groups.

### 33 — The relative term adds a smaller gain

**Remember:** Small gain after B

**Say:** C adds about half a percentage point beyond B. Its uncertainty range stays above zero. B already gives most of the gain over ordinary teaching. We next ask whether the relative pairing explains C’s smaller gain.

**Point:** Point to C minus B.

### 34 — The pairing explanation stays unresolved

**Remember:** Keep the explanation open

**Say:** C is only slightly ahead of D. The uncertainty range includes zero. We cannot confirm the pairing explanation or claim the methods are identical. This is why later ideas need their own tests.

**Point:** Point to the range crossing zero.

### 35 — Follow-up: adaptive teaching

**Remember:** Test adaptive teaching separately

**Say:** Could teaching adjust during training instead of following fixed settings? We evaluated it on validation photos already examined. It did not meet all four benefit requirements, so we did not adopt it. The qualification counts are not recognition accuracy.

**Point:** Point to the failed requirements.

**If asked:** These requirements were fixed before the study. Qualification counts measure teaching checks, not correctly recognized photographs.

### 36 — Bridge: view guidance versus Nested

**Remember:** Check another baseline

**Say:** Bridge checks whether view guidance still helps against the Nested baseline. It uses a separate, already-examined validation comparison. Matching views score higher, while the extra relative gain stays uncertain. This does not replace the official Flowers test.

**Point:** Point to Nested and its comparison results.

**If asked:** This separate study uses a sixty-epoch endpoint. The main fixed-teaching study uses twenty epochs.

**Handover:** We kept the supported view-guidance result. My teammate will connect the remaining limits to the workbench.

## Member 3: slides 37–44

### 37 — Feature transfer did not establish a gain

**Remember:** Test feature guidance separately

**Say:** Could matching numbers from inside the teacher help? F adds that feature guidance to B, while C adds the relative term. We evaluated F on validation photos we had already examined. It scored lower than C, giving no clear reason to replace C.

**Point:** Point to the F and C definitions.

**If asked:** The mean difference was negative, and its interval included zero. All three seed differences were negative.

### 38 — Back to Tomato: historical comparison

**Remember:** Return to Tomato

**Say:** Now we return to Tomato, where the practical problem began. Our small model matched one hundred and thirty-three of one hundred and thirty-eight labels. Qwen matched one hundred and twenty-one. They used different processing steps, and we had already used these photographs during development.

**Point:** Point to the two label-match counts.

### 39 — Public photographs expose a remaining gap

**Remember:** Five out of ten

**Say:** On ten separate public photographs, our model matched five source labels. We chose this small set ourselves, so it cannot represent everyday use. Some source labels also have uncertainty. The errors show why we need a stronger independent Tomato test.

**Point:** Point to the five-out-of-ten result.

### 40 — A disease-only model still labels a crop

**Remember:** A changed answer can fail

**Say:** Changing the crop can change the predicted disease. We do not know the true disease label for this crop. The model has no healthy or background choice, only three diseases. So a changed answer does not show that it became correct.

**Point:** Point to the original and crop answers.

### 41 — Demo: run or load exact answers

**Remember:** Run, load, then inspect

**Say:** I will show the trained models working on the laptop. We can run a new input or load its exact saved answer. Changing the picture alone does not run the model.

**Point:** Point to the Tomato and Flowers model names.

### 42 — What the evidence supports

**Remember:** Keep each claim bounded

**Say:** Our strongest result is view-matched teaching on the official Flowers test. The pairing explanation remains unresolved. The workbench helps us inspect model behavior, not measure overall accuracy. Tomato still needs independent testing.

**Point:** Point across the three conclusion rows.

### 43 — What we built and what comes next

**Remember:** Built now, test next

**Say:** We can now run the small models and inspect their actual inputs and answers. The large teacher is not needed during use. Next, we need an independent Tomato test and a tested way to reject unsuitable photographs.

**Point:** Point to the next-step statement.

### 44 — Better teaching, compact deployment

**Remember:** One story, three outputs

**Say:** Tomato gave us the practical problem. Flowers showed that matching-view teaching can improve the same small model. Our workbench makes its inputs, answers and mistakes easier to inspect. Thank you, and we welcome your questions.

**Point:** Point to the Flowers gain.

## Unchanged five-minute operated demo

The six budgets below total five minutes, including slide41’s introduction. They are planning targets, not measured execution times. Speak only the conditional line that matches the visible state. Never invent a label, score or completed run. The 204-photo Flowers library contains training references; uploads have unknown labels. The short route uses the named reviewed examples instead.

Base speech, including the introduction: **192 words**, about **1:45** at 110 words per minute. The remaining time is for actual operation and conditional lines, not extra narration.

**Opening from slide41:** I will show the trained models working on the laptop. We can run a new input or load its exact saved answer. Changing the picture alone does not run the model.

### 1. Tomato whole photo and crop

Plan: 60 seconds.

**Do:** In Tomato, press Run whole photograph. Draw a crop. Press Run this crop once.

**Say:** This is our Tomato model. It chooses among three diseases. The crop label is unknown. Qwen is only in our saved comparison.

### 2. Flowers models and one edit

Plan: 85 seconds.

**Do:** Choose reviewed flowers-74. Obtain its whole-photo result with Run whole photo or Load completed whole photo. In Pixel Reveal, paint and choose Keep or Hide. Press Run painted input or Load completed painted input once. Wait for both completed answers.

**Say:** A seventeen uses ordinary teaching. B seventeen adds matching views. They trained separately, using the same design and seed. Both answer the original and edited images.

### 3. Compare the exact input versions

Plan: 40 seconds.

**Do:** Open Compare changes. Select the completed edit and its whole photograph.

**Say:** Here are two versions of one photograph. Each has answers from both students. We can follow the same flower class across the two inputs.

### 4. Look inside the answer

Plan: 45 seconds.

**Do:** Open Inside the answer. Select Whole view, Nine details, then Final answer. Inspect one captured tile. Keep the recorded equal mix.

**Say:** These are the actual views and saved numbers from this input. The final answer averages both branches for each class. Moving the slider calculates from saved numbers and runs no model.

### 5. Keep an unfavorable example

Plan: 30 seconds.

**Do:** Load the reviewed flowers-4 whole photograph. Check the source label and both answers.

**Say:** A better average does not mean a better answer for every photograph. We keep the mistakes visible.

**If shown:** If the saved example shows A as Passion flower and B as Great masterwort, say: A matches this label, while B does not.

### 6. Return to the study

Plan: 40 seconds.

**Do:** Open More, then Whole Flowers study. Return to the same image, then slide42.

**Say:** This demo shows how A seventeen and B seventeen respond to selected inputs. The study score uses all flower classes and three training runs. It includes both corrections and new mistakes. These few examples do not give an overall test score.

### Words for the actual result

Choose only a line that is true.

**If new:** The model has now run on this input.

**If saved:** This answer was saved earlier for these exact pixels.

**If pending:** This request has not finished. I will keep it and check its status.

**If failed:** This run failed. I can show a clearly labelled saved example.

**If changed:** We changed the pixels, and this answer changed.

**If unchanged:** The pixels changed, but the preferred class stayed the same.

**If wrong input:** This is a different saved input. I will not use it for that example.

**Operator safety:** Keep the source image and submitted pixels linked to the displayed answer. Use Recover for an uncertain request rather than submitting twice. If using a saved fallback, say so and show its exact pixels. Do not claim that it answers a new unfinished drawing. No model, service or allowance changes are part of this route.
