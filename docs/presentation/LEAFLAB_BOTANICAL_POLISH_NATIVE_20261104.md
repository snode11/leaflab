# Botanical Editorial refinement: native PowerPoint verification

2026-11-04. Main verified the final 32-slide refinement in Microsoft PowerPoint16.114.3 through CUA. This is a content-led refinement of the accepted previous theme, not a new theme or generated-decoration treatment.

## Exact final candidate

Private build: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8`.

Candidate: `output/LeafLab_Botanical_Refined_32_Slides_2026-11-04_v8.pptx`.

5,976,058 bytes; SHA256 `9a7a3ef8ac18fa658cee5abf5642ff0d5fb822342d7a773b6966b5a02ac47a54`.

Main copied the candidate without overwrite to private `native-powerpoint.l84oZ7/LeafLab_Native_Validation_v8_20261104.pptx`. Its hash matches the candidate after closing PowerPoint. No save was performed on this final test copy.

## Actual application evidence

- PowerPoint opened the exact private v8 copy normally, without a Repair prompt. The editor showed Slide1of32, the LeafLab Botanical Editorial theme and notes on the visible slide thumbnails.
- Main entered the native slideshow and navigated to24. The actual screenshot showed all three paired seeds, correct six lilac-A/forest-B markers, neutral paired connectors, the 85–93% axis, and exact matching table values. No clipping or missing chart content was visible.
- Main exported the exact v8 through PowerPoint’s File→Export→PDF, to `native-powerpoint.l84oZ7/LeafLab_Native_Validation_v8_20261104.pdf`, without overwriting another file. All32 pages were rasterized to `native-v8-png/`.
- `native-v8-render-comparison.json` proves31 PNGs are byte-identical to the previous fully reviewed native export. Only24 changes, exactly the intended marker/line styles. Main inspected the earlier full native montage and all ten changed pages at full size; the native v8 correction was independently inspected in the slideshow.
- `native-v8-semantic-audit.json` independently proves all32 slides retain object kinds, geometry, exact text and notes, exact photograph bytes, connector endpoints, chart values/scales/formulas and embedded workbook cells. The marker requirement also passes.
- The unchanged public finalizer passes: `polish-v8-finalization.validation.json`,32 slides,8 native tables,3 native charts/workbooks, canvas/fonts, package/layout integrity and reimport.

## Compatibility investigation and bounded corrections

V6 and an exact private copy of the accepted original deck both produced the same content-repair prompt. The original files were not changed. A separate v6 diagnostic was saved natively, closed and reopened without repair. Relationship-resolved comparison proves no slide content, photo bytes, notes or scientific data were lost. Blank object names and package part paths were normalized by PowerPoint; final custody is semantic rather than an incorrect claim that original template ZIP bytes are still identical.

The native diagnostic exposed a page24 style issue that LibreOffice did not show: its point fills were all green with seed-specific outlines. V7 changes only that chart part, adding explicit per-point marker fill/outline and neutral point-line properties. Seven targeted regressions pass; `polish-v7-one-part-diff.json` records the exact scope.

PowerPoint also serialized three chart28 cache values as `-6.9199999999999998E-2`, while the source/workbook uses `-0.0692`. Their binary64 values are exactly identical, `-0x1.1b71758e21965p-4`. The public validator’s Decimal-token comparison rejected that representation. V8 restores only those three cache strings to the original source/workbook text, without changing numerical values, workbook, styles or axes. Five new targeted regressions pass; `polish-v8-cache-token-diff.json` records the token-only change. The original public gate then passes unchanged.

## Preservation and limits

The original accepted PPTX remains SHA256 `6fc06532688e6a648fddceccdac26414ce34c5cf304c449fe4ec2faea317718b`; its preview remains `4d8c334f82d5fdee012d81e6966d87d5aeb62c38167b8af5e28f343da648e1d1`.

All32 original spoken/operator scripts are retained. The deck contains actual research inputs, verified geometry, source-bound teaching correspondences and saved comparisons; the rejected generated sprig is absent. Curated examples remain labelled with their exposure/scope, while full-study gains, harms and unresolved findings remain visible.

Main closed only private test documents. The app/demo, its browser tabs, backend, model weights and saved work were not changed. No training, fresh inference, rental, Git commit or push occurred. Physical-projector readability and presenter rehearsal remain human checks; native PowerPoint operation is now actually verified, not inferred from a preview renderer.

Use the final native-verified refinement, not repair-dependent v6, as the starting point for later presentation edits.

## Delivery

New separately named file: `/Users/virayatta/Downloads/LeafLab_Botanical_Refined_32_Slides_2026-11-04.pptx`. Main verified5,976,058 bytes and the exact v8 SHA256 after copying without overwrite. Independent final review approves this exact candidate with zero open Critical/Important/Minor findings. No original, private source or demo was overwritten.
