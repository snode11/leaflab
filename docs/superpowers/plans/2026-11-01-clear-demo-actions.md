# Clear Demo Actions Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans with existing registered owners. Main alone browser/native. No replacement agents.

**Goal:** Make the needed action, model effect and optional continuation obvious on every main demo tool.

**Architecture:** Existing engines publish a read-only `nextAction` descriptor. The shared navigation renders one normal-flow action bar and delegates its explicit button only to closed existing UI/navigation targets, after a fresh source/stamp/action check.

**Tech Stack:** Existing vanilla JS/CSS, Node tests, deterministic presenter builder and Ego browser. No install/server change.

**Completed2 November2026.** All tasks below are verified in [the final handoff](../../DEMO_NEXT_ACTIONS_20261101.md). Main552frontend tests; C196distinct focused checks; actual all-tool/two-size/keyboard/replay/source/task flow;81used/47left unchanged; PPT/ZIP unchanged; browser15finished once with resultp1kept. No new native inference/training.

## Constraints

Follow `../specs/2026-11-01-clear-demo-actions-design.md`. Same local service,
models/results, cap128, Flowers theme, Tomato default, seven tools. PPT/ZIP
frozen. No training/new inference/restart/transport/Git/provider action.
Storage preflight32MiB passed for bounded source/build/tests/UI screenshots.

## Task1 — native presenter action facts (existing B)

Files: `apps/presenter/presenter-view.mjs`, `app.js`, focused presenter tests,
generated `presentation-mode.mjs` through the existing builder. No CSS ownership.

- [x] RED tests for initial/preparing/unavailable/native original ready, original
  complete/no crop, untested changed draft, completed exact pair, saved replay,
  failed/new photo and pending/busy/recover states. Rendering never calls model.
- [x] Add exported pure `presenterNextAction({session,task,view,...})` if needed;
  expose its result as `nextAction` through `executionContext()`. Shape and IDs
  below are the stable cross-owner interface, not a new authority.
- [x] Use `{phase,title,detail,stamp,action}`. Native IDs: `tomato-whole`,
  `tomato-crop`, `tomato-draw`, `tomato-recover`, `tomato-check`, `tomato-replay`,
  `tomato-native`, `tomato-editor`; complete → `{kind:'tool',id:'duel',label:'Continue to Flowers'}`.
  `control` invokes an existing button; `focus` only focuses editor. Stamp covers
  photo hash/version, draft revision, intents, replay and known request/state.
- [x] GREEN focused tests/syntax, rebuild stable entry, write compact
  `docs/CLEAR_ACTIONS_NATIVE_20261101.md`; freeze. No browser/runtime/real payload.

## Task2 — workshop/tool action facts (existing CV)

Files: `workshop.mjs`, `workshop-paint.mjs`, `workshop-tiles.mjs`,
`workshop-experiments.mjs`, `workshop-reel.mjs`, existing pure model/view files
only if necessary and focused tests. No demo-model/demo.mjs/demo.css, Python,
transport, scientific value or presenter edits.

- [x] RED generated tests for all seven tools/compare: manual edit required,
  ready Run versus zero-cost Load, exact completed versus older input, failed/
  blocked/pending/loading, branch/class/Reel no-model mode and source/draft stamp.
- [x] Add read-only `getNextAction()` on owned controllers; root selects active
  controller and exposes `nextAction` in its existing context. Prefer cached
  derivation in refresh when already computing plans. No new side effects.
- [x] Closed IDs: `bench-whole`, `bench-region`, `bench-editor`, `paint-run`,
  `paint-editor`, `paint-recover`, `tiles-run`, `tiles-editor`, `tiles-recover`,
  `experiment-run`, `experiment-editor`, `experiment-recover`, `compare-run`,
  `compare-editor`, `compare-edit`, `compare-recover`, `capture-strip`,
  `reel-play`, `reel-inspect`, `choose-source`. `tool` IDs existing lab tools;
  `scene` IDs existing `anatomy`/`study`/`lab`/`tomato` only. Complete input →
  optional Compare; selected comparison → optional Inside the answer.
- [x] For `action:{kind:'focus',id:'…editor',label:'Draw/Paint/Arrange …'}` give
  the exact mouse/keyboard instruction. For ready action copy name A17+B17,
  exact missing-input cost or explicit no-model Load. `waiting` has no action.
  Recover is never fresh Run, failed condition never auto retry.
- [x] GREEN/syntax and compact `docs/CLEAR_ACTIONS_WORKSHOP_20261101.md`; freeze.

## Task3 — shared guide and guarded delegation (Main)

Files: `apps/decision-playground/demo-model.mjs`, `demo.mjs`, `demo.css`,
focused `demo-action-guide.test.mjs` plus existing native-navigation tests.

- [x] RED pure tests validate descriptor phase/action allowlists, optional versus
  required labels, waiting/no Run, invalid descriptor fallback and stale exact
  source/tool/stamp/action rejection.
- [x] Render one `<section id="demo-action-guide" role="region" aria-label="Next action">`
  after shared header. Status/title/detail/model effect plus one primary button.
  Replace generic workshop receipt visually only when guide is valid; existing
  local recover controls remain available. Fallback never hides needed recovery.
- [x] Implement a closed target map. On click:

      const fresh = readActionContext();
      if (!sameDisplayedAction(displayed, fresh)) return refreshGuide();
      // resolve only closed control/focus IDs; verify connected/enabled/visible
      // then click() once or focus()/scroll; scene/tool use existing go()

  No native endpoint/fetch/newID/timer retry in guide. Do not steal keyboard focus
  on state updates. Update aria-busy/status; reduced motion removes emphasis.
- [x] GREEN focused checks and one combined frontend/bundle verification.

## Task4 — actual browser and bounded existing review (Main/C)

- [x] New owned browser workspace only; preserve all old spaces/tabs. Read current
  journal/readiness without model loads or full export. No new inference.
- [x] Verify fresh Tomato path/retained completed display/draft/saved/return,
  Flower edit/no-run/zero-cost Load/compare/capture/Reel/source return, all seven
  tools, keyboard and both desktop sizes. Disabled/queued/failure/stale-click
  checks may use generated ports, never create a real failure/job for QA.
- [x] Existing C one stable combined review; close meaningful findings. Keep
  review generated/read-only, Main actual data/browser only.
- [x] PPT/ZIP hashes and native counts unchanged; compact status/next/contribution/
  weekly/registry + final handoff, owners frozen. Finish browser exactly once;
  keep result page for user. No Git/publish action or routine monitor needed.
