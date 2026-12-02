# Demo Theme Refinement Implementation Plan

> **For agentic workers:** Execute inline with superpowers:executing-plans. Reuse
> the existing bounded reviewer; do not create substitute team agents.

**Goal:** Give the current native demo one polished Flowers instrument theme.

**Architecture:** Add native-scoped theme rules at the end of the existing
`demo.css`, preserving its earlier layout/ownership rules and runtime assets.
No new server route, module, dependency, model request or service restart.

**Tech Stack:** Existing HTML/CSS/ES modules, Node tests and Ego browser task11.

## Global constraints

Keep Tomato first, existing results and all seven tools. Preserve the PPT and
user-owned tabs. No training, GPU, model download, automatic request, allowance
change, changed scientific values, nested application frame or main-tool modal.
Use the already-isolated `codex/team-demo-2026-10-26` worktree without cleaning
unrelated changes. No Git commit/push in this pass.

## Task1: Theme contract and scoped implementation

Files: `apps/decision-playground/demo-theme.test.mjs`,
`apps/decision-playground/demo.css`.

- [x] Add theme tests for the shared token set, contrast, scoped readable controls,
  original/image/note ordering, result typography and reduced-motion treatment.
- [x] Run `node --test apps/decision-playground/demo-theme.test.mjs`. Confirm the
  new theme contract fails before implementation, rather than a syntax error.
- [x] Append the marked native-only theme block. Reference token colors through
  `var(--lab-*)`, not changes to scientific values or image content. Keep primary
  crop, tile and canvas geometry free of transforms, filters and opaque fills.
- [x] Run the new test and the existing affected Node suite; confirm all pass.

## Task2: Browser, preservation and handoff

Files: private bounded screenshots/proof under
`/Users/virayatta/Library/Application Support/LeafLab-Theme-20261101`, compact
`docs/DEMO_THEME_REFINEMENT_20261101.md` and existing status/contribution records.

- [x] Record the initial lightweight native journal IDs/allowance and shared
  browser-storage keys without printing user values. Existing user pages stay
  untouched. Task11's initial same-origin localStorage was empty.
- [x] Check both desktop sizes, all seven tools, saved comparison/anatomy,
  hover/keyboard/reduced-motion states and Tomato/Flowers return. Use existing
  completed receipts only. Actual new inference is not part of theme QA.
- [x] Inspect saved screenshots. Fix observed sizing or contrast defects and
  repeat only affected checks.
- [x] Have the existing reviewer examine the final theme delta and bounded
  browser proof once; address material findings without scope expansion.
- [x] Compare final journal IDs/allowance and unchanged source/PPT boundaries.
  Keep at most a few useful before/after screenshots, remove task-created early
  redundant captures, finish task11 once, and report the actual result and limits.

## Self-review

The spec's requirements each map to a test/browser check above. Design changes
are a shared theme family, not separate application rewrites. No placeholder,
new scientific claim or hidden dependency is introduced.
