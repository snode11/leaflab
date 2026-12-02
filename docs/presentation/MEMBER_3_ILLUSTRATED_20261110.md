# Member 3 - illustrated screen-by-screen script

10 November 2026. Matches the current 41-slide deck. Read only SAY aloud. The extra pages are rehearsal cards, not extra speaking content.

Browser: http://127.0.0.1:53800/flower-lab. Use images-6.jpeg, 679 x 452. Default opening may be the older square photo. Existing measured results only.

## Private setup

1. Change photo > images-6.jpeg; Follow one class > Bird Of Paradise.
2. All records > Hide painted d805d25a > Open > Close records > Edit this input.
3. Zoom Ladder > Centre focus > 0 new inputs > Load saved result > Whole-image PNG control.
4. Keep slide 38 and the prepared browser ready. Return through silent divider 39 to 40; finish on 41.

## 01 / Introduce the demo, not a second results talk.

SLIDE 37 | TALK 14:00-14:30

![Actual screen for this passage](Screenshots/slide-37.png)

**DO:** Show slide 37 after silent section divider 36.

**POINT:** The follow-ups are context. The browser will use the main A/B comparison.

**SAY:** The follow-up studies tested other ideas, but they didn't replace the main result. For the demo, I'll stay with ordinary and view-matched teaching. Let's see how those two trained models respond when we change one photo.

**NEXT:** Advance to slide 38, then switch to the prepared browser.

**PRIVATE CHECK:** Current deck: 41 slides. This is not the earlier 32-slide version.

## 02 / This is your cue to open the browser.

SLIDE 38 | SWITCH AT TALK 14:30

![Actual screen for this passage](Screenshots/slide-38.png)

**DO:** Switch to the prepared Flower Lab browser tab. Do not start another app.

**POINT:** The slide hands over to the demonstration. The chosen browser photo is images-6.jpeg.

**SAY:** [No extra speech - switch to the prepared browser.]

**NEXT:** Begin the next card when your bird-of-paradise photo and both whole-image answers are visible.

**PRIVATE CHECK:** Private transition: slide 38 uses an earlier illustration. Do not confuse its photo or numbers with the upload.

## 03 / Name the two students. Show the whole input.

BROWSER 0:00-0:25 | TALK 14:30

![Actual screen for this passage](Screenshots/01-whole.png)

**DO:** Select Whole-image PNG control in the measured Zoom Ladder strip.

**POINT:** Whole photo: A17 Bird Of Paradise 70.46%; B17 Bird Of Paradise 99.69%.

**SAY:** I'll use my bird-of-paradise photograph here. A had ordinary teaching; B had view-matched teaching. For each edit, both see the same pixels. We'll test framing, inspect the branches and disturb the arrangement. I'm loading their actual recorded outputs, not running new inference.

**NEXT:** Select 80% side crop.

**PRIVATE CHECK:** Check images-6.jpeg, 679 x 452 px, request 46e60058. This upload has no independently verified reference label.

## 04 / A changes its answer at the wider crop.

BROWSER 0:25-0:45 | ZOOM LADDER

![Actual screen for this passage](Screenshots/02-zoom80.png)

**DO:** Click 80% side crop. Pause on the two result cards.

**POINT:** A17: Fire Lily 50.48%. B17: Bird Of Paradise 95.69%. Different top labels.

**SAY:** First, let's change the frame. At eighty percent, A changes to Fire Lily, while B keeps Bird of Paradise.

**NEXT:** Select 20% side crop without moving the focus.

**PRIVATE CHECK:** Request 7d6f3af2, 543 x 362 px. A's lower Bird score is 49.45%, not the Fire Lily top score of 50.48%.

## 05 / A changes back. Closer is not always better.

BROWSER 0:45-1:05 | ZOOM LADDER

![Actual screen for this passage](Screenshots/03-zoom20.png)

**DO:** Click 20% side crop. Point to the final card and then the complete strip.

**POINT:** At 20%: A17 Bird 97.86%, B17 Bird 99.49%. B fell to 78.87% at 60%, then recovered.

**SAY:** Now A changes back in the tighter crop. B kept the same label, but its score fell and recovered across the ladder. Closer is not automatically better.

**NEXT:** Choose Pixel Reveal, then Load saved result for the prepared patch.

**PRIVATE CHECK:** Request 76eccf32, 136 x 90 px. Percentages describe crop side lengths. Scores are not accuracy or calibrated confidence.

## 06 / Both final labels agree. Is that the whole story?

BROWSER 1:05-1:25 | SAVED PATCH

![Actual screen for this passage](Screenshots/04-patch.png)

**DO:** Pixel Reveal > Load saved result. Then click Pull apart this answer.

**POINT:** The grey patch is in the actual submitted image. Final labels both remain Bird Of Paradise.

**SAY:** Now I'll load this recorded patch. Both final labels still say Bird of Paradise. But that isn't the whole story.

**NEXT:** Scroll to the overview / pooled details / deployed final table.

**PRIVATE CHECK:** Check Hide painted, d805d25a, A17 68.01%, B17 99.29%. Load the saved mask; do not redraw it.

## 07 / The same final label hides different branches.

BROWSER 1:25-2:00 | PULL APART

![Actual screen for this passage](Screenshots/05-branches.png)

**DO:** Read A across the table, then B. Do not average the two winning-class percentages.

**POINT:** A: Bird overview, Fire Lily pooled details, Bird final. B: Bird in both branches and final.

**SAY:** Look inside A. Its overview prefers Bird of Paradise, while its pooled details prefer Fire Lily. B's two branches agree here. The final answer combines all the class scores, not just the winning labels. So the same final label can hide different branch responses.

**NEXT:** Click Try the branch balance, then Overview only.

**PRIVATE CHECK:** A's Bird arithmetic is (99.89% + 36.13%) / 2, about 68.01%. The 58.24% detail winner is Fire Lily, a different class.

## 08 / Use only the recorded overview branch.

BROWSER 2:00-2:15 | BRANCH BALANCE

![Actual screen for this passage](Screenshots/06-overview-only.png)

**DO:** Click Overview only. Point to the two calculated labels.

**POINT:** Both calculated labels are Bird Of Paradise: A17 99.89%, B17 99.95%.

**SAY:** I'll change only the balance, using the saved branch scores. Overview only gives Bird of Paradise for both.

**NEXT:** Click Details only.

**PRIVATE CHECK:** This is a saved-score what-if. The recorded deployed answers remain A17 68.01% and B17 99.29%.

## 09 / Use only the pooled detail branch.

BROWSER 2:15-2:30 | BRANCH BALANCE

![Actual screen for this passage](Screenshots/07-details-only.png)

**DO:** Click Details only. Point to A changing label while B keeps its label.

**POINT:** A17 becomes Fire Lily 58.24%. B17 stays Bird Of Paradise 98.63%.

**SAY:** With details only, A gives Fire Lily; B stays with Bird of Paradise.

**NEXT:** Click Deployed 50/50.

**PRIVATE CHECK:** Pooled details means the combined detail branch, not one individual crop prediction.

## 10 / Restore the deployed balance before continuing.

BROWSER 2:30-2:45 | BRANCH BALANCE

![Actual screen for this passage](Screenshots/08-restored.png)

**DO:** Click Deployed 50/50. Check that the calculator returns to the recorded answer.

**POINT:** Bird Of Paradise returns for both: A17 68.01%, B17 99.29%.

**SAY:** Now I'll restore fifty-fifty. These are calculations from recorded outputs, not new model runs.

**NEXT:** Click Inspect the actual input views, then Detail 8 - pixels changed.

**PRIVATE CHECK:** Only the calculation changed. No model weights, saved results or deployed probabilities were edited.

## 11 / Connect the edit to the ten actual inputs.

BROWSER 2:45-3:10 | DETAIL 8

![Actual screen for this passage](Screenshots/09-detail8.png)

**DO:** Select Detail 8. Point from the source rectangle to the before/after captures. Then Back to image.

**POINT:** 4 of 10 inputs changed: overview and Details 7, 8 and 9. Detail 8 shows the covered pixels.

**SAY:** The patch changed four of the ten actual inputs. This detail view shows where. It connects our edit to the architecture, rather than showing a made-up explanation map.

**NEXT:** Open Tile Lab, then Restore layout > Scatter tiles > Load saved result.

**PRIVATE CHECK:** These are actual 224 x 224 captured inputs. Selecting a capture does not run a model or produce a per-view prediction.

## 12 / Show the intact-grid control first.

BROWSER 3:10-3:25 | TILE LAB

![Actual screen for this passage](Screenshots/10-intact.png)

**DO:** Tile Lab > Restore layout > Scatter tiles > Load saved result. Select Intact tile control.

**POINT:** Intact grid: both Bird Of Paradise. A17 99.06%; B17 99.05%.

**SAY:** Now keep the image pieces but shuffle their order. Here's the intact grid first.

**NEXT:** Select Your tile arrangement.

**PRIVATE CHECK:** Both tile conditions use the same 678 x 450 grid. Do not substitute the 679 x 452 whole-photo baseline.

## 13 / Keeping a label does not mean staying unaffected.

BROWSER 3:25-3:55 | TILE LAB

![Actual screen for this passage](Screenshots/11-shuffled.png)

**DO:** Click Your tile arrangement. Point to A changing label and B losing score.

**POINT:** A17: Fire Lily 68.94%. B17: Bird Of Paradise 53.00%, down from 99.05%.

**SAY:** A changes to Fire Lily. B keeps Bird of Paradise, but its score drops from about ninety-nine to fifty-three. So keeping the label does not mean the model was unaffected.

**NEXT:** Open Whole study from the page header.

**PRIVATE CHECK:** B's label stays the same, but its score falls by about 46 percentage points. Do not call B unaffected or claim robustness from this example.

## 14 / Use the complete test for the performance claim.

BROWSER 3:55-4:15 | RETURN BY 4:30

![Actual screen for this passage](Screenshots/12-study.png)

**DO:** Click Whole study. Point once to +4.40 pp, then both corrections and regressions.

**POINT:** 86.82% versus 91.21% mean macro recall. 1,182 corrections and 417 regressions across seed-photo outcomes.

**SAY:** These tools show behaviour, not overall accuracy. The full test supports the four point four percentage-point gain, with both corrected answers and new mistakes. That is the evidence behind our main conclusion.

**NEXT:** Stop clicking by 4:15. Switch to slide 38; advance through silent 39 to slide 40 by 4:30.

**PRIVATE CHECK:** 6,149 unique official-test photos, 102 classes, 3 fitted seeds. The 18,447 seed-photo outcomes repeat those photos; they are not unique images.

## 15 / State the scope of the result.

SLIDE 40 | TALK 19:00-19:30

![Actual screen for this passage](Screenshots/slide-40.png)

**DO:** Return to slide 40, after silent divider 39.

**POINT:** Average teaching benefit, not a guarantee for every image or a confirmed mechanism.

**SAY:** So view-matched teaching helped on average, but it did not improve every response. We also haven't confirmed that the intended relative pairing explains the extra effect. The next step is to check reliability on genuinely new photographs, not just collect more impressive scores.

**NEXT:** Advance to slide 41.

**PRIVATE CHECK:** The selected upload and its edits are illustrations. The complete official test supplies the headline result.

## 16 / Close on the small deployed student.

SLIDE 41 | TALK 19:30-20:00

![Actual screen for this passage](Screenshots/slide-41.png)

**DO:** Show slide 41. Finish here; do not open another tool in the timed talk.

**POINT:** The teaching changes. Recognition still uses the compact student; the teacher is training-only.

**SAY:** The useful change is in teaching, while deployment still uses a compact student. The larger teacher helps during training; it does not run in this demonstration. That is our main contribution: better guidance for the same small architecture. Thank you.

**NEXT:** Finish. Open other tools only for a specific question.

**PRIVATE CHECK:** Target team finish 20:00; ceiling 21:00. This is a rehearsal budget, not a measured human speaking time.
