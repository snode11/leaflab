# Keep / Remove and Smooth Interaction Implementation Plan

> Use superpowers:executing-plans through the existing registered owners. No
> temporary replacement agents, automatic commit or separate approval loops.

**Goal:** A smooth complementary-pixel, multi-round image experiment in the
existing workshop, with all older tools preserved.

**Architecture:** Add full-canvas `keep` to the bounded native adapter, extend
the pure protocol with `duel`, and render through the existing instrument view
and serial owner. No new model, framework or training.

**Tech Stack:** Native ES modules/HTML/CSS/SVG, Node tests, generated Pillow/
pytest tests, existing loopback CPU service and Ego browser.

## Global constraints / shared interface

Follow `../specs/2026-10-31-evidence-duel-design.md` exactly. Initial fresh50/14,
cap64 unchanged. Main alone actual execution/browser/service; old user tabs
and PPT untouched. Existing scan/zoom plans serialize unchanged. Duel options
`{bounds}`, IDs `duel-keep`/`duel-cover`, requests original/control/keep/cover.
Reuse `createProtocol`, `restoreProtocol`, `protocolView`, `experimentExport`.
View mount adds optional`onRestore(index)`; snapshot adds`duelRounds` and
`activeExperiment`. No source/view code performs native work itself.

### Task 1 — Exact complement and pure protocol (existing CV)

Files: `tools/serve_counterexample_workshop.py`,
`tests/presentation/test_counterexample_workshop.py`,
`apps/decision-playground/workshop-protocols.mjs` and its tests.

- [x] Add RED tests: keep retains every inside pixel, grey every outside pixel,
  exact width/height, orientation, invalid/edge/full-frame bounds. Keep source
  admission and resume use the same closed request/journal, no hidden API mode.
- [x] Add RED protocol tests:
  `createProtocol('duel',source,{bounds:[10,20,70,90]})` has two exact steps;
  dimensions full canvas, area exact, invalid bounds refused, canonical restore
  catches source/hash/plan mutation; scan/zoom old option keys unchanged.
- [x] Implement keep and duel only. Include keep `fill_rgb` metadata. Reuse
  actual-vector baseline arithmetic and known refusal/serialization patterns.
- [x] Run focused Node and generated Python tests GREEN; return changed paths,
  self-review, limits and handoff. No native/browser/Git or other owner's edits.

### Task 2 — Operable arena and smooth view (existing Presentation)

Files: `workshop-experiment-view.mjs`, `workshop-experiments.css` and view tests.

- [x] Add RED tests for clear opposite previews, actual-vs-draft results,
  pending/failed states, complete model names, footer and source-bound rounds.
- [x] Implement duel in the current mount contract. Source rectangle can draw,
  move/resize by keyboard and Tighten. During gestures patch local SVG previews
  per animation frame; no run calls until explicit footer Run. Commit valid
  bounds on gesture completion, clamp portrait/landscape source coordinates.
- [x] Add source-bound round strip via `onRestore(index)`. Reopen selected
  source/plan/measurements, not a new run. Show paired actual winners/deltas.
- [x] Stabilize scan/zoom selection DOM/scroll/focus; bounded preload and short
  receipt reveal only. Never animate reported numeric values or invent progress.
- [x] Run focused tests and syntax GREEN, self-review; return handoff. Main
  performs actual browser checks. No HTML/controller/backend/native/Git edits.

### Task 3 — Shared owner integration (Main)

Files: `workshop-experiments.mjs`, `workshop.mjs`, `workshop.html`,
`workshop.css`, model/session tests as needed.

- [x] RED tests for duel launcher, original source/bounds, exact round restore,
  same serial owner, export history, clear keep input label and old lens support.
- [x] Add fourth launcher/duel label, default source-bound rectangle, snapshots,
  source-bound `duelRounds` and `onRestore` mapping. Retain old history and24
  bound. No automatic experiment execution or new allowance.
- [x] Include keep in same-canvas Difference lens and exact receipt wording.
  All source/hash/baseline/control gates stay active. Export current results.
- [x] Focused integration tests to GREEN; use storage admission320MiB before
  material output, inventory actual50 baseline before one closed resume.

### Task 4 — Proportional final verification (Main / one existing C review)

- [x] Fresh quiescence/native closure, maintenance resume, preserve50/cap64.
- [x] Use owned space41, actual two-round complement tests on flowers74: first
  centre cover reused, one new keep; second tighter rectangle keep+cover. At
  most4 new pairs, no retry or complete replay. Test Stop, then resume missing.
- [x] Operate native pointer/keyboard and slider controls, opposite previews,
  source/history/reload, selected receipt inputs/scores/lens, scan/zoom/replay,
  reduced motion and1600×1000/1294×853. No additional native tests for visual QA.
- [x] One combined review with existing C after stabilization; close findings
  with focused RED→GREEN and browser evidence, no repeated broad review gate.
- [x] One final affected suite and complete export verification: original50
  unchanged, all new exact complementary pixels, every result/round/delta and
  cap preserved. Keep compact proof; remove redundant export after custody.
- [x] Add strict exact-source/hash/window fragment link after RED; fresh-browser
  cached2/2 and invalid-link refusal GREEN, zero model requests/history invention.
- [x] Update handoff/status/next/contribution/weekly/registry, finish browser
  exactly once keeping the result. No PPT/Git/provider mutation.

## Self-review

Every specification requirement maps above; public APIs/IDs/options agree.
Risk is faithful pixels, native ownership, truthful draft/result association,
and gesture continuity—not scientific protocol changes or new fitted models.

## Final checkpoint — supersedes construction below

Complete:159Node/92Python, three new actual CPU pairs/six student forwards/zero
teacher.53 completed/11remaining/cap64/zero unresolved, prior50 unchanged.
Existing C's single REVISE C0/I1/M0 atomic-export finding closed with three
generated regressions and one complete actual export proof, not a second ACCEPT.
A second justified quiescent maintenance deployed that repair; closure-5 proves
native closure at53. CurrentPID48248/session31041/resume-6 preserves53 without
replay. Fresh-page hash-fragment link opens exact measured bounds without native
requests; query URLs are not served by the strict prototype router. Actual
pointer/keyboard/Stop/reload/resume/inspector/replay and1294/1600 layouts checked.
Verified-redundant export/five earlier screenshots removed,107,845,436B freed;
canonical results/proofs/session metadata/two final screenshots remain.
[Final handoff](../../WORKSHOP_KEEP_REMOVE_20261031.md). All owners frozen; no
new training/GPU/PPT/publication or automatic native work. Human rehearsal and
projector acceptance remain.

Historical construction checkpoint: existing CV complete/frozen;58 generated Python and
23 protocol tests pass. Main6 integration tests pass; fresh generated affected
Python89/89. Actual browser drawing caused24 hidden instrument mutations across
eight moves before the connector guard, zero after it. Old26105/resource-tracker
28761 absent;closure-4 native_closed true/50 commands. Current41779/session77212,
resume-5 preserves50/14 with native_replay false and unchanged cap64. Native
Keep/Remove tests have NOT run at this checkpoint. All50 prior receipts pinned
in private duel-baseline.json. Presentation is still implementing the arena.
