# Current PowerPoint and demonstration review

11 November 2026. Source: `LeafLab_Final_Defense_41_Slides_2026-11-10.pptx`, SHA256 `f647eb90ea0e50b40b87cd0ecd714f8da5b7fdb23d2fe05266b5ec8e25d4be54`.

**Resolution, later on 11 November:** the alignment fixes below have now been applied to the new dated editable deck, with a native PowerPoint PDF and matching Member 3 guide. See [PPT_DEMO_ALIGNMENT_20261111.md](PPT_DEMO_ALIGNMENT_20261111.md). The review below is retained as the historical finding, not a list of still-open fixes. The original source deck remains unchanged.

## Main decision

Keep the presentation's research story and the existing Flower Lab. The missing connection was between operating the demo and explaining the recognizer. The browser should demonstrate the implemented input pipeline, the two branch outputs and the deployed combination rule. The complete official test, not the selected uploaded photograph, supplies the performance claim.

This review does not overwrite the PowerPoint. The revised Member 3 guide supplies corrected narration and navigation now. The small slide changes below should be applied to the same editable deck, not used as a reason for another redesign.

## What the demonstration now explains

1. **Training changes; architecture stays fixed.** A already uses teacher guidance. B adds guidance matched to each view. The students have separately learned weights.
2. **Image edits change actual model inputs.** Cropping rebuilds the overview and nine details. A same-canvas mask can affect several overlapping captures.
3. **The final label hides computation.** Overview and pooled details can disagree. The deployed answer averages the probability for each same class, not the two winning percentages.
4. **A controlled perturbation exposes a limitation.** Rearranging an intact tile grid changes arrangement while retaining the same grid pixels. B retaining its label does not make its 99.05% to 53.00% score drop disappear.
5. **The full test answers the research question.** B minus A is +4.40 percentage points in mean macro recall across the three fitted seeds. Both corrections and regressions are counted.

The revised interface makes the A/B training distinction and shared deployment recipe visible; gives each tool a specific question; and derives a short interpretation from the selected completed response. Draft edits never acquire an invented result or replace the explanation of an earlier completed response.

## Required alignment fixes

| Priority | Location | Finding | Exact correction |
| --- | --- | --- | --- |
| High | Slide 38 | Its Passion Flower example differs from the chosen `images-6.jpeg` browser route. Its crowded central copy includes the browser cue beside a different result. | Use the same bird-of-paradise upload and the whole-image-to-patch response used in the guide. Title: **Operate the recognizer. Trace the answer.** Three short cues: **Change the input / Inspect the ten views / Follow the 50/50 answer**. Keep one clear **Open Flower Lab** cue. Do not label the upload as verified ground truth. |
| High | Slide 38 notes | The failure route still says to continue to slide 33. | Return through silent divider 39 to **40**, then **41**. Replace the old browser script with the new screenshot-matched guide. |
| High | Shared PDF | The PDF beside the current PPTX is older than the PPTX and contains superseded content. | Export a fresh PDF from the current deck after the targeted edits. Do not redistribute the old PDF as the latest presentation. |
| Medium | Slide 37 | “Extra feature guidance versus C” can suggest that F is C with one extra term. | Label it **F = B + feature guidance, compared with C**. Keep it a separate exposed-validation follow-up. The notes already preserve this distinction. |
| Medium | Slide 40 | “Input sensitivity, not test accuracy” only states a limitation and misses the working-system contribution. | Replace that row with **Working recognizer: edited input → actual views → branch outputs → final answer**. Add **This selected example does not estimate accuracy** as the boundary. |
| Medium | Member 3 closing script | The previous illustrated guide closed without restating the measured gain; this differs from slide 41, which already contains it. | Use the new closing passage: implemented recognizer, controlled teaching comparison, +4.40 pp mean macro recall, unchanged student architecture, teacher training-only. Do not remove the limitation on the relative-pairing explanation. |

## Keep these already correct elements

- There are **41 visible slides**, including seven intentional silent section dividers: **3, 6, 16, 24, 29, 36, 39**. None is hidden. This is 34 content slides, not 41 full speaking segments.
- Member 1 covers **1-15**; Member 2 **16-35**; Member 3 **36-41**. Slide **38** is the browser switch. The browser returns to **40**, then the conclusion on **41**.
- The current PPTX outline has no audience-facing times or slide ranges. The older PDF does; do not “fix” the already-correct PPTX outline.
- Current slide 31 correctly shows B17 **91.09%**. The old PDF's **91.10%** is stale. B29 is 91.35%; B43 is 91.20%.
- Slide 36's section number is correctly **06** in the PPTX. Do not mistake its physical page number 36 for the section number.
- Slide 41 already states **+4.40 pp**, the evaluation population, compact student deployment and the unresolved pairing explanation. Its scientific conclusion is not empty; the previous spoken version failed to connect it to the demonstration.
- The ordinary baseline already has a teacher. D retains the correctly matched view term and disrupts only the relative teacher pairing. C-D is not a test of removing all view guidance.
- Macro recall, class score and accuracy are not interchangeable. The 18,447 outcome count repeats 6,149 photographs over three seeds; it is not 18,447 unique photographs.

## Whole-deck content and diagram check

| Slides | Check and decision |
| --- | --- |
| 1-6 | Practical motivation → compact architecture → research question. Keep the separation between training guidance and deployment. No measured speed-up claim. |
| 7-9 | One overview and nine overlapping half-width/half-height details; each resized to 224 × 224; shared MobileNetV3 Small; ten 576-dimensional outputs. Geometry and data flow are consistent with the retained implementation. |
| 10-12 | 576 → 128 projection; class-specific attention normalized across nine views; weighted raw detail logits before Softmax; final 50/50 average of overview/detail probability vectors. Do not average raw branch logits or winning scores from different classes. |
| 13-15 | Labels plus teacher guidance; frozen DINOv2 ViT-B/14 with the retained Flowers head; teacher training-only. The browser operates student checkpoints, not the teacher. |
| 17-23 | A retains global distillation. B adds the mean of ten corresponding-view KL terms with T=4. C adds relative detail-minus-overview guidance. D permutes only relative teacher detail associations. Arrow directions and KL teacher/student order match the written methods. |
| 25-28 | 20 epochs for this teaching study, not the separate 60-epoch adaptive study; 1,020 train / 1,020 validation / 6,149 test; four recipes × three fitted seeds; class-average recall then average across fits. |
| 30-35 | Main B-A +4.40 pp, C-B +0.48 pp, C-D +0.18 pp with an interval crossing zero. Corrections 1,182 / regressions 417; class directions 86 / 11 / 5. No population-wide seed uncertainty or universal robustness claim. |
| 37-41 | Keep the main A/B result separate from follow-ups. Align the actual demonstration, its return cue and its spoken conclusion as specified above. |

## Visual export boundary

All 41 slides were read in actual presentation order, including their notes, and inspected in a new LibreOffice rendering. That rendering shows **stretched equation typography** on several math pages (especially 10-12, 17, 19, 21-22 and 28); page 28 also exposes an empty upper-limit placeholder. The mathematical definitions remain readable in the source, but this export is not suitable as a final audience PDF. This is an observed rendering problem, not a claim that PowerPoint itself renders identically.

Check those pages in Microsoft PowerPoint's Slide Show and use its PDF export after editing. If the distortion appears there too, resize the native equation objects without changing the formulas. Do not flatten the equations to screenshots merely to conceal an export problem. Desktop PowerPoint rendering and physical projector readability have not been verified in this pass.

Slide 38 is too dense even in the fresh rendering. Simplifying that one handover page is more useful than adding another explanation slide.

## Timing and presentation recommendation

Keep the team target at **20 minutes**, with a **21-minute ceiling**. Member 3 has six minutes: about 30 seconds on 37, 4:30 in the browser including the return, 30 seconds on 40, and 30 seconds on 41. The new script has **345 browser words: approximately 3:08 of speech at 110 words/minute**, leaving about 1:22 for the actual clicks and pauses. A human timed rehearsal is still required.

The main path is **frame → mask → trace the branches → check the actual captures → rearrange → return to the whole test**. Other tools remain available for questions, not as another compulsory tour. If time runs short, skip the optional tile comparison and close on the whole test; do not rush the branch explanation or hide adverse outcomes.

## Verification and preserved work

- All **588** app JavaScript tests passed after the interface changes.
- A separate browser workspace exercised the screenshot route, the branch calculator endpoints and restoration, capture selection, exact tile control, whole-study return, all seven tool questions and the draft-versus-completed warning.
- No horizontal overflow at 1600 and 1366 CSS-pixel desktop widths.
- This pass reused existing results: **161 Flower records + 14 Tomato records**, unchanged. No new training or model inference was requested.
- Original PowerPoint, previous guides, model weights, uploaded photos and saved responses remain unchanged. Existing user browser tabs were not operated.

Sources: `docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md`, `FLOWERS102_FINAL_TEST_METHODS.md`, `FLOWERS102_VIEW_TRANSFER_METHODS.md`, the canonical final-test analysis, and the exact saved request records reproduced in the Member 3 guide. The source deck's SHA256 is recorded above so a later revision cannot silently inherit this review.
