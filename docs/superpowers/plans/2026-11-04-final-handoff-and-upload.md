# Flower Lab final handoff and upload implementation plan

Approved by the user's final-refinement acceptance and explicit request for an image-upload option.

**Goal:** Deliver one current editable 32-slide presentation and matched team materials, with an obvious working image upload in the existing Flower Lab.

**Architecture:** Preserve the Botanical Composition deck, changing only slide 29's follow-up explanation and slide 30's demonstration example plus matching speaker notes. Reuse the existing upload/source registration and frozen A17/B17 inference pipeline. Main owns browser and artifact delivery; the existing demo owner handles only the small UI/test change.

**Global constraints:** No training, teacher execution, GPU rental, service restart, allowance reset, Git push or replacement of the demo design. Preserve existing user tabs, model receipts, dirty worktree and earlier delivered artifacts. Uploaded images have unknown reference labels. Selecting a file does not run models. A Run action must explicitly state A17 + B17 and return actual completed scores; exact cached outputs must say Load. Use authentic images only. Keep 32 visible editable slides, all notes, native charts/workbooks and tables. Keep Q&A separate.

**Completion record (4 November):** All four tasks completed. Visible upload and two reviewer-discovered interaction fixes passed 10 upload / 107 focused / 725 frontend tests. Actual browser accepted JPEG/PNG, rejected unsupported files, preserved cancellation, and completed one explicitly requested uploaded-photo blur input (A17+B17; two student forwards, zero teacher forwards; request 4bd6aee9e2c443909c1c890c043b231b). Saved main route and desktop sizing verified without touching user tabs. Final deck opens without repair in native PowerPoint; all 30 unchanged slides render pixel-identically to the accepted source, pages29/30 visually reviewed, all32 scripts' Say fields match notes. Six reading PDFs (46pages) visually reviewed. Final46-member ZIP read back byte-for-byte with CRC/hashes verified; prior files preserved. Detailed handoff: docs/presentation/LEAFLAB_FINAL_HANDOFF_20261104.md.

## Task 1: Visible upload (demo owner)

- [ ] Add a failing test for an `Upload photo` action beside `Change photo`, using the existing file input, JPEG/PNG acceptance and no implicit model call.
- [ ] Implement the minimal HTML/CSS/event change in `apps/decision-playground/flower-lab.html`, `.css`, `.mjs`; retain existing dialog upload.
- [ ] Guard busy/pending work and show invalid-file errors visibly outside the closed dialog. Test cancellation and existing-source retention. No backend changes or browser access by this owner.
- [ ] Run focused and full frontend tests. Record exact changed files and red/green proof in `docs/presentation/LEAFLAB_FINAL_UPLOAD_AUTHOR_20261104.md`. Do not commit unrelated files.

## Task 2: Actual browser verification (Main)

- [ ] Use the single owned Ego workspace 6 created for this goal. Never touch user demo tabs.
- [ ] Test accepted JPEG/PNG selection, unsupported file rejection, cancellation, explicit A17/B17 behavior, result-to-photo identity and returning to the saved route. Prefer an existing upload's matching saved receipt; if a new response is needed, at most one explicit paired input, no automatic retry.
- [ ] Capture the current Passion Flower whole/Hide/class-lens/Pull-apart/Whole-study states for the guide. Save exact original/Hide pixels and compact receipt fields; never copy model files.

## Task 3: Matched presentation and scripts (Main)

- [ ] Preserve `LeafLab_Botanical_Composition_32_Slides_2026-11-04.pptx`; create a separately named final copy.
- [ ] Slide 29: explain that follow-ups use previously examined validation photos and do not replace the official test. Keep detailed results in Q&A.
- [ ] Slide 30: use actual Passion Flower whole/Hide inputs and same-class score comparison, matching the actual demo. Update notes, Member 3 and demo guide together. Keep crop/pooling teaching slides unchanged.
- [ ] Deliver a five-minute main path with optional branch slider and upload extension, a short viewport-scroll cue and static fallback. No unsupported timing/rehearsal claims.
- [ ] Use verified names only; otherwise keep the editable team line and document it as remaining team input.
- [ ] Validate native editability, chart workbooks, notes, changed-slides visuals and unchanged-slides custody. Open the final file in PowerPoint without repair and inspect the final render.

## Task 4: Single final pack

- [ ] Build current scripts/PDFs, guide, separate Q&A, readable index, authentic fallback images and source reports, excluding old decks, huge assets and private browser/model state.
- [ ] Verify PDF layouts and ZIP member bytes/hashes/CRC and links. Mark the prior pack superseded, never overwrite it.
- [ ] Report actual upload behavior, final downloads and remaining human-only rehearsal/projector/name checks.
