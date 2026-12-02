# LeafLab Flower Lab: five-minute presenter guide

3 November 2026. Use this guide with slide 30 of the matching 32-slide deck and Member 3's script. The demonstration is part of the talk, not an extra presentation after it.

**Remember:** Name the models. Change the pixels. Compare the same class. Inspect the calculation. Return to the full evidence.

## Before the audience arrives

Open http://127.0.0.1:53800/flower-lab on the presentation laptop. The local service and existing model assets must already be available. A shared ZIP is not a portable model runtime.

Use the deliberately selected Passion Flower example, source flowers-74. Open the Whole-image PNG response in Response Reel. The canonical completed request starts 3b25ac03. Check that both answer cards and the photograph load before presenting.

For a reliable five-minute route, use the exact saved Keep / Remove pair: Keep window starts 055fd461; Hide window starts 7657a5ec. The retained window is [167,125,500,375] in the 667 × 500 source. Use the row's actual request/input information to confirm identity. Do not choose a convenient different result if it fails to match.

The ordinary student is A17; the view-matched student is B17. They are real trained Compact102 checkpoints on the local CPU. No large teacher or training runs here. Opening, editing, Load, Replay and Pull apart do not execute a new inference.

**Operator safety:** Keep the service and any existing pending request intact. Do not reset the allowance or submit repeated jobs. If a new input is needed, its explicit Run action is available, but wait for the same request's status. The rehearsal route does not require new inputs.

## 1. 0:00-0:40 - Establish the experiment

[SCREENSHOT:whole | Whole photograph and two actual students. The scores belong to different top classes; Follow one class supplies a valid common-class comparison.]

**Do:** Point to the source photograph and the two persistent model cards. Open Explain the two models only if the audience asks. Keep the whole-image result visible.

**Say:** These are two trained copies of the same small design. A had ordinary teaching. B also had guidance matched to its views. Both now work without the large teacher. This is a selected example; our complete test, not this picture, supports the average gain.

**Point:** For this recorded whole-image response, A's top class is Hard-Leaved Pocket Orchid 49.31%. B's top class is Passion Flower 46.07%. Those are uncalibrated scores for different classes, not directly comparable confidence values.

## 2. 0:40-1:40 - Change the available information

[SCREENSHOT:keep-remove | Keep / Remove makes the input experiment visible. An edit is a draft until Run or an exact completed result is loaded.]

**Do:** Select Keep / Remove. Show the proposed window and its visible preview. Load the exact saved pair if the prepared window matches. Otherwise open the named Keep and Hide records in Response Reel. Show both, not just the better-looking answer.

**Say:** I will keep the image size and change which pixels are available. Keeping this window asks what the selected region supplies. Hiding the same window asks what remains in the context. These exact responses were already computed by both models, so I can compare them without waiting for a new run.

**Point:** Hide window 7657a5ec gives A Hard-Leaved Pocket Orchid 21.56% and B Toad Lily 13.58%. The experiment does not have to improve the prediction. Its edited-input reference truth is unknown.

**If asked to try a new window:** Draw it and explain the draft preview. Run explicitly submits the stated pixels to the two existing students. If it is already saved, Load reuses the exact receipt. Do not call a loaded response fresh.

## 3. 1:40-2:25 - Compare like with like

[SCREENSHOT:common-class | Follow one class compares the same class on one scale. The divider shows exact aligned pixels, not an explanation heatmap.]

**Do:** Keep Passion Flower selected in Follow one class. Compare A and B on the same 0-100% scale. Move the before/after divider for the aligned Hide input. If a crop has different dimensions, use its separate frame rather than forcing alignment.

**Say:** A larger top score is not automatically a better answer, especially when the labels differ. Here we follow the same class for both students. Hiding the window lowers the Passion Flower score. The divider shows exactly what changed in the input. It does not claim to explain the model's reasoning.

**Point:** For this saved Hide input, Passion Flower is 21.16% for A and 12.36% for B, versus 44.73% and 46.07% on the whole-image control. This is input sensitivity, not a new accuracy measurement.

## 4. 2:25-3:30 - Pull apart the actual input

[SCREENSHOT:captures | Pull apart shows actual captured inputs and their geometry. A selected crop is not a per-crop prediction.]

**Do:** Select Pull apart this answer. Choose the overview and one detail capture. Point to the linked source rectangle and the captured pixels. The displayed capture is shared by A and B; keep the same request selected.

**Say:** The recognizer does not read just one resized picture. It reads an overview and nine overlapping details through one shared encoder. These are the inputs captured for this completed response. Selecting a tile shows its pixels and location; it does not run another model or reveal a separate tile diagnosis.

**Point:** This is the deployed ten-view procedure explained in slides 4-9. Fixed crop positions are not automatic flower-part detection. Do not call the geometry an attention map.

## 5. 3:30-4:20 - Test the branch calculation

[SCREENSHOT:branches | The recorded model uses 50/50 overview and detail probabilities. Other balances are visibly labelled what-if arithmetic.]

**Do:** Move the branch-balance control toward overview, then detail. Observe the recalculated answer. Restore 50/50 before leaving. Compare each recalculated score with the recorded deployed result.

**Say:** The deployed student combines its overview and pooled-detail probabilities equally. This control recombines the stored branch scores, so we can see how the two streams contribute. It is arithmetic, not training or another inference. I will reset it to the actual fifty-fifty method before continuing.

**Point:** Do not promise a label change. If the label stays the same, explain that the mixture changed the scores without changing the largest one. The actual model receipt stays unchanged.

## 6. 4:20-5:00 - Keep the trail; return to the claim

[SCREENSHOT:study | Whole study separates the complete official-test evidence from the selected image experiment.]

**Do:** Return to Response Reel, show that the whole, kept and hidden outcomes remain, then open Whole study. Return to slides 31 and 32 for the limit and conclusion.

**Say:** We keep the whole trail, including unchanged or worse answers. These image experiments help us inspect behavior, but they cannot estimate general accuracy. The average improvement comes from all 6,149 official-test photographs across three fitted seeds. View-matched teaching helped that compact design, while the more specific pairing explanation remains unresolved.

**Point:** B-A is +4.40 percentage points of mean macro recall. It is not the live score difference and not a Tomato result. Both corrected and regressed test outcomes remain available.

## Optional extensions - choose a question, not a button tour

| Audience question | Tool to use | What to demonstrate |
| --- | --- | --- |
| How little of the flower is enough? | Pixel Reveal | Paint a visible subset, preview the submitted pixels, then explicitly Run or Load an exact saved trial |
| Does the position matter? | Region Scanner | Compare fixed covered regions; retain every position and failed/missing status |
| Does a closer view help? | Zoom Ladder | Hold the centre fixed and compare nested windows, without promising improvement |
| Does arrangement matter? | Tile Lab | Swap tiles and compare with the intact-grid control, not with unrelated original JPEG bytes |
| Is the answer stable to image quality? | Stress test | Change one declared blur/colour/framing condition; keep both model answers |
| Is this just one selected picture? | Change photo | Open a labelled reference or local photo; state whether it is training data or has unknown reference truth |

Allow 1-2 minutes per chosen extension. You do not need to use every tool in the five-minute core. An ambitious demo is a meaningful investigation, not a long sequence of required clicks.

## Recovery and honest words

**If a control says Load saved result:** It already has the exact result. Click once and inspect the recorded input. No inference occurs.

**If a control says Run:** It submits a new declared input to A17 and B17. Wait for queued/running/completed or failed. A previous result is not the answer to the current draft.

**If the request is pending:** Recover that existing request. Do not reset the session or resubmit automatically. A terminal external request should release only the local navigation lock, not become a Flowers result.

**If a request failed:** Keep the failure visible and use a labelled completed record. Say that the new request did not complete. Never announce measured answers for a failed row.

**If the photo is background or unfamiliar:** Neither student has an unknown class. A high score is not diagnostic certainty. New rejection or robustness claims require separate research, not a threshold invented during the presentation.

**Remember:** Saved is real previously measured output. Live is a new explicit execution. Draft is neither. Say which one is on screen.
