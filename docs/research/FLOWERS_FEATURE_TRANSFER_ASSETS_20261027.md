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
