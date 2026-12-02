# Flowers whole-demo audit — bounded fixes

2 November 2026. CV/PyTorch owner handoff to Main. **Candidate frozen for
Main's browser recheck; not browser or human acceptance.**

## Scope and ownership

Main delegated the workshop modules and their generated tests: Image bench,
Pixel Reveal, Keep / Remove, Region Scanner, Zoom Ladder, Tile Lab, Response
Reel, Compare changes and Inside the answer. This pass reviewed source binding,
saved-input selection, Run/Load guards, recovery, source-switch persistence and
keyboard paths. The current real-controls record remains
[DEMO_REAL_CONTROLS_20261102.md](DEMO_REAL_CONTROLS_20261102.md).

Main alone operates the browser and native runtime. Main's shared `demo.mjs`,
`demo.css` and aggregate-study navigation correction are outside this delta.
No backend, model, scientific record, presentation, dependency, checkpoint,
allowance limit or native execution rule was changed. No staging or commit.

## Concrete corrections and evidence

| Defect | Bounded correction | Generated verification |
|---|---|---|
| Exact saved Bench/Scan/Zoom plans still required available checkpoint files. | Separate verified-source readiness from model readiness. Zero-new-input Loads are enabled; new inputs, pending requests, gestures, mismatched sources and failed-attempt guards remain. | Original cache-control regressions: three expected RED failures. Fresh focused run after continuation: 58 passed. All four Bench controls and the actual Scan/Zoom renderer are exercised. |
| Reel used the whole-photo PNG baseline for tile arrangements. | Resolve the existing matched control per frame with `measurementControlFor` and `comparisonFrame`: intact grid for tiles, whole PNG otherwise. Update the anchor image/label together. Invalid or missing controls produce no invented delta and a graph gap. Stored scores are unchanged. | Two expected RED failures, then 31 focused tests passed. Mixed frames, missing controls and checkpoint-incompatible controls are covered. The generated 50% tile score compares with its 90% intact grid, not the unrelated 70% whole-photo score. |
| Paint and Tile Lab could automatically display an exact saved response without updating the receipt carried into Compare/Inside. | On departure from the open tool, hand the valid displayed receipt to the existing selection owner. Closing an already hidden tool does not overwrite a later selection. | Four expected RED failures for Paint/Tile × Compare/Inside; then the affected seven-file suite passed 72 tests. Real controllers are connected through generated DOM ports; no native request is supplied. |
| The shared Tomato/Flowers capacity was labelled as paired Flowers tests. | Bench capacity, Compare capacity/cost/exhaustion and experiment footers use **inputs remaining/used**. Per-plan Flowers paired-work descriptions remain distinct. | Five expected RED failures; then 74 affected tests passed. Generated fixture counts stay 86 used / 42 remaining / 128 total. |

The cached-Load correction does not bypass the parent's `planAvailability`,
serial execution or request-custody checks. It does not make new work available
without checkpoints or create an automatic Run.

### Reel navigation finding

Main reported pressing Play at the last tile frame, then entering Compare and
seeing Original bytes. Generated controller integration reproduces the existing
behavior: **Play at the last frame immediately selects the first frame**, before
the next timer tick. Compare correctly carries that new current receipt. This
is not a source-selection regression and was not changed. A separate test starts
Play before the last frame and verifies that the current tile receipt survives
departure. Closing Reel pauses playback.

## Final local verification

- Node **v26.4.0**.
- All **22 `workshop*.test.mjs` files: 289 passed**, zero failures,
  cancellations or skips. Earlier audit baseline: 275 tests in 20 files;
  this delta adds 14 tests across the two new files and existing Reel tests.
- Syntax checks and trailing-whitespace checks: **10 changed source/test files,
  zero failures**.
- Existing coverage remains for seven-tool navigation, exact source/hash
  sessions, keyboard editing, selected-input inspection, Compare branch modes,
  unknown/corrupt receipts, pending recovery and no automatic execution.
- New controller tests use generated metadata, probability vectors and DOM
  ports. Image decoders perform no image I/O; native execution counters remain
  zero. No real data/model/network/API/GPU operation or runtime query was issued.

These are source/generated-test observations, not a new real-device inference,
accuracy, latency or human-usability claim. The complete shared frontend suite
and browser integration remain Main's responsibility.

## Main browser recheck — no new Flowers inference required

1. On an existing tile receipt, open Reel. Check `#reel-anchor-label`,
   `#reel-anchor`, and `#reel-readouts`: intact-grid label/image and delta.
   Scrub to an ordinary saved input: whole-image PNG label/image and delta.
   The right-hand recorded score must stay unchanged.
2. From a saved layout selected by Scatter/Undo without Run, note
   `#tile-history`; enter Compare and Inside. `#md-selected-select` and
   `#md-score-origin` must identify that displayed receipt. Repeat with an
   automatically matched existing painted mask using keyboard/mode/Undo;
   compare against `#paint-history`. Never run a new draft for this check.
3. For the currently supplied `flowers-74` cached Scanner plan, inspect its
   original `[data-action="run"]` Load control. Loading exact completed
   inputs must not add a request or consume allowance. Absence of model files
   is covered by generated tests; do not remove files to demonstrate it.
4. Check `#capacity`, `#md-availability` and `.xlab-execution-state` use input
   units. Main supplied the latest 86/42/128 snapshot; this owner has not
   independently queried runtime state or asserted it is still current.
5. Recheck source changes and return, Escape/focus, Paint keyboard editing,
   Reel scrub/play/pause, actual-input and 102-score dialogs. Main's earlier
   browser observations are useful provenance, not final acceptance of this
   newly frozen candidate.

## Files changed in this audit delta

All source/test paths below are under `apps/decision-playground/`:

- `workshop.mjs`
- `workshop-experiments.mjs`
- `workshop-experiment-view.mjs`
- `workshop-reel-model.mjs`
- `workshop-reel.mjs`
- `workshop-paint.mjs`
- `workshop-tiles.mjs`
- `workshop-reel.test.mjs`
- `workshop-cache-controls.test.mjs` — new
- `workshop-receipt-continuity.test.mjs` — new
- This report: `docs/DEMO_FULL_AUDIT_FLOWERS_20261102.md` — new

The worktree already contains uncommitted/untracked work from multiple earlier
milestones and owners. This list attributes only this bounded delta; it does
not claim ownership of each file's full contents. No style file changed here.

## Rubric, assumptions, limitations and self-review

Affected rubric criteria: Prototype Demo, Demo / Implementation Efforts and
defensible explanation during Q&A. No grade, scientific result, protocol,
training, public release or submission status changes.

Assumptions: the existing receipt owner continues to supply source-bound native
records; the shared shell continues using the workshop's established panel
close/selection hooks. Generated DOM ports cannot establish actual layout,
image decoding, assistive-technology behavior or projector readability.

Self-review: traced source and receipt ownership across the affected controls;
kept raw predictions and controls distinct; verified missing-control refusal,
cached versus fresh eligibility, hidden-owner noninterference, no automatic
execution and unchanged source sessions. Systematic debugging and test-first
skills required observing the bounded failures before each production fix.

Next handoff: **[Main Supervisor] — FYP-1 Integration** for the browser checks,
shared frontend integration and separate PPT alignment. Candidate stays frozen
unless Main supplies a concrete regression. No extra Flowers inference,
runtime restart, historical-study work or package rebuild is queued.
