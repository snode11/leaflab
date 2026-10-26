# LeafLab shared-error audit — saved evidence

14 October 2026, 23:56 Shanghai. Main-only; saved JSON and archive bytes.
The coverage audit is complete. Visual cause assessment and the adapted-DINO
comparison are incomplete because the required saved evidence is absent.

## Finding

**Thirteen of the sixteen Qwen-shared failures are correctly classified by the
retained Compact pipeline.** Only three are wrong across all available Qwen and
Compact predictions. This rules out treating all sixteen as failures shared by
every recognizer. It does not identify architecture, cropping, training coverage
or label quality as the cause.

All results below are on the same **138 exposed development photographs**, joined
through authenticated original/prepared-image manifests. This is a retrospective
system comparison, **not matched-input experimentation or independent testing**.

| Saved system | Verified predictions | Correct | Accuracy | Macro recall |
|---|---:|---:|---:|---:|
| Qwen continuation A17 | 138 | 116 | 84.06% | 72.41% |
| Qwen continuation A29 | 138 | 116 | 84.06% | 71.29% |
| Qwen continuation A43 | 138 | 121 | 87.68% | 79.47% |
| Compact, retained source-selected checkpoint | 138 | 133 | 96.38% | 94.99% |
| Adapted DINO, retained B checkpoint | 0 | — | — | — |

A43 is the best observed continuation seed here, not a newly promoted model.
Compact is correct on 14 A43 errors, while A43 is correct on two Compact errors:
119 both correct, 14 Compact-only correct, two A43-only correct, three both wrong.
These differences do not authorize another ensemble or product change.

| Disease | Photographs | A43 correct | Compact correct | Compact correct on Qwen-shared failures |
|---|---:|---:|---:|---:|
| Early blight | 14 | 10 | 14 | 4/4 |
| Late blight | 101 | 94 | 99 | 4/6 |
| Leaf mold | 23 | 17 | 20 | 5/6 |

By source, Compact/A43 are **118/107 of 119 PlantVillage photographs**, and
**15/14 of 19 PlantSeg photographs**. Most of the overall gap is on PlantVillage;
the small PlantSeg panel does not demonstrate a general field-performance gain.

## What was joined and checked

- Qwen: three retained continuation prediction files, their checkpoint-byte
  identities and original-image manifest; original whole photograph plus two
  selected crops, 432 visual tokens and greedy decoding.
- Compact: actual probabilities in the preserved guided-preparation feature pack,
  authenticated against its completion, producer source, checkpoint, original
  fit receipt and source-only selection record. Its input was a **prepared JPEG
  with ten 224-pixel overview/detail views**, fused by equal probability averaging.
  All138 Compact rows are therefore `different_input_condition`, not a controlled
  same-input contrast with Qwen.
- Adapted DINO: searched18 authenticated retained follow-up prediction streams by
  image ID and prepared-content hash. Zero matching predictions. Its selected B
  receipt is known, but all138 rows remain `missing_record`, never scored wrong.
  This is the documented search scope, not proof no file exists anywhere.
- Direct fitting-image and recorded-group overlap with this panel is zero for
  Qwen, Compact and the selected DINO fit receipts. Compact's selection record
  excludes validation outcomes; DINO's recorded selection is source-only. The
  panel has nevertheless been repeatedly exposed during project development;
  these records cannot make it independent confirmation or eliminate every
  historical design-selection influence. Recorded groups are not verified
  physical-plant identities.
- Query image, group and content overlap with the578-reference bank is zero.
  This bank does not determine Compact's or the adapted-DINO classifier's scores.

Accuracy is correct/available predictions; missing predictions are excluded and
the full-cohort metric is null if coverage is incomplete. Macro recall is the
unweighted mean of the three disease recalls. No disease was relabeled.

## Inspection manifest and remaining gaps

The manifest contains all16 shared failures plus **14 unique same-disease/source
unanimous-Qwen-correct controls**. The fixed rule sorts failure IDs, then takes the
first eligible unused success, excluding every failure group and previously used
control group. Two PlantVillage cases (one Early blight, one Leaf mold) have no
eligible unused control under that rule. No cross-source fallback was used.

- All138 original-photo archive members and prepared JPEGs passed byte/hash
  verification. No pixels were decoded or visually inspected.
- Exact rendered Qwen input pixels/tensors were not found in the audited run.
  Saved dimensions, crop boxes and pinned producer recipes are retained; no
  reconstruction was generated or called the exact input.
- Historical cached reference selections exist for all138 queries. They select
  **one nearest eligible example per disease**, with group/content exclusions;
  they are class-constrained, not global nearest-neighbour rankings and not the
  interface's predicted-class-conditioned 2–1–1 cards. The198 distinct selected
  prepared reference files passed local byte/hash readback.
- The frozen DINO retrieval encoder is not the adapted-DINO classifier. Saved
  CLS/quadrant summaries are not the full768-dimensional retrieval query vector.
  Unconditional rankings and the original illustrative cards were not found in
  these audited artifacts. The reference UI was not opened to regenerate them.
- Every case has recorded prediction facts and an explicit `not_visually_inspected`
  observation. Visible detail, training-appearance coverage and label ambiguity
  remain unassessed, not invented explanations.

The three cases wrong across available pipelines are:

1. `plantseg-tomato_late_blight_google_0150` — reference Late blight; all predict Early blight.
2. `plantseg-tomato_leaf_mold_google_0038` — reference Leaf mold; Qwen predicts Late blight, Compact Early blight.
3. `pv-855c3699357a822256e4b8b041714023b3ef41b55bf1f9b989fd236d1b18c46b` — reference Late blight; all predict Early blight.

**Stopping conclusion:** existing records establish a pipeline-dependent failure
pattern, but do not yet distinguish the visual or learning mechanism. They do not
justify choosing a new loss, retrieval classifier or data-collection recipe.
The remaining evidence would be visual case assessment with honest input-view
availability and a separately scoped way to fill DINO's missing predictions.
Neither is silently executed here. Keep the automatic product and closed
training/ensemble iterations unchanged.

## Deliverables and verification

- [Full138 coverage CSV](../leaf_recognition/shared_error_audit_20261014/coverage.csv)
- [Detailed identity, checkpoint, input and exposure records](../leaf_recognition/shared_error_audit_20261014/coverage.json)
- [Failure/control inspection manifest](../leaf_recognition/shared_error_audit_20261014/inspection.json)
- [Calculated summary](../leaf_recognition/shared_error_audit_20261014/summary.json)
- [Independent recount and artifact identities](../leaf_recognition/shared_error_audit_20261014/verification.json)

Main added `experiments/leaf_error_audit/{audit,verify}.py` and
`tests/leaf_error_audit/test_audit.py` in the existing isolated worktree. Ten
generated tests passed in0.049s after explicit failing tests. The separate
verifier reloaded original archived prediction JSON without importing the audit's
metric helpers: all four systems' available counts, confusion matrices, paired
changes, control selections and CSV rows agree. Final generator/artifact semantic
agreement passed; CSV comparison preserves its CRLF instead of text-mode newline
normalization. This is Main self-review, not independent team approval.

Main records changed: this checkpoint, implementation plan, current status,
next actions, contribution matrix and weekly report. Historical artifacts, model
weights, labels, demo, GPU state and owners are unchanged. Source remains
uncommitted; no GitHub push or deployment occurred. No new model/image execution,
downloads, retrieval ranking or paid activity.

Rubric impact: reproducibility, fair comparative analysis and critical discussion;
not a novelty, improvement, final-test or finished-FYP claim. Assumptions: retained
producer/selection receipts describe their historical execution; publisher labels
remain the reference labels without fresh adjudication. Next handoff: Main gives
the findings to the Initiator; no automatic new experiment. Human review remains
necessary before submission.
