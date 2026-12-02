# Botanical Editorial Refinement Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development with the existing presentation author and reviewer. Do not spawn replacement teams. The user has explicitly rejected the prior four-slide theme experiment and requested refinement of the already-approved previous theme. Continue that direction without another approval loop.

**Goal:** Deliver the full 32-slide deck in the familiar Botanical Editorial style, with stronger authentic flower photography and richer research-specific visual explanations.

**Architecture:** Main prepares a bounded photo/result manifest from existing local retained files; no model is loaded. The existing author imports the released deck, refines image-led compositions and source-bound research diagrams/comparisons, preserves original evidence and notes, and renders the full result. Existing review plus Main inspect the finished deck against the original.

**Tech Stack:** Bundled @oai/artifact-tool, native PPTX objects, existing package preservation helpers, isolated LibreOffice rendering, standard-library metadata/asset extraction.

## Global Constraints

- Follow `docs/superpowers/specs/2026-11-04-botanical-refinement-design.md` verbatim. Exactly 32 visible slides, source canvas 12192000×6858000 EMU, no hidden QA.
- Source SHA256 `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b`. Preserve its real master/layouts, fonts, palette, original narration, eight tables, two existing charts and their exact workbook data. Targeted method diagrams may improve as specified, with correct scientific semantics; one additional native chart may encode the exact page24 table.
- A 86.82%, B 91.21%, +4.40 pp independently rounded; 98.75% conditional interval +3.6805 to +5.1030 pp; 6,149 photos, 102 classes, three fitted seeds. All scientific locks remain binding.
- Selected high-performing examples are labelled selected and exposure-correct. Training-reference successes are not unseen examples. No fabricated result/photo pairing or new accuracy estimate.
- No new training/inference/GPU, browser/demo/service changes, original overwrite, deletion, commit or push.
- Latest user correction: no random AI-generated decoration. Exclude the generated sprig and any stock filler. Character must come from actual input geometry, correspondence and scientific comparisons.
- Private build: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8`. Main owns asset manifest and Downloads delivery.

---

### Task 1: Prepare verified photograph and result assets

**Owner:** Main. Create `tools/leaflab_botanical_assets_20261104.py` and private `selected-assets.json`. Read only the existing archived catalogue and completed native response JSON, not tensor/model files. Extract only selected originals and compact result projections; do not expand the archive or duplicate the receipt tree.

**Interface:** `selected-assets.json` has `photos[]` with `id`, `path`, `sha256`, `width`, `height`, `reference`, `exposure`, `source`, `role`, and optional `savedResponse` containing request/model IDs and actual predictions/scores. Ignore its pre-correction `decoration` field entirely. `teaching-inputs.json` holds all ten exact saved pink-primrose input PNGs, source dimensions and actual integer bounds. `cover-photo.json` records the authentic higher-resolution cover photograph with its licence and explicit not-evaluated illustrative role.

- [x] Verify selected original photo hashes against archive manifests and source receipts.
- [x] Verify saved whole-photo results bind those exact input SHA values and pinned A17/B17 checkpoints; retain full 102-score vectors only in private projections if needed.
- [x] Visually review selected originals at full size and write concise truthful selection notes for presenter use. No fresh executions.

Task 1 complete: three authentic original-resolution photos with genuine saved correct A17/B17 whole-photo outputs. All are known training references; this selection is not unseen accuracy. The source receipt for the uploaded orchid was traced back to its exact training-reference image SHA. Main also sourced a sharper 4447×3744 authentic passionflower from Wikimedia for the cover only; `cover-photo.json` records Fischer.H, CC BY-SA 4.0, source URL, exact bytes/SHA, and explicit not-evaluated illustrative role. Main viewed all originals. The decorative sprig is genuinely transparent RGBA, alpha0–253, and explicitly generated art. Initial alpha validation wrongly demanded max255; inspection proved valid transparency with max253, and the bounded validation now accepts near-opaque artwork without changing pixels. Existing identical partial photo copies were verified before completing the asset manifest, never overwritten.

Task1 independent review is complete with no findings: `docs/presentation/LEAFLAB_BOTANICAL_ASSET_REVIEW_20261104.md`. The reviewer independently checked catalogue/manifest/photo/result identities, all ten student captures, the genuine test-water-lily correction and exact original/cover pixels. The decorative sprig described in the historical preparation note above is explicitly rejected by the latest user direction and excluded from implementation. Additional manifests `teaching-inputs.json`, `selected-test-example.json` and `demo-input-pair.json` are verified. Detail5 begins atx187; the manual centre cover begins atx188, and these must stay distinct. All scientific claims remain bounded to their actual source.

### Task 2: Refine the full editable deck in the original theme

**Owner:** Existing `flowers_focus_deck`. New files only: `tools/leaflab_botanical_polish_*_20261104.*`, private build and report `docs/presentation/LEAFLAB_BOTANICAL_POLISH_AUTHOR_20261104.md`. Old scripts read-only.

**Consumes:** Main's verified `selected-assets.json`, released source deck and the approved design. **Produces:** frozen full 32-slide PPTX in private `output/`, actual full-page renders, preservation/finalizer records and complete author report.

- [x] Read source/asset metadata, import actual source/template, and inspect all current page layouts before modifying them.
- [x] Create focused regression tests before adding reusable transformations. Assert 32 visible pages, source protection, unchanged original narration, tables/charts/workbooks, image provenance and selected-example qualifications.
- [x] Issue the artifact-operation marker exactly once immediately before first authoring. The author recorded the marker.
- [x] Keep the old normal LeafLab cover identity. Refine cover and closing with the verified originals. Follow the exact page-level content treatments in the revised design for pages04/05/06/13/14/15/24/30. Page30 uses the verified `demo-input-pair.json` presentation example; no app state or model execution changes.
- [x] Add no botanical decoration. Strengthen actual geometry, source-to-crop links, teacher-target/student-logit correspondence and paired measured-seed chart. Keep all other evidence pages and the original ivory result composition intact. Show Main full-size changed pages early, while continuing the same plan.
- [x] Preserve exact original unaffected parts where round-trip export loses structures. Keep all original spoken narration verbatim. Replace obsolete nonspoken image citations with correct current image/response bindings rather than leaving contradictory provenance. Unaffected notes remain exact in frozen v6.
- [x] Run focused checks, finalize with exact source canvas/fonts/count/native table/chart/workbook contracts, render all 32 pages, inspect each page and repair material static problems. Author:23 tests pass; all32 pages inspected;22 unchanged pages render byte-identically.
- [x] Write complete v6 report with hash, paths, asset roles, source preservation, notes comparison, changed-page list, commands/results and native PowerPoint/projector limits. Do not copy to Downloads.

### Task 3: Review and deliver

**Owner:** Main plus existing `flower_lab_review`. No broad app/codebase audit; review only new author changes and final deck.

- [x] Create scoped review package with new-file diffs, task/design/report references and candidate/render paths.
- [x] Independently inspect every changed page at full size and the entire deck for consistency. Check raw notes, exact workbook bytes, relationships, diagram arrows, actual photo/result bindings and selection disclosures. Static v6 review has no additional findings.
- [x] Repair all important findings and re-render affected slides. Re-review relevant changes. Exact v8 passes the unchanged public finalizer, semantic custody and actual native PowerPoint clean-open/slideshow/export. Independent final review: Critical0/Important0/Minor0.
- [x] Main verifies original PPTX/PDF unchanged and delivers a separately named 32-slide refinement in Downloads, with exact copy SHA. Final file `/Users/virayatta/Downloads/LeafLab_Botanical_Refined_32_Slides_2026-11-04.pptx`,5,976,058 bytes,SHA256 `9a7a3ef8ac18fa658cee5abf5642ff0d5fb822342d7a773b6966b5a02ac47a54`. Progress updated; no demo mutation.

Native gate: PowerPoint16.114.3 exposed a repair prompt on both v6 and an exact private copy of the original accepted deck. Original files are immutable. Main saved a separate diagnostic through PowerPoint, closed and reopened it cleanly, then exported32 native PDF pages and inspected the montage/changed pages. Relationship-resolved semantic custody proves all32 object types, geometry, exact visible text/notes/photo bytes, chart binary64 values/scales/formulas and workbook cells retained. Package part names and blank object names are normalized, so the final native-normalized file uses semantic custody rather than pretending all template ZIP bytes stayed identical. The sole observed visual difference requiring repair is page24’s point colours in native PowerPoint. Existing author prepares a one-chart-part v7 successor with explicit per-point marker fills/outlines. Main must verify exact v7 cleanly opens and renders before delivery; do not quietly deliver a repair-dependent file. Physical projection remains unperformed.

Native gate completed with v8: v7 fixes exactly the page24 chart styles; v8 restores three numerically identical chart28 cache strings to the original source/workbook serialization, resolving a public-validator string mismatch without weakening its gate. Main opened the exact-hash final private copy normally, inspected corrected24 in slideshow, exported32 actual pages and closed only the private copy without saving. Thirty-one native PNGs are byte-identical to the reviewed diagnostic; only24 changes as intended. Main report `docs/presentation/LEAFLAB_BOTANICAL_POLISH_NATIVE_20261104.md`; independent release review `docs/presentation/LEAFLAB_BOTANICAL_POLISH_REVIEW_20261104.md`. Complete; physical projector/rehearsal are human checks, not concealed claims.
