# Flowers feature transfer: preparation, not a training start

Member A owns the method/runner and generated tests. Member C owns
`assets.py`, `analysis.py`, their tests and the
[asset admission record](../../docs/research/FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md).
The [27 October contract](../../docs/superpowers/specs/2026-10-27-flowers-feature-transfer.md)
and [plan](../../docs/superpowers/plans/2026-10-27-flowers-feature-transfer.md)
are authoritative. Main owns resource pricing, integration and the combined CV
review. None of these files authorizes rental, transfer, extraction or training.

## Fixed comparison

Run **12 fresh fits**, B/C/F/F_shuffle in that order for each seed 17, 29, 43.
All use the authenticated original partially trainable Compact, 20 epochs,
batch 12 photographs, ten fixed 224-square views, 1020 official train and 1020
already exposed validation photographs. There is no augmentation, final-test
access, coefficient search, replacement seed or automatic retry.

- B: original G + .25 V.
- C: original G + .25 V + .10 R.
- F: B + `.25 * min(1, epoch/5) * feature_distance`; **no R**.
- F_shuffle: F with only same-class, cross-image feature targets deranged.
  Correct global/view logits, labels and view positions never change.

`objective.py` calls the authenticated original G/V/R implementation rather
than recreating it. `model.py` wraps its unchanged base: the feature tap is the
576-D encoder output before the 128-D heads, followed by one signed, bias-free
576-to-768 projection. The distance is `.5 * sum((unit(student)-unit(teacher))²)`
averaged over photographs and views **once**, with norm floor 1e-6 and detached
teacher. The projector has 442,368 parameters and uses an isolated CPU RNG; it
never executes during validation or deployment. Earlier encoder blocks and all
BN running statistics stay frozen; blocks 8+ and the original heads train.

The source AdamW call/defaults remain intact: heads/projector .001, encoder
.0001, weight decay .0001. Use float32, deterministic algorithms and no TF32 or
cuDNN benchmark. Five predetermined training batches at epochs 1/5/10/20 log
base/feature encoder-gradient norms/cosines and projector norms without changing
the coefficient. Zero norm at a stationary point is not a disconnected graph.

## What can run during preparation

From this repository root, using the already approved synthetic CPU runtime:

```sh
PYTHONDONTWRITEBYTECODE=1 "$SYNTHETIC_PYTHON" -m \
  experiments.flowers_feature_transfer.run plan

TMPDIR="$OWN_TEMP" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. \
  "$SYNTHETIC_PYTHON" -m pytest \
  tests/flowers_feature_transfer/test_protocol.py \
  tests/flowers_feature_transfer/test_objective_model.py \
  tests/flowers_feature_transfer/test_run.py -q -p no:cacheprovider
```

`plan` is standard-library-only and reports `training_authorized=false` and
`native_verified=false`. Tests use generated metadata/tensors and tiny fake
modules; the orchestration test fakes fitting, evaluation, CUDA and timing and
saves only its own small generated CPU states. It is **not a native fit or
native export-parity result**. The default suite has no hardcoded Mac custody
path. Set `OWN_TEMP` to a task-owned temporary directory; no installation is
part of this preparation. No real NPZ, checkpoint or image may be decoded on Mac.

An optional explicit `authenticate_source(path)` call checks only the eight
original Python source-file hashes in `protocol.SOURCE_PINS`; this is text/byte
admission, not native numerical validation. It must never be replaced with the
later 60-epoch fully trainable bridge source.

## Future admitted inputs — no acquisition or fallback

Main must review C's asset admission record: all 3,111 selected files were
present and size/hash-matched, without native decoding. Numerical admission and
the future worker's explicit path mapping are still pending.
Do not extract an old archive, copy a dataset or fetch a replacement to fill a
gap. Reuse the canonical admitted assets; missing images, initializer, teacher
head or feature shards are native blockers, not permission to acquire them.

An explicitly reviewed JSON input mapping has schema
`flowers_feature_transfer_inputs_v1` and these fields:

| Field | Meaning |
| --- | --- |
| `root` | Real absolute read-only asset root. |
| `inventory` / `inventory_sha256` | Absolute normalized inventory JSON and its independently recorded SHA-256. Every required asset must appear with relative path, bytes and SHA. |
| `source_root` | Absolute original source root containing the authenticated `experiments/` package. |
| `manifest` | Relative original 2040-row train/validation manifest. |
| `view_journal`, `view_receipt`, `global_receipt` | Relative authenticated train-only target metadata. |
| `global_targets` | Relative retained center-crop global-logit NPZ. |
| `view_root` | Relative directory of **1020 per-photo** aligned feature/logit shards. |
| `teacher_head` | Relative pinned selected float64 teacher-head NPZ; no teacher encoder loads. |
| `initializer` | Relative original MobileNet initializer, SHA `047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f`. |
| `images` | Relative image root; manifest paths append `jpg/image_XXXXX.jpg`. |
| `duplicate_groups` | Optional inventory-pinned JSON with `validation_duplicate_groups: {"image_id": "reviewed_group"}`. Only adjudicated groups belong here; biological grouping remains unknown. |

C verified two existing custody trees, not one newly copied package. A future
input mapping can use their common real parent as `root`, with prefixed relative
paths in a metadata-only joined inventory. Its normalized format is
`{"files": [{"path": "relative/path", "bytes": 123, "sha256": "lowercase_digest"}]}`;
the digest/size must come from the authenticated source inventories, never be
invented. Freeze and review that small mapping/hash before execution. Do not
point to an incompatible raw inventory or create symlink aliases/copy assets to
make the paths fit. Mapping/transfer to a future Linux host remains pending.

C's byte checker binds the metadata and shards to descriptors/hashes. The native
NPZ parser consumes those bound bytes, with pickle disabled. Each per-photo
shard must contain float32 `(10,768)` features and float64 `(10,102)` logits,
consistent with its pinned float64 teacher head at rtol/atol 1e-10. The aggregate
`view-targets.npz` contains **logits only**, not a feature table. No validation
feature extraction or teacher-feature diagnostic is introduced.

## Future Linux invocation — only after a separate start instruction

The original source uses the package name `experiments`. A fresh interpreter
must therefore see that original package first, while this additive worker is
imported as the top-level package `flowers_feature_transfer`. Do not modify or
copy the original modules or reuse an interpreter that imported another
`experiments` package. From a neutral worker directory outside both source
trees, the future command is:

```sh
cd "$WORK_ROOT"
command -v timeout >/dev/null || exit 1
WORKER_TIMEOUT_SECONDS="$("$NATIVE_PYTHON" -c \
  'import json,sys,time; d=json.load(open(sys.argv[1])); s=int(d["research_deadline"]-time.time()); assert 0<s<=10800; print(s)' \
  "$AUTHORITY_JSON")"
timeout --signal=TERM --kill-after=30s "${WORKER_TIMEOUT_SECONDS}s" \
  env PYTHONDONTWRITEBYTECODE=1 CUBLAS_WORKSPACE_CONFIG=:4096:8 \
  PYTHONPATH="$OLD_SOURCE:$NEW_REPO/experiments" \
  "$NATIVE_PYTHON" -m flowers_feature_transfer.run execute \
  --config "$INPUTS_JSON" --authority "$AUTHORITY_JSON" --out "$FRESH_RUN_ROOT"
```

No such command has been run during preparation. It refuses Mac/CPU fallback,
wrong versions, changed source/implementation, existing output roots, output
inside either source tree or inputs, missing authority or unavailable CUDA. Original versions:
Python 3.11, torch 2.11.0, torchvision .26.0, NumPy 1.26.4, Pillow 12.2.0 and
SciPy 1.17.1. Compatibility, native loading and actual performance still require
the admitted Linux runtime; generated Mac tests do not verify them.

Main's later authority must bind `task_id`, the exact `config_sha256`, all six
implementation-file hashes in `implementation_sha256` (protocol/model/objective/
run/assets/analysis), and the actual `hostname`, `boot_id`, `gpu_uuid`. It must
record explicit human training/GPU authority, `start_epoch`,
`research_deadline`, `stop_deadline`, current `hourly_rate_usd`,
`max_usage_usd` and a verified `preservation_destination`. It is not issued by
this module or inferred from a passing test. The numeric start is the approved
resource-window start, not an unrecorded clock reset after setup: the worker's
conservative gate allows at most three hours from that start to the research
deadline, at least twenty minutes preservation reserve and at most four hours
to the stop deadline. Setup/transfer consumes that fixed window, not extra time.
Main must supervise hung processes, provider state and verified preservation;
this worker performs no rental, Stop/Start/Destroy or external transfer.
Before source loading or asset/native admission, the worker makes one local
GPU-UUID query with timeout `min(5 seconds, remaining research-authority time)`.
It validates the host/boot identifiers and one complete GPU UUID, rejects
timeout/malformed/multiple responses, rechecks the deadline, and never retries.
This additive helper does not change the authenticated retained source.
The native command requires the already available Linux `timeout` supervisor;
it bounds even a hung CUDA call and targets its owned process group. A forced
termination can leave partial files and no final receipt: nonzero/timeout exit
or missing complete receipt is unfinished, never permission for an automatic
retry. The timeout and worker deadline do not preserve or stop a rented host;
Main must complete the separately governed preservation/stop actions in reserve.

The planning envelope is at most three GPU-hours plus at most one paid
setup/transfer hour, new outputs <=5 GB. These are caps, not measured runtime or
spend authorization. Main supplies a current GPU/rate recommendation separately.

## Retained evidence and terminal behavior

Before fitting, native admission checks source/assets/geometry/IDs, feature-logit
consistency, normalization/sign/reduction, teacher detach, connected encoder and
projector gradients, lambda-zero B loss/gradient equivalence, frozen BN,
parameter/optimizer groups, RNG isolation and initial projector-removal parity.
Those native checks have **not** been performed here.

Every condition/seed retains `selected.pt` and `last.pt` with model/projector,
optimizer, Torch CPU/CUDA, loader-generator, Python and NumPy RNG states, history
and immutable source/input/implementation binding. Selection uses strict greater
validation accuracy, preserving the earliest tie. Worker preprocessing is
deterministic and nonrandom; worker-internal random states are not separately
captured, and no automatic continuation is offered.

Both selected and last predictions and base-only deployment files remain.
Native reloaded exports must reproduce all 1020 probabilities exactly and omit
the projector. Selected base-only deployment timing uses the original same-host
100-training-photo, ten-warmup, batch-one recipe; training/lookup time, peak GPU
memory and artifact bytes are recorded separately. No teacher deployment cost
is remeasured. Per-epoch loss components, branch CE, validation NLL/accuracy/
macro recall, all diagnostic rows, permutation schedules and failures remain.

Only after all twelve fits, matched initial/order checks, all 24 endpoint export
checks **and C's all-endpoint analysis** succeed can `exit.json` say complete.
A failure leaves a failed receipt and existing partial evidence, never a retry
or a false complete marker. C reports all seeds/endpoints/classes, corrections,
regressions and NLL, with 20,000 fixed within-class paired full-three-seed-vector
bootstrap draws. Selected F-C alone is primary; F-B/F-F_shuffle and last are
descriptive. Promotion needs mean >=.5 pp, each seed >=0, paired 95% lower>0 and
authenticated native export parity. Exposed validation is not a final test.

## Preparation evidence, assumptions and self-review

Observed RED before implementation: absent core modules (9 failures), absent
runner (4), CUDA-touching projector seeding (1), train-only eval/terminal identity
regressions (2), control-feature/analysis wiring (2) and absent deployment seam
(1). These are separate focused observations, not a sum of distinct tests.
Subsequent generated coverage also protects authority bounds, terminal analysis
failure, earliest-tie selection and full selected/last state. The exact focused
command above, using the approved qwen-paired CPU environment, finished with
**20 passed in 1.68s** on Python **3.11.15**. Python 3.11 AST/in-memory compilation
and whitespace checks passed for all seven owned Python files. A fresh process
passed the plan/lazy heavy-and-network-import trap; `bash -n` accepted both guide
snippets without executing either. Ruff is unavailable; nothing was installed.
C's separate 41-test result and 3,111-file byte-admission findings are recorded
in its own report; Main still owns the combined suite and independent review.

Same-review M1 correction, 27 October: the
[combined CV review](../../docs/research/FLOWERS_FEATURE_TRANSFER_REVIEW_20261027.md)
identified the inherited unbounded identity query. The worker-owned replacement
was developed with generated/fake-process RED→GREEN: **12 failed / 9 deselected**
before the fix, then **12 passed / 9 deselected**. Cases cover the five-second
cap, a shorter remaining window, expired/elapsed authority, malformed host/boot
IDs, empty/invalid/multiple GPU responses, and timeout/malformed failures through
the real entry gate before source loading or asset/native reads. No identity
process, hardware query or real `/proc` read ran in these tests.
The complete owned method/runner set then passed **32 tests in 1.55s**, with the
same no-bytecode/no-cache command above. This count does not add C's concurrent
work or claim Main's final combined verification.

This correction changes only `run.py`, `test_run.py` and this guide. The
condition/label/split/loss/state schemas and original source bytes are unchanged;
the identity tuple is unchanged, now bounded and validated. The outer Linux
supervisor remains required. Native driver behavior is still unverified, not
inferred from fakes. Rubric impact stays prospective implementation safety and
reproducibility only. Main owns final verification and same-review closure;
C's separate I1 analysis correction is not authored or claimed here.

Assumptions: Main retains the supplied protocol and source; input inventory and
any duplicate adjudications are independently reviewed; future resource/human
authority is separate. Limits: no native data/model/CUDA gate, measured runtime,
empirical gain, independent final-test claim, acquisition or spending occurred.
The native numerical paths still need their actual Linux admission and CV
review. No student authorship, institutional approval or grade is inferred.

Affected rubric: prospective methodology/technical depth, controlled comparison,
implementation and reproducibility only. Member A changed the four method/runner
modules, this guide and three generated test modules; C's records/modules are
separate. Self-review covered source-exact G/V/R, signed pre-head projection,
feature-only derangement, RNG/base export, all-endpoint failure closure and lazy
authority/platform gates. Next handoff: Main integrates C's asset/analysis
findings and pricing, obtains one combined CV review, and records unresolved
native gates before any later start request. No Git integration by Member A.
