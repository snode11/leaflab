# Flowers102 dataset introduction

**Goal:** Add the approved dataset introduction, authentic labelled samples and clear split counts to the current editable 41-slide presentation, with matching scripts and PDF.

**Design approved by user:** Keep the current Flowers/Botanical theme. Use the early background page for a concise Flowers102 introduction with three verified training photographs. Retain page 26 for the exact split table. Keep all 41 slide numbers, seven section dividers and the page-38 demo handover unchanged. No demo changes or model execution.

**Source:** `/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Presentation/LeafLab_Final_Defense_41_Slides_2026-11-11.pptx`.

**Output:** `/Users/virayatta/Downloads/LeafLab_Dataset_Updated_2026-11-11/`.

**Implementation:** The session importer refuses this local target because the chat is bound to an older deck. Use the supported local presentation library, preserving original untouched package parts, source masters, native equations, charts and tables. Export the updated deck through Microsoft PowerPoint to PDF. Keep the source untouched and the new deliverable separate.

## Checks and tasks

- [x] Inspect current slides 4 and 26 at native PDF rendering quality; record template geometry and fonts. Verify sample labels, training membership and image hashes against retained dataset metadata. Use real originals, no generated photos and no result-based sample selection.
- [x] Update slide 4 with Oxford Flowers102, 102 classes, 8,189 photographs and three labelled samples; explain that ten views come from one original sample. Update slide 26 with exact training/validation/test counts and roles. Clarify page 37's validation-versus-test wording without changing results.
- [x] Update the matching speaker notes and export all three member scripts directly from the final notes. Keep short spoken passages, existing member ranges and demo cue. Include full dataset provenance and caveats in non-spoken notes.
- [x] Validate 41 slides, native editable objects, all original equation/chart/table data and unchanged slide bodies outside 4, 26 and 37. Render every PDF page, compare the changed pages with the source, and inspect for overflow. Deliver the updated PPTX/PDF and matched scripts. No commit, push or app edits.

## Completion evidence

Delivered under `/Users/virayatta/Downloads/LeafLab_Dataset_Updated_2026-11-11/`.

- PPTX SHA256: `8759e47843b683c34da4b56e9131414217dd21258c23e44a3495408c2441d062`.
- PDF SHA256: `6ced53916613550233ff24406b4898b888c8bc49f69782685f22c11c0c26c642`.
- 41 slides; 16 native OfficeMath expressions; 8 native tables; 3 native charts with original embedded workbooks. All master/layout/theme/chart/workbook parts preserved byte-for-byte.
- All 38 untouched PDF pages are pixel-identical to the previous native PDF at the same rendering resolution. Changed pages 4, 26 and 37 individually reviewed; full deck scanned.
- All 41 speaker notes match the authored text. Dataset passages updated for Members 1, 2 and 3. Rehearsal allocation increases by 15 seconds to 20:15, still below the 21-minute ceiling; this is not a measured human rehearsal.
- Dataset counts and sample labels verified against retained official `setid.mat` and `imagelabels.mat`; three original photo byte hashes match the embedded images.
- Native PowerPoint export was initially held by its folder-access dialog. Granted access only to the task's output directory; the already-pending export completed. Cancelled the duplicate Export dialog without issuing another export and closed only the task-owned presentation. User demo untouched.
- Private verification receipts: `tmp/ppt-dataset-20261111/build/final-validation.json`, `preservation-proof.json` and `final-proof.json`.

## Scientific constraints

1,020 training photos, 1,020 validation photos, 6,149 test photos sum to 8,189. There are 102 categories and ten training and ten validation photos per category. Twelve fitted students do not create more independent photos. Main A-D results use the canonical test split after checkpoint selection; follow-ups use already examined validation photos under separate protocols. Integrity checks historically accessed the dataset, and duplicate-sensitivity checks remain in the retained methods. Do not claim the photographs were never accessed or fully duplicate-free. Demo uploads are a separate demonstration, not the reported test set.
