# Real controls implementation plan

> Existing persistent owners execute their bounded surfaces; Main integrates
> and verifies. Follow test-driven development and verification-before-completion.

**Goal:** Remove misleading instruction-button affordances while preserving
the image-operated demo and its genuine execution controls.

**Architecture:** The shared navigation reads next-action facts only to style
the original applicable control. It creates no guide section or proxy handler.
Native and workshop owners put short guidance by their existing controls.

**Tech stack:** Existing vanilla modules/CSS, Node test runner, local CPU service,
Ego browser. No dependency or runtime change.

## Global constraints

Follow the sibling real-controls spec; preserve Flower theme, Tomato default,
all results/tools, native authority and PPT. No new inference/training/GPU,
restart, cap change, commit/push, user-tab claim or broad cleanup.

## Tasks

- [x] Main: change installer regression to assert no guide/proxy exists, render
  performs no action, and state refresh marks only the actual available control.
  Run native-navigation tests RED; remove guide DOM, click and focus delegation
  from installation; preserve navigation, post-event refresh and source chooser.
  Replace guide CSS with original-control hierarchy and non-card plain guidance.
- [x] B: native Tomato toolbar/empty response clarity. RED tests for primary
  whole vs crop, truthful model/working state, non-button help and current versus
  previous results. Implement only presenter-view/app tests as needed, regenerate
  existing entry once after stabilization, check deterministic source binding.
- [x] CV: inspect real workshop controls; remove redundant Run presentation,
  keep brief plain instruction beside the real editor/action. Preserve all
  seven tools, original handlers/recovery, cached Load and fresh Run distinction.
  RED focused presentation tests, then implementation and generated-only checks.
- [x] Main: run the combined frontend suite and existing bundle check. Review
  final delta once with C, addressing actionable defects without changing scope.
- [x] Main: use owned browser16/p1. Check Tomato first/draft, Flowers paint and
  cached load, all tool navigation, Compare/Inside and Reel, keyboard and reduced
  motion at 1280/1440. No fresh inference; record actual counts. Save a small
  before/after screenshot set outside Git; retain only final useful evidence.
- [x] Main: update compact status/next/contribution/weekly/registry records with
  truthful remaining human acceptance. Finish browser once, keeping result page.

Commands use the bundled Node binary; final suite:
`node --test apps/decision-playground/*.test.mjs apps/presenter/tests/*.test.mjs`.
Bundle check: `node tools/build_presenter_entry.mjs --check`.

No commit is included: the large pre-existing dirty worktree belongs to the
user, and this request is for a UI correction, not publication.
