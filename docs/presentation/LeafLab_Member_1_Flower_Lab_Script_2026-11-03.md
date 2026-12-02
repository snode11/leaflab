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
