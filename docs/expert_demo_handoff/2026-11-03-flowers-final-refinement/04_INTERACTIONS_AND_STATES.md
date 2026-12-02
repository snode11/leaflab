# Interaction and state contract

The visible task is always: **edit this photograph and compare the same two students**. Technical guards stay in the implementation; avoid filling the screen with them.

## One execution control

| State | Visible response | Main action | What may happen |
| --- | --- | --- | --- |
| New photograph, no exact response | Photo and named empty model cards | Run whole image · A + B | Explicit declared paired inference only |
| Exact saved whole response exists | Loaded baseline with Saved label | Edit an input | Read only; no hidden automatic Run |
| Draft differs from selected result | Draft preview and last-result thumbnail separated | Run this edit · A + B | Displays actual new paired-input count and reused controls |
| Exact edit already completed | Named saved comparison available | Load saved comparison | Read exact existing record, zero new execution |
| Preparing | Checking input and existing records | Disabled for submission | Do not claim native processing yet |
| Queued / running | Actual accepted job state | No second submission | Preserve current draft and prior completed responses |
| Completed | Exact returned pixels + both answers | Edit again / input breakdown | No forced next step or silent re-execution |
| Failed | Failure attached to this attempted input | View attempt / explicit recovery if valid | No fabricated result or automatic native retry |
| Uncertain connection | Existing request ID kept | Check existing request | Read the same request, not submit a replacement |
| No allowance / unavailable model | Specific reason beside action | Load existing result if available | Do not reset allowance, restart service or switch models silently |

Partial status must reflect the backend's actual record granularity. If A/B results are returned atomically, the interface cannot honestly show invented per-student progress. A completed pair must not combine one old model response with a new response from the other model.

## Canonical workspace state

Keep separate owners for:

1. **Source:** source ID, source hash, oriented dimensions, origin and reference status.
2. **Draft:** tool, exact bounds/mask/order/transform and the source identity it belongs to.
3. **Plan:** admitted inputs and controls, exact model identities, new/reused counts.
4. **Request:** accepted command/job identity and actual status.
5. **Completed comparison:** matching input, control, both checkpoints, vectors and captures.
6. **Presentation selection:** active class, pinned trial, Reel position and expanded breakdown.

The presentation selection is not scientific state. A branch slider, a tile selection or a replay transition must not mutate a stored result. New source selection must not relabel the previous source's output as current.

## Gestures that have a visible consequence

| Gesture | Immediate visual effect | Does it run models? |
| --- | --- | --- |
| Drag crop | Bounds and actual crop preview change together | No |
| Paint / erase | Mask and exact grey-filled preview update | No |
| Swap tiles | The intended two tiles exchange positions; Undo restores | No |
| Click Run | Accepted plan/status appears and eventually the exact returned pair | Yes, only declared missing inputs |
| Hover/focus a trial | Its image, score markers and label are emphasized together | No |
| Click a trial | That complete input becomes selected with its original control | No |
| Scrub a measured sweep | Jumps among measured input positions and corresponding two outputs | No |
| Select a class | Same class's values are tracked across both students and versions | No |
| Open breakdown | Actual captures unfold with source bounds; previous context remains | No |
| Adjust branch balance | Stored branch vectors recombine; what-if label remains | No |

Do not introduce live inference on pointermove, mouseup, hover, source selection or tab navigation. Do not hide a batch execution behind a button that sounds like visual inspection.

## Result semantics

- Every label and score is attached to a named input and model.
- Same-class deltas are percentage-point changes in uncalibrated model scores, not accuracy gains.
- Different top-class scores are not directly comparable as a correctness margin.
- A whole-photo source label does not validate a crop, painted remnant or rearranged image.
- A map of responses to occlusion is not model attention or a causal explanation.
- The three-seed aggregate is not a live model or an ensemble.
- No source, model, metric or recipe is silently selected for favorable performance.

## Preservation and migration

Create a new presentation surface that uses the current service/contracts. Keep the old URLs working. Do not wrap old full pages inside iframes or stack the new app over old navigation. Do not clear local/session storage, delete trials, overwrite user uploads or reset model budgets. Use explicit versioned draft migration and verify rollback.

All tools must use the same source and comparison identities, but an edited draft and a completed response remain distinct. Returning from Research or the breakdown restores both, with keyboard focus. Long class tables and histories can use normal scrolling on their own expanded surface; do not create nested scroll traps in the image editor.
