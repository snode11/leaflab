# LeafLab simple narration

2 November 2026. Canonical source for Main’s complete readability and claims review before any notes export. Visible slides, results and source citations stay unchanged. Only **Say** is the normal spoken script. **Remember** is a memory cue. **Point** is one action. **If asked** is optional and is not part of the timed talk.

The scripts use ordinary speech for numbers. “Dino vee two” is DINOv2 on the slide. “A seventeen” and “B seventeen” are A17 and B17. Actual word counts and pacing are calculated separately; the old slide timestamps are not reused.

## Member 1: slides 1–18

### 01 — LeafLab

**Remember:** Small model, better teaching

**Say:** Hello everyone, our project is called LeafLab. We study how a large model can help a small model learn. The small model then works on its own. We will show what improved, and where it still makes mistakes.

**Point:** Point to the two project photographs.

### 02 — Tomato: the practical recognition task

**Remember:** One leaf, three choices

**Say:** We start with a photograph of a tomato leaf. Our small model chooses from three disease names. The choices are early blight, late blight and leaf mold. This is a research tool and still needs reliability testing.

**Point:** Point to the three disease names.

### 03 — What does a model score mean?

**Remember:** High scores can fail

**Say:** The largest score is the model’s preferred answer. It may still be wrong, even when that score is high. Our model also tries to label photographs it cannot handle. So we need to examine mistakes, as well as good answers.

**Point:** Trace the path from photograph to model scores.

### 04 — Tomato application, Flowers experiment

**Remember:** Keep the tasks separate

**Say:** Tomato is our application example. For the teaching study, we use flower photographs. Flowers gives us a fixed test with many classes. Better Flowers results do not prove better Tomato disease recognition.

**Point:** Point to the boundary between the two tasks.

### 05 — Can better teaching help the same student?

**Remember:** Same design, different teaching

**Say:** Here, student means the small model we want to improve. We train separate students with different teaching methods. Every student uses the same design and ten image views. We compare the learned models after training.

**Point:** Point to the shared student design.

### 06 — What this project contributes

**Remember:** Our working contribution

**Say:** Our work has three parts. We built a small image model and compared ways to teach it. We also built an image tool for exploring its answers. You can change a picture and inspect the model’s actual inputs.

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

**Remember:** Labels plus teacher guidance

**Say:** The correct label tells the student which flower class to learn. The larger teacher also gives scores across all classes. The student learns from both the label and these teacher scores. The teacher provides extra guidance, while the label defines the right class.

**Point:** Point to the two learning signals.

### 17 — The Flowers teacher is a vision model

**Remember:** Teacher and comparator differ

**Say:** Dino vee two is a large image model. We add a part that gives flower class scores. It helps the small Flowers model during training. Qwen is a different model used in our earlier Tomato comparison.

**Point:** Point to DINOv2 as the Flowers teacher.

### 18 — The teacher stays out of deployment

**Remember:** Teacher trains, student runs

**Say:** The teacher helps while we train the student. The teacher itself does not learn during this process. After training, the small student works without the teacher. We now compare students taught in different ways.

**Point:** Trace the student-only deployment path.

## Member 2: slides 19–36

### 19 — A: ordinary global teaching

**Remember:** A already has teaching

**Say:** Method A already learns from the correct labels and the teacher. The teacher gives guidance from the whole photograph. The student still uses all ten views. This whole-photo guidance is called global teaching.

**Point:** Point to A’s global teacher guidance.

### 20 — B: guidance matched to every view

**Remember:** B adds matching views

**Say:** Method B keeps everything in A. It adds teacher guidance for each matching view. The teacher and student look at the same source region. The student’s design and ten inputs stay unchanged.

**Point:** Point to the matched teacher and student views.

### 21 — Match the source region, not the pixels

**Remember:** Same region, different sizes

**Say:** Matching means the same part of the original photograph. The teacher and student use different image sizes. So we resize that region separately for each model. The content matches, although the processed pixels are not identical.

**Point:** Point to the two sizes for one region.

### 22 — C: teaching changes between views

**Remember:** C teaches the change

**Say:** Method C keeps B and adds a lesson about change. How do class scores change from the whole photograph to one detail? We compare that change in the student with the teacher’s change. We call this the relative term.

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

**Remember:** Four methods, three runs

**Say:** We train each of the four methods three times. Each run starts with a different seed, which controls random choices. This gives us twelve trained students, including A seventeen and B seventeen. Our study uses all three runs for each method.

**Point:** Point across the three seed rows.

**If asked:** We evaluate the trained students separately. We do not combine all twelve into one model.

### 28 — Macro recall gives each class equal weight

**Remember:** Every class counts equally

**Say:** Within each flower class, we find the share of correct answers. Then we average these class results. Every class counts equally, even if it has fewer photographs. This measure is called macro recall.

**Point:** Trace the class results into the equal average.

**If asked:** Our headline also averages the result across the three training runs.

### 29 — View-matched teaching improves macro recall

**Remember:** Four point four better

**Say:** B improves macro recall by four point four percentage points. The uncertainty range stays above zero. That range keeps these trained models fixed. It does not cover new training runs.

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

**Remember:** Extra lesson, smaller gain

**Say:** Adding the relative term gives about half a percentage point more. Its uncertainty range stays above zero. Most of the total gain already comes from matching views. So we should give B credit for that larger improvement.

**Point:** Point to C minus B.

### 34 — The pairing explanation stays unresolved

**Remember:** Pairing remains an open question

**Say:** C is only slightly ahead of D. The uncertainty range includes zero. We therefore cannot confirm that the chosen pairing explains the gain. This also does not prove that C and D are identical.

**Point:** Point to the range crossing zero.

### 35 — Does adaptive teaching justify its complexity?

**Remember:** Extra complexity needs evidence

**Say:** We tried adaptive teaching on validation photos we had already examined. This method adjusts teaching during training. It missed our measurement, selection and recognition requirements, so we did not adopt it. These failed checks do not mean it recognized zero photographs.

**Point:** Point to the failed requirements.

**If asked:** These were checks we set before the study. Recognition results and teaching-selection checks measure different things.

### 36 — View guidance versus a baseline

**Remember:** A separate validation study

**Say:** Bridge is a separate study using validation photographs we had already examined. Nested is the method we compare the others against. Teaching with matching views scores higher, but the extra relative gain remains uncertain. These results stay separate from the main official test.

**Point:** Point to Nested and its comparison results.

## Member 3: slides 37–44

### 37 — Feature transfer did not establish a gain

**Remember:** No clear feature gain

**Say:** We added feature guidance to B, teaching it to match numbers from inside the teacher. We evaluated it on validation photos we had already examined. It scored lower than C, which adds the relative term to B. This test gave us no clear reason to replace C.

**Point:** Point to the F and C definitions.

### 38 — Tomato: the historical comparison

**Remember:** Earlier Tomato comparison

**Say:** We now return to the earlier Tomato comparison. Our small model matched one hundred and thirty-three of one hundred and thirty-eight labels. Qwen matched one hundred and twenty-one. They used different processing steps, and we had already used these photographs during development.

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

**Remember:** What we can conclude

**Say:** The full Flowers test supports teaching with matching views. We still cannot confirm the relative term’s pairing explanation. Our image examples help explain behavior, but they do not measure overall accuracy. Tomato still needs independent testing.

**Point:** Point across the three conclusion rows.

### 43 — Useful now, and what still needs work

**Remember:** Useful now, test further

**Say:** The image tool lets us change an input and inspect the model’s answer. The small trained model works without the teacher. Next, we need independent Tomato testing. We also need a tested way to reject unsuitable photographs.

**Point:** Point to the next-step statement.

### 44 — Better teaching, compact deployment

**Remember:** Better teaching, small model

**Say:** Better teaching improved our small Flowers model. We kept its design the same and made its answers easier to inspect. Thank you for listening. We welcome your questions.

**Point:** Point to the Flowers gain.

## Hidden Q&A backups

### 45 — Q&A · exact official-test results

**Remember:** Exact results if asked

**Say:** This table shows the exact results. We calculate each difference before rounding the displayed values. The uncertainty ranges keep these trained models and flower classes fixed. They do not cover new training runs or every possible real-world photograph.

**Point:** Point to the comparison in the question.

**If asked:** The ranges assume no extra hidden links between photographs. They also do not account for unknown photographs used in pretraining.

### 46 — Q&A · objectives and coefficients

**Remember:** Explain the requested term

**Say:** A learns from labels and whole-photo teacher guidance. B keeps A and adds matching-view guidance. C keeps B and adds the relative term. D also keeps B, but changes only the pairing inside that extra term.

**Point:** Point to the requested equation.

**If asked:** The numbers shown are fixed training settings. They control how much each part contributes to learning.

### 47 — Q&A · adaptive and Bridge details

**Remember:** Different checks, different meanings

**Say:** These adaptive counts show how often a teaching check passed. They are not counts of correctly recognized photographs. Bridge uses a separate set of validation photographs we had already examined. Its results do not erase the adaptive failures or change the official test.

**Point:** Point to the side that answers the question.

### 48 — Q&A · feature transfer

**Remember:** F compared with C

**Say:** F adds feature guidance to B. We tested it on validation photographs we had already examined. C adds the relative term to B, and F scored lower in all three runs. The uncertainty range includes zero, so we found no clear reason to replace C.

**Point:** Point to the two definitions and comparison range.

### 49 — Q&A · Tomato evidence populations

**Remember:** Keep photo groups separate

**Say:** These groups of Tomato photographs answer different questions. Some supported development, while others show public images or edited inputs. We cannot combine them into one accuracy score. We also lack checked disease labels for the crops.

**Point:** Point to the row behind the question.

### 50 — Q&A · attribution and contribution

**Remember:** Credit sources, explain contribution

**Say:** We used the published datasets and methods listed here. Our contribution is the working small model and the controlled teaching comparison. We also built the image demo to inspect inputs and answers. Our reports include the failures as well as the gains.

**Point:** Point to the cited methods.

## Handovers

**After 18:** My teammate will explain the four teaching methods.

**After 36:** Next, my teammate will explain another test and show the demo.

## Five-minute operated demo

The six budgets below total five minutes, including slide41’s introduction. They are planning targets, not measured execution times. Speak only the conditional line that matches the visible state. Never invent a label, score or completed run. The 204-photo Flowers library contains training references; uploads have unknown labels. The short route uses the named reviewed examples instead.

### Demo 1 — Tomato whole photo and crop

**Budget:** 60 seconds

**Do:** In Tomato, press Run whole photograph. Draw a crop. Press Run this crop once.

**Say:** This is our Tomato model. It chooses among three diseases. The crop label is unknown. Qwen is only in our saved comparison.

### Demo 2 — Flowers models and one edit

**Budget:** 85 seconds

**Do:** Choose reviewed flowers-74. Obtain its whole-photo result with Run whole photo or Load completed whole photo. In Pixel Reveal, paint and choose Keep or Hide. Press Run painted input or Load completed painted input once. Wait for both completed answers.

**Say:** A seventeen uses ordinary teaching. B seventeen adds matching views. They trained separately, using the same design and seed. Both answer the original and edited images.

### Demo 3 — Compare the exact input versions

**Budget:** 40 seconds

**Do:** Open Compare changes. Select the completed edit and its whole photograph.

**Say:** Here are two versions of one photograph. Each has answers from both students. We can follow the same flower class across the two inputs.

### Demo 4 — Look inside the answer

**Budget:** 45 seconds

**Do:** Open Inside the answer. Select Whole view, Nine details, then Final answer. Inspect one captured tile. Keep the recorded equal mix.

**Say:** These are the actual views and saved numbers from this input. The final answer averages both branches for each class. Moving the slider calculates from saved numbers and runs no model.

### Demo 5 — Keep an unfavorable example

**Budget:** 30 seconds

**Do:** Load the reviewed flowers-4 whole photograph. Check the source label and both answers.

**Say:** A better average does not mean a better answer for every photograph. We keep the mistakes visible.

**If shown:** If the saved example shows A as Passion flower and B as Great masterwort, say: A matches this label, while B does not.

### Demo 6 — Return to the study

**Budget:** 40 seconds

**Do:** Open More, then Whole Flowers study. Return to the same image, then slide42.

**Say:** This demo shows how A seventeen and B seventeen respond to selected inputs. The study score uses all flower classes and three training runs. It includes both corrections and new mistakes. These few examples do not give an overall test score.

## Common result words for the demo

Use one line only when its condition is true. These alternatives are not a block to memorize or read together.

**If new:** The model has now run on this input.

**If saved:** This answer was saved earlier for these exact pixels.

**If pending:** This request has not finished. I will keep it and check its status.

**If failed:** This run failed. I can show a clearly labelled saved example.

**If changed:** We changed the pixels, and this answer changed.

**If unchanged:** The pixels changed, but the preferred class stayed the same.

**If wrong input:** This is a different saved input. I will not use it for that example.

**Operator safety:** Keep the source image and submitted pixels linked to the displayed answer. Use Recover for an uncertain request rather than submitting twice. If using a saved fallback, say so and show its exact pixels. Do not claim that it answers a new unfinished drawing. No model, service or allowance changes are part of this route.
