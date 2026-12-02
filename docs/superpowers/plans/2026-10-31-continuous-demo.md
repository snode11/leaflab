# Continuous demo and Tile Lab implementation plan

> **For agentic workers:** Execute inline with executing-plans and checkpoints.
> Use a bounded existing read-only reviewer after implementation. Main owns all
> native/browser/service work; scientific owners remain frozen.

**Goal:** One connected demo with a new direct image-layout experiment.
**Architecture:** Additive shell/allowlisted bridges; native tile transform under
the existing sole workshop command owner; independent display/draft controller.
**Tech stack:** Existing vanilla modules, CSS/SVG/canvas, Python/Pillow, Node tests.

## Constraints

Follow paired design. Keep all old routes/features/theme/user work/PPT/results.
No training, teacher, GPU, rental, download, cap reset/extension, commit or push.
Existing linked worktree is already isolated; no install/new framework needed.

## 1. Exact native tile protocol

Create `tools/workshop_tiles.py`, `tests/presentation/test_workshop_tiles.py`.
Modify `tools/serve_counterexample_workshop.py` only for closed tile descriptor,
transform/metadata, static routes and same-origin frame permission.

Interfaces: `validate_order(order)->list[int]`,
`tile_geometry(width,height)->dict`, `tile_input(raw,order)->bytes`,
`tile_metadata(order,width,height)->dict`. Request:
`{command_id,case_id,kind:'tiles',bounds:null,order:[nine integers]}`.

- [x] RED exact permutation, odd/exif source RGB, no interpolation, closed field
  names, identity control, native dedup/failure/admission budget and closed resume.
  `tile_input(png,[0,1,2,3,4,5,6,7,8])` equals source crop to multiples of3.
- [x] GREEN implement pure transform and integrate sole native owner; identity
  condition and cache key include order. Legacy descriptors remain byte-compatible.
- [x] Run new fixtures and all114 earlier generated Python checks; no real model.

## 2. Tile Lab controller and all-tool integration

Create `apps/decision-playground/workshop-tiles-model.mjs`, `workshop-tiles.mjs`,
`workshop-tiles.css` and matching Node tests. Modify workshop shell/controller,
navigation/model/reel names and static asset list.

Interfaces: `tileOrder(order)`, `swapTiles(order,a,b)`,
`tilePlan(source,order)`, `tileSnapshot(source,order)`,
`restoreTiles(saved,source)`, `tileReadout(row,control,names,draft)`;
`connectTiles({state,current,names,photo,execute,recover,remember,show,inspect})`
exposes `open/close/refresh/restoreRow`. Only parent `execute` may submit.

- [x] RED protocol/source/order arithmetic, key backward parity, exact session
  copies, busy guard, honest cards/empty states and seven same destinations.
- [x] GREEN pointer/click/keyboard swap, deterministic Scatter, undo/restore,
  exact canvas preview, explicit Test/cost/recovery; native response stays named
  previous if draft changes. Reuse accepted conditions; no drag-triggered POST.
- [x] Connect session/export and exact reopen; all earlier controls remain.
- [x] Run full decision-playground Node suite, syntax and diff checks.

## 3. Continuous shell and bounded bridges

Create `apps/decision-playground/demo.html`, `demo.css`, `demo-model.mjs`,
`demo.mjs` and tests. Add a saved embedded bridge in presenter code (own module
or bounded `SavedPresentationBridge` extension) and workshop's compact façade.

Scene API `open({scene,caseId})` allows tomato/flowers/branches/study/regression;
lab `open({caseId,tool})` permits existing source IDs/seven tools and never runs.
`getContext()` returns task/source/hash/selected/native lock only, no outputs.

- [x] RED scenes/path allowlists, exact source handoff, busy/pending refusal,
  missing branch source explicit return, one lazy frame load, failed transition
  keeps previous scene, no run/POST dependency in shell.
- [x] GREEN four main scene buttons, optional branch mixer, stable shared header,
  no duplicated child mastheads, alive inactive frames, previous/next context,
  keyboard/focus/reduced-motion handling. Entry `/demo` starts Tomato.
- [x] Add child-frame same-origin guard; no arbitrary commands/URL/messages.
- [x] Run presenter, shell, workshop and generated server tests.

## 4. Deploy once, actual-browser QA, handoff

- [x] Read current lightweight state and service birth, bind prior receipt hashes
  once. Only quiescent closed service resumes once to same journal/cumulative cap.
- [x] One new owned browser workspace; do not reclaim prior user result tabs.
  Test continuous Tomato/Flowers/branches/lab/all-tools route, exact source carry,
  user drafts preserved, unsupported-photo branch state, errors and readiness.
- [x] Operate real tile pointer swap, click/keyboard/undo/restore/scatter; verify
  draft no calls, one explicit identity+altered native test if capacity permits,
  exact output pixels/cards/captures/all102/reel/reopen/export and prior bytes.
- [x] Actual1294×853/1600×1000 screenshots, reduced motion, native cap unchanged,
  no unbounded retries; bounded internal review and close important findings.
- [x] Update status/next/weekly/contribution/registry and final operation handoff.
  Retain result page; leave PPT/old routes unchanged, no publication.

## Completion evidence

[Final operation handoff](../../WORKSHOP_CONTINUOUS_DEMO_20261031.md).
313 Node/141 generated Python checks pass; actual full-route desktop browser
and two native tile pairs verified. Prior58 receipt/input bytes unchanged;
60 complete/4 remaining/cap64. Native output/display pixel mismatch was found
and fixed with a hash-verified intact-grid PNG, then independently verified.
All60-trial export payload checked in memory, no duplicate117MB file. Internal
review findings closed; actual projector/timed human rehearsal remain. Native
fault/ownership cases are generated fixtures, not deliberately failed real runs.
No new training/teacher/GPU/PPT change or publication.
