# Pixel Reveal — 31 October 2026

[Open Pixel Reveal](http://127.0.0.1:53800/workshop#paint) ·
[Tomato-first presenter route](http://127.0.0.1:53800/presenter/) ·
[Flowers Decision Playground / Pull apart](http://127.0.0.1:53800/studio).

This is an additive image-operated instrument, not another slide sequence or
replacement theme. All older tools, photographs, uploads, saved results and the
PPT remain. The workshop now has an explicit return to the Tomato/Flowers route.

## What is new

**Paint what the model can see.** Draw any shape over the source photograph.
The adjacent preview immediately shows the actual operation:

- **Keep painted:** retain those source pixels and grey everything else.
- **Hide painted:** grey those same pixels and retain everything else.
- Change brush size, erase, undo, clear, use a keyboard brush or hold the original
  for comparison. None of these display/draft actions runs a model.
- **Test painted view** explicitly measures the identical transformed input
  with frozen A17 and B17. Original/PNG controls are reused or checked first.
- Large cards show each actual winning class/score. Their comparison rails track
  each model's own whole-image winning class, not the difference between unrelated
  winners. All 102 scores and ten actual input captures remain reachable.
- Saved painted views restore the exact mask and response, including downstream
  inspection context. Replay performs no new inference. Editing the shape or
  switching modes cannot relabel an old response as a prediction for a new draft.

The source keeps its original dimensions and RGB pixels. A canonical binary
256×256 manual selection is expanded using nearest-neighbour sampling; replaced
pixels are exactly `[128,128,128]`. Mask identity, source identity, selected and
visible pixel counts remain in the immutable receipt and complete export.

## A presenter-operated extension, not a mandatory tour

Keep the original Tomato → Flowers → Pull apart story. Then choose an experiment
that answers the audience's question. For a longer demonstration:

1. Show Tomato's original/crop distinction and its three-category limitation.
2. Switch to Flowers: the architecture stays fixed; the teaching differed during
   the earlier study. Show both a correction and a regression, not only a win.
3. Open Pixel Reveal. Paint a meaningful shape on a photo and point to the changed
   pixels. Explicitly test it, then compare the opposite Keep/Hide input.
4. Select a saved mask and inspect the ten actual inputs or all 102 scores.
   Compare each student's whole-image class before/after rather than calling the
   highest number the best diagnosis.
5. Use the existing Scanner's measured cells or Zoom Ladder's saved filmstrip to
   explore another question. Cached selection/replay adds no native work.
6. Return to the whole-study result and its gains/harms. An interesting altered
   photo does not replace the controlled evaluation.

These are optional operations, not enforced pages or timed filler. A human timed
rehearsal/projector check is still required; no measured presentation duration is
claimed. New source choices can require their own controls and consume the
remaining allowance. The UI shows that cost before an explicit test.

## Actual verification, including unfavorable responses

One nonrectangular hand-painted loop on `flowers-74` selected **59,084 of333,500
pixels (17.72%)**. The opposite input retained **274,416 pixels (82.28%)**.

| Actual input | A17 winner / score | B17 winner / score |
| --- | --- | --- |
| Whole-image PNG control, reused | hard-leaved pocket orchid 49.31% | passion flower 46.07% |
| Keep painted | foxglove 46.32% | hard-leaved pocket orchid 63.09% |
| Hide painted | foxglove 97.10% | foxglove 78.82% |

Both transformed inputs have unknown class truth. In the Keep input, A's
whole-image class fell from49.31% to39.58% (**−9.73 pp**); B's fell from46.07%
to0.60% (**−45.47 pp**). For Hide they fell to0.01% and0.28%, respectively.
These are sensitivity measurements, not gains in accuracy or proof of attention.
No unfavorable outcome was filtered out or replaced by a selected retry.

- **176 Node and114 generated Python checks pass** (290 total). Generated/mock
  tests are distinct from the real native comparisons above.
- Exactly **two new CPU pairs / four student forwards / zero teacher forwards**.
  No training, new checkpoint, model download, GPU, rental or automatic retry.
- Independently reconstructed both complete input RGB arrays from source pixels
  and packed bits. Verified input/RGB/mask hashes, coverage, both checkpoint IDs,
  all 102 scores per arm and40 captured images. All53 earlier receipts remain
  byte-identical.
- Actual browser checks exercised freehand drawing, Keep/Hide, erasing, undo,
  clear, keyboard, brush size, hold-original, portrait margins, stale drafts,
  Escape/focus return, nested input/102-score inspection, history restoration,
  cached replay, reload and reduced motion. Inspection/replay generated zero
  non-GET requests in the monitored check.
- At1294×853 and1600×1000, both image panes, both winning labels/scores and the
  same-control-class deltas fit without horizontal overflow. Small-screen
  evidence controls remain reachable by scrolling. Main labels are at least26px,
  figures38px and principal controls18px. Actual screenshots were inspected.
- The retained six-stop Tomato/Flowers route, Pull apart captures and what-if
  balance operated. Existing Scanner, Zoom, Keep/Remove and Difference Lens
  operated; the full study remains6,149 photographs/102 classes/three fits.
- One internal read-only6.1 Sol Max review identified a readiness guard issue.
  Main added shared preflight after fresh server refresh plus UI/handler gates;
  RED→GREEN tests cover unavailable new work and available cached replay. The
  same reviewer confirmed closure and28 targeted passing tests. Cancellation
  restored pre-stroke masks without execution in its generated harness. This is
  internal AI code review, not independent human or scientific approval.

## Durable state and storage

Current loopback service: **PID78893, session68383**, same port53800 and journal:
`/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030`.
Quiescent maintenance preserved53 commands: `closure-6.json` records native
closure, then `resume-7.json` records no replay. The cap was not reset/extended.
Final checked state: **55 completed / 9 remaining / cap64 / zero unresolved**.

`paint-baseline.json`, `paint-release-proof.json` and `paint-export-proof.json`
retain compact custody. A real UI export was strict-JSON verified against all55
canonical receipts and metadata rows, including the complete mask/draft.
Export size107,997,752B; SHA256
`fa3040435b2bd621bcdc871ca34c73ccedd2f068ac851e15fdcb71301943ceba`.
The regenerable full export is not needed alongside the canonical receipts;
cleanup is recorded separately. Two final screenshot proofs are retained.
`paint-cleanup.json` records six verified regenerable QA copies removed,
**109,765,364 bytes freed**. All unique inputs/results/masks/proofs remain; the
full export and intermediate screenshots can be regenerated from those records.

No large result/model/cache was added to Git; no push/publication was requested.
The server is local interactive CPU inference, not a paid GPU rental. It waits
for explicit tests and does not train in the background. Existing user browser
tabs and unsaved results were not navigated, refreshed or closed.

## Limits and contribution

A manually painted mask is **not** segmentation, attention, lesion detection or
a causal explanation. Grey fill is out of distribution; high closed102-class
scores are not certainty or healthy/unknown rejection. Reviewed/training photos
and user-selected transformations are not an unseen benchmark. Crop truth and
upload labels remain unknown. Training-reference photograph credits remain.

No new training is needed to use this tool. Reliable unknown rejection, disease
diagnosis or better generalization requires a separate validated research study,
not another visual effect. Main designed/implemented/integrated/tested this
addition; the bounded reviewer reviewed code only. Existing scientific owners
remained frozen. Prior external design, scientific, student and photographer
credits remain; no student authorship or human acceptance is inferred.
