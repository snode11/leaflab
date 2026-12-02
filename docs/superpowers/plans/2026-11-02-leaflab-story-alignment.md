# LeafLab story alignment implementation plan

> Execute inline in the existing Presentation worktree. Main's story contract and explicit implementation request are the approved specification. No new design approval, team, Git action, scientific review or demo operation is opened.

**Goal:** Align the existing 44-slide presentation and three short member scripts around the connected Tomato problem, Flowers teaching test and image workbench.

**Architecture:** Reuse the accepted narration/demo helpers, select only slides 1–44 and apply explicit wording overrides. Use public Artifact Tool for narrow text and note changes. Copy only the resulting authored text nodes and changed notes into the source package, retaining every unaffected package byte.

**Tech stack:** Existing bundled Artifact Tool/finalizer, Node, Python stdlib ZIP/XML custody checks. No installation.

## Constraints

- Authority: `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md`.
- Source: `/Users/virayatta/Downloads/LeafLab_Main_Presentation_44_Slides_2026-11-02.pptx`, SHA256 `a8f76dd8242b9cb7a11be72ed41621179f7c1aa5547c7810256cbcae03cb76d2`.
- Preserve all 44 slides/order, Flowers template, editable objects, exact diagrams, tables/chart/workbook, results, units and limitations. No Q&A slides.
- Members: 1 on 1–18, 2 on 19–36, 3 on 37–44 plus unchanged five-minute demo.
- Reuse the exact demo instructions, spoken lines, conditional lines and slide 41.
- Aim for 20–25 minutes including five-minute operation; calculate actual words at 110 wpm and disclose pointing/handovers separately. Do not pad.
- Main owns guide, Q&A, native review, packaging and records. Earlier files remain untouched.
- Main's total-pack 256 MiB admission is supplied; keep this slice bounded to 96 MiB including exports, source/final previews and receipts.

## Task 1 — Narration and visible-edit contract

Files: `tools/leaflab_aligned_story_20261102.mjs`, `tests/presentation/test_aligned_story_20261102.mjs`, generated `docs/presentation/LEAFLAB_ALIGNED_STORY_NARRATION_20261102.md`.

- [x] Inspect source text and render each proposed changed slide.
- [x] Declare exact old/new visible text pairs outside diagrams, tables and charts.
- [x] Add short per-slide narration overrides and two meaningful handovers; preserve all unmodified accepted narration.
- [x] Test 44 ordered slides and member ownership, no obsolete backup sections, short cues/sentences, unchanged demo, key claim boundaries, timing and note/script equality.
- [x] Generate the complete standalone source and three member scripts from one data structure.

## Task 2 — Public edit and lossless package closure

Files: `tools/build_leaflab_aligned_story_20261102.mjs`, `tools/preserve_leaflab_story_parts_20261102.py`, `tests/presentation/test_story_parts_custody_20261102.py`.

- [x] Test source identity, protected-byte preservation, exact authored text, citation tails, missing/ambiguous edits and overwrite refusal before implementing closure.
- [x] Run the edit marker successfully once immediately before the first authoring command.
- [x] Import the accepted source, change the declared text through public APIs, assign synchronized notes, and export privately.
- [x] Reuse the existing notes-geometry adapter. Replace only declared authored text nodes and changed notes. Keep slide 41 and all demo text exact.
- [x] Finalize a new named deck with 44 slides, existing 12 native tables and slide 31 chart/original workbook. Never overwrite earlier outputs.

## Task 3 — Proportional verification and Main handoff

- [x] Freshly import/render all final slides; compare unchanged slides and inspect every changed slide at full size.
- [x] Verify 44 ordered slide/note bindings, verbatim citations, all three scripts, no Q&A slides, unchanged diagrams/tables/chart/media and final copy hashes.
- [x] Report source/final identities, visible/note changed-slide lists, actual word/time calculation, preservation evidence, files changed, assumptions/limits and rubric impact.
- [x] Hand off new PPTX and three scripts to Main; no native/browser/demo or additional scientific work.

## Verification receipt — 2 November 2026

- Seven narration tests and eight custody tests pass. The authoring marker ran once.
- Source SHA256: `a8f76dd8242b9cb7a11be72ed41621179f7c1aa5547c7810256cbcae03cb76d2`.
- Final SHA256: `5805aeb7e73e1a3eaac2a185f1806976a0bfda45e5525bb178f7cf5fd6f249c4`.
- Visible edits: 14 text nodes on slides 4, 5, 6, 16, 18, 19, 35, 36, 38, 43.
- Changed notes: 1, 2, 4, 5, 6, 16, 18, 19, 20, 22, 27, 29, 33, 34, 35, 36, 37, 38, 42, 43, 44.
- All 283 package entries retained; 252 parts byte-identical. Restoring only the declared text nodes reproduces every original slide XML byte. All 12 native table elements, chart, original workbook, 64 media parts, relationships, geometry, styles and demo slide/notes remain unchanged. All 44 citation tails remain verbatim.
- Finalizer: zero package and layout findings. All 44 final slides rendered. Ten changed slides inspected individually against source. Of 34 unchanged previews, 32 are pixel-identical; slides 29 and 33 differ by only 8 and 6 pixels respectively, maximum channel delta 1/255, with original slide XML unchanged.
- All 44 notes synchronized; three delivery copies match their generated scripts. No backup/Q&A slides or obsolete script references.
- Pacing: 1,567 non-demo words (members 636/654/277), 30 handover words, unchanged 192-word demo base within five-minute operation. At 110 wpm plus 129–215 seconds pointing and 20–40 seconds physical handovers: 22:00–23:46. Calculated, not rehearsed.
- Cleaned 72 verified task-created redundant files (31,351,338 bytes): three temporary PPTX exports, exporter inspection and 68 unchanged-slide previews. They are reproducible from the retained source/final files. Ten changed-slide source/final preview pairs and compact receipts remain in the private build directory. Peak presentation slice remained below the 96 MiB allowance.
- Rubric impact: clearer problem/method/result narrative, Demo/Viva handovers and consistent scripts; reproducibility protected by unchanged evidence objects and source citations. No new scientific claim or institutional approval.
- Files changed: this plan; the new aligned narration Markdown; three new authoring/custody modules; two new focused tests; new PPTX and three member-script deliverables. Earlier files and Main-owned guide/Q&A/shared records were not edited.
- Self-review: accepted within the presentation-only scope. Main still owns final native PowerPoint review, rehearsal, combined package and human-facing delivery.
