# Rehearsal-safe route implementation plan

> **For agentic workers:** Execute inline with verification checkpoints. The user approved the preceding review's recommendation with “ok” and “do it”. No new design approval is needed.

**Goal:** Make the existing Flowers presentation easier to finish below 21 minutes and remove the two observed section-navigation delays.

**Architecture:** Preserve the accepted 32-slide design and scientific values. Shorten the tight narration, use the existing four-minute demonstration as the default, and synchronize all notes and reading documents to a 19:00 target. Section navigation is immediate, with content-reveal effects retained. Final inspection also corrects the single visible duration label on slide 30 from five to four minutes.

**Tech stack:** Existing browser JavaScript and node:test; Artifact Tool for PowerPoint note authoring; existing native-part preservation and PDF build helpers.

## Constraints

- Preserve the current worktree and unrelated changes. No commit or push requested.
- No new inference, training, model downloads, or GPU work.
- User-owned browser tabs and drafts remain untouched. Use one new test workspace.
- Keep editable charts, tables, diagrams, photos and source-note tails byte-identical. The only allowed slide-content change is the duration label on slide 30; its position and styling remain unchanged.
- The 21-minute limit covers presentation and demonstration; Q&A is separate.
- Timing remains an estimate until a human team rehearsal is completed.

## 1. Immediate, accessible section navigation

- [x] Add regression assertions to `apps/decision-playground/flower-lab-lifecycle.test.mjs`: Pull apart and Whole study use `behavior:'instant'` even when reduced motion is off; no model request occurs; delayed-study cancellation remains intact.
- [x] Run `node --test apps/decision-playground/flower-lab-lifecycle.test.mjs`; verify the two behavior assertions fail. Observed 36 passing and two expected failures before the fix.
- [x] In `apps/decision-playground/flower-lab.mjs`, replace the two section-navigation scroll options with `{block:'start',behavior:'instant'}`. Do not alter tool motion, model execution or result selection.
- [x] Run all `flower-lab-*.test.mjs` tests and browser checks in normal and reduced motion. All 109 tests pass; headings arrive at about 20px, receive focus, and preserve the record/class and allowance.

## 2. Synchronized 19-minute presentation route

- [x] Create a separate private build directory. Reuse the completed 20-minute source files, not its once-only execution markers.
- [x] Shorten tight narration while retaining scientific meaning. Fresh pronunciation-expanded timing widened the original list to slides 1, 2, 3, 5, 6, 10, 11, 15, 20, 23, 24, 25, 27 and 28. No slide now has less than three seconds spare at 110 words/minute.
- [x] Keep Member 1 at 0:00–6:30; Member 2 at 6:40–13:20; Member 3 starts 13:30. Use demo 14:00–18:00, conclusion 18:00–19:00. Hard return 19:40, hard finish 20:40.
- [x] Use exact original `3b25ac03` and Hide `7657a5ec` responses in the default demo. Keep is optional, not a required hunt through the Reel. Describe saved versus new execution accurately.
- [x] Update three member scripts, run sheet, demo guide, team guide and PowerPoint notes. Retain all source-note tails.
- [x] Count pronunciation-expanded words with separate operating time; test 95–110 words/minute with 3–5 seconds per non-demo slide. Slowest tested scenario is 20:14; all scenarios stay below 21 minutes, not a measured human rehearsal.
- [x] Finalize PowerPoint, inspect all 35 final reading-PDF pages and verify all 32 note/script mappings. The native preview has 31 pixel-identical pages; slide 30 changes only its duration label. All charts, tables, geometry and other visual parts remain identical.
- [x] Deliver a revised pack with checksum manifest; verify all 51 payloads in the 52-member archive after creation. Preserve the prior edition.

## 3. Final handoff

- [x] Record browser outcomes, timing estimates and limits. Task-owned browser workspace 10 closed; user tabs untouched. Private PowerPoint validation copy closed after native PDF export.
- [x] Prepare one verified package, editable deck, slide preview and separate sharing PDFs. Human rehearsal and projector checking remain explicitly outstanding.

Final handoff: [rehearsal edition](../../FLOWER_LAB_REHEARSAL_HANDOFF_20261104.md).
