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
