# Scan and Zoom Experiments Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Existing registered owners only; no fresh-agent workflow.

**Goal:** Add two genuinely operable automated input investigations to the current Flowers workshop.

**Architecture:** Deterministic pure protocol helpers generate existing crop/cover requests. A separate instrument view renders actual receipts; Main feeds its plans through the existing serial controller and stores/restores bounded protocol history. No scientific backend changes.

**Tech Stack:** Native ES modules, HTML dialog, CSS/SVG, Node tests, existing Python CPU service and Ego browser.

## Global Constraints

- Keep every previous tool, Flowers theme, PPT and user-owned tabs unchanged.
- No new training, downloads, provider action, automatic retry or cap extension.
- Existing cumulative 64-pair cap; initial actual state 33 completed / 31 remaining.
- Main alone owns actual CPU/browser/service work; owners edit assigned files only.
- State explicit source identities, unknown crop truth and uncalibrated scores.
- Reference specification: `../specs/2026-10-31-scan-and-zoom-experiments.md`.

## Shared contracts

```js
createProtocol(kind, source, options = {})
// kind 'scan'|'zoom'; source {id,image:{sha256,width,height}}
// options {protectedBounds:null|[x1,y1,x2,y2],focus:[0..1,0..1]}
// => {schema,kind,case_id,source_sha256,width,height,options,
//     steps:[{id,label,bounds,area_fraction,skipped,request}],requests:[]}
// requests = original, control, valid cover/crop requests, deduplicated.
// Empty valid scan => requests:[]. Zoom full-frame step uses control.
protocolView(protocol, rows)
// rows = full actual receipt array; => {steps:[...step,{row_id,status,A,B}],
//   tracked:{A,B}, completed,total,failed,domain,firstChanges:{A,B}}
// A/B values null absent; otherwise {class_id,score,tracked_class_id,
//    tracked_score,baseline_score,delta_pp,label_changed}
restoreProtocol(value, sources)
// returns canonical reconstructed protocol or null; rejects changed hash/plan.
```

UI module exports:

```js
mountExperimentLab({root,onConfigure,onRun,onStop,onRecover,onInspect,onSelect,onClose})
// root is empty <dialog id="experiment-lab">. Main controls all state/actions.
// onConfigure(kind, options); onRun(); onStop(); onRecover();
// onInspect(row_id); onSelect(step_id); onClose();
// returns {render(snapshot),open(),close()}
// snapshot={protocol,view,source,names,busy,pending,remaining,needed,
// ready,reduced,selectedStep,message,error}
// No fetch, model calls or storage in UI module.
```

### Task 1 — Deterministic protocols and measured outputs (existing CV)

Files: create `apps/decision-playground/workshop-protocols.mjs` and
`workshop-protocols.test.mjs`. No other production ownership.

- [x] Add failing tests: 3×3 integer coverage, zero-overlap protection, zero-valid
  no controls, small/portrait/non-divisible images, zoom clipping/dedup, actual
  area, rejected invalid kinds/points/bounds, matching source hashes, failed vs
  absent vs skipped, per-arm tracked class, signed pp and all-attempt presence.
- [x] Run `node --test apps/decision-playground/workshop-protocols.test.mjs`;
  observe expected missing-feature failure before implementing.
- [x] Implement the exact shared API. Baseline delta calculation is
  `100 * (selected.probabilities[base.class_id] - base.probabilities[base.class_id])`.
  Never use changed winning score as the tracked-class delta.
- [x] Run focused tests to green; self-review geometry, identity and wording;
  return compact changed-files/test/limits handoff, no native/browser/Git.

### Task 2 — Large linked instruments (existing Presentation)

Files: create `workshop-experiment-view.mjs`, `workshop-experiments.css`,
`workshop-experiment-view.test.mjs`. No workshop controller/HTML edits.

- [x] Add failing render tests for empty/running/partial/completed/error data,
  explicit names/scales, unavailable cells, no invented result, keyboard/focus
  semantics and reduced-motion/replay distinctions.
- [x] Implement pure exported `experimentMarkup(snapshot)` for testability and
  `mountExperimentLab` per contract. Scan: source + linked A/B tile maps + actual
  selected input. Zoom: focal control + nested boundaries + scrub strip + tracks.
- [x] Use existing serif/forest/ivory/lilac/terracotta variables, visible 18px+
  controls and large numbers. Hover 120ms, selection 180ms, reveal 280ms;
  all values fixed, no fake result counting. Honour reduced motion.
- [x] Ensure a clear Run, Stop-after-pair, Recover, Close and complete-count;
  play existing completed conditions without fetching or running models.
- [x] Run focused Node tests and syntax; return self-review and handoff.

### Task 3 — Owner-preserving integration (Main)

Files: modify `workshop.mjs`, `workshop-model.mjs`, `workshop.html`,
`tools/serve_counterexample_workshop.py`; create pure `workshop-execution.mjs`
and its test if needed to isolate serial behavior.

- [x] Add failing tests for additive static routes, protocol history snapshot,
  exact plan reuse, source mismatch, no submission after Stop, parity failure,
  recover-only pending ownership and no automatic restart after reload.
- [x] Add launcher, dialog, stylesheet/imports. Preserve existing actions.
- [x] Extract serial runner without changing its current authority rules:
  exact cached key; new random command ID persisted before POST; bounded poll;
  control parity before transformations; stop after accepted pair; uncertain
  ID retained. Extend it to receive a frozen protocol.requests array and an
  on-progress callback used only to render actual records.
- [x] Add protocol history to session/export (bounded 24 plans); reconstruct on
  restore, match source hash and select original source before opening old plan.
- [x] Run focused and affected suites once after integration. No automatic commit
  of the dirty worktree; no publication requested in this turn.

### Task 4 — Actual operation and handoff (Main, one C review)

- [x] Fresh quiescence/PID check before one closed-resume deployment of static
  routes; preserve full journal and all user receipts, no allowance changes.
- [x] In owned browser space 40 only, execute declared nine-cover scan and four
  nested crops on one source with already completed controls (≤13 new pairs).
  Test all cells and scrub steps by exact request/source/input binding.
- [x] Exercise stop/partial/recovery, replay and selection with no new models,
  protection-empty refusal, source switching, reload/history/export, errors and
  full old flow. Inspect rendered screenshots, keyboard and reduced motion.
- [x] Send one bounded combined stabilized review to existing C; fix findings
  with scoped regressions, not repeated broad reviews.
- [x] Strictly verify exported new protocols against all actual receipts and
  existing history; keep compact proof, remove only redundant test export.
- [x] Update checkpoint/status/next/contribution/weekly/registry; finish browser
  once with the finished instrument kept. Report actual capabilities/limits,
  no training, and tests without claiming human acceptance.

## Self-review

Final source/tests/native/browser/export results are recorded in
`../../WORKSHOP_SCAN_ZOOM_20261031.md`. 136 Node / 72 Python pass; 13 native pairs,
prior 33 byte-identical; 46 completed / 18 remaining. Existing C's two findings
closed with regressions and actual browser proof, not a second review.
Owned browser space 40 was finished exactly once with its completed Scanner
kept for the user. No actions followed browser finish. No commit or push.

The two instruments share plans and the existing owner rather than duplicating
native work. All UI operations, science boundaries, cap/storage and previous
features map to tasks above. Interfaces name identical fields in both owners.
Fresh-state 33 supersedes historical24. The user's multiple-demo preference
removes any forced narrative sequence, not the need for clear source/controls.
