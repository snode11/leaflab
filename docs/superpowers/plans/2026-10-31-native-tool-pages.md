# Native tool pages Implementation Plan

> **For agentic workers:** Inline executing-plans in the current isolated worktree.
> Reuse the existing reviewer at the stable milestone, no replacement agents.

**Goal:** Remove application iframes and principal-tool popups, preserving useful
tools, theme, exact state and recorded results.

**Architecture:** Actual top-level engine pages share navigation. A bounded
read-only same-tab handoff carries exact source/view/tool; existing native
snapshots own drafts and accepted results. Principal tool roots are normal page
sections with their existing lifecycle, no top layer or nested scrollport.

**Tech Stack:** Existing vanilla modules, HTML/CSS, Node/generated Python and Ego.

## Global Constraints

All60 completed IDs/cap64/remaining4 unchanged. No new model submissions,
training/GPU/teacher work, download, service restart, PPT change or publication.
No overwrite/removal of user work. Browser task5 only; older tabs protected.

### Task 1 — Source-bound top-level navigation

Files: existing `demo-model.mjs`, `demo.mjs`, `demo.html`; new Node route tests.
Interface: `pageURL(scene, tool)`, `rememberPage(memory, engine, scene, context)`,
`pageRequest(memory, scene, context, options)`; header installer exported
from `demo.mjs`. All URLs are fixed local routes, never provided by storage.

- [x] Write failing tests for fixed destinations/no iframe, saved-source refusal,
  exact upload/hash/tool return, last view, corrupt state and locked departure.
  Assert `pageURL('tomato') === '/demo-presenter/#tomato'` and that an uploaded
  source cannot produce a saved branch request without explicit fallback.
- [x] Observe RED, implement the smallest immutable state helpers/header, and
  observe GREEN. Handoff state uses a distinct bounded schema in sessionStorage;
  no native pending marker is fabricated. Actual engine context labels the page.
- [x] Adapt the three existing entry adapters to install the shared header and
  consume only a confirmed read-only request. Tomato saved view is remembered.
  Preserve original saved/native guards and fail explicitly on mismatched hashes.

### Task 2 — Real page sections and a single scroll

Files: `workshop.html`, `workshop-navigation.mjs`, `workshop.mjs`, `demo.css`,
`presentation-mode.mjs`, `demo-mixer.mjs` and focused tests.
Interface: `initializeToolPanels(document)` gives only `[data-lab-panel]` sections
their display lifecycle; ordinary inspectors are not intercepted.

- [x] Add failing generated tests: roots are sections, opening does not call a
  modal API, no `aria-modal`, hidden inactive panels, close dispatch once, one
  active tool, no duplicate tool navigation/main Close and no fixed-height body.
- [x] Observe RED, initialize sections before existing tools bind, then retain
  their original mask/tile/protocol/native callbacks. Ordinary inspector dialogs
  remain unaffected. Fresh ownership check runs before cross-page departure.
- [x] Apply existing Flowers tokens/proportions to native pages. One seven-tool
  strip, normal document scroll, no tool backdrop/border/Close wrapper. Inline
  primary saved-evidence pages; confirm source and no native request on return.
- [x] Run affected suites. Replace obsolete iframe-layout assertions with direct
  native-page contracts; retain source/ownership/protocol tests unchanged.

### Task 3 — Actual browser and handoff

- [x] In owned Ego task5 reproduce old nesting, then test new top-level URLs,
  no primary iframes/modal roots, all seven views, pointer/keyboard editing/undo,
  source/hash/draft/Reel return across pages, saved/regression/study and failures.
- [x] Check readable desktop1280/1294 and1600 layouts with normal page scrolling;
  inspect screenshots, no new model jobs. Verify all60 IDs/cap unchanged.
- [x] Run full source-only/generated suites, one bounded existing-team review,
  close material findings and fresh proportional verification.
- [x] Update compact status/next/contribution/weekly/registry/current handoff,
  finish the new browser once keeping the result. No commit/push or PPT edits.
