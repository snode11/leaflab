# A-041 — controlled local execution

24 September 2026 UTC / 25 September locally · Main Supervisor
Status: execution and preservation complete; independently audited valid no-go.

## Authority and fixed scope

The Initiator's “do next” directly follows the completed implementation handoff
whose next step was the controlled training and accuracy experiment. This
authorizes the existing reviewed finite P/A/M experiment locally. No new method,
cohort, recipe, rental, paid service or external upload is included.

Controlling design and implementation remain
`docs/superpowers/specs/2026-09-24-substantive-leaf-refinement-design.md` and
`docs/superpowers/plans/2026-09-24-substantive-leaf-refinement.md`.
The single implementation review accepted local code readiness with no outstanding
findings. No source edits or repeated implementation review are planned.

Main is accountable for execution, preservation and reporting; Member C receives
the resulting artifacts for a bounded source-decision/result audit. Coordinator
records the continuation under A-041. Standard/default, no Fast.

## Local resources and original clock

- Output root: `outputs/leaf_refinement/study_20260924/`.
- Device: laptop CPU, FP32, two threads; existing Python 3.11 environment.
- One source-only cache, approximately 341 MiB raw tokens, not copied per fold.
- Last free disk: 136,224,784 KiB; retain at least 15 GiB after incoming cache.
- Original local-campaign start: Unix 1790265542.308241. Two-hour absolute window,
  ending Unix 1790272742.308241; final 300 seconds reserved for preservation.
  This new local task clock neither resets nor extends any earlier rental clock.
- Hard per-job ceilings: 300 seconds per source/final fit, 30 for source decision,
  240 per 940-image comparison stream; source-cache ceiling 180 seconds.
  These are bounded operational ceilings, not claimed measured fit runtimes.
  Prior CPU measurements support local feature/inference practicality; timeout
  preserves outputs and requires diagnosis, not a blind relaunch or extension.
- No GPU/provider/SSH/balance query, rental restart, purchase or API call.
  Incremental billed compute/storage/transfer for this local task is USD0.

The runner's legacy `observed_spend` field contains a **conservative accounting
bound, not a current invoice**: prior USD30 bound plus the complete prior USD4
rental allowance = USD34. USD20 prior obligation remains separately retained
(conservatively double-counting overlap), USD10 additional unresolved-cost buffer,
USD120 reserve and USD300 cumulative ceiling remain. These do not claim present
account credit or reconcile ongoing provider storage. No new financial commitment
is made and no historic spending is reset. All new-task rate/transfer fields are
zero because this is entirely local; household electricity is not measured.

## Execution checklist

- [x] Read current authority, accepted code/interfaces and retained CPU evidence.
- [x] Check free disk, duplicate processes and canonical prepared inputs.
- [x] Pin exact configuration/producer/input identities and run inert preflight.
- [x] Execute the already-reviewed runner once, retaining its original watchdog.
- [x] Preserve nine source fits and exact decision; run only its approved branch.
- [x] Verify completion/export, selected-only archive and expected members once.
- [x] Audit result identities/metrics without test tuning; Main accepted C's audit.
- [x] Not promoted: retain the old model and preserve the negative result.
      Final trained deployment preparation is not applicable to this outcome.

Fixed source population: 580 training images, original three group folds; no
138 validation or 940 comparison outcomes choose training settings. Source gate
branches are 9/12/15 head fits and 0/2,820/5,640 comparison predictions. All final
states are sealed before comparison inference. No-go is a valid result, not a
reason to loosen thresholds. The default old demo remains unchanged.

## Evidence, limitations and handoff

### Observed result

The real runner exited0. All nine source fits completed50epochs (450total), and
the valid decision was `no_go`; no final fits, comparison predictions or new
deployment were performed. Completion artifact mtime:2026-09-24 16:02:40.295851UTC,
about89seconds after the observed launch. This is not a benchmark-grade timing.
Source cache:580entries. Runner ownership lock released and no run process active.

All accuracy figures below are **out-of-fold source predictions on the same580
images**, not resubstitution training accuracy or new external-test performance.

| Condition | Correct /580 | Accuracy | Group/cell-balanced E | Mean fold macro-F1 |
|---|---:|---:|---:|---:|
| Existing selected method (I) |535|92.24%|85.86%|89.74%|
| Plain DINO control (P) |493|85.00%|84.78%|82.17%|
| Equal-capacity control (A) |508|87.59%|79.55%|83.89%|
| Regional-variation candidate (M) |524|90.34%|84.96%|88.10%|

E first averages correctness within each group, then equally over groups in each
of the six source/disease cells, then equally across cells. It is not ordinary
image accuracy. Macro-F1 is the mean of the original three folds, not seed mean.

M gained31correct predictions versus P (+5.34accuracy points), but its E gain was
only0.18points, below the required2points. Versus I it rescued27images and harmed38,
giving11fewer correct predictions, E−0.90points and macro-F1−1.63points. Its PlantSeg
leaf-mold group accuracy fell from86.17% to76.95% (−9.22points), exceeding the
pre-set maximum2-point cell loss. A positive result against a weaker control does
not justify replacing the stronger existing model. No thresholds were changed.

### Preservation

Selected archive `outputs/leaf_refinement/study_20260924/refinement_results.tar.gz`:
**948,761bytes**,50regular members, SHA256
`cb2f6eb77a243ace0477ba09f78f150f437abe93beee99135435ec489a300a1c`.
Main verified expected names and member hashes against completion/job inventories
without extraction, then retained its adjacent receipt and
`backup_verification.json`. All9head checkpoints/9held-prediction files, source
decision, negative controls, analysis and producer/provenance records are kept.
`operator/` additionally retains the otherwise-unarchived small runner/init source,
environment and exit record; run config/budget remain beside the archive.
`result_summary.json` is a derived numeric convenience record, not new evidence.
No duplicate encoder or dataset was copied; the one regenerable source cache is
retained in place, not included in the result archive. Existing models untouched.

Member C's [result audit](2026-09-24_substantive_refinement_result_audit.md)
is complete and accepted by Main. Independent reconstruction of the original
580 identities, fold/group pairing, deterministic schedules, exact metric/gate
arithmetic and branch/receipt inventory found no material discrepancy. C did not
replay training or repeat Main's archive hashing. This accepts a valid negative
result, not improved accuracy, deployment promotion or another experiment.

Real metadata preflight exited 0: `status=metadata_valid`, `synthetic=false`,
`scientific_execution=false`. Run configuration SHA256:
`9f485fa04ec8897d7243a525ec218488c45fd3620b6a66f90dee4c0e98181002`.
Exact subsequent launch at approximately 2026-09-24 16:01:11 UTC:

```bash
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 project.py run-refinement --config /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/leaf_refinement/study_20260924/run.json --config-sha256 9f485fa04ec8897d7243a525ec218488c45fd3620b6a66f90dee4c0e98181002
```

Tool session 96797; observed root PID 30709, supervisor 30821, worker 30822.
These are launch observations, not a substitute for checking actual later process
state. No duplicate worker was present. The configured immutable parent watchdog
owns timeout handling; no live code/config change or additional launch is allowed.

Prepared source/incumbent metadata and initialized CPU receipt were already
authenticated in the local-readiness milestone. They are not new scientific
results. Asset/image verification occurs at actual consumption through accepted
loaders; do not repeatedly rehash archives or base weights for monitoring.

Rubric: controlled implementation, evaluation and reproducibility. Source labels,
groups/organ decisions and licenses remain inherited assumptions. Reused source
folds/comparison datasets are exploratory, not fresh independent confirmation.
No promised improvement, causal disease localization or field-diagnostic claim.
Files authored by Main here: this execution record and explicit local run inputs;
scientific outputs are produced only by the reviewed code. No original data,
checkpoints, code or results are overwritten. Main integrated C's bounded result
audit and routes final record closure through the Coordinator. No further run,
GPU rental or model replacement follows automatically from this negative result.
