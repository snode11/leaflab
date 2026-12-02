# Botanical Editorial refinement: author report

Current frozen compatibility candidate: **v8**, 2026-11-04. The original 32-slide theme and story are retained. Ten approved pages use sharper authentic photography, exact saved input geometry, clearer training correspondence and a paired encoding of the existing three-seed results. No generated decoration is included. The baseline sections below describe the retained v6 authoring record; the compatibility section records the native-normalized v8 successor. Main owns independent review and native PowerPoint checks.

## Retained visual-authoring outputs (v6)

- [Editable 32-slide PPTX](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v6.pptx>) — SHA256 `45bcf87954d7b6a8c189cef762acaf33c88650451da380a4863aec6896c1c3a7`, 9,601,924 bytes.
- [Rendered reference PDF](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/v6-render/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v6.pdf>) — SHA256 `7b0fcc59b82a79fd1a5258a2fb10502eb458d9609ee4df60d9a8f064b11061cd`. This is an isolated LibreOffice export of the exact frozen PPTX, not a replacement for the editable original.
- [Full-deck montage](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-montage.png>) and [source/refinement comparison](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-changed-comparison.png>).
- Full-size renders: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/v6-png/slide-01.png` through `slide-32.png`.

No Downloads delivery or original-file replacement was performed by this author.

## What changed

| Pages | Content-led refinement |
|---|---|
| 01 | Sharper authentic passionflower, normal LeafLab wordmark and original dark composition. Removed the blurry secondary thumbnail. Visible Fischer.H / Wikimedia Commons / CC BY-SA4.0 credit and illustrative-only scope. |
| 04, 05, 06, 13, 14, 15 | One bound pink-primrose source and its ten exact saved224×224 captures throughout. Source windows use the actual integer bounds. Page05 explicitly distinguishes3×3 overlapping half-width/half-height windows. Page06 retains one shared encoder. A retains its historical global target. B shows overview and Detail3 input-to-logit and teacher-target-to-KL correspondences, with all ten inputs retained. No teacher pixels are fabricated. |
| 24 | All12 native table cells, including exact headers, seeds and percentages, retained. A generous native paired scatter chart re-encodes the same six A/B values on one85–93% macro-recall axis. All three seeds are visible. No intervals or extra observations were added. |
| 30 | Exact saved original/centre-covered primrose pair, A17 Ordinary and B17 View-matched labels, fixed weights, saved-route and Load/Run distinction. Covered class scores0.5009/0.9296, both saved labels Pink primrose. Original scores independently round to approximately1.0000. Training-reference selection, uncalibrated scores and unknown edited truth remain explicit. |
| 32 | Full original667×500 water-lily photo254, with its actual retained A17 Siam-tulip mismatch / B17 Water-lily reference match. Selected saved official-test example is distinct from the unchanged aggregate gain and unresolved mechanism. |

Exactly `01,04,05,06,13,14,15,24,30,32` changed. The other22 slide parts and relationships are byte-identical, and their rendered PNGs are byte-identical to the released source. Page23 retains the original ivory three-figure result composition. The complete gains, harms, controls, C−D uncertainty and separately scoped validation follow-ups remain unchanged.

## Source protection and editability (v6 baseline)

Source: `/Users/virayatta/Downloads/LeafLab_Botanical_Editorial_32_Slides_2026-11-03.pptx`, still SHA256 `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b`.

The actual source was imported with `@oai/artifact-tool`, inspected and edited through its public API. A declared-change package-custody pass retains untouched original OOXML. The source canvas remains12192000×6858000EMU, with32 visible slides and no hidden QA. Instrument Serif/Sans, source master/layouts, ivory/forest/lilac/terracotta palette and original title/folio objects are retained.

Final native objects: **351 shapes, 50 authentic pictures, 35 connectors, 8 tables, 3 charts**. All original master/layout/theme/chart/workbook parts—36 protected parts—remain byte-identical. Original chart owners25/28 and both original embedded workbooks are exact. Page24 has one new embedded workbook containing an honest snapshot of its six retained measured values plus plotting positions; it does not claim recovered source formulas. The finalizer verifies all three chart/workbook cache references. The new chart alone received a display-only OOXML correction to suppress unsolicited legend-key marks on custom seed labels; its data and geometry did not change.

All50 photograph occurrences match the supplied original bytes. Every new image has a readable native picture name and the source aspect ratio, with zero source crop. Nine page05 windows match the manifest bounds. All four page14 connectors terminate on the correct native input/logit or teacher-target/logit objects. The generated sprig's hash is absent from the package.

## Notes, provenance and pacing (v6 baseline)

All32 original spoken/operator note prefixes are exact. All22 unaffected note parts remain byte-identical. Current provenance was appended on the ten changed pages. Two obsolete nonspoken image citations, on pages01/30, were removed and replaced by the current photograph/response bindings. No member script, canonical narration, Q&A or demo file was changed.

The three-member allocation and existing five-minute route remain unchanged. No new spoken paragraphs were added. The300-second saved route remains Keep/Remove, common-class lens, Pull apart,50/50 reset, Response Reel and Whole study, with no required fresh inference. No rehearsal was performed.

The cover is an untested illustration, not a prediction or study result. Method examples and page30 are selected previously seen training references. The closing is a selected previously examined official-test correction, not an estimate of frequency. Oxford photo rights remain those of the retained private educational assets; no new public-redistribution permission is inferred.

## Verification and review (v6 baseline)

Regression tests were written before the transformations. Their initial failures covered the authorized ten-page scope, missing candidate, aspect preservation, explicit labels and native chart display flags; all final checks pass.

- `node --test tools/leaflab_botanical_polish_tests_20261104.mjs`: **8/8 pass**.
- `LEAFLAB_POLISH_REVISION=v6 LEAFLAB_POLISH_CANDIDATE=<frozen PPTX> python3 tools/leaflab_botanical_polish_package_tests_20261104.py`: **15/15 pass** on the exact final file.
- Public finalizer: **pass**, zero package/layout findings, source fonts/canvas,32 slides,8 required native table owners,3 required chart owners,3 embedded workbooks and successful ArtifactTool reimport.
- All32 final1600×900 PNGs were inspected individually at full size. No outstanding author visual/scientific finding. Changed-page drafts were shown to Main early; Main's crop-clarity/model-identity refinements were applied.
- Exact source/render comparison: **22 unchanged PNGs,10 intended changed PNGs**.

Evidence files, all under the private build:

- [Final verification](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-verification.json>), schema `leaflab.botanical-polish-final-verification.v1`; final/PDF hashes, native counts, all32 note comparisons, protected parts, six chart points, input geometry, picture hashes and review limits.
- [Custody receipt](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-custody.json>), schema `leaflab.botanical-polish-custody.v2`; declared changed pages/objects, exact image bindings, nonspoken citation corrections and protected original parts.
- [Finalizer receipt](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-finalization.validation.json>), schema `presentation-finalization.v1`.
- [Render-hash comparison](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-render-comparison.json>) and [new-workbook snapshot receipt](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/polish-v6-workbook.json>).

Authoring files are confined to new `tools/leaflab_botanical_polish_*_20261104.*`, this report and the named private build. Older authoring helpers were read/imported without modification. The presentation/PDF operation markers were each issued once before their first authoring operation, not repeated for revisions.

## Native compatibility follow-up and current v8 output

Main reproduced PowerPoint's repair prompt with both v6 and the unchanged released source. Main then normalized a private v6 copy in PowerPoint 16.114.3 and verified its clean reopen. Its SHA256 is `f29739e195f585e3b05d1c98444ad8f0ae66cb5916daa3d8a1f2d60bb17fb803`. Main's `native-v6-semantic-audit-binary64.json` establishes exact object kinds, geometry, text, notes, picture bytes, chart values/formulas/scales and workbook cells through that normalization. Native object names were supplied only where previously blank. This successor uses semantic custody through normalization, not a false claim of original package-byte identity.

- [Frozen editable v8 candidate](</Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8/output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v8.pptx>) — SHA256 `9a7a3ef8ac18fa658cee5abf5642ff0d5fb822342d7a773b6966b5a02ac47a54`, 5,976,058 bytes.
- v7 repaired only `ppt/charts/chart1.xml`, page24: six explicit circle markers, size11, A fill/outline `9475AA`, B fill/outline `173C31`, neutral `B5BDB4` connector-line properties. All other191 parts are exact to the native-normalized base. Regression was red on native v6 and green on v7 (**7/7**).
- v8 differs from frozen v7 only in three numeric-cache token spellings in `ppt/charts/chart3.xml`, page28. Each `-6.9199999999999998E-2` became the original v6 and worksheet spelling `-0.0692`. All three have exactly the same binary64 value, `-0x1.1b71758e21965p-4`, at `Interval!F2`, `K2` and `K3`. The chart bytes otherwise match exactly. All other191 parts, including all workbooks and the repaired page24 chart, remain exact to v7. No rounding or tolerance was used. Regression was red on v7 and green on final v8 (**5/5**).
- The unchanged public finalizer failed v7's decimal-token comparison and now **passes v8**, including all32 slides, original canvas/fonts,8 tables, all3 native charts and workbook references, and successful ArtifactTool reimport. Package/layout findings are zero. No validator was weakened or skipped.
- Main's read-only semantic audit, run against original authoring v6 and final v8 with `--require-markers`, passes **all32** pages. Every retained note, slide/table text, native object kind/geometry, authentic picture byte binding, chart numerical value/formula/scale and workbook cell is preserved. The original released source, v6 and v7 remain unchanged.

Follow-up evidence under the private build: `polish-v7-one-part-diff.json`, `polish-v7-marker-regression-red.json`, `polish-v7-final-marker-regression-green.json`, `polish-v8-cache-token-diff.json`, `polish-v8-cache-regression-red.json`, `polish-v8-final-cache-regression-green.json`, `polish-v8-predecessor-finalizer-red.json`, `polish-v8-finalization.validation.json` and `polish-v8-native-semantic-custody.json`. The two diff schemas are `leaflab.botanical-native-marker-one-part-diff.v1` and `leaflab.botanical-native-cache-token-diff.v1`; finalizer schema remains `presentation-finalization.v1`.

No slides were regenerated during this compatibility follow-up. Main's native full32 v6 PDF/montage review found no visual issue beyond the corrected page24 marker colors. Main is performing the final v8 clean-reopen/export check. This author performed no native UI operations.

## Remaining limits

Author rendering used isolated LibreOffice with the source Instrument fonts. Main performed the native normalization and v6 visual review described above; final v8 native reopen/export is pending at this report update. Physical-projector testing and human rehearsal remain unperformed. Main owns independent review, final native-test records and separately named delivery copies.

No new training, inference, model execution, GPU access, browser use, app/service/journal mutation, Git integration or original overwrite occurred. The v6, v7 and v8 files are frozen. A further revision requires a concrete finding.
