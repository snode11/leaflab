# Image Lab proportions implementation plan

> Execute inline with the existing isolated worktree and browser task45.

**Goal:** Correct Image Lab sizing without changing results or interaction state.
**Architecture:** One scoped embedded stylesheet, existing tool DOM/controllers.
**Tech stack:** Existing CSS, native canvas/SVG, Node tests, actual Ego browser.
No new dependencies, services, training, inference, GPU, assets or publication.

## Layout regression and implementation

Files: `apps/decision-playground/demo-embedded.css`, new
`apps/decision-playground/demo-layout.test.mjs`, new
`tools/check_workshop_proportions_20261031.mjs`.

- [x] Freeze baseline screenshots/actual viewport and preserve list; inspect
  Image bench, paint, duel, scanner, zoom, tiles and Reel without model calls.
- [x] Add failing browser bounds/Node stylesheet contracts: max1440 dialog,
 32–40 title,16–18 principal controls,44px targets, first-view photos and
 image-ratio preservation. `node --test apps/decision-playground/demo-layout.test.mjs`.
- [x] Apply scoped styles only: common layout tokens/dialog/header rhythm,
  compact lab toolbar, photo-before-actions bench, balanced image/result wells,
  shorter experiment header and normal-flow dock. Keep scrollable evidence.
- [x] Refresh only the owned test frames' stylesheet, not a user page/service.
  Check all tools at four desktop sizes, shorter height and portrait source;
  tune within scope until bounds and visual inspection pass.

## Final checks and handoff

- [x] Check pointer/keyboard geometry, cached result selection, source/draft
  retention, all scores/inspection, motion and Tomato/Flowers return. No POST.
- [x] Run full Node suite, generated Python suites and `git diff --check`.
- [x] Read unchanged60/4 state; save compact layout proof and final screenshots.
  Do not repeat completed custody/export/model work.
- [x] Update operation/status/next/weekly/contribution/registry and preserve
  browser result for user. Leave standalone demos, PPT and user work untouched.

Final: [Operation and verification](../../WORKSHOP_PROPORTIONS_20261031.md).
208 actual layout assertions,322 Node/141 Python checks pass. Two internal
review findings closed. Trial IDs/60 complete/4 left unchanged; no model run.
Human projection/rehearsal remain; no new training or publication needed.
