# Independent image experiments — completed 31 October 2026

[Open the workshop](http://127.0.0.1:53800/workshop). The existing Flowers
theme, 204-image chooser, uploads, free-form tools and `/studio` remain.
The fifty-slide presentation and user-owned browser tabs were not changed.

## What is new

| Instrument | What the presenter operates | What actually changes |
| --- | --- | --- |
| Region Scanner | Run nine covers; select any tile in either model's map | The exact covered input and both recorded responses, on one signed score-change scale |
| Zoom Ladder | Choose a focal point, run five nested samples, scrub or replay | The actual crop, winning categories, and both tracked-class score curves |
| Free-form workbench, retained | Draw/cover/crop, move the region, blur or remove colour | Real responses from the same frozen A17/B17 students |

The experiments are independent. There is no required page-tour sequence and
no need to operate every tool in one uninterrupted demonstration. The measured
experiment selector reopens the completed scan and zoom without inference.
Existing difference lens, class-reference table, ten-input inspector, complete
102-score table and four-trial comparison tray remain available.

## Useful demonstrations, not extra slides

1. **Which region changes the answer?** Open measured experiment 1. Select the
   centre and then an outer tile. Read each model's named baseline class and
   follow its change to the exact grey-covered photograph. Every tile remains
   visible, including unchanged and unfavorable outcomes.
2. **How much context is needed?** Open measured experiment 2. Scrub from the
   whole photograph to the smallest crop and back. The crop and both curves
   follow the same measured step. Play is a replay of these receipts, not a
   simulated live run. Move the focal point only when intending a new plan.
3. **Can we challenge a different photograph?** Close the instrument and use
   Browse 204 photos, Surprise me or Your photo. Selection itself runs nothing.
   Show the request count before explicitly running a new experiment. The
   supplied library consists of training references, not unseen test images.
4. **What pixels reached the model?** Return from a completed step to its trial;
   use Difference lens, then the ten actual captures and all 102 scores. Image
   selection does not manufacture per-tile predictions or explanations.
5. **What did the controlled study establish?** Return to `/studio` for the
   original branch-mixing, class/cohort and full-study tools. Their retained
   study results are distinct from these new single-image sensitivity tests.

These are operator routes, not evidence that a human has rehearsed a particular
duration. Projector readability and presentation timing remain human checks.

## Actual execution and preservation

- Initial fresh state: 33 completed paired trials; 31 remaining of cumulative 64.
- This pass: nine cover pairs and four new crop pairs; the whole-image control
  was reused. **13 new pairs / 26 student forwards / zero teacher forwards.**
- Final verified state: **46 completed / 18 remaining / zero nonterminal**.
  No cap extension, reset, native retry, training, GPU or model download.
- All 33 previous receipt files remained byte-identical. Every accepted trial
  remains in the complete export; no failed/unfavorable result was removed.
- One quiescent closed-resume deployment: old PID 16201/session 87516 closed 0;
  `closure-3.json` proves native closure with 33 commands. Current owner
  PID 26105/session 74449, `resume-4.json`, preserved 33 without native replay.
  The local service waits for explicit requests; this work uses no rented compute.
- Canonical private results:
  `/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030`.
  Models/results are not added to Git. No publication was requested this pass.

## What the measured example says—and does not say

The run used previously reviewed `flowers-74`, not a new benchmark. Its whole
photo has a passion-flower source reference; transformed crop truth is unknown.

- A's control winner was hard-leaved pocket orchid (49.3101% raw class score);
  B's was passion flower (46.0696%). Each map tracks its **own control class**.
- Covering the centre changed A's winner and reduced its tracked score by
  49.1424 percentage points. B retained passion flower and its score rose by
  15.6980 points. Across the nine covers A changed label 5/9, B 0/9.
- Zoom does **not** support “B always holds better”: B first changed at the
  sampled 80%-side crop (64.05% actual area), A at 60%-side (35.98% area). Both
  smallest crops predicted azalea. All five steps remain in the same filmstrip.

These show input sensitivity, not attention, causal explanations, diagnostic
certainty or improved recognition accuracy. Scores are uncalibrated; the
102-class Flowers model must choose a flower class even for unrelated uploads.
The first sampled change is not an exact decision boundary or optimal crop.
Shared symmetric map scales and actual rounded/clipped crop areas are explicit.
Unknown, invalid, failed, skipped and missing measurements are not shown as zero.

## Verification actually performed

- **136/136 Node tests**, including all old playground/extension/workshop tests.
- **72/72 affected Python tests** using generated images and mock engines.
- Real browser operation in owned space 40: nine-cell scan; all 18 linked map
  targets; all five zoom selections; keyboard navigation; focal controls;
  replay; reduced motion; source switching; history restoration; old inspector,
  difference lens, look-alikes, `/studio` Pull apart and Challenge wall.
- Actual Stop after the first scan pair, reload, then resume the eight missing
  pairs: completed work was not submitted again. Protection covering all tiles
  refused Run without a model request.
- Fixed browser-reproduced defects: native range drag being detached during
  render; portrait click coordinates being shifted by SVG letterboxing; stale
  native close events dismissing a reopened instrument. Fresh browser checks
  verify attached controls/ancestors, exact source-edge geometry and stable
  reopening. Scrub/play now stay in the footer at 1600×1000 and 1294×853.
- One bounded existing C review: **REVISE C0/I2/M0** (portrait coordinates and
  stale-cache export). Presentation/Main closed those findings with RED→GREEN
  regressions and actual browser proof; this is not a second reviewer ACCEPT.
- Export fault test withheld one completed receipt from the screen cache only:
  screen 4/5, exported current server snapshot 5/5, exact selected zoom-20 and source
  restored. Reload returned the screen to 5/5. No native request was made.

### Compact retained proofs

`scan-zoom-export-proof.json` verifies all 46 canonical records, full vectors,
checkpoint IDs, CPU identity, input hashes/dimensions, **920 decoded and
RGB-hashed captured images**, PNG-control parity and all signed deltas/areas.
First test export: 92,443,153 B,
SHA256 `9449ee3af2713cc4263f09f88903c3375c19d0a9d6d014d70fb3d503e53f20b3`.

`scan-zoom-final-export-proof.json` verifies the corrected fresh-snapshot export,
all 46 records, exact selection context and independently reconstructed pixels
for all 13 new cover/crop inputs. Final test export: 92,455,596 B,
SHA256 `a0ac9c3b2b0b26de34a02c9164b59f358b45e152a5813b68e52bd1da09f0d04b`.

Both redundant QA exports were removed after verification (184,898,749 B total).
They can be regenerated from the retained canonical records; compact proofs
and browser screenshots remain. No unique result, input, checkpoint or model
was deleted. Verification did not deserialize models.

## Team / final boundary

Existing CV implemented deterministic source-bound protocols and measurements.
Existing Presentation implemented the separate view, large controls, linked
maps/tracks, replay and bounded browser-defect repairs. Main implemented serial
owner integration, history/export, deployed once, ran the actual CPU/browser
checks and verified custody. Existing C supplied the single independent code
review. Requested model was 6.1 Sol Max; no new owners were created.

The browser and test skills required actual operation and fresh verification,
not code-only sign-off. Internal AI review is not human/scientific approval.
Owned browser space 40 was finished once, retaining the completed Scanner for
the user; no protected earlier space was operated. The optional Ego Lite update
was not installed as part of this work.
No new training is needed for these instruments. Better generalization,
unknown-input rejection or a claimed robustness improvement would need a
separately designed evaluation; these tools do not establish those claims.
