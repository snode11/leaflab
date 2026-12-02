# Real native controls — Member B handoff, 2 November 2026

Status: **DONE; native slice verified and frozen for Main integration.**
Authority: [design](superpowers/specs/2026-11-02-real-controls-design.md) and
[plan](superpowers/plans/2026-11-02-real-controls.md), native Tomato task only.
Workspace: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

## Change and boundaries

- Only the applicable existing Run is primary: whole photograph before its
  current baseline; crop after that baseline and a valid, unscored draft.
  Completed repeats stay available but secondary. No draft means no crop Run.
- Unavailable/checking/reading/rejected/working/pending states retain the
  existing disabled guards and have no primary Run. `canRun` and `isCurrent`
  remain the unchanged owners of these facts; styling grants no authority.
- One plain `p.native-action-help` sits inside the real toolbar:
  “Tomato Compact · fixed checkpoint · local CPU. Edits stay drafts until you
  run them.” It has no button role, tab stop, action, handler or hover logic.
- The empty answer panel says “The answer appears here.” It describes pinned
  whole-photo/completed-crop results rather than repeating a large Run command.
- Previous/current outputs, crop bounds/bytes, all score displays and diagnostic
  caveats are preserved. The explicit unavailable-service saved route remains.
  `nextAction` is unchanged and read-only; there is no new proxy.

Main owns shared guide removal, navigation, `demo.css`, actual browser checks
and the single combined review with C. This change uses Main's existing plain
`.native-action-help` style; **no additional CSS request**. Shared marking of
the enabled real button only reinforces the toolbar's own primary/secondary
classes. No app/session/client/server/scientific changes were needed.

## Exact files changed

| Path | Final bytes | SHA-256 |
|---|---:|---|
| `apps/presenter/presenter-view.mjs` | 25,047 | `97e9928e2a2ca7bcbc7f559fadd4eecdd73a8b4ffefa8d07b9c6623421bbc9ec` |
| `apps/presenter/tests/presenter-view.test.mjs` | 22,145 | `6d8779e10550c5f3463352cc5268f1a90f41f1adaa23b586f7c853d0f35830d3` |
| `apps/presenter/presentation-mode.mjs` (generated) | 239,974 | `237b4cccde1cfb6d433288a434d4577c873394f48cac3dbf201260c2a9313c04` |
| `docs/REAL_CONTROLS_NATIVE_20261102.md` | — | This handoff |

## Evidence and verification

TDD and plan-execution skills kept the correction presentation-only. Before
production changes, the rendering suite gave **12 failed / 19 passed** for
the competing primary Runs, missing plain help and old empty-panel instruction.
The same command then gave **31 passed / 0 failed**:

```sh
node --test apps/presenter/tests/presenter-view.test.mjs
```

After stabilization, one existing-builder write regenerated the entry. Fresh
focused verification: **59 passed / 0 failed / 0 skipped**:

```sh
node --test apps/presenter/tests/presenter-view.test.mjs apps/presenter/tests/presenter-next-action.test.mjs apps/presenter/tests/presenter-app.test.mjs apps/presenter/tests/presentation-bundle.test.mjs
node tools/build_presenter_entry.mjs --check
```

All three changed JavaScript files passed `node --check`. Source/entry whitespace
and EOF checks passed; no `.presentation-build-*` temporary remained. Exact
task-entry hashes confirm `app.js`, session and client unchanged. The descriptor,
completed-card/score-interpretation section and Flowers renderer are byte-exact.
The deterministic entry contains 12 source modules: **only presenter-view
changed**; the other 11, lazy initialization, seven exports and sole external
`/demo.mjs` import remain unchanged. No Git command or broad suite was run.

## Self-review, limitations and handoff

Tests use generated state and the existing fake controller boundary, not actual
inference. They cover baseline/draft/completed/new-source states, pending and
unavailable guards, plain help, prior-result retention, no render-side transport,
and unchanged exact result interpretation. No fabricated prediction, usability
approval or performance improvement is claimed. Layout at desktop widths and
actual keyboard/browser behavior still require Main's owned browser checks.

Assumptions: existing session admission validates drafts; Main's shared CSS is
loaded as designed. Main reported the 24 MiB storage preflight passed; this
slice created only small source/test/document changes and the bounded entry.
No browser, native/model, remote, real-image/data, dependency, PPT or Git action.

Rubric impact: Demo / Implementation Efforts and technical presentation clarity;
source-bound reproducibility and truthful result communication are preserved.
No change to labels, prompts, parser, evaluation, model or empirical claims.

Next: **Main Supervisor** integrates the shared/CV changes, performs the one
combined verification/browser check, and routes the stable delta to C. No blocker.
