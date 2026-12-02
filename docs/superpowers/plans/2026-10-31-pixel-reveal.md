# Pixel Reveal Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan
> inline with checkpoints. Existing scientific owners remain frozen.

**Goal:** Add a freely painted, paired image intervention that the presenter can
operate and understand immediately, retaining all existing demonstration tools.

**Architecture:** Pure mask geometry and transform helpers define exact inputs.
A separate browser controller owns drawing and its native dialog. The existing
workshop remains the only command owner, journal, recovery and export service.

**Tech Stack:** Existing vanilla ES modules, Canvas2D, CSS, Python/Pillow, native
dialog, Node test runner and generated-fixture pytest checks. No new dependencies.

## Global constraints

Follow `../specs/2026-10-31-pixel-reveal-design.md`. Retain existing theme, Tomato
entry, all tools, exact checkpoints, source identities and immutable old receipts.
256×256 row-major MSB-first selection; canonical8192-byte base64. New kinds
`paint_keep`/`paint_hide`, `bounds:null`, closed additional `mask` key. Grey128
fill; no source rescaling.16KiB painted command maximum; legacy2048 unchanged.
No training/teacher/GPU/download/cap reset. At most4 new CPU paired tests.

## Task 1 — exact masks and admission

Files: create `tools/workshop_paint.py` and
`tests/presentation/test_workshop_paint.py`; modify
`tools/serve_counterexample_workshop.py` only for closed request/transform/static
module integration.

- [x] RED: generate a patterned96×80 RGB source. Encode a nonrectangular binary
  mask. Assert keep/hide inputs retain original size and are exact pixel
  complements; invalid/empty/full masks fail before admission.
- [x] GREEN: implement `decode_mask(value)`, `paint_input(raw,kind,mask)` and
  `mask_metadata(mask,width,height,kind)`. Keep base64 canonical and coverage
  from the actual expanded source mask.
- [x] RED/GREEN: assert new descriptor keys are closed, distinct masks cannot
  deduplicate, identical masks reuse an existing ID, failures stay counted and
  closed resume preserves old/new receipts without native replay.
- [x] Run generated Python baseline plus new tests with the existing qwen-paired
  virtual environment; mock only the native engine, never pixel transformations.

## Task 2 — pure browser model and execution interface

Files: create `apps/decision-playground/workshop-paint-model.mjs` and its
`.test.mjs`; modify `workshop-model.mjs` condition identity and result scope;
modify `workshop.mjs` for a generic explicit declared paint plan.

- [x] RED/GREEN: test deterministic circular strokes/interpolation, endpoint
  bounds,256² grid, packed-bit ordering, exact odd-dimension coverage, undo,
  closed snapshot restoration and no alias with existing requests.
- [x] Expose `emptyMask()`, `stroke(mask,from,to,radius)`, `encodeMask(mask)`,
  `decodeMask(value)`, `coverage(mask,width,height)` and
  `paintPlan(source,mask,kind)`; all return independent values.
- [x] Reuse `runDeclared` for original/control/paint requests; preserve Stop,
  same-ID recovery, parity gates and permanent attempt accounting.

## Task 3 — image-first interface

Files: create `workshop-paint.mjs`, `workshop-paint.css` and controller tests;
modify `workshop.html`, `workshop.mjs` and server static whitelist.

- [x] RED/GREEN: test source-bound saved-state restore, draft/result identity,
  display-only actions with zero submissions and native input request contracts.
- [x] Build a stable Canvas2D/native-dialog surface, visible brush ring, keep/hide
  switch, size, undo, clear, hold-original, keyboard stamp/move and explicit Run.
- [x] Render large actual A/B classes/scores and each own control comparison;
  preserve all102 scores/ten captures via existing inspection actions.
- [x] Keep the canvas attached during gestures and avoid repainting hidden views.
  Replay exact measured masks without inference; source/mode edits stay drafts.
- [x] Test source errors, pointer cancellation, Escape/focus return, reduced
  motion, old/new request failures and restored state.

## Task 4 — actual release and browser proof

- [x] Run all159 existing Node checks plus additions, affected generated Python
  suites, module syntax and whitespace checks. Read source/diff for regressions.
- [x] Inspect actual journal/readiness; record old terminal receipt hashes once.
  Close only the owned quiescent service and verify native closure. Resume the
  same journal once, no replay or cap extension.
- [x] In the separate owned browser workspace, paint nonrectangular shapes,
  compare both modes, undo/change brush/hold-original/keyboard/reopen/reload.
  Test portrait margins,1294×853 and1600×1000, and reduced motion.
- [x] At most4 new paired CPU tests. Independently reconstruct exact input pixels,
  verify full scores/checkpoint IDs/captures, preserve gains and harms, and prove
  all older receipts remain byte-identical. No repeated native submissions.
- [x] Test old crop/duel/scan/zoom,102 scores and native captures plus the retained
  Tomato→Flowers→Pull apart route. Inspect screenshots, not code tests alone.
- [x] Record current completion/remaining count, bounded findings and handoff.
  Clean only byte-verified regenerable QA duplicates. Leave PPT and user tabs
  untouched; no commit/push unless separately requested.

## Release checkpoint

Implemented and verified. See `docs/WORKSHOP_PIXEL_REVEAL_20261031.md` for actual
versus generated check boundaries.176 Node /114 generated Python tests pass.
Two new real pairs,55 complete/9 remaining; all53 prior receipts unchanged.
One bounded code review's P2 readiness gate fixed and confirmed closed. Actual
browser checks used owned space42 only.109,765,364B of verified regenerable QA
copies removed; canonical results and final screenshots preserved. PPT unchanged.
