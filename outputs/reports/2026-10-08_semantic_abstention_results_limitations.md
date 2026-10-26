# Semantic filtering changes the abstention trade-off without demonstrating joint benefit

8 October 2026 · institution-neutral Results and Limitations draft.

## Results

### Study population and operating point

The completed selective-prediction comparison examined whether semantic scope
evidence added useful answer-or-abstain information beyond specialist confidence.
The scored panel contained 580 supported tomato-leaf images and 60 unsupported
inputs. Supported references were early blight (102), late blight (373) and leaf
mold (105); 426 supported images came from PlantVillage and 154 from PlantSeg.
All unsupported inputs were selected, organ-reviewed nonleaf PlantSeg cases.
The panel comprised 510 known scored components, including two mixed supported/
unsupported components retained intact. Both producer stages succeeded for all
640 arrivals. There were no technical failures or unknown supported correctness
outcomes; scientific withholding therefore did not conceal missing outputs. [R1]

The specialist was Compact `cross_source`: retained held-fold outputs supplied
supported predictions, and the corresponding fold producer scored unsupported
inputs using the original ten-view processing with equal overview/detail
**branch** probability fusion (`0.5*overview + 0.5*nine-tile detail`), not an
equal average of ten probability vectors or the final app checkpoint.
Semantic embeddings came from frozen OpenCLIP ViT-B/32
`laion2b_s34b_b79k`, CPU FP32, with its original RGB224 preprocessing/text
interface and the fixed `leaf_scope_contrast_v1` bank of three task and seven
contrast strings. MSP is the maximum specialist probability; every selector
either returns the unchanged Compact argmax or withholds the disease answer,
never generates a replacement Qwen answer. [R6, §§3–4]

This was an exposed, transductive comparison using retained specialist outputs
and frozen empirical score references, not an independently calibrated external
test: its empirical CDFs used valid scores from the entire predeclared scored
S+U panel, not a future independent supported-Cal-only population. The candidate
q combined MSP and semantic-scope percentiles through their
minimum; scope measured the largest task cosine minus the largest contrast
cosine. The primary operating point matched **pooled supported answer coverage**
at 90%, or 522/580 images, rather than imposing identical answer sets. Unsupported
acceptance was measured separately: accepting an unsupported input meant answering
outside the three-class task, not making an ordinary disease-label error. [R1, R2]

### The primary comparison shows a trade-off

| Primary outcome | MSP confidence-only | Semantic-scope/MSP conjunction q |
|---|---:|---:|
| Supported answers / supported arrivals | 522/580 (90.00%) | 522/580 (90.00%) |
| Supported errors / supported answers | 23/522 (4.4061%) | 28/522 (5.3640%) |
| Correct supported answers / supported arrivals | 499/580 (86.0345%) | 494/580 (85.1724%) |
| Unsupported answers / unsupported arrivals | 50/60 (83.3333%) | 43/60 (71.6667%) |
| Source/component-weighted supported coverage | 89.3924% | 89.6115% |
| Source/component-weighted supported-answer risk | 4.7303% | 5.9803% |
| Source/component-weighted unsupported acceptance | 83.8983% | 72.0339% |

At the same pooled coverage, q accepted five more supported errors and seven
fewer unsupported inputs than MSP. Both withheld 58 supported answers: q withheld
17 wrong and 41 correct answers, compared with MSP's 22 wrong and 36 correct.
The candidate thus changed the error/applicability trade-off rather than
demonstrating lower supported-answer risk without greater unsupported acceptance.
Its remaining 43/60 unsupported acceptances also preclude describing it as a
validated safety filter. Weighted coverage was **not matched**: the weighted
rows describe the same pooled-coverage cutoffs under a companion estimand, not
a separately optimized equal-weighted-coverage comparison. [R1]

All four frozen candidate-minus-MSP contrasts are retained below. Differences
and interval endpoints are percentage points; negative differences are favorable.

| Primary contrast | Difference (pp) | Conditional 95% percentile interval (pp) |
|---|---:|---:|
| Pooled supported-answer risk | +0.9579 | [−0.1942, +2.0716] |
| Pooled unsupported acceptance | −11.6667 | [−27.1461, +1.6400] |
| Weighted supported-answer risk | +1.2499 | [−0.4191, +2.8889] |
| Weighted unsupported acceptance | −11.8644 | [−26.6667, +0.8547] |

Each stored series had 10,000/10,000 defined draws, with seed 20261007. The
paired whole-known-component bootstrap retained frozen CDFs and weights and
matched boundaries within each draw. These are individual conditional intervals,
not simultaneous familywise guarantees. All cross zero: they establish neither
equivalence nor a beneficial effect, and do not prove population harm or the
absence of every possible benefit. The intended joint benefit was not
demonstrated on this panel. [R1]

The other frozen controls remain descriptive. At pooled 90% supported coverage,
probability margin had 23/522 supported errors and 50/60 unsupported acceptances;
negative entropy 25/522 and 52/60; task maximum cosine 35/522 and 17/60;
Maximum Concept Matching (MCM; Ming et al., 2022), the maximum softmax over the
three task cosines at temperature 1, had 38/522 and 57/60; scope margin alone
40/522 and 37/60. [R6, §4; R7, §3 equation (1), §4.1/B.2]
Accept-all had 45/580 errors and 60/60 unsupported acceptances and is not a
90%-matched selector. The stronger unsupported rejection of task maximum cannot
be selected retrospectively as a new winning policy; its supported risk and
weighted coverage differ. No favorable coverage point or control replaces the
declared primary result. [R1]

### Saved decision changes distinguish applicability from error recognition

The cached diagnosis reconstructed the primary decisions without model calls,
CDF refitting or new thresholds. The supported selected sets exchanged 23 images
in each direction. Candidate-only answers included 14 correct and nine wrong;
MSP-only answers included 19 correct and four wrong. Consequently, nine admitted
errors minus four removed errors explain the five-error increase. Unsupported
acceptance fell through **11 removals and four additions**, not seven one-way
removals. All 23 MSP-only supported cases and all 11 MSP-only unsupported cases
were scope-percentile limited; 22/23 candidate-only supported cases and all four
candidate-only unsupported cases were confidence-percentile limited. This is
selection accounting, not evidence of an internal biological causal mechanism. [R2]

The five extra errors were concentrated in PlantSeg swap counts (seven admitted
versus two removed errors); PlantVillage had two in each direction. Source-specific
coverage was unequal. Class-level supported swaps were early blight eight in/
three out, late blight nine/eight and leaf mold six/twelve. In particular, global
90% coverage did not guarantee equal class coverage: leaf-mold coverage was
81/105 for q and 87/105 for MSP. These are descriptive cuts, not subgroup tests. [R1, R2]

Six fixed MSP bins were used for descriptive within-source ordering:
`[1/3,.5), [.5,.7), [.7,.9), [.9,.95), [.95,.99), [.99,1]`.
Higher positive scores win, with half credit for ties; only within-source/bin
pairs contribute. [R2]

| Ordering comparison | Image pairs | Scope AUC | Raw-MSP AUC |
|---|---:|---:|---:|
| PlantSeg: correct versus wrong supported | 558 | 0.5376 | 0.4086 |
| PlantVillage: correct versus wrong supported | 614 | 0.2638 | 0.7280 |
| Both sources, summed within-cell correct/wrong pairs | 1,172 | 0.3942 | 0.5759 |
| PlantSeg: correct supported versus unsupported | 2,304 | 0.6055 | 0.4492 |

Scope ordering was compatible with an applicability association in the selected
PlantSeg correct-supported/unsupported comparison, but did not provide consistent
supported-correctness ordering across sources. The applicability comparison
excluded wrong supported images; it is not an all-supported applicability test.
Pair totals weight cells by pair counts, not equally by source or component.
Residual within-bin confidence, class/source mixture and repeated observations
prevent interpreting these AUCs as independently validated added information. [R2]

### Measured operational cost

The recorded collection elapsed time was 114.3332 seconds, with sampled process-tree
peak RSS of 1,783,726,080 bytes. Work comprised 640 scope-image calls, ten text
encodes, one scope load, three fold loads and 60 unsupported specialist calls
covering 600 views; there were no fresh supported specialist forwards. This is
the measured collection scope, not the cost of fresh end-to-end classification
of every arrival. The 2,917.8106-second enclosing window included failure, repair
and observation delay and is not inference latency. Sampled RSS is not a
continuous peak guarantee, and this full-score comparison measured no early-skip
compute saving or deployed human utility. The earlier failed root remains
separate and unpooled. [R1, R3]

## Limitations and interpretation

Exposure and transductive empirical references restrict inference. The conditional
intervals do not cover retraining uncertainty, prospective calibration or
biological-population independence. Known-record components do not close all
ancestry/pretraining dependencies. Labels are attributed dataset references, not
new expert diagnoses. The unequal supported class mix and the sole selected
PlantSeg unsupported stratum limit extrapolation to healthy leaves, other diseases,
everyday photographs, unfamiliar sources or field diagnosis. [R1, R2]

The diagnosis is outcome-known and post hoc. Binning confidence is not exact
confidence conditioning. Sparse/empty cells remain visible: bin S/U supports
were 5/0, 58/11, 42/6, 14/6, 42/11 and 419/26. One wrong PlantVillage image in
the highest bin contributed 350 pairs. Seven supported-correct/wrong pairs shared
a known component; even pairs without such overlap repeatedly reuse observations.
Neither pair counts nor bootstrap draws are independent image sample sizes.
No new pair-level interval, p-value or causal residual-signal claim follows. [R2]

Independent validation remains unproven. The completed PlantDoc metadata audit
established textual release facts but stopped before admission: exact mold
meaning, original-view references/parentage, underlying image-use authority and
exposure closure for all three roles remained unresolved. Box/name counts are
not eligible independent samples. This is a limitation of the inspected route,
not an empirical claim that PlantDoc is universally unusable. Crops, guessed
references or reassigned exposed records cannot silently fill the gap. [R4]

The useful contribution is an auditable controlled incremental-information and
failure-condition investigation. Semantic scope changed which inputs received
answers, but this study did not demonstrate joint benefit beyond confidence.
Earlier classification, referral and second-opinion studies remain separate
context rather than independent tests of this question. A working application
does not establish scientific reliability, calibrated production rejection or
algorithmic/worldwide novelty. The candidate policy remains unavailable and
inactive; no app default, producer, class or original-view recipe changes. [R1–R5]

## Evidence and provenance appendix

- R1: [accepted numerical/uncertainty readout](../research_notes/2026-10-08_selective_prediction_scientific_results_review.md).
- R2: [cached diagnosis](../analysis/selective_semantics_20261008/member_c_memo.md),
  [small summary](../analysis/selective_semantics_20261008/summary.json) and
  [accepted diagnosis review](../research_notes/2026-10-08_selective_prediction_semantic_diagnosis_review.md).
- R3: [actual completion and retirement](../research_notes/2026-10-08_selective_prediction_scientific_execution.md#actual-complete-output-retirement-and-read-only-admission).
- R4: [consolidated metadata-feasibility STOP](../research_notes/2026-10-08_plantdoc_metadata_feasibility_review.md).
- R5: [PROJECT](../../PROJECT.md), [current Results](../../docs/RESULTS.md) and
  [academic handoff](../../docs/ACADEMIC_HANDOFF.md).
- R6: [frozen executed score/producer contract](../../docs/superpowers/specs/2026-10-08-selective-prediction-validation-protocol.md),
  §§3–4. Dated preparation/admission wording does not override the actual
  completion and retirement record R3.
- R7: Ming, Y., Cai, Z., Gu, J., Sun, Y., Li, W., and Li, Y. (2022).
  *Delving into Out-of-Distribution Detection with Vision-Language Representations*.
  NeurIPS 2022. [Primary manuscript](https://arxiv.org/html/2211.13445v1), §3
  equation (1), §4.1 Model and Appendix B.2;
  [primary metadata](https://arxiv.org/abs/2211.13445).
  These narrowly checked passages support score attribution and default
  temperature, not reproduction of that paper's benchmarks, guarantees or efficacy.

Completed-run manifest identity, inherited from accepted Main verification:
`69de81a85124b03c47f2124f9b3a53d6c2432e5352d69294c2f8476b6ad6fdc5`;
release identity `6b5c0bf588008fd0b2d9fecb52f00d2db3bf977fdc768b60c3c7254c13e45429`.
No asset reauthentication or new analysis is claimed by this writing milestone.
The [claim companion](2026-10-08_semantic_abstention_claims.json) records source
locations, denominators, qualifications and review status.

AI Member C authored the prose and evidence map. Human academic adaptation,
student contribution attribution, bibliography style and applicable AI disclosure
remain pending; this is not a signed thesis or submission approval. Prior result/
diagnosis acceptance is not review of this new manuscript prose. The actual
[Statistics prose review](../research_notes/2026-10-08_semantic_abstention_writing_statistics.md)
is ACCEPT C0/I0/M0. These producer/MCM clarifications address the consolidated
Literature review's I1/M1; its [targeted final disposition](../research_notes/2026-10-08_semantic_abstention_writing_review.md#targeted-resolution--8-october-2026)
is ACCEPT C0/I0/M0. Main recorded these actual review states and integrated
entrypoint links; this local acceptance does not replace human academic review.

Affected rubric: Experimental Results and Discussion, controlled technical depth,
writing, reproducibility and defensible viva; no grade or novelty claim.
Assumptions: accepted retained provenance, references and grouping remain
authoritative within their limits. Files changed: this draft and its claim JSON
only. Self-review checked source transcription, exact denominators, all four
intervals, weighted mismatch, selection swaps, sparse dependence, cost scope and
independent-validation boundary. Report guidance shaped concise source-backed
prose; the assigned Markdown/JSON destination superseded app-generation workflow.
Initial scoped documentary verification exited 0: JSON parsing, 14 unique claims, ten
local links, saved-summary transcription, four interval signs and explicit
whitespace checks; scoped `git diff --check` also exited 0. These were writing
checks, not numerical-review replay or a new scientific calculation.
Revision checks passed: JSON, 15 unique claims, twelve local links, two named
primary links, producer/control wording and whitespace. All three result tables
and all original numerical claim fields remained unchanged against the in-memory
pre-edit snapshot. Final Literature disposition is not inferred from these checks.
The revision used only the existing protocol and named MCM primary passages;
no wider literature search or scientific replay occurred. No science, large-output
replay, app/code/default change, Git mutation, provider or cleanup operation
occurred. Main completed integration and checked the compact Coordinator record
closure. Next handoff: human manuscript adaptation/review through Main.
No new scientific operation follows automatically from this documentary completion.
