# Member 3 project demonstration and speaking guide

11 November 2026. Use the current 41-slide presentation. Read only SAY aloud. Browser budget 4:30; Member 3 target six minutes; team target 20 minutes, ceiling 21.

## What the demonstration contributes

Show the implemented recognizer: edited pixels become actual views, branch outputs and a 50/50 final answer. Compare two separately trained A17/B17 students. The selected photo illustrates behaviour; only the complete official test supports the average teaching benefit.

## Private setup

1. Open http://127.0.0.1:53800/flower-lab. Choose images-6.jpeg, 679 x 452.
2. Set Follow one class to Bird Of Paradise.
3. All records > Hide painted d805d25a > Open > Close records > Edit this input.
4. Zoom Ladder > Centre focus > Load saved result (0 new inputs). Wait until both scores appear on all five cards. Choose Whole-image PNG control.
5. Start Member 3 on slide 37 after silent divider 36. Slide 38 opens the browser; return through silent 39 to 40, then 41.
6. Use Presentation/LeafLab_Final_Defense_41_Slides_2026-11-11.pptx and its matching PDF. The deck, photos, return cues and notes are aligned with this guide.

If Run appears instead of Load saved result, restore the matching saved input. Do not imply a loaded response is new inference. Do not redraw the patch or mix the 679 x 452 upload with the earlier square bird photo.

## 01 Introduce what we built.

SLIDE 37 / TALK 14:00-14:30

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/slide-37.png)

**DO:** Advance through silent divider 36. Show slide 37 briefly.

**POINT:** The follow-ups did not replace the main A/B comparison.

**SAY:** My part connects those experiments to the working system. Adaptive teaching and feature transfer did not justify replacing the main recipe. The separate bridge study scored higher, but used examined validation data. Our strongest recognition evidence remains the complete official test. Now let's inspect the two trained students.

**WHY:** Connect the completed experiments to a working recognizer, not a second results slideshow.

**NEXT:** Advance to slide 38. Have the prepared browser ready.

**PRIVATE CHECK:** F is B plus feature guidance, compared with C. It is not C plus feature guidance.

## 02 Open the browser on this cue.

SLIDE 38 / SWITCH AT 14:30

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/slide-38.png)

**DO:** Switch to Flower Lab. The slide and browser show the same uploaded photograph.

**POINT:** The browser route uses images-6.jpeg, the 679 x 452 bird photograph.

**SAY:** [Switch to the browser; no extra speech.]

**WHY:** One continuous case keeps the methodology, controls and answers connected.

**NEXT:** Start the next passage when the whole photo and both answers are visible.

**PRIVATE CHECK:** Slide 38 opens the browser. Return through silent divider 39 to 40, then conclude on 41.

## 03 Two trained students, one input.

BROWSER 0:00-0:30

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/01-whole.png)

**DO:** Select Whole-image PNG control. Keep Follow one class set to Bird Of Paradise.

**POINT:** Whole input: A17 Bird 70.46%; B17 Bird 99.69%.

**SAY:** These are two real, trained flower recognizers. A already learned from a teacher; B also received guidance matched to each view. Their architecture is the same. I'm using recorded runs here so we can inspect the exact inputs and answers.

**WHY:** This is the implemented A/B comparison from the methods section, not two unrelated AI products.

**NEXT:** Select 80% side crop.

**PRIVATE CHECK:** Request 46e60058. Uploaded photo: no independently verified class label. This action loads, not runs.

## 04 Framing changes the model inputs.

BROWSER 0:30-0:50

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/02-zoom80.png)

**DO:** Click 80% side crop. Point to the different labels, not just the larger score.

**POINT:** A17 Fire Lily 50.48%; B17 Bird 95.69%. Crop: 543 x 362.

**SAY:** Changing the frame rebuilds the overview and nine details. A now chooses Fire Lily. That matters because a photograph's framing changes the evidence our recognizer actually receives.

**WHY:** The ten-view recipe acts on the submitted image. Zooming is not simply magnifying an unchanged internal feature.

**NEXT:** Select 20% side crop. Keep the same centre focus.

**PRIVATE CHECK:** Request 7d6f3af2. A's Bird score is 49.45%; 50.48% belongs to Fire Lily.

## 05 Read the complete response, not one crop.

BROWSER 0:50-1:10

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/03-zoom20.png)

**DO:** Click 20% side crop. Point across all five measured positions.

**POINT:** A17 Bird 97.86%; B17 Bird 99.49%. B was 78.87% at 60%.

**SAY:** A returns to Bird of Paradise here. B keeps that label throughout, but its score also falls and recovers. The lesson is not 'zoom more'; it is to check the whole response, not one impressive crop.

**WHY:** The tool tests sensitivity to framing. It does not prove that a tighter crop improves accuracy.

**NEXT:** Pixel Reveal > Load saved result for the prepared patch.

**PRIVATE CHECK:** Request 76eccf32; 136 x 90. This is not the older square upload with different 20% scores.

## 06 Ask what the final label hides.

BROWSER 1:10-1:25

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/04-patch.png)

**DO:** Pixel Reveal > Load saved result. Then Pull apart this answer.

**POINT:** The real submitted image contains the grey patch. Both final labels are Bird.

**SAY:** Now I'll hide a small part without changing the canvas. Both final labels agree. Does that mean they reached the answer in the same way?

**WHY:** A controlled input edit can reveal disagreement that a single top label conceals.

**NEXT:** Read the overview, pooled details and final columns.

**PRIVATE CHECK:** Saved Hide painted request d805d25a. A17 68.01%; B17 99.29%. Do not redraw a different patch.

## 07 Trace the actual branch computation.

BROWSER 1:25-1:55

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/05-branches.png)

**DO:** Read A across the table; then B. Compare branches within each student.

**POINT:** A: Bird overview / Fire Lily details / Bird final. B: Bird in both branches.

**SAY:** Not here. A's overview prefers Bird of Paradise, but its detail branch prefers Fire Lily. B's branches agree. This is why we inspect the computation: the winning label alone hides how the model combined conflicting evidence.

**WHY:** This turns the two-branch diagram and fusion formula into an inspectable implemented calculation.

**NEXT:** Try the branch balance > Overview only.

**PRIVATE CHECK:** A Bird: (99.89% + 36.13%) / 2 = about 68.01%. Do not average Bird 99.89% with Fire Lily 58.24%.

## 08 Isolate the overview contribution.

BROWSER 1:55-2:10

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/06-overview-only.png)

**DO:** Click Overview only. No model is rerun.

**POINT:** Calculated answers: both Bird; A17 99.89%, B17 99.95%.

**SAY:** This control uses the saved branch scores. With only the overview, both select Bird of Paradise.

**WHY:** An intervention on the fusion calculation isolates a branch; it is not a new trained model.

**NEXT:** Click Details only.

**PRIVATE CHECK:** Saved-score what-if. The stored deployed responses are not changed.

## 09 Now isolate the pooled details.

BROWSER 2:10-2:20

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/07-details-only.png)

**DO:** Click Details only. Point to A changing category.

**POINT:** Calculated answers: A17 Fire Lily 58.24%; B17 Bird 98.63%.

**SAY:** With only the details, A switches to Fire Lily. Its overview therefore matters to the deployed answer.

**WHY:** For this stored response, the overview changes the winning class of the fused answer.

**NEXT:** Click Deployed 50/50.

**PRIVATE CHECK:** Details means the pooled branch, not an individual crop prediction.

## 10 Restore and explain the actual rule.

BROWSER 2:20-2:40

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/08-restored.png)

**DO:** Click Deployed 50/50. Confirm both stored final answers are recovered.

**POINT:** A17 Bird 68.01%; B17 Bird 99.29%.

**SAY:** Restoring fifty-fifty brings A back. We average the score for each same class, not the two winning percentages. This is the prediction rule from our methodology, working on an actual response.

**WHY:** The audience can connect the result to the formula, instead of treating the app as an unexplained classifier.

**NEXT:** Inspect the actual input views > Detail 8 - pixels changed.

**PRIVATE CHECK:** Only the calculator changed. No weights, recorded probabilities or saved outputs were modified.

## 11 Connect the patch to the ten views.

BROWSER 2:40-3:05

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/09-detail8.png)

**DO:** Select Detail 8. Point from its source bounds to the actual before/after captures.

**POINT:** 4 of 10 inputs changed: overview and Details 7, 8, 9.

**SAY:** Here are the actual model inputs. The patch reached four overlapping views. These are the kinds of views that B received matching guidance for during training. This shows the implementation, not proof of why B improved overall.

**WHY:** This demonstrates what a view means in view-matched teaching. It does not invent a causal explanation.

**NEXT:** Back to image > Tile Lab > Restore layout > Scatter tiles > Load saved result.

**PRIVATE CHECK:** Detail 8: [169,226,510,452], captured at 224 x 224. Captures are not saliency or teacher images.

## 12 Use the right arrangement control.

BROWSER 3:05-3:20

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/10-intact.png)

**DO:** Load the prepared tile experiment, then select Intact tile control.

**POINT:** Both Bird: A17 99.06%; B17 99.05%. The shared grid is 678 x 450.

**SAY:** Finally, keep the tile pixels but change their arrangement. We compare with the intact grid, so the control has the same pixels.

**WHY:** A matched control makes the manipulation interpretable rather than a random visual effect.

**NEXT:** Select Your tile arrangement.

**PRIVATE CHECK:** Intact request f3b91f7d. Both grid versions omit the same edge pixels; do not use the 679 x 452 original as this control.

## 13 Do not hide the weaker response.

BROWSER 3:20-3:50

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/11-shuffled.png)

**DO:** Click Your tile arrangement. Show the changed label and the score drop.

**POINT:** A17 Fire Lily 68.94%; B17 Bird 53.00%, down from 99.05%.

**SAY:** A changes category. B keeps Bird of Paradise, but falls to fifty-three percent. So B was affected too. This is a useful stress test, not evidence that B is always robust.

**WHY:** Inspecting failures is useful for understanding the deployed recognizer and choosing future reliability tests.

**NEXT:** Open Whole study.

**PRIVATE CHECK:** Request 9cb81b65. B loses about 46.05 percentage points. Scores are not calibrated confidence.

## 14 Separate the demonstration from the test.

BROWSER 3:50-4:15 / RETURN BY 4:30

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/12-study.png)

**DO:** Whole study: point to the gain, then both corrections and regressions.

**POINT:** +4.40 pp mean macro recall; 1,182 corrections and 417 regressions.

**SAY:** Our demo explains the recognizer and exposes failure modes. Overall improvement comes from the complete test: four point four percentage points, with corrections and regressions both counted.

**WHY:** The working tool supports inspection; the complete test supports the research performance claim.

**NEXT:** Switch back to PowerPoint. Pass silent divider 39 and stop at slide 40.

**PRIVATE CHECK:** 6,149 unique test photos x 3 fitted seeds = 18,447 seed-photo outcomes, not unique photos.

## 15 Say exactly what remains unresolved.

SLIDE 40 / TALK 19:00-19:30

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/slide-40.png)

**DO:** Show slide 40. Do not reopen the browser during this passage.

**POINT:** A measured recipe benefit is not a guarantee or a confirmed pairing mechanism.

**SAY:** The result supports adding view guidance under our tested conditions. It does not guarantee a better answer for every photograph, and the relative-pairing explanation is still unresolved. New photographs and a reliable rejection option are the next practical checks.

**WHY:** State a specific next research need, instead of ending with a generic disclaimer.

**NEXT:** Advance to slide 41.

**PRIVATE CHECK:** An interval crossing zero does not prove that C and D are equivalent.

## 16 Close on the actual contribution.

SLIDE 41 / TALK 19:30-20:00

![Actual screen for this passage](/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3/Screenshots/slide-41.png)

**DO:** Finish on slide 41. Point to Built, Tested and Inspectable: these are the three project outputs.

**POINT:** Working recognizer + controlled teaching comparison + inspectable computation.

**SAY:** We built a compact recognizer, compared four teaching methods, and made the responses inspectable. Matching-view guidance improved average recall by four point four percentage points without enlarging the architecture. The relative term added less; its pairing explanation remains unresolved. The teacher is used during training, not recognition. Thank you.

**WHY:** The conclusion combines what was built, what was measured and the practical deployment implication.

**NEXT:** End the timed presentation. Take questions.

**PRIVATE CHECK:** Keep the metric as mean macro recall across the three fitted seeds. Do not claim a new architecture or universal robustness.

## Recovery and questions

If a response or capture fails to load, do not infer its output from a thumbnail or older result. Use the corresponding screenshot in this PDF and say it is the previously recorded response. If you are behind time, skip the tile comparison, show the complete test, and return to slide 40. Do not rush the branch explanation.

Keep/Remove asks region versus context. Region Scanner measures nine distinct covered inputs; it is not an attention map. Stress test compares controlled image degradation. These remain optional tools for a specific judge question, not extra stages in the timed path.

## If asked why the demo is useful

It makes the compact recognizer inspectable beyond its final label: actual input pixels, changed views, branch disagreement and the deployed fusion rule. That helps us examine failures. The complete test, not a selected impressive photo, establishes the average benefit of the teaching recipe.
