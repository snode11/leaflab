# Controlled target substitutions in fixed-grid crop distillation

This package contains comparison definitions, reported estimates and anonymous correctness data for the official test sets. It contains no images, logits, probability matrices or model weights.

## Reproduce the tables

Use Python 3.11 or later from this directory. Only the standard library is required.

~~~sh
python3 generate_tables.py --check
python3 generate_tables.py
python3 generate_tables.py --check
~~~

The first command privately regenerates the files in `tables/` and compares their bytes. The second writes the TeX tables and numerical commands from `inputs/`. The last checks them again. Source comments refer to the local JSON extracts. Machine-specific paths are omitted. The commands neither fit models nor run bootstrap tests. Estimates and decisions come from archived reports. Table S1 also contains descriptive summaries, including the Aircraft swap minus G mean over matched seeds. No separate test was specified for that mean.

## What was visible at each freeze

| Study | Information available and fixed choices |
| --- | --- |
| Stage 1 | Development results were visible. Before official test predictions, the analysis specified runs, contrasts, direction, confidence levels, minimum effects where applicable, and bootstrap rules. Validation selected the checkpoints and BN states. The earlier prespecified comparisons are included. |
| Stage 2 | Stage 1 results were visible. Before new test predictions, the study fixed available checkpoints, reference states, the comparison list, paired seed intersections and a joint BH family of 95 primary tests. Four CUB runs were missing from the initial report. The complete report includes their eligible validation recoveries under the same comparisons and correction family. |
| Class-prior study | The initial Stage 2 results, including ClassMean, were visible. Before inspecting the new predictions, the study fixed Perm and Flat targets, inherited weights, seeds, validation anchor rule, six primary contrasts, separate BH correction, equivalence bounds and descriptive comparisons. The CUB swap and OOF recoveries followed this study. |
| Cars sensitivity | Full-split results were visible. This sensitivity analysis uses existing predictions. S flags suspected same-label matches and A all cross-split dHash matches. Each filtered cohort has its own 28-comparison BH correction. Formal claims use the full split and Stage 2 family. Perm and Flat are outside this audit. |

Stage 2 reuses Stage 1 predictions on CUB and Aircraft for G, RegKL, VFixed, Donor and the two replay references. In the class-prior study, G and RegKL come from Stage 1 on CUB and Aircraft and from Stage 2 on Cars. ClassMean and G+LS come from Stage 2 on all three datasets. One ClassMean anchor per dataset at seed 101 matched the selected epoch and every validation MR bit for bit. The anchor predictions are diagnostic only. Primary contrasts use the original ClassMean predictions. `protocol.json` lists the reference runs and selection rules.

## CUB validation underflow

| Study | Affected runs |
| --- | --- |
| ClassMean controls, four runs | ClassMeanPerm and ClassMeanFlat, each at seeds 101 and 307. These are transformed targets, separate from the ClassMean anchors. |
| W2 and OOF, four runs | W2 swapped RegKL, VFixed and Donor at seed 101, and OOF VFixed at seed 307. |

The eligibility check reproduced zero true-class probability in single precision with finite logits and parameters. Only the NLL numerical path changed. For zero rows, the two log-softmax values are combined in double precision with log-add-exp and the log of two subtracted. Positive rows retain their calculation. Training targets, seeds, predicted classes and the selection rule remain unchanged. Selection uses maximum recalibrated validation MR with the earliest tied epoch. Test results have no role in epoch selection.

## Data layout

- `models.csv` gives each model state a unique ID and test macro recall (MR) in percent. `run_name` and `view` identify the source row. `selected_view=0` indicates the additional BN state at the same epoch. Reused rows appear once. The prior report stores MR as a fraction, converted to percent here.
- `images.csv` gives zero-based anonymous image IDs within each dataset, class indices and Cars exclusion flags. `correctness.csv` stores one bit string per model. The character at zero-based position *i* is 1 if the archived fused prediction's argmax equals the label for image *i* of that dataset, 0 otherwise. All states share image order within a dataset. For MR, take each class's mean bit, average those class means equally, then multiply by 100. Use every image for the official score. For a filtered Cars cohort omit the corresponding flagged IDs before taking class means. `cars_filtered.csv` gives the archived per-seed filtered scores.
- `comparisons.json` identifies each contrast and its family. `paired.csv` gives archived per-seed MR differences in percentage points, in the frozen orientation. Match by comparison ID and seed. Stage 1 uses A minus B. Other comparisons use left minus right, with any indicated subtraction. Interactions use Aircraft minus CUB. The paper sometimes reverses a contrast for readability. The report extracts retain intervals and decisions.
- `protocol.json` provides the rules, random seeds, reuse mappings and validation cases. `inputs/` includes summary data, teacher diagnostics, training settings and the archived sensitivity records. The generator uses the count of local views and the normalized half-size grid to enumerate ordered overlapping pairs. Integer rounding at image boundaries can add pixel overlap.

| ID prefix | Scope and interpretation |
| --- | --- |
| I | Stage 1 prespecified interval rules, with direction and minimum effect as recorded. No joint BH adjustment. |
| B | Stage 2. Only `stage2_core` enters the 95-test BH family. Exploratory rows have unadjusted tests. |
| P | The separate six-test `prior_bh` family. When BH does not reject, equivalence requires the 90% interval strictly inside the specified bounds. |
| D | Descriptive class-prior comparisons, including anchor checks. The frozen report stores means, intervals and win counts only. Individual scores are in `models.csv`. No additional tests or per-seed differences are inferred. |
| S, A | Cars sensitivity rows. Only primary rows enter the corresponding filtered family. The full-split reference q values in the audit are those archived with that audit. Use `inputs/stage2_report.json` for the complete official analysis. |
