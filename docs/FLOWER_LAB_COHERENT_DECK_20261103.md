# LeafLab Flower Lab — coherent deck release

3 November 2026. Deck-owner completion record for the approved Flowers-only release. The editable PowerPoint is authoritative; the PDF is an image-rendered viewing reference. This worker made no browser, service, journal, inference, training, backend, source-asset, Git, or shared-status changes.

## Delivered files

| Deliverable | Absolute path |
|---|---|
| Editable 32-slide deck | `/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx` |
| 32-page preview PDF | `/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03_Preview.pdf` |
| Canonical narration | `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/presentation/LEAFLAB_FLOWER_LAB_NARRATION_20261103.md` |
| Member 1 Markdown | `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/presentation/LeafLab_Member_1_Flower_Lab_Script_2026-11-03.md` |
| Member 2 Markdown | `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/presentation/LeafLab_Member_2_Flower_Lab_Script_2026-11-03.md` |
| Member 3 Markdown | `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/presentation/LeafLab_Member_3_Flower_Lab_Script_2026-11-03.md` |

Byte-identical copies of the three member Markdown files are also in Downloads. Main owns their readable PDF exports and the separate team, demo, Q&A, and start-here guides. No member script or canonical narration changed after Main exported the member PDFs.

| File | SHA-256 | Bytes |
|---|---|---:|
| PowerPoint | `d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2` | 4,225,410 |
| Preview PDF | `ebc94d7e30c367b8ac87b7dd00f1a6fc8e34fb34689dc91eb7d42b4ec94a3d46` | 9,352,137 |
| Member 1 Markdown | `e5a082f2a58ec4af202f0497a3d8a3baaf0c22ceeb6d42114f57c3d0129a295b` | 7,919 |
| Member 2 Markdown | `f8825d291e5bb6f18317fa271df0f4673b84c035255ce8731293354289e9d555` | 8,107 |
| Member 3 Markdown | `0d1dd0b27df1736da184c43249254a63c43fc1ed886036ffa3fd5e8036f2e367` | 8,358 |
| Canonical narration | `fe16a66d0d71f8f36ae54cdf2a962192e4089d909b333c2959c5d1f83317abf0` | — |

## Story, notes, and boundaries

The retained order is the same 32-slide sequence as the previous Flowers-only edition: source positions `[1,5,6,8,10,11,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,41,42,44]`. Members cover 1–14, 15–28, and 29–32 plus the demo. There are 32 synchronized notes, 32 visible slides, zero hidden slides, and no Q&A appendix in the deck.

Visible wording changes are limited to final slides 1, 3, 13, 29, and 30. The cover and third output use Flower Lab; A explicitly keeps one retained global teacher target and its historical centre crop; exposed-validation follow-ups remain separate; the demo introduces the same frozen models and exact saved inputs. All other slide artwork is retained. Notes/scripts also clarify branch fusion, A/B/C distinctions, current demo behavior, and conclusion limits.

The complete explanation preserves the following meanings:

- One shared encoder reads the overview and nine overlapping fixed detail views. Class-specific attention is computed from projected features, weights raw detail logits, and is followed by softmax. Final probabilities average the overview and pooled-detail branches 50/50.
- A retains the historical centre-crop global target. B adds ten matching-source-rectangle targets; matching region does not mean identical resized pixels. C retains B and adds relative guidance. D retains B and disrupts only relative pairings. The frozen teacher is training-only.
- Main study design, values, harms, and uncertainty are unchanged: 1,020/1,020/6,149 images; four recipes across three seeds; 20 epochs; A 86.82%, B 91.21%, independently rounded +4.40 pp; 1,182 corrections and 417 regressions among 18,447 seed–photo outcomes; 86/11/5 class directions; the C–D interval crosses zero.
- Follow-ups use exposed validation and separate protocols. The feature variant is F = B plus features, compared with C, with no established gain over C. It is not C plus features.
- The demo is selected input sensitivity, not an accuracy test or evidence that an edit improves correctness. Scores are uncalibrated, edited-input truth is unknown, training references are not unseen tests, and neither student has an unknown class.

The five-minute route in the notes and Member 3 script is `/flower-lab`: whole photograph and A17/B17 (40 s) → Keep / Remove and exact saved loads (60 s) → same-class lens and compatible pixel divider (45 s) → Pull apart two of ten actual captures (65 s) → branch what-if and 50/50 reset (50 s) → Response Reel and Whole study (40 s). It needs no new model calls. Editing/replay do not execute models; explicit Run remains available, but is not promised or required. Failed and unfavorable outcomes stay visible.

All scripts retain exactly one `## Your slides` and one `## Rehearse together` marker. Their Say/Remember/Point content and all notes are checked against one canonical source. A stale unrelated scope paragraph inherited in a non-spoken citation tail was found during final package audit, removed with a focused regression test, and the final deck was rebuilt in a fresh checked directory. The spoken scripts did not change during that repair.

## Authentic images and native editability

The presentation skill's template-following workflow governed the work. Artifact Tool imported and edited the existing deck; original package custody helpers retained the native expert template rather than recreating the slides. Original text, diagrams, shapes, tables, chart and workbook remain native. Photographs remain their authentic source images; the PPTX is not a screenshot-flattened presentation.

- 587 native shape elements, eight native tables on slides 18, 19, 20, 21, 24, 26, 29, and 31, and one native chart with its original embedded workbook on slide 25.
- 96 protected master/layout/theme/media/chart/workbook parts are byte-identical to the retained source parts. The Nov 2 and Nov 3 32-slide package inventories match.
- All 32 slide XML structures match the prior 32-slide edition after excluding only authored text and a volatile image-creation UUID. No geometry or style fields are excluded. All visible numeric token sequences are identical.
- Only five slide XML parts differ from the Nov 2 edition: original slide parts 1, 6, 19, 35, and 41, corresponding to final slides 1, 3, 13, 29, and 30.
- Slide 30 uses the original real overview `ppt/media/image2.png` (SHA-256 `4e4fc2758b51416e0614e79f32006e13443bb1797ad0601f5f21b232634c77b1`) and original detail `ppt/media/image53.png` (`990d4b0fe70f073c6a5aa5bc32607cb34454618f8ac50b661e25534d5506c6fc`). These are illustrative historical inputs, not reconstructions or claims about the operated demo outcome.
- The cover's additional Flowers photograph is the original `ppt/media/image5.jpeg` (`9bbb15fcc064710d9f4ea3544a9c9ee32b42ef3f70f21dcb4c10c297b19b3eac`). Its aspect ratio is preserved.

Both Nov 2 originals were preserved and their hashes rechecked:

- `/Users/virayatta/Downloads/LeafLab_Aligned_Story_44_Slides_2026-11-02.pptx`: `5805aeb7e73e1a3eaac2a185f1806976a0bfda45e5525bb178f7cf5fd6f249c4`.
- `/Users/virayatta/Downloads/LeafLab_Flowers_Focus_32_Slides_2026-11-02.pptx`: `8f10e3a7287328726a1e9673851ac18fcbe189770ce517ff56853e9fef2cce3b`.

## Verification and visual review

Focused tests were written and observed failing before the new implementation. Final fresh verification passed 24 tests: 11 new release/notes/route tests, eight previous-edition regressions, and five package-custody tests. Commands:

```text
/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node --test tests/presentation/test_flower_lab_20261103.mjs tests/presentation/test_flowers_focus_20261102.mjs
/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -m unittest discover -s tests/presentation -p 'test_flowers_package_20261102.py' -v
/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node tools/review_leaflab_flower_lab_20261103.mjs --reviewed
```

The final package passes first-party re-import, 32-slide/notes checks, relationship and hidden-slide checks, native table/chart retention, font-family policy, and finalization with zero package findings and zero layout findings. One zero-inch table-overflow warning on slide 19 was inspected: the table and footer fit. Font policy confirms encoded Instrument Serif/Sans; it does not claim native PowerPoint font rendering. Automatic table-total arithmetic found no eligible total tables, so the arithmetic check is not presented as independent reanalysis of the scientific results.

All 32 first-candidate slide renders were inspected individually. After the citation-only repair, every final slide was rendered again and compared against those reviewed images; maximum channel change was at most one level. All 27 slides without visible wording changes were also compared against Nov 2 with the same tolerance. Final contact sheets and the corrected content were inspected again; no clipping, stretching, unintended overlap, missing labels, or off-scope visible content was found.

The preview has 32 pages. Each embedded image is pixel-identical to its final slide PNG. All pages were rendered through Poppler and inspected in contact sheets, with full-page checks of pages 1, 13, 19, 25, 29, and 30. Poppler's raster interpolation causes small output differences; no claim of pixel identity is made for those re-rendered PNGs. The PDF is intentionally image-only, not editable or selectable slide text.

## Pacing

At 110 words per minute, the scripts contain 1,483 non-demo words plus 27 spoken handover words. Member non-demo counts are 665, 679, and 139. The demo's 197 base words, including slide 30's introduction, are inside the fixed 300-second operation budget. Add 4–7 seconds of pointing on each of the 31 non-demo slides and 20–35 seconds for physical speaker changes: **21:08–22:56 total**. This is calculated pacing, not a human rehearsal measurement.

## Exact proof locations and handoff

The authoritative private checked base is:

`/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.flower-lab-coherent-checked-20261103`

Use these files under that base:

- `proof.json`: final source/delivery hashes, mapping, native custody, notes synchronization, preview identity, and pacing. This retains the prior build-proof field layout and adds `previousEdition`, `previousEditionSha256`, and `memberMarkdown`; it has no schema tag.
- `review-proof.json`: schema `leaflab-flower-lab-review.v1`; review flags are true, all delivered hashes rechecked, 24-test count, visual review, PDF page checks, pixel comparisons, geometry proof, and stated limits.
- `geometry-proof.json`: XML/number/native-count preservation against the Nov 2 32-slide deck.
- `LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx.validation.json`: schema `presentation-finalization.v1`, first-party import and structural/layout/native-object evidence.
- `rendered/slide-01.png` through `slide-32.png`, with matching layout JSON files.
- `montage-01-16.png` and `montage-17-32.png`.
- `pdf-rendered/page-01.png` through `page-32.png`.
- `pdf-montage-01-16.png` and `pdf-montage-17-32.png`.

New authoring files are `tools/leaflab_flower_lab_20261103.mjs`, `tools/build_leaflab_flower_lab_20261103.mjs`, `tools/export_leaflab_flower_lab_preview_20261103.py`, `tools/review_leaflab_flower_lab_20261103.mjs`, and `tests/presentation/test_flower_lab_20261103.mjs`. Prior generators and decks remain intact. The first Nov 3 candidate is retained privately and is not the final delivery; only the checked paths and hashes above are authoritative.

No native PowerPoint/slideshow session, actual projector check, or human rehearsal was performed by this worker. Main's browser/demo and independent scientific review are separate evidence. No claim here extends to fresh model execution or new scientific validation.
