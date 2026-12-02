# Connected demo implementation plan

> Execute inline with superpowers:executing-plans in the existing isolated
> worktree. Persistent owners only; no new team or unrelated PPT work.

**Goal:** Make the accepted three-part image demo read as one operated experiment.

**Architecture:** Pure journey policy/rendering module, narrow app hooks and
additive theme CSS. Preserve PresenterSession and NativeClient ownership. A
once-only versioned static overlay uses the running server and unchanged job
budget; it does not replace old UI/assets/results or start another server.

**Tech stack:** Existing vanilla modules, Node tests, Python static manifest
helper and Ego desktop browser. No installs or ML work.

## Constraints

The accompanying connected-demo design governs this continuation. Keep Tomato
default, exact results, unknown truth, serial job ownership, the 16-command
allowance, reduced motion, old tabs/results and the Flowers theme. No training,
teacher/GPU/provider/model/data acquisition, PPT or Git-publication action.

## 1. Journey and measured-state presentation

- [x] Add failing generated tests in `apps/presenter/tests/journey.test.mjs` for
  three stops, locked branches, enabled keyboard traversal and explicit replay
  versus native handoff copy. Verify failure before implementation.
- [x] Add `apps/presenter/journey.mjs` exporting `renderJourneyTabs(options)`,
  `renderJourneyHandoff(options)` and `nextJourneyStep(current, key, available)`.
  Inputs are task, branchOpen, canPullApart, completed and replay; returns are
  HTML or an enabled stop key, never a request or scientific result.
- [x] Wire the module into `app.js` and `index.html`, and add `journey.css` using
  existing tokens. Extend the generated controller test for handoff/preservation.
- [x] Add a failing loading-state regression to `ten-view.test.mjs`; expose a
  loading context in `app.js` and render a truthful non-scored state in
  `ten-view.mjs`. Animate only newly inserted board/card content via CSS.
- [x] Run the affected Node suite and inspect source changes for result/mode
  binding, cancelled gestures, focus and reduced-motion behavior.

## 2. Existing-server release and actual browser acceptance

- [x] Add generated tests and a narrow `tools/stage_presenter_journey.py` helper:
  prepare new UI member bytes, refuse existing release paths, preserve every
  original manifest row, write new files before atomically extending the
  manifest, read back only new members. Never touch model, job or retained data.
- [x] Run affected Python/static tests and storage admission. Publish one
  versioned entry on the current server; retain its exact original manifest as
  small rollback evidence. Verify new paths/bytes/MIME and same process/budget.
- [x] Open one new Ego workspace. Operate the complete saved flow and branch
  controls, correction/regression, study return, missing/loading receipt,
  keyboard and reduced motion; inspect both desktop sizes and network evidence.
- [x] Obtain one combined review from existing C, fix actionable findings with
  focused tests, then record final evidence, attribution, limits and handoff.
  Keep the final useful demo page and all earlier user work untouched.

Final:57Node/72affectedPython, actual saved browser flow and both desktop sizes.
C accepted C0/I0/M2; Main closed both Minor notes with targeted browser proof.
Final entry `/presenter/connected-v4.html`; original server/results and PPT unchanged.
