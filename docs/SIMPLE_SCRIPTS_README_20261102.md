# LeafLab: an easier way to rehearse

Use your numbered member script first. The memory sheet is for practice after you understand your part. The demo cue sheet is for the person operating the app.

## What to learn

Do not try to memorize every sentence. Learn the short cue for each slide and the meaning behind it.

For each slide:

1. Look at its title and your cue.
2. Point to the image, diagram or number named in the script.
3. Say the short explanation in a calm voice.
4. Move on when the point is clear.

Read only **Say** aloud. **Remember** and **Point** are private reminders. Backup answers are for questions, not extra material to squeeze into the main talk.

If you forget a sentence, explain the visible point in your own words. Keep the meaning. Do not replace a limited finding with a stronger claim.

## The story in one breath

Tomato gives us a practical recognition problem. Flowers lets us test better ways to teach a small model. Matching-view teaching improves the Flowers result. The demo lets us change an image and inspect the trained models' answers. Tomato still needs more reliability work.

## Your three parts

| Speaker | Main slides | Your job |
|---|---|---|
| Member 1 | 1–18 | Explain the problem, how the small model reads an image, and the teacher's role. |
| Member 2 | 19–36 | Explain what changed in training, how we compared it, and what the results show. |
| Member 3 | 37–44, including the demo | Explain the remaining limits, operate the image tools, and finish with the main takeaway. |

Replace Member 1, 2 and 3 with your names. These are speaking roles, not a record of who did each research task.

## Timing without extra memorization

At about 110 words per minute:

| Part | Spoken words | Speech only |
|---|---:|---:|
| Member 1, slides 1–18 | 651 | 5:55 |
| Member 2, slides 19–36 | 658 | 5:59 |
| Member 3, slides 37–44 excluding the demo | 274 | 2:29 |
| Main slide narration total | 1,583 | 14:23 |

The demo takes its own **five-minute slot**. Its 192 base words include the
slide 41 introduction; do not add that speech time again. The two handover
sentences add about ten seconds. The six hidden Q&A slides are not part of the
main talk.

Allow about three to five seconds per non-demo page to point and change slides,
plus 20–40 seconds for the two speaker changes. That gives a **calculated plan
of about 22–24 minutes**, not a measured rehearsal. Point while explaining when
it feels natural. Do not add silent waits or extra words to reach a target.

## Keep these words simple

| Term on a slide | Plain meaning |
|---|---|
| Class | One category, such as a flower type. |
| Compact student | The small model that learns and later answers requests. |
| Teacher | A larger model that gives guidance during training. |
| Distillation | Teaching the small model using the teacher's outputs. |
| View | One whole-picture image or one cropped region sent to the model. |
| Encoder | The shared image reader that turns a view into numbers. |
| Features | The numbers the image reader produces. |
| Attention weights | Learned weights used to combine the detail views. They are not a verified explanation of the decision. |
| Branch | One path through the model: the whole-picture path or the detail path. |
| Seed | A number that controls the random setup of a training run. |
| Macro recall | Work out the share of correct answers in each class, then average the class results equally. |
| Regression | A case that the comparison model gets wrong after the reference model got it right. |
| Uncertainty interval | A range used to express uncertainty in a comparison. Here it holds the already-trained models fixed. |

## The training recipes

- **A:** labels plus guidance for the final answer. A already has a teacher.
- **B:** A, plus teacher guidance matched to each view.
- **C:** B, plus guidance on how scores change between whole and detail views.
- **D:** C with the pairing changed only in that extra lesson. B's matching-view guidance stays.

You can explain these in your own words. Do not say that A has no teacher or that D removes all matching guidance.

## Say the numbers clearly

Read the exact numbers from the slide instead of memorizing every digit.

- **86.82%:** “eighty-six point eight two percent.”
- **91.21%:** “ninety-one point two one percent.”
- **+4.40 percentage points:** “up four point four percentage points.” Do not call this a four-point-four-percent increase.
- **5/10:** “five out of ten.”
- **A17 / B17:** “A seventeen / B seventeen.” These are two separately trained students, not an ensemble.

Pause briefly after the main result. Give the audience time to see it. Show the regressions as well as the corrections.

## Demo language that stays true

Before pressing a control, say what will change: “I will change the input and keep the trained model fixed.”

If you run a new input, wait for the completed answer. If you load an existing answer, say: “This is a saved result for this exact input.” A drawing alone has no new model result.

Describe what you actually see. A different label is not automatically a better answer. Crops and edited inputs do not have verified disease or flower labels. The full Flowers study, rather than the selected demo pictures, supports the average performance claim.

## A short practice routine

**First pass:** Read your script aloud while looking at the slides. Mark any word that feels awkward.

**Second pass:** Use only the memory cues. Try to explain each slide without reading the full paragraph.

**Team pass:** Practise the handovers and the actual demo together. Time the whole talk. Speaking estimates assume about 110 words per minute, but your real timing includes pointing, slide changes and operating the app. Do not add silent waits just to reach a target.

The slide design, research results and demo are unchanged by this script revision. The new PowerPoint copy carries the simplified notes so Presenter View and the separate scripts agree.
