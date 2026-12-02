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
