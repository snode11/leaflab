# Tomato full-demo audit — Member B, 2 November 2026

**DONE: bounded code audit and corrections verified; browser acceptance remains
with Main.** Baseline: [current real-controls record](DEMO_REAL_CONTROLS_20261102.md).
Worktree: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

## Concrete defects and user-visible fixes

| Root cause | Reproduced effect | Correction |
|---|---|---|
| Apply bounds cleared the accepted rectangle before validating its replacement. | Blank, undersized or out-of-bounds entries deleted a valid crop and made its completed result previous. | Validate/commit the replacement directly; rejection preserves bounds and the completed binding. |
| Pointer-down cleared the draft before a gesture completed; an existing frame kept its completed label while moving. | Cancelled/too-small gestures lost the rectangle; a moved preview could still read “Completed crop.” | Keep the accepted rectangle until valid release. Preview reads “Draft · no prediction”; cancellation restores the existing display. |
| Every UI setter incremented draft revision even when coordinates were identical. | Applying unchanged numbers, resetting to the same crop, clicking without moving, a clamped arrow and reselecting the same preset made a current result look stale. | One small UI commit helper skips identical bounds. Real changes still create unscored drafts; session admission is unchanged. |
| Missing crop output used the same interpretation branch as an invalid score vector. | Normal whole-photo-first use displayed “Ranking unavailable” and “Paired interpretation unavailable.” | A neutral “Crop · no result yet” row and plain comparison guidance. Existing `canRun` gates the Run wording; pending/working requests do not invite another Run. Failed work is not described as never run. Malformed present vectors still remain visibly unavailable. |

The last issue was also reported by Main from browser17 after an explicit
whole-photo run. B reproduced it using generated state, without opening the
real image or running a model. Main's runtime observation is not B's verification.

No new instruction card, proxy button, handler, endpoint, model or scientific
calculation was introduced. Existing source selection, keyboard modifiers,
saved/native routes, previous/current results and recovery remain in place.

## Verification and provenance

Systematic debugging and TDD were used before production edits:

- Invalid coordinates: **1F/1P → 2P** controller suite.
- Cancelled/undersized gestures and drag feedback: **2F/2P → 4P**.
- Five no-op edit paths: isolated **5F → GREEN**, controller suite **9P**.
- Expected empty crop: **3F/30P → 33P** renderer suite. Request-state self-review
  then exposed overly broad “not run” copy: **5F/31P → 36P**.
- Added a passing audit check for actual Shift/Alt keyboard edits and verified
  an unfinished gesture cannot submit. Final controller + renderer: **46P**.

One proportional final presenter verification, after a single stable rebuild:

```sh
node --test apps/presenter/tests/*.test.mjs
node tools/build_presenter_entry.mjs --check
```

Result: **189 passed, 0 failed, 0 skipped/cancelled**; deterministic entry check
passed. Five changed JavaScript files passed `node --check`; EOF/whitespace
checks passed and no builder temporary remained. Generated tests cover source
and route return, exact display restoration, rejection/failure/pending recovery,
GET-only known-ID recovery, no automatic request, geometry and keyboard controls.
They use fake local boundaries, not native models, real data or a browser.

## Exact changed files

- `apps/presenter/app.js` — transactional/no-op crop UI handling.
- `apps/presenter/presenter-view.mjs` — missing-crop interpretation only.
- `apps/presenter/tests/presenter-app.test.mjs` — reusable generated controller
  fixture and nine additional acceptance cases; existing long flow retained.
- `apps/presenter/tests/presenter-view.test.mjs` — five additional state cases
  and the revised missing-crop expectation.
- `apps/presenter/presentation-mode.mjs` — existing deterministic generated entry.
- `docs/DEMO_FULL_AUDIT_TOMATO_20261102.md` — this report.

Final source SHA-256s: app
`2e578126a65837ebcb9876abf044dc202b80ad3a6e5863623ae8a29e990b3c89`;
view `ccc74fc1ade012310faa1d98b4ce6737b50d9c888e1bf06d4b441fbe405ca383`.
Bundle: **241,283 bytes**, SHA-256
`7c50a79c3724de189f6f8f8474cc2b5691ef8e55aacc9b96daba8289792df005`.
Of its 12 compiled sources, only app/view changed. Session, native client,
geometry, display persistence, route/bootstrap and measured-branch modules are
byte-identical to the prior bundle's source bindings. Shared `demo.*`,
`workshop.*`, CSS, PPT and scientific records were not edited.

## Self-review, limits and next handoff

The commit helper changes UI revision only for an actual bounds change; it
cannot revive a failed request or change captured output pixels/scores.
Cancellation cannot publish its preview. Invalid coordinates remain rejected.
No result is invented for missing input, and scientific limitations stay visible.
The generated fixture is not a real DOM/layout or pointer-device acceptance test.

The 2 MiB source/test/bundle write preflight passed. No dependency, native/model,
GPU, browser, remote, runtime restart, archive, Git or publication operation.
No claim of complete browser/PPT alignment, user usability acceptance, improved
recognition, diagnostic validity or grade is made.

Rubric effects: Demo / Implementation Efforts, technical communication and
reproducible result provenance. Assumption: the existing session remains the
input/request authority. No labels, prompts, parsers, metrics or values changed.

Next: **Main Supervisor** rechecks the reported browser case and crop gestures,
integrates other owners' audit/PPT work, and routes the combined stable delta
for the existing review. No blocker in the Tomato source slice.
