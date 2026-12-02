# Task workspaces Implementation Plan

> **For agentic workers:** Use inline executing-plans in the existing isolated
> worktree; the user's standing direction is to implement without a fresh approval
> loop. Reuse the existing reviewer at the completed milestone, no replacements.

**Goal:** Restore the liked image workshop and organize access by Tomato/Flowers
instead of an artificial four-chapter tour.

**Architecture:** The parent shell owns task/view navigation only. Existing child
engines remain alive and authoritative. A task-aware coordinator remembers exact
workshop source/hash/tool and rejects unsupported saved evidence handoffs.

**Tech Stack:** Existing vanilla JS modules, semantic HTML/CSS, Node tests, Ego.

## Global Constraints

Existing results only; zero new training, GPU work or model submissions in QA.
Preserve all60 completed trial IDs, cap64/remaining4. No PPT changes, service
restart, model deserialization, download, repeated native audit, commit or push.

### Task 1: Task-aware scene coordinator and saved evidence

Files: `apps/decision-playground/demo-model.mjs`, `demo-model.test.mjs`,
`apps/presenter/presentation-mode.mjs`, `tests/presentation-mode.test.mjs`.

Interface: `WORKSPACES`, `sceneSpec(scene).task`,
`DemoFlow.goWorkspace(task)` and existing `go(scene, options)`.

- [x] Add failing tests for two real tasks, last-view return, upload hash/tool
  preservation across Tomato, and read-only `tomato-evidence` ownership.
  Example assertion:
  `assert.equal((await flow.goWorkspace('flowers')).caseId,'upload-example')`.
- [x] Run Node tests and observe the missing behavior, not a syntax failure.
- [x] Implement metadata and separate remembered lab context. On lab return use
  the remembered source only when departing Tomato; retained Flowers handoffs
  continue to carry the actual selected source. Pass/confirm its exact hash.
- [x] Implement Tomato evidence by opening the existing saved Tomato view then
  `[data-action="drawer"][data-value="tomato-screen"]`; require actual open drawer.
- [x] Run both suites; retain all lock, hash, compensation and no-native tests.

### Task 2: Replace tour chrome with task/view navigation

Files: `apps/decision-playground/demo.html`, `demo.mjs`, `demo.css`,
new `demo-workspaces.test.mjs`.

Interface: `button[data-workspace]` selects remembered task view;
`button[data-scene]` selects explicit view. Parent never calls a model API.

- [x] Test no numbered tour/Next control; both tasks and all optional views
  exposed, semantic current state and no native transport in shell.
- [x] Run the new suite and observe failure against current four-chapter shell.
- [x] Implement compact task header/contextual view row; preserve shared source
  status, errors, motion control, export delegation and all existing child tools.
- [x] Exercise the strict button selectors, dynamic task labels and lock behavior
  with generated coordinator tests. Run all affected Node suites.

### Task 3: Real browser, review and handoff

Files: `docs/WORKSHOP_TASK_WORKSPACES_20261031.md` and compact existing project
status/next/contribution/weekly/registry/team records. Private QA in existing
LeafLab-Counterexample journal directory, no duplicate expanded result tree.

- [x] Create one new Ego task, leaving prior user spaces untouched; record all60
  IDs via lightweight metadata. Test only display/cached operations.
- [x] Verify Tomato/evidence, Flowers workshop/all7 tools, compare/branches/study,
  unsupported source, last-view/image/tool/draft restoration and reduced motion.
- [x] Inspect actual desktop screenshots at1294×853 and1600×1000 plus short720h;
  fix demonstrated layout issues. Verify zero new native calls/unchanged IDs.
- [x] Run full source-only Node/generated-Python suites and whitespace checks.
- [x] Request one bounded existing-team review; resolve material findings and
  rerun proportional checks. No new scientific or independent human claims.
- [x] Update records, finish browser once keeping final page, report structure
  and genuine limits. Leave work uncommitted and PPT unchanged.

## Execution closeout

Completed inline.335 Node and162 generated Python checks pass;153 actual layout
assertions across three sizes and actual image/return/keyboard tests verified.
Existing review findings closed. A first cached-layout test assumption and the
full-width-scrollport measurement were corrected transparently in the private
proof, without altering scientific outputs. All60 trial IDs/4 remaining intact;
no new model submissions, training, GPU, PPT changes, service restart or push.
Browser task4 finished once, keeping p1 on the updated Response Reel. Worktree
retained as-is. Current handoff: `docs/WORKSHOP_TASK_WORKSPACES_20261031.md`.
