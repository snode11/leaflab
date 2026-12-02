# Fifty-slide rebuild: bounded CV technical review

30 October 2026 · `[Support Supervisor] — Computer Vision and PyTorch`

## Outcome

**ACCEPT — Critical 0 / Important 0 / Minor 2.** Model topology, scientific interpretation and attribution pass this bounded internal review. Two non-blocking presenter-cue/annotation fixes are listed for Main's current final QA. This is not export validation, scientific/human approval or permission for any runtime work.

Scope: new slides 12/13/14/17/21; reused diagrams 11/15/18–23; main result, control and follow-up boundaries 29–40. Inspected all 24 distinct requested renders, their actual snapshot text/connectors and the authored narration. Read the complete 50-page manifest; independently checked all 50 snapshot notes against its Say/Point fields. No deck, demo or scientific source was edited.

## Verified strengths

- Slides 11–15 preserve the actual Compact computation: one shared MobileNetV3 Small plus spatial pooling produces ten 576-D vectors. Details share Linear 576→128 plus SiLU, then separate Linear 128→102 classifier and attention heads. Attention normalizes across nine views separately for each class. Weighted **raw logits** are pooled before softmax; final fusion equally averages overview and pooled-detail probabilities. The classifier does not feed the attention head. Exact retained source: `experiments/flowers102/model.py:59–65,80–99` under the canonical source root below; authored drawing definitions: [build helper](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/tools/leaflab_fifty_build_20261030.mjs:42).
- Slide 17 correctly identifies the frozen DINOv2 ViT-B/14 encoder plus retained Flowers head, separate from Qwen A43's historical Tomato role. Slides 18/19 mark teacher supervision as training-only; teacher arrows do not become deployment dependencies. [Retained methods](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md:50).
- Slides 20/21 distinguish corresponding source rectangles from identical pixels: teacher 448 square versus student 224 square; the illustration is explicitly not a recovered teacher capture. The original global cache remains distinct from the new aligned-view targets. Source: retained `experiments/flowers102_view_transfer/views.py:8–24` and [methods](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md:44).
- A retains labels plus global KD, B adds ten actual per-view targets, C adds temperature-scaled detail-minus-overview logit relations, and D permutes only teacher-detail associations inside the relative loss. Correctly matched B supervision remains in D; the three drawn pairs are explicitly illustrative of nine actual detail deltas. Source: retained `experiments/flowers102_view_transfer/core.py:40–72`, with the nine-cycle at `:25–31`; global-mixture KD is in `experiments/flowers102_distill/core.py:23–47`.
- Actual path inspection agrees with the source; attached endpoints alone were not treated as proof of correctness. Read-only JSON assertions exited 0: 50 valid directed connectors across 50 slides, existing same-slide source/target IDs, valid attachment indices, target arrowheads and no self-loops. Scoped edge counts are 11:11, 12:3, 13:3, 14:4, 15:3, 17:2, 18:3, 19:1, 20:0, 21:2, 22:1, 23:3. Seven reused graphs exactly match their corrected 40-slide source counterparts. All 50 Say/Point notes match the manifest; 44 main/six hidden appendix slides, 17 tables and one chart are present.

## Results and boundary checks

- Slides 29–34 retain the official-test mean macro recalls, independently rounded +4.40 pp B−A, +0.48 pp C−B, adjusted 98.75% conditional intervals, and unresolved C−D pairing result. All three fitted seeds improve for B−A; this is not a claim about every future seed. The 1,182 corrections/417 regressions are repeated seed–photo outcomes, not 18,447 independent photographs. [Canonical results](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md:55).
- Slide 32's **86 improved / 11 unchanged / 5 declined** is correct. Independently read all 102 canonical class rows and compared integer B−A correct-count sums across seeds 17/29/43. Because each class has the same support across recipes/seeds, these directions equal directions of mean per-class recall. Declining zero-based classes are 2, 24, 33, 37 and 70. This is descriptive, not improvement in every seed or class-level significance. [Class-table definition and canonical rows](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS102_FINAL_TEST_CLASSES.md:5). No predictions or model were rerun.
- Slide 35 keeps the failed adaptive requirements separate from recognition accuracy and from the 20-epoch official-test study. Its no-promotion conclusion agrees with the [completed adaptive report](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md:48).
- Slide 36's Nested/VM/REL values and +0.065 pp REL−VM interval match the separate exposed-validation [Bridge report](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md:52). They do not replace the official-test result or rescue adaptive gates.
- Slide 37 correctly defines F as B plus feature alignment, not C plus features. The rounded −0.46 pp F−C, interval spanning zero and three negative seed differences agree with the [feature-transfer handoff](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md:16). No universal failure-of-feature-transfer claim is made.
- Slides 38–40 keep historical Tomato 133/138 versus 121/138, the distinct 5/10 public-photo screen, unverified crop truth and unvalidated healthy/background rejection separate. The reused evidence matches its corrected source snapshot. Narration does not convert those cohorts into field accuracy, claim that Flowers improved Tomato, or present a verified crop diagnosis.

## Findings

### Critical

None.

### Important

None.

### Minor

1. **Slide-20 Point cue references absent paths.** [Manifest line 22](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/tools/leaflab_fifty_manifest_20261030.mjs:22) instructs the presenter to point to a retained global path and added view-matching links. The actual snapshot/render has no connectors on this page: it juxtaposes labelled teacher targets and student inputs. The spoken scientific explanation is correct, but the operating cue points to nonexistent marks. Fix only the cue, for example: “Point to the global-guidance banner, then matching Overview and Detail labels.” Preserve the distinction between target logits and input photographs; do not add misleading teacher-to-pixel arrows.
2. **Slide-21 annotation crowds the teacher-input path.** [Build helper line 48](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/tools/leaflab_fifty_build_20261030.mjs:48) places “Same region” at x=410/y=402 in the path of the rising region-to-teacher connector. In the supplied PNG the line intersects/crowds the annotation's right side. Endpoints, direction and region/resolution semantics remain correct. Move only the annotation into the free gap above the diagonal, clear of both paths; retain the actual rectangle, sizes and bound endpoints. Main owns the refreshed visual check.

Optional precision, not an additional finding: slide 32 can name “mean per-class recall across the three fitted seeds” in its footer or script so the aggregation behind 86/11/5 is explicit. The displayed numbers do not need changing.

## Provenance, limits and handoff

- Reviewed snapshot: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/fifty-final.json`, SHA-256 `e41bcc8cc9ba01bc351cbb5d6146417b53ba3752f5fa9821398b86670f3ba643`.
- Manifest SHA-256 `f4561ca7dc827c7aa454d0f792c1e34a65d3bf24e04483a7bdc14b37bec364c0`; build helper SHA-256 `ab72ea6942e0ac2281713398ae75eb5a507ad574b94973badbe7bfc5b964166b`. Corrected-40 comparison snapshot SHA-256 `5b5c09b0204c91777ba6b02e6c7ca5e681c59c9e0a9df850a1ed8a7611ef8efa`.
- Source root: `/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/source/`. Model SHA-256 `d588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1`; view-transfer core SHA-256 `0d1905793f0524c9fc44f55e5a9ca7f7da2d9d9fb6aad1540a97bbf7da6674fe`. These were read as text, not imported.
- Existing supplied renders: `/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884/slide-N.png`. Main owns final visual/export/PowerPoint QA. No new render/export, physical projection, rehearsal, model/tensor load, training, native inference, provider/network operation or scientific validation is claimed here.
- Assumptions: retained source/results govern the presentation; displayed schematics are not measured neuron/attention explanations; categorical source labels are not newly adjudicated diagnoses. The class-summary reconciliation is bounded arithmetic on published counts, not a new experiment.
- Rubric impact: technical-explanation accuracy, presentation/viva clarity and faithful reporting of controlled results/limitations only. No grade, empirical-result, protocol, institutional-approval or scientific-acceptance status changed. Shared model/data/checkpoint/prediction interfaces: none changed.
- Skills: presentation guidance required actual render/connector inspection; specialized-model-pipeline-review kept logits/probabilities, teacher roles and data populations distinct.
- Files changed by reviewer: only `docs/TEMPLATE_FIFTY_CV_REVIEW_20261030.md`; 65,536-byte report-write storage preflight passed. No staging/commit or other file mutation.
- Self-review: checked new and reused semantic paths rather than only attachment validity, reconciled 102 classes, verified all manifest/snapshot scripts, retained unfavorable results and caveats, and separated internal artifact checks from Main's final export and human scientific review.
- Next handoff: `[Main Supervisor] — FYP-1 Integration` for the two bounded QA fixes and the existing final visual/export checks. No new diagram redesign, owner, scientific work or routine review cycle is requested.
