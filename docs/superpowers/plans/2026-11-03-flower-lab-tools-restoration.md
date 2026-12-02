# Flower Lab tools restoration implementation plan

> **For agentic workers:** Execute inline with test-first changes and browser verification. This restores the existing approved tool inventory; it does not introduce another redesign.

**Goal:** Restore the earlier workshop's useful image experiments inside Flower Lab, with one image stage and persistent A17/B17 answers.

**Architecture:** Reuse `workshop-protocols.mjs` for Keep/Remove, nine-region covering and five-level zoom. Reuse `workshop-tiles-model.mjs` for exact permutations and the matched intact-grid control. Extend the existing Flower Lab model/editor/view modules, not a wrapper or iframe.

**Tech Stack:** Native ES modules, Canvas, existing local inference service, Node tests, Ego browser.

## Global constraints

- No new training, remote GPU work, checkpoint changes, cap extension or backend changes.
- Keep `/demo`, `/workshop`, native journal and the presentation untouched.
- Preview, selection and animation never execute models. Only the existing explicit Run does.
- Preserve every failed/unfavorable result. Unmeasured slots stay unmeasured; no fabricated response map.
- Preserve draft and selected response separately. No hidden-draft Run and no stale image beside new scores.
- Test restored plans by loading compatible saved records; do not spend more inference just to test the interface.

## Design decision

Retaining only three generic tool buttons concealed important capabilities. Restore seven clearly named tools in one visible rail: Crop, Keep / Remove, Pixel Reveal, Region Scanner, Zoom Ladder, Tile Lab, Stress. Each operates on the same source and uses the same Run/Load control. Multi-input experiments get a numbered outcome strip with completed, missing and failed slots; selecting a completed slot loads that exact input and both answers. Tile editing is drag-to-swap with click-pair and keyboard alternatives. Inspector, branch calculator, pixel divider, source library, Response Reel and Whole study remain.

## Tasks

- [x] **1. Canonical declarations and saved restoration** — test-first canonical Keep/Remove, scan, zoom and tile declarations, exact controls, source identity and saved-input restoration.
- [x] **2. Direct image interactions** — shared rectangle, nine scanner zones, movable zoom focus, drag/click/keyboard tile swapping, unified Undo, exact integer boundaries and tiny-source guards.
- [x] **3. Connected controls and outcomes** — seven visible tools, same image/model cards, complete batch outcomes, failed/unmeasured states, no inference on navigation.
- [x] **4. Browser and regression verification** — 694 frontend tests (76 Flower Lab), actual saved batch/gesture/inspection flow, 1440×900 and 1280×720 visual checks, no new inference. See the dated handoff for evidence and limits.

No commit or push is included in this user request.
