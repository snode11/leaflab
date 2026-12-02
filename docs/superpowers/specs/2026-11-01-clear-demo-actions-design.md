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
