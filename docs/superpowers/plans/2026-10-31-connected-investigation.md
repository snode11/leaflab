# Connected investigation implementation plan

> **For agentic workers:** Use executing-plans inline with checkpoints. A bounded
> code reviewer may review after implementation; scientific owners stay frozen.

**Goal:** Connect all image tools around one photo and add actual-response replay.
**Architecture:** Pure Reel/navigation models, separate native-dialog renderer,
existing controllers and sole native owner. No new native protocol or dependency.
**Tech stack:** Vanilla ES modules, SVG/CSS, native dialog, Node tests, Python
generated regressions and the existing authenticated loopback service.

## Constraints

Follow the paired design. Preserve theme/Tomato/PPT/user tabs and every receipt.
Zero new inference/teacher/training/GPU/download/automatic retry/cap change.
No commit/push of the user's large dirty worktree. Use the existing isolation.

## 1. Pure source-bound replay and navigation

Create `workshop-reel-model.mjs`, `workshop-navigation.mjs` and their tests under
`apps/decision-playground`. Expose `reelRows(rows,source)`,
`reelFrame(row,control,trackedClass)`, `reelSeries(rows,control,trackedClass)`,
`reelSnapshot(source,rowId,classId)`, `restoreReel(saved,source,rows)`;
`labNavigation(active,locked)` and bounded `rememberDraft`/`recallDraft` helpers.

- [x] RED generated fixtures: another hash/source excluded, all terminal/pending
  rows retained in supplied order, same named class tracked in both arms,
  failure gap segments, invalid vectors/model mismatch refused, snapshot copies.
- [x] GREEN implement pure validation/segments/snapshot/cache functions; keep
  existing condition identities and native API request contracts unchanged.
- [x] Run `node --test apps/decision-playground/*reel*.test.mjs` and navigation
  tests; expected zero failures after the missing-module RED phase.

## 2. Response Reel interface

Create `workshop-reel.mjs`, `workshop-reel.css` and view tests. Controller signature
`connectReel({state,current,names,remember,show,inspect,restoreTrial})`; expose `open`, `close`,
`refresh`. It has no execute/fetch/submit dependency. Build stable original/input
images, large actual readouts, fixed same-class SVG plot, complete filmstrip,
keyboard scrub, saved Play, class choice and exact input/score inspection.

- [x] RED markup/state tests: one tracked class, shared axis, failures not zero,
  no Run/POST; stable range/image nodes and latest-decode ownership.
- [x] GREEN renderer/controller; separate selected updates from shell render.
- [x] Test replay pause on close, end and manual selection; reduced motion,
  invalid images/results and source mismatch preserve an honest unavailable state.

## 3. Connect existing instruments

Modify `workshop.html`, `workshop.mjs`, `workshop-model.mjs`,
`workshop-paint.mjs`, `workshop-experiments.mjs`,
`workshop-experiment-view.mjs` and server static FILES only.

- [x] RED same six destinations everywhere, busy/pending navigation locked,
  per-source/per-kind draft restore, saved state/export additions backward-safe.
- [x] GREEN common navigation, centralized source-preserving switching, public
  open/close adapters, strict bounded protocol cache and Reel/session metadata.
- [x] Keep old button IDs, free-form entry, state/custody owner and source checks.
  All native submission still passes fresh preflight; navigation never runs it.
- [x] Run all Node checks and114 generated Python checks, syntax/diff review.

## 4. Actual release and handoff

- [x] Read current state/process; preserve all current terminal receipt hashes
  once. Verified quiescent closure then same-journal resume once for static assets.
- [x] In one new owned browser task, operate cross-tool transitions/drafts and
  all Reel interactions, source changes, keyboard/reduced motion,
  native captures/scores, exact return and full Tomato→Flowers→Pull apart route.
- [x] Inspect actual1294×853 and1600×1000 screenshots. Verify all graph/card
  values against actual records, zero non-GET requests/count change, prior bytes.
- [x] Bounded read-only code review; close important findings with regressions.
  Update compact status/next/contribution/weekly/registry and preserve proofs.
  Leave user tabs/PPT intact. Remove only verified regenerable task duplicates.

## Final checkpoint

Implemented and actual-browser verified.191 Node +114 Python checks pass.
One exact-return code-review finding closed with tests/browser proof. Removed
hidden ledger scrubbing rebuild (3→0 mutations); reviewer confirmed no important
stale-state risk. All58 earlier receipts and input hashes verified unchanged;
35 actual graph frames/70 scores and actual in-memory export checked once.
58 complete/6 left/cap64; zero new native pairs or checkpoint loads for QA.
Actual empty/invalid/missing/source-hash rejection is covered by generated
fixtures; real browser source switching used two existing registered photos.
See [release and honest boundaries](../../WORKSHOP_CONNECTED_INVESTIGATION_20261031.md).
Human rehearsal/projector checks remain. No commit/push or PPT changes.
