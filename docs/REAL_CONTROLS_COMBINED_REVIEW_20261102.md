# Real controls — combined Member C review

2 November 2026 (Asia/Shanghai). Reviewer: **[Member C] — Evaluation and Reproducibility**.

**ACCEPT — P1: 0 / P2: 0 remaining; one P2 closed below.** The existing workshop
owner's bounded Paint correction passes the final independent source/test check.
This accepts the implementation and evidence boundaries, not human usability,
projector, scientific or submission approval. Main subsequently reported the
final browser source-switch recheck PASS; that is supplied Main evidence.

## Closed P2 history

**P2 (closed) — empty Paint selection was described as a recorded attempt.**
Before correction, at `workshop-paint.mjs:95–98`, the general `command.blocked`
branch preceded `!request`. Independently confirmed `commandPlanState(null, [])` returns
`{phase: 'empty', blocked: true, cost: 0}`. Main observed flowers-74 → flowers-4 showing
an empty draft with “Inspect the recorded attempt; no automatic retry.” An empty
or full selection has no submitted plan to inspect. The initial passing regression
began empty but did not assert that status before its first stamp; acceptance was
held rather than treating the green suite as contrary evidence.

**Closure:** final `workshop-paint.mjs:95` requires `request && command.blocked`.
Absent/invalid plans reach the existing empty/full selection instruction, while
busy/pending and genuine failed/custody-failed priorities remain intact. Five
added cases at `workshop-paint.test.mjs:150` use a fresh source beside unrelated
completed metadata: fresh empty, cleared, full, failed and custody-failed. Each
asserts disabled Run, pending-recovery priority and zero execute calls. The final
Paint suite passes **17/17** independently; both changed files pass syntax checks.
The source/test P2 is closed. Main subsequently confirmed actual browser closure
after reloading the frozen Paint source, as recorded below; C did not operate
the browser.

## Authority and reviewed scope

Read the [design](superpowers/specs/2026-11-02-real-controls-design.md),
[plan](superpowers/plans/2026-11-02-real-controls.md),
[native handoff](REAL_CONTROLS_NATIVE_20261102.md) and
[workshop handoff](REAL_CONTROLS_WORKSHOP_20261102.md), including the final
Paint stale-status repair. Reviewed current shared navigation/CSS and changed
tests; native presenter rendering/tests/served entry; workshop HTML/CSS,
Bench presentation, Paint, Tiles and experiment rendering, with their focused
controller and presentation neighbours. Workspace:
`/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

## Findings and acceptance evidence

- **False affordance removed.** `demo.mjs:37–98` installs no guide section,
  proxy button or proxy click/focus callback. `renderActionState` clears prior
  emphasis and marks only an existing available control; it changes neither
  its handler nor its enabled state. The legacy exported dispatch helper still
  exists, but installation does not call or wire it. The original control is
  the action, not its explanatory text.
- **Hierarchy follows the actual input.** `presenter-view.mjs:64–75` uses
  existing `canRun`/`isCurrent` facts: whole-photo first, then a valid unscored
  crop; completed repeats are secondary, not relabelled as completion buttons.
  Unavailable, checking, reading, rejected, working and pending states retain
  disabled Runs. Plain toolbar help has no interactive semantics. The empty
  panel now says where the answer appears rather than repeating a Run command.
- **Navigation, source and recovery survive.** `demo.mjs:56–64,99–124` retains
  arrival/lock/custody checks and leaves an owned unresolved request operable
  for recovery. `demo.css:543` collapses duplicate source selectors independently
  of the removed guide. The original execution receipt is visible, unboxed
  status with its recovery control (`workshop.html:8`, `workshop.css:9–12`).
  No guide-based receipt suppression remains.
- **Saved reuse is not new inference.** Bench, Paint, Tiles, Scan and Zoom
  distinguish new paired-input work, saved Load, recorded failure and pending
  ownership. Duel retains one original Run, its auxiliary-condition requirement
  and partial receipts. Existing source/mismatch checks and recorded-only
  Compare/Reel behaviour remain covered; no missing measurement becomes zero
  or a newly successful result.
- **Final Paint repair is exercised.** `workshop-paint.mjs:86–100` derives
  status from the same exact request match used for result cards. The regression
  at `workshop-paint.test.mjs:118` checks a keyboard stamp matching saved input,
  changed draft, Undo, Keep/Hide return, pointer completion and pending recovery,
  with zero execute calls. The separate five-case regression closes the later
  empty-plan priority finding recorded above.
- **Visual evidence matches the direction.** The four supplied screenshots
  show no guide, plain adjacent help, preserved Flowers styling and distinct
  controls/results. The 1280-wide Tomato draft correctly remains unscored with
  crop Run disabled before its baseline. Paint labels saved reuse; Inside the
  Answer labels recorded outputs and calculation-only exploration. Screenshots
  establish those displayed states, not interaction or human acceptance.

## Fresh independent verification

All commands below ran from the workspace above, using generated fixtures and
fake controller/DOM boundaries. Initial combined focused evidence was **232
passed**. The final bounded Paint rerun adds five cases and rechecks its existing
12: **237 distinct tests verified across the review, 0 failures, skipped or
cancelled**. The 17-test closure is not counted as 17 additional unique tests.
No unrelated suite was replayed after the status-only correction.

```sh
node --test --test-reporter=spec \
  apps/presenter/tests/presenter-view.test.mjs \
  apps/presenter/tests/presenter-next-action.test.mjs \
  apps/presenter/tests/presenter-app.test.mjs
# 55 passed

node --test --test-reporter=spec \
  apps/decision-playground/workshop-execution.test.mjs \
  apps/decision-playground/workshop-experiment-view.test.mjs \
  apps/decision-playground/workshop-paint.test.mjs \
  apps/decision-playground/workshop-tiles.test.mjs \
  apps/decision-playground/workshop-experiments.test.mjs \
  apps/decision-playground/workshop-comparison.test.mjs \
  apps/decision-playground/workshop-reel.test.mjs \
  apps/decision-playground/workshop-clarity.test.mjs
# 141 passed, including the final Paint regression

node --test --test-reporter=spec \
  apps/decision-playground/native-navigation.test.mjs \
  apps/decision-playground/demo-theme.test.mjs \
  apps/decision-playground/demo-workspaces.test.mjs \
  apps/decision-playground/demo-action-guide.test.mjs
# 36 passed

node --test --test-reporter=spec \
  apps/decision-playground/workshop-paint.test.mjs
# Final bounded closure: 17 passed, including five additional cases
```

`node --check` passed for seven reviewed production/generated JavaScript files
and seven changed test files. LF/EOF, trailing-whitespace and conflict-marker
checks passed for those 14 plus the four reviewed HTML/CSS files. Native source,
test and bundle hashes match B's handoff. All 12 embedded authored-source hashes
match current files; no relative runtime import was found. Served entry:
239,974 bytes, SHA-256
`237b4cccde1cfb6d433288a434d4577c873394f48cac3dbf201260c2a9313c04`.
This was a read-only binding check, not a build. Final Paint module/test syntax
and whitespace were rechecked after the one-condition correction.

Inspected screenshots in Main's private proof directory
`/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.real-controls-20261102.KAxz2N/`:
`tomato-real-controls-1440.png`, `tomato-draft-1280.png`,
`flowers-paint-real-controls-1440.png`, `flowers-inside-1280.png`.

## Provenance, limitations and handoff

Main's reported browser navigation, cached-only Load, source/capture continuity,
reduced-motion and overflow checks are supplied evidence, not independently
performed here. In the final supplied browser recheck:

- `flowers-4` empty draft says “Paint part of the photograph. Empty or full
  selections are not submitted.” Run is disabled and the phase is `edit`.
- Returning to `flowers-74` says “Recorded response for this exact painted
  input. Editing runs no model.” The action reports 0 new inputs. Main also
  confirmed the changed-stamp and Undo transitions.
- All seven tools at 1280×900 and 1440×1000 retain the same source, with no guide
  or horizontal overflow. Duel, Scan and Zoom each have exactly one original
  Run control.
- Main reports 576 final combined frontend passes and unchanged authenticated
  native counts: 75 Flowers + 8 Tomato, all completed; 83 used, 45 remaining,
  cap 128. These counts were not independently queried by C.

The earlier Paint screenshot is not substituted for this later supplied
interaction evidence. Owner RED counts and unchanged execution/server/scientific/PPT boundaries are handoff
provenance, not an independently replayed RED or repository-wide diff claim.
No broad suite, browser, service, native/model operation, real payload inspection,
build, Git operation or PPT/package action was performed by this review.

Assumptions: the reviewed frozen sources are the integrated candidate, existing
runtime authorities remain in force, and Main serves the source-bound entry.
Passing generated checks and a cleaner screenshot do not override the user's
visual judgement. Main's browser verification does not substitute for user
first-use/projector acceptance; those human checks remain unclaimed.

Rubric effect: Prototype Demo / Demo and Implementation Efforts, control clarity
and reproducible interpretation only; no empirical, accuracy, grade or research
gate change. UI-review guidance informed the separation of controls from help;
verification guidance kept independent and supplied evidence distinct.

Files changed by Member C: **only this review file**. Self-review checked exact
test totals, current-input versus previous-result language, saved versus new work,
recovery visibility, and absence of any acceptance claim beyond this scope.

Next handoff: **[Main Supervisor] — FYP-1 Integration** for one integration
closeout with the supplied browser evidence above. CV reports **146** affected
passes, distinct from C's focused commands. No remaining source/test finding.
No extra reviewer, owner wake, new experiment or routine approval is requested.
