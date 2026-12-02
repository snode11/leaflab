# Botanical Editorial independent review

3 November 2026 edition; final r3 recheck on 4 November 2026. Internal AI review, separate from the author and Main's visual pass. This is not independent human approval.

## Verdict

**Final verdict: Critical 0 / Important 0 / Minor 0 outstanding. Ready from this review.** All 32 rendered slides were inspected, with each later changed page inspected again. The approved scientific refinements, current story, source assets and editable evidence pass. The final page-26 alignment refinement also passes; the r3 release binding below is closed.

## Reviewed bindings

Private build root: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-editorial-20261103.aVKg0c`.

| Artifact | SHA256 |
| --- | --- |
| Original `/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx` | `d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2` |
| Initial `full32.preserved.pptx` | `dd8afb64c23d3bbe26eeb27911e49eba318b80d5843ac3255fd6a84fa5b6214d` |
| Reviewed `output/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_r2.pptx` | `299648453a428be9a1ced88cd2fbd3039fdfe58c83d5079e511bb9f173dc436f` |
| Reviewed `full32-r2-render/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_r2.pdf` | `ae622c29386677d7920e109859b6c0ae28fdaf1f29db522c655d730f826f9c06` |
| Final `output/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_r3.pptx` | `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b` |
| Final `full32-r3-render/LeafLab_Botanical_Editorial_32_Private_Candidate_2026-11-03_r3.pdf` | `4d8c334f82d5fdee012d81e6966d87d5aeb62c38167b8af5e28f343da648e1d1` |

Every initial `full32-png/slide-01.png` through `slide-32.png` was viewed at full size. Independent hash comparison found only pages 05/28/32 changed in `full32-r2-png`; all three revised pages were viewed again. The final ordered r2 PNG manifest SHA256 is `2003217c2db1aedd1469a01a9a53962d9b1d88ca0a0fa798113c93ba17e2eef6`, calculated over lines `slide-NN.png SHA256\n`, ascending 01–32.

For final r3, independent comparison found only page 26's PNG changed; that page was inspected again. Only `ppt/slides/slide26.xml` changed inside the PPTX. Normalized comparison confirms paragraph alignment and XML serialization are the only changes; all other parts are byte-identical to r2. The final `full32-r3-png` ordered manifest SHA256 is `db0f7cf86e4f78af7675e3cd3ea403706fac5aaf4a42f70aa00d589c30a129a8`, using the same manifest convention.

## Evidence-backed checks

- **Pages 04–09, architecture:** ten authentic historical inputs, visibly overlapping fixed regions, one shared MobileNetV3-Small encoder, 576 features per view, projected-feature class-specific attention, raw-logit pooling before softmax and equal probability fusion. All directions and labels agree with the current methods. No per-crop truth or causal attention claim.
- **Pages 10–18, teaching:** A retains labels and the historical centre-crop global teacher target; B adds matching source rectangles with separate 448/224 resizing; C adds relative guidance; D retains B and disrupts only relative teacher pairing. The teacher remains training-only.
- **Pages 19–29, evidence:** split roles and 20-epoch/three-seed scope remain distinct. The independently rounded 86.82%, 91.21% and +4.40 pp, seed table, 1,182 corrections/417 regressions, 18,447 seed–photo count, 86/11/5 class directions, C−B gain and C−D interval agree with the source. The interval crosses zero without implying equivalence. Exposed-validation follow-ups remain separate; exact preserved notes retain the fuller scientific qualifications.
- **Approved fixes:** page 05 shows three offset overlapping windows, explicitly says three of nine are shown, links the highlighted window to its actual detail and retains all nine captures. Page 18 explicitly says same architecture and separately trained students. Page 30 visibly distinguishes exact saved measured Load from explicit A17/B17 Run. Page 28 strengthens the zero reference without moving its data; page 32 says same compact architecture at deployment.
- **Notes and story:** 32 visible slides, no hidden slides, original order and exact 12192000 × 6858000 EMU canvas. All 32 complete note XML parts are byte-identical to the current source; their ordered aggregate digest is `8f1a3a1c05088e00e0311a95397f8e65c62ef6065387a035681e9700ea898067`. Notes-to-slide relationships resolve correctly. Thus the existing scripts, speaker allocations, citations and five-minute route remain bound to the same note text.
- **Assets and editability:** all 56 source-picture occurrences remain on their corresponding pages with exact image bytes. The accepted proof master and all 13 layouts are byte-identical. All eight native table cell sets match the source exactly (pages 18/19/20/21/24/26/29/31). Text and diagrams remain native objects, with 43 connectors bound to valid shapes at both ends. Neither evidence nor whole slides were flattened to screenshots.
- **Charts:** two native charts and two embedded workbooks remain. All 12 formula/cache range bindings match the accepted proof; both workbooks are byte-identical to the proof, including formulas. Page 25 uses a common zero baseline. Page 28 retains −0.1 to +0.5 pp, point +0.1764 and interval [−0.0692, +0.4194].
- **Visual fidelity:** all 32 supplied LibreOffice renders are readable, with no blocking clipping, overlap, broken connector, image substitution or misleading chart scale found. Eight proof-derived compositions retain the approved design with the stated refinements. The PDF has 32 pages; Instrument fonts are present in the render.

## Limits and handoff

The review used the supplied rendered PNGs/PDF and independent package-level inspection, not native Microsoft PowerPoint or a physical projector. New Slide/Reset/Change Picture/Edit Data behavior and projector readability still require optional presenter-machine checks; LibreOffice rendering does not certify those behaviors. This review made no demo, source-deck, script, model, service or Git changes. Only this report was written.

The bound r3 candidate is ready for Main's delivery step. Preserve its exact bytes when copying to the separately named final location, or recheck any subsequent changes. No new research, training or inference is needed.
