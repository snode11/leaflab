# Visible Teaching Selection Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for this bounded repair in the existing isolated checkout. Main implements and browser-tests; the existing evaluation owner provides the combined milestone review.

**Goal:** Every teaching-input choice has an immediately visible consequence beside the control.

**Architecture:** Keep the controlled recipe/view selection and frozen results. Put the ten input choices, a large authentic capture and its recorded coordinate frame inside one native dialog. Main-page input controls open that viewer; A/B continues changing the symbolic teaching connections. Native modal focus and explicit return preserve the originating page and notebook.

**Tech Stack:** Existing React 19, TypeScript, scoped CSS, node:test, Ego browser. No dependency installation.

## Global Constraints

- Keep Tomato default and the current Flowers theme. No model inference, training, teacher extraction, invented per-view outputs or study changes.
- Preserve existing dirty work, all user browser spaces and unsaved notebooks. Do not commit, push or replace the served A-091 preview.
- Keep the 10 MiB build cap and storage protections; reuse dependencies by a temporary symlink. Preflight passed with N = 25,165,824 bytes.
- UI-only open/closed state is ephemeral; exact recipe/view selection stays in the existing store.

### Task 1: Test and implement visible selection

**Files:** `apps/contact/src/light-table/FlowersTeaching.tsx`, `teaching.css`, `LightTable.tsx`; `apps/contact/tests/flowers-teaching.test.tsx`, new `teaching-inspector.test.tsx`.

**Interfaces:** Existing `TeachingSelection` remains unchanged. Body receives optional `inspectorRef`, `onInspect(opener?: HTMLElement)` and `onCloseInspector()`; the wrapper owns native dialog lifecycle. Main-page selection calls both `onChange({...selection, viewIndex})` and `onInspect(opener)`. Dialog choices call only `onChange` and keep keyboard focus on the chosen tile.

- [x] Write regressions: opening and diagram controls request the viewer; all ten views expose matching image URI, index and bounds there; no fabricated outputs; invalid/unavailable source stays explicit; global chapter shortcuts ignore an open dialog.
- [x] Run `node --import tsx --test tests/teaching-inspector.test.tsx` and observe missing-inspector failures before source edits.
- [x] Replace the disconnected picker/strip with the focused viewer. Use `<dialog aria-labelledby="teaching-inspector-title">`, `showModal()`, explicit close and cancelled Escape handling. Return focus to the opening control. Keep exactly one actual selected image in the main method illustration and one enlarged inspection image, never a fake teacher image.
- [x] Size the viewer so the picture, location and ten options fit together at 1280×800. Use existing ivory/forest/lilac tokens, object-fit contain, visible pressed/focus states and no queued or infinite animation. Keep unavailable/retry state visible inside the viewer.
- [x] Run focused teaching tests/typecheck, then build with the unchanged manifest cap.

### Task 2: Verify and hand off

**Files:** New isolated preview outside Git, `docs/VISIBLE_TEACHING_SELECTION_QA_20261028.md`, existing-owner review, compact project records.

- [x] In one new browser test space, exercise every input choice, A/B, keyboard selection, Escape/focus return, diagram-to-viewer selection, reduced motion, source/image failure and no global navigation behind the dialog. Inspect rendered screenshots at desktop sizes.
- [x] Verify fixed metrics, notebook exact return and Teach → Compare → Tomato flow; no model modules or write requests in the read-only preview.
- [x] Obtain one combined review from existing Member C on 6.1 Sol Max. Repair findings within this milestone. Final ACCEPT C0/I0/M0; Main's native Tab finding was corrected and checked within the same milestone.
- [x] Run one final proportional suite/typecheck/build after stabilization. Record exact checks and limitations, update five project records, remove only the temporary dependency symlink, retain the new result page for the user. No Git integration or new expert ZIP is requested. See `docs/VISIBLE_TEACHING_SELECTION_QA_20261028.md` for 956 passes, final served-byte proof and actual browser handback.
