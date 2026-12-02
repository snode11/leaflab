# Connected Demo Clarity Implementation Plan

> **For agentic workers:** Use executing-plans task-by-task. Existing persistent
> owners handle independent panels; do not create replacement agents.

**Goal:** Make the demo findable and understandable without hiding weak results.

**Architecture:** Keep the existing read-only three-instrument store and API
contracts. Main changes navigation and progression; A refines Background check;
C refines Flowers. Each owner edits only its assigned panel/tests. Main integrates
and verifies the actual browser; Presentation performs one combined final review.

**Tech Stack:** Existing React/TypeScript/CSS, node:test, Vite, Python read-only API.

## Global constraints

- Existing results only; no training, inference, provider action or new dependency.
- Preserve exact sources, studies, raw values, negatives, all cases and all seeds.
- Existing linked publisher worktree; preserve all prior uncommitted work.
- Reuse canonical dependencies/assets. 64 MiB storage admission passed.
- No commit or push of the mixed prior work as part of this correction.

## Task 1 — Main: obvious navigation and main path

Files: `apps/contact/src/light-table/{state.ts,LightTable.tsx,light-table.css}`,
`apps/contact/src/navigation.ts`, focused navigation/state/shell tests.

- [x] Add failing assertions:
  ```ts
  assert.deepEqual(LAB_TOOLS,['microscope','flowers','surroundings']);
  assert.equal(freshLightTableEntry(''),'#/tomato/light-table?tool=microscope');
  assert.equal(lightTableTool(new URLSearchParams()),'microscope');
  ```
  Keep an explicit surroundings deep link unchanged; retain old observation states.
- [x] Run the focused tests and observe the expected default/order failures.
- [x] Use the exact labels Tomato crops / Flowers teaching / Background check,
  expose Optional on the third, keep `1/2/3` in that order, brand returns Tomato.
  Tomato next goes Flowers; Flowers next opens observations; Background next goes
  Flowers. Explain the two separate research scopes in the header/next-step copy.
- [x] Add a visible one-click public diagnostic detour. Keep existing Explore paths.
- [x] Verify focused tests green; revise microscope copy/both-case summary with a
  regression test and unchanged recorded/hypothetical arithmetic.

## Task 2 — A: honest background comparison

Owned files: `Surroundings.tsx`, `surroundings-data.ts`, `surroundings.css`,
`tests/surroundings.test.tsx`. No backend changes needed.

- [x] Add and run failing tests for default `{caseId:'01',variant:'dark'}`, a single
  reference-only Original state, and a complete 12 × 2 delta overview.
- [x] Implement the new default, reference-only wording, and complete-set delta
  overview derived from original winner's score in each condition. Fixed source
  order/shared scale, exact tooltip/deltas, label flips and score meaning disclosed.
- [x] Test zero, increases, drops, original-only, all24 deltas, and notebook/source
  binding. No saturation or rounded-value edits and no selected-case promotion.
- [x] Return focused test results and a short handoff to Main; no build/browser.

## Task 3 — C: explain Flowers before drill-down

Owned files: `FlowersMap.tsx`, `flowers-data.ts`, `flowers-map.css`,
`tests/light-table-flowers.test.tsx`. No scientific or API changes.

- [x] Add and observe failing tests for named recipe comparison, whole-study
  baseline/candidate macro recall, benefits/harms, default first official class,
  and a zero-crossing control that is not described as proven improvement.
- [x] Derive mean recipe recalls from all fixed class correct counts and reconcile
  candidate-minus-reference to the existing admitted macro interval.
- [x] Lead with ordinary versus view-matched teaching, same compact student and
  evaluation population, 86.82% versus 91.21%, +4.40 pp for B−A. State what these
  are and preserve the full precision/conditional interval in detail.
- [x] Keep all four contrasts and all 102 class outcomes visible, including the
  5 worse / 11 unchanged B−A classes and 1,182 corrections / 417 regressions across
  three fitted seeds. Count labels must not imply independent photographs.
- [x] Plain-language recipe names in drill-down; useful selection effects remain.
  No test-photo inventions. Report focused checks and file handoff to Main.

## Task 4 — Main and existing Presentation: integrate and verify

- [x] Run one stabilized `npm test`, `npm run typecheck`, `git diff --check`.
- [x] Build in a bounded replacement preview; manifest must stay below 10 MiB.
  Preserve any currently consumed generated assets until verified safe to replace.
- [x] In one new browser workspace, verify fresh Tomato entry, visible Flowers,
  actual next buttons, both Tomato cases, all four Flowers contrasts and complete
  class counts, both signs/zero, Background reference and all24 deltas, notebook
  exact return/export, evidence detour/return, motion/reduced-motion and 1280×800 /
  1440×1000 layout. Observe errors/requests; require zero model/native POSTs.
- [x] Existing Presentation reviews the stable diff and screenshots once for clarity,
  fairness and usability. Repair any material issue within this same milestone.
- [x] Update the short demo/QA guide plus compact status/next/contribution/weekly/
  registry entries. Remove only verified task-created redundant generated previews.
  Hand back the tested demo with honest remaining human/model limitations.
