# Flowers102 — Final Paper Planning and Manuscript Revision Notes Archive

Dated paper planning, publication comparison, and internal manuscript delivery notes from `docs/research/` (`docs/research/FINAL_THESIS_FILES.md` remains in place).

Merged from **4** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/research/FLOWERS102_FINAL_PAPER_PLAN_20261119.md`](#docsresearchflowers102_final_paper_plan_20261119md)
- [`docs/research/FLOWERS102_PUBLICATION_COMPARISON_20261119.md`](#docsresearchflowers102_publication_comparison_20261119md)
- [`docs/research/FLOWERS102_SUPERVISOR_MANUSCRIPT_20261119.md`](#docsresearchflowers102_supervisor_manuscript_20261119md)
- [`docs/research/FLOWERS102_TEACHER_STUDENT_PAPER_20261120.md`](#docsresearchflowers102_teacher_student_paper_20261120md)

---
## docs/research/FLOWERS102_FINAL_PAPER_PLAN_20261119.md

# LeafLab final research paper plan

## 1. The paper worth writing

**Working title:** View-Matched Distillation for Compact Flower Recognition: A Controlled Study on Oxford Flowers102

**Decision:** Write a Flowers-only empirical paper for readers who train compact image classifiers. Ask whether a teacher should supervise the individual views that the deployed student already uses. The useful result is a change in training that improved recognition without adding a teacher, another branch, or more views at inference. It is not a claim to have invented matching views.

### Proposed abstract

A flower recognizer can use both the whole photograph and small details, yet a teacher may give it only one target for the image. We tested whether adding guidance for each view improves a compact recognizer while keeping its prediction procedure fixed. On Oxford Flowers102, we trained four versions of the same MobileNetV3-Small-based student with three matched random seeds. All used one overview and nine detail views. Adding corresponding-view teacher targets increased mean class recall from 86.82% to 91.21% on the 6,149-image official test set, a gain of 4.40 percentage points (adjusted 98.75% interval: 3.68 to 5.10 points, conditional on the fitted students). An additional objective comparing detail and overview scores produced a smaller gain of 0.48 points. Disrupting the pairings in that objective did not clearly distinguish correct from disrupted pairing. These results support adding view-level guidance in this setting, but do not establish that spatial correspondence alone caused the improvement.

### What makes this useful to another researcher

- **A practical decision:** if the recognizer already processes ten views, changing the training targets can help without changing what runs at prediction time. The teacher's extra work during training still counts.
- **A controlled comparison:** twelve separately trained students give four paired comparisons, including a control that limits the explanation for the smaller gain. Report all four, not just the largest effect.
- **A result others can inspect:** publish the per-seed and per-class outcomes, including regressions, alongside the protocol and scoring procedure. A slide, a prediction on one upload, or a single best checkpoint cannot substitute for this.

**Readiness:** Enough evidence to write this article now. Before submission, the authors still need to reproduce its tables, establish sharing rights, agree what genuinely differs from prior work, and approve the final text. No new training is required for the claim above.

## 2. Manuscript outline

Target approximately **4,400 words of main text**, plus a 150-200-word abstract, references and supplementary material. These are editing targets, not journal limits. Write Results and Methods first; write the Introduction and Abstract after the figures are stable.

| Section | Words | What the reader must learn |
| --- | ---: | --- |
| 1. Introduction | 550 | Why a single image-level teacher target may be a poor fit for a student that predicts from several regions. End with the added-guidance and relative-pairing questions. |
| 2. Related work | 450 | Distinguish prior same-view teaching, cached crop targets and local score transfer. State the difference from the closest Flowers102 study explicitly. |
| 3. Data and experimental design | 600 | Explain the official split, pretraining, model selection, what was fixed before scoring, and how the three seeds were paired. |
| 4. Recognizer and training objectives | 800 | Show the common inference path once. Then show exactly what A, B, C and D change during training. |
| 5. Statistical analysis | 450 | Define macro recall, top-1 accuracy, the unit of pairing, interval construction and two overlap checks before giving the outcomes. |
| 6. Results | 900 | Present A-D together, all four contrasts, the three seed results, corrections and regressions. Separate published accuracy context from controlled results. |
| 7. Discussion and limitations | 550 | Give the practical implication, the unresolved mechanism, prior-work overlap, and why one benchmark and three fits per arm limit generalization. |
| 8. Conclusion | 100 | Answer the question: the added guidance helped this fixed recognizer; the relative addition helped less; its intended pairing benefit remains unresolved. |

### What to keep from the October manuscript

Keep the verified architecture, objective definitions, split and exposure descriptions, test protocol, and seed/sensitivity tables. Rewrite the broad plant-recognition introduction and conclusion. Move the adaptive and bridge studies to clearly marked supplementary material and add the later feature-transfer result there. Keep the Tomato chapter in the project thesis, not in this article's result tables. Keep the October original unchanged.

**Demo:** at most a short supplement showing how a selected A17/B17 pair responds to the same edited image. Label an upload as an illustration with no verified class label. The paper must stand even if the reader never opens the demo.

## 3. What actually changes between the four methods

**Start with the student's prediction, not the loss function.** A shared, ImageNet-pretrained MobileNetV3-Small encoder reads an overview plus nine overlapping half-width, half-height crops. It produces 576 features per view. The detail branch assigns a separate weight to each crop for each flower class, then sums the raw class scores. The final prediction averages the overview and pooled-detail class probabilities, not their logits. The model has 1,114,194 parameters; ten encoder views are still required.

| Training recipe | Objective | What changes |
| --- | --- | --- |
| A: Ordinary teaching | G | Use true labels plus one historical global teacher distribution. It comes from a center crop, not the student's resized full overview. |
| B: Add matched views | G + 0.25 V | Keep everything in A. Add a teacher distribution for the full overview and each of the nine corresponding regions. |
| C: Add relative guidance | G + 0.25 V + 0.10 R | Also teach the change in class scores from the overview to each detail. This uses the existing aligned targets. |
| D: Disrupt relative pairing | G + 0.25 V + 0.10 Rπ | Only in R, reassign the teacher detail targets within the same photograph. The ordinary and matched-view terms stay intact. |

The teacher is a frozen DINOv2 ViT-B/14 with a Flowers102 linear classification head fitted on training data. It supplies all 102 class scores. Matched teacher and student regions use the same original coordinates but different resolutions (448 × 448 versus 224 × 224). B retains the global target **as well as** ten aligned targets; the student still processes ten views. The four recipes are trained separately, not passed from one model to the next.

### What the equations and diagram must show

- Give the two branch probabilities and their equal-weight fusion first. The attention softmax is **over nine crops within a class**; the final branch softmax is **over 102 classes**. Do not draw them as the same operation.
- Define G as 0.75 times the two-branch label loss plus 0.25 times global distillation; use temperature 4. V averages ten aligned teacher-to-student KL terms. R compares teacher and student detail-minus-overview scores. Give the full algebra and D's deterministic no-fixed-points permutation in the supplement.
- Draw one common inference path and a separate training-only teacher path. Attach the colored training arrows to their actual targets; D's disrupted arrow belongs only to R. Do not depict two different inference networks.

**Technical sources:** [training methods and exact equations](FLOWERS102_VIEW_TRANSFER_METHODS.md); [test-time inference and model selection](FLOWERS102_FINAL_TEST_METHODS.md).

## 4. Dataset and fair evaluation

| Official Oxford split | Photographs | Role in this study |
| --- | ---: | --- |
| Training | 1,020 | Ten labeled photographs per class. Student updates and cached teacher supervision. |
| Validation | 1,020 | Ten per class. Repeated development and epoch selection; do not call this independent evidence. |
| Test | 6,149 | All 102 classes, with 20-238 photographs per class. Final scoring of twelve locked checkpoints. |

The dataset contains 8,189 images. Use the [Oxford release, labels and split files](https://www.robots.ox.ac.uk/~vgg/data/flowers/102/), not a random resplit. Ten labeled training examples per class describes downstream supervision, not the scale of pretraining. The [DINOv2 data-source appendix](https://openreview.net/pdf/e00d5b694b7463511c0c840099de47596874ff2d.pdf) lists Flowers102 training data as a retrieval source; that is neither proof of official-test exposure in pretraining nor proof of its absence.

**What stayed fixed:** student architecture, ImageNet initialization source, view geometry, fusion, labeled split, 20 epochs, batch size 12, 1,700 updates per fit and epoch-selection rule. Match initial weights and example order across A-D within each of seeds 17, 29 and 43. Select the earliest epoch with maximum validation accuracy. Extra teacher targets and total training work were **not** matched between A and B. The pretrained teacher does not run at inference.

### Prespecified analysis

- **Primary:** average recall over 102 classes, then over the three fitted seeds. **Secondary:** top-1 accuracy, which gives every photograph equal weight. The means describe separate models, not an ensemble.
- Pair by the same photograph and seed. Use 20,000 paired within-class cluster bootstrap draws, retaining known exact duplicate pairs as clusters and applying a shared draw across all arms and seeds. Four canonical macro contrasts have individual 98.75% basic intervals (Bonferroni family adjustment). Secondary and sensitivity intervals are nominal 95%.
- Positive directional evidence required a positive mean, positive differences for all three seeds and an adjusted lower bound above zero. Intervals are conditional on the retained fits; they do not measure uncertainty across future retrainings.
- Report the canonical set first, then both predeclared duplicate checks: 6,145 and 6,111 images. Report the prior handling of image bytes, separation of labels during forward prediction, and prediction seal before scoring. Do not describe the dataset as never seen or reuse today's known test outcomes for tuning.

**Evidence:** [frozen evaluation protocol](FLOWERS102_FINAL_EVALUATION_PROTOCOL.md), [execution and statistical methods](FLOWERS102_FINAL_TEST_METHODS.md), [complete official-test findings](FLOWERS102_FINAL_TEST_FINDINGS.md).

## 5. Results and exhibit specifications

| Teaching recipe | Mean macro recall | Mean top-1 accuracy |
| --- | ---: | ---: |
| A: Ordinary | 86.82% | 84.83% |
| B: Matched views | 91.21% | 88.98% |
| C: Matched views plus relative term | 91.69% | 89.43% |
| D: Disrupted relative pairing | 91.51% | 89.38% |

| Contrast | Mean difference and adjusted interval, pp | What the result supports |
| --- | --- | --- |
| B minus A | +4.40 [+3.68, +5.10] | The complete added view-guidance recipe helps. |
| C minus A | +4.87 [+4.16, +5.58] | Total gain for the two additions together. |
| C minus B | +0.48 [+0.10, +0.84] | A smaller additional gain from the relative objective. |
| C minus D | +0.18 [-0.07, +0.42] | The pairing benefit is unresolved. This is not evidence of equivalence. |

Use full precision before rounding. B minus A was +4.74, +4.34 and +4.11 pp by seed. It corrected **1,182** decisions and regressed **417** across 18,447 seed-photo pairs; those are not distinct photographs. Across the 102 classes, mean recall rose in **86**, tied in **11** and fell in **5**. Count ties from exact correct counts across the three seeds, not rounded recall. This last breakdown is descriptive, not 102 significance tests.

### Build these exhibits directly from the saved results

- **Figure 1 and Table 1:** common deployment diagram plus the A-D objective matrix. A rights-cleared photograph can illustrate the actual crop geometry; original vector rectangles alone suffice if permission is uncertain.
- **Figure 2 and Table 2:** show three labeled A-to-B seed pairs, then all four differences on one percentage-point axis with a zero line and adjusted intervals. Table 2 gives both metrics for all four arms. Give points, labels and line styles that work in grayscale.
- **Figure 3:** plot all 102 class differences on the same scale with a zero reference; put 1,182 corrections and 417 regressions beside the plot, clearly labeled as different units. Supply class ID, support and values in a companion table. No hand-picked flower is evidence for the distribution.
- **Supplement S1-S3:** all 12 checkpoint rows; both sensitivity populations and contrasts; the full class table with definitions. Keep the published-context table separate. Never use error bars across photos to imply stability across training seeds.

**Sources:** [official-test results](FLOWERS102_FINAL_TEST_FINDINGS.md), [all-class appendix](FLOWERS102_FINAL_TEST_CLASSES.md). The 86/11/5 count can be regenerated without images or model weights.

## 6. Prior work and external comparisons

**The first reviewer question:** Didn't Beyer and colleagues already show that matching views helps distillation on Flowers102? Yes. Their same-view versus inconsistent-view experiments are the starting point, not a result to omit. Our question is narrower: when a fixed compact student already combines ten deterministic views at inference, how much do added per-view targets and a relative term help, and what does disrupting the relative pairing actually show?

| Primary reference | What it contributes to the comparison |
| --- | --- |
| [Beyer et al., CVPR 2022](https://openaccess.thecvf.com/content/CVPR2022/papers/Beyer_Knowledge_Distillation_A_Good_Teacher_Is_Patient_and_Consistent_CVPR_2022_paper.pdf) | Closest Flowers102 precedent. Shared stochastic teacher/student views and long training; not the same compact fixed-view architecture or update budget. |
| [Shen and Xing, ECCV 2022](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136840663.pdf) | Cached crop-specific soft labels predate this study. Cite for the offline teaching strategy, not a Flowers102 score. |
| [Wei et al., CVPR 2024](https://openaccess.thecvf.com/content/CVPR2024/papers/Wei_Scaled_Decoupled_Distillation_CVPR_2024_paper.pdf) | Transfers multi-scale local/global logits pooled from spatial maps. Here each corresponding image rectangle is encoded separately. |

### Published Flowers102 scores belong in a separate table

Use one row per verified external system, with source table, official split or alternative, metric, student/backbone, pretraining, schedule and number of seeds if reported. Mark unreported fields as such. Compare published **top-1 accuracy** with LeafLab's top-1, never with its 91.21% macro recall. The table provides context, not a controlled head-to-head ranking.

- [Beyer et al., appendix Tables 4-5](https://arxiv.org/pdf/2106.05237#page=13): ResNet-50 student, 92.83% at 10,000 epochs and 96.93% at 1,000,000. Their Flowers result is not their MobileNet experiment.
- [Peng, ICASSP 2022, Table 1](https://arxiv.org/pdf/2202.02265#page=3): ShuffleNet v2 ×1.0, 98.41% accuracy; the equal-total-epoch supervised row also reached 98.41%. Do not present it as an isolated gain from distillation.
- [Huang et al., Journal of Imaging 2026, Table 6](https://www.mdpi.com/2313-433X/12/10/465): AMR-VMamba, 96.32% mean top-1 across five seeds. Different model and training; its score is evidence against describing LeafLab as the best Flowers102 classifier.

**Citation task:** merge the [nine-entry bibliography](FLOWERS102_PUBLICATION_REFERENCES_20261119.bib) with the original references; deduplicate Wei, credit Oxford, MobileNetV3, DINOv2, ordinary distillation and relational distillation, and refresh forward citations before submission. The [comparison brief](FLOWERS102_PUBLICATION_COMPARISON_20261119.md) records source tables, protocol differences and exclusions.

## 7. Reviewer objections and worthwhile extensions

| Likely objection | What to do about it |
| --- | --- |
| B adds targets and an extra loss. Did correspondence itself cause the gain? | Say “the added view-guidance recipe helped.” D does not answer this question: it disrupts only the relative term. Do not claim a mechanism from B minus A. |
| Why should I care if other models score higher? | The engineering decision is how to teach a student with an unchanged prediction path. Show the absolute external accuracy context; do not claim best accuracy, lowest cost or faster inference. |
| Could a few classes or duplicate photos drive it? | Report every class and the two prespecified exclusions. There are real regressions. Unknown physical specimens, historical exposure and pretraining remain limitations. |
| Three seeds and one dataset are narrow. | Show every seed. State conditional uncertainty, no cross-dataset conclusion, and no claim of accuracy on field uploads. |
| Why not compare with labels alone? | A is an ordinary-distillation comparator, not labels alone. The historic [labels-only versus KD comparison](FLOWERS102_DISTILLATION_FINDINGS.md) is validation-only. Do not silently insert it as a fifth official-test arm. |

**What to disclose about follow-ups:** the [adaptive teaching study](PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md) missed its overall benefit criteria. The [60-epoch bridge](FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md) favored the fixed recipes over Nested on examined validation data. The [feature-transfer study](FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md) added features to B, not C; F minus C was -0.46 pp (95% interval [-1.11, +0.20]) on that validation split. Make a separate supplementary table; none is additional official-test evidence.

### If the authors want a stronger claim

**First choice: test whether the matching itself matters.** Compare B with a control that keeps the global and aligned-overview targets correct but permutes the nine teacher detail targets *within each photograph* in V. Keep target count, cache, weights, model, optimizer, epochs and matched seeds identical. Specify the permutation, primary contrast, uncertainty rule and a fresh confirmation population before fitting. Reuse a prior B checkpoint only if the protocol is identical. If the control is inconclusive, report it; do not tune the permutation or select another seed.

**Only for a broader generalization claim:** repeat ordinary versus matched teaching on a second legitimately accessible fine-grained benchmark with a predeclared split, keeping the protocol fixed. For a speed claim, use matched hardware, preprocessing, batch size, ten views and end-to-end timing, including separate teacher preparation costs. None of these extensions is a prerequisite for writing the narrow paper; none is authorized, budgeted or presented as completed here.

## 8. A ten-working-day route to an internal manuscript

This is a proposed division of writing and checking, not an authorship order, commitment or submission deadline. One corresponding-author candidate should integrate the draft once the humans agree who that is.

| When | Proposed lead | Deliverable and acceptance check |
| --- | --- | --- |
| Days 1-2 | Virayatta Te, checked by a second reader | Rebuild the two result tables from the archived metrics; both metrics, four contrasts, seed directions, 86/11/5 and 1,182/417 agree before prose is written. |
| Days 1-3 | Jin Tang | Methods, equations, Figure 1 and Table 1. A teammate must be able to point to the one location changed in D and distinguish nine-crop attention from 102-class softmax. |
| Days 1-3 | Yichen Wu | Dataset, introduction and related work. Verify the split and the cited rows in the closest three papers. Explain the study's added value without using “first” or “best.” |
| Days 4-5 | Three writers, one integrator | Produce one editable manuscript, Figures 2-3, captions and supplement. Write the abstract last. Every numerical claim links to an evidence row or a specific published table. |
| Days 6-7 | Reader other than the analysis author | Reproduce the headline, a regression total and the zero-crossing interval from the handoff without opening a checkpoint. Test that the draft compiles from a clean, authorized local copy. |
| Days 8-9 | Team and supervisor | Review image/data rights, novelty, statistical wording and the journal's requirements. Resolve each concern explicitly or narrow/remove the claim. |
| Day 10 | All prospective authors | Decide whether to submit the narrow paper, revise, or propose the additional control. Confirm author order, roles, affiliations, disclosures, costs and version. No submission without explicit approval. |

### Files for the writing team

Use the original project's `output/pdf/leaflab_paper_draft_2026-10-21/main.tex` as a read-only donor. Build the new article in a separate working folder. Its handoff should contain editable LaTeX and bibliography, vector figures and their generating data, a compiled PDF, a supplement, a short reproduction README, and a claim-to-source ledger. The [local production checklist](../superpowers/plans/2026-11-19-flowers102-final-paper.md) specifies the files and checks.

**First checkpoint for the supervisor:** review the proposed title, the abstract on page 1, the four-contrast table on page 5, and the comparison with Beyer on page 6. Decide whether the controlled case study is the intended contribution before anyone spends time or money on a broader one.

## 9. Submission and reproducibility decision

**First venue to discuss: PLOS ONE, as an empirical research article.** Its [publication criteria](https://journals.plos.org/plosone/s/criteria-for-publication) emphasize technical validity and data-supported conclusions; closely related or replication studies need a convincing rationale. Explain explicitly what decision the fixed ten-view comparison adds beyond Beyer. Do not pitch the demo as a new software paper. Check the [author instructions](https://journals.plos.org/plosone/s/submission-guidelines), [data policy](https://journals.plos.org/plosone/s/data-availability) and [code policy](https://journals.plos.org/plosone/s/materials-software-and-code-sharing) against what can actually be shared.

**Alternative: Journal of Imaging**, for a computer-vision audience. Its [scope](https://www.mdpi.com/journal/jimaging/about) includes image analysis and visual recognition; it has published a [relevant fine-grained recognition study](https://www.mdpi.com/2313-433X/12/10/465). These are possible fits, not editorial endorsements. Check current fees, institutional coverage, prior dissemination rules and disclosure requirements with the supervisor before choosing one. Do not submit to two journals at once.

### Minimum release and review checklist

- [ ] A clean local rebuild produces the manuscript and supplement with no missing references, broken equations, clipped axes or ambiguous units. Figures remain intelligible in grayscale.
- [ ] A second person reproduces the main effects and checks the manuscript against all 12 fitted checkpoints' **saved outputs**, including negative results, without retraining. Each table has a script or calculation recipe, input version and rounding rule.
- [ ] Prepare a rights-cleared minimal replication set: split and class IDs, permitted prediction/label records or an approved lawful acquisition path, cluster/exclusion definitions, frozen analysis configuration, environment versions, analysis code and README. Preserve privacy and licenses; do not upload raw Oxford images, user photos, model weights, private paths or credentials by default.
- [ ] Someone outside the writing pass follows the README. If policy prevents independent verification from the proposed material, resolve the access problem or change venue; do not promise that a private local folder is open data.
- [ ] Human authors agree on actual contributions and order, corresponding author, funding/conflicts, acknowledgments, AI-use disclosure and image permissions. Reviewers flag unsupported novelty, unexplained exclusions, or test-guided changes. The corresponding author approves the exact manuscript, cover letter, data statement and any deposit.

**Decision rule:** advance to submission only when the central result can be reproduced and the team can answer “what does this establish beyond prior work?” without claiming a new distillation principle. Otherwise revise the framing or seek approval for one targeted experiment. Keep the old manuscript, demo and scientific records unmodified while planning.

**Record:** 19 November 2026. Scope: literature, methods, results, reproducibility and scientific writing. This plan and its PDF are preparation, not a journal submission, a human sign-off or a new model run.

## docs/research/FLOWERS102_PUBLICATION_COMPARISON_20261119.md

# Publication comparison for compact flower recognition

19 November 2026 · Preparation for the final paper

Lead with the **controlled Flowers102 result**: adding teacher guidance for corresponding image regions raised mean macro recall from **86.82% to 91.21%** (+4.40 percentage points) for the same compact student architecture. The teacher is not needed at inference. Prior work already studied view consistency and cached crop targets; the contribution here is the controlled evaluation of this recipe in a fixed ten-view flower recognizer, including where the more elaborate objectives did not establish the intended benefit.

Suggested title: *View-Matched Distillation for Compact Flower Recognition: A Controlled Study on Oxford Flowers102*.

The [October working manuscript](</Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/output/pdf/leaflab_paper_draft_2026-10-21/main.tex>) covers Tomato, fixed teaching, adaptive teaching, and the bridge. For a focused publication, make Flowers Study 1 the principal result, give follow-ups a short separate section, and retain Tomato as project motivation or an appendix if the authors want the broader story. This is a recommendation for a new manuscript version, not a change to the original draft or to how the full project is documented.

## Closest work on teaching methods

| Published work | What it establishes | How to use it |
| --- | --- | --- |
| [Beyer et al., *A Good Teacher Is Patient and Consistent* (CVPR 2022)](https://openaccess.thecvf.com/content/CVPR2022/papers/Beyer_Knowledge_Distillation_A_Good_Teacher_Is_Patient_and_Consistent_CVPR_2022_paper.pdf) · `beyer2022patient` | Compares fixed, independently augmented, and shared teacher/student views, including on Flowers102. FunMatch combines shared augmentations with mixup. | **Closest prior work.** Cite it before introducing B. Our main study keeps labels and global distillation, adds fixed region targets from DINOv2 to a MobileNetV3-Small student, and controls the ten-view inference architecture across A–D. It is not a reproduction of FunMatch. See §3.1, Fig. 3, [author appendix Tables 4–5](https://arxiv.org/pdf/2106.05237#page=13), and [author configurations](https://google-research.github.io/big_vision/big_vision/configs/proj/distill/). |
| [Shen and Xing, *A Fast Knowledge Distillation Framework for Visual Recognition* (ECCV 2022)](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136840663.pdf) · `shen2022fkd` | Precomputes soft labels for multiple crop augmentations so the large teacher need not run repeatedly during student training. | Cite as precedent for **cached crop-level supervision**. FKD stores and replays sampled augmentation recipes; ours uses a fixed overview and nine regions, with a deployed student that combines those views. No Flowers102 score from FKD is used here. [Author code](https://github.com/szq0214/FKD). |
| [Wei et al., *Scale Decoupled Distillation* (CVPR 2024)](https://openaccess.thecvf.com/content/CVPR2024/papers/Wei_Scaled_Decoupled_Distillation_CVPR_2024_paper.pdf) · `wei2024sdd` | Transfers local and global class scores produced by multi-scale pooling of spatial logit maps. | A close comparison for **regional logits**. LeafLab independently encodes corresponding image regions; it does not pool a teacher logit map. Cite for design, not a Flowers102 result. [Author code](https://github.com/shicaiwei123/SDD-CVPR2024). |
| [Zhang et al., *Cross-View Consistency Regularisation for Knowledge Distillation* (ACM MM 2024)](https://arxiv.org/html/2412.16493) · `zhang2024crld` | Adds within-view and cross-view logit targets across weak/strong augmentations, with confidence-based selection. | Distinguish its cross-view objectives from LeafLab's overview-to-detail **within-image logit differences**. Its reported CIFAR-100, Tiny-ImageNet and ImageNet results are not Flowers comparisons. [Author code and publication record](https://github.com/arcanienz/CRLD). |
| [Bi et al., *Cross-Level Multi-Instance Distillation for Self-Supervised Fine-Grained Visual Categorization* (IEEE TIP 2025)](https://arxiv.org/abs/2401.08860) · `bi2025cmd` | Distills across image and region crops and across teacher/student levels in self-supervised representation learning. | A recent fine-grained local/global precedent. It evaluates other fine-grained datasets, not the LeafLab supervised compact-student protocol. [Journal metadata](https://pubmed.ncbi.nlm.nih.gov/40366827/). |

Retain the original [output distillation](https://arxiv.org/abs/1503.02531), [MobileNetV3](https://openaccess.thecvf.com/content_ICCV_2019/html/Howard_Searching_for_MobileNetV3_ICCV_2019_paper.html), and [Oxford Flowers102](https://www.robots.ox.ac.uk/~vgg/data/flowers/102/) citations. For the teacher, cite the [published DINOv2 paper](https://openreview.net/forum?id=a68SUt6zFt) (TMLR 2024; originally a 2023 preprint). In its [data-source appendix](https://openreview.net/pdf/e00d5b694b7463511c0c840099de47596874ff2d.pdf), Flowers102 training images are a retrieval source. Ten labeled examples per class describes **downstream fitting**, not all data available through pretraining. Continue citing [Park et al.'s Relational Knowledge Distillation](https://openaccess.thecvf.com/content_CVPR_2019/html/Park_Relational_Knowledge_Distillation_CVPR_2019_paper.html) for the general idea of transferring relations; its sample distances/angles are not our R term.

## Results to put in the paper

### Controlled LeafLab experiment

Use [the audited test results](FLOWERS102_FINAL_TEST_FINDINGS.md) as the main table. Same 1,020 training, 1,020 validation and 6,149 official test images; 20 epochs per fit; three matched seeds (17, 29, 43); one overview plus nine crop views; unchanged 1,114,194-parameter student. Checkpoints were selected on validation before official-test scoring. Macro recall weights classes equally; top-1 accuracy weights photographs equally.

| Recipe | Training change | Mean macro recall | Mean top-1 accuracy |
| --- | --- | ---: | ---: |
| A | Labels and global teacher guidance | 86.82% | 84.83% |
| B | A plus corresponding-view teacher guidance | 91.21% | 88.98% |
| C | B plus relative overview-to-detail transfer | 91.69% | 89.43% |
| D | C with pairing disrupted **only** in the relative term | 91.51% | 89.38% |

Report **B−A +4.40 pp** macro recall (adjusted 98.75% conditional interval **[+3.68, +5.10]**), **C−A +4.87 pp** ([+4.16, +5.58]), **C−B +0.48 pp** ([+0.10, +0.84]), and **C−D +0.18 pp** ([−0.07, +0.42]). The means and contrasts are rounded independently. The image-based intervals condition on the three fitted seeds; they do not estimate uncertainty across future retrainings. B−A corrected 1,182 seed–photo decisions and regressed 417. The two fixed overlap exclusions leave B−A positive in every seed; they are not proof of complete independence or absence of pretraining overlap.

### Published Flowers102 reference results

Use a separate table titled **Published reference results under different training protocols**. These are authors' reported test accuracies, not macro recall, LeafLab reproductions, or matched-cost experiments. The shared benchmark gives context; a higher score does not identify which training component caused it.

| Published system | Flowers102 result | Scope and comparison limit |
| --- | ---: | --- |
| Beyer et al., FunMatch / ResNet-50 student | **92.83%** at 10,000 epochs; **96.93%** at 1,000,000 epochs | Official train/validation/test splits; BiT teacher, ResNet student, heavy augmentation and much longer schedules. [Author appendix, Tables 4–5](https://arxiv.org/pdf/2106.05237#page=13). The paper's MobileNet experiment is on ImageNet, not this Flowers result. |
| [Peng, iterative self-distillation / ShuffleNet v2 ×1.0 (ICASSP 2022)](https://arxiv.org/pdf/2202.02265#page=3) · `peng2022iskd` | **98.41%** | §3 says official train/test split; Table 1's equal-total-epoch supervised baseline for this backbone also reports 98.41%. Different compact backbone, supervision and schedule; do not infer a matched validation-selection procedure. [Venue and citation](https://www.merl.com/publications/TR2022-020). |
| [Huang et al., AMR-VMamba (Journal of Imaging 2026)](https://www.mdpi.com/2313-433x/12/10/465) · `huang2026amrvmamba` | **96.32% ± 0.23 pp** | Same official 1,020/1,020/6,149 split; five-run mean ± SD, 30.1M reported model parameters. Different architecture and training question. Its EfficientNet-B0 reference is **90.53% ± 0.15 pp** under that study's procedure, not a baseline run by LeafLab. See §4 and Table 6. |
| [Dong et al., RLRR / ViT-B/16 (CVPR 2024)](https://openaccess.thecvf.com/content/CVPR2024/papers/Dong_Low-Rank_Rescaled_Vision_Transformer_Fine-Tuning_A_Residual_Design_Approach_CVPR_2024_paper.pdf) · `dong2024rlrr` | **99.5%** | Unstarred RLRR, fine-grained Table 3, not the VTAB-1k row. [Supplement Table 1](https://openaccess.thecvf.com/content/CVPR2024/supplemental/Dong_Low-Rank_Rescaled_Vision_CVPR_2024_supplemental.pdf) gives the official split sizes. It adapts an ImageNet-21k-pretrained ViT; adaptation parameter count is not the full deployed model size. |

[Kornblith et al. (CVPR 2019)](https://openaccess.thecvf.com/content_CVPR_2019/supplemental/Kornblith_Do_Better_ImageNet_CVPR_2019_supplemental.pdf) (`kornblith2019transfer`) is useful transfer-learning context, but its headline results refit on combined training and validation data (§A.2). Exclude Internet leaderboard numbers, Kaggle/random splits, 5-way few-shot episodes, Oxford 17 Flowers, and validation-only numbers from this official-test comparison. Do not list the in-project DINOv2 teacher's **99.61% exposed-validation accuracy** as test accuracy. Likewise, 1.11M parameters does not establish faster end-to-end inference: Compact still processes ten views.

## Draft related work and contribution

Prior work has shown that matching teacher and student image views can improve distillation on Flowers102 (Beyer et al., 2022). Precomputed crop supervision and transfer of local class scores have also been studied (Shen and Xing, 2022; Wei et al., 2024). We examine a compact recognizer that combines the full image with nine overlapping detail views. We train separate students with the ordinary distillation objective and variants that add teacher targets for corresponding image regions, keeping the architecture and inference procedure fixed. On Oxford Flowers102, the added corresponding-view guidance increased mean macro recall by 4.40 percentage points across three matched seeds. An additional overview-to-detail objective yielded a smaller improvement, but the disrupted-pairing control did not establish that the improvement depended on correct pairing in that objective.

The results support **a recipe improvement**, not the claim that matching alone caused the entire B−A gain. B retains A's objective and adds a weighted average of ten view-level losses, with additional teacher targets. The student update budgets were matched; total teacher and training compute need not be equal. D disrupts **the relative term**, not the added view guidance in B. That distinction belongs in Methods and Discussion.

## Before submission

1. **Revise Results first.** Carry over all seeds, both metrics, paired differences and gains/harms. Put published scores in context, and state which runs used the official test versus exposed validation. Do not give the demo an accuracy row; it illustrates how the fitted recognizers respond to edited inputs.
2. **Include the follow-ups honestly.** [Adaptive teaching](PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md) did not meet its overall benefit criteria; [VM/REL bridge](FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md) is a separate exposed-validation comparison; [feature transfer](FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md), completed after the October draft, did not justify replacing C (F−C **−0.46 pp**, 95% paired interval **[−1.11, +0.20]** on exposed validation). Do not fold those numbers into the A–D official-test table. If Tomato remains in the paper, its retrospective pipeline comparison does not show disease field accuracy or improvements from the Flowers training.
3. **If extending the claim, run one informative control before a broad sweep.** Propose B with the same number, weighting and cached set of teacher targets, but permute the nine detail targets within each photo while keeping global and overview guidance correct. Match initialization, schedule and seeds. This would help distinguish spatial correspondence from simply adding auxiliary supervision. It is not measured; following up on the now-inspected official test would be exploratory unless separately confirmed on untouched data. Existing checkpoints and predictions should be reused wherever compatible. Do not run this or a full FunMatch reproduction just to draft the paper.
4. **Substantiate any efficiency or generalization claim separately.** For an inference-speed claim, time preprocessing and all model views at batch one, with the same hardware, precision, and warmup; for training cost, include target extraction and cache cost. For cross-dataset generalization, require another predeclared dataset evaluation. Neither is implied by the current size or recall numbers.
5. **Close the human submission checks.** Agree on the manuscript scope, venue, actual authorship and contributions, AI-use disclosure, and rights to share examples, predictions, code or checkpoints. Use the [supplemental BibTeX shortlist](FLOWERS102_PUBLICATION_REFERENCES_20261119.bib) alongside existing citations; merge the existing SDD entry rather than citing it twice.

## Evidence and handoff

Targeted search through 19 November 2026: Flowers102 official-split classifiers, view-consistent distillation, cached crop targets, and local/global transfer. External numbers are tied to the original papers' tables and protocol descriptions; no benchmark repository was run. Internal evidence: [view-transfer methods](FLOWERS102_VIEW_TRANSFER_METHODS.md), [frozen test methods](FLOWERS102_FINAL_TEST_METHODS.md), [all-class results](FLOWERS102_FINAL_TEST_CLASSES.md) and [teacher development evaluation](FLOWERS102_DINOV2_FINDINGS.md). This is a bounded literature scan, not an originality certificate or submission review.

Rubric coverage: literature and attribution, controlled methods, Results/Discussion, and reproducibility. Handoff: use this note and the bibliography to revise the manuscript for supervisor and co-author review. The existing draft, demo and experimental records are unchanged; only the comparison note, reference list and compact project-log entries were added or updated. No new model run, data acquisition, or public submission.

## docs/research/FLOWERS102_SUPERVISOR_MANUSCRIPT_20261119.md

# Flowers102 manuscript delivered for internal supervisor review

19 November 2026 · Main integration · Actual outcomes, no new fitting, inference or submission.

The approved [publication plan](FLOWERS102_FINAL_PAPER_PLAN_20261119.md) now has a separate [manuscript and editable sources](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/output/pdf/leaflab_flowers102_submission_v1/README.md). The report uses the [frozen official-test methods](FLOWERS102_FINAL_TEST_METHODS.md) and [all-class outcomes](FLOWERS102_FINAL_TEST_CLASSES.md). The article, supplement and Word draft were rendered and rebuilt from a clean directory; the [verification record](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/output/pdf/leaflab_flowers102_submission_v1/review-checks.md) specifies tests, scope and limits. The historical October manuscript and the presentation/demo were left intact.

**Scientific scope and rubric:** task/recognizer design, mathematical objectives, official partitions, fair endpoints, complete results with harms, attribution against primary literature, validity limits, reproducibility and scholarly communication. The main recipe gain is +4.40 pp; C−B is +0.48 pp, while C−D crosses zero. Development follow-ups use examined validation only. The internal second numerical reader was GPT-6.2 Astra, not a human reviewer or author. Human authorship, release permissions and any journal submission remain open.

**Handoff:** human supervisor and prospective coauthors review the claim in Table 3, Table 1's control, the external context and the reproducibility statement. A future absolute-view permutation control is a proposal, not completed work.

## docs/research/FLOWERS102_TEACHER_STUDENT_PAPER_20261120.md

# Flowers102 paper revision: DINOv2 teacher and MobileNetV3 student

20 November 2026 · Main integration · private manuscript revision for supervisor review.

**Post-review edition (revision 3).** [Current article, editable source and change note](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/output/pdf/leaflab_flowers102_teacher_student_v3/README.md). Three internal AI reviewers evaluated the preceding edition for methods, statistics and prior work. This revision incorporates their wording and citation recommendations; they did not reapprove the new edition. All five tables, thirty native Word equations, four figure assets, the numerical inputs and the nine-page supplement are unchanged. No new experiment or external submission. Rubric relevance: method definition, fair evidence, limitations, academic attribution and reproducibility. Human supervisor review is next.

Question: given a multi-view student, should the transformer supervise only the fused answer, or also the source regions that produce it? The [canonical review source](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/output/pdf/leaflab_flowers102_teacher_student_v2/README.md) contains the Word manuscript, vector-typeset article and supplement, and executable checks. Earlier editions are unchanged.

The readback uses development JSON only, not new native computation. Each development study's validation ID, label and file-hash manifest matched the same 1,020 photos. In fresh ordinary (A) versus region-matched (B) students, mean winning-label agreement with the global teacher rose from 88.46% to 92.42%, mean JS divergence fell from 0.1300 to 0.0956 bits, pooled-detail accuracy rose 81.63% to 90.82%, and overview accuracy rose 86.27% to 87.29%. On jointly correct inputs, runner-up agreement was 397/2,655 versus 457/2,655 seed–image decisions. These are post hoc diagnostics of the selected fits on an exposed validation set. They are not per-crop correctness, evidence about the biological acceptability of runner-up labels, or an independently confirmed mechanism.

The frozen official-test recognition gain remains +4.3956 pp macro recall (adjusted +3.6805 to +5.1030). No labels-only or teacher official-test score exists. D tests disrupted *relative* pairing, not shuffled *absolute* supervision. No fresh training, dataset, target extraction, evaluation or GPU action. Human authorship, release and submission decisions are outstanding.
