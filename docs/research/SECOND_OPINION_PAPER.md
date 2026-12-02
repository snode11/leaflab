# When a Second Opinion Hurts: An Exploratory Study of Benefit-Aware Specialist–VLM Routing

Research-paper draft · 5 October 2026 · Human academic review pending

## Abstract

A vision-language model can correct a specialist classifier, but can also replace a correct answer with an incorrect one. We investigate whether information available before querying a pretrained vision-language model distinguishes these outcomes better than specialist uncertainty alone. The exploratory study uses 580 exposed source-development images in 452 operational groups, covering three tomato-leaf labels from PlantSeg and PlantVillage. A fixed Compact classifier supplies the primary answer, pretrained Qwen3-VL-4B supplies the second opinion, and DINO provides auxiliary signals. Four feature configurations combine confidence, inter-specialist disagreement and fixed image-transformation responses. Two logistic models estimate correction probability minus harmful-override probability, with matched difficulty and inexpensive benefit controls across six call ceilings. Compact classified 535/580 images correctly; Qwen classified 105/580 correctly despite all outputs being parser-valid. At the declared 20% ceiling, full-feature benefit routing made ten calls, correcting two errors and introducing five. Confidence routing made 115 calls with net −42, while inexpensive benefit routing also had net −3. No realized nonzero-budget arm improved overall correctness. Cached expert-training ancestry, exposed data and incomplete cost measurements preclude confirmatory or deployment claims. The findings support retaining the specialist default and reporting this bounded negative result rather than promoting automatic overrides.

## 1. Introduction

Choosing an image classifier is not necessarily a choice between using a specialist everywhere and replacing it everywhere with a general vision-language model. A third possibility is selective consultation: obtain the specialist's answer first, then query a second model only when it is expected to help. This arrangement is attractive when most specialist predictions are already correct. However, the second model is fallible, and requesting it on a difficult image does not guarantee a better answer. A useful decision rule must distinguish a recoverable specialist error from a case where consultation introduces a new error.

This distinction motivates the present study. Specialist confidence identifies uncertainty in the first model; it does not directly estimate the second model's incremental correctness. Inter-specialist disagreement and responses to controlled image changes might supply additional information, but acquiring those signals also requires computation. Their value therefore needs comparison with an equally trained, inexpensive control, rather than only an unlearned confidence ranking. The option to retain the original answer must remain explicit.

We examine three questions. First, does estimating corrections and harmful overrides produce more useful second-opinion decisions than predicting specialist difficulty? Second, do auxiliary specialist and transformation-response features add value beyond confidence, margin and entropy from the primary specialist? Third, what can call counts and the available timing records establish about the practical value of this arrangement? These questions are evaluated on fixed paired predictions, not through a new search over expert architectures or prompts.

The application context is annotation-based tomato-leaf image classification. The research object is model selection, not agricultural diagnosis, symptom localization or clinical decision support. The population consists exclusively of previously exposed source-development images. Historical expert checkpoints are reused, and their training ancestry prevents a leakage-free nested estimate of selector generalization. The study is consequently an exploratory diagnostic of a specific model pairing, feature set and execution recipe.

Its contribution is a transparent controlled negative result. We retain unsuccessful policies, distinguish correcting an error from merely avoiding a call, and separate computational accounting from complete latency measurement. Neither the help-minus-harm formulation nor the existence of a working routing implementation is presented as algorithmic novelty. The practical conclusion is bounded by the recorded population and does not imply that second opinions are universally ineffective.

## 2. Related work

Learning to defer already treats the consulted expert as potentially fallible. Mozannar and Sontag [1] formulate a system loss involving both classifier and expert error, including an additive query cost. The relevant decision is therefore relative correctness, not classifier uncertainty alone. Their method learns a classifier and rejector through a particular cost-sensitive surrogate. Our frozen-specialist procedure instead fits two binary logistic models to paired outcomes; it is neither a reproduction of that surrogate nor entitled to its consistency guarantees.

Routing and cascading also provide an established quality–cost perspective. Dekoninck, Baader and Vechev [2] describe decisions based on estimated quality and cost, including whether to continue a model sequence using information already obtained. Running a specialist and then deciding whether to consult Qwen is a restricted instance of this structure. Their framework motivates the decision problem but does not establish the accuracy, calibration or cost effectiveness of our estimates.

In particular, correction probability minus harmful-override probability equals conditional expected correctness change for the true paired outcome distribution. This is an accounting identity, not a new objective. Separately fitted probabilities need not form a coherent joint distribution or be calibrated. Moreover, ranking by expected correctness gain alone does not solve a variable-cost allocation problem. We therefore describe the experiment as controlled feature and target comparisons under call ceilings, not superiority over published routing systems or a complete cost-aware optimization benchmark.

## 3. Methods

### 3.1 Population and fixed experts

The study contains 580 source-training images in 452 operational groups. PlantSeg contributes 154 images in 142 groups, with class supports 62 early blight, 35 late blight and 57 leaf mold. PlantVillage contributes 426 images in 310 groups, with corresponding supports 40, 338 and 48. The ordered labels are fixed throughout. Groups do not cross sources or historical folds; overall group sizes range from one to four images, with median one.

The three historical held folds contain 197, 193 and 190 images and 150, 152 and 150 groups. Each image uses its held-fold Compact and DINO checkpoint, not a final deployment checkpoint evaluated on its fitting population. The separate 138 exposed validation images, all 940 comparison images and Rachin images are excluded. Retaining these exclusions does not make the included source data previously unseen.

The primary expert is the fixed Compact `cross_source` classifier, using a MobileNetV3-Small encoder with a whole-image branch and an attention-pooled nine-crop branch. The two branches' class-probability vectors are averaged equally. Its ten internal 224×224 views are distinct from the five external probe images described below. DINO B uses the retained ordinary adaptation of DINOv2 ViT-S/14 at 280×280 input resolution. It is an auxiliary feature producer, not an outcome-selected replacement baseline. Both specialists execute on CPU in FP32 for this collection.

The second opinion is pretrained Qwen3-VL-4B-Instruct without an adapter. Its pinned recipe uses CUDA/BF16/SDPA, batch size one, EXIF-aware RGB input padded to 384 square, 144 image tokens, a 2048 total-token bound, greedy one-beam generation and at most 32 new tokens. Exact untrimmed label matching determines parser validity. Publisher pins, implementation records and historical checkpoint access are documented in the reproducibility appendix. No specialist or Qwen training is performed in this study.

### 3.2 Pre-call signals

Both specialists process five fixed views: the original JPEG; a lossless PNG encoding control with identical decoded RGB pixels; independent brightness changes of 0.85 and 1.15; and Gaussian blur with radius `min(4.0, max(0.25, min(width,height)/384.0))`. Each perturbation is derived directly from the original RGB image. Perturbation responses are compared with the PNG control, keeping encoding effects separate. Label preservation under these probes is assumed, not newly established.

The S block contains Compact's original maximum probability, top-two margin and natural-log entropy. The D+A block contains the corresponding three DINO measures and binary disagreement between the original predicted labels. The T block contains seven measures per specialist: total variation between original and encoding-control probabilities, followed by total variation and predicted-label change for each of the three perturbations relative to the control. Total variation is half the sum of absolute probability differences.

The four configurations are S, S+D+A, S+T and S+D+A+T, containing 3, 7, 17 and 21 features. Importantly, S+T still requires DINO probes. Features exclude truth, source, filenames, group or image identifiers, Qwen answers and post-call timing. Identifiers support only joins, split enforcement and deterministic ties. Specialist probability vectors must already be valid, finite and correctly ordered; invalid vectors are not repaired by renormalization, and Qwen probabilities are not invented.

### 3.3 Targets and finite selector fitting

Let s and v indicate correctness of the specialist and effective second opinion. An invalid or failed Qwen attempt falls back to the specialist, making v=s for that operational outcome while still consuming a call. The binary help target is h=(1−s)v and the harmful-override target is a=s(1−v). Two L2 logistic models estimate these targets; their predicted difference supplies the benefit score. A nonpositive score retains the specialist. Matched difficulty models instead predict 1−s using each feature configuration.

For each held fold, the other two folds supply both fit/validation directions to select regularization separately for each binary target. The selected model is then refitted on those two folds and evaluated on the held fold. This is cached-feature tuning, not nested expert-and-selector evaluation. The fixed solver is scikit-learn logistic regression with an intercept, `lbfgs`, L2 regularization, C in {0.1, 1, 10}, 1000 maximum iterations, tolerance 10⁻⁸ and seed 20261004. Nonconvergence is a failed fit rather than permission to enlarge the search; constant targets use recorded constant predictors.

Continuous features use fitting-row means and population standard deviations; zero-variance features map to zero and binary features remain unscaled. There is no class reweighting, imputation, calibration or feature selection. Fitting loss weights images equally. Validation log loss averages rows within groups, then groups equally within each represented source, then sources equally. The two tuning directions receive equal weight; ties within 10⁻¹² select smaller C. There is no source-by-class balancing. Only log-loss evaluation probabilities are clipped to [10⁻¹², 1−10⁻¹²].

Four configurations, three targets, three C values, two tuning directions and three held folds produce 216 candidate fits, followed by 36 refits. These are selector fits, not expert training. No final deployment selector is fitted.

### 3.4 Controls and call ceilings

The eight learned arms comprise benefit and difficulty models for each configuration. Four fixed diagnostic rankings use low Compact confidence, high entropy, original specialist disagreement and maximum Compact transformation total variation. The transformation rule requires Compact probes but not DINO. Specialist-only and operational call-all are reference endpoints; uniform exact-k random selection is evaluated analytically rather than executed.

The six frozen ceilings are 0%, 5%, 10%, 20%, 40% and 100%. Within each held fold, k is the floor of the ceiling multiplied by its image count. Descending scores determine selection; ties use a fixed seeded hash of image identity, never truth or source. Benefit arms select at most k positive scores, whereas the diagnostic controls consume exactly k calls. At the declared 20% reference, the fold allocations are 39, 38 and 38: 115 calls, not 116. Equal ceilings therefore need not mean equal actual calls or computational cost.

### 3.5 Outcomes, accounting and evidence

Accuracy uses all 580 images, while macro-F1 equally averages F1 over the three fixed labels. Undefined required F1 values produce a null aggregate rather than an invented score; no such aggregate is undefined here. Corrections C count wrong specialist answers made correct, and harms H count correct answers made wrong. Net change C−H must equal final correct count minus specialist correct count. Invalid raw Qwen outputs count as incorrect in standalone metrics, separately from operational fallback.

Source-specific gain averages correctness change within groups and then equally across groups. The secondary equal-source contrast averages the two source gains. This differs from pooled image accuracy and is not an average of fold estimates. Although optional exploratory bootstrap intervals were specified, none were emitted; this report makes no significance or equivalence claim.

The fixed collection contains 6380 production logical predictions: 580 original Qwen predictions and 2900 from each specialist. Nine separately accounted cold-timing attempts bring the total to 6389 attempts across 16 model loads; those cold attempts are excluded from policy replay. Compact's internal ten-view computation accounts for 29,000 production encoder-view evaluations. Policies subsequently select among the retained production outputs; their routed call counts are retrospective decisions, not separate repeated model experiments. The 42,920 policy decisions consequently do not constitute additional independent cases. Timing is a serial component replay with missing components, not an interleaved deployment measurement or evidence of meeting a numerical latency target.

## 4. Results

### 4.1 Correction opportunity and reference policies

Compact classified 535/580 images correctly (92.2414%), with macro-F1 89.7451%. Qwen classified 105/580 correctly (18.1034%), with macro-F1 11.0444%. All 580 Qwen outputs were parser-valid, but 558 were early blight, ten late blight and twelve leaf mold. Retained exact strings corroborate this concentration in both sources. Its cause is unknown; validity of output format is not evidence of classification quality.

Paired outcomes comprise 93 both-correct cases, 33 both-wrong cases, twelve Qwen-only correct cases and 442 specialist-only correct cases. Qwen thus offered twelve possible corrections among the specialist's 45 errors, together with many more harmful-replacement opportunities. Because no invalid attempts occurred, raw Qwen and operational call-all accuracy coincide.

**Table 1. Declared 20% reference contrasts.** All rows concern the same 580 images. Specialist-only and call-all are reference endpoints, not 20% policies. Macro-F1 equally weights the three fixed labels; net change is relative to specialist-only.

| Strategy | Calls | Corrections | Harms | Net | Correct/580 | Macro-F1 % |
|---|---:|---:|---:|---:|---:|---:|
| Specialist-only | 0 | 0 | 0 | 0 | 535 | 89.7451 |
| Low confidence | 115 | 12 | 54 | −42 | 493 | 79.8564 |
| Benefit, S only | 3 | 0 | 3 | −3 | 532 | 88.9478 |
| Difficulty, S only | 115 | 12 | 54 | −42 | 493 | 79.8564 |
| Benefit, S+D+A+T | 10 | 2 | 5 | −3 | 532 | 88.8116 |
| Difficulty, S+D+A+T | 115 | 11 | 46 | −35 | 500 | 81.2532 |
| Call-all Qwen | 580 | 12 | 442 | −430 | 105 | 11.0444 |

Full benefit routing preserved 39 more correct answers than confidence, but used ten calls rather than 115. Its two corrections and five harms still reduced correctness to 532/580. The inexpensive S-only benefit learner reached that same correct count using three calls. These observations support harm avoidance relative to the high-call controls, not overall improvement or superiority at matched actual calls.

### 4.2 Ablations, budgets and sources

Full-feature difficulty routing had net −35, while S-only difficulty matched confidence's aggregate outcome. The difference from benefit routing combines target choice with the positive-score refusal rule. It cannot be attributed exclusively to better ranking of corrections.

S+T made eleven calls with no corrections and nine harms. S+D+A made fourteen calls with two corrections and four harms. Although S+D+A lost one fewer pooled correct prediction than the full learner, its group/source-weighted result was more negative. This metric-dependent contrast does not justify selecting a winner after inspection.

Every realized nonzero-budget arm had negative pooled net change and negative overall equal-source group gain. Benefit selections stayed unchanged from 5% through 100% because too few scores were positive to fill the smallest positive ceiling. Zero-call policies simply retained the baseline. At 20%, the analytic random expectation was 2.3701 corrections and 87.6476 harms, not another observed run. The complete-arm record linked in the appendix retains all configurations, controls and budgets.

**Table 2. Source-specific reference performance and full-benefit outcomes at 20%.** Correct counts use each source's image denominator. Group gain averages correctness change within groups, then equally across groups within that source; pp denotes percentage points.

| Source | Images/groups | Specialist correct | Raw Qwen correct | Full corrections/harms/net | Full group gain, pp |
|---|---:|---:|---:|---:|---:|
| PlantSeg | 154/142 | 130 | 61 | 2/4/−2 | −0.9390 |
| PlantVillage | 426/310 | 405 | 44 | 0/1/−1 | −0.0806 |

Both sources had negative full-benefit net change. Their equal-source group gain was −0.5098 pp, compared with pooled image gain −0.5172 pp. Across folds, net changes were −2, 0 and −1. The middle fold nevertheless had positive weighted gain because its correction and harm carried different group/source weights; this is compatible with zero pooled change, not uniform evidence of improvement.

### 4.3 Recorded computational burden

At the reference ceiling, selected dispatch durations summed to 678.16 seconds for full benefit, 119.13 seconds for S-only benefit and 135.15 seconds for confidence. Full benefit's additional specialist probes explain why fewer Qwen calls cannot establish lower total cost. These numbers are serial component replays, not complete policy latencies.

All policy cost records remained incomplete. Router time and separate read, transfer, decoding/parsing and per-attempt cleanup components were unmeasured. Dispatch durations overlap their component breakdown and must not be added to it. Missing values are not zero, and no cost-aware success threshold was passed.

## 5. Discussion

The primary scientific observation is the mismatch between detecting difficulty and identifying useful assistance. The specialist was wrong on only 45 images, and the particular Qwen condition corrected twelve while disagreeing incorrectly with many otherwise correct answers. An uncertainty ranking therefore encountered a poor second-opinion trade-off. Learning benefit reduced the damage largely by refusing calls, but the selected corrections did not outweigh harmful overrides.

The inexpensive learned control is decisive for interpreting feature complexity. Full benefit routing performed much better than confidence in correct-count terms, yet it did not outperform S-only benefit on that count and required additional model responses. Its macro-F1 was also slightly lower. These findings do not establish that transformation or disagreement signals lack information; they establish that their usefulness was not demonstrated by the frozen finite procedure. An ablation with a marginally less negative pooled result cannot be promoted over conflicting weighted evidence.

The striking Qwen output concentration remains an observation rather than a diagnosis. Exact valid strings exclude neither a modeling limitation nor a recipe-specific problem. This study did not isolate prompt effects, hardware effects, preprocessing causes or broader VLM competence. Explaining the concentration would require a separately designed diagnostic; changing the prompt after inspecting these results would change the condition rather than repair the reported evidence.

The strongest validity limitation is expert-training ancestry. Selector-training features for one fold can come from a specialist trained on the selector's subsequent evaluation fold. Restricting scaling and logistic fitting to their designated rows does not remove that upstream dependency. Historical checkpoint and architecture selection were also exposed. Consequently, held-selector results are conditional exploratory diagnostics, not unbiased generalization estimates. No bootstrap was reported, and even conditional intervals would not remove exposure or account for retraining uncertainty.

Source imbalance also shapes interpretation. PlantVillage contains 338 late-blight images among 426, whereas PlantSeg has more even label support. Reporting both pooled and source/group-weighted outcomes prevents the larger source from silently defining every conclusion, but operational grouping is not proof of biological independence. Transformed views, repeated policies and historical folds are not extra independent populations. Annotation-relative correctness cannot support claims about diagnosis, healthy or unknown categories, or usability.

Finally, practical routing must charge for acquiring its signals. The replay does not measure resident-model scheduling, switching or complete end-to-end latency. Historical CUDA/BF16 results do not certify an application's different execution profile. Successful collection, software repair and retention of local records made the negative result inspectable; they did not establish scientific success or authorize deployment. Stronger conclusions would require independent evaluation ancestry and complete costs under a separately fixed protocol, not merely another favorable source-data split.

## 6. Conclusion

This exploratory source study tested whether pre-call specialist signals could identify a beneficial Qwen second opinion. The full benefit estimator reduced harmful overrides relative to confidence and difficulty controls, but no realized nonzero-budget arm improved overall correctness. The simple S-only benefit learner matched its correct count with fewer calls, and incomplete timing prevented a cost-effectiveness conclusion.

The useful contribution is the bounded negative comparison: corrections, harms, matched inexpensive controls, actual calls and source-specific weighting explain why selective consultation did not justify replacing the specialist default. The result does not establish universal VLM failure, statistical equivalence or a new routing principle. Retain the specialist as the default, preserve the unsuccessful policies and their evidence, and proceed to human writing review rather than immediate rerunning or promotion of automatic overrides.

## References

1. Mozannar, H., and Sontag, D. (2020). *Consistent Estimators for Learning to Defer to an Expert*. Proceedings of the 37th International Conference on Machine Learning, PMLR 119, 7076–7087. [Official record](https://proceedings.mlr.press/v119/mozannar20b.html); [primary paper](https://proceedings.mlr.press/v119/mozannar20b/mozannar20b.pdf), §3 equations (1)–(2) and §4. Used for the fallible-expert/relative-correctness foundation, not an implementation guarantee.
2. Dekoninck, J., Baader, M., and Vechev, M. (2025). *A Unified Approach to Routing and Cascading for LLMs*. Proceedings of the 42nd International Conference on Machine Learning, PMLR 267, 12987–13010. [Official record](https://proceedings.mlr.press/v267/dekoninck25a.html); [author manuscript v3](https://arxiv.org/html/2410.10347v3), §2 equation (1) and §3. Method support was previously checked in author HTML, not certified byte-identical to the proceedings PDF.

## Appendix A. Team-copy reproducibility and access

This private-team copy preserves the title, abstract, Sections 1–6, references
and both tables of the accepted 5 October draft. Only this access appendix is
adapted for the small repository. It is not a new experiment or an institutional
submission. Original owner record:
`outputs/reports/2026-10-05_second_opinion_paper_draft.md`.

### Included evidence and implementation

- [Selected aggregate summary](second_opinion_summary.json): numerical fields
  copied from the accepted local summary; execution and machine identities omitted.
- [All arms and panels](all_arms_by_panel.csv): byte-preserved table of the
  frozen controls, ablations and call ceilings, including unsuccessful outcomes.
- [Specialist adapters](../../experiments/leaf_second_opinion/specialists.py),
  [feature contracts](../../experiments/leaf_second_opinion/features.py),
  [selector](../../experiments/leaf_second_opinion/selector.py),
  [evaluation](../../experiments/leaf_second_opinion/evaluation.py), and
  [cost replay](../../experiments/leaf_second_opinion/replay.py): retained source.
- [Fixed source-campaign guide](../guides/2026-10-04_second_opinion_source_campaign.md):
  historical operational contract, not permission or a fresh runnable configuration.
- [Current status](../archive/2026-10-06_earlier_handoff_overview.md#current-team-handoff--6-october-2026) and [asset setup](../guides/ASSETS_AND_RIGHTS.md#getting-datasets-and-model-files):
  how to work with this checkout and request missing artifacts.

The fixed prompt digest is
`c2f47bd3fb18ea05c9212f291d836064bee769c170a3307f4a3723d73bc1bc4d`;
the exact parser is `qwen_leaf_exact_v1`. Historical specialist fold seeds are
20260926–20260928, Qwen's is 20260921, and selector/tie seed is 20261004.
Recorded selector versions are NumPy 1.26.4, SciPy 1.17.1 and scikit-learn 1.7.1.
Identifiers describe retained execution, not newly tested native compatibility.

### Owner-held evidence

Request the minimal permitted original records from the owner for deeper audit
or reproduction: frozen source design, runtime protocol, accepted readout,
Statistics/Writing reviews, preparation/cohort and producer bindings, selected
raw collection/analysis records and their verified export/capture/environment
receipts. Exact trained checkpoints are needed for native reproduction; public
base weights do not substitute for those states. None of those requests requires
uploading the entire owner workspace to GitHub. Dataset/model acquisition and
rights remain as described in the asset guide; byte-exact source-image
reconstruction is not certified by this checkout.

The owner-held descriptive readout was accepted by Statistics, and the paper
draft by Literature/Writing. Main checked the frozen-method descriptions,
seven reference rows, two source rows, timing/random/count values and preserved
tables against the retained small evidence. Those dated reviews are not fresh
independent reproduction of this repository. The complete source study succeeded
operationally; its scientific routing outcome was negative.

### Authorship and limits

Draft synthesis was produced by AI project role Member C, with Main editorial
integration and AI Statistics/Literature review. These roles are not human
student authors. Human review, understanding, revision, contribution attribution,
institutional formatting and applicable AI-use disclosure remain pending.
No institutional approval, novel algorithm, independent generalization,
complete latency/cost success or automatic model promotion is claimed.
