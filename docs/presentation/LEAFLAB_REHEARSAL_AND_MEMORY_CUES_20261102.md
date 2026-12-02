# LeafLab: rehearsal and memory cues

Aligned team edition · 2 November 2026. Use this with the aligned 44-slide deck, not an older 50-slide edition.

## One sentence everyone remembers

Tomato motivates the practical problem. Flowers tests better teaching for the small model. The workbench lets us inspect actual inputs, answers and mistakes.

## One cue for every slide

| Slide | Member | Visible title | Remember |
| --- | --- | --- | --- |
| 01 | 1 | LeafLab | One connected project |
| 02 | 1 | Tomato: the practical recognition task | One leaf, three choices |
| 03 | 1 | What does a model score mean? | High scores can fail |
| 04 | 1 | Tomato motivates, Flowers tests teaching | Problem, then controlled test |
| 05 | 1 | Can better teaching help the same student? | Same design, different teaching |
| 06 | 1 | One project, three connected outputs | Three connected outputs |
| 07 | 1 | The result we will explain | The main gain |
| 08 | 1 | One photograph becomes ten views | Whole picture, nine details |
| 09 | 1 | The overview keeps the full scene | Keep the whole scene |
| 10 | 1 | Nine overlapping regions retain detail | Fixed windows, closer details |
| 11 | 1 | One shared encoder reads every view | One shared image reader |
| 12 | 1 | Each detail produces class scores | Each detail gives scores |
| 13 | 1 | Attention gives each view a weight | Some details count more |
| 14 | 1 | Weighted scores form one detail branch | Combine scores, then probabilities |
| 15 | 1 | Two branches form the final answer | Average the two branches |
| 16 | 1 | Labels and guidance teach different things | Teach the same recognizer |
| 17 | 1 | The Flowers teacher is a vision model | Teacher and comparator differ |
| 18 | 1 | The teacher stays out of deployment | Student works without teacher |
| 19 | 2 | A: ordinary global teaching | A is our baseline |
| 20 | 2 | B: guidance matched to every view | Add view-specific guidance |
| 21 | 2 | Match the source region, not the pixels | Same region, different sizes |
| 22 | 2 | C: teaching changes between views | Teach change between views |
| 23 | 2 | D: disrupt only the relative pairing | D changes only pairing |
| 24 | 2 | Three comparisons, three questions | Three separate questions |
| 25 | 2 | What stays fixed | Keep the comparison fair |
| 26 | 2 | Three splits, three different jobs | Learn, choose, then test |
| 27 | 2 | Four recipes across three fitted seeds | Twelve fits, one comparison |
| 28 | 2 | Macro recall gives each class equal weight | Every class counts equally |
| 29 | 2 | View-matched teaching improves macro recall | Gain within this test |
| 30 | 2 | All three fitted seeds improve | All three runs improve |
| 31 | 2 | Gains come with regressions | Gains come with mistakes |
| 32 | 2 | Improvement is not uniform across classes | Some classes get worse |
| 33 | 2 | The relative term adds a smaller gain | Small gain after B |
| 34 | 2 | The pairing explanation stays unresolved | Keep the explanation open |
| 35 | 2 | Follow-up: adaptive teaching | Test adaptive teaching separately |
| 36 | 2 | Bridge: view guidance versus Nested | Check another baseline |
| 37 | 3 | Feature transfer did not establish a gain | Test feature guidance separately |
| 38 | 3 | Back to Tomato: historical comparison | Return to Tomato |
| 39 | 3 | Public photographs expose a remaining gap | Five out of ten |
| 40 | 3 | A disease-only model still labels a crop | A changed answer can fail |
| 41 | 3 | Demo: run or load exact answers | Run, load, then inspect |
| 42 | 3 | What the evidence supports | Keep each claim bounded |
| 43 | 3 | What we built and what comes next | Built now, test next |
| 44 | 3 | Better teaching, compact deployment | One story, three outputs |

## Exact handovers

After slide 18: **My teammate will compare four teaching methods while keeping this same student design.**

After slide 36: **We kept the supported view-guidance result. My teammate will connect the remaining limits to the workbench.**

## Calculated pacing

The non-demo speech totals 1567 words (636 / 654 / 277 by member). Handovers add 30 words. At 110 words per minute, plus pointing and physical handovers, the full route is about 22:00–23:46 including the five-minute demo. This is a plan, not completed rehearsal.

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

## Practise in five passes

1. Explain the whole project in one minute without slides.
2. Swap topics: Member 1 explains B versus A; Member 2 explains the Tomato failure; Member 3 explains branch averaging.
3. Speak the short Say text, point once, and move on. Do not read optional Q&A expansions.
4. Rehearse the demo with the visible model names and actual Run/Load state. Use the labelled saved fallback if necessary; never invent an outcome.
5. Time the full talk on the presentation laptop, then practise one question outside your own section.

Check the physical projector, agree actual individual contributions, retain attributions, and follow the institution’s AI-assistance requirements. Internal software checks do not replace these human steps.
