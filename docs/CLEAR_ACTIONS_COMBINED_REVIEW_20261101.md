# Clear demo actions — combined source review

Milestone: 1 November 2026. Reviewed: 2 November 2026 (Asia/Shanghai).
Reviewer: [Member C] — Evaluation and Reproducibility.

## Decision and scope

**ACCEPT for the bounded current source/claims slice. P1: 0; P2: 0.**
No material correction remains requested. This is not actual-browser, runtime,
human/projector, scientific-result or submission acceptance.

Reviewed the current uncommitted implementation, not merely a baseline diff, in
`/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.
Authority: the approved [design](superpowers/specs/2026-11-01-clear-demo-actions-design.md),
[plan](superpowers/plans/2026-11-01-clear-demo-actions.md),
[integrated handoff](DEMO_NEXT_ACTIONS_20261101.md), and frozen
[native](CLEAR_ACTIONS_NATIVE_20261101.md) /
[workshop](CLEAR_ACTIONS_WORKSHOP_20261101.md) handoffs.
Included Main's final coalesced animation-frame refresh correction and chooser rule.
The preceding milestone's 505 tests are not evidence of this milestone passing.

## Acceptance evidence by risk

- **Fresh, closed dispatch:** `demo-model.mjs:40–69` validates descriptor phases,
  action kinds/IDs and engine ownership, then derives a key from current
  source/tool/scene/mode, execution/lock state, engine stamp and exact action.
  `demo.mjs:17–27` re-reads this context synchronously before resolving a closed
  target or invoking existing navigation. A changed key refuses, not substitutes.
  There is no await between this check and an ordinary control click.
- **No duplicate/automatic execution:** `demo.mjs:103–108` latches an explicit
  guide click. The guide itself only calls the existing control once, focuses
  an editor, or navigates through the existing path. Native session and workshop
  handlers still establish their own running/busy ownership before asynchronous
  execution. Rendering, polling and interaction refresh do not click controls,
  prepare input bytes or create request IDs.
- **Actual target availability:** `demo.mjs:12–15,89–100` checks connection,
  disabled state (including `:disabled`), hidden/inert/aria-disabled ancestry,
  layout rectangles and computed visibility/display. Missing or unavailable
  targets cannot dispatch. Focus actions do not invoke an editor's click/Run.
  The experiment marker is unique to its active existing checkbox/focal-point
  control/source SVG (`workshop-experiment-view.mjs:229–233`).
- **Native facts:** `presenter-view.mjs:10–67` derives guidance without operating
  the session. Its stamp binds photo/hash/version, draft/revision, intents,
  completions, tool/view, readiness and exact known request/owner facts.
  `app.js:604–615` publishes this in the existing execution context. Changed or
  rejected input cannot inherit completed guidance; a current whole/crop pair
  has optional continuation, not a required repeat Run. Known idle recovery is
  distinct from active recovery and cannot become a fresh request.
- **Workshop facts:** `workshop-execution.mjs:28–101` separates edit, ready,
  waiting, recovery, blocked, complete and inspection states. Root/controller
  getters bind current source, exact plans, selection/draft/gesture, displayed
  receipt and enabled-control facts. New costs name paired inputs and A17+B17;
  zero-cost Load explicitly runs no models. Old displayed answers do not complete
  a new draft; failed/custody/unresolved owners are not silently retried.
- **Locks and recovery:** shared busy/unconfirmed/locked states remove fresh
  actions. Only the closed metadata/photo/saved-mode exceptions can survive an
  appropriate unverified state; they do not grant inference. Recovery requires
  the engine's explicit idle descriptor and a visible existing control. Bench
  and Reel do not invent local recovery controls: the generic recovery receipt
  remains visible for `recover` (`demo.css:566`), and original local controls
  are retained. Navigation tests preserve an owned request on failed arrival.
- **Clear presentation:** the normal-flow guide has one primary action, textual
  required/optional and model-effect distinctions, status feedback, no synthetic
  progress, and no focus stealing on ordinary updates. The duplicate chooser is
  hidden only behind the explicit existing header toggle. The event refresh
  (`demo.mjs:158–160`) queues one read-only animation-frame render after the
  interaction owner commits click/input/change/pointer/key handling. A microtask
  is fallback only where browser animation frames are unavailable. It introduces
  no action dispatch; the existing timer remains fallback for asynchronous
  status. Focus emphasis respects the existing reduced-motion rules.

## Independent generated verification

Fresh commands from the reviewed worktree, all with `node --test`:

| Focused files | Passed | Failed |
| --- | ---: | ---: |
| `apps/presenter/tests/{presenter-next-action,presenter-app,presenter-view}.test.mjs` (three explicit paths) | 44 | 0 |
| `apps/decision-playground/workshop-{execution,paint,tiles,experiments,experiment-view,reel,comparison}.test.mjs` (seven explicit paths) | 116 | 0 |
| `apps/decision-playground/{demo-action-guide,native-navigation,demo-theme,demo-workspaces}.test.mjs` (four explicit paths) | 36 | 0 |
| **Distinct final focused checks** | **196** | **0** |

For the final animation-frame refinement, the affected adapter/navigation
subset was independently rerun: **21 passed, 0 failed**. Its regression fires
capture first, commits the changed owner state, then flushes exactly one frame.
The other validated sources are unchanged; these 21 are included in the 196,
not additional distinct tests. No unrelated suite was repeated.

During CV's declared finishing phase, the disabled-editor regression was
independently observed at **26 passed / 1 failed** (`edit` versus `blocked`).
The frozen `editorEnabled` stamp/guard and controller hook close that case;
the final 116-pass result includes it. This is disclosed intermediate evidence,
not a remaining defect or a new implementation by this reviewer.

An additional in-memory probe reused the generated installer fixture from
`native-navigation.test.mjs` and the actual `installNativeNavigation` handler.
Observed: **0 dispatches on render; 1 delegated fake-control click for two
simultaneous clicks; 10 refusals** for changed source, draft stamp, lock,
verification, tool/action and disabled/hidden/inert/disconnected targets.
No native/network operation was performed. The permanent late-refresh test
separately confirms committed pointer-up state updates after that frame without
a polling tick or another bridge-opening request. No probe file was added.

Twelve current production/generated JavaScript files passed syntax and
LF/trailing-whitespace checks; the subsequently changed `demo.mjs` was checked
again. B's five frozen hashes match its handoff. Served presenter entry:
**239,600 bytes**, SHA-256
`c0bad375d42740acf44f561c838138e499044c0cdda7c156c74fdc0ca6096210`.
All **12 embedded authored-source hashes match** current bytes; no relative
runtime import. Member C did not rebuild the entry or run builder-invoking
bundle tests. No broad suite or Git operation was performed.

## Boundaries, self-review and handoff

Assumes validated engine state and unchanged existing execution/recovery
controls. The guide/stamp is display identity, not native authorization,
admission, a result validator or a new cache/request identity. Generated ports
do not prove real target layout, browser usability, current journal counts,
model behavior or human accessibility/projector acceptance. Main's corrected
Paint explanation is retained: a keyboard edit matching an existing measured
mask may legitimately go directly to Complete; a provisional expected ready
phase is not a regression. Main's browser observations are supplied evidence,
not Member C's independent checks.

Affected rubric: Prototype Demo, Demo / Implementation Efforts, reproducible
operation and method clarity. No recognition gain, scientific value, grade,
protocol/Gate approval or institutional acceptance is claimed.

**Files changed by Member C:** only this review file. No production/test edit,
real image/tensor/model/runtime-result access, browser, service/native action,
SSH/provider/network, training/GPU, installation, restart, spending, build,
archive, Git or PPT/script/package action. Other owners' edits remain theirs.

Self-review: inspected current source and both frozen contracts; tested the
installed click boundary in addition to pure derivations; separated actual
locks/recovery, cached loads and optional completion; included the late refresh
change; kept intermediate failures and owner/browser evidence attributed.

**Next handoff:** [Main Supervisor] — FYP-1 Integration for its already-owned
final combined/bundle and browser checks, unchanged runtime/PPT/package custody
and records integration. Review is frozen; no extra owner/reviewer wake,
notification loop, native Run or Initiator approval is requested.
