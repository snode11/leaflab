# Experiment Workbench Implementation Plan

> Execute inline with executing-plans, in the already isolated team-demo-publish
> worktree. Reuse the existing combined reviewer once stable. No new owner.

**Goal:** Make the whole demo one coherent image-operated research workbench,
with meaningful before/after comparisons and explicit model/action state.

**Architecture:** Extend existing served reel model/view/CSS and shared native
navigation. Pure pair validation feeds a two-image display; all native execution
continues through the existing parent callback. No new server route/restart.

**Tech Stack:** Existing vanilla JS/CSS/SVG, Node/generated Python tests, Ego.

## Global constraints

Flowers theme, Tomato default, all tools/results, PPT and old tabs preserved.
No native request, training/GPU/cap extension, weights or extra bulk copies.
Current64 IDs/0 remaining/cap64 unchanged;8MB screenshot/proof admission passed.
No staging/push of the pre-existing dirty worktree is part of this task.

### Task1 — Validated before/after model and display memory

Files: workshop-reel-model.mjs; new workshop-workbench.test.mjs.

- [x] Write RED tests for `comparisonPair(row,reference,classId)` returning
  `{compatible,reason,A,B}`, each arm with reference/selected winner, top score,
  tracked score, deltaPP and labelChanged. Refuse cross-source/hash/checkpoint,
  invalid vectors and incomplete rows without replacing values.
- [x] Implement using existing strict completed-record validation, not native
  loads. Default control selection remains unchanged for tile inputs.
- [x] Extend exact-source comparison session with optional `referenceId` and
  `layout:'paired'|'overlay'`, accepting older snapshots without those fields.
  Restore only an existing compatible reference; test RED then GREEN.

### Task2 — Image workbench and shared navigation

Files: workshop-reel.mjs/CSS, demo.mjs/CSS, demo-lab-bridge.mjs; source/generated
controller tests alongside Task1.

- [x] RED tests for two actual input panes, reference controls/drop targets,
  visible before/after cards, chronological selection and no new transport.
- [x] Add paired-image rendering with stale image-load guards. Selecting or
  dropping a receipt updates actual image/cards immediately; pin/reset/layout
  give visible feedback. Drawing retains the existing original/cost/Run owner.
- [x] Show reference winner/score and same-class delta in each student card;
  distinguish arbitrary pinned reference from matched study control. Branch
  and all-class views retain their existing scientific meaning.
- [x] Simplify primary Flowers views to Image experiments / Compare changes /
  Inside the answer. Preserve all secondary scenes in More. Add read-only shared
  Models & execution panel from sanitized context; no model files/private paths.
- [x] Keep all previous tool links and normal top-level sections. Reuse existing
  fonts/tokens; linked hover/drop and bounded reveals, no invented progress.

### Task3 — Browser, review and handoff

- [x] Run `node --test apps/decision-playground/*.test.mjs
  apps/presenter/tests/*.test.mjs`; run the existing five generated Python suites.
- [x] Create one new Ego task. Verify actual paired/overlay/pin/reset/drop,
  same-class arithmetic, draft/source/task return, model panel, previous tools,
  two desktop sizes and reduced motion. No native test or allowance reset.
- [x] Existing bounded combined review; reproduce/fix findings with regression
  tests. Verify all64 first-observed native IDs/remaining/cap unchanged.
- [x] Inspect final screenshots, clean task intermediates, update compact
  status/next/contribution/weekly/registry/rubric handoff. Leave useful updated
  review tab for the user, finish only that owned browser task exactly once.

Execution additions within the same UI scope: selected-receipt native anatomy
with actual ten captures; current-input Reel priority; contextual drag dock;
progressive photo chooser; intrinsic-size containment; CSP-compatible not-ready
state with inert controls and manual reload. Fresh401 Node/162 Python checks
pass. See `docs/WORKSHOP_EXPERIMENT_WORKBENCH_20261101.md` for actual browser
evidence, review closure and limits. No new native execution was tested.
Owned browser task8 finished once with onlyp1 retained. Three final screenshots
were inspected; one redundant draft preview moved to Trash, recoverable. Native
IDs and allowance matched the prior baseline at final readback20:10:06UTC.
