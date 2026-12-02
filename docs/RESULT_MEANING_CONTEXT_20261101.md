# Three-view context experiment — Task2 handoff, 1 November 2026

Status: focused implementation and generated checks complete; Main's source
review, combined frontend verification and actual browser acceptance remain
pending. No runtime or scientific readiness claim is made here.

Owner: existing `[Support Supervisor] — Computer Vision and PyTorch`, under
Main's explicit app-integration assignment. Sources are the approved
`docs/superpowers/specs/2026-11-01-result-meaning-spatial-evidence-design.md`
and Task2 of the corresponding implementation plan.

## What the user now sees

One question: **How does retaining the selected region or its surroundings
change each student's answer?**

Three primary columns, in fixed order:

1. Whole image · PNG control, with actual A/B scores when measured and the
   existing manual source-window editor. Its editor preview is explicitly not
   the completed PNG receipt; the actual input has its own receipt link.
2. Selected region retained: original full canvas, grey outside the manual
   rectangle; actual completed input and A/B results remain separate from the
   draft preview.
3. Surroundings retained: the same rectangle removed/greyed, retaining its
   surroundings. This is not a semantic flower/background segmentation.

One explicit **Run 3-view comparison** action uses the existing serial
`execute(protocol.kind,protocol)` path. Partial results use “Complete missing
views”; when only the auxiliary is absent, “Complete auxiliary check” is
explicit. Completed conditions are not presented as new execution.

The existing fourth condition is not hidden: **original-byte auxiliary
control** has a separate status/receipt and inspection action. The original
request order stays `original → control → keep → cover`; no schema, selection,
native input derivation, admission, model math or transport is changed.
Three primary views provide six A/B answers; a fully new four-condition plan
also has the auxiliary's two answers. Actual cost is always the declared
plan's exact new/reused/other-recorded count, not “three new requests.”

The main footer still shows the existing missing-input cost and remaining
allowance. The secondary count explicitly names its declared bounds and shows
all four conditions. Existing failed, invalid or unresolved owners stay
recorded; they are neither zeros nor new/retry candidates.

## Pure receipt contract and controller wiring

`contextExperimentView(protocol,fullRows)` in the existing served
`workshop-protocols.mjs` returns a deeply frozen source/geometry-bound view:

- `views`: whole PNG, keep, cover; each has request, status, ID, exact bounds,
  area, checked input SHA and measured A/B values or explicit null.
- `auxiliary`: the original-byte request's independent status/receipt.
- `completed/total/failed`: primary-view accounting, total3.
- `request_counts`: total4, new/missing, reused/valid completed, and other
  recorded attempts. These categories partition the declared plan.

It reconstructs the unchanged canonical protocol, uses the first exact
source/hash/request owner and does not replace a failure with a later duplicate.
Before exposing completed scores it verifies full canvas geometry, the actual
102-class vectors/winners, native result request IDs and matching root/A/B
input SHA/dimensions. These are receipt checks, **not a new checkpoint-file
validation**. Existing native checkpoint/result validation remains authority.
The incoming winners and scores remain unchanged; tracked-class differences
use the same whole-PNG baseline semantics as before. If that control is missing
or failed, a valid changed-input winner can still be shown, but its baseline
and delta are null, never fabricated zero.

The controller derives this context from its already-hydrated full record map;
no fetch, endpoint, server, route, restart or new module was added. The existing
`protocolView`, protocol serialization, execution owner and export contracts
remain intact. Full exports retain all original raw receipts and declared
protocols, so the additive presentation can be reconstructed without narrowing
the stored outcomes.

All matching-source rounds retain their original declared indices/order,
including incomplete and failed rounds; no outcome ranking. New rectangles
are drafts. During local preview the earlier keep/remove scores are labelled
previous measurements, with recorded bounds; the whole control remains bound
to the same source. A source/hash/geometry/context mismatch clears primary
attribution and prevents stale receipt inspection. Drawing, keyboard movement,
Tighten, restoring rounds and inspection never invoke Run.

## Verification

- Storage preflight passed for a bounded1MiB source/test/handoff write budget.
- Observable model/controller RED: **7 failed /30 passed**, covering absent
  context derivation, explicit auxiliary accounting and complete round context.
- Observable UI RED: **4 failed**, covering the three-view question, missing
  whole/auxiliary, stale draft labels and primary/auxiliary inspection.
- A later source-mismatch regression was observed RED, then corrected at the
  context guard; source mismatch cannot keep completed-primary attribution.
- Final focused run: **78 passed,0 failed** across the three owned test files.
- Three production JavaScript syntax checks passed. Existing keyboard,
  pointer/matrix/letterbox, frame coalescing, range/focus, reduced-motion,
  no-execution and round-selection tests remain green. The pre-duel Scan/Zoom
  serialization pins and exact four-request Duel plan checks remain green.
- Only generated metadata/vectors and simulated DOM/event ports were used.
  No actual photograph, image bytes, runtime receipt, model or browser was read
  or operated. Main's supplied471-test baseline and historical77used/51left/
  cap128 checkpoint are not independently reverified or changed by this work.

Focused reproduction, from the exact assigned worktree:

```sh
cd /Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification
node --test --test-reporter=spec \
  apps/decision-playground/workshop-protocols.test.mjs \
  apps/decision-playground/workshop-experiment-view.test.mjs \
  apps/decision-playground/workshop-experiments.test.mjs
node --check apps/decision-playground/workshop-protocols.mjs
node --check apps/decision-playground/workshop-experiment-view.mjs
node --check apps/decision-playground/workshop-experiments.mjs
```

## Scope, assumptions and limits

Assumes the existing full native receipts preserve their documented IDs,
shared A/B input identity and fixed A17/B17 model validation. Receipt metadata
missing those bindings is unavailable/invalid rather than guessed. Scores are
uncalibrated closed-set scores, not correctness, disease diagnosis, attention,
causal evidence, optimal-region selection or representative accuracy. This
manual rectangle experiment does not supply segmentation truth.

The responsive changes reuse the existing theme, type, natural-ratio SVGs,
desktop/mobile grid and reduced-motion behavior; no dependency or theme system
was installed. UI Styling guidance influenced only hierarchy, readable cards,
responsive containment and existing keyboard/focus preservation. Actual
1280×900/1440×1000 layout, clipping, source/task returns and real receipt display
still need Main's browser QA. No browser, service/native operation, Python/server
edit, real image/model/runtime-data access, GPU/SSH/provider/network/spend,
installation, Git operation, new route or PPT/script/archive edit occurred.

Affected rubric: proposed usability/reproducibility/method-communication support
for Prototype Demo and Demo / Implementation Efforts only; no scientific
result, status/score/grade, protocol/Gate approval or public/submission change.

Files changed by this owner in this Task2 only:

- `apps/decision-playground/workshop-protocols.mjs`
- `apps/decision-playground/workshop-experiment-view.mjs`
- `apps/decision-playground/workshop-experiments.mjs`
- `apps/decision-playground/workshop-experiments.css`
- `apps/decision-playground/workshop-protocols.test.mjs`
- `apps/decision-playground/workshop-experiment-view.test.mjs`
- `apps/decision-playground/workshop-experiments.test.mjs`
- `docs/RESULT_MEANING_CONTEXT_20261101.md`

Self-review: unchanged four-condition request plan and serial execution path;
source/hash/geometry/first-owner binding; same actual A/B input identity;
no fake zero/control; separate original-byte receipt and cost; stale drafts
labelled; every declared round retained in order; one Run; no auto requests;
no edits to Main's Reel/transport/workshop/Python or B/PPT scope. The required
read-only storage guard internally inspects Git metadata; there was no direct
Git command or mutation. No broad suite or runtime acceptance was substituted
for Main's remaining checks.

Next handoff: **Main source/integration review → existing C combined review →
Main's one combined frontend verification and actual browser acceptance**.
This owner freezes the stable scoped files; no native action follows here.
