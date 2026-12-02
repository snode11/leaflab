# Template diagram accuracy and connector review

Date: 29 October 2026. Reviewer: `[Support Supervisor] — Computer Vision and PyTorch`.

## Assessment

**ACCEPT — Critical 0 / Important 0 / Minor 0 remaining.** Ready for Main's native export and PowerPoint checks, not a claim that those checks have already passed. This is the single combined review of scientific diagram accuracy, connector topology and supplied-render legibility. The reviewer is now frozen.

Scope: slides 2, 6–19, 21, 33 and 36 of the existing 40-slide deck. Main's final supplied revision is identified as local artifact state 12. No scientific/runtime review was reopened and no results, model, experiment or protocol were changed by this review.

## Evidence and provenance

- Read the authored helper and all requested initial renders, then the eleven repaired renders and the latest refreshed 6/14/16/19/33 renders. Existing supplied PNGs were inspected; the reviewer did not render, build or export anything.
- Read the actual original Compact and teaching source as text under the canonical repository's `outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/source/`. No source module was imported or executed. The model/global-KD/view-transfer source SHA-256 values match the pins in [protocol.py](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/protocol.py:13).
- Reviewed repair source: [leaflab_template_diagram_repair_20261029.mjs](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/tools/leaflab_template_diagram_repair_20261029.mjs:1), SHA-256 `249279731713ba180527597b5fc4d8028186e297f1dbcb98c8fb9c1dcdc8cee4`.
- Reviewed readback: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/template-full-final.json`, SHA-256 `40379cd27b9af5d9fb8f093fe4563acc296a774f1bc2043593ca1a8fd6c5cab5`. Supplied renders are in `/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884/`.
- Independent read-only JSON assertions exited 0: 40 slides, all 44 connectors have existing same-slide source/target shape IDs, valid rectangle attachment sites and target arrowheads; slide 10 has ten distinct feature targets plus its input edge; slide 11 has the expected eight edges, with no classifier-logits-to-attention edge. Current readback contains 40 notes, 15 tables and one chart. These are artifact-structure checks, not model tests.
- Main reports five focused semantic/topology tests passing. That test run and native artifact state numbering are attributed to Main, not independently replayed here. Earlier `template-full-initial.json` comparison confirms unchanged chart data and numeric table results; its table-37 differences are spacing only. Its slide-30 narration predates this diagram review. That earlier snapshot is not represented as the exact state-10 baseline.

## Accuracy and topology checks

The following source paths are relative to the canonical retained source root above.

| Slides | Verified interpretation | Exact source evidence |
| --- | --- | --- |
| 2, 6, 14, 19, 33 | Labelled Compact modules are abstractions, not claims about exact neurons/layers. One student shares its encoder across ten views; separately fitted recipes need not share learned weights. The teacher is training-only. | `experiments/flowers102/model.py:52–65,80–99`; `experiments/flowers102_view_transfer/core.py:15–22` |
| 7–10 | One complete overview plus nine overlapping half-width/half-height crops, starting at horizontal/vertical offsets 0, 0.25 and 0.5. The student directly resizes each rectangle to 224 square. There is one MobileNetV3 Small encoder and one 576-D pooled feature vector per view. Slide 8 now attaches source pixels to resizing; all ten slide-10 outputs are attached. | `experiments/flowers102/model.py:15,19–35,59,95–99`; `experiments/flowers102_view_transfer/views.py:8–24` |
| 11–12 | Detail features share a 576→128 projection, then split into independent classifier and attention heads. Class-specific attention normalizes over nine views, not over classes. The weighted sum pools raw detail logits before branch softmax. Final inference averages overview and pooled-detail probabilities equally, not crop probabilities or branch logits. Slide 11's eight attached edges represent these dependencies correctly. | `experiments/flowers102/model.py:62–65,80–92`; repair helper `:60–76` |
| 13–16, 19, 36 | A already includes labels and global KD on the tempered final probability mixture. B adds ten distinct corresponding-view targets. Slide 16 explicitly identifies KL on per-view logits and says photographs are inputs, not scores; there are no teacher-target-to-pixel arrows. Training arrows on 14/15 are dashed and labelled training-only. | `experiments/flowers102/model.py:112–117`; `experiments/flowers102_distill/core.py:23–47`; `experiments/flowers102_view_transfer/core.py:47–64` |
| 17–19, 36 | Relative supervision uses detail-minus-overview logits, temperature 4 and KL. D changes only teacher-detail association inside that relative term; the overview, global loss and correctly matched view loss remain. The three drawn pairs are explicitly illustrative of an actual nine-detail permutation. A=G; B=G+0.25V; C/D add 0.10R/Rπ; G=0.75H+0.25K. | `experiments/flowers102_view_transfer/core.py:11–22,25–31,40–72`; `experiments/flowers102_distill/core.py:43–47` |
| 21 | Macro recall is an equal average of the 102 within-class recalls. The slide does not present example boxes as measured recall values or as model attention. | Existing retained metric definition and unchanged slide-21 formula; no new statistic computed. |

The overview head is 576→128→102 with SiLU; the detail projection also includes SiLU. The diagrams use module-level labels rather than claiming to enumerate every activation, normalization or encoder layer. This abstraction is appropriate for the stated teaching purpose.

## Findings and closure

### Critical

None.

### Important

None.

### Minor

None remaining. One within-review legibility issue was found and closed by Main before finalization: narrow module-glyph boxes split `views`, `scores` and `Compact` mid-word and overflowed, especially on slide 19. The current helper's `moduleGlyph` at lines 21–26 and `refineGlyphReadability` at lines 100–112 widen/rebalance the boxes. The refreshed 6/14/19/33 renders were independently inspected: labels now fit, words remain intact and attached arrows remain correctly directed. This is recorded as a Main-authored closure, not a reviewer edit or a second review cycle.

The original floating generic-network fragments on 6/14/19/33 are replaced, the incomplete fan-out on 10 is closed, and the classifier/attention distinction on 11 is explicit. No further semantic or visible connector/layout correction is required within this scope.

## Assumptions, limits and handoff

- Assumptions: these drawings explain the retained 102-class Flowers Compact/teaching experiment. The Tomato three-class runtime is not silently assigned 102 classes. Module drawings are explicitly schematic; schematic vectors do not claim measured attention or teacher scores.
- Limits: existing supplied renders and readback were reviewed, not a newly exported PPTX, PowerPoint rendering or physical projection. Main owns those final checks. This review does not independently revalidate accuracy, label quality, statistical claims, licensing, external validity, runtime behavior or institutional approval.
- Rubric effects: presentation/viva clarity and faithful explanation of technical implementation and experimental controls only. No score, scientific result, acceptance gate or institutional-status change.
- Shared-interface effects: none. Model/checkpoint, class order, crop recipe, prediction schema, losses and frozen results remain unchanged.
- Skills applied: the presentation guidance separated visual inspection from export validation; specialized-model-pipeline-review required source-grounded distinctions between features, logits, attention, probabilities and training-only supervision.
- Files changed by reviewer: only `docs/TEMPLATE_DIAGRAM_ACCURACY_REVIEW_20261029.md`. A 65,536-byte report-write storage preflight passed. No production, test, deck, source-record or scientific artifact was edited; no staging/commit, model/tensor loading, image-model execution, GPU, network/provider or spending action occurred.
- Self-review: checked the requested 18-slide semantic scope, all current connector identities, actual revised appearances, source provenance and attribution; kept Main's test claims separate from reviewer checks; preserved the closed legibility finding and stated export limits.
- Next handoff: `[Main Supervisor] — FYP-1 Integration` for final native export/PowerPoint checks and delivery under the existing user request. Reviewer frozen; no new owner, scientific work or routine additional review is requested.
