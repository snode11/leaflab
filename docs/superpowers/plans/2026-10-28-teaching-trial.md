# A-089 Teaching Trial Implementation Plan

> **For agentic workers:** Execute task-by-task with the existing registered
> project owners under `superpowers:executing-plans`; project routing overrides
> fresh temporary-agent suggestions. Use test-driven-development per task.

**Goal:** Connect Tomato inspection, a manipulable teaching illustration and
the complete Flowers comparison in the existing desktop app.

**Architecture:** An additive `teaching` instrument shares the Light Table
store, navigation, observation trail and display preferences. Its private
retained-source reader cannot submit live work. Existing comparison authority
stays in `flowers-data.ts`; new map motion only changes presentation state.

**Tech Stack:** Existing React 19 / TypeScript / Vite / native CSS and Web
Animations / Node tests / authenticated local Python read service.

## Global constraints

- Spec: `docs/superpowers/specs/2026-10-28-teaching-trial-design.md`.
- Tomato first; existing Flowers theme, big means and all four recipes retained.
- No new training, inference, GPU, provider action, assets or dependency download.
- Preserve old observations/deep links and every existing dirty file.
- No Git staging/commit/push/merge in this milestone.
- 64 MiB preflight passed; reuse canonical assets, no duplicate expert tree.
- All substantive owners: existing persistent identity, 6.1 Sol Max.

## Task 1 — A: teaching instrument

**Files:** Create `apps/contact/src/light-table/FlowersTeaching.tsx`,
`teaching.css`, `apps/contact/tests/flowers-teaching.test.tsx`; optionally a
focused `teaching-data.ts` adapter. A may clarify only the recipe copy in
`flowers-data.ts`; coordinate any wider edit with Main.

**Consumes:** existing pinned retained Flowers example through
`walk/assets.ts` / private `LiveSession` display admission; no global session.

**Produces:**
```ts
type TeachingSelection = {recipe:'A'|'B';viewIndex:number};
const DEFAULT_TEACHING:TeachingSelection = {recipe:'A',viewIndex:5};
// Export FlowersTeaching and pure FlowersTeachingBody with common props:
// selection, onChange, onObserve, replay, reducedMotion, onContinue?:()=>void.
```

- [x] Write and observe failing assertions for global supervision retained in
  both recipes, B-only matched-view term, exact ten captures / coordinates,
  missing teacher-pixel disclosure and display-only continuation.
- [x] Implement the controlled instrument and bounded read-only source handling.
  Keep last admitted display on a read failure; show an explicit same-source
  Retry. Provide view keyboard controls and cancelled/reduced-motion effects.
- [x] Run `node --import tsx --test tests/flowers-teaching.test.tsx` and typecheck.
  Handoff owned files, failures→passes, source boundaries and limitations.

## Task 2 — B: complete comparison with meaningful motion

**Files:** `apps/contact/src/light-table/FlowersMap.tsx`, `flowers-map.css`,
`apps/contact/tests/light-table-flowers.test.tsx`; a focused helper/test is fine.

**Consumes:** immutable `flowersClasses`, `flowersStudy`, admitted summary and
records. **Produces:** backwards-compatible `FlowersSelection` with optional
`order:'id'|'change'` and `scrub:number` (0–100) presentation keys.

- [x] Write/observe failing tests for all-102 stable sorting, selected class
  identity/keyboard movement, fixed measured numbers at scrub endpoints/midpoint,
  visible nonmeasurement labels and preserved loss/zero/control semantics.
- [x] Implement stable ID ordering and finite FLIP correspondence, plus class
  recall meter before/after movement. Do not interpolate deltas, scientific
  numbers, outcomes, counts, intervals or point estimates. Keep all four big
  recipe means and all three seed rows; no best-class filter.
- [x] Run `node --import tsx --test tests/light-table-flowers.test.tsx` and
  typecheck. Handoff exact identities, motion cancellation and known limits.

## Task 3 — Main: connected shell and optional Tomato reveal

**Files:** `LightTable.tsx`, `state.ts`, `light-table.css`, `navigation.ts`,
`main.tsx`, `DecisionMicroscope.tsx`, `microscope-model.ts`, `microscope.css`,
affected light-table/navigation/microscope tests.

- [x] Preserve a fresh baseline before edits; reuse installed dependency link.
- [x] Add failing tests for `microscope → teaching → flowers`, optional
  surroundings return, legacy observations, new route and independent selection.
  Example:
  ```ts
  assert.equal(nextLightTableTool('microscope'),'teaching');
  assert.equal(nextLightTableTool('teaching'),'flowers');
  assert.equal(lightTableTool(new URLSearchParams('tool=teaching')),'teaching');
  ```
- [x] Add the tool to existing state/navigation without changing schema version
  or source data. Main path labels Inspect / Teach / Compare; background remains
  optional. Add teaching CSS to the existing stylesheet entry. Existing direct
  Flowers comparison links remain comparisons. Keep notes and exact restoration.
- [x] Test-first optional expectation/reveal on the Tomato selected response;
  keep “Reveal without guessing,” all six results, pinned table and hypothetical
  controls clearly distinct. Existing older selection objects remain valid.
- [x] Integrate A/B, run focused tests and correct only in-scope regressions.

## Task 4 — Main, then C + Presentation: integrated verification

- [x] Fresh full frontend suite, `npm run typecheck`, and isolated production
  build using `vite --outDir` plus the existing manifest writer. Never overwrite
  assets serving a user's tab. Retain the unchanged static asset-size gate.
- [x] New private local read workspace/server and new browser TaskSpace;
  protect existing user demo spaces 6/11/12/13 and their unsaved results.
- [x] Exercise the complete spec acceptance flow at 1280/1440 desktop widths;
  observe actual pixels, loss/zero/control values, return focus, refresh, source
  failure/retry, reduced motion and export identity. Check requests are reads.
- [x] One stabilized review each from existing C (correctness/source/compatibility)
  and Presentation (actual render/method clarity/flow). Resolve material findings;
  internal AI review is not independent human/scientific approval.
- [x] Update compact project/status/next/contribution/weekly/registry and demo
  handoff, preserving history. Remove only proven redundant task-created build
  and cache copies; keep the useful served build and necessary runtime.
- [x] Leave the updated Tomato-first demo open and report verification, URL,
  remaining human checks and no new training requirement. No Git publication.

Final evidence: [A-089 handoff](../../TEACHING_TRIAL_QA_20261028.md). Main's
fresh inclusive suite is 946/946, typecheck/build and all 16 served byte/SHA
matches passed. Actual browser flow, two desktop sizes, restoration/export,
same-source recovery and motion paths passed. Existing C/Presentation reviews
remain scoped internal acceptances; late render/save fixes are explicitly Main's
verified responsibility. Browser handback completed once with a fresh Tomato
page, old user work preserved, one useful local build retained. All owners are
finished/frozen; human rehearsal and any later publication are separate.
