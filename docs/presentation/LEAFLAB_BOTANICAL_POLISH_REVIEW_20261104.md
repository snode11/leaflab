# Botanical Editorial refinement — independent final review

Date: 2026-11-04. Final reviewed revision: **v8**, following the full v6 review and a narrowly scoped compatibility/difference review. The revised design governs the later page30 and no-generated-art instructions; superseded wording in the Task2 brief was not treated as the current requirement.

## Verdict

**Spec and scientific content: compliant. Quality: approved. Exact v8 candidate: ready for release.** Open findings: Critical 0, Important 0, Minor 0. The original v6 repair-on-open blocker and native page24 marker mismatch are closed by the evidence below. This verdict does not apply to the superseded v6 file.

The ten refined pages add relevant input geometry, teaching correspondence, measured comparisons and authentic photography while preserving the accepted theme. Native PowerPoint verification was performed by Main; this reviewer independently checked the bounded package differences and exported render evidence, without operating the application.

## Closed findings and final compatibility evidence

**I1 — Repair on open: resolved for v8.** Main's native verification report records PowerPoint16.114.3 opening an exact-hash private v8 copy normally, with Slide1of32 visible and no Repair prompt. Main entered the page24 slideshow, exported all 32 pages and closed the copy without saving. The candidate and test-copy hashes match. The earlier v6 repair was treated as a release blocker, not waived as an optional check.

The clean native diagnostic baseline was independently rehashed as `f29739e195f585e3b05d1c98444ad8f0ae66cb5916daa3d8a1f2d60bb17fb803`. Reviewed the complete comparison method in `tools/leaflab_botanical_polish_native_audit_20261104.py`, the diagnostic audit and final `native-v8-semantic-audit.json`. Relationship-resolved comparisons cover all 32 slides' object kinds, geometry, text, photograph bytes, connector endpoints, chart binary64 values/scales/formulas, workbook cells and note text. Final source/candidate bindings match and all 32 comparisons pass. Automatic names are allowed only for previously unnamed objects. This establishes scoped semantic preservation after native normalization, **not byte-identical original template parts or a universal formatting proof**.

**M1 — Native page24 marker mapping: resolved.** Independently compared every ZIP entry: diagnostic-to-v7 changes only `ppt/charts/chart1.xml`. Its six explicit point markers use A `9475AA` and B `173C31` for both fill and outline, with neutral `B5BDB4` paired lines. Removing the added point-style elements leaves identical chart content. The final full-size native page24 render visibly confirms the intended colors, all six values, labels and readable table, without clipping.

Independently compared v7-to-v8: only `ppt/charts/chart3.xml` changes, through exactly three replacements of `-6.9199999999999998E-2` with the original source/workbook token `-0.0692`. Their binary64 bytes are identical (`-0x1.1b71758e21965p-4`). No numerical value, workbook, formula, scale or other chart content changes. This resolves the serialization mismatch without relaxing the public validation gate.

The exact-v8 finalization receipt passes package integrity, layout and reimport, with 32 slides, eight native tables and three native charts. It reports zero package/layout findings. Reviewed `native-v8-render-comparison.json` and independently hashed all 32 before/after native PNG pairs: **31 are byte-identical; only page24 changes**. The earlier native full-deck montage and pages14/24 had already been inspected. Final page24 PNG SHA256 is `90c97584386f56440fefcbbb5ccf068c414fa993ba62224f4a321286a60de196`.

Native UI evidence is attributed to Main's `docs/presentation/LEAFLAB_BOTANICAL_POLISH_NATIVE_20261104.md`; this reviewer inspected the exported page and did not independently operate PowerPoint. No open compatibility or scientific-content finding remains.

## Exact reviewed files

Private root: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8`.

- Final PPTX: `output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v8.pptx`; 5,976,058 bytes; independently verified SHA256 `9a7a3ef8ac18fa658cee5abf5642ff0d5fb822342d7a773b6966b5a02ac47a54`.
- Actual final native PDF: `native-powerpoint.l84oZ7/LeafLab_Native_Validation_v8_20261104.pdf`; independently verified SHA256 `5b88df7ef61ffeb693d6a18d9b20986fa42cd0a49ab626232eb8b9b05f40ffcf`.
- Reviewed intermediate v7: SHA256 `2dfa26249817e810a1299e38fc35ed7442d8238b484156396c4aed447f83bfd2`.
- Historical initial v6: PPTX SHA256 `45bcf87954d7b6a8c189cef762acaf33c88650451da380a4863aec6896c1c3a7`; LibreOffice PDF SHA256 `7b0fcc59b82a79fd1a5258a2fb10502eb458d9609ee4df60d9a8f064b11061cd`. Superseded, not approved for delivery.
- Frozen source: `/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx`; rechecked SHA256 `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b`.

The ten changed pages **01/04/05/06/13/14/15/24/30/32** were independently viewed at full size from `v6-png/`. The full-deck montage was also inspected. Independent hash comparison confirms all other 22 PNGs are byte-identical to the accepted source renders, not just visually similar.

## Visual and scientific findings

- **01:** normal LeafLab identity, original dark composition, sharper authentic photograph, readable Fischer.H/Commons/licence credit and illustrative scope. No rejected split wordmark or generated decoration.
- **04/05/06:** one bound source becomes the actual overview plus nine overlapping details. Page05 highlights the correct Detail1 window and explains half-width/half-height overlapping positions rather than suggesting attention. Page06 retains one shared MobileNetV3-Small encoder and ten 576-feature vectors.
- **13/14/15:** A retains labels and its historical global target, without per-view A targets. B retains that teaching and shows two of ten additional correspondences. Its input-to-logit and training-only teacher-target-to-logit arrows are correct. Detail3 stays consistent across pages14/15, with bounds `[375,0,750,250]`. Teacher448×448/student224×224 refer to corresponding source regions, not identical arrays or invented teacher pixels. Separately trained weights remain explicit.
- **24:** the native table retains all 12 cells and all three fitted seeds. The new paired chart matches the six retained percentages exactly: seed17 86.35/91.09, seed29 87.01/91.35, seed43 87.09/91.20. One labelled 85–93% macro-recall axis supports the paired comparison; no invented observations or confidence intervals appear. The table and chart are readable together.
- **30:** exact original/covered pixels, fixed A17 Ordinary/B17 View-matched identities, retained Pink-primrose labels, and correct raw scores are visible. The approximately1.0000 originals are not presented as certainty. Selected training exposure, uncalibrated scores, unknown edited-input truth, saved-route scope and explicit Load-versus-Run distinction remain clear. The original 300-second operator route is intact in the notes.
- **32:** the actual water-lily photograph is attached to its saved A17 Siam-tulip mismatch/B17 Water-lily reference match. The selected official-test example is visibly separate from the aggregate +4.40pp result, compact student-only deployment and unresolved pairing explanation. No representative-success claim or raw-score confidence comparison is added.

The unchanged pages retain the complete controls, main conditional interval, gains/harms, class outcomes and separately scoped follow-ups. Page23's ivory three-figure composition remains exact.

## Initial content review retained through the scoped successor checks

Independent v6 read-only OOXML checks confirmed 32 visible slides in source order; all 32 spoken/operator note prefixes; byte-identical copies of all 22 unaffected complete note parts, all 22 unaffected slide/relationship pairs and all 36 protected original master/layout/theme/chart/workbook parts. These byte-identity statements describe pre-normalization v6; final v8 custody is established by the semantic and visual checks above. All eight table texts match the source. Page24's embedded workbook and chart caches contain the same six measured values and plotting positions. Page05's nine native window frames match the saved integer bounds. Page14's four native arrow endpoints resolve to the intended matching inputs/targets and logits. The cover, Detail3, saved input pair and water-lily package media match their previously reviewed asset hashes. The rejected sprig hash is absent from the package.

Changed notes contain current source/receipt bindings. The obsolete cover and historical page30 image citations have been replaced without changing the spoken/operator prefixes. Final v8 preserves the complete reviewed note text and source-bound evidence. Successful PowerPoint operation is supported separately by Main's actual native check.

## Scope and limits

Read the approved design, Task2 brief and author report. Inspected the supplied nine-file source diff once. Reused the completed asset-selection review rather than repeating receipt/source validation. Used the presentation-review skill and fresh targeted package checks; did not rerun author suites, re-export or copy artifacts, operate PowerPoint/browser/demo, read model tensors, or perform training/inference/Git actions. Only this report was written.

The final follow-up was limited to compatibility normalization, the two chart-part differences, exact candidate/gate bindings and native render evidence; the wider review and author suites were not repeated. Physical-projector testing and human rehearsal remain unperformed. No independent human approval is claimed.
