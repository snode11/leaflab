# Open-image Workshop Implementation Plan

> Execute with executing-plans in the existing managed worktree. Route bounded
> implementation through the registered CV and Presentation owners, not new
> agents. Main integrates and operates the browser/native service.

**Goal:** Replace the two-photo restriction with an image library/local uploads
and visible blur/grayscale challenges, without replacing the liked demo.

**Architecture:** Extend the existing private journal/service and static
workshop. Retain immutable command/source identities and all prior records.
No changes to frozen scientific model helpers or previous demo source.

**Stack:** Existing Python/Pillow/local CPU service, vanilla JS/CSS, Node tests,
pytest, Ego browser. No dependencies/downloads.

## Global constraints

The [design](../specs/2026-10-30-open-image-workshop-design.md) is authoritative.
204 existing training references; uploads ≤8 MiB / 20 MP, JPEG/PNG, max 16.
64 cumulative pairs only via an explicit immutable closed-resume extension;
1 GiB workspace / 25 GiB free reserve. ≤8 real QA pairs. Old history/PPT intact.

## Task 1 — sources, transformations and cumulative continuation (existing CV)

Files: `tools/serve_counterexample_workshop.py`, optional focused helper
`tools/workshop_sources.py`, `src/leaflab/app/demo.py` (operator max_jobs only),
`tests/presentation/test_counterexample_workshop.py` and focused new source tests.

Consumes the API/source schema in the design. Produces the library/source
routes, blur/grayscale kinds, source restoration and `--extend-limit 64`.

- [x] RED tests: `make_input(raw,'grayscale',None)` has equal RGB channels and
  original dimensions; `make_input(raw,'blur',None)` equals GaussianBlur(4).
  Reject bounds for either. Run focused pytest and verify missing-feature fail.
- [x] Implement exact transformations, with no resizing or invented scores.
- [x] RED generated catalogue/upload tests: 204 deterministic sources; exact
  hash/dimensions; null upload reference; duplicate bytes registration; corrupt,
  multi-frame, oversized, too-small and unknown MIME refusal; no engine calls.
- [x] Implement source registry and routes with cookie/origin/body limits,
  hash-bound canonical library reads and exclusive private upload writes.
- [x] RED resume/limit tests: all old receipts preserved, default16 unchanged,
  one explicit extension to64, repeat receipt no duplicate, conflict refusal,
  source/byte mutation rejection and unchanged failed-attempt accounting.
- [x] Implement extension and bounded operator max_jobs; no runtime/science edits.
- [x] Run affected generated suites; hand off exact CLI/API and test evidence.
  No native/browser/server action by owner; no Git writes.

## Task 2 — meaningful photo freedom (existing Presentation)

Files: `apps/decision-playground/workshop.html`, `workshop.css`, `workshop.mjs`,
optional `workshop-picker.mjs`, new `workshop-picker.test.mjs`.
Do not edit Main-owned `workshop-model.mjs` or CV-owned backend.

Consumes source/API contracts above and Main's plan/candidate/comparison helpers.
Produces searchable library, unbiased selection, upload and whole/stress actions.

- [x] RED pure-picker tests for all 204 entries, search without score filtering,
  injected random index over full library, null reference and unsafe image URL.
- [x] Implement picker, thumbnail loading/failure, class labels and local-only
  upload, with exact source hash/dimensions verified before use.
- [x] Integrate whole/stress actions; source changes never start model requests.
  Distinguish draft, running, completed and previous-source results.
- [x] Update every old two-photo/string-split assumption, null reference copy,
  tray/ledger/lens/exports and persistence. All source metadata remains bound.
- [x] Preserve visible toolbar/reserved scroll area, theme and desktop sizes;
  no static counters or supplied study results used as new image responses.
- [x] Run focused Node tests/checks; hand off. No browser/native/Git actions.

## Task 3 — pure orchestration contracts (Main)

Files: `workshop-model.mjs`, `workshop-instruments.test.mjs`, `workshop.test.mjs`.

- [x] Add RED expectations:
  `plan('whole',id,b,w,h).map(x=>x.kind)` equals `['original','control']`;
  stress equals `['original','control','blur','grayscale']` with null bounds.
  `candidateClasses(row,null)` returns actual A/B classes only.
  `comparisonSpec(blur,control).mode === 'wipe'` with null bounds and same canvas.
- [x] Run Node RED, implement these exact contracts, then GREEN; reject unknown
  plans and preserve existing crop/sweep/control and four-trial tests.

Main checkpoint: 6 new tests failed for the expected absent behavior, then
24 focused tests passed. Also distinguish completed blur/grayscale response copy.
Fresh live read: 16/16 completed (one additional user cover), no active request.
No maintenance or new native inference performed yet; preserve all sixteen.

## Task 4 — integration, native/browser verification and handoff (Main)

- [x] Integrate both owners, run all affected Node/Python tests. One combined
  independent review via existing C, then Main closes scoped findings.
- [x] Read live state/exact PID, preserve current session metadata. Only if
  quiescent stop its exact owned process gracefully; verify closure and receipts.
- [x] Once-only closed resume of same workspace/port with extension receipt;
  read back old IDs/counts before any new inference. No old job replay.
- [x] In a new owned browser workspace test chooser/search/random/upload and
  malformed/decode failures without touching protected tabs. Run ≤8 native
  pairs through explicit actions on two additional photos, retain all outcomes.
- [x] Verify control parity, actual inputs/full vectors, each transform, no
  implicit POST, label scopes, old/new restore, tray, keyboard/reduced motion,
  desktop screenshots and full export. Remove verified redundant QA export.
- [x] Update compact status/next/contribution/weekly/registry and capability QA.
  Finish browser once keeping the final result page; report limitations honestly.
  No automatic push, PPT work, training, GPU or new scientific claim.

Plan self-review: interfaces named, ownership separated, legacy/default tests
retained, one extension rather than reset, upload privacy and unknown labels
explicit. User delegated design/implementation; no new approval question needed.

## Final Main checkpoint

Completed 30 October 2026, approximately 15:39 UTC. All 16 prior raw receipts
remain unchanged; eight new paired CPU checks completed, now 24 used / 40
remaining under one immutable cumulative 64 extension. A further closed resume
deployed Main's save-accounting fix without another extension or native replay.
147 Python / 81 Node tests pass; actual source/transform/browser/export checks
and settled desktop screenshots were inspected. One existing C review remains
REVISE C0/I1/M0, its I1 closed by Main's RED→GREEN repair, not a second ACCEPT.
Owned browser space 39 finished exactly once with p1 kept and the 204-photo
library open; protected user tabs untouched. Temporary duplicate QA artifacts
removed after verification. [Complete handoff](../../WORKSHOP_OPEN_IMAGES_20261030.md).
