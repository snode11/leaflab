# Real controls — workshop handoff, 2 November 2026

Owner: `[Support Supervisor] — Computer Vision and PyTorch`, under Main's
bounded workshop-presentation assignment. Implementation complete for combined
review; browser and human visual acceptance remain with Main.

## Changes

- Flattened the existing shared execution receipt and Duel draft/completion
  status into plain, unboxed text. The original recovery button remains.
- Moved Bench's existing gesture/cost note beside its original controls and
  associated it with the Run button and rectangle editor. No second note or
  instruction panel was added.
- Paint, Tiles, Scan, Zoom and Duel explain A17 + B17/local-CPU work or
  `0 new inputs`/saved reuse beside their existing controls. Pending ownership,
  recorded failures and no-valid-input states retain explicit refusal text.
- Main's subsequent browser observation exposed stale Paint status after a
  keyboard stamp matched a saved result. Status now follows the same exact
  input/result match as the cards; keyboard, undo, mode and pointer edits cannot
  leave the initial instruction or generic new-draft text over a recorded
  response. Only status assignments changed; execution handlers stay intact.
- Main's final browser follow-up found that an empty selection was incorrectly
  described as a blocked recorded attempt. The warning now requires an actual
  request (`request && command.blocked`); empty, cleared and full masks reach
  the existing selection instruction. Busy/pending priority and genuine
  failed/custody warnings are unchanged.
- Kept the existing single Run location in each experiment: Duel's header and
  Scan/Zoom's footer. These were already singular; the change adds readable
  help and regression coverage, not an invented duplicate-button removal.
- Compare and Reel required no presentation change and were left untouched.
  All seven tools, result/source state, partial receipts, Stop and recovery
  handlers remain. The UI-styling skill informed plain help and semantic
  `aria-describedby` associations, without a new theme or framework.

## Evidence and verification

Source requirements: the full
`docs/superpowers/specs/2026-11-02-real-controls-design.md` and
`docs/superpowers/plans/2026-11-02-real-controls.md`, plus Main's integration
direction to keep the existing execution receipt compact and non-card-like.

- Seven new focused presentation tests first failed on the old presentation;
  the fresh focused rerun passes **7/7**.
- The browser follow-up added an eighth regression. It failed with the exact
  stale instruction Main reported, then passed after the status-only fix.
  That Paint-file rerun passed **12/12**; the new test covers keyboard stamp,
  changed draft, undo, mode return, pointer completion and pending recovery,
  with zero execute calls. This is generated evidence, not a browser rerun.
- The final no-plan correction added five generated cases: fresh empty,
  cleared and full selections reproduced the false attempt warning (**3 RED**);
  genuine failed/custody-failed controls passed before and after. All five now
  pass, including pending-recovery priority and zero execute calls. Fixtures
  use a fresh `flowers-4` identity beside unrelated completed `flowers-74`
  metadata; no photograph is read. Final Paint-file suite: **17/17**.
- Final fresh affected suite passes **146/146**, zero failures: workshop execution,
  experiment view/controller, paint, tiles, comparison, Reel and clarity tests.
- `node --check` passes for all four changed production modules and four
  changed test modules. Exact owned-file whitespace/conflict-marker scan found
  none. Paint module/test syntax and formatting were rechecked after the
  final follow-up. No Git operation was used for this verification.
- Generated fixtures and minimal DOM ports only. Paint/Tiles refresh tests
  check fresh cost, saved Load, pending recovery and **zero execute calls**.
  Experiment tests retain partial receipts and exactly one original Run.
- Main's 24 MiB storage admission is supplied handoff provenance, not an
  independently rerun storage claim. No bulk asset or package write occurred.

Reproduce the affected suite with:

```sh
node --test --test-reporter=spec \
  apps/decision-playground/workshop-execution.test.mjs \
  apps/decision-playground/workshop-experiment-view.test.mjs \
  apps/decision-playground/workshop-paint.test.mjs \
  apps/decision-playground/workshop-tiles.test.mjs \
  apps/decision-playground/workshop-experiments.test.mjs \
  apps/decision-playground/workshop-comparison.test.mjs \
  apps/decision-playground/workshop-reel.test.mjs \
  apps/decision-playground/workshop-clarity.test.mjs
```

## Boundaries, assumptions and limitations

Main owns shared `demo.*`, the combined browser checks and integration; B owns
native Tomato. This patch assumes their original-control highlighting and
source-chooser preservation follow the shared spec. Desktop wrapping and final
hierarchy at 1280/1440 still require Main's browser inspection; source/test
checks do not establish human usability acceptance. C's combined review remains
separate.

No execution callback, admission, transport, session, server, model, protocol,
scientific calculation or result schema was changed. No browser/native/model
run, real image read, network, GPU, installation, spending, PPT or publication
action was performed for the workshop implementation. A restored historical
handoff prompted read-only academic-root Git identity/status checks; those
revealed the stale packet and were not used for implementation or integration.
No Git state was changed.

Rubric effect: proposed Prototype Demo / Demo and Implementation Efforts
readability and control clarity only. No result, grade, acceptance, resource or
research-gate status change.

## Files changed

Production, under `apps/decision-playground/`:
`workshop.html`, `workshop.css`, `workshop.mjs`, `workshop-paint.mjs`,
`workshop-tiles.mjs`, `workshop-experiment-view.mjs`,
`workshop-experiments.css`.

Tests, under the same directory:
`workshop-execution.test.mjs`, `workshop-experiment-view.test.mjs`,
`workshop-paint.test.mjs`, `workshop-tiles.test.mjs`.

Record: this file. Total: 12 owned files, including this handoff. Pre-existing
and concurrent owners' changes are not attributed to this patch.

## Self-review and next handoff

Checked original control selectors, disabled/pending/refusal states, recovery
reachability, partial receipts, exact cached reuse and absence of new action
handlers. The changes explain existing behavior rather than adding authority.

Next: `[Main Supervisor] — FYP-1 Integration` for combined C review and browser
checks against the spec. Workshop owner freezes here pending a concrete scoped
finding; no routine owner wake or direct Initiator contact.
