# Clear actions — native presenter handoff

Owner: [Member B] — Vision-Language Models and Prompting. Milestone: 2026-11-01.
**DONE — native slice frozen for Main integration and the one combined C review.**

Authority: [approved design](superpowers/specs/2026-11-01-clear-demo-actions-design.md)
and [Task 1 plan](superpowers/plans/2026-11-01-clear-demo-actions.md), plus Main's
later explicit choose-source addendum. Main owns the shared guide/adapter/CSS;
CV owns workshop descriptors. No scientific or runtime authority was changed.

## Interface and behavior

Exported from presenter-view.mjs:

    presenterNextAction({session, task, view, tool, inspecting, editing})

app.js exposes its result at LEAFLAB_WORKBENCH.getState().context.nextAction.
The descriptor and its optional action are frozen, with exact keys:

    {phase, title, detail, stamp, action}
    action = null | {kind, id, label}

| Phase | Native meaning / next action |
| --- | --- |
| edit | Choose a photo, or create an editable starting rectangle after the whole result. No model run. |
| ready | Required explicit Run whole or Run this crop, only when existing session.canRun permits it. |
| waiting | Actual preparation, metadata check, submission, queue, processing, recovery or active edit. action is null. |
| recover | Existing matched known owner; explicit same-ID GET recovery only. No fresh Run. |
| complete | Current same-source whole/crop pair; optional Continue to Flowers, not another required run. |
| blocked | Rejected input, unavailable metadata or unresolved/unconfirmed owner. No Run. A no-model chooser/check may be offered. |
| inspect | Saved replay / retained evidence / Flowers comparison. Model-free optional navigation or real-controls mode switch. |

The queue copy does not claim processing. Failed attempts retain older results;
a new photo requires its own whole result, and a changed draft its own crop Run.
Creating a starting rectangle and switching from replay do not infer anything.
Flowers evidence never labels a Tomato navigation as return to the same photo.

The bounded deterministic stamp carries source/hash/dimensions, selection and
draft versions/bounds, intents, replay/readiness/error flags, current completions,
tool/view, editing/inspection flags, and known request/owner status and captures.
It includes full validated request IDs, not just their displayed prefix, and no
image encoding or score payload. Fixed scalar/string/region slots bound it;
generated checks verify the <=2048-character contract. It is **display identity,
not a native request ID, capability, readiness grant, cache key or admission**.

## Closed target map for Main

Selectors describe existing native top-level controls. The descriptor does not
resolve selectors, click, focus, navigate, check metadata, prepare input or run.
Main re-reads source/tool/stamp/action and checks actual visibility/enabled state
on the explicit guide click before delegating once.

| ID | Existing selector / effect |
| --- | --- |
| tomato-whole | #app [data-action="run-original"] — existing whole Run |
| tomato-crop | #app [data-action="run-crop"] — existing crop Run |
| tomato-draw | #app [data-action="center-crop"] — creates editable starting bounds, no inference |
| tomato-recover | #app .tray .mode-controls [data-action="native-recover"] — existing known-owner recovery |
| tomato-check | #app .image-surface [data-action="check-native"] — metadata check only |
| tomato-replay | #app .mode-controls [data-action="replay"] — explicit saved mode, secondary control |
| tomato-native | #app .mode-controls [data-action="native-mode"] — real controls, no automatic Run |
| tomato-editor | #app #free-crop-frame — reserved focus-only target when a draft exists; not emitted as the primary no-crop step |
| choose-source | #demo-source — existing header chooser, then native #experiment-file; no model run |

The no-crop edit step uses **control tomato-draw**; this is the specifically
allowlisted edit-control exception, not permission for other edit Run controls.
Main's later **control choose-source** exception is used for initial edit and
rejected-input blocked states. Rejected prior bytes remain blocked from Run.
The existing Own photo input remains available. No selector or code comes from
stored/native data.

Complete action is exactly:

    {kind:'tool', id:'duel', label:'Continue to Flowers'}

Tomato evidence uses scene tomato; the preserved Flowers context uses tool duel.
These are Main's existing navigation paths, not new local execution handlers.

## Important readiness / recovery edges

- Ready means only that the existing owner enables the actual Run control.
  It does not prove a model is loaded, reserve capacity or bypass revalidation.
- Recovery can be available with ready=false, a changed photo or saved replay.
  The matched earlier owner must be settled/not actively operating; its pending
  ID/client/capture still bind recovery. A new photo never changes that owner.
- getState().busy / bridge.locked can remain true solely because pending
  ownership is retained. Main's explicit idle-recovery exception is therefore
  needed, without waiving Main navigation/unconfirmed/visibility checks.
- Never target hidden modal #native-recover or #native-run. Use the visible
  tray recovery selector above. While running/checking/queued/recovering, the
  descriptor supplies no action. Incomplete or orphan ownership stays blocked.
- An already completed exact pair remains Complete if fresh metadata becomes
  unavailable; its optional continuation does not request another inference.

## Verification and provenance

Strict initial RED: **24 failed** before helper/context implementation.
Initial GREEN: **24 passed** (23 generated owner-state tests + existing generated
app-controller test). Main's choose-source addendum had **2 failed / 22 passed
to 24 passed**. Self-review's Flowers-panel navigation regression had **1 failed
/ 23 passed to 24 passed**. No expectation was relaxed to make production pass.

Final focused command:

    node --test apps/presenter/tests/presenter-next-action.test.mjs apps/presenter/tests/presenter-app.test.mjs apps/presenter/tests/presenter-view.test.mjs apps/presenter/tests/presentation-bundle.test.mjs

**48 passed, 0 failed, skipped or cancelled.** These use generated state/data,
fake DOM/image/transport boundaries and unchanged synthetic handler fixtures.
Reading the descriptor preserves snapshot/reference/request identity and emits
no publish, metadata, Run or recovery operation. Context reads introduce no
additional fake POSTs. Source/draft/intent/mode/request stamp changes are tested.
The prior compact meaning, score precision, crop-overlay and saved/Flower tests
remain green.

Five JavaScript syntax checks and scoped whitespace/operation scans pass. Remove
only the helper to recover the exact previous renderer SHA 2f20f84a…; remove the
import/context field to recover app SHA 02586169…. Thus existing handlers,
scientific math, rendering and state authority remain byte-identical outside
these additive read-only surfaces. The 12-module build changed only app/view;
the other ten, including NativeClient/PresenterSession/restore, are unchanged.
The deterministic bundle tests verify exact bytes, embedded source hashes,
unchanged seven entry exports and only /demo.mjs external. No temp remains.

The final stable bundle was rebuilt after the later requested chooser and
self-review corrections with the existing builder. No intermediate copy is
retained. Storage preflight passed with a 2 MiB bounded source/build estimate.
No broad suite was run; Main's supplied 505 baseline and runtime/cap checkpoint
are historical context, not B-queried current evidence.

## Exact files and frozen hashes

| File | SHA-256 |
| --- | --- |
| apps/presenter/presenter-view.mjs | 7b86b17e869838ecfb08eb0e1d5514cbad3e66ff8e254cf9f4237c26fe979767 |
| apps/presenter/app.js | 8315e3108be9f3d3dedc3fc60698586863a04b4165cec21954a8390b51764633 |
| apps/presenter/tests/presenter-next-action.test.mjs | 1d190ccdc1626642b57efe799cebf588fd2076744c72457233d8b5a7ec589dc8 |
| apps/presenter/tests/presenter-app.test.mjs | f8501c8be8d01bbffdbde872eb168f2e2a15e05b248190a051f1e587f58a0852 |
| apps/presenter/presentation-mode.mjs | c0bad375d42740acf44f561c838138e499044c0cdda7c156c74fdc0ca6096210 |
| docs/CLEAR_ACTIONS_NATIVE_20261101.md | This handoff |

Served bundle: **239,600 bytes**. No CSS/Main/CV file, dependency, served module,
Python/server, transport, session, model, scientific record, PPT or archive edit.
Mixed worktree changes were preserved; no staging/commit/push occurred.

## Assumptions, limits, self-review and next handoff

Assumes existing validated owner snapshots and closed Main adapter controls.
The guide is not another native owner or result validator. Model effect and
required/optional status are text, not scientific confidence/performance claims.
Rubric impact: Prototype Demo usability, implementation clarity, source/result
reproducibility and honest method communication; no grade/institutional claim.

Self-review covered all seven phases, task/source boundaries, no automatic
operation, existing enabled Run checks, retained failed/previous results, saved
mode, pending/active separation, immutable shape and stamp identity. No browser,
real result/image/model/data, native request, SSH, provider, credential, GPU,
network acquisition, installation, runtime deployment or shared-record action.

Next: Main integrates the closed chooser/draw/recovery exceptions and shared
guide, runs the single combined gate, and obtains existing C's combined review.
Main alone performs no-new-inference browser/keyboard/desktop checks with the
preserved native data and service. Actual guide layout, target visibility,
reduced motion, human/projector usability and current runtime counts are not
verified by this generated-only handoff. No B implementation blocker remains.
