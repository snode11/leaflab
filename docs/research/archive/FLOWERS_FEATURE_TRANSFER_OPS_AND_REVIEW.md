# Flowers Feature Transfer — Preparation, Ops, Execution, and Review Archive

Unpinned intermediate preparation, compute, host-check, readiness, asset, execution, and review notes from the Flowers feature-transfer study (`docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md` remains pinned at `docs/research/`).

Merged from **7** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/research/FLOWERS_FEATURE_REPAIR_REVIEW_20261027.md`](#docsresearchflowers_feature_repair_review_20261027md)
- [`docs/research/FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md`](#docsresearchflowers_feature_transfer_assets_20261027md)
- [`docs/research/FLOWERS_FEATURE_TRANSFER_COMPUTE_20261027.md`](#docsresearchflowers_feature_transfer_compute_20261027md)
- [`docs/research/FLOWERS_FEATURE_TRANSFER_READINESS_20261027.md`](#docsresearchflowers_feature_transfer_readiness_20261027md)
- [`docs/research/FLOWERS_FEATURE_TRANSFER_HOST_57958775_20261027.md`](#docsresearchflowers_feature_transfer_host_57958775_20261027md)
- [`docs/research/FLOWERS_FEATURE_TRANSFER_REVIEW_20261027.md`](#docsresearchflowers_feature_transfer_review_20261027md)
- [`docs/research/FLOWERS_FEATURE_TRANSFER_EXECUTION_20261027.md`](#docsresearchflowers_feature_transfer_execution_20261027md)

---
## docs/research/FLOWERS_FEATURE_REPAIR_REVIEW_20261027.md

# Flowers feature-transfer proposal — assessment, not execution

27 October 2026. The user supplied the Flowers Repair ZIP and plan as ideas.
This assessment does not start training, inference, rental or asset transfers.

## Recommendation and important distinction

This is a plausible next **recognition experiment**, separate from the finished
saved-results demo and the negative adaptive study. Keep the existing C results
and all old criteria unchanged. Test a new learning signal rather than trying
to make the old interaction statistic cross its threshold.

The candidate is **B + feature loss**, not C + feature loss: it removes R.
F−B isolates the added feature objective; F−C tests whether the whole recipe
beats the stronger current recipe. The shuffled-feature control tests
image-specific matching within class, not exclusively detail geometry.

## Checks performed

Read the supplied overview, pasted request, complete primary protocol and JSON
specification without extracting or executing the archive. Compared them with
the retained methods and native model/target source, read as text only.

- The native model exposes 576-D encoder output before its 128-D branches,
  trains encoder blocks 8 onward and freezes BN running statistics. The proposal
  is consistent with this original 20-epoch model, not the later fully trainable
  60-epoch bridge recipe.
- Target source writes per-photo `(10,768)` float32 features and `(10,102)`
  float64 logits. The aggregate cache contains logits, not those features;
  a future implementation must read the authenticated per-photo shards.
- The 576×768 projector adds 442,368 training parameters. Removing it can keep
  the deployed architecture unchanged; output parity still needs native tests.
- The original archive is still present at the canonical project's
  `outputs/preservation/flowers102_view_transfer_56207047_20261016`.
  The archive is 270,383,271 bytes. All **1,022 NPZ inventory entries** are
  present with matching file sizes (49,354,752 bytes combined), including
  per-photo shards, aggregate and global targets. Native source is present too.
  This is a metadata-presence check, **not renewed SHA authentication, array
  deserialization, a teacher pass or proof of runtime compatibility**. Nothing
  was copied or downloaded.

Feature hints and learned mappings have precedent in
[FitNets](https://arxiv.org/abs/1412.6550); the
[projector study](https://proceedings.neurips.cc/paper_files/paper/2022/hash/4ec0b6648bdf487a2f1c815924339022-Abstract-Conference.html)
supports testing a projection between the feature and classification objectives.
These motivate the experiment, not a promised Flowers gain or originality claim.

## Before any execution

Authenticate source, initializer, images, IDs, geometry and features; isolate
projector RNG; verify teacher detach, encoder gradients, distance sign/reduction,
λ=0 equivalence, optimizer defaults and export parity. Do not silently extract
new targets or mix flipped inputs with the documented unflipped cache.

The proposal is four conditions B/C/F/F-shuffle × three seeds, 20 epochs and
1,700 updates each. Its +0.5 pp promotion rule is a proposed development target,
not a forecast. Report every seed and harm; no automatic coefficient sweep or
fallback. Any later official-test use is an exposed-benchmark follow-up, not
untouched confirmation.

Three GPU-hours plus conditional setup is the expert's **planning cap**, not a
measured runtime or spending approval. No current GPU availability or price was
checked. No hardware was rented or started.

The adaptive appendix remains a separate successor. Useful marginal actions can
coexist with zero mixed interaction in an additive-update example; that does
not prove the complete historical Adam failure mechanism. Future selection
needs benefit outside its selector panel against a strong fixed recipe.
[Validation-guided weighting](https://proceedings.mlr.press/v80/ren18a.html) is
relevant prior art, not a method already validated in this project.

**Status:** recommended for a bounded future experiment, not implemented or
native-validated. New training is needed to test a better model; none is needed
to use the completed demo. Existing no-new-training authority remains intact.

## docs/research/FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md

# Flowers feature-transfer assets and paired analysis

27 October 2026 · Member C · preparation only. This note covers Task 2 of the
approved feature-transfer plan. No model, image or scientific array is executed
or deserialized on Mac. No copies, extraction, acquisition or training are
authorized by these helpers. Presence/hash checks are not native numerical checks.

## Integration interfaces — published before implementation

Member A can use the following small, portable interfaces. Paths are supplied by
the caller; Mac absolute paths are not baked into the experiment modules.

```python
# experiments.flowers_feature_transfer.assets — Python standard library only
AssetPin(path: str, bytes: int, sha256: str)  # immutable relative-path identity
read_inventory(inventory_path: Path, *, expected_sha256: str) -> tuple[AssetPin, ...]
authenticate_assets(root: Path, pins: Sequence[AssetPin]) -> AssetReceipt
read_json_asset(root: Path, pin: AssetPin) -> dict
validate_target_metadata(manifest: dict, journal: dict,
                         view_receipt: dict, global_receipt: dict) -> TargetMetadata

# experiments.flowers_feature_transfer.analysis — no model/provider imports
PredictionRow(condition: str, seed: int, endpoint: str, image_id: int,
              label: int, probabilities: tuple[float, ...])
analyze_predictions(rows: Sequence[PredictionRow], *,
                    validation_labels: Mapping[int, int],
                    duplicate_groups: Mapping[int, str] | None = None,
                    native_export_parity: bool = False) -> dict
promotion_decision(seed_deltas: Sequence[float], interval: Sequence[float], *,
                   native_export_parity: bool) -> dict
```

Errors are `AssetError(ValueError)` or `AnalysisError(ValueError)`. Asset pins,
receipts and target metadata are immutable; successful byte admission explicitly
retains `native_verified=False`. `TargetMetadata` exposes `train_ids`,
`validation_ids`, `validation_labels`, and `shard_hashes`; no tensor is returned.
`validation_labels` is an immutable tuple of `(image_id, label)` pairs; use
`dict(metadata.validation_labels)` for the analysis call. `shard_hashes` is an
immutable tuple of `(relative_filename, sha256)` pairs, relative to
`run/view-targets/`. It is **not** an `AssetPin` list: the journal does not state
byte sizes. Match every `run/view-targets/<filename>` and SHA to the authenticated
custody inventory, then pass those inventory `AssetPin`s to `authenticate_assets`.
Never infer shard sizes or use a nonexistent `shard_pins` property. Array contents/shapes,
feature/logit consistency and actual teacher detach remain native pending.

Analysis accepts **all four conditions** `B`, `C`, `F`, `F_shuffle`, seeds
`17,29,43`, and endpoints `selected,last`, on the exact same 1,020 validation IDs
and truth labels. Probabilities have the fixed ordered 102-class vocabulary;
the smallest class ID wins exact argmax ties. Missing/duplicate rows, wrong
labels, nonfinite/malformed probabilities or incomplete endpoint/seed pairing
refuse. NLL is the mean `-ln(max(p_true, 1e-12))`, in nats. The floor is for
reporting NLL only: probabilities and argmax predictions remain unchanged. The
authenticated original `flowers102/run.py` correctness metrics do not expose
NLL; this is an explicit new reporting convention, not a copied old NLL result.

Return schema: `flowers_feature_transfer_analysis_v1`, complete per-condition /
seed / endpoint `metrics` (macro recall, accuracy, NLL and per-class support /
correct / recall), six endpoint/contrast `comparisons` (`F-C`, `F-B`,
`F-F_shuffle`, including three seed differences and corrections/regressions),
`primary_promotion` for **selected F-C only**, and explicit `grouping` /
`bootstrap` / interpretation limitations. Last outcomes are always reported,
never substituted for selected outcomes after observing results. No actual cost
is inferred from predictions; the runner supplies measured training/deployment
cost records separately.

Bootstrap: 20,000 fixed draws, NumPy `default_rng(20261027)` / PCG64, within-class paired
photograph/adjudicated-group resampling. Each sampled unit carries its full
three-fitted-seed vector and all conditions/endpoints together. Draw order is
class-major multinomial group-count vectors: labels 0–101, groups ordered by
their minimum image ID. Every selected group retains all its photographs;
replicate recall uses the sampled photograph count, including unequal group
sizes. Use two-sided 95% **basic** intervals with linear quantiles, reusing the
interval convention in `FLOWERS102_FINAL_EVALUATION_PROTOCOL.md`, not its old
random draw sequence. The single selected F-C primary comparison needs no new
contrast family. F-B, F-F_shuffle and last-endpoint contrasts are prespecified
descriptive comparisons. Duplicate groups may not cross true-label strata.
Unspecified grouping is photograph-level with unknown biological dependence
disclosed, not a claim of independent plants. The report records NumPy version,
draw order and exact prediction/truth/grouping content hashes.

Promotion requires mean selected F-C >= 0.5 pp, all three seed differences >= 0,
95% paired interval lower bound > 0, and `native_export_parity=True`. The parity
argument must come from Member A's authenticated native checks; a synthetic True
tests a gate, not native parity or an improved model. Preparation defaults False.

## Canonical custody and scoped findings

Canonical retained root:
`/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_view_transfer_56207047_20261016/retained`.

Existing input-package root:
`/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/flowers102/view_transfer_20261016/package-v1`.

The instructed canonical inventories are the authority for this scoped byte
admission. Their current hashes are frozen here; this is not a new independent
verification of the entire historical transfer/archive. `CUSTODY_INVENTORY.json`
has 1,158 entries and SHA-256
`3b9aef26c97ea67d41240d4688aac6ff26c5f44761a9b11a3d03168bc22f2bea`.
The retained `package-inventory.json` has 2,171 entries and SHA-256
`7945aa584feaf983cba5a07600a844fdc7bf7811eb6aefa068b2099b79174bb3`;
it describes the existing input-package root, not a requested new copy.

Scoped descriptor-bound size/SHA verification completed once, exit 0:

| Scope | Files | Bytes | Canonical pin-list SHA-256 |
| --- | ---: | ---: | --- |
| Retained experiment source, aligned view cache, global target cache, input manifest, package inventory | 1,065 | 56,245,409 | `31525e8baaa4c4bff3cbae3ad1c78dab1b88715319a384a9b871928bbd38e664` |
| Existing 2,040 train/validation photographs, initializer, manifest and four teacher provenance/head records | 2,046 | 99,577,898 | `db7aa24df437ea79e44a6a6003597e3c24bfd570de26f2ef60b8fad7b7771da6` |

Total: 3,111 required scoped files / 155,823,307 bytes; all selected size/hash
checks matched, with no missing selected required asset. No scientific array,
checkpoint or image was decoded; no asset copy, archive extraction or acquisition
was made. Old fitted checkpoints, unrelated historical authority/results and the
unused teacher-encoder weight file were not replayed. The new comparison still
requires all twelve fresh fits; these caches do not authorize reusing old B/C
outcomes as experimental controls.

Key pins (retained-relative except where marked input-package):

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `run/input-manifest.json` (also input-package `data/train-val.json`) | 1,060,652 | `ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de` |
| Input-package `assets/mobilenet_v3_small-047dcff4.pth` | 10,306,551 | `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f` |
| `run/view-targets/journal.json` | 2,411,481 | `e38e66174a85a07243c4dd8cdb16625ab44672e4df34a04ccd4274221fb77c44` |
| `run/view-targets/receipt.json` | 576 | `67b2df4d6db5b55cf2900199b1687f5973051413f59a4f4f48ba16e65bdad6e2` |
| `run/view-targets/permutations.json` | 2,806,290 | `7f6cc0104fb35d73e6fac6124385ab993616e40cc878be762d8f14d4b917a10b` |
| `run/view-targets/view-targets.npz` | 8,331,876 | `64c6b66bc674426064061a418145e45f05f7a78494d9e1484d86b63f51b981e9` |
| `run/teacher-targets/receipt.json` | 10,623 | `be70e441f3fa24eafc8b0ed169ad7280c2f862e8f54947a2ec3c53090d1e4e2c` |
| `run/teacher-targets/train-targets.npz` | 840,996 | `b95bc2be984885361bcb512bf65e57bda285ec5890d8668e726796b45f6b5eb0` |
| Input-package `teacher/selected-head.npz` | 627,768 | `c979e1ee70ff87a0a2670ce05d5e1a19e41758c3a144adc84818f3fe4e4411ec` |

All 1,020 journal shard filename/hash pairs match the custody inventory. There
are **1,020 per-photo shards**, each 39,394 bytes, covering ten train views each
and zero validation/test views. `(10, 768)` means ten feature vectors of dimension
768, not 10,768 shard files. Authenticated source declares per-photo features
`(10,768)` float32 and logits `(10,102)` float64. The aggregate is logits only
`(1020,10,102)`, not a feature table. Native inspection must still confirm these
array claims. Global target receipt IDs are exactly the 1,020 train IDs with zero
validation/test targets.

All 2,040 manifest image path/size/hash records also match the input inventory.
Authenticated metadata has 1,020 train and 1,020 validation IDs, ten per class
in each split. No repeated validation `sha256`/`rgb_sha256` or cross-split
exact-equality groups were found in those metadata fields. That does not rule
out near duplicates or shared plants. No independent new adjudicated grouping
map was supplied; pass any approved grouping explicitly, otherwise report the
photograph-unit/unknown-biological-dependence limitation. Do not auto-exclude.

Source anchors are the retained `source/experiments/flowers102_view_transfer/`
`run.py` SHA `49328acfc204d1b8458589f43c95c279293806aa5412f347b73deadb76a28f31`
and `core.py` SHA `0d1905793f0524c9fc44f55e5a9ca7f7da2d9d9fb6aad1540a97bbf7da6674fe`,
plus `source/experiments/flowers102/model.py` SHA
`d588159d1336d098ec6e0c39fc58575937cb7c5a82a7e9b6e010ca22607dcad1`.
These support the original twenty-epoch matched recipe, not the later sixty-epoch
bridge. The head/encoder identity and cache recipe are pinned; no teacher forward
or native reproducibility is claimed by matching those bytes.

## Native gates still pending

- Main's resource/training authorization, current cost/time ceilings and an
  approved Linux/CUDA runtime remain required. Historic authority is not reused.
- Confirm actual NPZ IDs, shapes, dtypes, finite values and feature/head/logit
  consistency, including aligned versus global target semantics and declared
  float64 reconstruction tolerance. Byte equality is not numerical validation.
- Check authorized image decoding, EXIF/original dimensions, fixed ten-view
  student/teacher geometry, target detach, normalization epsilon `1e-6`, exact
  loss reduction/sign, lambda-zero B equivalence and source global/view recipe.
- Member A owns matched initial weights, isolated projector RNG, train ordering,
  optimizer groups, encoder-tail/BN freeze, the twenty diagnostic batches and
  frozen shuffle mapping. All twelve fresh twenty-epoch fits and earliest-best
  selected plus epoch-twenty last predictions must be retained, with failures
  and measured costs. No partial matrix is eligible for this analysis.
- Authenticate native projector-removal/export parity for every selected/last
  fit. A generated parity flag cannot satisfy it. Freeze any adjudicated
  photograph grouping before interpreting intervals; retain exposed-validation,
  fixed-three-seed and biological-dependence limitations.

## Verification, limits and handoff

Status: the two helpers and generated tests are complete for combined review.
Initial focused RED was **35 failures**, attributable to absent production APIs,
not collection errors. Asset hardening then recorded **3 failures / 23 passes**
(dot path, deep tuple freezing, bool geometry) before the corresponding GREEN.
Original pre-review combined focused command, from the publisher checkout:

```sh
PYTHONPATH=.:src PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -B \
  -m pytest tests/flowers_feature_transfer/test_assets.py \
  tests/flowers_feature_transfer/test_analysis.py -q -p no:cacheprovider --tb=short
```

Historical pre-review observation: **41 passed in 13.95s** (26 asset, 15 analysis). Generated cases cover
descriptor mutation/symlinks, strict metadata and train-only targets, complete
paired records, both endpoints, ties/zero-probability NLL, seed anticorrelation,
whole/unequal-size groups, deterministic row-order-independent output and all
promotion gates. They are contract tests, not empirical model results.

Python **3.11.15**, NumPy **1.26.4**. Python 3.11 AST plus in-memory compile and
whitespace checks passed for all four Python files. Fresh import trapping passed
for model/image/network modules, including torch, torchvision, timm, transformers,
OpenCLIP, PIL, cv2, provider HTTP libraries and socket. Ruff is unavailable; no
dependency was installed. Only this note and the four scoped Python files were
authored by Member C; no Member A, app, Git/index or unrelated file was edited.
The existing 8 MiB storage-admission gate covered these small preparation writes;
no asset duplication was needed.

No empirical feature-transfer result or launch-readiness claim is made. Inference
is conditional on three fitted seeds and already exposed validation; it is not
independent final-test confirmation or proof that the true effect exceeds 0.5 pp.

Rubric impact: prospective technical depth, implementation, evaluation integrity
and reproducibility only; no result/grade/status change. Self-review: strict
source/ID pairing and immutable identities retained; no silent row/seed omission;
harms and last endpoints exposed; inventory/metadata/numerical evidence separated;
native parity remains unverified. Independent combined review is pending.

Files changed:

- `experiments/flowers_feature_transfer/assets.py`
- `experiments/flowers_feature_transfer/analysis.py`
- `tests/flowers_feature_transfer/test_assets.py`
- `tests/flowers_feature_transfer/test_analysis.py`
- `docs/research/FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md`

Provenance: the approved 27 October feature-transfer spec/plan, canonical retained
inventories/source records above, and generated local test observations. Next:
Main Supervisor and Member A integrate the stated helper interfaces (notably
`shard_hashes` plus inventory sizes and `dict(validation_labels)`), then Main
routes the single combined CV review. No direct Initiator contact, native launch,
spend, result approval or submission is implied.

## I1 correction — exact count ties, same preparation milestone

Source: the combined CV review
`docs/research/FLOWERS_FEATURE_TRANSFER_REVIEW_20261027.md`, Important I1.
The public generated reproduction was confirmed before editing production:
with three correct predictions in one class versus one plus two in separate
classes, subtracting separately rounded macro recalls produced
`-4.336808689942018e-17` pp instead of an exact tied seed. That wrongly failed
the strict nonnegative-seed criterion.

Bounded correction:

- `_labels` still requires exactly 102 classes × 10 validation photographs.
  Therefore each condition/seed/endpoint macro-recall point uses the integer
  total correct count divided once by 1,020, identically to accuracy.
- Each paired seed delta is now `100 * (correct_F - correct_reference) / 1020`:
  integer subtraction precedes float conversion. Equal counts give exact zero
  irrespective of their distribution across classes; a one-photo regression
  gives `-100/1020` pp and remains negative.
- The same count-derived seed deltas determine the equal-seed mean used by the
  comparison, basic-bootstrap centering and primary promotion. No epsilon,
  rounding clamp, relaxed threshold, grouping/draw change, probability change or
  endpoint substitution was introduced. NLL and public signatures are unchanged.

New public-API cases generate all 24,480 rows (four arms × three seeds × both
endpoints × 1,020 photographs). Seeds 17/29 give F ten correct versus C zero;
seed 43 gives F three versus C three (tie) or four (one-photo regression).
The fixture is exercised with photograph units and whole-class groups. Both
endpoints, all point/count reconciliations, unchanged strict promotion gates,
and complete report equality after reversing rows and label-map order are
asserted. The synthetic parity flag only exercises gate logic, not native parity.

Exact RED command, followed by GREEN after the count-first patch:

```sh
PYTHONPATH=.:src PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -B \
  -m pytest tests/flowers_feature_transfer/test_analysis.py \
  -q -p no:cacheprovider --tb=short -k redistributed_seed_successes
```

- RED: **2 failed / 2 passed / 15 deselected in 5.82s**, exit 1. Both tied-seed
  cases failed on the exact negative residual above; real one-photo regression
  controls passed. These were assertion failures, not setup/collection failures.
- GREEN: **4 passed / 15 deselected in 7.02s**, exit 0.
- Fresh affected command (the two-file command above): **45 passed in 20.94s**,
  exit 0 (26 generated asset checks + 19 analysis cases). Existing unequal-group,
  full-seed-vector, incomplete-matrix and selected/last checks remain intact.
- Python 3.11 AST/in-memory compile, scoped whitespace/conflict-marker checks
  and fresh heavy/model/image/network import trapping passed after correction.
  Ruff remains unavailable; nothing was installed.

Only three files changed for this correction: `analysis.py`,
`tests/flowers_feature_transfer/test_analysis.py` and this existing report.
`assets.py`, Member A files and the CV review were not edited. No custody or
real-asset verification was replayed; generated asset tests do not inspect those
assets. No Git/index, native/model/provider operation or scientific result was
performed. The earlier 41-test observation and Main's 61-test review snapshot
are historical, not substituted for this fresh affected evidence or a new full
milestone verification.

Rubric effect: evaluation/decision integrity and reproducibility within the same
prospective technical/implementation milestone; no empirical gain or grade/status
change. Self-review: the exact population-balance proof is explicit, ties and
genuine regressions are distinguished without tolerance, one point drives
centering and gate reporting, and all existing group/endpoint controls remain.
Native verification, exposed-validation and unknown-biological-grouping limits
are unchanged. Frozen for Main Supervisor's final combined verification and
same-review I1 closure; M1 and the native-launch gates remain outside this slice.

## docs/research/FLOWERS_FEATURE_TRANSFER_COMPUTE_20261027.md

# Flowers feature transfer — GPU and cost before training

27 October 2026 · Main · preparation only. Public prices inspected in the browser
at **08:18:59 UTC**. No rental, reservation, transfer, native run or paid action.
The price-research workspace was finished; the existing demo workspace was not
changed. Quotes are public advertised rates, not a reserved offer or availability
guarantee.

## Recommended machine

**One NVIDIA RTX 4090 (24 GB), at least 32 GB host RAM, 6–8 available CPU threads,
and 50 GB SSD/container disk.** Prefer non-interruptible/on-demand, a compatible
CUDA/PyTorch image and adequate CPU allocation over the cheapest advertised GPU.
64 GB RAM is fine if bundled at the same price; **128 GB RAM is unnecessary for
this design**. No multi-GPU, A100 or H100 is required. 100 GB disk is sufficient
but not needed for this bounded experiment; do not buy more storage for it.

This is an engineering recommendation, not a measured minimum. The retained
original 20-epoch study used one 24 GB RTX 4090 and 50 GB disk. Its twelve fits
took **3,227.403 seconds (53.79 minutes)** combined, with peak allocated training
memory around **602.2 MiB**. Allocation is not total GPU reservation or host RAM.
Its complete native worker, including extraction/timing/audit, took about
57m50s. [Measured methods](FLOWERS102_VIEW_TRANSFER_METHODS.md#7-runtime-and-resource-observations).

The new projection adds 442,368 training-only parameters, not a second large
model. The existing aligned feature cache avoids loading/running DINO during
the new fits. Ten views × batch 12 × 3×224×224 float32 is about 68.9 MiB of
input tensors per batch; source loaders use four workers. Read/decode/prefetch
and host contention may limit a small CNN, so extra GPU memory or arbitrary
RAM increases are not a speed guarantee. Native preflight must measure actual
step time, memory and loader behavior on the chosen host without changing batch,
precision, augmentation or the frozen recipe to chase utilization.

## Duration and budget

- **Fits:** 4 conditions × 3 seeds, 20 epochs / 1,700 updates per fit. This is
  20,400 updates, not the long R/A/N/C adaptive study. Original results remain
  immutable; fresh B/C controls are part of this new matched experiment.
- **Planning estimate:** approximately 1–1.5 hours for the fits, and **2–3 paid
  hours total** with setup, native checks, export and result verification.
  This is an estimate from the prior 4090 run, not a benchmark of new code.
- **Allowance:** up to 3 hours for native checks/training/verification/export
  plus 1 setup/transfer hour: **4 paid hours total** in the proposed plan.
  Concrete gate failures must stop before further fits, and any revised compute
  plan must be reported rather than silently expanding it.

| Published pricing basis | USD per GPU-hour | 2–3 hours compute | 4-hour compute allowance |
| --- | ---: | ---: | ---: |
| Runpod Community, RTX 4090 | $0.34 | $0.68–$1.02 | $1.36 |
| Vast RTX 4090 market median | $0.51 | $1.02–$1.53 | $2.04 |
| Runpod Secure, RTX 4090 | $0.89 | $1.78–$2.67 | $3.56 |

Sources: [Runpod official pricing](https://www.runpod.io/pricing), inspected in
both Community and Secure modes (4090 listing: 24 GB VRAM / 41 GB RAM / 6 vCPUs);
[Vast official live pricing](https://vast.ai/pricing). Vast also displayed a
$0.13/hour starting price, but this is **not** used for budgeting because the
host configuration, reliability and available offer were not selected.

Runpod lists container disk at $0.10/GB/month and running volume disk at the
same rate; idle volume disk is $0.20/GB/month. At 50 GB, four hours prorated over
30 days is about **$0.028** per such disk, before billing-specific details. Avoid
adding both disk types without need. Vast storage/transfer charges are host
specific and must be read from the exact offer. Transfer charges, tax, deposits
or minimum account top-ups are not included in GPU-hour multiplication.

**Practical target: approximately US$1–3 on Community/Vast, with a US$5 planning
envelope for the short run and incidental storage/transfer.** This is a proposed
budget, not user approval to spend or a promised total. Secure fallback costs
more. Recheck the exact all-in offer immediately before any later authorized
start; do not rent a poorer CPU/storage host simply to match the headline rate.

## Before spending and before calling it ready

Source/cache/image/initializer byte authentication and generated tests are now
complete; see the [preparation handoff](FLOWERS_FEATURE_TRANSFER_READINESS_20261027.md).
On a later authorized host, perform CUDA/source/numerical controls before fits;
never mark them passed from local generated fixtures. No fresh teacher extraction
is planned. If a required cached feature is missing, stop and revise the plan,
not silently download a teacher or regenerate it.

Only train/validation inputs are permitted; the official test remains outside
the development package. Keep one useful result copy with exact off-instance
readback. Release idle compute after verified export/copy and notification under
the user's existing stop policy; do not leave a rental running for app work,
paper writing or human review. No current instance has been selected or started.

**Affected rubric:** controlled methodology, technical implementation,
reproducibility, cost-aware experimental design. An estimate or internal AI
review is not evidence of better recognition, novelty or institutional approval.

## docs/research/FLOWERS_FEATURE_TRANSFER_READINESS_20261027.md

# Flowers feature transfer — preparation handoff

27 October 2026 · Main · **preparation complete; native GPU validation and training not started**.

**Later 27 October — supplied host checked read-only:** [instance 57958775](FLOWERS_FEATURE_TRANSFER_HOST_57958775_20261027.md)
has the requested RTX 4090, sufficient container RAM/CPU and 100 GB disk. Its
exact current compute-plus-storage rate is US$0.44363/hour, about US$0.89–1.33
for the estimated 2–3 hours before transfers. The checked default environments
need the isolated pinned Python 3.11/PyTorch setup. No project upload, installation
or training has occurred; the original preparation evidence below is unchanged.

## What this experiment will answer

Can a small Flowers recognizer learn more from the stronger teacher's saved,
view-matched features while keeping its deployed architecture unchanged?
This is a new recognition experiment, not a repair of the old adaptive statistic.
No improvement is assumed, and the current demo and historical results stay intact.

The supplied Flowers Repair primary protocol is implemented as a bounded
comparison of four recipes, with three matched seeds each:

| Recipe | What changes | Why it is included |
| --- | --- | --- |
| B | Existing view-matched logit teaching | Isolates the added feature signal |
| C | B plus the existing relative-view objective | Stronger current fixed control; primary comparator |
| F | B plus view-matched feature transfer | Proposed candidate; replaces C's relative objective |
| F_shuffle | F with same-class, different-photo feature targets | Checks whether matching each photo matters |

All 12 fits use the original 20-epoch, 1,700-update recipe. B/C must be freshly
matched within this experiment; their historical results are references, not
substitutes. The longer R/A/N/C and Bridge studies are not rerun. No coefficient
sweep, replacement seed, official-test development or teacher extraction is planned.

## Existing assets and new files

Reuse the original authenticated source, initializer, 2,040 train/validation
photographs and 1,020 per-photo teacher-feature shards. Scoped byte verification
matched **3,111 files / 155,823,307 bytes**. Required assets remain
in their existing canonical locations; none is duplicated into Git or this
worktree. See the [asset report](FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md) for
exact locations, pins, byte-only verification and numerical checks still pending.

The additive experiment lives in
[`experiments/flowers_feature_transfer/`](../../experiments/flowers_feature_transfer/README.md),
with generated tests under `tests/flowers_feature_transfer/`. It contains the
training-only projection/loss, frozen source binding, finite queue, endpoint
export checks and paired analysis. The [preparation contract](../superpowers/specs/2026-10-27-flowers-feature-transfer.md)
records scientific choices; the [implementation plan](../superpowers/plans/2026-10-27-flowers-feature-transfer.md)
tracks verification. The optional adaptive successor is not included.

## Machine and cost before starting

**One RTX 4090 / 24 GB VRAM, at least 32 GB RAM, 6–8 available CPU threads,
50 GB SSD.** A 64 GB host is fine if bundled; 128 GB RAM and a larger GPU are
unnecessary for this design. CPU allocation and image loading matter more than
buying excess RAM. These are engineering recommendations, not measured minima.

Plan **2–3 paid hours**, with a **4-hour allowance** including setup, native
checks and preservation. The prior original twelve fits took 53.79 minutes;
the new fits are estimated at 1–1.5 hours, not yet benchmarked.

Current advertised RTX 4090 rates inspected on 27 October: Runpod Community
$0.34/hour, Vast market median $0.51/hour, Runpod Secure $0.89/hour. Target
approximately **US$1–3 on Community/Vast**; a proposed **US$5 planning envelope**
allows incidental storage/transfer, not an automatic spending authorization.
Deposits, tax, availability and the exact host quote are separate. See the
[compute note and official sources](FLOWERS_FEATURE_TRANSFER_COMPUTE_20261027.md).

## Completion gates

- Source and generated mechanics: **77 tests passed in 22.62 seconds** in Main's
  fresh post-fix combined run (session 95584, exit 0). Fixtures are generated,
  including mocked training/export orchestration, not real fits. Eleven Python
  files also passed AST/in-memory compilation, whitespace and conflict checks;
  the standalone plan command reports training unauthorized and native unverified.
- The [same combined internal CV review](FLOWERS_FEATURE_TRANSFER_REVIEW_20261027.md#same-review-bounded-closure--27-october-2026)
  accepted preparation with **C0/I0/M0 remaining**. Its original findings remain
  in the history: exact paired-count arithmetic now preserves genuine ties,
  and the worker's single GPU-identity query has a five-second/remaining-time
  bound before source/native loading. Neither correction relaxes the study rule.
  Owner test counts overlap the 77 and are not additional independent tests.
- Byte/metadata asset admission: see the scoped asset report; this never means
  real arrays, images or model weights were deserialized on the Mac.
- Native CUDA/numerical/export gates: **not run**. They require a later authorized
  Linux GPU host and must pass before the twelve fits.
- Actual recognition gain, measured new runtime and deployment parity:
  **not established**. No new model or score is presented as a result.

The primary decision is selected F minus C macro recall: mean gain at least
0.5 percentage points, every seed nonnegative, paired 95% interval lower bound
above zero, and authenticated native export parity. Report selected **and** last
endpoints, all seeds, classes, corrections, regressions, NLL and measured cost.
The interval is conditional on three fitted seeds and exposed validation;
it is not independent test confirmation or proof of a true gain above 0.5 pp.

After a later start instruction, bind the actual portable input inventory/config,
all six implementation hashes, exact host/quote and research/preservation windows.
Perform native admission, run the finite queue, verify one off-instance useful
result copy, notify the user and release idle compute under the existing stop policy.
Do not leave a rental running for app work or paper writing. No instance,
transfer, fresh teacher computation, training or provider action occurred here.

## Attribution and limits

External expert: primary proposal. Existing Member A: method/runner/tests.
Existing Member C: asset admission/paired analysis/tests. Existing CV support:
one combined review and bounded finding closure. Main: scope, integration,
fresh combined verification, current-price estimate and handoff. Main removed
the approximately 1.3 MB of reproducible generated-test scratch after verification;
no research assets were deleted. No large assets, model downloads or duplicate
archives were added. Internal AI
work supports methodology, implementation and
reproducibility; it is not student-authorship evidence, human scientific approval,
novelty, improved recognition or an institutional acceptance claim.

## docs/research/FLOWERS_FEATURE_TRANSFER_HOST_57958775_20261027.md

# Flowers feature transfer — supplied host check

27 October 2026 · Main · **read-only hardware/provider check; no upload or training**.

The user supplied `ssh -p 57293 root@115.75.223.236 -L 8080:localhost:8080`
after the preparation/cost handoff. Main checked that endpoint with bounded,
non-interactive SSH; no port forward, service, package installation or native
model execution was started. The standard SSH known-host entry was accepted
on first contact, then subsequent connections required that same key.

## Identity and measured resources

Hardware observation: **27 October, 20:12 Shanghai**
(`2026-10-27T12:12:12.047526+00:00`). These observations are not launch authority
or substitutes for fresh checks before later native work.

| Field | Observed value |
| --- | --- |
| Provider instance | 57958775, running |
| Direct SSH | 115.75.223.236:57293 |
| Provider host / machine | 55116 / 9955 |
| Provider start timestamp | 1793102903.182758 |
| Container hostname | 50f2222ffb74 |
| Boot ID | 2a62c38c-ece6-4f40-b09a-b89cadb8c8af |
| PID namespace / PID 1 start ticks | pid:[4026533730] / 110591134 |
| GPU | One RTX 4090, 24,564 MiB reported VRAM |
| GPU UUID | GPU-c642dfdb-c76b-6ea8-3ab4-1d6e52309475 |
| Driver | 595.58.03 |
| GPU snapshot | 0% utilization, 1 MiB used, no compute-process rows |
| Container CPU allowance | 768000/100000 = 7.68 cores; provider lists 8 effective cores |
| Container RAM limit | 259,528,851,456 bytes, about 241.7 GiB |
| Container RAM usage | 530,296,832 bytes at the limit check |
| Workspace filesystem | 107,374,182,400 bytes total; 107,333,521,408 bytes free |
| Persistent host volume | false in the image's capabilities metadata |

The 32 visible logical CPUs and approximately 503.6 GiB physical host RAM are
**not** the container's effective allocation. Use the cgroup-v1 quota/limit above.
Hardware capacity fits the recommendation; actual training speed and CUDA
numerical behavior have not been tested.

## Exact provider quote, read in this session

A single authenticated, read-only GET for instance 57958775 returned:

- Compute/base: **US$0.3973333333/hour**.
- Provisioned storage: **US$0.0462962963/hour** for the reported 100 GB disk.
- Combined rate (`dph_total`): **US$0.4436296296/hour**.
- Two to three paid hours at that rate: **US$0.8873–1.3309**.
- Four-hour allowance: **US$1.7745**, before transfers/tax/billing adjustments.

The provider also reports inbound/outbound transfer-cost fields; those are not
included in the multiplication above. The earlier proposed US$5 envelope remains
a planning limit, not authority inferred from this observation. The container's
scoped credential was used only in an HTTPS Authorization header to its provider;
no credential value, service token, account balance or unrelated instance was
printed or copied. No provider state-changing request occurred.

## Remaining setup

The two inspected environments do not match the frozen runtime:

- `/usr/bin/python3`: Python 3.12.3; no Torch/torchvision/SciPy distributions.
- `/venv/main/bin/python`: Python 3.12.15; none of the five required scientific
  distributions installed.
- `uv` and the outer Linux `timeout` utility are available.

Use an isolated Python 3.11 environment with the frozen Torch 2.11.0,
torchvision 0.26.0, NumPy 1.26.4, Pillow 12.2.0 and SciPy 1.17.1 pins after
the next authorized setup/start step. Reuse a compatible existing environment
if subsequently found; do not alter the provider's base environment or driver.
Bind the portable input map, implementation hashes, fresh output, native gates,
time/spend window and preservation destination before any fits. No training
authority document or project payload was created on this host.

The workspace is ordinary instance storage, not permanent backup. Later useful
results require verified off-instance preservation before any release under the
existing stop policy. Stop/Start, reboot, replacement rental or Destroy were not
performed or implied by this read-only check.

## Provenance and handoff

Source: bounded SSH hardware/cgroup/package-metadata reads plus the provider's
exact-instance read endpoint. Package versions were read without importing
scientific frameworks. The remote operating guide was treated as operational
documentation, not permission to install, expose services or change the study.
Main used fresh verification before the capacity/readiness conclusion. The
existing demo, scientific assets and old experiments are unchanged.

Local changes: this compact receipt and links/status in preparation records;
16 KiB storage admission passed. No asset copies, archives, model downloads,
training, team wakeups or Git/index mutations. Rubric relevance: operational
reproducibility only; this is not a recognition result or scientific approval.
Next: Main's isolated setup and native preflight after a start instruction,
under the unchanged [preparation handoff](FLOWERS_FEATURE_TRANSFER_READINESS_20261027.md).

## docs/research/FLOWERS_FEATURE_TRANSFER_REVIEW_20261027.md

# Flowers feature-transfer preparation — combined independent review

27 October 2026 · `[Support Supervisor] — Computer Vision and PyTorch` → `[Main Supervisor] — FYP-1 Integration`.

**Current disposition: ACCEPT, C0/I0/M0 remaining — bounded closure below.** The initial REVISE and its evidence are preserved as review history. This accepts the preparation source fixes only; Main owns the final verification/readiness record and any later authorized native work.

## Initial assessment — superseded by bounded closure below

**REVISE — Critical 0 / Important 1 / Minor 1.** Preparation readiness: **with fixes**. The scientific implementation is substantially aligned with the primary proposal, and export/runtime measurements are wired rather than merely promised. However, the primary promotion gate can reject a mathematically tied seed because of floating-point cancellation. Close I1 before accepting this preparation; close M1 before a later native launch.

This review does **not** approve training, rental, transfer, native loading, scientific promotion, human acceptance or a new empirical result. Main's readiness report correctly remains verification-pending. Generated tests cannot establish native readiness.

Review root: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`. Unrelated dirty demo work was preserved. The user-provided AGENTS instructions and canonical persistent CV role/Markdown skill governed; this worktree has no local AGENTS/role/skill copies.

## Strengths and compliance

- **Correct four-arm question.** [protocol.py:9](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/protocol.py:9) fixes B/C/F/F_shuffle, seeds17/29/43, twelve fresh20-epoch fits and the20 diagnostic batches. [objective.py:27](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/objective.py:27) calls the authenticated original G/V/R implementation: C uses relative, while B/F/F_shuffle use view-matched; F is B plus features, not C plus features. The feature coefficient is the fixed five-epoch ramp, not a search interface.
- **Geometry, gradient and RNG design match.** [model.py:19](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/model.py:19) isolates projector initialization using the CPU generator, without reseeding CUDA. Lines31–37 tap the original576-D encoder before its128-D heads, share the signed/bias-free576→768 projector, and put it in the source head optimizer group. [objective.py:5](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/objective.py:5) detaches the teacher, norm-clamps at1e-6 and reduces half squared distance over dimensions, photographs and views exactly once. [protocol.py:75](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/protocol.py:75) implements the same-class SHA circular derangement; [run.py:75](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:75) changes only feature IDs, retaining global/view logits and view index.
- **Original training recipe is reused, not approximated.** Text comparison with the retained original `flowers102/model.py`, `flowers102_distill/core.py`, `flowers102_view_transfer/core.py` and runner confirms original G/V/R temperature/fusion/reduction, encoder8+ trainability, frozen BN, AdamW head/encoder rates and weight decay. [run.py:434](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:434) preserves matched initialization/loaders,20epochs,85updates/epoch and strict-greater earliest-best selection. No60-epoch bridge recipe, teacher execution, augmentation, extra seed or official-test path is substituted.
- **Train-only cache binding is explicit.** [assets.py:226](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/assets.py:226) checks exact train/validation IDs, labels, orientation-aware geometry, view indices and target receipts. [run.py:157](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:157) selects authenticated inventory pins; lines188–222 consume descriptor/hash-bound bytes with pickle disabled and check the separate global targets, per-photo features/logits and float64 head reconstruction. The aggregate logits file is not mistaken for the feature table. C's3111-file/155,823,307-byte result is byte-only evidence, not numerical admission.
- **Endpoints and measurements are actually connected.** [run.py:390](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:390) retains model/projector, optimizer, CPU/CUDA/loader/Python/NumPy RNG and source/input binding in selected and last checkpoints. Lines403–431 strictly reload both base-only exports, compare every validation probability to its endpoint reference and call selected deployment timing. Lines248–273 implement the source-equivalent100-training-photo/10-warmup batch-one timing; lines453–485 record lookup/training time, losses, diagnostics, peak allocation and export bytes. [run.py:106](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:106) performs all-endpoint analysis inside the terminal boundary, so analysis/parity failure cannot leave a complete native receipt. No automatic continuation/retry is offered.
- **Uncertainty and claims are appropriately bounded, apart from I1.** [analysis.py:147](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/analysis.py:147) carries complete three-seed vectors and all contrasts/endpoints through shared within-class photograph/group draws, including unequal group sizes; it does not independently resample seeds. Selected F−C alone is primary; all selected/last outcomes, secondary contrasts, NLL, classes and gains/harms remain visible. The basic95% interval,20,000draws and conditional exposed-validation limitations are explicit.

## Issues

### Critical

None identified in this bounded preparation review.

### Important

**I1 — Exact seed ties can become negative and wrongly fail primary promotion.**

- Location: [analysis.py:203](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/analysis.py:203); originates in per-class floating aggregation at line129, reaches the strict `all(value >= 0)` gate at line66.
- Problem: seed deltas subtract separately rounded macro recalls. With exactly ten validation photos per class, equal total correct counts are mathematically an exact tie, but different distributions of those correct cases across classes can produce different final floating values.
- Fresh public-API generated reproduction:24,480 valid one-hot prediction rows, all102classes/endpoints/arms/seeds. Seeds17/29 have F10correct versus C0. Seed43 has F's three correct photos in one class, versus C's one plus two correct photos in two classes: **3versus3**, so its exact difference is0. The current report returns seed deltas `[0.9803921568627451, 0.9803921568627451, -4.336808689942018e-17]`pp, mean`0.6535947712418301`pp, and basic95% interval`[0.5555555555555554,0.7516339869281047]`pp. It nevertheless sets `all_seed_nonnegative=False` and `promote=False`. `native_export_parity=True` here is strictly a synthetic gate fixture, not native evidence.
- Impact: the frozen promotion rule is misapplied despite an exact tied seed; existing tests cover arbitrary negative deltas but not balanced-population count ties with redistributed per-class successes. This is a decision-integrity issue, not a proposed change to scientific thresholds.
- Minimal fix: derive each paired seed contrast from integer paired correct-count differences for this fixed balanced population (`100 * net_correct / 1020`), or equivalent exact per-class integer arithmetic. Keep zero ties exact and keep genuinely negative seeds negative; do not solve it by relaxing the registered criterion. Align point metrics/contrasts and bootstrap centering consistently. Add a public-analysis regression with the fixture above and a true one-photo regression, retaining row-order invariance and all endpoint/seed controls.

### Minor

**M1 — GPU-identity admission inherits a query with no short timeout.**

- Location: [run.py:518](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:518), calling retained original [flowers102/run.py:266](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/source/experiments/flowers102/run.py:266). That helper uses `subprocess.check_output(nvidia-smi, ...)` without a timeout.
- Impact: a stalled driver query can consume the whole research window before any data/native admission. The documented external `timeout` in [README.md:109](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/README.md:109) does provide a whole-worker bound and preservation reserve, so this is not an unbounded-host-spend claim. It is nevertheless an avoidable operational admission failure; the generated suite does not exercise a hanging identity query.
- Minimal fix before launch: use an additive worker-owned identity helper with a small explicit subprocess timeout bounded by remaining authority time. On timeout/malformed identity, fail before asset/native reads; retain the outer whole-worker supervisor for hung CUDA calls. Do not edit the authenticated retained source, start an automatic retry or reintroduce a large telemetry framework. Test the timeout via an injected fake subprocess, not a real hardware query.

## Operational prerequisites and resource assessment

The README's neutral working directory/original-first `PYTHONPATH` is necessary: the retained package owns `experiments`, while the new worker is imported as top-level `flowers_feature_transfer`. A normal repository-root module invocation is not the approved native launch. Require the already-installed Linux `timeout` supervisor, pinned Python3.11/Torch2.11/vision.26/NumPy1.26.4/Pillow12.2/SciPy1.17.1, one admitted CUDA device and the declared deterministic/TF32/CUBLAS settings. The README correctly distinguishes whole-process supervision from preservation and provider Stop.

Still pending before a later start: the actual reviewed portable input mapping and inventory in `assets.read_inventory`'s schema, source/cache/image/initializer path bindings without convenience copies, exact host/boot/GPU identity and current all-in quote, human training/resource authority binding config plus all six implementation hashes, fixed time/spend window, fresh output root, preservation destination and off-instance verification/notification plan. These prerequisites are not supplied by generated `True` flags or historical authority. Once on an authorized host, actual shape/head/logit/geometry, gradient/BN/RNG/optimizer, zero-feature equivalence, measurements and every endpoint export must pass. No native gate was exercised by this review.

Main's4090/24GB, at least32GB RAM,6–8CPU threads and50GBdisk recommendation is a reasonable planning order from the retained53.79-minute twelve-fit baseline, modest projector/cache footprint and four-worker input path. The new1–1.5-hour fit and2–3-hour total estimates remain **unmeasured**, with a four-hour allowance, not a guarantee. The quoted27October rates and US$5 envelope are attributed to Main's [compute report](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/research/FLOWERS_FEATURE_TRANSFER_COMPUTE_20261027.md), not independently refreshed here. Exact availability, storage/transfer/tax/deposit charges and authorization remain future gates. No teacher encoder acquisition or extra128GB RAM requirement is justified by this design.

## Evidence, scope, assumptions and limitations

Read the full preparation contract/plan; six production modules and README; all five scoped test modules; asset/compute/readiness reports; the supplied ZIP's primary protocol and JSON specification as text streams only; and relevant authenticated retained20-epoch model/loss/runner source as text. No extraction or copying occurred. No old custody hash set, broad suite or scientific analysis was replayed.

Main supplies the fresh complete generated gate: **61 passed in15.25s**, using the canonical existing Python runtime and no-bytecode/no-cache settings. C supplies41 owned generated checks and the once-completed scoped byte audit; these overlap Main's61 and are not added into a new total. Reviewer evidence is direct source inspection and the two focused in-memory generated reproductions of I1: stdlib metrics/gate isolation, then the public paired-analysis path. The public reproduction used only generated probabilities/NumPy draws, no real predictions/arrays/images/features/models. The first reproduction confirmed no Torch/vision/NumPy/PIL import. No real GPU/identity/provider/network operation was run.

Assumptions: retained source/cache and Main/C custody records remain the authorities; external proposal text motivates this frozen experiment but is not approval. Known grouping, when supplied, must be adjudicated before analysis; unknown biological dependence and exposed-validation/three-fitted-seed conditioning remain limitations. No new independent test, recognition gain, native readiness, mechanism/novelty, grade or institutional/human approval is established.

Affected rubric: prospective Technical depth / controlled methodology, Implementation Efforts, evaluation integrity and reproducibility. The specialized-pipeline skill shaped source/label/target leakage checks and the distinction between byte admission, generated mechanics and native evidence. It did not authorize operations or a protocol change.

## Files changed, self-review and handoff

Only this review report was created. An honest48KiB report-write estimate passed the required storage preflight; no staging/commit, production/test/other-doc edit, download, extraction, temporary payload file, native scientific access, app/browser change or new agent/owner occurred. No cleanup/deletion was needed.

Self-review: preserved all four arms and fixed recipe; checked detach/reduction/RNG/shuffle/BN/optimizer/export semantics; traced actual terminal measurement/analysis wiring; reproduced the specific statistical gate defect without real data; distinguished the global supervisor from the short query issue; attributed overlapping test/custody evidence; kept operational/human authority separate.

Next handoff: **Main Supervisor only**, to route I1 to the existing C analysis owner and M1 to the existing A runner owner within this same milestone, then review the bounded deltas and record final preparation readiness. No new assignment/owner, native run, automatic fallback or scientific acceptance is requested.

## Same-review bounded closure — 27 October 2026

**ACCEPT — Critical 0 / Important 0 / Minor 0 remaining.** Both requested corrections are closed. This is the same combined preparation review, not a new workstream or a replay of the broader initial review. No additional source fix is requested. Native execution, measured cost/runtime, scientific promotion and human acceptance remain unverified and unauthorized by this report.

### I1 closed — exact paired counts, unchanged promotion rule

[analysis.py:126](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/analysis.py:126) now derives balanced macro recall and accuracy from the same integer numerator over1020. [analysis.py:205](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/analysis.py:205) subtracts integer correct counts before converting each paired seed delta to percentage points, then uses their mean for the point and bootstrap centering. The strict nonnegative-seed criterion and primary F−C thresholds are not relaxed.

The new public-analysis regression at [test_analysis.py:108](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/tests/flowers_feature_transfer/test_analysis.py:108) covers the exact redistributed-class tie, an actual one-photo negative seed, both selected/last endpoints, photograph/whole-class groups, paired net counts and reversed row/truth ordering. Main/C report attributable RED2failed/2passed → GREEN4passed and45 affected passes. These are overlapping owner checks, not a new independent test total.

I independently reran the original generated public fixture against the correction, then changed only C43's one additional photo to correct. The exact-tie case now reports `0.0` for seed43 and passes the synthetic promotion gate; the one-photo-regression case reports exactly `-100/1020`pp and refuses the nonnegative-seed gate. Both checks passed. Their deliberately supplied `native_export_parity=True` remains generated test input, not a claim of actual export parity or a model result.

### M1 closed — bounded one-shot identity admission before native/source loading

[run.py:156](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:156) adds a worker-owned helper: local host/boot validation; one `nvidia-smi` query with `timeout=min(5., remaining_authority)`; typed failure on timeout/query/malformed or multiple-GPU response; no retry; and a post-query deadline check. [run.py:551](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/experiments/flowers_feature_transfer/run.py:551) obtains and rebinds that identity before `load_original_source`, `_inputs` or real target reads. The retained original helper need not be changed or called. The required outer Linux `timeout` remains the distinct whole-worker bound for hung CUDA calls.

New tests at [test_run.py:165](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/tests/flowers_feature_transfer/test_run.py:165), line200 and line233 cover the short/remaining-time bounds, invalid local identity, expired/elapsed budget, malformed/multiple GPUs and execution-entry refusal before source/asset/native reads or output-root creation. Main/A report12 attributable RED →12GREEN helper/entry cases and32 owned passes. I independently exercised the helper with mocked host/boot/process I/O: a1.25-second remaining window produced exactly one query capped at1.25seconds, and injected timeout produced one failure with no retry. Both checks passed; no actual hardware query or `/proc` read occurred.

### Closure provenance, retained limits and handoff

Only the bounded analysis/helper/entry deltas and their tests were inspected in this closure. No full suite, old custody hash, retained model/image/array/feature, provider/network, app/browser or native operation was replayed by the reviewer. Main subsequently supplied the fresh post-fix complete scoped gate: **77 passed in22.62s, exit0**, exec session95584, with both owner source sets frozen and an explicit Main-owned temporary test root. This is generated-only Main verification, not independently rerun here. The32/45 owner counts overlap these77; they are not additional independent tests. The61-pass initial gate remains historical evidence. Neither those checks nor this closure establishes CUDA readiness.

All original preparation assumptions, four-arm protocol, seed/label/split/geometry/loss/optimizer/export controls, fixed statistical thresholds and cost-estimate caveats remain. The practical launch prerequisites in this report still apply: actual portable input/authority bindings, exact host/quote/window, installed runtime/supervisor, future native numerical/gradient/export gates and verified preservation. No scientific result, spending/training authority or human/institutional approval follows from ACCEPT.

Files changed by reviewer in this closure: **only this same report**. The48KiB bounded report-update estimate passed storage preflight. No production/test/other-document edit, Git action, temporary payload, cleanup/deletion, new owner or agent occurred. Self-review: exact zero versus real negative controls and one-shot bounded identity admission independently checked; historical findings retained; supplied verification kept separate from reviewer evidence; no native-ready claim substituted for preparation acceptance. Rubric effects remain prospective methodology, evaluation integrity, implementation and reproducibility only.

Next handoff: **Main Supervisor only** to record the fresh combined generated gate and final preparation/readiness status. No further broad review, new assignment/workstream, custody replay or native/training start is requested by this closure.

## docs/research/FLOWERS_FEATURE_TRANSFER_EXECUTION_20261027.md

# Flowers feature transfer — authorized native execution

27 October 2026 · Main · current checkpoint, preserving historical preparation.

## Authority and fixed scope

After receiving the exact GPU/rate report, the Initiator instructed: “do it,
finish fast, don't waste my rent gpu on idle”. This authorizes the prepared
12-fit experiment on their already rented **57958775**, necessary existing-input
and code transfer, isolated runtime setup, native gates and result preservation.
It does not authorize another rental, changed science, old-study replay,
automatic native retries, official-test development, Start/restart or Destroy.
Conditional Stop follows verified off-instance custody and notification when no
useful authorized GPU work remains; no additional routine permission barrier.

Read the [frozen contract](../superpowers/specs/2026-10-27-flowers-feature-transfer.md),
[runner guide](../../experiments/flowers_feature_transfer/README.md),
[asset record](FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md) and
[host receipt](FLOWERS_FEATURE_TRANSFER_HOST_57958775_20261027.md).
The scientific six modules remain frozen after the accepted combined review.
Four conditions B/C/F/F_shuffle × seeds 17/29/43; 20 epochs each, 20,400 total
updates. Existing aligned features only; no new teacher forwards or final-test
access. Native execution, not generated tests, must establish actual readiness.

## Bound host and clock

- SSH: `root@115.75.223.236:57293`, strict existing host key.
- Host `50f2222ffb74`; boot `2a62c38c-ece6-4f40-b09a-b89cadb8c8af`;
  PID namespace `pid:[4026533730]`, PID 1 start ticks `110591134`.
- GPU `GPU-c642dfdb-c76b-6ea8-3ab4-1d6e52309475`, one RTX 4090.
- Provider start **1793102903.182758** / **12:08:23 UTC**; never reset by setup.
- Research deadline **1793113703.182758 / 15:08:23 UTC**.
- Preservation/Stop deadline **1793117303.182758 / 16:08:23 UTC**.
- Quoted combined compute/storage **US$0.4436296296/hour**; four hours at this
  rate are $1.7745 before transfer/tax. Keep the $5 planning ceiling; actual
  charges must not be invented from estimates.

Remote root: `/workspace/flowers_feature_transfer_57958775_20261027`.
`runtime/` is isolated and replaceable; `inputs/` contains only admitted retained
and package subtrees; `code/experiments/flowers_feature_transfer/` is frozen new
code; `ops/` contains mapping, authority and process receipts; `run/` is fresh.
Proposed single permanent result destination:
`/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027`.
No duplicate archive/unpacked tree or model/cache admission to Git.

## Current checkpoint — 15:22 UTC: COMPLETE, verified custody and actual provider stopped

**Instance57958775 is stopped, not merely requested.** The provider's expanded
card showed **Current Status: Exited; Intended Status: Stopped; Inactive**.
The older "success, running" startup-message line was not used as actual state.
`provider-stopped-verification.json` records the actual UI evidence at
1793114577.902 /15:22:57.902UTC. Stop was confirmed once at15:19:19UTC, after
whole-archive verification and user notification. No Start/restart/Destroy,
second Stop, new training or demo operation occurred. Browser workspace10 was
finished once: final providerp1 retained for the user, failed Jupyterp2 closed;
protected demo workspace6 untouched. No further browser takeover is needed.

Canonical custody is complete: **173 files /697,243,918 payload bytes** in one
**518,078,975-byte archive**, all member sizes/SHA256 and102strict JSON passed.
ArchiveSHA9518545ec6eb581498a00ee7a44a04b129008090b25ccf2b754ec9731eab75de;
inventorySHA10df407750c9b63eb1c2bf19ec968910150fe92ec3de2303cee90b225e1db429.
Successful suffix recovery59524 and verification61275 both ended0; old failures
are preserved. Four small readable projections only; no duplicate expanded tree,
Mac model deserialization or repeated scientific audit/verification.

[Final handoff](FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md) records all
12fits/24exports/24checkpoints, the negative F−C result and unchanged demo.
Original paid-start to stopped-verification record is at most11,674.719s;
quoted combined-rate upper-bound estimate **US$1.4387**, not an invoice and
excluding transfer/tax. Actual Stop occurred before that observation. Storage
remains approximately$1.10/day; Destroy was neither requested nor performed.
Original four-hour deadline was not extended. Main notified confirmed shutdown;
the same monitor was deleted after the final handoff/proof checks. All owners frozen.

### Historical 15:20 UTC checkpoint: verified backup, provider stopping

Suffix recovery2/session59524 ended0. The original reviewed delivery code's
verification/projection phase alone was reused unchanged (not its copy/main
phase), and session61275 ended0. Complete opaque archive/member size/SHA and
strict-JSON verification passed at1793114242.6289878 (15:17:22UTC):
**173 payload files /697,243,918B; single archive518,078,975B;102strict JSON**.
ArchiveSHA9518545ec6eb581498a00ee7a44a04b129008090b25ccf2b754ec9731eab75de;
inventorySHA10df407750c9b63eb1c2bf19ec968910150fe92ec3de2303cee90b225e1db429.
Canonical destination is the exact preservation folder above. No bulk expansion
or Mac model/array deserialization. Four small report/analysis/audit/native-exit
projections passed their archived hashes and were read. Original failed copy
and recovery receipts remain intact. **Do not replay copy/verification/audit.**

Main notified exact custody and destination before provider action. Durable
`stop-intent.json` binds the verified proof and exact57958775/host55116/machine9955.
User-authorized workspace10/p1 Stop dialog was opened and **Continue confirmed
once at1793114359.759 (15:19:19UTC)**; `stop-confirmation-response.json` retained.
Provider then showed **Stopping**, Start control and still-running actual status.
**Actual stopped state is not yet verified.** Observe the same provider page;
do not repeat Stop/Continue or use local failed401 authentication. No further
useful authorized GPU work remains. Keep monitor until actual stopped proof,
final report and handoff. Protected demo workspace6 stays untouched.

### Historical 15:11 UTC checkpoint: second verified-prefix recovery

The Initiator confirmed changing the VPN/network while measuring transfer
speed. Resume1/session39999 had already returned255, observed15:08:16UTC, at
306,293,760B (59.12%); PID67704 absent. Record `resume1-exit.json` retains that
failure. User was asked to keep the current network stable until backup ends.
No new training, host restart or demo operation occurred. Provider workspace10/p1
still showed exact57958775 running; no Stop has been issued.

Main rechecked original host/boot and immutable source archive, then verified
the entire306,293,760-byte retained prefix locally and remotely: both SHA256
`e37162a6d77d56404e03d318789cb24528fc84c9e7184dd0ba42321396608d82`.
Existing inventory SHA remains10df407750c9b63eb1c2bf19ec968910150fe92ec3de2303cee90b225e1db429;
archive receipt pins original size/hash/counts and successful native closure.
Storage preflight214,000,000B passed. A single new explicit suffix recovery was
issued15:11UTC: **session59524**, batch`resume2.sftp`, only SFTP `reget` on the
same canonical archive, starting at306,293,760B. `resume2-issued.json` records
the source/prefix/authority. No duplicate archive, metadata overwrite, old batch
replay or automatic retry. **Poll59524, not the closed39999/80564 sessions.**

When59524 actually exits, save `resume2-exit.json`. On exit0, run the existing
bound opaque-byte/strict-JSON verifier once, create only the original four
readable projections, notify exact verified inventory/destination, and promptly
Stop57958775 through workspace10/p1. Verify actual provider stopped state.
Original16:08:23UTC preservation/Stop deadline and no-Start/restart/Destroy rule
remain unchanged. User demo workspace6 stays untouched. No full verification or
Stop has yet been performed; original failure receipts stay immutable.

### Historical 15:03 UTC checkpoint: first verified-prefix resume

User requested download-speed repair and supplied relay `ssh7.vast.ai:25551`.
Its initially unknown hostname was safely bound to the existing direct-host key
with `HostKeyAlias=[115.75.223.236]:57293`, strict checking retained. Exact
hostname/boot/instance/archive identity matched. One1MiB relay sample took35.19s,
slower than direct. Four bounded parallel1MiB direct probes produced two closed
connections and two complete samples in7.64s/15.08s; not a reliable speed repair.
A direct IPQoS=none sample took17.90s, no demonstrated improvement. These tiny
read-only samples were discarded without bulk disk writes. Existing Jupyter
workspace10/p2 opened to ERR_CONNECTION_CLOSED; no working alternative web
download was established, no service/configuration/security changes made.

At15:00UTC Main discovered original delivery80564 terminal1: its SCP exited255
at1793112251.558264 (14:44:11UTC), `Connection reset by peer`. Original processes
47951/47955/47956 are absent. Canonical partial archive remained275,481,600B.
Both local and exact-bound remote prefix hashes matched
`05d93006d8dca77dec19041ce68d0e7fc65d42bbd704c2bc850b217a49616698`.
Remote archive stays518,078,975B / mtime_ns1793109180450395871, with original
receipt/inventory intact. This is verified partial custody, not complete backup.

Main issued a single explicit **suffix recovery**, not original delivery replay:
SFTP `reget` session **39999**, PID **67704**, at15:02:33–35UTC, resuming at
**275,481,600B** in the same canonical archive. Metadata receipts are fetched
first. `resume1-issued.json` and `resume1-process.json` preserve original failure,
prefix binding and current ownership. Storage preflight247,000,000B passed.
Do not rerun `deliver.py`, overwrite/truncate the partial file, start another
copy, or repeat the recovery batch. Poll39999 and inspect progress/markers.
The original failed `copy-exit.json` remains immutable. Record a separate
`resume1-exit.json` on actual recovery closure. Only after recovery exits0 and
source receipts match the pinned identity/counts/archive and inventory hashes,
call the existing bound `custody.verify_archive(destination)` **once** and write
`verification.json`, then make the same four small readable projections specified
in the original deliver.py. No Mac model/array deserialization or expanded tree.
Notify verified inventory/destination, then promptly Stop57958775 through
workspace10/p1 and verify actual stopped state. The provider page is ready;
user demo workspace6 remains untouched. Original16:08:23UTC deadline is unchanged.

### Historical 14:30 UTC checkpoint: provider page restored

The Initiator explicitly authorized reopening the provider page, completing
backup verification, and stopping the GPU promptly, with the demo untouched.
Main restored only provider workspace **10**, page **p1**, named
`Flowers GPU release 57958775 user-authorized reopening 2026-10-27`, at
`https://cloud.vast.ai/instances/`. Protected user-owned demo workspace **6** was
not claimed, navigated, refreshed or closed. The provider page shows exactly
one instance: **57958775 / host55116 / machine9955 / 115.75.223.236**, RTX4090,
status running, GPU0%, and its specific **Stop instance** control. Browser
reopening session78493 exited0. No provider mutation has been issued.

Latest14:30UTC copy check: **207,068,160 / 518,078,975 bytes**, original delivery
session80564 still running, no failure or completion markers. Preserve that
single transfer; do not duplicate, overwrite or restart it. Current progress
does not threaten the original16:08:23UTC preservation/Stop deadline.

14:33UTC read-only transfer diagnosis, prompted by the Initiator: original
SCP47955/SSH47956 remain alive with negligible CPU and no command/configured
bandwidth cap. Mac byte samples show approximately0.1MB/s. Exact-bound remote
`ss -tinp` identifies the bulk SSH connection by225,119,683 acknowledged bytes:
250,149,763 bytes sent,25,020,000 retransmitted, congestion window4 segments,
RTT59.198ms, and a nonempty send queue. This supports a network-path loss/
reordering bottleneck, not local archive verification or GPU work. It does not
identify which provider/intermediate network segment causes the loss. No
transfer restart, extra bulk download, network reconfiguration or new training.

After delivery exits0 and writes verified archive/member/strict-JSON proof plus
the four readable projections: inspect those small records, notify the exact
verified inventory and canonical destination, then use **workspace10/p1** to
Stop **57958775 once**, inspect any confirmation dialog, and verify the actual
provider stopped state. Record intent before the mutation; after uncertainty,
inspect state/markers rather than repeating Stop. Do not Start/restart/Destroy.
The local API helper main remains held after its401; it is not needed while
this authorized provider workspace works. All training/audit/archive tasks are
already complete and must not be replayed. Keep the existing five-minute monitor
with this restored browser route until custody, final handoff and actual Stop
verification are complete. No extra GPU work is authorized or needed.

### Historical 14:19 UTC checkpoint: local API Stop held

**Shutdown-access correction:** same CV's source review ACCEPTC0/I0/M0 and
independent11/11 generated passes are received. Actual **local** read-only scoped
GET then failed (54150; diagnostic52933 terminal2, HTTP401/application-json).
The same exact **in-instance** GET succeeded (16441 terminal0,
1793110717.428354 /14:18:37UTC), confirming the original57958775/host55116/
machine9955/start unchanged, actual/intended/cur/next all running.
This is a live access boundary, not an experiment failure. **Do not execute the
local `stop-after-custody.py` main path**; source tests do not establish local
credential permission. No Stop has been issued. Transient scoped-key diagnostics
saved/logged no credential and made GET requests only.

Main asked asynchronously for permission to recreate **only the vanished provider
workspace**, leaving the user's demo/unsaved work untouched; no reply yet. Do
not hold completed compute for that reply: after verified custody and notification,
the documented in-instance API/CLI Stop is already authorized. Use its bounded
strict-SSH route, not a local-key retry. Keep any actual Stop intent/response and
distinguish accepted request/SSH loss from verified provider-stopped state.
The frozen helper's pure provider checks/one-shot Stop logic may be reused inside
the bound instance, but never call its local credential transport/main path.
If final provider verification is unavailable after shutdown, report that exact
gap and keep this follow-up, without another PUT, Start, restart or Destroy.

At14:18UTC archive145,182,720/518,078,975B was still growing. Latest heartbeat
14:25:16UTC:180,956,160B; original copy80564 still running, no exit/verification
markers. Copy80564 remains the only active copy. Do not restart it. Current
progress does not threaten the unchanged16:08:23UTC preservation/Stop deadline;
continue checking actual bytes and flag a threatened deadline, not a planning
time cutoff. Provider Stop remains unissued and workspace permission unanswered.

### Completed experiment and custody in progress (13:51–14:10 UTC)

Actual native terminal is complete, not just twelve intermediate receipts.
Observer81397 terminal0 at1793109097.644225 (13:51:37UTC) found worker complete,
12 fits/20,400 updates, native_verified true; supervisor finished1793109061.3246655
(13:51:01UTC), returncode0/reaped true/failure null/requested_signal null.
All original process generations were absent and no GPU compute processes remained.

Main issued reviewed `finalize.py` once (session96926, terminal0). All24 full
checkpoints passed Linux CPU optimizer/RNG/artifact readback, all24 existing
native export parity receipts were bound, and the full paired report was rendered.
No second inference, teacher extraction, training, scientific patch or retry.
Fresh final closure1793109157.179451 passed before archive creation.

The single actual archive completed1793109180.8684022 (13:53:00UTC):

- **173 payload files / 697,243,918 bytes; 102 strict JSON, zero JSONL rows.**
- Archive **518,078,975 bytes**, SHA256
  `9518545ec6eb581498a00ee7a44a04b129008090b25ccf2b754ec9731eab75de`.
- Inventory SHA256
  `10df407750c9b63eb1c2bf19ec968910150fe92ec3de2303cee90b225e1db429`.
- Remote custody `/workspace/flowers_feature_transfer_57958775_20261027_custody`.
- `deliver.py` issued **once**, ongoing local session **80564**, SCP PID47955,
  copy start1793109225.1057012. At14:10UTC the canonical archive was97,920,000B
  and growing. **This is an incomplete copy, not verified custody.** Original
  canonical destination above is the sole bulk copy. Do not rerun finalization,
  archive, delivery, checkpoint audit or launch. Poll80564/read its phase markers.

Actual selected mean macro recall: B92.287582%, C92.875817%, F92.418301%,
F_shuffle92.352941%. Primary F-C **−0.45751633986928103pp**, seed deltas
−0.5882352941176471 / −0.19607843137254902 / −0.5882352941176471pp;
paired95% CI[−1.1111111111111112,0.19607843137254888]pp. Corrections/regressions
15/21,18/20,17/23. All three statistical promotion gates fail; native parity
passes. F-B+0.130719pp and F-F_shuffle+0.065359pp are descriptive and uncertain.
No feature-transfer promotion, demo replacement or automatic retry. Full report
is in the archive and becomes a readable canonical projection after delivery.
All endpoints remain exposed-validation results, not independent final-test gains.

Provider Stop is **not issued**. Ego space9 disappeared; only the protected
user-owned demo space6 remains, untouched. Do not recreate/claim a browser space
to bypass that state. The provider's own instance guide §13 and official
[manage-instance API](https://docs.vast.ai/api-reference/instances/manage-instance)
support scoped Stop; [show-instance](https://docs.vast.ai/api-reference/instances/show-instance)
provides actual state. Local `stop-after-custody.py` is prepared, not executed:
11 generated checks pass, including the corrected existing terminal-tools path;
same registered CV owner accepted the bounded control source review. Its actual
local API access failure above now holds that transport. Scientific
owners A/C remain frozen; Main alone owns SSH/provider actions.

Shutdown helper SHA256
`1c52dd4cd6cd71cf39e3687ed5568017950a4f1a4a0e4d63a95b6ecb9be4fe66`;
test SHA256`c03b05c6843b3ba1ada3b72a57b620d7d300b06f6953a434cfacc57e50e162c8`.
Historical planned local usage, **held after the actual401 above**: after
copy terminal0, verification.json and four small projections,
read the proof/report, notify exact inventory/destination/verification, then use
the accepted helper **once** with `--after-custody-notification --notified-epoch
<actual notification epoch>`. It performs fresh native closure, holds only this
instance's scoped credential in process memory through strict SSH, sends one
durably recorded Stop request, and checks provider state locally after remote
shutdown. No credential file/log/argv, no general account key, no restart/Destroy.
The intended transient in-memory scoped-key transfer was solely for that bounded
Stop/readback. Actual GET showed it cannot replace the unavailable browser path;
the already-supported in-instance route is required instead.
Inspect stop-request/response/verified/unverified markers after uncertainty;
never repeat PUT automatically. GPU still running pending custody; no stopped
claim or final paid-wall cost yet. Keep the same five-minute follow-up active.

### Historical 13:45:36 UTC observation

Latest heartbeat observation1793108736.210899, observer55438 terminal0:
**11/12 complete**, all seed17/29 conditions plus B/C/F43. F43 completed1,700
updates in321.011896s, selected epoch17. F_shuffle43 has1 committed epoch/85
updates. Exact
native generations unchanged, worker log empty, no terminal markers. GPU worker
1157 remains active; cgroup headroom253,165,293,568B, disk free99,247,857,664B.
Healthy useful work continues. Final audit/archive/copy/Stop remain unissued;
the same five-minute monitor stays active without routine user notification.
Previous heartbeat13:31:09UTC (observer93874 terminal0) confirmed8 complete,
F_shuffle29 in318.424254s/selected20 and B43 at11 epochs; no intervening restart.
Heartbeat13:35:33UTC (observer58450 terminal0) confirmed9 complete,
B43 in321.649638s/selected19 and C43 at6 epochs; no intervening restart.
Heartbeat13:40:36UTC (observer39056 terminal0) confirmed10 complete,
C43 in321.175917s/selected19 and F43 at4 epochs; no intervening restart.

- Runtime setup issued **once**, local SSH session **63615**, terminal exit 0.
  `ops/runtime-setup-complete.json` confirms Python 3.11.15 and all five exact
  package pins. Official PyTorch CUDA 12.8 wheels; installation took 4m16s plus
  resolution/linking. No driver/base-environment changes. Do not repeat setup.
- Input/new-code transfer session **81142**, terminal exit 0: **3,120 files,
  156,457,691 bytes**, every destination size/SHA read back and JSON strictly
  parsed. `ops/input-upload-complete.json`; transport manifest SHA
  `5a3b0ae0553982bd9b240be2f7fc65f75a3bedbdfa313bb260a049e6b2749d10`.
  No Mac archive/copy was made. Do not repeat this transfer.
- C's portable inventory/config are frozen; config SHA
  `42bfd898bc6d71d6594f1d44962ad0f0f6ab72bbf6ba323c0a84e85a54ab581f`.
  Main created local `authority.json`, binding that config and all six reviewed
  implementation hashes to the original clock, exact host and $5 ceiling.
- Main's local operations directory:
  `outputs/flowers_feature_transfer_57958775_20261027_ops/` in the publisher
  worktree. Local 4 MiB storage admission passed; remote setup checks 65 GiB free
  for a conservative 20 GiB peak addition plus reserve.
- Existing Member C completed portable input inventory/config/upload map;
  existing Member A froze the external once-only supervisor after five generated
  tests passed in 0.005s and Python 3.11 syntax/compile checks. Main read the final
  helper completely and accepted the scoped launch/process-cleanup integration.
  Both use requested 6.1 Sol Max; **Main alone remote**. No replacement team.
- Native launcher **42517** was issued once and exited 0 (launcher only, not
  scientific completion). Authority SHA
  `90e4059461f37fe9b74624c82b22f9f20b1e2497934f8c7a2d599da5c2f48038`.
  Durable outer launch and supervisor-PID markers precede optional birth reads.
  Supervisor **1155/start110803537**, timeout **1156/start110803554**,
  worker **1157/start110803555**; timeout/worker PGID=SID1156.
- Fresh observation **1793105101.5718677 / 12:45:01 UTC** confirmed actual CUDA
  mechanics admission, exact lambda-zero loss/gradient equivalence, detached
  targets, frozen BN, optimizer groups, positive feature-distance normalization,
  projector RNG isolation and initial training-batch/export equivalence.
  Full selected/last endpoint export parity remains pending, not inferred.
- **B seed17: 2 committed epochs / 170 actual updates; 0/12 fits complete.**
  Worker log empty, no terminal markers, GPU process1157 active. Resource
  snapshot: GPU1230MiB, cgroup RAM used5,958,070,272B with253,570,781,184B
  headroom; disk free99,889,254,400B. A single6% GPU utilization sample is not
  average throughput; actual committed epochs establish progress.
- Subsequent observation **1793105505.9502177 / 12:51:45 UTC**: **1/12 fits
  complete**. B17 finished 20 epochs/1,700 updates; measured fit wall time
  294.441223s, selected epoch20. Its result receipt is emitted after both
  selected/last export checks. C17 has8 committed epochs/680 updates. No terminal
  marker or worker error. The supervisor/timeout/worker generations are unchanged;
  data-worker generations correctly changed for the next fit. Cgroup headroom
  253,389,103,104B; disk free99,836,739,584B. Rough full-queue projection is about
  an hour, not a guaranteed duration or final cost.
- Ten-minute heartbeat **finish-flowers-feature-transfer-and-release-gpu** is
  ACTIVE in this same chat. Its first creation attempt was refused for missing
  thread destination; the corrected creation succeeded. There is one monitor.
- Local storage preflight for the full **5,000,000,000-byte** output ceiling
  passed. Actual useful output will be inventoried before copy; no speculative
  local allocation or duplicate preserved archive was made.
- Latest read-only observation **1793106203.4526277 / 13:03:23 UTC**:
  **3/12 fits complete**, B17/C17/F17 at 1,700 updates each; F_shuffle17 at
  11 committed epochs/935 updates. Measured fit times are 294.441223s,
  300.979856s and 311.926039s, respectively. No worker error or terminal marker;
  original supervisor/timeout/worker generations remain unchanged. No conclusion
  about gains is drawn from this partial, single-seed sequence.
- Newest read-only observation **1793107204.8473806 / 13:20:04 UTC**, local
  observer78959 terminal0: **6/12 complete**, B/C/F/F_shuffle17 and B/C29,
  each1,700 updates. F29 has11 committed epochs/935 updates. Newly completed fit
  times: F_shuffle17 310.074094s, B29 313.296732s, C29 308.253823s. Original
  supervisor/timeout/worker generations remain unchanged, log empty, no terminal
  markers. Cgroup headroom253,258,178,560B, disk free99,542,155,264B; useful
  training continues. Approximately13:50UTC is a training-queue projection, not
  a cutoff or guaranteed final-analysis/backup time. Even twelve fit receipts
  alone are not native terminal completion: wait for final analysis and closure.
- Final observation before scheduled handoff **1793107486.2388103 /
  13:24:46 UTC**, observer67386 terminal0: **7/12 complete**; F29 completed
  1,700 updates in314.552675s, selected epoch20. F_shuffle29 has8 committed
  epochs/680 updates. Native births unchanged; no terminal markers/errors,
  cgroup headroom253,346,467,840B and disk free99,479,027,712B. The **same**
  heartbeat was updated to **five-minute** checks as completion approaches;
  ACTIVE update confirmed. No duplicate schedule. All actual finalization/copy/
  Stop actions remain pending, not issued. Next wake observes existing progress,
  then follows the reviewed once-only terminal procedure below when ready.

Observe using the local `observe.py` sent on standard input to `/usr/bin/python3`
over the pinned SSH connection, bounded by `timeout 20s`. It reads actual compact
JSON histories/receipts and process/resource metadata only. The observer's first
native observation session4718 exited0. No checkpoint loads/full-tree hashing.
Never repeat `runtime-setup.py`, `stage.py` or `launch.py` on a heartbeat.

### Historical terminal-tool preparation (executed once at 13:52–13:53 UTC)

Existing A's terminal-only CPU checkpoint/RNG/optimizer auditor and existing C's
metadata-only report renderer are **finished and frozen**. Existing CV accepted
custody/report and then auditor/finalizer integration with **C0/I0/M0** remaining;
this is an internal source review, not native completion or independent human
approval. Main read the sources and independently ran the six generated auditor
fixtures. A originally executed them inline; Main preserved the fixture body as
`test-audit-checkpoints.py` beside the helper (sibling source lookup/main guard
only). CV independently confirmed all6 pass. Custody has5 generated passes;
report has5 generated passes. No owner wake or new review stream is needed.

The new operations are not live worker changes or additional experiments.
No automatic re-training follows a failed gate or negative outcome. Native
source/config/authority are unchanged. Frozen operations hashes:

| File in local operations directory | SHA-256 |
| --- | --- |
| `audit-checkpoints.py` | `fb52bf64033d68902e89f0b2cb3fc4846dfdcefc2612843000df1927ccf2d8dd` |
| `render-report.py` | `9fc0c51f5084fca4278b322fc096b87c73249a3738e59ba46f728b36558a9f32` |
| `custody.py` | `f8f355d3951d90e2ba616369215a107c7d1be2b189cfd03a0eb4923927cdf721` |
| `finalize.py` | `097120bedc642237551204baf4f0e4c11c4ebcd420bb786ff1c63b2cb087e901` |
| `deliver.py` | `0b65613411949adc758a4e5ec565166a4c446e8ae99664801e09569476bf3fae` |

Main's delivery wrapper passed5 generated opaque-byte fixtures in0.031s:
one archive/four small metadata projections, existing-destination refusal,
copy-failure receipt preservation, wrong expected archive refusal and changed
helper refusal. Initial fixture failures correctly exposed macOS `/var` symlink
paths; canonicalizing the generated temporary fixture path resolved them without
changing production code. At that preparation snapshot, no actual archive,
final report, finalization, delivery or provider Stop had been performed.
The current checkpoint above supersedes that operational status; do not replay
the following once-only procedure.

At actual successful native terminal, use local `finalize.py` **once**, with
`--after-native-completion` and `--reviewed-audit-sha256`,
`--reviewed-report-sha256`, `--reviewed-custody-sha256` set exactly to the table.
It freshly checks pinned identity, owned generation/GPU closure, complete native
receipts and absence of prior phase markers before writing any remote bytes.
Only three terminal helpers and nine small controller/provenance files are sent;
this is not another input/scientific upload or launch. It performs sequential
CPU-only, weights-only readback of all24 checkpoints on Linux, validates retained
optimizer and RNG states, writes `run/terminal-artifact-audit.json` exclusively,
then renders `ops/feature-transfer-report.md` outside the immutable run. CUDA RNG
is checked as retained bytes, not replayed; existing native export-parity receipts
are hash-bound, not recomputed. Two terminal closures bracket audit/report work.

The finalizer creates one archive under the exact remote sibling
`/workspace/flowers_feature_transfer_57958775_20261027_custody`, limited to
`run/code/ops`, excluding canonical inputs and reinstallable runtime. It refuses
links, nonregular files, changing sources and existing destinations. Inspect
`finalization-local-issued/process/exit.json` and actual remote phase markers
before any recovery after uncertain transport; never blindly rerun. Native
failure requires failure preservation, not this successful-run-only finalizer.

After actual archive receipt, use `deliver.py` **once**, with `--after-archive`,
the actual `--expected-archive-sha256`, actual `--expected-archive-bytes`, and
the exact `--reviewed-custody-sha256` above. It rechecks storage using actual size,
copies archive/inventory/receipts to the single canonical destination, verifies
every member size/SHA/strict JSON without model/array decoding, and retains only
four additional bounded readable metadata files: report, analysis, fullstate
audit and native exit. No duplicate unpacked bulk tree. Partial destinations and
copy-process/exit markers must be inspected before recovery; never overwrite.

Once verified, notify the exact instance, inventory, canonical location and
verification, then Stop promptly using the provider space below. Do not hold
completed compute for app/paper updates or local formatting. Stop is not Destroy;
storage charges continue until the user later deletes the preserved instance.

The provider UI was checked read-only in **Ego task space 9**, page **p1**,
`https://cloud.vast.ai/instances`, named “Flowers feature transfer GPU release
2026-10-27”. It shows the single exact instance57958775, host55116/machine9955,
running, $0.444/hour rounded, and its **Stop instance** control. Preserve this
space for post-custody Stop and verification; no control was activated. This
avoids exporting the remote scoped provider credential. No local Vast CLI/key
was found at the standard two credential locations. The provider lists nominal
128.9GB RAM; the larger cgroup limit/headroom observations are explicitly cgroup
metadata, not a claim of a larger rented RAM allocation.

## Monitoring and terminal handoff

Inspect lightweight actual epoch histories, completed-fit receipts, exit markers,
owned process generations, GPU use and resource headroom. Never load checkpoints
or rehash the full tree on each wake. Respect hard worker/outer timeout limits;
do not replay a launch after uncertain SSH results without inspecting markers.
An unexpected failure is preserved and diagnosed, not automatically retried.

At actual terminal: verify native worker/supervisor closure, owned process/GPU
absence, all twelve fits and 24 selected/last export-parity receipts, matching
initialization/orders and final paired analysis. Report every seed, gains and
harms, actual measured time and whether the unchanged promotion gates pass.
Retain unique useful scientific outputs, code/config/authority/process receipts
and failures once; create a bounded inventory, copy once to the destination,
verify counts/sizes/SHA and strict JSON without model deserialization on Mac.
Notify exact instance/inventory/destination/verification, then Stop idle compute
under existing authority. Stop is not Destroy and retained disk may still cost.

Provenance: Initiator start instruction; Main live host/runtime observations;
registered owners' existing preparation and internal review. Rubric relevance:
methodology, controlled comparison, implementation and reproducibility. No new
model gain, independent human approval or field/final-test claim is made.
Next owner: Main monitors the already-running queue, then completes terminal
audit, preservation, reporting, notification and Stop. **Never launch again.**
