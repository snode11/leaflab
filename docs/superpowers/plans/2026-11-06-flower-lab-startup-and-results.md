# Flower Lab: reliable startup and connected experiment results

Approved by the user: fix startup, keep the image and results together, and verify one real live experiment in the browser. Preserve the presentation and all existing scientific results. No training or GPU rental.

## Design

Keep the existing Flowers visual theme and all tools. Put a compact selectable outcome strip immediately below the active image for multi-input experiments. Selecting an outcome updates the exact saved input and both A17/B17 answers in place, without jumping up and down the page. Keep draft and completed-response attribution distinct. Restore startup through the existing private journal; never reset the allowance or replay a completed command. Provide an idempotent local opener with clear failure output, and graceful service closure for future explicit stops.

## Global constraints

- Existing linked worktree is dirty and user-owned; no Git staging, commit, reset or branch changes.
- Preserve saved model outputs, private journal, uploaded images and the 160-command grant.
- No changes to presentation, scripts, research metrics, trained weights or existing tools.
- Only Main may operate the real service, browser and native inference.
- One new explicit paired CPU input, using A17 and B17; existing controls may be loaded.
- No automatic inference, native retries, background training or cloud actions.

## Tasks

1. [x] UI: test-first compact batch strip inside the image column, stable selection/focus, no forced page scrolling; keep exact binding and every outcome. Owned files: flower-lab.html/.css/.mjs, flower-lab-view.mjs and focused tests.
2. [x] Startup: diagnose absent owner, validate terminal journal and inputs before any post-exit assessment; add tested single-owner opener and graceful SIGTERM handling; start existing journal once without limit change. Explicit idle stop/restart verified closure18 and generation19.
3. [x] Review task diffs and correct defects. Fresh final totals:559 frontend and224 related backend tests. UI follow-up review approves with no remaining findings; startup review has no blocking findings.
4. [x] Browser: isolated Ego space2; all seven tool gestures/entry states, both supplied uploads, library search, exact saved batch selection, keyboard focus/scroll, Pull apart, branch calculator, study return, reduced motion, replay and export. Visually inspected1440×900/1280×720; actual1000×720 draft/saved stage heights match. One real crop completed;450 prior files and final presentation package hash verified unchanged.
5. [x] Deliver app link, one-click opener, concise browser verification and live result. App remains locally available with no automatic experiment running. Delivery record: `docs/demo/FLOWER_LAB_STARTUP_AND_LIVE_CHECK_20261106.md`.

## Verification

Node built-in Flower Lab tests; Python generated journal/startup tests; actual browser at 1440×900 and 1280×720. Final completion requires observed native completed response, not a simulated or replayed test.
