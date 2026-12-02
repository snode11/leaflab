# Clear actions — workshop Task2 handoff

Owner: `[Support Supervisor] — Computer Vision and PyTorch`, under Main's
bounded implementation assignment. Status: source slice frozen for Main/C
verification, not final demo acceptance.

Worktree: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.
Requirements: [approved design](superpowers/specs/2026-11-01-clear-demo-actions-design.md)
and [plan Task2](superpowers/plans/2026-11-01-clear-demo-actions.md).

## Delivered interface

`workshop-execution.mjs` exports the pure `workshopNextAction(state, source,
tool, local)` derivation. Paint, Tiles, experiments, Reel and Compare expose
read-only `getNextAction()` methods. The workshop root selects the active
controller, derives Bench facts locally and publishes `nextAction` through its
existing context.

The frozen descriptor is `{phase, title, detail, stamp, action}`. Phases are
`edit`, `ready`, `waiting`, `recover`, `complete`, `blocked` and `inspect`.
`action` is null or a frozen `{kind, id, label}` using the plan's closed IDs.
No getter invokes a control, persists state, decodes pixels, submits work or
creates a native request identity. Existing plan builders, execution handlers,
recovery ownership and scientific calculations remain the authority.

- Missing/invalid edits give the relevant drag, paint, swap or focal-point
  instruction. Active pointer/range/tile gestures must finish before Run.
  An unavailable experiment editor is blocked, not offered as a focus action.
- Ready plans name **A17 + B17**, the exact missing paired-input cost and local
  CPU execution. Zero-cost plans say **Load**, **0 new inputs**, **no models**.
- Completion requires the same source/hash, exact declared input, completed
  receipts and the controller's validated current display. Older displayed
  answers do not complete a changed draft. Further Compare is optional.
- Saved comparison, class/branch views and Reel describe model-free inspection.
  What-if branch changes are never described as model execution.
- Preparing/queued/processing/loading states have no action. Pending requests
  retain recovery, not fresh Run. Receipt custody failure and failed conditions
  do not auto-retry. Pixel loading cannot conceal an already owned recovery.

The display-only stamp binds the source ID/hash/dimensions, local plans and
selection, transient edit state, current receipt identity/status, pending/busy
ownership, enabled-control facts, runtime availability and remaining allowance.
Paint/tiles/rectangle request keys are internal only, never visible guide copy.
The stamp is not a substitute for native admission or an execution capability.

## Stable selector handoff

Main must re-read context and revalidate source/tool/stamp/action at the explicit
guide click, then resolve only the existing connected, enabled, visible target.
Getters do not dispatch. Do not add an alternate execution handler.

| Closed ID | Existing target |
|---|---|
| `bench-whole` | `#whole` (supported ID; current Bench guide derives region plans) |
| `bench-region` | `#test` |
| `bench-editor` | `#draft` |
| `paint-run` / `paint-editor` / `paint-recover` | `#paint-run` / `#paint-canvas` / `#paint-recover` |
| `tiles-run` / `tiles-editor` / `tiles-recover` | `#tile-run` / first enabled visible `#tile-grid [data-origin]` / `#tile-recover` |
| `experiment-run` | first enabled visible `#experiment-lab [data-action="run"]` |
| `experiment-editor` | unique active `#experiment-lab [data-guide-editor]` |
| `experiment-recover` | visible enabled `#experiment-lab [data-action="recover"]` |
| `compare-run` / `compare-editor` / `compare-edit` / `compare-recover` | `#md-run` / `#md-editor` / `#md-edit` / `#md-recover` |
| `capture-strip` | first visible `#md-capture-strip [data-md-capture]` |
| `reel-play` / `reel-inspect` | `#reel-play` / `#reel-inspect` |

`data-guide-editor` marks exactly one existing focusable control: Scan's Protect
checkbox, Zoom's focal-point button or Duel's source SVG. It creates no new
configuration or execution authority. Existing coordinates/keyboard behavior
are unchanged. `compare-edit` is an explicit non-inference edit control.

Bench and Reel have **no fake local recovery target**: they expose
`recover` with `action: null`. Main must retain the original generic receipt
banner in this phase. `choose-source` is not currently emitted by this slice;
the existing source chooser remains separate.

## Verification and provenance

Only generated metadata/vectors, pure models and minimal DOM ports were used.
Observed RED cases covered missing action derivation/controller integration,
the experiment editor marker, an unopened experiment's null cache, unknown
prototype tool names, pending recovery versus pixel loading, invalid rectangles
and the disabled experiment editor. The last isolated test visibly failed with
`edit` instead of `blocked`, then passed after the bounded correction.

Final focused command:

```sh
node --test --test-reporter=spec \
  apps/decision-playground/workshop-execution.test.mjs \
  apps/decision-playground/workshop-paint.test.mjs \
  apps/decision-playground/workshop-tiles.test.mjs \
  apps/decision-playground/workshop-experiments.test.mjs \
  apps/decision-playground/workshop-experiment-view.test.mjs \
  apps/decision-playground/workshop-reel.test.mjs \
  apps/decision-playground/workshop-comparison.test.mjs
```

Result: **116 passed, 0 failed**, exit 0. `node --check` and a read-only
trailing-whitespace check passed on all eleven changed JavaScript files. No
broad frontend suite, bundle rebuild, browser or live journal check was run by
this owner. Main owns those final checks; C owns the combined review.

The last Main-supplied runtime snapshot was 81 used / 47 remaining / cap128 /
0 active. This is supplied provenance, not independently verified here or a
claim about current runtime state. No inference or allowance change was made.

## Files changed by this slice

Production:

- `apps/decision-playground/workshop-execution.mjs`
- `apps/decision-playground/workshop.mjs`
- `apps/decision-playground/workshop-paint.mjs`
- `apps/decision-playground/workshop-tiles.mjs`
- `apps/decision-playground/workshop-experiments.mjs`
- `apps/decision-playground/workshop-experiment-view.mjs`
- `apps/decision-playground/workshop-reel.mjs`

Focused tests:

- `apps/decision-playground/workshop-execution.test.mjs`
- `apps/decision-playground/workshop-paint.test.mjs`
- `apps/decision-playground/workshop-experiments.test.mjs`
- `apps/decision-playground/workshop-experiment-view.test.mjs`

Handoff: `docs/CLEAR_ACTIONS_WORKSHOP_20261101.md` (this file).
Other owners' edits in the shared worktree are preserved, not attributed here.

## Rubric, assumptions and limitations

Affected criteria: Prototype Demo and Demo / Implementation Efforts, through
clearer action/effect/provenance communication and testable display behavior.
No scientific result, score, grade, rubric acceptance or project gate changes.

Assumptions: the unchanged local controls correctly own execution/recovery;
the shared adapter performs fresh click-time validation; Main preserves generic
recovery when no local target exists. Cached plans are display facts only.
Synthetic tests do not establish actual browser usability, real-model behavior,
native admission, current counts, accessibility acceptance or human/projector
approval. Those remain Main/C's bounded final verification.

Self-review: existing request/control order, transforms, probabilities, metrics,
model/checkpoint/class-order code and native ownership were not revised.
No Main guide/CSS, presenter, Python/server/transport, PPT/ZIP, deployment,
dependency, real image/model, provider, GPU, spending or experiment action was
performed for this slice; no Git mutation or worktree switch occurred.
During context reconciliation an obsolete `635e35f` review prompt caused
read-only academic-root source-object inspection; it was stopped after the
current assignment was confirmed, with no historical or current file changes.

## Next handoff

`[Main Supervisor] — FYP-1 Integration` receives this frozen slice and selector
contract. Existing Member C completes the combined source review; Main alone
completes actual-browser, full frontend/bundle and unchanged-artifact/runtime
checks. No later scientific/native/resource action is authorized by this handoff.
