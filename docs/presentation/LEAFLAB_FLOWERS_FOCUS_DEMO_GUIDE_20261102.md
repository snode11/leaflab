# LeafLab Flowers: the five-minute demonstration

2 November 2026. Use with slide 30 of the 32-slide Flowers Focus presentation. The whole talk is planned for about 21-23 minutes, including this operation. This guide is for the presenter, not another set of slides to read aloud.

## Before the audience arrives

Open `http://127.0.0.1:53800/demo` on the presentation laptop. It now opens the full-page Flowers workshop. Keep the current service running; do not restart it or clear saved work. This local address is not a public website for another computer.

Open **Models & status**. Confirm A17 and B17 are available and read the remaining input allowance. A17 uses ordinary global teaching. B17 adds matched-view guidance. Both are real Compact checkpoints, running on the local CPU. DINOv2 is not running here.

Click the photograph name at the upper right to choose a source. **Browse 204 photos** opens the existing training-reference library; **Your photo** accepts a local file with unknown truth. Choosing a photo does not run either model. For the rehearsed route, start with Passion Flower (`flowers-74`) and keep it through the first five moves.

Keep the browser at a readable desktop scale. Check the projected view before the talk. If more space is needed, use browser full screen rather than shrinking all text. Leave the study tab and the PowerPoint deck ready to switch between.

**Remember:** Identify the models. Show the pixels. Use Run or Load accurately. Explain the change. Return to the complete study.

## The timed route

The introduction on slide 30 is inside the five-minute total. These are budgets, not instructions to wait unnecessarily. If a request takes longer, omit an optional inspection rather than rushing the conclusion.

| Time | Do this | Say this simply |
| --- | --- | --- |
| 0:00-0:45 | Switch from slide 30 to the workshop. Briefly show Models & status, then close it. Point to the chosen flower. | These are the two students from our comparison. Their weights are fixed. Only the photograph changes. |
| 0:45-1:30 | In Image bench, choose Load completed whole photo, or Run if the input is genuinely new. Read both actual returned labels. | They see the same photograph. Here are both answers, not just the one that looks better. |
| 1:30-2:35 | Open Pixel Reveal. Paint a meaningful part of the flower. Show What will be submitted. Press Run painted input once, or Load completed painted input if that exact input already exists. | Now I change the visible pixels. The preview is only a draft until I submit it. We can inspect how both students respond. |
| 2:35-3:30 | Open Inside the answer. Select an actual detail capture, then compare Whole view, Nine details and Final answer. | This is the actual input path: one overview and nine details. Detail scores are pooled; this is not a separate prediction for each tile. |
| 3:30-4:25 | Return to Image experiments, then Response Reel. Scrub the original, a crop or removed region, and the painted trial. Pause on an unchanged or unfavorable answer as well. | The recorded trail keeps the changes together. A score or label can move without proving the new answer is correct. |
| 4:25-5:00 | Open More, then Whole Flowers study. Point to the full-population result and harms. Return to slide 31. | These examples show behavior. The research claim comes from all test photos and all three fitted seeds. |

The full study is a brief closing anchor, not another presentation of every results table. Spend most of the demo operating images and inspecting actual responses.

## What each control does

**Image bench:** drag the rectangle to change framing. **Load completed region** reopens the exact saved crop and removed-window comparison. If the draft is different, the control names an explicit Run. The source photo stays pinned as a comparison.

**Pixel Reveal:** select Keep painted or Hide painted, then drag on the left photograph. The right pane shows the exact draft that will be submitted. The brush is a manual selection, not segmentation or model attention. A grey-filled edit can be unfamiliar to the model. Do not call the painted region a verified flower-part label.

**Compare changes:** put the original and a completed changed input beside each other. Click a recorded version to inspect it. Click a class name to follow that same class across the two students. Different top-class scores need not refer to the same class.

**Inside the answer:** select a captured tile to see its location in the submitted input. Whole view, Nine details and Final answer select stored branch outputs. Selecting a detail switches to the pooled-detail output and names it explicitly; it does not create a score for that tile alone.

**Response Reel:** play, pause or scrub completed trials. It runs no model. Its horizontal order is recorded input order, not training progress or time. The graph follows one selected class on the same 0-100% scale.

**More:** opens the complete study and supporting records. Image experiments returns to the chosen source. The older leaf-recognition task remains available here but is outside this Flowers-only talk.

**If you have extra time:** demonstrate Keep / Remove, Region Scanner, Zoom Ladder or Tile Lab on the same source. State the number of inputs before running a batch. Do not try all seven tools in the standard five minutes; one purposeful transformation plus inspection is easier to follow.

## A real rehearsal example, not a promised outcome

The browser check on 2 November used the original Passion Flower photograph and one fresh Keep painted input. The whole-photo reference matched B's top label but not A's. After the manually painted edit, both students preferred hard-leaved pocket orchid. The edit did not become a demonstrated improvement.

| Recorded input | A17 top class and raw score | B17 top class and raw score |
| --- | --- | --- |
| Whole-image PNG | hard-leaved pocket orchid: 49.31% | passion flower: 46.07% |
| Keep painted, 14.70% visible source pixels | hard-leaved pocket orchid: 45.80% | hard-leaved pocket orchid: 58.11% |

**Say:** The stronger teaching recipe does not make every edited input safe. Removing evidence can change its answer. That is why we keep the full test and the failures separate from a selected demonstration.

The painted input is request `fcfc0a85965b4d0da09c32fbcc124af9`, submitted-input SHA256 `84acc011c927cd09576bb2fb9ddba33a118b7006da10d0316522405a2d2ec0bf`. It completed two student forwards and zero teacher forwards. The trained checkpoints were unchanged. This is a UI/runtime acceptance test, not a new training experiment or accuracy study.

Your next painting can produce a different answer. Report what actually returns. If you replay this exact input, call it a loaded completed result. Never claim that selecting it reran the model.

## When the screen does something unexpected

| Visible state | What to do and say |
| --- | --- |
| Draft | The pixels changed, but there is no response for this draft yet. Use its explicit Run, or select an exact completed trial. |
| Queued or running | Wait for this request. Do not press another Run. A previous result is not the pending answer. |
| Completed | Check source, input and model names, then discuss the returned labels and scores. |
| Load | This input already completed. Loading is valid for explanation but is not fresh inference. |
| Failure or uncertain request | Use Recover existing request when offered. Do not submit the same work again or reset the server. Use a clearly labelled saved response if necessary. |
| No remaining allowance | Continue with saved trials. Do not reset or extend the allowance during the talk. |
| Unchanged label | Show its score changes and branch behavior. An unchanged label is a valid observation. |
| Unrelated image receives a flower label | Explain the closed 102-class choice. The system has no validated unknown-input rejection rule. |

End with the main research claim, not a dramatic single-image outcome: better view-specific teaching improved the compact recognizer in the declared full test, while failures and the unresolved pairing mechanism remain visible.
