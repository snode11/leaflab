# Presenter Live Experiments Implementation Plan

> For agentic workers: execute through the registered persistent owners, not
> replacement temporary agents. Main coordinates and performs actual native QA.

**Goal:** Make the accepted image workbench support real crop experiments and
real paired Flowers inference with existing frozen CPU models.

**Architecture:** Optional same-origin `/presenter/` mount, dependency-free
presenter front end, unchanged native experiment/pair endpoints and pinned
models. Source code is separate from private asset/data/workspace storage.

**Tech stack:** Python standard library and existing pytest environment;
JavaScript modules, Node built-in tests, existing browser and CSS; existing
Python3.11/Torch2.11 CPU environment only for Main's actual checks.

## Global constraints

Read the approved [design](../specs/2026-10-28-presenter-live-experiments-design.md).
Tomato first; Flowers theme; current app/user work preserved; no new training,
GPU/rental/provider action, weights/downloads/dependencies, scientific changes,
credentials in logs/argv, or automatic commit/push. Test-first for changes.
Storage preflight covers source/staging, temporary files and private result
storage; use the existing linked `codex/team-demo-2026-10-26` worktree.

## Task 1 — optional native mount (existing A)

Files: create `src/leaflab/app/presenter_assets.py` and
`tests/leaflab/test_presenter_assets.py`; minimally extend
`src/leaflab/app/server.py`. Do not edit model engines or existing front end.

Interface: `read_presenter_asset(url_path)` returns None or
`(bytes, mime, status, extra_headers)`. Absolute `LEAFLAB_PRESENTER_ROOT` contains
`PRESENTER_ASSETS.json`, `demo/`, and retained evidence with its own manifest.
Bound read paths, SHA/size/MIME, symlink/traversal/nonregular files, GET-only and
entry cookie are enforced. Missing configuration does not shadow old routes.

- [ ] Add generated tests requiring valid entry/static read, private entry
  cookie, exact Host/Origin policy, no ML import, unchanged old route, corrupt
  bytes/missing asset/symlink/traversal refusal and explicit unavailable state.
- [ ] Run `PYTHONPATH=src <existing-python> -m pytest -q
  tests/leaflab/test_presenter_assets.py`; verify new-feature failures.
- [ ] Implement the minimal optional mount using the reviewed external patch
  as provenance, preserving the current Handler's authentication boundaries.
- [ ] Run the new tests and existing contact/static/authentication tests.
  Return exact commands/results and owned paths; no real model execution.

## Task 2 — live input operations (existing B)

Files: adopt verified authored code from the reviewed external prototype into
`apps/presenter/{index.html,app.js,styles.css,native-client.js}`; create small
geometry/session modules and Node tests under `apps/presenter/tests/` as needed.
No binary assets, large demo-data copies, node_modules or changes to App.tsx.

Interfaces: preserve `window.LEAFLAB_DATA` for saved evidence. Reuse
`NativeClient.run(task, preparedImage, {region,onStatus,signal})`,
`recover({onStatus,signal})`, `checkNative(task)` and `prepareNativeImage(file)`.
Original Tomato uses `region:null`; free crops use oriented integer
`[left,top,right,bottom]`, minimum32×32. Flowers uses the unchanged paired
endpoint. One serial client across tasks; no POST for view/replay/detours.

- [ ] Write failing pure tests for pixel mapping/clamping/reverse drags/minimum
  bounds and candidate-versus-completed/stale-result/known-request ownership.
- [ ] Run `node --test apps/presenter/tests/*.test.mjs` and record expected reds.
- [ ] Implement native-first primary actions only when readiness admits the
  pinned service; expose explicit saved replay and own-photo selection.
- [ ] Implement a crop draft on the original image and explicit run. Keep the
  baseline pinned and display only request-bound completed crop scores/pixels.
  Draft/current candidate and previous completed input remain distinguishable.
- [ ] Implement actual Flowers A/B run from supplied or own bytes, no live
  teacher, stale replay, silently reused prediction or automatic failed retry.
- [ ] Keep old design/evidence, accessible drag/keyboard alternatives, precise
  reference/uncalibrated-score wording and reduced-motion behavior.
- [ ] Run all owned Node tests and syntax checks; return commands/paths and
  source sizes. No actual model invocation; Main performs it after integration.

## Task 3 — bounded private bundle and actual checks (Main)

Files: create a reproducible staging helper under `tools/` and focused tests;
prepare a private `LeafLab-Presenter-Live-20261029` folder outside Git. Copy only
necessary verified private assets/data/evidence, authored UI and manifests;
reuse canonical weights in place. Never overwrite the active review bundle.

- [ ] Inventory/preflight256MiB for bundle, private workspace/results, QA and
  scratch. Write failing staging tests for SHA/source drift, bounds and no
  overwrite; implement/admit the bounded bundle. Keep manifest and source pins.
- [ ] Baseline backend/generated tests before applying integration. Read owner
  handoffs and source diffs. Fix narrow integration issues with tests.
- [ ] Start a fresh private native server in the canonical existing environment,
  existing legacy root and new optional presenter root. Print only port/PID,
  never the instance token/cookie. Preserve old servers and browser workspaces.
- [ ] Use a new browser workspace for this implementation goal. Operate the
  original→free crop→adjusted crop and real Flowers correction/regression route,
  one own-file path, detour return/export and failure/recovery states. Inspect
  actual screenshots; verify real identities, CPU execution and worker closure.
- [ ] Keep bounded receipts and all real submissions accounted for. No automatic
  native resubmission after uncertainty; recover the known request first.

## Task 4 — one combined review and handoff (Main + existing C)

- [ ] Obtain one affected-surface independent internal review after stabilization;
  resolve material findings with focused tests, not repeated owner-wake cycles.
- [ ] Re-run proportional final source/static/serving/browser checks, including
 1280/1440 layouts, keyboard, motion, previous-input retention and export binding.
- [ ] Supply a realistic operated research-investigation script with actual
  actions and about350–400 meaningful words, not165seconds of prescribed pauses.
  Treat five minutes as a rehearsal budget and retain the short saved fallback.
- [ ] Provide a clean Tomato-first handoff with useful per-session inference
  capacity, preserve QA receipts and user states, stop only task-created unused
  QA processes, and remove only redundant task scratch after active-consumer
  checks. Update compact project/contribution/weekly/registry records.
- [ ] Report completed capability, native evidence, residual scientific/device
  limits and any real training need. No new training is expected. Slides follow
  only after the demonstration is usable; no PPT is authored in this change.
