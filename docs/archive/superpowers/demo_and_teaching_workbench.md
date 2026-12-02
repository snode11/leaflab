# Superpowers Archive — Demo, Teaching Workbench, and Live-First Controls

Design specifications and implementation plans from `docs/superpowers/` covering demo clarity, light table, field guide, teaching connections/trials, connected demo, live-first controls, result meaning, and theme refinement.

Merged from **36** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/superpowers/specs/2026-10-27-demo-clarity-design.md`](#docssuperpowersspecs2026-10-27-demo-clarity-designmd)
- [`docs/superpowers/plans/2026-10-27-demo-clarity.md`](#docssuperpowersplans2026-10-27-demo-claritymd)
- [`docs/superpowers/specs/2026-10-27-light-table-design.md`](#docssuperpowersspecs2026-10-27-light-table-designmd)
- [`docs/superpowers/plans/2026-10-27-light-table.md`](#docssuperpowersplans2026-10-27-light-tablemd)
- [`docs/superpowers/plans/2026-10-28-clear-study-results.md`](#docssuperpowersplans2026-10-28-clear-study-resultsmd)
- [`docs/superpowers/specs/2026-10-28-field-guide-design.md`](#docssuperpowersspecs2026-10-28-field-guide-designmd)
- [`docs/superpowers/plans/2026-10-28-field-guide.md`](#docssuperpowersplans2026-10-28-field-guidemd)
- [`docs/superpowers/specs/2026-10-28-presenter-live-experiments-design.md`](#docssuperpowersspecs2026-10-28-presenter-live-experiments-designmd)
- [`docs/superpowers/plans/2026-10-28-presenter-live-experiments.md`](#docssuperpowersplans2026-10-28-presenter-live-experimentsmd)
- [`docs/superpowers/plans/2026-10-28-result-first-teaching.md`](#docssuperpowersplans2026-10-28-result-first-teachingmd)
- [`docs/superpowers/specs/2026-10-28-teaching-connections-design.md`](#docssuperpowersspecs2026-10-28-teaching-connections-designmd)
- [`docs/superpowers/plans/2026-10-28-teaching-connections.md`](#docssuperpowersplans2026-10-28-teaching-connectionsmd)
- [`docs/superpowers/specs/2026-10-28-teaching-trial-design.md`](#docssuperpowersspecs2026-10-28-teaching-trial-designmd)
- [`docs/superpowers/plans/2026-10-28-teaching-trial.md`](#docssuperpowersplans2026-10-28-teaching-trialmd)
- [`docs/superpowers/plans/2026-10-28-visible-teaching-selection.md`](#docssuperpowersplans2026-10-28-visible-teaching-selectionmd)
- [`docs/superpowers/specs/2026-10-29-connected-demo-design.md`](#docssuperpowersspecs2026-10-29-connected-demo-designmd)
- [`docs/superpowers/plans/2026-10-29-connected-demo.md`](#docssuperpowersplans2026-10-29-connected-demomd)
- [`docs/superpowers/specs/2026-10-29-demo-additions-and-presentation-design.md`](#docssuperpowersspecs2026-10-29-demo-additions-and-presentation-designmd)
- [`docs/superpowers/plans/2026-10-29-demo-additions-and-presentation.md`](#docssuperpowersplans2026-10-29-demo-additions-and-presentationmd)
- [`docs/superpowers/specs/2026-10-29-pull-apart-answer-design.md`](#docssuperpowersspecs2026-10-29-pull-apart-answer-designmd)
- [`docs/superpowers/plans/2026-10-29-pull-apart-answer.md`](#docssuperpowersplans2026-10-29-pull-apart-answermd)
- [`docs/superpowers/plans/2026-10-30-ambitious-demo-expert-pack.md`](#docssuperpowersplans2026-10-30-ambitious-demo-expert-packmd)
- [`docs/superpowers/specs/2026-10-30-readable-coherent-demo-design.md`](#docssuperpowersspecs2026-10-30-readable-coherent-demo-designmd)
- [`docs/superpowers/plans/2026-10-30-readable-coherent-demo.md`](#docssuperpowersplans2026-10-30-readable-coherent-demomd)
- [`docs/superpowers/specs/2026-11-01-clear-demo-actions-design.md`](#docssuperpowersspecs2026-11-01-clear-demo-actions-designmd)
- [`docs/superpowers/plans/2026-11-01-clear-demo-actions.md`](#docssuperpowersplans2026-11-01-clear-demo-actionsmd)
- [`docs/superpowers/specs/2026-11-01-completed-response-design.md`](#docssuperpowersspecs2026-11-01-completed-response-designmd)
- [`docs/superpowers/plans/2026-11-01-completed-response.md`](#docssuperpowersplans2026-11-01-completed-responsemd)
- [`docs/superpowers/specs/2026-11-01-demo-theme-refinement-design.md`](#docssuperpowersspecs2026-11-01-demo-theme-refinement-designmd)
- [`docs/superpowers/plans/2026-11-01-demo-theme-refinement.md`](#docssuperpowersplans2026-11-01-demo-theme-refinementmd)
- [`docs/superpowers/specs/2026-11-01-live-first-completion-design.md`](#docssuperpowersspecs2026-11-01-live-first-completion-designmd)
- [`docs/superpowers/plans/2026-11-01-live-first-completion.md`](#docssuperpowersplans2026-11-01-live-first-completionmd)
- [`docs/superpowers/specs/2026-11-01-result-meaning-spatial-evidence-design.md`](#docssuperpowersspecs2026-11-01-result-meaning-spatial-evidence-designmd)
- [`docs/superpowers/plans/2026-11-01-result-meaning-spatial-evidence.md`](#docssuperpowersplans2026-11-01-result-meaning-spatial-evidencemd)
- [`docs/superpowers/specs/2026-11-02-real-controls-design.md`](#docssuperpowersspecs2026-11-02-real-controls-designmd)
- [`docs/superpowers/plans/2026-11-02-real-controls.md`](#docssuperpowersplans2026-11-02-real-controlsmd)

---
## docs/superpowers/specs/2026-10-27-demo-clarity-design.md

# Demo clarity correction

## Authority and purpose

The user approved the proposed correction (crop microscope first, Flowers next,
background sensitivity optional), clarified that Flowers was hard to find, then
requested clearer Flowers results, general demo improvements, and explicit
protection against cherry-picking. This is a bounded refinement of the current
Flowers-themed desktop app, not another redesign or new experiment.

## Experience

- Navigation names the content: **Tomato crops / Flowers teaching / Background check**.
  The background tool is visibly optional. Fresh entry opens the Tomato microscope;
  existing links, saved observations, selected records and older workspaces survive.
- The main path is Tomato → Flowers → observations. The third tool stays directly
  reachable, and its next action returns to Flowers. Header, shortcuts and notebook
  ordering agree. The frame says saved evidence, not a live model run.
- Tomato explains the original-versus-crop comparison, labels the two cases as
  selected illustrations, and exposes both saved outcomes without suggesting a
  better diagnosis or representative accuracy. Hypothetical weighting remains
  distinct from recorded results. The existing public diagnostic is one click away.
- Flowers starts with named baseline/candidate recipes, what stays fixed, their
  complete-study mean recalls and percentage-point difference, and what that means.
  All 102 classes and three seeds feed that headline. Benefits and harms, fixed
  class ordering, all four contrasts and the unresolved control remain accessible.
  Default class is the first official ID, not the biggest gain. Existing selections
  are not silently replaced. No fabricated test photographs or per-class intervals.
- Background check initially compares Dark with Original on the first source-order
  specimen, not the largest-change specimen. Original-only mode is a reference view,
  not a duplicate-versus-itself result. A compact complete-set comparison shows
  both Light and Dark changes for all twelve photos, including near-zero results,
  with a shared scale and no success filtering. 0 flips and exposed-data limits stay
  visible. Raw scores, uncalibrated-score meaning and exact inputs are unchanged.

## Boundaries and acceptance

Use existing retained results only; no new training, inference, downloads, models,
providers, dependencies or scientific changes. Preserve the ivory/forest/lilac
theme, pixel correspondence, exact return, keyboard control, reduced motion,
failure/retry behavior and notebooks. Effects emphasize relationships, never count
up or move scientific values. Do not claim absence of selection bias: disclose
sample/exposure and distinguish an illustrative pair from complete study results.

Use focused test-first checks, one stabilized suite/typecheck/build, a clean browser
workspace at short and normal desktop sizes, and one combined existing-owner review.
Storage admission: 64 MiB additional ceiling (small source/tests/docs, one temporary
build plus screenshots); canonical assets/dependencies reused, old user tabs kept.
Rubric: implementation, evidence communication, reproducibility and demo/viva only.
Internal AI review is not human or scientific approval. No automatic Git publication.

## docs/superpowers/plans/2026-10-27-demo-clarity.md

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

## docs/superpowers/specs/2026-10-27-light-table-design.md

# LeafLab botanical light table — approved design

User authorizes implementation with the existing team on Sol 6.1 Max, desktop only, existing results only, no training. This executes the approved expert proposal, not the rejected dark comparison redesign.

One connected workbench uses the current warm paper, green ink, Instrument Serif/Sans, lilac selection and terracotta controls. Tomato opens first. The three instruments are Surroundings → Decision microscope → Who benefits? An observation trail restores each exact selection. Presenter controls and evidence exports belong to this same app; existing research pages remain available through Explore with a return to the workbench.

## Instruments

- Surroundings: all 12 source-pinned cases and 36 exact saved inputs; case 05 first. Original/Light/Dark controls cause a finite wipe behind a fixed approximate preserved-region outline. Original score stays pinned; new selected scores appear immediately. No new prediction, interpolated scientific values, lesion mask or reliability claim.
- Microscope: E02 saved close crop first, E01 contrasting stable disagreement. Original → exact crop → ten authentic captures unfold within the same workspace. A capture selection locates its actual bounds; aggregate branch scores remain fixed. Broad and precise hypothetical mixture controls show the approximately 50.0168% overview crossover. Recorded output remains independently pinned. No individual-tile predictions or crop reference labels are invented.
- Flowers: stable 102-class map, B−A first; four completed contrasts. Exact class denominator and three seed rows, corrections, regressions and record IDs. Zero means no net change, not no changes. The C−D control remains on a common scale with its interval crossing zero. No substitute official-test photos.

## Shared behavior and acceptance

State changes immediately; motion only explains the change. Finite selection emphasis and spatial transitions cancel on replacement/unmount and have a direct reduced-motion final state. All controls have keyboard equivalents. Route/history, refresh, observation return and research detours preserve selections. Exports explicitly distinguish recorded evidence, hypothetical mixtures and presentation observations.

Verify in the actual browser at desktop sizes, including every tool, rapid changes, image/source failure, keyboard, reduced motion, research return, reload and exported identities. Passing source tests alone is not completion. Preserve existing tabs, unsaved results, canonical evidence, research outcomes and provider state.

## docs/superpowers/plans/2026-10-27-light-table.md

# Connected light-table implementation plan

Goal: a single desktop demonstration connecting three manipulable, source-backed research instruments.
Architecture: new React light-table surface inside the existing application entry; existing application/session owners stay alive across detours, while instruments remount from held presentation state. Existing authenticated GET-only services and admitted result envelopes are reused. Shared presentation state is small and separate from scientific records. No new framework or large dependency/cache install.
Tech stack: React, TypeScript, scoped CSS, native Web Animations/SVG, existing Python read-only projections.
Global constraints: existing Sol 6.1 Max owners; publisher worktree only; no training/inference/GPU/provider changes; no scientific edits; no duplicate image/model archive; no autonomous push; old runtimes/tabs preserved.

## Parallel ownership and interface

Each instrument exports a typed selection, default selection and component. Props: `selection`, `onChange(nextSelection)`, `onObserve({title,detail,source})`, `replay:number`, `reducedMotion:boolean`. Source is a short string identity, never image bytes. Main owns integration; instrument owners do not edit App/main/global CSS or build output.

- A: `light-table/Surroundings.tsx`, `surroundings.css`, helper/tests; additive outline projection in `src/leaflab/app/context_demo.py` and its tests/context-trial typing as necessary. Export `SurroundingsSelection`, `DEFAULT_SURROUNDINGS`, `Surroundings`.
- B: `light-table/DecisionMicroscope.tsx`, `microscope.css`, helper/tests. Export `MicroscopeSelection`, `DEFAULT_MICROSCOPE`, `DecisionMicroscope`. Reuse strict saved-trials admission and actual captures.
- C: `light-table/FlowersMap.tsx`, `flowers-map.css`, helper/tests and only a small, justified source projection if existing API is insufficient. Export `FlowersSelection`, `DEFAULT_FLOWERS`, `FlowersMap`. Coordinate any server registration with Main; never copy a large data.js/base64 bundle into source.
- Main: `light-table/LightTable.tsx`, shared state/tests/CSS, app entry integration, runtime/browser/full-suite validation. Presentation owner conducts one combined review after integration.

## Tasks

- [x] Instrument owners write regression tests, observe intended failure, implement and run focused tests/typecheck.
- [x] Main tests bounded presentation state, restore/export and default desktop route before implementing the connected shell.
- [x] Integrate instruments and verify all current tests plus backend additions.
- [x] Build a bounded isolated preview and a new test workspace; preserve old served assets/user work.
- [x] Actual browser: all 12 surroundings, microscope captures/precision/E01, 102-class map/contrast/zero/control, slips/return/reload/export, keyboard/reduced motion/rapid selection/failure recovery.
- [x] Combined review, fix findings, final fresh verification. Acceptance: [LIGHT_TABLE_QA_20261027.md](../demo-iterations/2026-10-26_27_team_demo_and_light_table.md#light_table_qa_20261027md--connected-desktop-light-table--implementation-acceptance); Main retains the final user handback.

Storage preflight approved 128 MiB for source/build/limited QA; no model or scientific-data duplication. Current baseline is restored Flowers UI at bf5a857d, not rejected ed0f70f.

## docs/superpowers/plans/2026-10-28-clear-study-results.md

# Clear Study Results Implementation Plan

> **For agentic workers:** Use executing-plans inline, task-by-task. Preserve the existing linked publisher worktree and all prior uncommitted work; no replacement team or automatic merge/commit/push.

**Goal:** Bring the teammate PR's clear, prominent numerical comparisons into the connected Tomato-first desktop demo.

**Architecture:** Keep the existing read-only source adapters, selectors, navigation, notebook and effects. Extract a small Flowers summary view using the already reconciled class-count means; show all four recipes and mark the selected reference/candidate. Compare the same three Tomato class scores from the two actual saved outputs, separate from hypothetical weighting.

**Tech Stack:** Existing React, TypeScript, CSS, node:test, Vite and authenticated local saved-evidence API. No added dependency.

## Global constraints

- User approved selective integration, not the Flowers-first opening or a wholesale PR merge.
- Tomato remains the default; retain the Flowers theme, exact source values, all cases/classes/seeds, gains and regressions.
- Preserve all scientific population boundaries, raw-score qualifications, interval confidence levels and the unresolved pairing control.
- No inference, training, model/data download, rental, provider action or new research claim.
- Do not refresh or replace user-owned browsers/builds. Create one bounded preview and check actual desktop rendering.
- Reuse canonical dependencies and evidence. 64 MiB storage admission passed. Current focused baseline: 77 passes.

## Task 1 — Flowers result hierarchy

Files: `apps/contact/src/light-table/FlowersStudyResult.tsx`, `FlowersMap.tsx`, `flowers-map.css`, and `apps/contact/tests/light-table-flowers.test.tsx`.

- [x] Add failing assertions for four visible recipe scores, active reference/candidate roles and selected-contrast headline identity:
  ```ts
  assert.equal((markup.match(/data-flowers-recipe="/g)||[]).length,4);
  assert.ok(markup.includes('data-flowers-hero="b-a"'));
  assert.match(markup,/Three fitted-seed means.*not an ensemble/);
  ```
- [x] Observe the expected failures before changing production code.
- [x] Implement `FlowersStudyResult({contrast,study,effect,meaning,summaryError})` and `FlowersRecipeStrip({contrast})`. Values come only from `flowersStudy`; reference/candidate update with the selected contrast, never the selected class. Keep intervals, corrections/regressions and all four contrast controls.
- [x] Use large tabular sans-serif figures, clear metric/unit labels, restrained green/lilac selection and finite selection emphasis; never animate scientific number values.
- [x] Run all focused Flowers tests and preserve the default B−A/class 0.

## Task 2 — Tomato's actual saved score comparison

Files: `apps/contact/src/light-table/DecisionMicroscope.tsx`, `microscope.css`, and `apps/contact/tests/decision-microscope.test.tsx`.

- [x] Add a failing test requiring three same-class rows, original and selected saved scores, and signed score-point differences. Assert that changing hypothetical weight leaves the complete recorded table byte-identical.
- [x] Observe the expected failure, then implement a semantic paired score table. Read only the existing original/selected prediction vectors; display scores and score-point differences, not accuracy or diagnostic confidence. Retain exact precision in titles/source details.
- [x] Enlarge recorded answer labels and score figures without moving the optional weighting tool into the evidence comparison.
- [x] Run the microscope, motion, shell and selection tests.

## Task 3 — Integrate and verify

- [x] Run the full frontend suite, TypeScript check and `git diff --check` after stabilization.
- [x] Build one isolated result preview under Application Support; static manifest must remain under the unchanged 10 MiB cap.
- [x] Actual browser: Tomato → Flowers → all four contrasts → loss/zero classes → notebook return; confirm scores do not change under hypothetical weighting. Check 1440×1000 and 1280×800, keyboard controls and reduced motion.
- [x] Inspect screenshots, fix any layout defect, and record exact test/build/browser findings and remaining limits. Preserve user demo and PR preview; clear task-created dependency links and redundant diagnostic artifacts.
- [x] Update concise project/demo handoff records. Leave this mixed work uncommitted and the PR unmerged unless separately requested.

Completed: [919 frontend passes, actual desktop checks, internal review and handoff](../demo-iterations/2026-10-28_teaching_and_field_guide.md#clear_results_qa_20261028md--a-088--clear-result-summaries-in-the-connected-desktop-demo).

## Review boundary

The approved design is the preceding user conversation: big paired numbers, all four recipes, plain-language roles, explicit contributions and detail on demand. This is an implementation/communication milestone, not new scientific or human acceptance.

## docs/superpowers/specs/2026-10-28-field-guide-design.md

# A-093 — connected Tomato and Flowers Field Guide

## Authority and purpose

The user approved Main's recommendation to connect the existing frozen A/B
models to an image-to-guide interaction. The subsequent corrected two-task
expert package explicitly retains Tomato first and Flowers alongside it; Main
may choose the integration. This is implementation authority, not authority for
new training, rentals, public publication or replacement of research outcomes.

One desktop workspace asks a useful question, accepts a real photograph and
returns actual model labels, uncalibrated scores and appropriately labelled
visual references. Tomato and Flowers are permanently visible task choices.
Keep the existing ivory/green/lilac Flowers visual language. Existing research,
teaching tools, saved results, observation notes and old URLs remain available.

## Chosen approach

Implement in the existing React app and authenticated loopback Python server.
Use a new field-guide route rather than replacing an existing saved-result
route. A fresh entry opens Tomato Field Guide; explicit prior links are retained.
The expert's selected photographs provide labelled example inputs, not hardcoded
answers for the live action. Saved replay is separately labelled and never a
fallback for failed inference. Do not copy the standalone prototype or start a
second product.

Tomato uses the existing exact Compact inference endpoint. Flowers uses a new
bounded paired endpoint, which executes A/17 and B/17 sequentially on identical
uploaded bytes. Original checkpoints, constructor flags, preprocessing, class
order and fusion remain unchanged. Both returned labels and score vectors must
come from those two actual forwards. They are not inferred from correctness
flags, copied from dataset labels or fitted during this task. The DINO teacher
is not loaded. CPU inference remains distinct from the historical CUDA study.

## Server interfaces

- Existing `/api/demo/jobs`: Tomato request/recovery contract is unchanged.
- `GET /api/demo/flower-guides/readiness`: schema
  `leaflab_flower_guide_readiness_v1`, boolean `ready`, readable `reason`, and
  `models` containing exact A/B model identities. Presence is not parity proof.
- `POST /api/demo/flower-guides`: closed body `command_id`, `data_base64`.
  Response is the existing queued job envelope (`id`, `task_id`, `status`).
- `GET /api/demo/flower-guides/<command_id>`: recover that same job without a
  repeat forward. Existing job limits, serial ownership, child timeout and
  closure/cancellation apply across Tomato, Flowers and crop requests.
- Completed paired result: schema `leaflab_flower_guide_v1`, origin
  `live_inference`, `request_id`, `task_id: flowers`, `input`, `models: {A, B}`
  (each a full `leaflab_demo_prediction_v1`), `execution` (2 student forwards,
  0 teacher/controller), and measured `timing`. Both nested inputs and request
  identities must agree. A has ordinary/17/epoch15 and its pinned checkpoint;
  B remains view_matched/17/epoch20 and its existing pin.
- `GET /api/demo/field-guide/catalog`: compact task/class/example/reference
  metadata. `GET /api/demo/field-guide/images/<id>` returns only a manifest-bound
  image. Main owns this asset service and provides its exact client type before
  frontend binding. No arbitrary filesystem path, remote fetch or model path
  is accepted from HTTP.

## Client behavior

The photograph stays the visual anchor. Choose a supplied example, drop an
image or use the file chooser; one primary action runs the selected task.
Task switches preserve each task's chosen input and completed result. A fresh
request makes prior output explicitly previous; late responses cannot be shown
under a different image/task. Failure retains the last completed result with
clear status, without substituting a saved answer. Uncertain submissions offer
recovery of their exact known ID, not automatic re-submission.

Flowers shows ordinary A and matched-view B on the same image, their real top
labels and score differences, and an expandable complete 102-class comparison.
Known dataset reference labels appear only on exact verified example IDs;
uploaded photographs do not acquire invented ground truth or correctness flags.
Catalogue references are training examples selected by class, not similarity
search, model attention or explanations of its decision. Missing reference
assets remain explicitly unavailable rather than wrong-class substitutions.

Use short result/reference reveal and selection effects; do not animate numeric
counting, fake scanning, attention, training or latency. Reduced motion produces
the same state immediately. Native button keys must work; global Space must
not steal activation. Preserve focus on returns and accessible status messages.
Export includes exact input/model/request identities, scores, origin and limits.

## Scientific and storage boundaries

Tomato's historical 133/138 vs121/138 and public 5/10 remain separate, qualified
populations. Its scores are not medical certainty or reliable unknown rejection.
Flowers' 86.82%→91.21% mean macro recall belongs to the complete benchmark,
not an uploaded photograph, Tomato or a new CPU evaluation. Retain regressions,
all-class access and negative findings; this interface introduces no new gain.

Reuse canonical weights and compatible runtime; no model copies, downloads or
full experiment extraction. Asset admission records source/hash/rights/split;
new small image material stays outside Git. Preserve the static 10MiB cap by
removing redundant compiled payloads or serving bounded data through existing
API patterns, never by silently lifting the cap. Preflight passed for16MiB of
initial source/build/image writes; increase the honest estimate before any
larger acquisition. Preserve original user tabs, unsaved notes and runtime.

## Ownership and acceptance

Main owns integration, routing, asset admission, native checks and browser QA.
Registered A owns paired runtime/service; registered B owns the focused client
surface. Registered C provides one proportional combined independent review
after stabilization. No replacement team or remote/provider assignment.

Require test-first contract/race/failure/keyboard regressions; preserve existing
tests; verify actual A/B inference and same-input identity; compare retained
native predictions on admitted examples within the existing tolerance. Test
Tomato-first, both task switches, supplied and newly chosen images, known
failure, reference comparison, request recovery, exports, old research/notes
return and reduced motion in a fresh browser workspace. Final served assets
must match the built manifest. Do not claim human comprehension, projector
rehearsal, botanical field validity or scientific approval from internal checks.

Affected rubric: working application, method communication, evaluation integrity,
reproducibility and presentation. Final QA records evidence, limitations, changed
files and remaining handoff; no automatic Git push or new training follows.

## docs/superpowers/plans/2026-10-28-field-guide.md

# A-093 Field Guide Implementation Plan

> **For agentic workers:** Use the registered persistent team; no replacement
> agents. Follow the test-first and executing-plans skills within owned paths.

**Goal:** One usable Tomato-first/Flowers desktop image demo with actual frozen
recognition, paired Flowers outputs and honest visual references.

**Architecture:** Existing React app and authenticated loopback server. Reuse
canonical trained weights and the CPU runtime; pair A/B within the existing
bounded serial child-worker service. Main integrates a compact image catalogue
without adding data/model bulk to Git or disturbing old user sessions.

**Tech Stack:** Existing React19/TypeScript7/Vite8, Python3.11, pinned
Torch2.11/torchvision0.26/NumPy1.26.4/Pillow12.2 CPU inference.

## Global constraints

- Approved design: `docs/superpowers/specs/2026-10-28-field-guide-design.md`.
- Tomato first; Flowers permanently visible; old tools/links/notes preserved.
- No training, rented compute, new teacher extraction or scientific promotion.
- Same exact input bytes for A/B, original model/preprocessing/flags/fusion.
- Reuse canonical assets; keep 25GiB reserve and static10MiB cap.
- No existing user tab reload/navigation/closure or result reset.
- Main owns actual browser/native checks and final handoff; no automatic push.

## Task1 — frozen paired Flowers execution (registered A)

Files: `src/leaflab/demo/flower_guide.py`, narrow additions to
`src/leaflab/demo/assets.py`, `src/leaflab/demo/runtime.py`,
`src/leaflab/app/demo.py`; focused tests under `tests/leaflab/`.

Interface: `flower_guide_readiness(root)`,
`predict_flower_guide(root, raw: bytes, request_id: str) -> dict`,
`validate_flower_guide(result, request_id, input_sha256) -> None`.
HTTP interfaces and closed payloads are in the approved design. Existing B
prediction validation defaults stay compatible; A is an explicit pinned arm.

- [x] Add failing tests for A identity/epoch/checkpoint admission, paired input
  binding, two actual forward declarations, no teacher and altered payload
  refusal. Generated fixtures must not deserialize scientific models.
- [x] Run the focused tests and confirm the missing behavior fails.
- [x] Implement the minimal original-checkpoint selection and shared serial
  endpoint, including idempotent exact-ID recovery and bounded worker closure.
- [x] Run generated tests plus existing demo runtime/service tests. Report
  exact commands/results, files and integration limits; return to Main/freeze.

## Task2 — connected image workspace (registered B)

Files: new `apps/contact/src/field-guide/` components/session/CSS and focused
`apps/contact/tests/field-guide*.test.*`. Main alone changes App/router/entry.

Interface: export `FieldGuide({task, navigate, session, parentBusy})`; the session
uses existing `Api` from `live.ts` and is owned for the App lifetime,
with subscribe/getSnapshot, exact-ID recovery and no auto-retry. Coordinate
catalogue type with Main before binding example/reference controls.

- [x] Write failing tests for Tomato default/task separation, real paired
  result validation, input-generation races, uncertain POST recovery, focused
  Space/button behavior, failed-request retained result and export identity.
- [x] Verify RED, then implement the approved simple image/result/reference
  composition using existing fonts/theme and no new dependency.
- [x] Keep supplied examples separate from live requests; display actual A/B
  labels/scores, complete-class expansion, explicit catalogue references and
  unavailable assets. Make method/research links secondary, not a control tour.
- [x] Run focused tests/typecheck; return owned paths and contract details.

## Task3 — catalogue, runtime and app integration (Main)

Files: `src/leaflab/app/field_guide_assets.py`, routing in
`src/leaflab/app/server.py`, frontend App/navigation/entry, tests and compact
operator asset metadata outside Git.

- [x] Inventory exact canonical model/image/runtime availability; preflight
  each material write. Reuse existing assets rather than duplicate packages.
- [x] Admit existing photographs against original source/record pins;
  select class references from declared training membership, preserving rights.
- [x] Add failing bounded catalogue/image-route tests, implement allowlisted
  metadata/bytes serving and provide the exact client type to B.
- [x] Integrate the new field-guide route and fresh Tomato entry while keeping
  all explicit old deep links and observation notes. Rebalance the static build
  by eliminating redundant payload inclusion, not raising its cap.
- [x] Run baseline and affected tests/typecheck/build in the existing worktree,
  using existing dependencies and an isolated new runtime/build/workspace.
- [x] Execute A/B on admitted images and compare existing retained outputs;
  record actual latency/input/model IDs and no teacher/training. Keep native
  application predictions separate from frozen benchmark findings.

## Task4 — final independent review and actual browser handoff

- [x] Request one combined source/contract/scientific-boundary review from
  registered C on requested6.1SolMax; resolve demonstrated defects together.
- [x] Exercise Tomato-first→Flowers, newly chosen images, both labels/scores,
  references, failure/uncertain recovery, source/research return, exports and
  reduced-motion/focus in one new task-owned browser workspace.
- [x] Verify final build size, served byte/hash/MIME identity and full affected
  test suite. Document any unperformed checks without implying acceptance.
- [x] Open a clean final Tomato page for user tryout, preserving prior tabs.
  Keep useful final runtime only; close task-owned QA resources and remove
  redundant temporary inputs/caches. Maintain compact status/next/contribution/
  weekly/registry and one honest QA/handoff record.

## Self-review

The chosen flow, runtime contracts, missing-asset behavior, storage limits and
scientific claims are explicit. Original study protocols/results do not change.
The user's approval and corrected two-task brief resolve the design decision;
do not stop at another plan or request a redundant approval.

## docs/superpowers/specs/2026-10-28-presenter-live-experiments-design.md

# Presenter workbench: actual input experiments

## Authority and choice

The user accepted the external workbench's direction but rejected stretching
six saved reveals into a five-minute demonstration. Main proposed real Tomato
crop submission and actual A/B Flowers inference using existing models; the user
then explicitly authorized Main to solve it. This is the approved bounded
design, not a request for another approval cycle or a wholesale redesign.

Keep the expert's ivory/forest/lilac/terracotta desktop composition. Do not
replace existing app entry points, user browser tabs, workspaces or saved results.
No new training, teacher extraction, model/data download, GPU/provider action,
external upload, dependency installation or automatic Git publication.

Alternatives considered: padding the replay does not add capability; asking a
new expert would delay an integration the existing runtime can support. Adopt
the working presenter front end and extend only its real-input operations.

## Behavior

Tomato opens first. Native readiness is checked without loading a model. The
presenter explicitly runs the original photograph, draws/moves a crop on that
same original, and submits the oriented integer pixel bounds to the unchanged
`/api/demo/tomato-experiments` endpoint. The original result remains pinned;
the completed crop's image, all three scores and label are compared with it.
A draft has no prediction. Changing a region does not invent/reuse a result.
Own JPEG/PNG/WebP input is supported using the existing admitted model.

Flowers sends one exact photograph to `/api/demo/flower-guides` and displays the
real A17/B17 responses together. The teacher and optimizer never execute. A
different candidate does not inherit the previous case's scores. Keep the
known correction and regression and complete study available; sampled cases
are disclosed as selected demonstrations, not a new benchmark.

When the actual native service is ready, the primary actions run it. Saved
replay is an explicit, visible alternative, never the automatic result of a
failed live command. The existing offline route remains useful. The same
serial client retains one known command ID through uncertainty; recovery is
GET-only. An old completion cannot replace a newer candidate. No duplicate POST.
Pending/error UI holds a clearly labelled previous completed result and input.

Scores stay uncalibrated and closed-set. Crop truth is unknown; the original
source reference is not a verified crop diagnosis. Own photos receive no
automatic reference/correctness label. Existing 6,149-photo Flowers metrics,
all gains/harms and negative findings remain unchanged and separate from demos.

## Implementation boundaries

- Front end: adopt only authored text code under `apps/presenter/`; use vanilla
  JavaScript, existing fonts/CSS and Node's built-in test runner. Asset/data
  bundle stays private, outside Git, under its byte/SHA manifest.
- Backend: additive optional `/presenter/` mount in the existing native Handler,
  configured by absolute `LEAFLAB_PRESENTER_ROOT`. It issues the original private
  session cookie at the new entry and preserves exact Host/Origin/API policy.
  No changes to scientific engines or native inference endpoint contracts.
- Main stages a bounded private live-preview bundle and a fresh private server
  workspace. Reuse the canonical existing Python environment and model assets;
  no copying weights. Existing native app and review preview stay untouched.
- Main alone executes real CPU/browser checks. Existing A owns mount/generated
  backend tests; existing B owns the presenter client/generated front-end tests.
  Existing C performs one combined review after stabilization. No replacements.

## Acceptance

Generated tests precede implementation for new geometry/session/mount behavior.
Require pointer-to-oriented-pixel mapping, minimum32×32/bounds rejection,
candidate/result separation, stale completion handling, serial ownership,
explicit replay fallback, known-ID recovery and mounted entry/authentication.

Main must then operate the actual browser against actual CPU models: original
Tomato, a freely chosen crop, an adjusted crop, Flowers correction and
regression, one own-file path, evidence return and exported binding. Verify
request/input/model identities, actual crop pixels, all score vectors, owned
worker closure, no teacher/training and no duplicate native submissions.
Test keyboard/motion/two desktop sizes and failures in the same test workspace.
Do not call generated stubs real inference. Physical projection and human timed
rehearsal remain separate. Five minutes is a useful investigation budget, not
an enforced wait or a guaranteed human duration.

## Remaining limits

The incoming local ZIP lacks its final directory, although all131 presenter
files and113 source assets were checked. Reuse those verified members and our
canonical retained records; do not claim complete upstream ZIP custody or
silently invent its missing source/tools. New app production must be independently
verifiable. Keep this review limitation in the handoff.

## docs/superpowers/plans/2026-10-28-presenter-live-experiments.md

# Presenter Live Experiments Implementation Plan

> For agentic workers: execute through the registered persistent owners, not
> replacement temporary agents. Main coordinates and performs actual native QA.

**Goal:** Make the accepted image workbench support real crop experiments and
real paired Flowers inference with existing frozen CPU models.

**Architecture:** Optional same-origin `/presenter/` mount, dependency-free
presenter front end, unchanged native experiment/pair endpoints and pinned
models. Source code is separate from private asset/data/workspace storage.

**Tech stack:** Python standard library and existing pytest environment;
JavaScript modules, Node built-in tests, existing browser and CSS; existing
Python3.11/Torch2.11 CPU environment only for Main's actual checks.

## Global constraints

Read the approved [design](../specs/2026-10-28-presenter-live-experiments-design.md).
Tomato first; Flowers theme; current app/user work preserved; no new training,
GPU/rental/provider action, weights/downloads/dependencies, scientific changes,
credentials in logs/argv, or automatic commit/push. Test-first for changes.
Storage preflight covers source/staging, temporary files and private result
storage; use the existing linked `codex/team-demo-2026-10-26` worktree.

## Task 1 — optional native mount (existing A)

Files: create `src/leaflab/app/presenter_assets.py` and
`tests/leaflab/test_presenter_assets.py`; minimally extend
`src/leaflab/app/server.py`. Do not edit model engines or existing front end.

Interface: `read_presenter_asset(url_path)` returns None or
`(bytes, mime, status, extra_headers)`. Absolute `LEAFLAB_PRESENTER_ROOT` contains
`PRESENTER_ASSETS.json`, `demo/`, and retained evidence with its own manifest.
Bound read paths, SHA/size/MIME, symlink/traversal/nonregular files, GET-only and
entry cookie are enforced. Missing configuration does not shadow old routes.

- [ ] Add generated tests requiring valid entry/static read, private entry
  cookie, exact Host/Origin policy, no ML import, unchanged old route, corrupt
  bytes/missing asset/symlink/traversal refusal and explicit unavailable state.
- [ ] Run `PYTHONPATH=src <existing-python> -m pytest -q
  tests/leaflab/test_presenter_assets.py`; verify new-feature failures.
- [ ] Implement the minimal optional mount using the reviewed external patch
  as provenance, preserving the current Handler's authentication boundaries.
- [ ] Run the new tests and existing contact/static/authentication tests.
  Return exact commands/results and owned paths; no real model execution.

## Task 2 — live input operations (existing B)

Files: adopt verified authored code from the reviewed external prototype into
`apps/presenter/{index.html,app.js,styles.css,native-client.js}`; create small
geometry/session modules and Node tests under `apps/presenter/tests/` as needed.
No binary assets, large demo-data copies, node_modules or changes to App.tsx.

Interfaces: preserve `window.LEAFLAB_DATA` for saved evidence. Reuse
`NativeClient.run(task, preparedImage, {region,onStatus,signal})`,
`recover({onStatus,signal})`, `checkNative(task)` and `prepareNativeImage(file)`.
Original Tomato uses `region:null`; free crops use oriented integer
`[left,top,right,bottom]`, minimum32×32. Flowers uses the unchanged paired
endpoint. One serial client across tasks; no POST for view/replay/detours.

- [ ] Write failing pure tests for pixel mapping/clamping/reverse drags/minimum
  bounds and candidate-versus-completed/stale-result/known-request ownership.
- [ ] Run `node --test apps/presenter/tests/*.test.mjs` and record expected reds.
- [ ] Implement native-first primary actions only when readiness admits the
  pinned service; expose explicit saved replay and own-photo selection.
- [ ] Implement a crop draft on the original image and explicit run. Keep the
  baseline pinned and display only request-bound completed crop scores/pixels.
  Draft/current candidate and previous completed input remain distinguishable.
- [ ] Implement actual Flowers A/B run from supplied or own bytes, no live
  teacher, stale replay, silently reused prediction or automatic failed retry.
- [ ] Keep old design/evidence, accessible drag/keyboard alternatives, precise
  reference/uncalibrated-score wording and reduced-motion behavior.
- [ ] Run all owned Node tests and syntax checks; return commands/paths and
  source sizes. No actual model invocation; Main performs it after integration.

## Task 3 — bounded private bundle and actual checks (Main)

Files: create a reproducible staging helper under `tools/` and focused tests;
prepare a private `LeafLab-Presenter-Live-20261029` folder outside Git. Copy only
necessary verified private assets/data/evidence, authored UI and manifests;
reuse canonical weights in place. Never overwrite the active review bundle.

- [ ] Inventory/preflight256MiB for bundle, private workspace/results, QA and
  scratch. Write failing staging tests for SHA/source drift, bounds and no
  overwrite; implement/admit the bounded bundle. Keep manifest and source pins.
- [ ] Baseline backend/generated tests before applying integration. Read owner
  handoffs and source diffs. Fix narrow integration issues with tests.
- [ ] Start a fresh private native server in the canonical existing environment,
  existing legacy root and new optional presenter root. Print only port/PID,
  never the instance token/cookie. Preserve old servers and browser workspaces.
- [ ] Use a new browser workspace for this implementation goal. Operate the
  original→free crop→adjusted crop and real Flowers correction/regression route,
  one own-file path, detour return/export and failure/recovery states. Inspect
  actual screenshots; verify real identities, CPU execution and worker closure.
- [ ] Keep bounded receipts and all real submissions accounted for. No automatic
  native resubmission after uncertainty; recover the known request first.

## Task 4 — one combined review and handoff (Main + existing C)

- [ ] Obtain one affected-surface independent internal review after stabilization;
  resolve material findings with focused tests, not repeated owner-wake cycles.
- [ ] Re-run proportional final source/static/serving/browser checks, including
 1280/1440 layouts, keyboard, motion, previous-input retention and export binding.
- [ ] Supply a realistic operated research-investigation script with actual
  actions and about350–400 meaningful words, not165seconds of prescribed pauses.
  Treat five minutes as a rehearsal budget and retain the short saved fallback.
- [ ] Provide a clean Tomato-first handoff with useful per-session inference
  capacity, preserve QA receipts and user states, stop only task-created unused
  QA processes, and remove only redundant task scratch after active-consumer
  checks. Update compact project/contribution/weekly/registry records.
- [ ] Report completed capability, native evidence, residual scientific/device
  limits and any real training need. No new training is expected. Slides follow
  only after the demonstration is usable; no PPT is authored in this change.

## docs/superpowers/plans/2026-10-28-result-first-teaching.md

# A-091 — result-first teaching repair

User authority: “in the meantime, you fix it the way you want first”. Implement
now without another design approval. The delivered expert ZIP remains an
unchanged A-090 review baseline. No training, inference, model download, GPU,
Git publication or alteration of existing user browser work.

## Design decision

Use a result-first workbench, retaining the Flowers typography, ivory/green/lilac
palette, Tomato opening and three connected steps. The previous wiring-only
page is technically explicit but not a useful presentation: the audience cannot
see a measured outcome or know what to discuss. Merely adding more arrows would
not address that. A completely new theme would discard the user's preferences.

Keep the recorded A and B whole-study numbers simultaneously visible, with the
metric, evaluation population, uncertainty and gains/harms. Switching the recipe
operates only the explanation. The measured numbers never move, count up or
become per-image predictions. One historical student capture illustrates the
region; never duplicate it as a teacher photograph. B visibly adds all ten
matching guidance connections; A retains its ten inputs without those targets.
Condense the graph and move exact coordinates/formulas into inspection. Put the
completed-comparison action above the fold and provide a short on-page talk track.

## Implementation and verification

1. Add failing tests for visible, invariant A/B outcomes, metric/population,
   uncertainty, balanced counts, presenter copy and explicit B−A continuation.
2. Reuse existing evidence readers; implement a compact result panel, operated
   guidance and progressive-disclosure inspection. Keep source failure honest.
3. Run focused tests while editing, then one full frontend suite/typecheck and
   isolated production build under the unchanged 10 MiB artifact limit.
4. Use a new browser task space and new read-only local preview. Check the actual
   1280×800 and 1440×900 renders, A/B/region selection, keyboard/reduced motion,
   source failure, Tomato→Teach→Compare, losses/control and notebook return.
5. Existing Member C supplies the milestone's combined independent source,
   interaction and presenter-clarity review. Main verifies findings, updates
   compact project records and hands back a new Tomato-first tab plus talk track.

Acceptance is this bounded implementation and observed browser behavior, not
human presenter approval, physical projection or a claim that a UI switch trained
a model. The skill-derived guidance used here is comparison hierarchy, visible
focus, finite cancellable emphasis and honest loading; mobile-specific suggestions
and a replacement theme are explicitly out of scope.

## docs/superpowers/specs/2026-10-28-teaching-connections-design.md

# A-090 — Show the teaching change, not duplicate photographs

## User-approved correction

The user identified that A-089's two large panes show the same student crop.
Main confirmed both call `picture(selected, ...)`; this is intentional duplicate
illustration, not two authentic teacher/student captures or compared outputs.
Disclosing that fact did not make the composition useful. The user now explicitly
requests implementation with the existing team on **6.1 Sol Max**: show what
changes between A and B, not duplicate photos. This approves Main's preceding
proposal to show the teaching connections and connect them to measured results;
no additional design interview or training is required.

This supersedes A-089's paired-image teaching composition only. Tomato-first
entry, current Flowers theme, comparison data, private read authority and saved
selection schema remain unchanged. Earlier tests/reviews remain historical
bounded checks, not evidence that the user accepted the duplicate-photo design.

## Chosen design and alternatives

Use **one authentic selected student input + an operated guidance diagram**.
Do not replace the duplicated picture with an enlarged copy labelled teacher:
that preserves the original problem and suggests unverified teacher pixels.
Do not show invented teacher score bars or a simulated training curve: those
would need evidence absent from this interface. A static text-only explanation
would be truthful but would not make the requested difference visually apparent.

Within the retained ivory/forest/lilac/terracotta theme:

1. Ask plainly **what view-matched teaching adds**. Keep A/B buttons and the
   ten-view selector near the opening. Identify this as a method illustration
   using historical B/17 student captures, not a live fit or paired A/B image result.
2. Keep one large real student capture with its index, 224×224 input identity
   and recorded coordinates. Thumbnail selection is allowed; no large teacher
   photograph or teacher-illustration image is rendered.
3. Keep the **global teacher target → final fused student answer** path visible
   and semantically identical in A and B. It does not terminate at each view.
4. Show the ten student inputs, overview 0 and details 1–9. In A, explicitly
   state **no individual-view teacher targets**. In B, add **ten corresponding
   target-to-view connections**, one for every index. These are symbolic guidance
   connections, not measured teacher outputs; targets need not have different
   numeric distributions. A single global bus must not imply one target copied
   indiscriminately to all views.
5. Selecting a view links its authentic capture, bounds and diagram index.
   Switching A/B leaves those pixels unchanged and changes the additional
   guidance, not a prediction, checkpoint or test score. A finite connection
   reveal/emphasis gives that state change a visible payoff; no training progress,
   endless activity, count-up values or queued delayed effects.
6. Keep a compact completed-study cue or explicit action to inspect the saved
   **A/B** comparison. If numbers appear, show fixed A/B macro recall together,
   not a score changing in response to the switch. Main binds this action to
   B−A even when the comparison tool was previously left on another contrast.

Exact loss notation remains available in method/source details:
A `0.75 H + 0.25 K(global → fused)`; B adds `0.25 V` across all ten views.
Both keep supervised learning and global distillation; B adds matched-view
distillation. No new difference in student deployment architecture is claimed.
The [bounded method note](../demo-iterations/2026-10-28_teaching_and_field_guide.md#teaching_connections_method_20261028md--a-090--teaching-connections-method-and-claim-boundary)
clarifies that V is averaged over ten individual-view logits, not ten separate
unaveraged 0.25 additions. Global-target preprocessing was historical center
crop: no verified full-frame teacher photograph or equality with aligned view0
is implied. Keep hard-label learning retained in both; fusion is overview plus
pooled-detail probabilities, not ten equal teacher votes.

## State, data and error contract

- Preserve `TeachingSelection={recipe:'A'|'B';viewIndex:number}`, default A/5,
  component props, v1 observations and private pinned reader unchanged.
- The historical capture is not an official-test image or a sample of a newly
  selected high-performing class. Never substitute another photo if admission fails.
- The existing reader's timeout/abort, last-admitted recovery, image-failure
  handling, source hash and no-live-session authority remain in force.
- Maintain filmstrip/picker keyboard controls, selected index and exact note
  restoration. New notes describe guidance, not a teacher picture; old notes
  remain readable and restore the same recipe/index without migration.
- Continue uses a pure `teachingComparisonSelection` helper: choose `b-a`, keep
  class/order/scrub and keep recordId only if it already belongs to B−A. Existing
  saved notes are never edited; global Compare navigation still resumes its
  current independent selection.
- All 102 comparison classes, four recipe means, gains, harms and unresolved
  C−D interval stay unchanged. This page does not establish the pairing mechanism.

## Ownership and acceptance

Main owns this spec/plan, the explicit A/B result-link callback and tests,
isolated build/runtime, real-browser acceptance and compact final records.
Existing A owns only `FlowersTeaching.tsx`, `teaching.css` and their focused
tests. Existing B supplies a short read-only method/claim note; no second model
or VLM is introduced. C and Presentation each receive one stabilized bounded
review: source/compatibility and actual explanatory usefulness respectively.
All substantive requests use `gpt-6.1-sol` / `max`, Standard/default tier;
no new/replacement team or settings-only wake.

Write failing regressions before source changes. They must reject the old
teacher-image duplicate, require the invariant global route and ten B-only
connections, preserve real input/geometry under both modes and maintain recovery,
keyboard/notes/motion. Main's navigation regression must reject a C−D continuation
and incompatible record pin. Finish with one inclusive frontend/typecheck/build
gate, then actual 1280/1440 desktop interaction and screenshot inspection.

The browser must show a clear answer to “what changed?”: one global lesson stays;
B adds a corresponding lesson to each input. Merely labelling a duplicate or
adding decorative motion is a rejection, even with passing code tests. Check
all ten connections, unchanged photo/result values, selected-view linkage,
explicit B−A continuation, exact notes/refresh, recovery and reduced motion.

Protect user-owned spaces 6/11/12/13/14 and existing runtimes/unsaved results.
Use a new isolated preview; do not overwrite the build at62610. Reuse canonical
dependencies/assets. A **32 MiB additional-write estimate** passed storage
admission. Retain the 10 MiB static cap; no new assets, dependencies, raw arrays,
model loads, extraction, inference, training, provider/SSH action or Git publication.

Rubric: faithful research explanation, implementation, reproducibility and
demo/viva usability. Internal AI reviews are not human/scientific/institutional
approval. Native zoom, physical projection and full assistive-technology/human
rehearsal remain separate. Self-review: the correction fixes the rejected
composition without changing the scientific result or broadening the project.

## docs/superpowers/plans/2026-10-28-teaching-connections.md

# A-090 Teaching Connections Implementation Plan

> Execute with the existing registered project team and
> `superpowers:executing-plans`; do not create replacement temporary agents.
> Use test-driven-development for each behavior change.

**Goal:** Make A/B guidance visibly different without duplicated teacher photos.

**Architecture:** Replace only the teaching instrument's presentation, preserving
its controlled selection and private retained reader. A symbolic graph changes
guidance edges; actual input data and all measured study values remain fixed.

**Tech stack:** Existing React/TypeScript, scoped native CSS/SVG/Web Animations,
Node tests, read-only local service and actual desktop browser.

## Global constraints

Follow [approved design](../specs/2026-10-28-teaching-connections-design.md).
No training/inference/assets/dependency download, authority weakening, Git
stage/commit/push/merge, provider action or modification of existing user builds.
Keep Tomato first, Flowers theme, all result/negative/control evidence and v1 notes.
32 MiB storage preflight passed. Existing worktree is already isolated; reuse
installed canonical dependencies, not a new worktree/environment.

## 1 — B: bounded method support, parallel with implementation

- [x] Read existing textual A/B method/claim records and current teaching source.
  Write only `docs/TEACHING_CONNECTIONS_METHOD_20261028.md`: global-to-fused in
  both, B's ten corresponding targets, safe symbolic labels, absent per-view
  teacher outputs/captures, fixed result cue and limits. No scientific replay.

## 2 — A: replace the rejected composition

**Owned files:** `apps/contact/src/light-table/FlowersTeaching.tsx`,
`teaching.css`, `apps/contact/tests/flowers-teaching.test.tsx`.

**Interface unchanged:** `TeachingSelection`, `DEFAULT_TEACHING`,
`FlowersTeaching`, `FlowersTeachingBody`, existing common props and callbacks.
Keep `loadTeachingExample`/the source pin unchanged.

- [x] Add failing controlled-view assertions before source changes. Example:
  ```ts
  const a = nodes(FlowersTeachingBody({...props('A'), example}));
  const b = nodes(FlowersTeachingBody({...props('B'), example}));
  assert.equal(a.filter(n => n.props['data-teaching-photo']==='teacher-illustration').length,0);
  assert.equal(a.filter(n => n.props['data-teaching-photo']==='student').length,1);
  assert.equal(a.filter(n => n.props['data-teaching-target-view']!==undefined).length,0);
  assert.deepEqual(b.filter(n => n.props['data-teaching-target-view']!==undefined)
    .map(n => n.props['data-teaching-target-view']),[0,1,2,3,4,5,6,7,8,9]);
  ```
  Keep the global path assertions in both, immutable input/source identity,
  recorded geometry, controlled callbacks and all existing admission/recovery tests.
- [x] Run focused tests and record expected RED failures, not module/setup errors.
  Replace the teacher image with a labelled method diagram: shared global path,
  ten student views, A's absent per-view targets, B's corresponding target chips
  and connections. Never plot fabricated target probabilities. One real selected
  input plus thumbnails; no second large photo disguised as teacher evidence.
- [x] Keep source/notation, exact observation identity, keyboard, bounded
  recovery and finite/cancelled/reduced-motion behavior. Update note wording to
  describe schematic guidance, not duplicated teacher pixels. Style within the
  current theme and first-fold desktop budget; prune obsolete paired-card CSS.
- [x] Run focused GREEN and typecheck. Return exact files, RED→GREEN, remaining
  limits and next Main handoff; no own full-suite/build/browser/commit cycle.

## 3 — Main: bind the result action to its actual A/B study

**Files:** `apps/contact/src/light-table/LightTable.tsx` and
`apps/contact/tests/light-table-shell.test.ts`.

- [x] Preserve the fresh baseline. Write failing tests for the pure helper:
  ```ts
  assert.deepEqual(teachingComparisonSelection({contrast:'c-d',classId:20,
    recordId:'c-d:29:6801',order:'change',scrub:50}),
    {contrast:'b-a',classId:20,order:'change',scrub:50});
  assert.equal(teachingComparisonSelection({contrast:'b-a',classId:2,
    recordId:'b-a:17:6622'}).recordId,'b-a:17:6622');
  ```
- [x] Implement and use the helper only for the explicit result action:
  ```ts
  export function teachingComparisonSelection(s:FlowersSelection):FlowersSelection {
    const {recordId,...rest}=s;
    return {...rest,contrast:'b-a',...(s.contrast==='b-a'&&recordId?{recordId}:{})};
  }
  // onContinue: store.select('flowers', cleanSelection(teachingComparisonSelection(flowers)));
  //             go('flowers');
  ```
  Header Compare navigation and existing observations remain untouched.
- [x] Run focused GREEN, integrate A/B and inspect for incorrect method claims.

## 4 — Main + existing C/Presentation: proportional final gate

- [x] One inclusive frontend suite, `tsc --noEmit`, isolated Vite build and
  existing manifest writer; static cap unchanged. Preserve current62610 build.
- [x] New private read-only preview and one new browser task space. Exercise
  Tomato → Teach, A/B and all view indices, one large real input/no teacher image,
  shared global route/ten B-only connections, unchanged source, explicit B−A
  continuation from C−D, class loss/zero/control, notes/refresh/recovery/motion.
  Inspect actual 1280/1440 images and wording; no opaque overlays or hidden action.
- [x] One combined review each: C source/compatibility, Presentation actual
  comprehension. Reject a technically labelled but still content-free screen.
  Resolve material findings without reopening experiments or a routine review loop.
- [x] Verify the served final build, GET-only/no-model runtime and once-only
  fresh Tomato-first browser handback. Preserve all user-owned tabs/results.
- [x] Update compact status/next/contribution/weekly/registry/demo/QA records,
  retain only useful QA/build evidence and remove the task-owned dependency link.
  Report the actual preview and checks; human rehearsal/publication stay separate.

## docs/superpowers/specs/2026-10-28-teaching-trial-design.md

# A-089 — Teaching Trial integration

**28 October — presentation supersession:** The user rejected the duplicate
teacher/student photo composition. [A-090](2026-10-28-teaching-connections-design.md)
replaces that layout with one authentic input and an explicit guidance diagram;
the rest of this approved source/state/scientific contract remains historical
context, not permission to preserve the rejected paired-image design.

## Approved scope

The user approved Main's review recommendation with “Do it with the existing
team on 6.1 Sol Max.” The reviewed reference is
`/Users/virayatta/Downloads/LeafLab_Teaching_Trial_2026-10-28.zip`.
Its 181 members / 18,138,140 uncompressed bytes and 180 payload manifest hashes
were verified; the eight source-fidelity assertion groups passed read-only.
Main sampled Inspect → Teach → Compare, losing/zero classes, the C−D control,
keyboard switching, record return and refresh recovery in a separate preview.
That review is not native integration, a new model result or human acceptance.

Integrate its useful interactions into the existing Flowers-themed desktop
Light Table. Keep Tomato first, all four recipe means, the historical research
routes, existing observations and strict retained-result admission. Do not
replace the app with the standalone prototype or import another evidence tree.

## Connected journey

1. **Inspect / Tomato:** retain original-versus-crop docking, six recorded
   outcomes, ten captured inputs and the paired class-score table. A small
   optional expectation/reveal interaction may precede the selected answer;
   “Reveal without guessing” must remain available. Existing saved scores and
   whole-photo/crop-truth limitations stay explicit.
2. **Teach / Flowers:** a new `teaching` instrument explains the fixed A/B
   difference with actual historical student captures. The global teacher
   target supervises the final fused answer in both A and B. B adds matching
   teacher targets for all ten individual student views. Switching A/B operates
   an illustration, not training or a checkpoint swap. Teacher-side pictures
   reuse a clearly labelled region illustration: actual teacher captures are
   unavailable. Selecting a view links both cards and its recorded geometry.
3. **Compare / Flowers:** retain the A-088 big scores and four-recipe overview.
   Add source-stable sorting and a before/after visual scrubber to the complete
   102-class map. Numeric endpoints, deltas, membership, intervals and outcomes
   never interpolate. Intermediate meter positions are explicitly a visual
   transition, not an intermediate measurement or model.

Background sensitivity remains optional, accessible without blocking this path.
Old `tool=flowers` links continue to open the completed comparison. A fresh
entry remains `tool=microscope`. `tool=teaching` joins the same shell and
session-storage schema; old observations do not migrate or disappear.

## Visual and interaction contract

Use the existing ivory/forest/lilac/terracotta tokens and editorial typography.
Enlarge the teaching images and explanatory text relative to the reviewed
prototype for a desktop presentation. The added matching connection should be
visibly active in B, while the global connection stays present in both modes.
Use finite, cancellable correspondence/reorder effects; no endless particle
loops, fake progress, count-up results, simulated learning or queued replays.
System and manual reduced-motion modes retain identical final information.
Selections are keyboard-operable; deep inspection returns context and focus.

## Source and scientific contract

- Reuse `walk/assets.ts` retained admission and its existing pinned Flowers
  payload through a private display session; never touch a user's live session.
- Reuse `flowers-data.ts` exact class counts and the authenticated read-only
  summary/record service. No new experiment, extraction, download or inference.
- A: `0.75 H + 0.25 K(global → fused)`; B adds `0.25 V` for ten views.
  C additionally uses relative-view teaching; D scrambles only relative pairs,
  while retaining matched-view supervision. Keep the contrasts distinct.
- Main B−A mean macro recall remains 86.82% → 91.21%, +4.40 pp; 1,182
  corrections / 417 regressions across 18,447 seed–photo outcomes on the same
  6,149 official-test photographs, not 18,447 independent photographs.
- Keep all 102 classes and seeds 17/29/43; class 2 loses, class 20 has one
  correction and one regression despite zero mean change. Guided examples,
  if used, are named illustrations, not random or representative samples.
- C−D remains unresolved: its 98.75% paired interval crosses zero. Adaptive
  requirements and the latest negative feature-transfer result stay available
  as separate evidence; no promotion, hidden failure or pooled leaderboard.
- No substitute official-test flower photographs, per-tile predictions,
  teacher pixels, saliency, calibrated confidence or biological diagnosis.

## Ownership and boundaries

Main owns coordination, shell/state/routes, Tomato reveal, build/browser and
final records. Existing A owns the new teaching instrument and its tests;
existing B owns comparison sorting/scrubbing and its tests. Existing C and
Presentation receive one stabilized combined review each, not repeated routine
wakes. All substantive assignments request `gpt-6.1-sol`, `max`, Standard/default
tier; no replacement agents, settings-only wake or speed override is needed.

No training, model work, paid service, GPU/provider/SSH action, publication,
Git commit/push/merge, dependency installation or scientific payload mutation.
The existing dirty worktree and all user-owned demo tabs/servers are protected.
Reuse installed dependencies; 64 MiB bounded storage preflight passed before
source/build/screenshots. Avoid extracting or copying the expert ZIP's assets.

## Acceptance

- Tests first for each new behavior, then focused owner checks and one fresh
  integrated frontend/typecheck/build gate. Preserve old-state compatibility.
- Actual isolated browser: Tomato default → optional reveal → Teach A/B and
  input selection → Compare four contrasts → loss/zero classes → exact record
  return → observation export/restore → refresh, keyboard and reduced motion.
- Inspect 1280/1440 desktop composition, actual images, focus, no opaque hover
  overlays, no unintended POST/model requests and no scientific value motion.
- Report real limits: full assistive-technology/projector/human rehearsal and
  exact official-test photo recovery are not cleared by code/browser checks.

Rubric impact: implementation, research explanation, reproducibility, demo/viva
and academic integrity. Scientific performance claims remain unchanged.

Self-review: the feature is a coherent presentation increment, not another
theme redesign. New tool state is additive, assets remain canonical, all four
recipes and negative/control evidence remain inspectable. No design decision
requires new training.

## docs/superpowers/plans/2026-10-28-teaching-trial.md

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

## docs/superpowers/plans/2026-10-28-visible-teaching-selection.md

# Visible Teaching Selection Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for this bounded repair in the existing isolated checkout. Main implements and browser-tests; the existing evaluation owner provides the combined milestone review.

**Goal:** Every teaching-input choice has an immediately visible consequence beside the control.

**Architecture:** Keep the controlled recipe/view selection and frozen results. Put the ten input choices, a large authentic capture and its recorded coordinate frame inside one native dialog. Main-page input controls open that viewer; A/B continues changing the symbolic teaching connections. Native modal focus and explicit return preserve the originating page and notebook.

**Tech Stack:** Existing React 19, TypeScript, scoped CSS, node:test, Ego browser. No dependency installation.

## Global Constraints

- Keep Tomato default and the current Flowers theme. No model inference, training, teacher extraction, invented per-view outputs or study changes.
- Preserve existing dirty work, all user browser spaces and unsaved notebooks. Do not commit, push or replace the served A-091 preview.
- Keep the 10 MiB build cap and storage protections; reuse dependencies by a temporary symlink. Preflight passed with N = 25,165,824 bytes.
- UI-only open/closed state is ephemeral; exact recipe/view selection stays in the existing store.

### Task 1: Test and implement visible selection

**Files:** `apps/contact/src/light-table/FlowersTeaching.tsx`, `teaching.css`, `LightTable.tsx`; `apps/contact/tests/flowers-teaching.test.tsx`, new `teaching-inspector.test.tsx`.

**Interfaces:** Existing `TeachingSelection` remains unchanged. Body receives optional `inspectorRef`, `onInspect(opener?: HTMLElement)` and `onCloseInspector()`; the wrapper owns native dialog lifecycle. Main-page selection calls both `onChange({...selection, viewIndex})` and `onInspect(opener)`. Dialog choices call only `onChange` and keep keyboard focus on the chosen tile.

- [x] Write regressions: opening and diagram controls request the viewer; all ten views expose matching image URI, index and bounds there; no fabricated outputs; invalid/unavailable source stays explicit; global chapter shortcuts ignore an open dialog.
- [x] Run `node --import tsx --test tests/teaching-inspector.test.tsx` and observe missing-inspector failures before source edits.
- [x] Replace the disconnected picker/strip with the focused viewer. Use `<dialog aria-labelledby="teaching-inspector-title">`, `showModal()`, explicit close and cancelled Escape handling. Return focus to the opening control. Keep exactly one actual selected image in the main method illustration and one enlarged inspection image, never a fake teacher image.
- [x] Size the viewer so the picture, location and ten options fit together at 1280×800. Use existing ivory/forest/lilac tokens, object-fit contain, visible pressed/focus states and no queued or infinite animation. Keep unavailable/retry state visible inside the viewer.
- [x] Run focused teaching tests/typecheck, then build with the unchanged manifest cap.

### Task 2: Verify and hand off

**Files:** New isolated preview outside Git, `docs/VISIBLE_TEACHING_SELECTION_QA_20261028.md`, existing-owner review, compact project records.

- [x] In one new browser test space, exercise every input choice, A/B, keyboard selection, Escape/focus return, diagram-to-viewer selection, reduced motion, source/image failure and no global navigation behind the dialog. Inspect rendered screenshots at desktop sizes.
- [x] Verify fixed metrics, notebook exact return and Teach → Compare → Tomato flow; no model modules or write requests in the read-only preview.
- [x] Obtain one combined review from existing Member C on 6.1 Sol Max. Repair findings within this milestone. Final ACCEPT C0/I0/M0; Main's native Tab finding was corrected and checked within the same milestone.
- [x] Run one final proportional suite/typecheck/build after stabilization. Record exact checks and limitations, update five project records, remove only the temporary dependency symlink, retain the new result page for the user. No Git integration or new expert ZIP is requested. See `docs/VISIBLE_TEACHING_SELECTION_QA_20261028.md` for 956 passes, final served-byte proof and actual browser handback.

## docs/superpowers/specs/2026-10-29-connected-demo-design.md

# Connected image workbench — approved continuation

The user asks to finish Tomato → Flowers → Pull apart, keep the existing
Flowers theme, operate the complete browser flow and leave the PPT for later.
This is a bounded continuation of the accepted image workbench, not a redesign
or a new scientific experiment. Main owns integration and browser operation;
existing B gives a bounded read-only flow review and existing C performs one
combined review after stabilization. No replacement team is created.

## Interaction

- One three-stop navigation replaces the two-task navigation: Tomato, Flowers,
  Pull apart. Tomato remains the initial selection. Pull apart is unavailable
  until that exact Flowers photo has a revealed saved comparison or a current
  completed native pair. No navigation submits a model job.
- After a completed Tomato crop, a short handoff explains the research change:
  Tomato varies pixels with one frozen model; Flowers keeps its photograph
  fixed and compares two differently taught students. Its button explicitly
  continues in saved replay or local controls. Both tasks retain their own
  photograph, crop, completed outputs and mode history; the button changes no
  model weights or result binding.
- A paired Flowers result leads directly to Pull apart. Whole / Nine details /
  Together remain three discrete measured vectors, never a blend slider.
  Short image/card entry transitions explain the change; no animated numbers,
  fake inference progress, queue of old animations or tile attention is added.
- Loading a stored branch receipt is visibly loading, not a claim that measured
  results are absent. Missing and failed receipts remain unscored and keep the
  return route. New native inputs never borrow saved results.
- Keyboard traversal reaches the same three enabled stops. Reduced motion
  preserves the final content with no spatial animation. Study detours and task
  returns preserve the selected photo and branch.

## Runtime and scientific boundaries

Keep the running native server, its 16-command allowance, five existing commands,
all prior results and protected browser workspaces. Add a versioned UI entry and
small modules to its existing manifest; do not restart, clone model assets or
overwrite old served UI files. The original entry remains usable. Browser QA
uses a new owned workspace and exact saved receipts; zero additional native
inference is needed for navigation/effects verification.

No training, teacher extraction, GPU, model acquisition, protocol/threshold,
reported value, existing scientific result or PPT mutation is authorized here.
Tomato crop truth remains unknown; Flowers gains, harms and selected-example
limits remain visible. This supports implementation, reproducibility and
technical-communication rubric criteria, not scientific novelty or human
acceptance. Physical projection and timed human rehearsal remain separate.

## Acceptance

Automated generated tests first, then actual desktop browser operation of the
Tomato saved original/crop → Flowers correction → all three branch modes →
regression → whole-study detour → exact return. Test keyboard/pointer,
reduced-motion, missing receipt and both 1280×800 and 1440×900 layouts. Inspect
screenshots, network activity and returned values; do not stop at code tests.

## docs/superpowers/plans/2026-10-29-connected-demo.md

# Connected demo implementation plan

> Execute inline with superpowers:executing-plans in the existing isolated
> worktree. Persistent owners only; no new team or unrelated PPT work.

**Goal:** Make the accepted three-part image demo read as one operated experiment.

**Architecture:** Pure journey policy/rendering module, narrow app hooks and
additive theme CSS. Preserve PresenterSession and NativeClient ownership. A
once-only versioned static overlay uses the running server and unchanged job
budget; it does not replace old UI/assets/results or start another server.

**Tech stack:** Existing vanilla modules, Node tests, Python static manifest
helper and Ego desktop browser. No installs or ML work.

## Constraints

The accompanying connected-demo design governs this continuation. Keep Tomato
default, exact results, unknown truth, serial job ownership, the 16-command
allowance, reduced motion, old tabs/results and the Flowers theme. No training,
teacher/GPU/provider/model/data acquisition, PPT or Git-publication action.

## 1. Journey and measured-state presentation

- [x] Add failing generated tests in `apps/presenter/tests/journey.test.mjs` for
  three stops, locked branches, enabled keyboard traversal and explicit replay
  versus native handoff copy. Verify failure before implementation.
- [x] Add `apps/presenter/journey.mjs` exporting `renderJourneyTabs(options)`,
  `renderJourneyHandoff(options)` and `nextJourneyStep(current, key, available)`.
  Inputs are task, branchOpen, canPullApart, completed and replay; returns are
  HTML or an enabled stop key, never a request or scientific result.
- [x] Wire the module into `app.js` and `index.html`, and add `journey.css` using
  existing tokens. Extend the generated controller test for handoff/preservation.
- [x] Add a failing loading-state regression to `ten-view.test.mjs`; expose a
  loading context in `app.js` and render a truthful non-scored state in
  `ten-view.mjs`. Animate only newly inserted board/card content via CSS.
- [x] Run the affected Node suite and inspect source changes for result/mode
  binding, cancelled gestures, focus and reduced-motion behavior.

## 2. Existing-server release and actual browser acceptance

- [x] Add generated tests and a narrow `tools/stage_presenter_journey.py` helper:
  prepare new UI member bytes, refuse existing release paths, preserve every
  original manifest row, write new files before atomically extending the
  manifest, read back only new members. Never touch model, job or retained data.
- [x] Run affected Python/static tests and storage admission. Publish one
  versioned entry on the current server; retain its exact original manifest as
  small rollback evidence. Verify new paths/bytes/MIME and same process/budget.
- [x] Open one new Ego workspace. Operate the complete saved flow and branch
  controls, correction/regression, study return, missing/loading receipt,
  keyboard and reduced motion; inspect both desktop sizes and network evidence.
- [x] Obtain one combined review from existing C, fix actionable findings with
  focused tests, then record final evidence, attribution, limits and handoff.
  Keep the final useful demo page and all earlier user work untouched.

Final:57Node/72affectedPython, actual saved browser flow and both desktop sizes.
C accepted C0/I0/M2; Main closed both Minor notes with targeted browser proof.
Final entry `/presenter/connected-v4.html`; original server/results and PPT unchanged.

## docs/superpowers/specs/2026-10-29-demo-additions-and-presentation-design.md

# Demo additions handoff and presentation design

## Approved direction

The user accepted the live presenter workbench and explicitly asked to keep it,
commission additional ideas from their own expert, then begin the presentation.
The current image workbench and its operating servers/results remain unchanged.
The expert package is an additive commission, not permission to replace the app.

The presentation follows the supplied40-page concept structure:34 main pages
and six backups, three presenters,110 words/minute,23 minutes including the
five-minute operated demonstration and one minute of handovers. The demo uses
the actual frozen CPU students, rather than padding six retained reveals.

## Alternatives and selection

1. Selected: a compact source/evidence/prototype ZIP for new tools, followed by
   an editable presentation following the existing slide concepts and theme.
2. A second whole-app redesign would discard accepted work and is out of scope.
3. Waiting for another expert before beginning slides would ignore the user's
   explicit request to proceed with the presentation now.

The expert may propose new tools, models or training with resources/evaluation.
No new training, extraction, downloads, rentals or provider action is executed.
No private weights, runtime, workspace database, auth record or Git history goes
into the package. One ZIP is written directly, without an expanded bulk copy.

## Source boundaries

Use the verified254-file presenter/evidence subset, current source and six actual
native result receipts. Clearly distinguish captured CPU examples, previously
exposed photographs and the completed6,149-photo/three-seed Flowers test.
Retain Tomato5/10 public-photo limitation, regressions, the unresolved C-D control,
adaptive failures and negative feature-transfer result. Never generate research
photographs or use invented scores, attention, diagnoses or gains.

The local40-page ZIP is incomplete. Recover only complete local entries that
pass their recorded length and CRC. Use readable per-page specifications,
the valid contact sheet and available individual reference boards; disclose
missing original members instead of claiming a fully verified source archive.
Author native editable text, tables/charts and explanatory diagrams. Authentic
photos remain original pixels; generated concepts remain design references.

## Delivery and validation

Create the expert ZIP and a short send-with-ZIP prompt under Downloads; validate
every member/size/SHA/strict JSON, safe paths, prohibited contents and images.
Keep its source in repository documentation. Deliver this before authoring slides.
Use the presentation skill's destination routing. Start with the accepted visual
language and40-page source order. If the connected presentation destination is
unavailable, use its permitted local PPTX fallback. Render every authored slide,
check readability and research values, preserve editable evidence and add speaker
notes/source citations. Rehearsal and projector checks remain human gates.

No app files, existing servers, user browser spaces, model results or Git remotes
change for this request. No automatic commit or push is included.

## docs/superpowers/plans/2026-10-29-demo-additions-and-presentation.md

# Demo additions and presentation implementation plan

> **For agentic workers:** Execute inline using superpowers:executing-plans. No new team or replacement agents are needed for this bounded document/artifact task.

**Goal:** Deliver the user's expert commission, then start the source-backed editable LeafLab presentation without changing the accepted demo.

**Architecture:** Reuse the admitted private presenter/evidence subset and current text source in one directly written ZIP. Recover valid slide-specification members from the incomplete source ZIP, then author the presentation through the selected presentation workflow.

**Tech Stack:** Standard-library ZIP/CRC/SHA verification, existing Pillow for image decode, existing presentation artifact runtime. No ML execution or new dependencies.

## Global constraints

- Preserve the current demo, all unique results and user browser spaces.
- Keep Tomato default and the Flowers theme. Additions are proposals only.
- No training, teacher extraction, rentals, provider operations or publication.
- No weights, full datasets, private runtime/workspace/auth files or Git history.
- One directly written expert ZIP. Refuse existing output paths.
-40 total presentation pages:34 main and six backup.23-minute proposed route,
  three members,110wpm, five-minute demo and one-minute handover buffer.

## Task1 Expert commission

- [x] Write `docs/expert_additions/2026-10-29/00_EXPERT_PROMPT.md` and concise prompt.
- [x] Document current live/replay capabilities, scientific boundaries, research
  usefulness, optional addition ideas and expected expert deliverables.
- [x] Reuse original source/assets/receipts and selected actual screenshots;
  explicitly distinguish screenshots from generated concepts.
- [x] Build one source-pinned ZIP in Downloads. Verify every member and image,
  archive/member counts, strict JSON, safe paths and prohibited-content scan.
- [x] Give the user the verified package link while presentation work starts.

## Task2 Presentation source and first draft

- [x] Read all40 surviving per-page specifications and the original source
  bindings. Verify every recovered entry by length/CRC before using it.
- [x] Compare the contact sheet and available individual source boards. Keep
  the accepted editorial ivory/forest/lilac design and coherent slide order.
- [x] Recover only required small source documents/reference images outside Git.
- [x] Create the routed presentation destination, author the cover first, then
  small slide batches with native editable text and evidence. Keep the workbench
  implementation/current crop results distinct from benchmark findings.
- [x] Add speaker notes and revise the demo cue to actual crop/pair operations.

## Task3 Verification and handoff

- [x] Render and inspect every authored slide, repair overflow/data issues and
  verify slide count, timing budgets, source identities and editable evidence.
- [x] File fallback not needed: saved Spaces authoring succeeded. No local PPTX
  export or file-finalizer claim was made.
- [x] Record honest progress/limits; keep original app running for the user.
- [x] Deliver the expert ZIP/prompt and presentation draft. Do not claim native
  PowerPoint/projector/human rehearsal checks that were not performed.

## docs/superpowers/specs/2026-10-29-pull-apart-answer-design.md

# Pull apart the answer: accepted expert addition

The user supplied the connected expert prototype and asked to work on it before
finishing the presentation. Adopt the recommended optional instrument, rather
than replacing the accepted workbench or implementing the two proposed pilots.

After the current Flowers A17/B17 comparison completes, **Pull apart the answer**
opens at Together. Dragging the photograph, labelled buttons and arrow keys
select Whole, Nine details or Together. Each state displays the corresponding
completed probability vector and its actual captured inputs. The nine details
feed one pooled output, not nine invented tile predictions. Fusion stays the
recorded equal average. No request is made by dragging or opening the tool.

Tomato remains the default. The normal crop workflow, student comparison, tray,
source inspection, study drawer and exact return remain available. Photograph74
is the correction, photograph4 the regression. A supplied photograph254 without
a branch receipt gets a truthful unavailable state. Own uploads keep unknown
reference truth, including bytes equal to a known supplied photograph.

Use the existing NativeClient and PresenterSession admission/current-result
checks. Validate request/photo/model identities, 102-class vectors, branch
logits, fusion and ten equal A/B captures. Saved receipts additionally require
their exact SHA. A failure never substitutes a different example or new run.

Stage a new immutable private bundle and private native workspace. Do not patch
the user's running60896 app or touch its tabs/unsaved outputs. Reuse unchanged
assets and frozen actual receipts via verified links rather than copying models
or duplicating image caches. Preserve the native static reader and sixteen-job
cap. The explicit extension UI bound is16MiB, retained sources32MiB, each file
16MiB. No backend/model change, training, teacher extraction or rental is needed.

Verify generated contracts before adoption, affected Python/Node tests, exact
static serving, actual supplied and own-photo native results, no additional
POST during branch selection, stale/invalid/missing data, explicit replay,
keyboard/drag/reduced motion and two desktop viewports in one new owned browser
workspace. Do not claim human/projector validation. Update the five-minute demo
script by replacing the second Tomato crop iteration, not expanding the talk.

## docs/superpowers/plans/2026-10-29-pull-apart-answer.md

# Pull apart the answer implementation plan

> **For agentic workers:** Execute inline with superpowers:executing-plans. Reuse the supplied reviewed prototype; no new agents or unrelated redesign are needed.

**Goal:** Integrate and browser-verify the expert's optional branch instrument, preserving the accepted live demo.

**Architecture:** Reuse expert ten-view modules and narrowly scoped app hooks after independent contract tests. Consume existing native results or two exact prior CPU receipts. A bounded extension staging helper reuses immutable assets without copying weights or touching the old serving bundle.

**Tech Stack:** Existing vanilla JS, Node test runner, Python staging/native app, Ego browser. No installs or new ML protocol.

## Constraints

- The design in `docs/superpowers/specs/2026-10-29-pull-apart-answer-design.md` governs this change.
- Preserve Tomato-first/Flowers theme, current request ownership, old app/server/tabs and all unique results.
- No training, new teacher targets, GPU/provider action, implicit saved fallback or per-tile scores.
- Three discrete measured vectors, fixed50/50 fusion, own-photo truth unknown.
- UI16MiB / retained32MiB / per-file16MiB bounds and existing16 native-command cap stay enforced.

## Task1 Contract and additive UI

- [x] Add generated Node contracts for branch validation, fixed fusion, all input/capture identities, unknown labels, missing data and three displayed states. Verify RED against absent modules.
- [x] Independently inspect source delta; adopt only `apps/presenter/ten-view-data.mjs`, `ten-view.mjs`, `ten-view.css`, and narrow changes to `app.js`/`index.html` using apply_patch.
- [x] Run new contracts and existing presenter suite. Repair only proven gaps with regressions.48Node passed; internal code review has no C/I/M findings.

## Task2 Private admission

- [x] Add generated tests for `tools/stage_presenter_extension.py`: exact receipt hashes,16MiB bound, source drift, existing destination refusal and immutable deduplication. Verify RED.
- [x] Implement the wrapper around existing `prepare()`, adding only two pinned receipt paths before recalculating the same static manifest. Reuse frozen bytes with independent single-link APFS copy-on-write clones, not hardlinks; preserve source manifests and write a separate extension receipt. The initial hardlink/native-reader mismatch was repaired once with regression tests and an exact byte/identity proof; never repeat it.
- [x] Run affected Python tests/storage guard; stage once to a new private directory and start one new bounded native server, preserving the old server.62affected Python passed.

## Task3 Browser and native validation

- [x] Create one new browser test workspace. Operate Tomato and Flowers, the correction/regression, three branch states by drag/buttons/keys, study return, source/export and reduced motion.
- [x] Verify at least one actual supplied-image pair and one own-photo pair with the existing local weights. Confirm all exact vectors/captures and no new POST for branch operations; retain own-photo unknown truth.
- [x] Check missing/failed saved receipt, changed/invalid photo, stale binding and known-ID recovery without duplicate submission.
- [x] Inspect1280×800 and1440×900 screenshots/layout; record exact fresh results and boundaries. Five commands/eight student forwards;259 served files/80 capture checks; clean Tomato/native release. Space26 is now user-owned and must not be reclaimed.

## Task4 Presentation continuation

- [x] Update the demo script/slide32 notes with the verified instrument and keep the23-minute budget.439spoken demo words,300-second budget including operations, not a measured rehearsal.
- [x] Complete `2026-10-29-exact-expert-slide-fidelity.md` in the same saved Page. All forty original/output pages individually inspected; IDs/notes/34+6 and original artwork verified. [Final presentation handoff](../presentation_reviews_and_qa.md#docsexact_expert_presentation_qa_20261029md). Retire the task follow-up only after verified final delivery, not at the first draft.

## docs/superpowers/plans/2026-10-30-ambitious-demo-expert-pack.md

# Ambitious demo expert pack implementation plan

> Execute inline; existing persistent Presentation owner supplies one bounded
> combined brief review. No temporary replacement agents or app changes.

**Goal:** Deliver one complete, model-free expert ZIP which commissions a
substantial10–12-minute research demo and a separate five-minute presentation cut.

**Architecture:** New authored commission documents plus manifest-verified
canonical current UI/assets, frozen evidence and50-slide presentation. Write
one ZIP directly without an expanded duplicate tree. Include a standard-library
loopback read-only preview, verification script, current source/tests and exact
provenance. Preserve all running demos, PPT, models, jobs and user work.

**Tech Stack:** Markdown, Python standard library/zipfile, existing Pillow only
for archive image verification, current browser via Ego for the final preview.

## Constraints and admission

128MiB total additional material-write allowance passed storage_guard, with
25GiB reserve and Git<=1GiB unchanged. No weights/features/datasets/caches,
credentials, Git history, dependencies, remote calls, native inference, training,
GPU, product redesign, PPT mutation, commit or push. Reuse current sources.

## Checklist

- [x] Inspect current source/asset manifests, previous portable packaging,50-slide
  story/scripts and latest user requirements. Record10–12-minute main target,
  meaningful depth after first click and5-minute cut explicitly.
- [x] Author ten expert commission/context/acceptance Markdown documents,
  including latest human creative freedom and explicit review closure.
- [x] Existing Presentation owner reviews this one bounded brief milestone;
  Main closes its one I1, with no second reviewer ACCEPT claimed.
- [x] Add focused RED→GREEN tests for safe package routing, writes refusal,
  strict manifest verification and the user's ambition/timing requirements.
- [x] Build the current portable source/evidence/presentation pack directly to
  one fresh Downloads ZIP; refuse overwrite and forbidden paths/payloads.
- [x] Verify all member sizes/SHA/strict JSON/images/links and independent ZIP
  integrity, inspect the current replay through this archive in an owned browser.
- [x] Stop only the task-owned review server; keep original demos untouched.
- [x] Record final source/byte/QA/attribution limits and compact project records;
  deliver the ZIP and concise send-with-ZIP prompt to the user.

The expert chooses/prototypes a concept. This packet does not approve product
replacement, new training, external distribution or any future spending.

Final handoff: [OPEN_DEMO_EXPERT_PACK_20261030.md](../expert_commission_summaries.md#docsopen_demo_expert_pack_20261030md).
18 final focused tests pass; final ZIP44,740,109 bytes /576 payload files. The
first unshared route-validation failure was repaired/tested; its task-created
failed archive was removed after verified final custody. No expanded payload
copy, app/PPT mutation, model run or Git publication.

## docs/superpowers/specs/2026-10-30-readable-coherent-demo-design.md

# Readable, coherent LeafLab refinement

User asks for clearly larger content and a reconsidered coherent demo while away.
This authorizes in-scope implementation judgment, not another approval-only
proposal or replacement theme. Keep the Flowers identity, presentation story,
existing results/tools, current 53203/55374 previews, user work and PPT.

## Observed problem and choice

Main measured the actual 1440×900 entry: core explanation/navigation 12 px,
score labels 11 px, score values/warnings 10 px and footer 9 px. Fixed viewport
rows were optimized for fitting rather than viewing. The A/B example also
competes with a whole-study banner, while Explore adds another complete shell
under the presenter shell. These are source observations, not a viewer study.

Options considered: a scale-only patch leaves hierarchy/coherence unchanged;
a replacement theme repeats the user's rejected redesign loop. Choose a
readability-led composition refinement within the current identity.

## Spatial thesis and preserved truth

The photograph and its source-bound response lead. Tomato changes the input;
Flowers changes earlier teaching. Group the six reversible stops into these
two explicit task scopes. Give each one short, connected cue. The first move
is on the leaf image; avoid a competing duplicate primary action. Keep the
full study distinct from selected-photo results and keep the regression as
easy to select as the correction. All technical tools remain in Explore.

Preserve Instrument Serif/Sans, warm ivory/forest/lilac/terracotta, authentic
photos, exact raw vectors, source labels, request/model identities and fixed
fusion. Add no confidence threshold, lesion localization, causal explanation,
new gain, inference, training, model/dependency or paid/external operation.

## Legibility and density contract

- Default principal body/cue/result labels: 18 px or larger; primary score
  labels/numbers 20 px or larger; primary actions at least 44 px tall.
- Metadata may use 16 px; remove duplicate decorative micro-headings rather
  than shrinking essential text. Large result titles/figures use the existing
  serif and clear role contrast, not an unrelated futuristic face.
- Layout reflows or scrolls at short desktops/zoom instead of scaling down.
  Test 1440×900, 1280×800 and a larger desktop, plus 200% browser zoom.
- Visible inputs/results must not overlap or clip. Use natural-height result
  groups and a definite image canvas so the original image-fitting code works.
- Enlarge view thumbnails/controls. Guided Flowers shows its two intended
  correction/regression examples; the third remains in Explore, not a dead
  disabled option competing with the route.
- Explore gets a compact return header rather than two complete navigation
  shells. The same-origin evidence frame may receive a scoped readability
  style, never data/command changes or relaxed framing permissions.
- Source/score/study dialogs are readable, wider focus sheets. Keep exact
  uncertainty/population/harms visible, with secondary reports reachable.
- Hover/focus, reduced motion, loading/error/cancel/retry and same-image return
  must remain correct. No decorative fake scan or animated reported values.

## Reference use and workflow

Use the user-linked [Impeccable](https://github.com/pbakaus/impeccable) guidance
(version 4.8.0): typography, layout and craft-floor documents read directly.
It is an external project-local design reference, not adopted Atlas governance.
No global installation, engine/hook execution or repository clone is needed.
The current app/template is the visual authority; no Mobbin whole-product
redesign/reference hunt is needed. Main follows design-system/ui-styling for
consistent role tokens and keyboard/overflow treatment.

Main implements and operates the browser; one existing Presentation owner
performs the combined stabilized visual/coherence review. No replacement team
or unrelated scientific review. Preserve the pinned fourteen original files;
modify only the additive presentation entry/copy/CSS and focused tests. Use
source-only staging, reusing canonical assets. Do not edit the PPT, publish or
commit unrelated dirty work. Rehearsal/projector/human acceptance remain open.

## Acceptance and self-review

Fresh tests cover scope grouping, truthful cues, first-image action, role scale,
natural overflow and unchanged guarded transitions. Main walks all six stops,
manual views, branch drag/keys, correction/regression, study, Explore and exact
return, export and failure recovery. Capture before/after, measure computed
sizes/contrast/targets and inspect rendered results—not code tests alone.

Rubric impact: demonstration clarity, implementation and honest communication;
no guaranteed grade or new scientific value. Facts/limitations stay intact.
No missing choice requires waking the user. Next handoff is the working local
demo and concise change/verification summary, not another unfinished plan.

## docs/superpowers/plans/2026-10-30-readable-coherent-demo.md

# Readable coherent demo implementation plan

> Execute inline with executing-plans and TDD in the existing isolated worktree.
> Persistent-team routing overrides fresh temporary subagent recommendations.

Goal: improve actual viewing size and connected image-operated presentation
without replacing the Flowers identity or changing results.

Architecture: refine the three existing additive presentation files only;
original engine/session/data remain authoritative. Reuse canonical assets,
stage a source-only candidate after integration, preserve both old previews.

## 1. Source-backed baseline and design

- [x] Measure actual current type sizes and capture the baseline in owned Ego32.
- [x] Read Impeccable typography/layout/craft guidance and the current bindings.
- [x] Record the selected scope, alternative decisions and measurable acceptance
  in the companion spec. Storage admission: 64 MiB for source/QA/export only.

## 2. Test-first refinement

Files: `apps/presenter/presentation-trail.mjs`, `presentation-mode.mjs`,
`presentation.css` and their focused tests. No original fourteen-file edit.

- [x] Add failing trail tests for two explicit task groups, a visible Tomato to
  Flowers bridge, unchanged six-step identities and the image-led first move.
  Example: `assert.equal((html.match(/presentation-chapter/g)||[]).length,2)`.
- [x] Add failing style contracts for `--demo-body-size:18px`, readable numeric
  roles, 44 px actions, natural page overflow and compact Explore header.
- [x] Implement the copy/grouping and consistent CSS role scale. Preserve all
  existing bridge/guard/cancellation paths and exact result ownership.
- [x] Add any small scoped enhancer behavior with its own failing fixture test;
  avoid a new framework, rewritten result renderer or direct session mutation.
- [x] Run focused Node checks after each bounded change, then the affected suite.

## 3. Operated visual integration

- [x] Use only the owned test page and source-only candidates, not hotpatching user
  pages or old source-pinned previews. Inline draft styling was CSP-blocked and
  discarded, not counted as acceptance. Inspect all six actual main states.
- [x] Stage the final source candidate into a fresh private directory using the
  existing stager/serve helper; canonical images/results remain in place.
- [x] Verify actual sizes, no overlap/horizontal clipping, long class names,
  image geometry and readability at 1440×900 / 1280×800 / 1920×1080 and equivalent
  200% reflow. Native profile-wide browser zoom was not changed or claimed;
  human zoom/projector checks remain explicitly open in final QA.
- [x] Exercise manual crop selection, branch drag and keys, both case outcomes,
  full-study result/return, Explore, source/score export and explicit recovery.

## 4. Proportional review and delivery

- [x] Existing Presentation owner: one combined stabilized code/render/coherence
  review. Main repairs bounded findings; no repeated full review cycle.
- [x] Fresh Node/Python and original-file/PPT preservation checks; keep original
  user previews/work untouched. Close only this task's redundant listeners.
- [x] Record final QA, short operator guidance, status/next/contribution/weekly/
  registry and exact remaining human limits. Open the final new demo entry.

No automatic commit/push, training/inference, GPU, provider, model/asset copies,
global skill installation or unasked PPT edits.

Completed local handoff: [final QA and limits](../../READABLE_COHERENT_DEMO_QA_20261030.md).

## docs/superpowers/specs/2026-11-01-clear-demo-actions-design.md

# Clear actions inside the demo

User clarification: “in demo, the actions are not clear.” This follows the
proposed on-screen Action needed / Working / Complete / Blocked states. The
user's standing direction is to proceed without routine approval questions.

## Decision

Use one compact, state-aware action bar just below the shared navigation. It
replaces the duplicated generic workshop execution banner visually, while the
original controls/handlers remain intact. It has one status, one plain-language
instruction, model/no-model effect, and at most one primary button. Existing
controls remain accessible; the guide's corresponding local Run is visually
secondary so there are not two competing primary actions.

A wizard would force extra screens and constrain the image tools. Text-only
help would leave the action hidden. The action bar reuses the current engine's
actual state and buttons, preserving free exploration and the Flowers theme.

## State and action contract

Each engine exposes read-only `nextAction` in its existing context:

    {phase, title, detail, stamp, action}

`phase` is one of `edit`, `ready`, `waiting`, `recover`, `complete`, `blocked`,
or `inspect`. `stamp` binds current source/draft/selection; it is display-only,
not a native request ID or new execution owner. `action` is null or:

    {kind:'control'|'focus'|'scene'|'tool', id, label}

Control/focus IDs are closed allowlisted names in the shared adapter, not
arbitrary selectors or code from stored data. The guide's explicit button may
invoke only the existing enabled control, focus an image editor, or call the
existing navigation path. It never posts, prepares native bytes, retries,
extends allowance, chooses a result or decides source identity on its own.

At click, re-read current context and guide. Reject changed stamp/source/tool/
action, missing/disabled/hidden target or locked/unconfirmed state. `recover`
may use the existing recovery button only when the engine explicitly exposes
it; `waiting` has no Run. Hidden original global recovery controls may remain
in the DOM but are not guide targets; use active visible local controls.

## User-facing flow

- Tomato: prepare/select photo → Run whole photograph → draw a rectangle → Run
  this crop. Completed pair → “Complete”; optionally continue to Flowers.
  Saved replay, rejected source, old draft and unresolved request stay distinct.
- Flowers editing tools: tell the presenter how to interact with the image,
  then name the exact Run/Load action and A17+B17 effect/cost. Complete matching
  inputs → optional Compare changes, not another required native run.
- Compare: saved result → optional Inside the answer; untested rectangle →
  explicit existing Run; class/branch modes are model-free inspection.
- Inside the answer/Reel: explain the image/capture/play interaction and mark
  further exploration optional. Do not present a what-if calculation as Run.
- Waiting: show actual preparation/queue/processing/reuse wording. No synthetic
  completion, progress percentage, timing or execution animation.

Required versus optional is written in text, not color alone. Image focus has
a clear short-lived outline and exact drag/click/keyboard instruction. The bar
is normal document flow, not another sticky layer or nested scrollport.

## Constraints and ownership

Same worktree/branch, service generation12/53800, cap128 and all existing data/
models/tools/studies. No Python/server/transport/model/metric/state-authority
change, restart, cap grant, native retry, training/GPU, new dependencies,
PPT/scripts/ZIP edit, Git action or publication. Main alone browser/native.
Use known completed receipts for actual display/cached-load QA, no new model run.

Existing B: native presenter read-only guide derivation/context, focused tests,
existing bundle. Existing CV: workshop/tool read-only guide derivation/context,
focused generated tests. Main: shared closed adapter/model/bar/CSS and browser.
Existing C: one stable combined source review. No replacement/new owners.

## Acceptance

At first glance the presenter can identify the needed action and whether it
runs models. One primary guide action; disabled/waiting/complete/optional states
are explicit. Source/draft changes invalidate old actions synchronously at click.
Drawing, navigation and inspection never cause inference. Run/Load/Recover
delegate once through unchanged owners. Mouse/keyboard/focus/reduced motion,
all seven tools, source/task return and1280×900/1440×1000 browser checks pass.
Existing 505-test baseline, full final frontend/bundle checks, frozen PPT/ZIP
and actual journal counts remain separately verified. Human/projector approval
and new scientific gains are not inferred.

## docs/superpowers/plans/2026-11-01-clear-demo-actions.md

# Clear Demo Actions Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans with existing registered owners. Main alone browser/native. No replacement agents.

**Goal:** Make the needed action, model effect and optional continuation obvious on every main demo tool.

**Architecture:** Existing engines publish a read-only `nextAction` descriptor. The shared navigation renders one normal-flow action bar and delegates its explicit button only to closed existing UI/navigation targets, after a fresh source/stamp/action check.

**Tech Stack:** Existing vanilla JS/CSS, Node tests, deterministic presenter builder and Ego browser. No install/server change.

**Completed2 November2026.** All tasks below are verified in [the final handoff](../demo_controls_and_meaning.md#docsdemo_next_actions_20261101md). Main552frontend tests; C196distinct focused checks; actual all-tool/two-size/keyboard/replay/source/task flow;81used/47left unchanged; PPT/ZIP unchanged; browser15finished once with resultp1kept. No new native inference/training.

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

## docs/superpowers/specs/2026-11-01-completed-response-design.md

# Complete Keep / Remove responses

The user wants real completed results, not an unexplained draft preview. Keep the
existing Flowers theme, source geometry, model identities and finite allowance.

The observed message comes from an unmeasured Keep / Remove window. Separately,
the previous local service is absent and has no orderly-shutdown receipt. Its68
durable completed records are intact. Restore access only after a truthful,
reviewed post-exit closure assessment; never invent its exit code, replay a
completed input or extend/reset the128-pair cap.

Move the existing Keep / Remove Run control into the visible header beside its
state, rather than requiring a trip below the long result panels. State exactly
that both input versions run A17 ordinary and B17 view-matched students. Zero,
one and two measured input conditions must have distinct status. A changed
rectangle must remain a draft; no old score can become its new answer.

Complete the visible source-bound window through the normal browser control,
reusing identical completed inputs and requesting only missing conditions.
Inspect all four model responses and actual submitted inputs in the browser.
No new training, teacher extraction, GPU, model download, PPT change or changes
to older browser tabs. No automatic inference on opening or drawing.

Acceptance: source-bound complete results, a directly visible Run action, no
double submission, accurate partial/failure states, all previous68 records
preserved and cumulative allowance honest. This is exploratory input sensitivity,
not new accuracy evidence or human scientific approval.

## docs/superpowers/plans/2026-11-01-completed-response.md

# Completed Response Repair Plan

> **For agentic workers:** Use superpowers:executing-plans inline. Preserve the existing owner/worktree; do not create a replacement team or use broad Git staging.

**Goal:** Show genuine complete Keep / Remove results with an obvious run action.

**Architecture:** Preserve the existing controller, source-bound requests and native journal. Change only presentation of the existing action and state; recover the absent local service only after the bounded closure review.

**Tech Stack:** Existing JavaScript view/Node tests, Python local service, Ego browser.

## Global Constraints

- No new training, teacher work, GPU, model download, allowance reset or extension.
- Never replace draft pixels with old scores, or hide failed/partial responses.
- Preserve the previous68 native records, old tabs and PPT.

## Task1 — visible, truthful completion

Files: `apps/decision-playground/workshop-experiment-view.mjs`, its existing test,
and scoped `workshop-experiments.css` only if the existing classes need styling.

- [x] Add regressions for one header Run action, explicit A17/B17, zero/one/two
  completed states and stale geometry. Run them RED.
- [x] Move the existing duel Run action into the header; retain the exact same
  callback/locks. Derive state from completed receipts, not a cosmetic label.
- [x] Run the affected test set GREEN, then the full existing Node suite.

## Task2 — restore access and complete the actual input

- [x] Check exact generation10 owner/listener/spawn absence,68 terminal intents/
  receipts/input hashes and last verified IDs. Obtain existing CV read-only review.
- [x] If accepted, write an explicit post-exit assessment, not an orderly-exit
  claim. Resume the same journal once with unchangedcap128. No native replay.
- [x] In task12 only, inspect the visible exact source/window. Run only missing
  conditions through the existing UI and wait for actual terminal responses.
- [x] Verify four labels/scores, input receipts, all old IDs and remaining count;
  check draft/partial/complete and desktop layout. Keep only the final result tab.
- [x] Record concise recovery, actual computation, verification and limits in
  project status/handoff. Leave the mixed worktree uncommitted.

## docs/superpowers/specs/2026-11-01-demo-theme-refinement-design.md

# LeafLab instrument theme refinement

1 November 2026. User-requested implementation, not a new product direction.

## Scope and decision

Improve the actual `/demo` and `/workshop` native pages. Preserve the accepted
Flowers identity: Instrument Serif/Sans, warm ivory, forest green, lilac model A
and selection, restrained clay actions. Keep Tomato first. The alternatives were
a dark reskin or isolated button polish; neither solves the observed hierarchy
problem while preserving the user's preferred theme. Refine the whole shared
native surface instead. The user has standing authority to make routine scoped
design decisions without another approval cycle.

## Observed design problems

Browser task11, actual current application: navigation, seven-tool strip, source
controls and model responses have similar visual weight. Tomato's image surface
has a large neutral gap and its source note appears above the photograph. The
source selector and results have inconsistent radii and type sizes. Keep the
existing desktop layout and normal document scrolling; do not wrap tools again.

## Design

- A single scoped token set governs native pages only. Forest carries navigation
  and image-frame identity; lilac marks selection; A/B result colors and textual
  identities remain unchanged. White/ivory result sheets keep photographs vivid.
- Use a consistent8/12/16/24px spacing rhythm,12px image/result radii and readable
  typography: ordinary working copy17–18px, secondary copy14px or larger where
  practical, headings36–44px and prominent actual result figures40–54px.
- Refine the shared task header and tool strip, with explicit hover, pressed,
  selected, disabled and keyboard-focus treatment. No permanent animation or
  animated counting of scientific values. Short120–180ms color/shadow feedback
  respects both system and app reduced motion.
- Restore Tomato's image-surface order: photograph header, actual photograph,
  source/inspection note. Natural image proportions and existing raw pixels,
  coordinate calculations and hit targets stay intact.
- Carry the same frame, typography, contrast and answer-sheet treatment through
  image bench, Paint, Keep/Remove, Scanner, Zoom, Tiles, Reel, comparison and
  exact-input inspection. Tables retain exact values and tabular numerals.

## Implementation boundary

Append an explicitly marked, native-scoped theme block to the already-served
`apps/decision-playground/demo.css`; the existing server reads that file without
a restart. Do not change data, transport, model behavior, inference allowance,
study claims, services, training, PPT, older preserved applications or user tabs.
No new framework, package, font, model, photograph or skill installation.

UI Skills is consulted as design guidance, not as executable repository
instructions. The relevant playbook principles are spacing-led grouping,
readable muted colors, stable image frames, tabular numbers, visible focus,
short interruptible feedback and reduced-motion parity.
Sources: https://github.com/ibelick/ui-skills and
https://www.ui-skills.com/playbook (consulted1 November2026).

## Acceptance and evidence

Run source-level theme regressions RED then GREEN, existing affected Node tests,
and actual browser checks at1600×900 and1280×800. Open all seven tools, saved
comparison and input anatomy, and return to Tomato. Check hover/focus, no opaque
crop fills, overflow, source/receipt continuity and reduced motion. No new native
model request is required for a theme change; compare initial/final lightweight
journal IDs and allowance. Save a few bounded before/after screenshots privately.
Use task11 only; older user pages and unsaved work remain untouched. Existing
registered reviewer gets one bounded combined review after stabilization.

Affected rubric: usable implementation, presentation clarity and reproducible
research communication. AI review is not human/projector acceptance. Main owns
implementation and browser verification; scientific owners remain frozen.

## docs/superpowers/plans/2026-11-01-demo-theme-refinement.md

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

## docs/superpowers/specs/2026-11-01-live-first-completion-design.md

# Live-first demo and matched presentation

## Approved direction

The user approved real trained-model inference as the main demonstration,
explicit model identities and actions, and saved replay as a labelled backup.
The later request also authorizes correcting the editable presentation and
three-member scripts while they are away. Preserve the existing Flowers theme,
Tomato-first entry, seven tools, all actual results and the expert slide template.
No new training, teacher extraction, GPU/rental, model acquisition or publication.

## Product contract

- Tomato: the real frozen three-class Compact recognizer. New photo/crop Run
  uses its existing local CPU endpoint. Saved Tomato and historical Qwen results
  are explicit evidence/replay destinations, never labelled live VLM execution.
- Flowers: real, separately trained Compact102 A17 ordinary and B17 view-matched
  students. Both receive each declared input. DINOv2 is training-only. Drawing,
  selection, inspection and calculations do not submit inference.
- Main controls clearly name the model(s), submitted pixels and result location.
  Action feedback must distinguish preparing, accepted/running, complete, failed,
  uncertain recovery and exact-input reuse. A cached result cannot be called a
  fresh run. No automatic job on entry, editing, switching tasks or viewing history.
- Complete responses expose actual inputs, labels, all scores and request/model
  identities. Changed drafts retain previous completions with their own labels.
  Saved replay/history and response-film playback stay available but secondary.
- Keep all earlier native/draft/source persistence and bounds/control guards.
  No wrappers, main-tool dialogs, silent fallback or output/allowance reset.

## Presentation contract

Correct the existing50-slide editable expert-template presentation, preserving
44 main and6 hidden Q&A pages, masters/layouts, native tables/chart/connectors,
fonts and photo proportions. Match the actual live route and clearly separate
Tomato application evidence, Flowers official-test evidence and exploratory
follow-ups. Apply the earlier review's four findings: earlier task boundary,
explicit A17/B17/DINO/Qwen identities at the demo, input-version versus model
versus internal-view orientation before interaction, and a plain-language
question/baseline for adaptive/Bridge follow-ups. Keep all gains and harms,
conditional intervals, unresolved mechanism and source limits unchanged.

Each member gets short easy spoken notes, truthful live/replay language and
clear handovers. Retain the23-minute planned route with5-minute demo, not a claim
of completed human rehearsal. No fabricated diagnosis, training gain or live Qwen.

## Ownership and verification

Main owns Flowers controller/feedback, service custody, actual inference/browser
QA, final slide/render/package verification and shared records. Existing Member B
owns native navigation/Tomato live entry and model-role presentation only.
Existing Presentation owner owns the PPT/scripts correction candidate and
self-review. Existing C provides one combined stable correctness/claim review.
No new/replacement team. Existing useful service generation11/53800 starts with
69 complete/59 remaining/cap128. Preserve those bytes and no maintenance unless
an actual diagnosed runtime defect requires it.

Acceptance includes fresh Tomato original/crop and one controlled Flowers edit,
both real models and complete captured-input inspection, cached reuse, explicit
saved fallback, uncertainty/failure recovery, full task returns and all seven
tool openings in an owned browser space at two desktop sizes. Only a few missing
native inputs are needed; do not rerun completed scientific studies. Inspect all
50 final slide renders and preserve editability. Human projector/timed rehearsal
and institutional submission review remain honest external checks.

## docs/superpowers/plans/2026-11-01-live-first-completion.md

# Live-First Demo and Presentation Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans with the existing registered owners. No replacement agents, source collisions or automatic native jobs.

**Goal:** Deliver one operable real-model demo and an editable presentation that accurately explains it.

**Architecture:** Reuse the native Tomato and Flowers engines. Add clear display/action provenance at their existing boundaries; do not introduce another runtime. Edit the current expert-template deck in place at object level into a new verified candidate.

**Tech Stack:** Existing JS/Node tests, local Python inference, Ego browser, Artifact Tool/PPTX and native slide rendering.

## Global Constraints

- No new training, teacher extraction, GPU, rental, model download or publication.
- Preserve the prior native conditions, cumulative cap128, all drafts and old tabs.
  Initial current-browser inventory was72 complete/56left. Two explicit QA
  inputs (one painted, one tile layout) reached74 complete/54left; no extension.
- Preserve Flowers theme and50 editable slides with44 main/6 hidden Q&A.
- New results remain exploratory; study populations/metrics/claims stay separate.
- Main alone uses browser/native/service controls. Owners edit only assigned files.

## Task1 — clear native entry and model roles (existing Member B)

Files: `apps/decision-playground/demo.mjs`, `demo-model.mjs`, scoped `demo.css`,
their tests; native section of `apps/presenter/presentation-mode.mjs` and relevant
tests. Only if required, a read-only context addition in `apps/presenter/app.js`
and its test. Do not change request transport, model/data/score arithmetic.

- [x] Reproduce the hard-coded Saved Tomato context and forced saved native entry.
- [x] Test native Tomato starts with real controls, explicit replay remains saved,
  busy/uncertain/current-result contexts are honest and older standalone entries work.
- [x] Implement minimal native navigation/Tomato changes. Show available trained
  models and CPU role persistently, without claiming they are already executing.
- [x] Return focused test/self-review handoff; Main performs real browser checks.

## Task1b — actual Tomato API integration (existing CV/native owner)

Actual browser QA found that the native Tomato frontend was receiving the ZIP's
saved/unavailable readiness. This is a backend integration gap, not a model gain.
Add only the existing Tomato experiment API through the same serial native
engine, authenticated same-origin routing, exclusive durable input/intent/result
custody and shared cumulative128-input accounting. Preserve all74 Flower
receipts. No new model, teacher, training, separate worker owner or GPU.

- [x] Reproduce the missing live API with generated route tests.
- [x] Implement bounded once-only Tomato custody and non-replaying closed resume.
- [x] Existing C reviews stable source/auth/quota/recovery; Main alone deploys
  through one deliberate graceful closed-resume, never a runtime hotpatch.
- [x] Main verifies real whole/crop inference and retained changed-draft returns.

## Task2 — visible Flowers execution provenance (Main)

Files: `apps/decision-playground/workshop.mjs`, `demo-lab-bridge.mjs`, existing
tool view/controllers/model tests and scoped CSS as required. Do not touch B files.

- [x] Add failing tests for clearly named Run versus saved Load and fresh/reused
  input feedback, keeping uncertain/pending/no-double-submit behavior.
- [x] Carry the existing execution progress into a common visible run receipt;
  show input counts, A17/B17, received actual request IDs and newly computed versus
  reused counts without pretending a cached input ran again.
- [x] Keep replay secondary and label inspection/calculation as model-free.
- [x] Run affected software checks and then one complete relevant suite.

## Task3 — correct the existing presentation (existing Presentation owner)

Files: existing PPT sources, manifest/scripts/notes and a new private candidate;
no app, native runtime, shared status or scientific files.

- [x] Read actual50 pages/notes/template and previous narrative REVISE findings.
- [x] Apply the four narrative repairs, model/runtime role clarity and actual
  live-demo route. Check all scientific values and diagrams/connector semantics.
- [x] Keep short scripts, three-member handovers and the existing planned timing.
- [x] Export an editable candidate, render/check all pages, and provide exact
  changed-page map, companion scripts and self-review. Never image-flatten slides.

## Task4 — integration, real use and final review (Main + existing C)

- [x] Record compact initial journal IDs/cap and protect prior user work.
- [x] Exercise Tomato fresh whole/crop, Flowers fresh image edit/A+B, actual inputs,
  same-source comparison, branch inspection, all tools, replay and task returns.
- [x] Test no-auto-run, cached reuse, clear failure/uncertainty and two desktop sizes.
- [x] Existing C reviews the stable combined source/claims; close important findings.
- [x] Verify PPT structure/native objects/notes and inspect all50 final renders.
- [x] Deliver final demo, corrected editable PPT and matched scripts/short operating
  guide. Retain only useful compact proof; no duplicate raw/model/export trees.
- [x] Maintain compact status/next/contribution/weekly/rubric/registry records and
  keep the useful local service available. No automatic Git/provider action.

## docs/superpowers/specs/2026-11-01-result-meaning-spatial-evidence-design.md

# Result meaning and connected image evidence

User approval: `okay` follows Main's five-point critique and recommendation to
implement points1–3 without training. This is a focused extension, not another
theme/navigation replacement. The delivered PowerPoint is out of scope.

## Decision

Keep the current Flowers identity, native Tomato default, seven tools, real
CPU models, saved evidence and existing runtime. Prefer three purposeful
improvements over either another theme redesign or a new model/training study.
The latter alternatives do not solve the present interpretation/use problem.

1. Tomato explains the exact returned score ranking. A winner remains the
   native winner, but its runner-up and score gap are visible. A factual
   original-versus-completed-crop sentence states label/runner-up/gap changes.
   No calibrated-confidence/diagnostic rule or arbitrary acceptance threshold.
2. Keep / Remove becomes a clear three-view experiment: whole-image PNG
   control, selected manual rectangle retained, and the same rectangle removed.
   Existing original-byte auxiliary control stays in the declared plan/records.
   Thus there are3 primary views, but up to4 existing paired request conditions;
   exact new/reused counts must remain explicit. No auto-segmentation, semantic
   flower/background mask or representative-accuracy claim.
3. Inside the answer links an exact captured input back to its geometry in the
   submitted image. If that input is transformed, label it submitted input—not
   an unmodified original. Selection connects source rectangle→actual224²capture
   →whole/pooled-detail branch→fixed final. It never invents per-tile scores,
   attention, causal explanation, teacher inputs or extra model execution.

## Shared constraints

- Existing results only unless Main explicitly performs a bounded native UI QA
  input; no new training, teacher extraction, models, GPU or rental.
- No server/Python change, live hotpatch, owner restart, limit grant or replay.
  New functionality uses existing already-served modules. Main alone controls
  browser/native work; preserve the current private journal and cap128.
- Previously accepted state77used/51left/0pending is a historical checkpoint,
  not permission to ignore newer actual state. Inspect it before any model Run.
- Preserve all source/draft/result/recovery bindings, failed/unavailable states,
  exact own-photo truth limitations, complete outcome history and exports.
- Save/replay/selection/inspection/drawing never start inference. Explicit Run
  uses the existing serial admission path only. No automatic retry.
- Keep the PPT and its scripts/archive byte-identical. No Git stage/commit/push,
  dependency install, raw export, extra data/cache copy or scientific claim.

## Boundaries and owners

Existing B owns Tomato rendering, its scoped CSS and deterministic self-contained
presenter bundle. Existing CV/native owner owns the generated-only three-view
Keep/Remove presentation/model/controller slice, not Python or native operation.
Main owns captured-region geometry/linkage in the existing Reel/comparison files,
integration, actual browser verification and compact records. Existing C reviews
the stable combined diff once. No new/replacement team or scientific-owner wake.

## Acceptance

- Exact scores/winners untouched. A50.0079/49.8230% comparison visibly exposes
  its approximately0.18pp gap without calling it diagnostic uncertainty.
- Missing/failed/stale original/crop never generates a takeaway for a new draft.
- Three-view comparison uses the same declared source/hash/bounds and identical
  A/B input bytes. Whole control and missing/failed views never become zeros.
- New bounds are drafts. Previously completed results retain old bounds visibly.
  All declared rounds remain in original order, not sorted by benefit.
- Every selected capture has the correct source-relative integer bounds,
  natural-ratio image and actual224²pixels. Overview covers the full input.
  Letterboxing/portrait/crop/mask and reduced motion remain correct.
- Mouse and keyboard work; no nested application iframe/scrollport, clipping or
  horizontal overflow at1280×900 and1440×1000. Labels/control sizes stay readable.
- Focused RED→GREEN tests, one combined frontend verification, source review and
  actual browser flow. No completion claim from code tests alone.

## Evidence and handoff

Sources: `LIVE_FIRST_COMPLETION_HANDOFF_20261101.md`, actual three saved UI
screenshots in the private presentation proof root, and existing native receipt
contracts. This is implementation/presentation work, not new empirical evidence
or institutional approval. Rubric: usable Prototype Demo, reproducibility and
clear method communication. Final handoff records actual checks, limits and
changed files; human rehearsal/projector approval remains separate.

## docs/superpowers/plans/2026-11-01-result-meaning-spatial-evidence.md

# Result Meaning and Spatial Evidence Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans with the existing registered owners. Main alone browser/native. No replacement agents or auto inference.

**Goal:** Make each existing image interaction understandable through exact score interpretation, a clear three-view experiment and spatially linked actual captures.

**Architecture:** Add pure presentation derivations and source-bound views to existing served modules. Preserve native result/transport/admission ownership, source/draft sessions and all retained scientific values.

**Tech Stack:** Existing vanillaJS/CSS, Node tests, deterministic presenter bundle, existing local Python service and Ego browser. No install.

**Final status:** COMPLETE. [Actual checks, attribution and limits](../demo_controls_and_meaning.md#docsdemo_result_meaning_and_spatial_evidence_20261101md).
505 combined frontend checks; bounded C source review accepted; real two-size
browser flow, PPT/ZIP identity and unchanged77used/51left runtime verified.
No new model run. Space14 finished once with the result page retained.

## Global constraints

The approved design is `../specs/2026-11-01-result-meaning-spatial-evidence-design.md`.
Keep Flowers theme, Tomato default and all seven tools. No PPT edit, training,
teacher, GPU, rental, server/native restart, limit extension, Git or publication.
Storage admission64MiB covers bounded source/build/QA receipts/screenshots only.
Existing isolated branch is `codex/team-demo-2026-10-26`; preserve unrelated edits.

## Task1 — exact Tomato result interpretation (existing B)

Files: `apps/presenter/presenter-view.mjs`, existing presenter rendering tests,
one marked scoped block in `apps/decision-playground/demo.css`; generated
`apps/presenter/presentation-mode.mjs` via existing builder only. Handoff
`docs/RESULT_MEANING_TOMATO_20261101.md`.

- [x] Add RED tests for winner/runner-up/gap, exact ties, same-label changed
  runner-up, label changes, missing/nonfinite results and changed-draft binding.
- [x] Derive exact top-two score gap from existing probability vectors, keeping
  incoming winner and all raw values untouched. Render readable comparison and
  one factual takeaway only for a correctly paired completed original/crop.
- [x] Retain old result identity and stale-draft warnings; never infer correctness
  or diagnosis. No transport/state changes. Keep all3 score rows/precision.
- [x] Focused GREEN/syntax, rebuild bundle once per stable B slice; verify authored hashes and
  no relative runtime import. No broad suite/browser/native operation by owner.

## Task2 — purposeful three-view context experiment (existing CV/native owner)

Files: `apps/decision-playground/workshop-protocols.mjs`,
`workshop-experiment-view.mjs`, `workshop-experiments.mjs`,
`workshop-experiments.css` and their focused tests. Do not edit Python/server,
workshop.mjs, Reel files or B's files. Handoff `docs/RESULT_MEANING_CONTEXT_20261101.md`.

- [x] RED tests for same-source whole PNG/keep/cover mapping, absent/failed
  control, stale manual bounds, both students, extra original-byte auxiliary
  request count and complete ordered rounds. Do not change existing protocol
  request schema, native input derivation or selection semantics.
- [x] Present the existing Keep/Remove round as one question and3 primary views.
  A source-bound pure view helper consumes the protocol plus full actual receipt
  rows and returns whole/keep/cover status, IDs, exact bounds and measured A/B
  values or explicit unavailable. Source preview remains distinct from receipt.
- [x] Make the manual region editor and next action obvious. Label the unchanged
  additional original-byte control in exact new/reused counts/secondary receipt.
  One existing explicit Run executes only missing declared inputs; no new path.
- [x] GREEN focused checks and scoped handoff. Generated bytes only; no real
  images, models, browser/service, runtime data, scientific change or Git.

## Task3 — spatial capture linkage (Main)

Files: `apps/decision-playground/workshop-reel-model.mjs`,
`workshop-reel.mjs`, `workshop-reel.css` and focused comparison/Reel tests.

- [x] RED tests for capture geometry/provenance, overview/full bounds, all9
  overlapping details, portrait/odd dimensions, wrong input hash/ID and missing
  captures. The pure helper returns only checked source-relative display bounds.
- [x] Render the selected experiment's submitted image with one linked region,
  its actual224²capture and clearly named whole/pooled-detail/final output.
  Never use another source or assign an individual-tile prediction.
- [x] Add short selection/connector emphasis using existing theme; preserve
  keyboard selection, natural ratios, current row and reduced motion. No Run,
  math/model/state/transport change or new served module required.
- [x] GREEN focused checks and actual browser inspection at both desktop sizes.

## Task4 — integration and acceptance (Main + existing C)

- [x] Verify existing worktree and passing471-test frontend baseline; no install.
- [x] Main runs one final combined frontend suite and bundle identity check.
- [x] Existing C reviews the stable combined source/claims slice once. Close
  important findings without reopening unrelated scientific protocols.
- [x] Use one new owned browser task, preserving previous tabs and unsaved work.
  Inspect actual current counts/pending before any explicit bounded QA input.
- [x] Browser-test whole/crop takeaway, stale-draft retention, three-view context
  previews/results, failed/missing separation, captures/regions, keyboard,
  same-photo task returns, replay, reduced motion and both desktop sizes.
- [x] Verify the delivered PPT/ZIP bytes remain unchanged. Keep useful service,
  compact evidence/status/next/contribution/weekly/registry; freeze owners and
  hand back the actual updated demo. No automatic provider/Git action.

## docs/superpowers/specs/2026-11-02-real-controls-design.md

# Real controls, not another instruction panel

Status: implementation/browser verification complete with the existing team on
GPT-6-Astra; [final evidence](../demo_controls_and_meaning.md#docsdemo_real_controls_20261102md). Human visual
acceptance remains open. This supersedes the 1 November guide's usability claim, not its
scientific/runtime safeguards. The user rejected the guide as confusing and
button-like. Standing direction permits a scoped correction without another
approval round. No Git publication is requested.

## Job and observed failure

A presenter selects or edits a photograph, deliberately runs the available
frozen model, and sees the result attached to that exact input. Instructions
must not compete with those controls. The observed Tomato first view repeats
Run whole photograph in a large tinted guide, a proxy button, an original
toolbar button, and the empty result panel. Flowers repeats a Load action above
its actual image controls. The guide consumes another row above the workspace.

## Choice

Considered: recolor the card (leaves duplication); make the whole card clickable
(creates another large inference trigger); remove the proxy and strengthen the
original controls (chosen). Keep the current Flowers/ivory/forest typography,
routes, image tools, source chooser, results and complete research records.

## Required moves

1. Remove the large shared guide and its proxy/focus-only CTA. Navigation remains
   navigation; no extra controller or automatic action is introduced.
2. Put brief, unboxed instructions beside the original action controls. A filled
   enabled button is the primary action; helper text has no hover, border, button
   role, tab stop or click handler. Native disabled and pending guards prevail.
3. Make the original Tomato toolbar distinguish whole-photo baseline, edited
   crop and completed/previous results without multiple competing filled Runs.
4. Keep Flowers tool gestures and Run/Load distinct. Existing actual controls
   own execution; names identify A17/B17 and zero-new-input reuse when relevant.
   Preserve recovery, partial-result and source mismatch warnings.
5. Preserve the explicit photo chooser and collapsed duplicate source rail even
   after the guide is removed. Never hide recovery because the guide is gone.

## Scope and evidence

Source: actual browser space16, original screenshot in the prior task's private
proof folder, demo.mjs/demo.css and native/tool rendering code. Mobbin search
was refused for a paid-plan requirement; no reference or precedent is claimed.
Installed UI skills inform semantic controls, visible feedback, focus and
reduced motion. Their generic new-theme recommendation is not applied: the
user's existing theme and desktop scope take priority.

Main owns shared navigation/CSS and browser. B owns native Tomato rendering and
its deterministic bundle. CV owns bounded workshop presentation. C reviews the
combined stable delta. No new agents, dependencies, training, models, runtime
restart, GPU, cap extension, PPT edit, upload or Git action.

## Acceptance

- There is no shared guide card or proxy action in the rendered DOM.
- Native controls alone dispatch; reading, hovering and editing never infer.
- A presenter can see the image, action, model identity and returned/empty state
  without a second instruction layer.
- Keyboard, disabled, waiting, recovery, stale-source and previous-result
  behavior survives. All seven tools and source-return behavior remain.
- Actual desktop browser checks at 1280 and 1440 widths, including Tomato,
  painting, retained-result loading, comparison, captures and Reel.
- Software checks and independent source review are evidence of correctness,
  not a substitute for user visual acceptance. PPT and retained results stay
  unchanged; browser QA uses existing receipts without new model submissions.

Storage: 24 MiB bounded allowance covers small source/records and screenshot
proof, admitted by storage_guard before material writes. Prior tabs protected.

## docs/superpowers/plans/2026-11-02-real-controls.md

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
