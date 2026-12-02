# Superpowers Archive — Botanical Theme Refinement and Character Proof

Design specifications and implementation plans from `docs/superpowers/` covering the botanical editorial slide theme refinement and LeafLab character proof package.

Merged from **4** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/superpowers/specs/2026-11-04-botanical-refinement-design.md`](#docssuperpowersspecs2026-11-04-botanical-refinement-designmd)
- [`docs/superpowers/plans/2026-11-04-botanical-refinement.md`](#docssuperpowersplans2026-11-04-botanical-refinementmd)
- [`docs/superpowers/specs/2026-11-04-leaflab-character-proof-design.md`](#docssuperpowersspecs2026-11-04-leaflab-character-proof-designmd)
- [`docs/superpowers/plans/2026-11-04-leaflab-character-proof.md`](#docssuperpowersplans2026-11-04-leaflab-character-proofmd)

---
## docs/superpowers/specs/2026-11-04-botanical-refinement-design.md

# LeafLab: refine the accepted theme, improve image selection

## User direction

The latest four-slide design is rejected. Return to the accepted Botanical Editorial theme. Its palette, fonts and basic layouts were fine; the problem was weak/repetitive photographs and insufficient visual character. The user wants attractive flowers with strong real saved results for presentation/demo highlights.

This is a refinement of that already-approved direction, not another replacement theme. Alternatives considered: the rejected oversized split wordmark/forest-result experiment changes too much; an entirely new futuristic theme repeats the same mistake. The chosen approach keeps the existing 32-slide architecture and adds better photography plus stronger content-specific visual explanations.

The latest explicit correction governs: **“by characters, I don't mean add random ai generated images, I mean not too plane and more things that related too the content.”** No generated sprig, floral ornament, stock filler or decorative image is permitted. A generated asset prepared before this correction is discarded from the implementation and must not enter the PPTX, preview or delivered package.

## Boundaries

- Start from `/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx`, SHA256 `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b`.
- Keep 32 visible slides in their current order, no hidden QA. Keep all original spoken narration and member scripts verbatim. Update obsolete nonspoken image citations when replacing their images; keep any retained-source record clearly distinct from current bindings.
- Keep the actual expert master/layouts, Instrument Serif/Sans, ivory #F7F5EF, forest #173C31, lilac #9475AA, terracotta #AE4C35. Preserve serif result figures, ivory evidence pages, dark opening/handover/closing, current margins and readable sizes. No stacked Leaf/Lab wordmark, no oversized magazine-like result replacement, no dashboard cards.
- Preserve native text, diagrams, connections, tables, existing charts and their exact embedded workbooks. All unaffected original objects/parts remain unchanged. One additional native paired chart may show the exact three fitted-seed A/B results already present in the page24 table; this is a second visual encoding of retained data, not another result.
- No new training, inference, model download, GPU access, demo/browser/service changes, result deletion, Git integration or original overwrite.

## Photography and selection

Use real original-resolution Flowers photographs rather than enlarging the historical 224×224 capture into a hero. Main supplies `selected-assets.json` in the private build, with exact photo bytes, provenance, saved response identity and selection scope. Use the attractive pink-primrose original when its composition fits. `teaching-inputs.json` adds its exact ten saved 224×224 preprocessing captures, source bounds and RGB hashes from the original completed A17/B17 response. This is a known training-reference pipeline illustration, not official-test evidence or actual teacher captures. Whenever a method page switches examples, replace the original, all derived crops and all geometry as one bound set. Never mix old capture pixels with new-photo geometry. `demo-input-pair.json` supplies a genuine source-bound original/centre-cover pair and both exact saved responses for the presentation handover; no running-demo state is changed.

Selected strong examples are allowed and should be deliberate. Label them as selected demonstrations. A training-reference success is not an unseen-test success. An uploaded image whose identity matches a known training reference retains that training exposure. No selected example changes or estimates study accuracy. Preserve the existing correction/regression and full-study evidence rather than implying the selected examples are representative.

Keep individual uncalibrated class scores distinct from mean macro recall. Do not promote high class scores as confidence or certainty. Cover and closing photographs can be illustrative without a claimed prediction. No unsupported result may be attached to a prettier photograph.

## Character through actual content

Use the existing dark-cover/ivory-body rhythm, normal LeafLab wordmark, original margins and familiar editorial typography. No decorative art. The sharper authentic passionflower in `cover-photo.json` may appear on page01 as a clearly credited illustrative subject photograph with no claimed model result. Page32 uses the attractive actual water-lily photo in `selected-test-example.json`, tied to the genuine retained A17/B17 correction, instead of enlarging a 224×224 model input.

Page-level improvements:

- **01:** retain the original dark cover's identity and text hierarchy. Use the sharper real photograph in the existing photographic area; remove the separate blurry red thumbnail. Visible credit and illustrative scope.
- **04:** one original pink-primrose photograph, an actual overview capture and nine actual detail captures from the same bound response. Show the source-to-input relation at readable scale; keep the one-overview/nine-details distinction.
- **05:** source photograph with the real overlapping 3×3 windows from `teaching-inputs.json`; emphasize Detail1, connect its exact source bounds to its exact saved capture. Other windows quieter, never opaque blocks. An input-selection diagram, not attention or flower-part detection.
- **06:** use the same exact ten captures as page04 through the one shared encoder. No invented neural nodes or extra encoders.
- **13:** A retains its global training target and the same ten input captures; no invented per-view A teacher targets.
- **14:** two enlarged examples of the ten correspondences (overview and Detail3), each actual input feeding its student logits while a labelled teacher target guides those logits through training-only KL. A contact strip retains all ten real inputs. Explicitly say two of ten correspondences shown, and B also retains A's global teaching. Teacher/student input sizes and corresponding-region distinction remain visible; actual teacher pixels are not invented.
- **15:** use the exact same selected Detail3 and its source bounds when explaining 448×448 teacher versus 224×224 student. Corresponding rectangle, not identical arrays.
- **24:** keep the full editable three-seed numeric table and add a clean paired A/B dot comparison on one labelled common macro-recall scale. Use the table's exact retained figures, no simulated points, confidence intervals, best-seed omission or animated counts. Preserve the source table itself and all existing chart/workbook bytes elsewhere. Prefer a native editable chart, not a rasterized chart or decorative bars.
- **30:** replace the old purely illustrative historical overview/detail pair with the genuine retained original/centre-covered primrose pair in `demo-input-pair.json`. This is the presentation only; do not change the running app. Retain the dark handover, model identity, fixed weights, clear Load/Run distinction and five-minute route. Show the exact common-class scores after the cover: A17 0.5009, B17 0.9296 (raw0–1, uncalibrated). State both saved labels remain Pink primrose. Original is approximately1.0000 for both, independently rounded, not100% certainty. Add selected training-reference scope and unknown edited-input truth; never call this a general robustness gain or a new run. Original source bound cover rectangle[188,125,563,375] and all displayed pixels must match the saved response. Keep this readable, without a new mini-dashboard.
- **32:** retain the original dark conclusion, gain, deployment distinction and unresolved mechanism. Use the actual water-lily photo254 (667×500) with the exact saved comparison: A17 predicts Siam tulip; B17 predicts Water lily, matching the source reference. Caption it as a selected saved official-test example, not representative evidence or new execution. Keep full-study gain separate; do not infer model certainty from the raw top scores. Original photo/result metadata and pinned checkpoints are in `selected-test-example.json`.

All other pages retain their original science, story and theme. Page23 keeps its original ivory three-figure composition. Visual richness comes from the real input path, correspondence, measured comparison and chosen photography, not from more ornaments or more text.

## Science locks

The expert pack's `Scientific_Locks.md` remains binding. A 86.82% versus B 91.21% mean macro recall and independently rounded +4.40 pp; individual 98.75% conditional interval +3.6805 to +5.1030 pp. 6,149 official-test photos, 102 classes, three fitted seeds. Keep complete gains/harms, unresolved C−D pairing explanation and separately scoped follow-ups. B retains A labels/global teaching and adds ten corresponding-region targets. Teacher 448²/student 224² use corresponding regions, not identical arrays. Same student architecture/input procedure, separately trained weights. Teacher is training-only.

## Acceptance

Compare all final slides against the accepted original deck. The original theme must remain immediately recognizable. Inspect every changed page individually at full size and all other pages for unintended differences. Verify 32 original narration bodies, native evidence/diagram connections, source photo hashes, citations, exact workbooks and original/source preservation. Deliver a separately named editable full 32-slide refinement. Native PowerPoint/projector checks remain explicitly unverified unless actually performed.

## docs/superpowers/plans/2026-11-04-botanical-refinement.md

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

## docs/superpowers/specs/2026-11-04-leaflab-character-proof-design.md

# LeafLab character proof

## Approved direction

The user accepted the proposal to test four stronger sample slides before changing the complete deck. The brief is botanical editorial combined with a precise research instrument: authentic flower photography, more distinctive composition, purposeful image-region annotations, and expressive but readable result typography. The user finds the finished template coherent but too plain.

## Scope

Create an editable four-slide PowerPoint proof for current pages 01, 14, 23 and 32: cover, matched-view method, headline result, and conclusion. Preserve their original speaker-note bodies. The completed 32-slide deck, scripts, research and demo remain unchanged. This is an art-direction proof, not a new study or a replacement release.

## Visual intent

- Retain Instrument Serif and Instrument Sans, warm ivory, deep forest, lilac and restrained terracotta.
- Use one strong composition per slide, not dashboards or rectangular card collections.
- Cover: let one authentic flower photograph occupy a large deliberate area. Give LeafLab a memorable typographic identity and a concise research subtitle. Avoid the previous collection of unrelated picture boxes.
- Method: make the added guidance visually obvious. Separate retained global teaching from the ten matched-view targets. Use real student captures and correct editable connections, with no fictional teacher pixels, score bars or neural-network wiring. A compact contact sheet can support one enlarged, clearly explained pair. The two methods have the same architecture and input procedure but separately trained weights.
- Result: make +4.40 percentage points the visual focus, while keeping A/B means, metric, population and conditional interval readable. Prefer an editorial data composition over three equal boxes. No decorative graph with meaningless numbers.
- Conclusion: echo the photographic language in a different composition, connect the measured gain to compact student-only deployment, and retain the unresolved pairing explanation. Avoid merely repeating the result page.
- Use native text, diagrams and any data chart/table objects. Authentic photographs remain separate, replaceable picture objects. Reuse supplied photographs for this same educational explanation without changing their scientific identity.

## Scientific locks

B retains labels and the global teacher target from A, adding ten corresponding-region targets. Frozen DINOv2 ViT-B/14 is training-only. Teacher 448×448 and student 224×224 use corresponding source rectangles, not identical pixels. No teacher-photo reconstruction. Compact uses one shared MobileNetV3-Small, one overview and nine overlapping detail views. No fabricated crop explanation or per-view accuracy.

Main result: A 86.82%, B 91.21% mean macro recall, +4.40 percentage points independently rounded. B−A individual 98.75% conditional interval +3.6805 to +5.1030 pp. 6,149 official-test photographs, 102 classes, three fitted seeds. The pairing explanation remains unresolved. Do not turn a historical illustrative photo into an official-test result example.

## Acceptance

All four pages must look recognizably related but compositionally different from one another and visibly stronger than a small color tweak. No overlaps, cut text or broken connectors at full-slide view. Source canvas remains 12192000×6858000 EMU. Four visible slides, four unchanged note bodies, editable evidence and no flattened slide images. Render and inspect all final pages; report native PowerPoint/projector checks as unavailable unless actually performed.

## Protection

No edits to apps/, services, original decks, prior final files, member scripts or source research. No training, inference, GPU or browser work. New proof source and small QA records only. No commit/push or deletion in this task.

## docs/superpowers/plans/2026-11-04-leaflab-character-proof.md

# LeafLab four-slide character proof implementation plan

> Execution: use the existing presentation author and independent reviewer. User approved the botanical/editorial plus scientific-instrument concept with “you can try your best.” No additional design-approval pause is needed for this proof. Existing isolated worktree verified.

## Global Constraints

- Deliver four editable proof slides mapped to current pages 01, 14, 23 and 32, preserving the four original note bodies and source canvas 12192000×6858000 EMU.
- Leave the finished 32-slide deck, demo, source research and member scripts unchanged. No training, inference, GPU access, browser changes, deletion or Git commit/push.
- Keep Instrument Serif/Sans and the forest/ivory/lilac/terracotta identity. Improve composition and photographic presence, not factual claims.
- A 86.82% versus B 91.21% mean macro recall, +4.40 percentage points independently rounded. 98.75% conditional B−A interval +3.6805 to +5.1030 pp. 6,149 official-test photographs, 102 classes, three fitted seeds.
- B retains A and adds ten corresponding-region teacher targets. Frozen DINOv2 ViT-B/14 is training-only. Corresponding 448×448 teacher and 224×224 student inputs are not identical pixel arrays. The students share architecture/input procedure, not learned weights. Pairing explanation remains unresolved.
- Text, evidence, charts and diagrams stay native/editable. Use authentic supplied photographs as picture objects. No invented results, teacher-photo captures or neural wiring.

## Task 1: Author and render the four-slide proof

Read the approved design at `docs/superpowers/specs/2026-11-04-leaflab-character-proof-design.md` first. It governs art direction. Build four distinctive, related compositions with a photographic cover, legible method, memorable result and photographic conclusion.

Inputs:
- Current source: `/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx`, SHA256 `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b`.
- Expert pack: `/tmp/leaflab-botanical-review.SORR41/LeafLab_Botanical_Editorial_Proof_Pack` including Scientific_Locks.md, Fonts and Assets/Authentic.
- Existing working implementation: `tools/leaflab_botanical_author_20261103.mjs` and companion package/finalizer code are read-only references.
- Existing actual renders: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-editorial-20261103.aVKg0c/full32-r3-png`.

Private workspace: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.character-proof-20261104.4CrpKa`.

Allowed authored paths: new `tools/leaflab_character_proof_*_20261104.*`, private workspace, and `docs/presentation/LEAFLAB_CHARACTER_PROOF_AUTHOR_20261104.md`. Do not change old source/build scripts.

Use installed Presentations skill and @oai/artifact-tool. Import and reuse the source structural template while deliberately changing these four page compositions. Issue the first-authoring marker once; Main has not done so. Fontconfig available at `/tmp/leaflab-botanical-review.SORR41/fonts.conf` for isolated LibreOffice. Do not silently substitute fonts or flatten editable content.

- [x] Verify source identity; extract/import the four source pages and source notes.
- [x] Author new layouts with original notes and exact scientific meanings.
- [x] Test the source-page mapping, notes, values, native object inventory and connector relationships. Test before/after when implementing reusable transformations.
- [x] Finalize to a new private filename with explicit four-slide count and reference font policy.
- [x] Independently render every page, inspect at full size, repair findings, and create a compact comparison montage.
- [x] Write full report to `docs/presentation/LEAFLAB_CHARACTER_PROOF_AUTHOR_20261104.md`, including candidate/preview/render paths, commands/results, source-preservation evidence and remaining limits.

Main owns Downloads delivery. Return concise status and paths, not the full report.

## Task 2: Review and deliver

- [x] Main inspects all four rendered pages individually and compares to original page compositions.
- [x] Independent reviewer checks the actual final pages, science, notes and editability against the design, report and a scoped new-file diff package. No repeated broad tests.
- [x] Author fixes every important finding and re-renders affected pages; reviewer verifies the fixes. V2 review had no Critical, Important or actionable Minor findings.
- [x] Main verifies final source protection, copies the validated four-slide PPTX unchanged into Downloads, and delivers the proof without replacing the current 32-slide deck.

## Progress

2026-11-04: user approved art-direction trial; source pages visually inspected; existing worktree confirmed. Existing author owns Task 1. No demo or original-deck edits.

First actual four-page render inspected individually by Main. Cover and result have the intended stronger photographic/typographic presence; method clearly shows the overview/detail correspondence with all ten authentic views. Requested a focused second draft: emphasize teaching in cover subtitle, reduce over-enlargement of the 224×224 closing image, keep its actual pixels, and preserve clear final scope/caveat. V1 read-only package audit passed four exact mapped note bodies, source SHA, canvas, all result tokens, 14 authentic photo occurrences and four anchored connections. Finalization and independent final review remain pending.

V2 finalized privately and all four actual renders inspected by Main. Candidate SHA256 `f48327b555929413aad0404ea395aca32597f89f420cfaf2b101f818c2369684`, 4,576,106 bytes. Main read-only audit passes source protection, notes, canvas, exact result tokens, native text, 14 authentic photos with readable names and four anchored connections. Author reports 8 contract + 10 package checks and zero finalizer findings; preserved source templates and complete note parts verified. Existing independent reviewer now owns the bounded final review. Native PowerPoint/projector rendering remains unverified; no demo or original-deck edits.

Completed: independent review approved the four-slide proof with zero findings; report `docs/presentation/LEAFLAB_CHARACTER_PROOF_REVIEW_20261104.md`. Main copied the final file without overwriting to `/Users/virayatta/Downloads/LeafLab_Character_Proof_4_Slides_2026-11-04.pptx` and verified its 4,576,106 bytes and exact final SHA256 above. The original 32-slide PPTX and PDF hashes remain unchanged. Native PowerPoint/projector checks remain outside this delivery. Full-deck restyling has not been performed or silently approved.
