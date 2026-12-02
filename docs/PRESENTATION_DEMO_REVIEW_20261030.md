# Presentation-aligned demo — combined Member C engineering review

Date: 30 October 2026. Reviewer: [Member C] — Evaluation and Reproducibility.

Outcome: **ACCEPT — Critical 0 / Important 0 / Minor 0** for this bounded internal engineering review. The recorded interruption/cue finding is closed by the narrow verification below; staging/preservation and the corrected cross-workspace route retain their earlier passing evidence. The review is now frozen. This is not new scientific, institutional, external or human approval. Main owns final browser/visual acceptance and actual preservation checks.

## Scope and authority

Reviewed the approved presentation-alignment design/plan, its earlier alignment contract, the unified-workbench preservation checkpoint and the operated-demo run sheet. Implementation scope: `tools/stage_presentation_workbench.py` and its generated tests; additive `presentation-trail.mjs`, `presentation-mode.mjs`, `presentation.css` and their two generated test files. Reviewed the frozen B candidate and Main's notified cross-workspace correction. No unrelated dirty-tree review, production/test edit, browser, native runtime, real assets, PowerPoint or Git operation was performed by C.

All relative source references below are in `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

Criteria: exact six-stop saved route; original-engine ownership of images/results/branches; no native actions or result substitution; truthful correction/regression/population cues; observable-state waits and honest failure/cancel/retry; explicit Explore; source-only once-only staging preserving the old preview and deck.

## Closed Important 1 — interrupted-transition and cue-state authority

Initial source evidence: `apps/presenter/presentation-mode.mjs:157`–`170`, together with `presentation-trail.mjs:31`–`37` at the first reviewed functional snapshot. The following paragraphs retain the original reproduction as history, not a claim about the corrected candidate.

`go()` preserved the prior successful rail index when a transition failed, but the bridge could already have changed the underlying task/image. The renderer still published that prior stop's scientific heading/cue. Separately, `syncTomatoCue()` did not respect the interruption: an ensuing image mutation could change the rail index and clear its error without an explicit retry.

Two generated, in-memory reproductions composed the **actual** `PresentationMode` and `SavedPresentationBridge` with the existing test fixtures. They did not use a browser, image bytes, native service or transport:

1. Successfully open Tomato stop 0, then attempt branch stop 3 with the required receipt unavailable. Observed: transition returned false, rail index remained 0 and error was visible, but engine task was `flowers` while the heading still said “Three supported labels.” Thus an explicit error exists, yet the retained scientific cue no longer describes the visible task.
2. Hold the saved close-view transition, choose Cancel, and await its failure. Observed: index 0 and an explicit cancellation. Then complete the already-requested saved view and invoke the normal enhancement path representing its DOM mutation. Observed: index became 1, the error became empty and transition observers remained zero. This is passive cue synchronization clearing a cancellation, not a leaked observer or duplicate submission.

The helper-level cancellation cleanup was sound; the missing contract was the mode/renderer interruption state. No score fabrication or native call was observed.

Accepted correction by Main: retain a failed/canceled, unconfirmed rail state until deliberate Retry, direct stop selection or Explore. `presentation-trail.mjs:33`–`40` now renders neutral pending/error headings and cues, with no current-step badge or scientific speaking claim when unconfirmed. `presentation-mode.mjs:135`–`138` makes the partial app inert until explicit recovery/Explore; `:158`–`159` prevents passive synchronization while an error exists. The error-aware Previous action rejoins the last confirmed stop, and `dispose()` releases inert state. No protected-engine rollback or result mutation was introduced.

Closure acceptance checks:

- Compose the real bridge and mode; fail after a cross-task partial transition. Require neutral/unconfirmed copy rather than a Tomato claim over Flowers.
- Cancel a held view, then deliver its late completion and enhancement. Require cancellation to remain explicit with no silent successful-stop selection.
- Explicit Retry/direct selection must recover; ordinary successful manual Whole/Wider/Close cue synchronization must still work.

All were independently verified. The two new interruption tests, the existing explicit failure/Explore/rejoin test and ordinary Tomato cue-sync test passed. C also repeated both original reproductions with the actual bridge and mode: the partial Flowers failure stayed neutral/unconfirmed/inert; a canceled late image completion retained the cancellation and prior confirmed index; explicit retry recovered; ordinary subsequent cue sync worked; disposal released inert state. No browser or transport was used.

## Verified staging and preservation boundary

`stage_presentation_workbench.py:32`–`84` validates all inputs before its first write: matching canonical source root; a fresh canonical destination outside the protected source/presenter/Contact roots; exactly the declared original 14 files, optionally already accompanied by all three additions; pinned original hashes/sizes; required entry/import shape; and a 256 KiB cap including composition metadata. No directory scan decides membership.

Only the staged index is transformed to import the additive mode/CSS. Other declared source bytes are copied unchanged. Canonical presenter and Contact roots/pins remain in place. Exclusive private writes/readback and composition-last publication appear at `:85`–`100`. Existing or partial destinations refuse rather than overwrite/resume. The helper neither serves nor creates a native owner.

All **21 generated stager tests passed** independently, including the fresh-teammate 17-source case, missing/drifted/oversized/symlinked inputs, destination aliases/overlap, no overwrite, original-root byte preservation and injected metadata failure. These are generated preservation checks, not an independent hash audit of the live 55374 preview or final PowerPoint.

## Verified guided interface and closed owner findings

- Six immutable manual stops cover Tomato whole/changed pixels, correction 74, its measured branches, regression 4 and the complete A/B study. Timing labels are speaking guidance, not timers. Population/uncalibrated-score/crop-truth/no-ensemble limitations are explicit.
- The additive entry imports the original engine and reads its existing read-only inspection hook. It uses existing DOM controls; it has no transport, native client, score recomputation or direct session setter. The comparison guard rechecks saved Flowers mode immediately before the click. Existing unresolved request ownership refuses instead of being reset.
- Case IDs and expected outcome/image IDs are checked before guided selection. Manual 74/4 choices select truthful stops; 254 is explicitly reserved for Explore. Branch controls use the original receipt-aware launch and measured mode controls. Study return verifies the selected photograph and saved mode.
- Missing/disabled actions, unavailable photos/receipts and pending operations fail explicitly; waits observe state/load/mutations rather than sleeps. Transition observers clean up on success/cancel. The now-closed Important finding concerned subsequent rail semantics, not this observer cleanup.
- Main's actual browser found the cross-workspace tool lookup defect. Main corrected `SavedPresentationBridge.tool()` at `presentation-mode.mjs:37`–`40` to select the existing workspace before its tool. The corrected fixture refuses a tool absent from that workspace. Independent tests passed cross-task and all-stop forward/reverse paths; this owner finding is closed in code.
- Main reports an additional browser-found card-height/caption issue and duplicate guided handoffs. Its scoped additive CSS fix preserves intrinsic card height and hides only guided duplicates, leaving full tools available in Explore. Final geometry/readback is Main-owned, not verified by C's generated fixtures.

## Initial proportional verification retained as provenance

| Independent C check | Observed result |
| --- | --- |
| `python3 tools/storage_guard.py --preflight --incoming-bytes 2162688` | Passed; generated test/report budget, no files changed by guard. Main also declares 64 MiB admission covering the milestone and report. |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src /opt/anaconda3/bin/python -m pytest -q tests/leaflab/test_presentation_workbench.py -p no:cacheprovider` | 21 passed in 0.38s. |
| `node --test apps/presenter/tests/presentation-trail.test.mjs apps/presenter/tests/presentation-mode.test.mjs` | 20 passed, 0 failed after the cross-workspace fix. |
| Two composed real-mode/bridge generated interruption probes, in memory | Reproduced Important 1; no source edits or real resources. |
| `node --check` for both presentation modules | Passed. |
| In-memory AST parse of stager and its tests | Passed under Python 3.11.15. |

The table records the first review; the two negative interruption reproductions no longer hold after correction. At that point Main reported 87 full presenter checks and 91 affected Python checks passing, with the visual-regression test being incorporated. Those remain historical owner reports, not a C full-suite replay.

## Narrow final closure

Fresh command:

```sh
node --test --test-name-pattern='partial failure stays neutral|cancelled transition cannot become|manual Whole, Wider and Close|the UI preserves its last successful stop' apps/presenter/tests/presentation-mode.test.mjs
```

Observed: **4 passed, 0 failed**. Two additional in-memory composed bridge/mode scenarios repeated the exact original failure and cancellation paths with the corrected assertions described above. `node --check` passed for both presentation modules. Storage preflight with `--incoming-bytes 131072` passed before this compact report update. No stager, full-suite, browser, asset or scientific replay was needed for closure.

Main reports 90 Node tests passing at this closure checkpoint, with final count verification and actual browser checks still Main-owned. Its notified browser observations include the normal route, correction/branches/regression, complete-study modal return and the scoped card-height correction. Main is finishing blocked-receipt/cancel/recovery and desktop geometry checks on the final owned preview. These are attributed operator observations, not C's independent browser or human acceptance.

The preservation checkpoint records the existing 14-source preview on port 55374 and the unchanged scientific data/model roots. The new entry is deliberately a **separate saved session**, not a migration of old unsaved browser state. Main retains custody of the actual old-preview/source and PowerPoint hash checks. C did not contact that server, read private assets or open/hash the presentation file.

## Rubric, limitations, self-review and handoff

Rubric impact: demonstration completeness, implementation, reproducibility and honest technical communication. No grade, new recognition gain, causal mechanism, statistical approval, healthy/background rejection capability or field-reliability claim follows from this UI work. Existing scientific labels, outputs, parsers, populations and protocols remain unchanged.

Assumptions: operator-selected composition/canonical roots are the intended retained sources; source files stay immutable while an overlay is staged; no hostile same-owner filesystem replacement is attempted between checks. The stager is once-only and intentionally does not repair partial output. Browser geometry, exports, actual source/PPT preservation and protected user tabs remain Main's evidence obligations. Human rehearsal/projector and comprehensive accessibility acceptance remain separate.

Files changed by C: only `docs/PRESENTATION_DEMO_REVIEW_20261030.md`, created for the combined review and updated in place for closure. Main authored the notified integration/browser/interruption corrections; existing A owns staging and existing B authored the additive trail/mode/CSS/tests. C used the existing fixture helpers only in memory for diagnostics. No owner was woken or replaced.

Self-review: waited for B's freeze, checked Main's narrow workspace correction, distinguished generated evidence from operator claims, reproduced the finding with the actual collaborating classes and then verified those same paths after correction. The original failure evidence is explicitly historical; no recorded C finding remains open. No broad historical/scientific review, real model run or external approval was introduced.

Next handoff: [Main Supervisor] — FYP-1 Integration for the already-planned final visual/preservation checks and clean handback. This local engineering review is frozen. No further C audit, new team, scientific rerun or Initiator approval cycle is requested.
