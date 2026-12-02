# Presentation-matched demo implementation plan

> For agentic workers: use executing-plans and test-driven-development. Reuse the
> registered persistent owners; no replacement subagent. User approved the
> existing presentation-alignment design on30October2026.

Goal: one ready-to-operate saved-evidence demo aligned to slide41, preserving all
existing tools, the running55374 preview and the finished PowerPoint.

Architecture: additive presentation module imports the current app engine and
uses bounded saved UI actions. Existing14 source files remain untouched. One
small staged source overlay changes only the entry/imports and adds the new
module/CSS. Canonical photos/evidence/Contact build are read in place. One
fresh read-only server receives the sealed composition; no native owner starts.

Tech stack: existing vanilla ES modules/CSS, Node tests, Python serving helper,
Ego actual-browser QA. No new dependencies, image generation or training.

## Task1: source-only preservation and staging (existing A)

Create tools/stage_presentation_workbench.py and
tests/leaflab/test_presentation_workbench.py. Inputs: apps/presenter,
existing composition-v3.json and a fresh private destination. Output: bounded
source overlay and composition manifest for serve_unified_workbench.make_preview_server.

- [x] Write/run a failing fixture test for presentation-only entry/imports and
  unchanged original source/assets. Test fresh destination, no symlinks, bounded
  bytes, no model/asset copy, no overwrite and unchanged Contact/presenter pins.
- [x] Implement explicit named function stage_presentation_workbench(source_root,
  composition_path, output_root), reading only declared source and three new
  presentation files, creating a new source directory/manifest once.
- [x] Run the focused Python test; report exact invocation and output contract.
  Do not run staging/serve against real data; Main does it once after integration.

## Task2: six-stop saved presenter overlay (existing B)

Create apps/presenter/presentation-trail.mjs (pure route/content),
presentation-mode.mjs (bounded DOM bridge), presentation.css and new focused
Node tests. No edits to existing app.js/index.html/style/session files.

- [x] RED tests for exact six stops, timings/cues, A/B identities, regression,
  scoped full-study result and no native commands. Require all existing cases
  and raw vectors to remain owned by the original engine.
- [x] Implement the overlay as progressive enhancement with explicit existing
  data-action UI steps. Wait for observable state, never fixed sleep. Stop on a
  missing/disabled saved action, display recovery and preserve the prior result.
- [x] Implement warm editorial styling, compact rail, one primary next action,
  optional cues, Explore/full-workbench return, keyboard and reduced motion.
  Each step must still let the presenter operate the underlying image controls.
- [x] GREEN focused tests and original presenter suite. Report limitations and
  exact additive files. Do not create a preview, touch the old14 files or PPT.

## Task3: Main integration and real browser

- [x] Confirm old14/PPT hashes and storage admission; run focused integration
  checks. Stage a fresh source-only candidate without overwriting an old one.
- [x] Test actual six-stop route in owned Ego space31, preserving old user pages.
  Click each crop; reveal correction; drag all three branches; show regression;
  open full study and return. Exercise Explore tools, keyboard, reduced motion,
  export and explicit failed/missing state. Capture no-native-request evidence.
- [x] Inspect1440×900 and1280×800, hover/focus, all key photos/results and theme
  against final slide anchors. Fix actual defects and add bounded regressions.

## Task4: single combined review and delivery

- [x] Existing C reviews stabilized source/tests/security/state boundaries once.
  Main resolves actionable findings and verifies them proportionally.
- [x] Fresh full affected checks, source/PPT preservation and final URL readback.
  Keep only the new clean result page for the user. Update compact status,
  next/contribution/weekly/registry and QA. Deliver actual working demo link.

No automatic commit/push, model run, provider action or new research. Existing
dirty files, old preview, canonical assets and final presentation stay intact.

## Completed checkpoint

[Final verification and URL](../../PRESENTATION_DEMO_QA_20261030.md).
91 presenter / 91 affected Python / six preservation-export checks passed.
Five small source-only candidates were sealed separately while actual browser
findings were corrected; no source candidate was overwritten and no canonical
asset tree was copied. Only v5 remains serving. Earlier task-owned listeners
were closed normally; old 55374 is protected. Actual defects and failed test-
driver assertions are recorded rather than omitted. Human rehearsal/projector
acceptance is a follow-up, not an unfinished implementation task.
