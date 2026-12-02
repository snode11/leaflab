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
