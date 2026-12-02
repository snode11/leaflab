# Flower Lab coherent release scientific review

3 November 2026. Review contract: `docs/superpowers/specs/2026-11-03-flowers-coherent-release.md`.

**Final source-review verdict:** Critical 0 / Important 0 / Minor 0 outstanding in the reviewed Nov3 sources and bound PPTX. The three required corrections are closed. The five UI fixes, four-contrast panel and default entry pass focused source review and fresh tests. Main's final browser, PDF-render and packaged-copy checks are separate release gates. This is internal AI review, not independent human scientific approval. No research, model, browser or service execution was performed for this audit.

## Verified source bindings

These SHA256 values bind the local source files read for this review. They identify research documents, not new prediction records.

| ID | Repository source | SHA256 |
| --- | --- | --- |
| S1 | `docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md` | `9e347194aee588d9ec5648b19eda6d4990949a4f9b029be256c949983ea66697` |
| S2 | `docs/research/FLOWERS102_FINAL_TEST_METHODS.md` | `6ef84f2fc3d84ce058adb607b1b2e80ce247c6af4b72da6fcf01c011c266ce5b` |
| S3 | `docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md` | `1c48a7f76755d2ab157452c02c79c9d20ba976f582036c62ac1d240339d635b4` |
| S4 | `docs/research/FLOWERS102_FINAL_TEST_CLASSES.md` | `1b133c918446fad6b361a5652b5d43dc11854455f2ce225caa12fec599517356` |
| S5 | `docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md` | `3eb4ff50b847bde4d402cca20f61e27977990f51e51a7ebaef0a7ca3571638a9` |
| S6 | `docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md` | `ad1458cc31fdfc1994e6d0b467f5defa4d66a7db4a6dc553c8e61c240f9c4c4f` |
| S7 | `docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md` | `4294afd169fd25be2c04d35b86940d2b2d01e4ca018948b7683312f4080e0217` |

## Scientific checks already passed

- **Architecture:** one shared MobileNetV3-Small encoder, 576-dimensional features, one overview and nine overlapping fixed regions. Class-specific attention reads projected features and weights raw detail logits before softmax. Final deployment averages overview/detail probability vectors equally. S1 sections 3/5; S2 section 5.
- **Recipes:** A is label plus global-output distillation; B adds corresponding-view supervision; C adds the relative term; D disrupts teacher pairing only inside that relative term and retains correctly matched B supervision. DINOv2 ViT-B/14 with the retained Flowers head is training-only. S1 sections 4/5; S2 section 2.
- **Populations:** 1,020 train, 1,020 validation, 6,149 official test; 20-epoch A/B/C/D fits at seeds 17/29/43. Twelve fixed selected models, not an ensemble. S2 sections 2/4/7.
- **Headline:** 86.8187% A and 91.2143% B mean macro recall; B−A +4.3956 pp. Independently rounded displays are 86.82%, 91.21%, +4.40 pp. A count-only recomputation from S4 confirmed 102 classes, 6,149 photos, and 86 improved / 11 tied / 5 declined mean class outcomes. S3 sections 2/3; S4 canonical table.
- **Limits:** C−B has a smaller supported recipe gain; C−D does not establish the intended pairing explanation or equivalence. Adaptive, Bridge and feature-transfer results use exposed validation under distinct protocols. F is B plus feature alignment, not C plus features; F−C does not demonstrate a gain. S3 sections 3/7; S5–S7.

## Three required cross-material corrections — closed

The original defects below describe the 2 November baseline. Their Nov3 closure locations are recorded explicitly.

1. **Qualify the global teacher target.** `tools/leaflab_flowers_focus_20261102.mjs:73` and narration slide 13 describe A as receiving “whole-photo guidance”; Q&A Q08 says teacher and student use the same source region without qualifying the recipe. A actually retains historical centre-crop global targets (S1 lines 48/54). Say “one retained global teacher target for the final student answer.” Reserve same-source-rectangle language for B's added aligned targets, resized separately to 448×448 teacher / 224×224 student. Synchronize slides, notes, scripts and Q&A.
2. **Use one current demo route.** The generator's demo preface, Start Here and Demo Guide still point to `/demo` and older Image bench / Inside the answer / More controls. The release contract names `/flower-lab`, the single image stage, Keep / Remove, Pull apart, branch balance, Response Reel and Whole study. Synchronize the six-stage five-minute route and distinguish exact saved Load from fresh Run. Keep older workbenches explicitly archival. Do not promise a label change or require new inference for rehearsal.
3. **Keep the complete four-contrast evidence in the supporting guides.** The baseline Team Guide shows three contrasts, although the confirmatory family has four (S2 section 7). Include C−A, all correction/regression counts, and the interval interpretation below. The 32-slide talk may emphasize B−A, C−B and C−D without adding slides; its support material must not imply that the omitted contrast or harms were discarded.

Closure verification:

- **1 closed:** Nov3 Team Guide line 50, Q&A lines 53–55, narration slide 13 and its matching PPTX note distinguish A's retained centre-crop global target from B's added matching-rectangle targets. The 448/224 resizing distinction and complete-objective interpretation are explicit.
- **2 closed:** Nov3 Start Here, Demo Guide, narration, member 3 script and slide 30 note use `/flower-lab` and the current controls. Six slots total exactly 300 seconds. The minor capture-count mismatch is also closed at Demo Guide line 55: overview plus one detail, shared by A/B. Exact saved Load is distinct from an optional fresh Run.
- **3 closed:** Nov3 Team Guide lines 68–79 and Q&A lines 209–216 include all four contrasts and all gains/harms. The guides explain the conditional, individual 98.75% interval family and preserve the unresolved C−D interpretation.

| Contrast | Mean macro difference, pp | 98.75% interval, pp | Corrections / regressions |
| --- | ---: | --- | ---: |
| B−A | +4.3956 | [+3.6805, +5.1030] | 1,182 / 417 |
| C−A | +4.8712 | [+4.1566, +5.5825] | 1,215 / 367 |
| C−B | +0.4756 | [+0.1001, +0.8439] | 341 / 258 |
| C−D | +0.1764 | [−0.0692, +0.4194] | 125 / 116 |

Source: S3 section 3. These are individual basic-bootstrap intervals with four-contrast Bonferroni adjustment, conditional on the fixed fitted models and class population. Counts are paired seed–photo outcomes across three seeds on the same 6,149 photos, not unique corrected photographs. They do not quantify arbitrary future training-seed uncertainty. Net correct counts explain accuracy change, not macro recall when class supports differ.

## Final read-only UI and scientific checks

Snapshot: `apps/decision-playground/flower-lab-view.mjs`, `flower-lab-model.mjs`, `flower-lab-service.mjs` and their existing study-data route. Implementation ownership remains with the demo owner.

- **Whole study gap closed:** `flower-lab-view.mjs:59` validates the full-study source path/hash, population, seed identities, arm means, four contrasts, interval method/confidence and B−A count agreement. `flower-lab.mjs:203` obtains the matching full-study source binding from the existing retained payload. An offline check against the actual packet's canonical counts and full-study data rendered all four contrasts with the exact table above, without the unavailable-data fallback. Missing/incompatible evidence fails closed instead of substituting values.
- **Control wording gap closed:** `flower-lab-view.mjs:14` now names an intact-grid control for tiles. Other full-canvas edits keep the whole-image comparator; cropped images cannot claim aligned pixel-divider comparison.
- **Common-class comparison passes:** both A/B tracks index the same selected class; compatible controls and fixed model identities are checked. Tile comparisons use the exact intact grid. All 102 final scores are available through the 102-class selector and retained vectors/export, without inventing per-detail predictions.
- **Interpretation passes:** captured-input inspection is distinct from causal attention claims; branch balance is labelled stored-score arithmetic; recorded fusion remains 50/50; edited inputs do not inherit verified truth automatically. Choosing tools or loading records does not imply training or fresh inference.
- **Five fixes pass:** terminal external ownership releases only this tab's guard after a fresh read; unresolved ownership remains blocked (`flower-lab-service.mjs:47`). Failed records retain errors and never announce measured answers (`flower-lab.mjs:109`, including restored selection at line 129). Reused items are “saved inputs,” not all controls (line 66). Followed-class state restores only for the matching source bytes and a valid class (lines 123–124). Scanner explicitly requires 96×96; Zoom labels actual clamped/deduplicated geometry (line 25; `flower-lab-model.mjs:136`).
- **State and navigation pass:** source/receipt read failures preserve prior identity; saved-stage and gesture locks protect the draft; exact Load, Reel, captures, divider and branch arithmetic are non-inference operations. Delayed Whole study completion cannot pull navigation back after later user action or replace a newer request (`flower-lab.mjs:178`). `demo-model.mjs:74` sends a clean/unknown demo entry to `/flower-lab` while retaining explicit legacy scene/tool destinations. Entry tests prohibit transport and saved-state access.
- **Fresh regression evidence:** 121 passed, 0 failed, 0 skipped across `flower-lab-{model,editor,service,lifecycle}.test.mjs`, `demo-entry.test.mjs` and `demo-model.test.mjs`. These use pure or fake-transport checks, not the live service. No backend, journal, checkpoint or unrelated source was modified by this review.

## Final material and artifact bindings

Research hashes S1–S7 were rechecked unchanged. The actual frozen canonical study member is `evidence/frozen-source-data/flowers/canonical_test_analysis.json`, SHA256 `2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2`, read directly from `LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip`. Its full-study payload binding matches that hash.

The final deck reviewed is `/Users/virayatta/Downloads/LeafLab_Flower_Lab_32_Slides_2026-11-03.pptx`, SHA256 `d8aa4370e4c105c09d2140952b0f020cfe4933d6fffefec51b428f1ba67d44d2`. Actual presentation relationships resolve to 32 visible slides and no hidden slides. All 32 notes contain the current canonical Say/Remember/Point text. Slide and note text contains no Tomato or obsolete demo-route/action wording. The repository narration and all three scripts exactly match the canonical Nov3 story generator. Model/recipe/data diagram labels agree with their prose; Main owns rendered visual verification.

Timing is a calculated 21:08–22:56 overall at 110 words/minute with pointing and handovers, including the 300-second demonstration; it is not measured rehearsal. Feature F remains B plus feature alignment, not C plus features. No source promises new training, a new accuracy estimate, a guaranteed label flip, or live teacher execution.

All paths below are under `docs/presentation/`:

| Reviewed Nov3 source | SHA256 |
| --- | --- |
| `LEAFLAB_FLOWER_LAB_TEAM_GUIDE_20261103.md` | `0f3621eacf80d71a5fe1ed87f8ade6f4d3add81afa5cb719d7d2f6acc050f740` |
| `LEAFLAB_FLOWER_LAB_QA_20261103.md` | `cc3ab1cfe12d396c298626c2513773cb2c3435e9ebdf7b245c532eef0fcade11` |
| `LEAFLAB_FLOWER_LAB_DEMO_GUIDE_20261103.md` | `2122794c23d66fb19f79da9b082cd228c9bbb2550c384768136aac2d5e1f5bcc` |
| `LEAFLAB_FLOWER_LAB_START_HERE_20261103.md` | `b094782c9342c7845ab36209d74ad9701ebce0a1f61806763bebe2aefcedd35d` |
| `LEAFLAB_FLOWER_LAB_NARRATION_20261103.md` | `fe16a66d0d71f8f36ae54cdf2a962192e4089d909b333c2959c5d1f83317abf0` |
| `LeafLab_Member_1_Flower_Lab_Script_2026-11-03.md` | `e5a082f2a58ec4af202f0497a3d8a3baaf0c22ceeb6d42114f57c3d0129a295b` |
| `LeafLab_Member_2_Flower_Lab_Script_2026-11-03.md` | `f8825d291e5bb6f18317fa271df0f4673b84c035255ce8731293354289e9d555` |
| `LeafLab_Member_3_Flower_Lab_Script_2026-11-03.md` | `0d1dd0b27df1736da184c43249254a63c43fc1ed886036ffa3fd5e8036f2e367` |

## Final delivery checklist

- [x] Close corrections 1–3 in the actual dated deck, all 32 notes, three member scripts and team/demo/Q&A source guides.
- [x] Close Whole study and tile-control wording gaps with focused regression checks and an actual retained-data binding check.
- [x] Verify 32 visible slides, synchronized numbering/routes and unchanged scientific values; keep F=B+features explicit.
- [x] Recheck the final UI source's identity, common-class lens, 102 scores, all-outcome history, captures and what-if labels after owner delivery.
- [ ] Main completes final browser/render/package checks, including packaged-copy identity. State remaining human rehearsal/projector limits accurately.

No new study, training, checkpoint choice, inference allowance, server restart, or scientific promotion is required. The reviewed scientific sources, deck text/notes and focused UI code are ready; final operational and packaging acceptance remains with Main.
