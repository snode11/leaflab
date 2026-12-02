# Botanical Editorial author task

The user accepted Main's recommendation to apply the expert Botanical Editorial template to the complete Flowers-only deck. Implement a private, fully rendered 32-slide candidate for Main's final review. This is the implementation task, not final delivery or a new design commission.

## Inputs

- Current source: `/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx` SHA256 `d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2`.
- Expert source extraction: `/tmp/leaflab-botanical-review.SORR41/LeafLab_Botanical_Editorial_Proof_Pack`. Original ZIP: `/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_Proof_Pack_2026-11-03.zip`.
- Proof PPTX: `LeafLab_8_Editable_Proof_Slides.pptx`, SHA256 `4c3002064d0003b6f412108515920c0b0ec7c2f15ecda9e935a68d8ba37a6268`.
- Template: `LeafLab_Botanical_Editorial_Template.potx`, SHA256 `b8867f96f96e8a2a471b2fd1ef9995e80dcd292f68e754f0d806f91f6ee821ed`.
- Read the expert master/layout PDF, Scientific_Locks.md and Current_32_Page_Map.json. The eight proof pages are current visible pages 01/05/08/18/23/25/28/30, not XML part numbers.
- Main has visually reviewed all eight proof pages. The source notes match the current deck exactly. All 12 chart-workbook references and 14 photo objects verified. Independent LibreOffice rendering matched the supplied PDF at 1600 px once fonts were explicitly supplied.

## Binding requirements

Exactly 32 visible slides, zero hidden Q&A. Preserve all 32 original note bodies, current speaking order, scripts and speaker allocations. Canvas 12192000 × 6858000 EMU. All results and scientific distinctions unchanged.

Reuse the actual expert master, 13 layouts, accepted proof composition and objects. Instrument Serif/Sans, ivory #F7F5EF, forest #173C31, lilac #9475AA, terracotta #AE4C35. Mostly ivory methods/evidence; forest photographic cover/demo/closing. Enlarge explanatory drawings, balance white space, native readable tables/charts. Do not replace slides with images.

Approved refinements:

1. Page 05: source windows are geometrically correct but all nine outlines read as a 16-cell grid. Make overlap visually obvious, e.g. two or three distinct offset half-size windows with one clearly linked to its actual detail. Keep all nine actual captures and correct bounds.
2. Page 18: explicitly say same architecture and separately trained students. Avoid implying identical learned weights.
3. Page 30: visibly distinguish Load (replay exact saved measured response) from Run (explicitly evaluate the edited image with A17/B17). The fixed models and pixel relationship remain clear; no fake interactive controls.
4. Strengthen small chart labels and the interval's zero reference for projection. Preserve chart scales, signs, intervals, native workbooks and formulas.

The expert's 32-page layout map is the starting assignment. Preserve all required current evidence and captions. Scientific diagrams must correctly show one shared encoder, projected features for class-specific attention, raw-logit pooling before Softmax, 50/50 probability fusion and teacher only during training. D retains B and disrupts only relative pairing.

## Ownership and execution

You own new `tools/leaflab_botanical_*` authoring/finalization files and a unique private build under `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029`. Do not edit apps/, demo files, existing source deck/scripts or previous outputs. No Git commits/push, browser use, inference or external research.

Use the installed presentation skill and `@oai/artifact-tool` for import and authoring. Follow actual master/layout/placeholder structure. Main has not run the artifact-operation marker for this rebuild. Issue exactly one create/edit marker just before first authoring. If round-trip export loses required source structures, make targeted preservation repairs and verify them rather than silently flattening.

Inspect every current slide before authoring. Export a private candidate, finalize with the skill validators and reference font policy, then independently render all 32 slides. Supplied fonts are installed on the host, but isolated bundled LibreOffice needs explicit FONTCONFIG_FILE. Working review-only config: `/tmp/leaflab-botanical-review.SORR41/fonts.conf`; it points to the extracted pack Fonts. Reuse that or an equivalent private config. Do not alter global font setup.

Deliver to Main: private candidate PPTX, actual PDF/render folder, montage, structural/scientific checks, before/after notes digest, and concise remaining concerns. Do not copy into Downloads until Main's review is complete. Report progress after the first 8-12 slides and when all slides are ready; do not silently sit on a blocker.

Report file: `docs/presentation/BOTANICAL_EDITORIAL_AUTHOR_REPORT_20261103.md`.
