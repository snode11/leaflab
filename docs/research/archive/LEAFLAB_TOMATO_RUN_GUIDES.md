# LeafLab Tomato & Early Experimental Run Guides Archive

Consolidated evidence-audit protocol and operator run guides for score adjustment, crop screen, crop consistency, frozen evaluation, and initial Flowers102 GPU runs.

Merged from **6** unpinned intermediate research documents (full text preserved losslessly; SHA256-pinned primary findings remain unchanged at `docs/research/`).

## Contents

- [EVIDENCE_PROTOCOL.md — LeafLab evidence audit v1 — development protocol](#evidence_protocolmd-leaflab-evidence-audit-v1-development-protocol)
- [LEAFLAB_SCORE_ADJUSTMENT_RUN.md — LeafLab score-adjustment comparison](#leaflab_score_adjustment_runmd-leaflab-score-adjustment-comparison)
- [LEAFLAB_CROP_SCREEN_RUN.md — LeafLab crop-pair screen — operator guide](#leaflab_crop_screen_runmd-leaflab-crop-pair-screen-operator-guide)
- [LEAFLAB_CROP_CONSISTENCY_RUN.md — Crop-supervised continuation — run guide](#leaflab_crop_consistency_runmd-crop-supervised-continuation-run-guide)
- [LEAFLAB_FROZEN_EVALUATION.md — Frozen Compact evaluation: engineering handoff](#leaflab_frozen_evaluationmd-frozen-compact-evaluation-engineering-handoff)
- [LEAFLAB_FLOWERS102_RUN.md — Flowers 102 — initial GPU run](#leaflab_flowers102_runmd-flowers-102-initial-gpu-run)

---

## EVIDENCE_PROTOCOL.md — LeafLab evidence audit v1 — development protocol

> Original path: `docs/research/EVIDENCE_PROTOCOL.md`

## LeafLab evidence audit v1 — development protocol

### 13 October addendum — automatic disease-only v2

Human asks for an automatic AI workflow, not a human-review project. The new
`leaf_evidence_disease_audit_v2` reuses published native PlantSeg disease annotations
without claiming new human review.19existing validation originals (5earlyblight,
3lateblight,11leafmold),3retained VLM conditions,12trials each =684calls. No training.
Omit leaf-only/background-only interventions; they need whole-leaf definitions.
Equal-area controls sample outside the disease annotation across the image, not
verified healthy leaf tissue. This is a distinct control domain/protocol, not a
silent revision of v1 or historical results. Report these limits explicitly.
No hand-drawing prerequisite or invented automated whole-leaf mask. Optional v1
annotation tooling remains separate. Original14-trial protocol below is preserved.
No untouched test is opened; final confirmation and targeted adaptation are not
finished by this development audit. Native connector now implemented/generated-
tested; actual audit outputs still await an authorized GPU run.

Question: **Does adaptation improve disease recognition through visual evidence,
or change label behaviour and background dependence?**

This is the approved first engineering milestone, not a completed study or a
claim of novel masking/LoRA. The user-supplied literature review motivates it;
its external references are leads, not independently verified citations here.

### Paired design

Use the same reviewed development originals and conditions throughout. Keep
sources separate, retain original-leaf group IDs, and never count altered views
as independent samples. Preserve existing split assignments and all historical
results. This version refuses held-test inputs. The untouched confirmation cohort,
sample-size rationale and final inferential protocol remain prospective.

Each image/condition receives eight visual trials with canonical label order:
original, whole-leaf only, background only, disease removed, equal-area non-disease
removed, disease-focused crop, uniform blank, and different-label/group mismatch.
Add five other original-image label permutations and one original-image mapped
A/B/C prompt: **14 trials total**. Do not cross image and wording interventions.

Both masks require explicit review/uncertainty. Control removal samples non-disease
leaf pixels deterministically using the original file hash; pixels are gray128.
Disease crop is the tight mask bounding box. Controls are area-matched only.
Changed shape/texture, crop scale, incomplete symptom masks and unusual blank
inputs limit any interpretation. Ground-truth regions are audit inputs, not a
deployable localization claim. No attention-to-lesion relabelling.

### Separate reported outcomes

| Outcome | Definition and denominator |
|---|---|
| Recognition | Correct canonical-original answers / all original images; missing and invalid are unanswered, not dropped. Per-class recall and supported-class macro-F1 accompany counts. |
| Intervention sensitivity | Label flips / pairs with valid original and valid intervention answers; not intervention accuracy. |
| Disease-control contrast | Mean of `flip(disease_removed) − flip(control_removed)` on leaves with all three outputs valid. |
| Adaptation evidence change | After-minus-before contrast on the **same** leaves with all six outputs valid; corrected-original higher/same/lower counts also shown. |
| Option-order stability | Identical parsed labels across all six permutations / leaves with all six valid. |
| Answer-ID behaviour | Canonical-name and mapped-ID answers agree / pairs with both valid. |
| Recognition change | Corrected/regressed/unchanged counts where both models return valid canonical-original answers. |

Report all missing/invalid/failed counts and pair denominators. Absent support is
unavailable, not zero. Label changes are categorical sensitivities, not calibrated
probabilities, likelihood differences, causality or statistical significance.
No automatic winner or improved-grounding verdict. No view-level confidence
intervals. Future uncertainty must cluster by original leaf and account for source
and multiple comparisons. Any region-selective training extension is conditional
on the audit, not part of this implementation.

### Reproducibility and boundaries

Pin source image/mask bytes, model/checkpoint/recipe, prepared pixels, exact prompts,
all raw outputs and strict parse status. Six permutations use the retained exact
label parser, not case/punctuation repair. Preserve failed/incomplete runs; no hidden
retry. Main validates source/generated behaviour; human annotation review and a
real prompt-capable native connector are still required. The generated demo is
separately labelled and cannot count as research evidence.

Implementation and file handoff: [operator contract](../../experiments/leaf_evidence_audit/README.md),
[demo guide](../guides/leaflab-evidence-audit.md),
[design](../superpowers/specs/2026-10-13-leaf-evidence-audit-design.md).
Rubric: research question, controlled methodology, implementation depth, evaluation
and communication. Assumption: reviewed masks identify relevant but not necessarily
exhaustive disease evidence. No empirical benefit or independent acceptance claimed.

---

## LEAFLAB_SCORE_ADJUSTMENT_RUN.md — LeafLab score-adjustment comparison

> Original path: `docs/research/LEAFLAB_SCORE_ADJUSTMENT_RUN.md`

## LeafLab score-adjustment comparison

**Source preparation only. Do not start a GPU from this file.** No retraining,
model promotion, downloads or held-test access. Use the six existing
equal-uniform / balanced-uniform checkpoints (seeds17,29,43), not guided v3.

| Use | Existing images | Early / Late / Mold |
|---|---:|---:|
| Fit the score offsets |119 PlantVillage calibration|9 /98 /12|
| Evaluate separately |19 PlantSeg audit|5 /3 /11|
| Exclude from scoring |580 training images|102 /373 /105|

These are **previously exposed development sets**, not a new held-out test.
Known groups and original/prepared image hashes do not overlap across roles.
Physical-leaf independence is unknown. The evaluation set is tiny and from a
different source; report all-class trade-offs, not confirmed superiority.

### What runs

1. Load the existing frozen Qwen/scorer once; restore six pinned checkpoints.
2. Score all three complete disease answers plus EOS for each photo, in one
   three-candidate batch. Sum token log likelihoods; no length normalization.
3. Fit two class offsets on the119calibration photos only. Late offset stays0;
   Early/Mold use the fixed[-4,4]/0.25grid, class-balanced NLL plus0.01ridge.
4. Freeze offsets, then evaluate on the separate19photos. Report unadjusted,
   adjusted and archived greedy results, including all diseases, macro recall,
   macro F1, accuracy, confusions and paired fixes/regressions for every seed.
5. Verify outputs, back up the small results archive, then notify and Stop the
   exact authorized instance after independent destination readback.

Exactly2,484candidate sequences; zero training updates and zero new greedy calls.
The main contrast is adjusted equal-uniform vs unadjusted balanced-uniform;
both-adjusted is also reported. No inference result or speed is known yet.

### Prepared local package

Repository:
`/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification`

New source (existing attached worktree):
`/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification/experiments/leaf_score_adjustment`

Kit and disabled request:
`outputs/leaf_recognition/score_adjustment_20261014/score-adjustment-kit.tar.gz`
and `prepared/request-template.json`. The adjacent `.readback.json` binds every
kit member and its source-inventory SHA. No images, models or checkpoint tensors
are included. Existing model/recognizer source is copied unchanged into the kit.

### Future Main-operated launch, only after fresh authority

The last verified state of55581615is Stopped. Current source preparation does
not authorize Start, SSH, spending or a new rental. Historical retained paths
in the template are pointers, not fresh accessibility claims. If access/assets
are missing, stop before model entry; do not download/retrain silently.

On a separately authorized run, Main verifies exact provider/host/boot/GPU and
existing retained assets/runtime, stages the small kit in a new directory, and
fills the request once. Bind the kit-inventory SHA, actual original window start,
fresh issuance, current quote/cost ceiling and exact resource identity. Proposed
bound: at most1hour inference plus20minutes preservation, at most$5incremental;
neither is active authority now. A100 availability and actual throughput remain
unverified. Do not reset the clock or recycle an old request.

Retained Python, if still present:
`/workspace/spatial_55581615_runtime_20261013/teacher/bin/python`

Single remote execution command after the request is admitted:

```sh
cd /workspace/leaflab_score_adjustment_20261014/kit
PYTHONPATH="$PWD/src:$PWD" /workspace/spatial_55581615_runtime_20261013/teacher/bin/python -u -B -m experiments.leaf_score_adjustment.release --request /workspace/leaflab_score_adjustment_20261014/request.json
```

Run in a persistent supervised remote session. This command performs no provider
actions. It writes an exclusive launch marker, starts an independent GNU timeout
process group, exports/calibrates/evaluates, reaps the child and writes an exit
receipt. The bounded worker remains guarded if the SSH/control plane disconnects.
Main must still monitor actual finite progress and Stop paid compute; timeout
terminates research, not provider billing. No hidden retry/resume or partial
checkpoint stitching. On failure inspect retained traceback/log/markers first.

Do not rerun a launch merely because the SSH command returned no response.

### Output and verified preservation

Each checkpoint has raw score/token-count JSONL. The run also writes separate
calibration/evaluation score files, frozen `offsets.json`, `comparison.json`,
protocol, completion and full inventory. Check `RUN.exit.json` says completed
and child reaped, and independently confirm owned processes are absent.
The analysis path is stdlib/JSON only; no model is needed to review results.

Remote archive command, replacing absolute `RUN`/`ARCHIVE`/`RECEIPT` with this
actual attempt's paths:

```sh
PYTHONPATH="$PWD/src:$PWD" /workspace/spatial_55581615_runtime_20261013/teacher/bin/python -B -m experiments.leaf_score_adjustment.custody --output RUN --archive ARCHIVE --receipt RECEIPT
```

The archive includes output files and actual launch/process/preflight/exit/log
controls. Failed terminal attempts can be retained honestly, never published as
complete. Preserve pre-entry failures' sibling controls even if no run directory
was created. The source kit is already retained on Mac; keep it with the results.

Copy only that modest inventoried archive to the approved local preservation
folder. Verify the copied archive with the existing Mac Python and this package:
`python -B -m experiments.leaf_score_adjustment.custody --verify ARCHIVE --receipt MAC_RECEIPT`.
Every member's count, size and SHA must pass; compare archive SHA with remote
receipt. This is byte-only storage/readback, not permission for Mac image/model
execution. Notify exact instance, inventory, destination and readback before
one authorized Stop, then independently verify provider stopped state. Never
Destroy or assume stopped overlay is permanent backup.

### Interpretation / handoff

No offset is fitted on evaluation labels. Calibration and evaluation use the
same canonical answer-scoring rule. Archived greedy generation may differ from
zero-offset argmax; report that difference rather than crediting it to offsets.
Report boundary fits without expanding the grid. Seed ranges are not confidence
intervals; the same19photos occur at all seeds. Keep original v2 results and demo
unchanged; this comparison cannot by itself establish a novel superior model.

Rubric: matched controls, implementation, critical analysis, reproducibility.
Source tests and self-review establish preparation, not GPU efficacy. Class-score
adjustment has prior art (see frozen design); it is a diagnostic here. Main is
the next operator; A/B/C remain on hold. No Git push is included.

---

## LEAFLAB_CROP_SCREEN_RUN.md — LeafLab crop-pair screen — operator guide

> Original path: `docs/research/LEAFLAB_CROP_SCREEN_RUN.md`

## LeafLab crop-pair screen — operator guide

Source preparation only. No GPU is running for this screen; no selector is
trained. Keep the old models, results and demo default. The earlier
[score-adjustment diagnostic](LEAFLAB_SCORE_ADJUSTMENT_RUN.md) comes first.

### What this run answers

Can other crop pairs fix the frozen model's errors? Can either simple rule find
them? Does one crop's usefulness change with its partner, under fixed input slots?
The report separates these questions; an oracle is not a usable selector.
Also distinguish a changing strongest rival from non-additive changes against
the same rival disease. This versioned exploratory extension uses saved scores
only and leaves the original primary analysis/candidate protocol unchanged.

- Three retained equal_uniform checkpoints: seeds17/29/43.
- The same138 exposed development photos;119PlantVillage and19PlantSeg. No Fit
  or held-test access, no new split, no training or class-score fitting here.
- Up to6unique crops: original2,1.5×context versions,2separated alternatives.
  Exact deduplication/clipping; all unordered pairs use ascending candidate order.
- Each pair gets the same whole image +2detail views,432image tokens, canonical
  three-answer likelihood scoring and zero class offsets. At most18,630answers.
- Original, fixed wider-context, maximum-separation rules; correction/harms,
  overlap compliance, one/two replacements, slot-controlled rank reversals,
  three-seed consistency, all diseases and sources. No output-score selector.

### Local source checks (no real data execution)

Worktree:
`/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification`

Existing Python:
`/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python`

Prepared artifacts are under the main repo's
`outputs/leaf_recognition/crop_screen_20261014/`. The kit contains code, generated
tests and pinned JSON—not images or weights. Extract it to a fresh temporary
directory, then run from that directory with `PYTHONPATH` set to its `src` and
root, using the existing Python:

```sh
python -m pytest -q tests/leaf_crop_screen
python -m experiments.leaf_crop_screen.kit --verify /absolute/path/crop-screen-analysis-v2-kit.tar.gz
```

These commands do not establish native speed or accuracy. Never load real model
or image payloads on the Mac. No dependency installation is needed for source QA.
Use `crop-screen-analysis-v2-kit.tar.gz` for the latest analysis. The earlier
`crop-screen-kit.tar.gz` is retained history, not overwritten or silently reused.

### Fixed comparison details

- Baseline: freshly score the exact original pair with the same checkpoint,
  three-view preprocessing/order, canonical-answer-plus-EOS likelihood and zero
  offsets used for all alternatives. Historical greedy82.85% is a separate
  result, never substituted for this reference. Exact answer-score ties use
  the original label order: Early Blight, Late Blight, Leaf Mold.
- Wider rule: fixed1.5× outward-rounded/clipped boxes; exact deduplication. Map
  back to candidate indices, ascending order; if both collapse to one box,
  fall back to original pair. No extra crop or inference is improvised.
- Separation: squared Euclidean center distance in original pixels (code uses
  four times this value), then lower IoU, then ascending indices for ties.
  It searches all retained pairs, **without** an IoU restriction. The report
  preserves overlap flags; improvement is not attributed solely to separation.
- Slots: a comparison uses (A,X), (B,X), (A,Y), (B,Y) only if A/B stay in one
  detail slot and X/Y in the other throughout. Other orderings are not inferred.
- Primary margin reversals: unchanged strict opposite signs, exact ties excluded.
  Near-zero primary differences remain visible, not declared robust effects.
- `fixed_disease_contrasts_v1`: for each wrong disease k, use `g=s_truth-s_k`,
  `dx=g(A,X)-g(B,X)`, `dy=g(A,Y)-g(B,Y)`, and `I=dx-dy`. Save both deltas and I.
  Additive class-specific evidence implies I=0 even if overall margins reverse.
  Only this extension groups `abs(I)<=1e-6` nats as descriptively near-zero;
  this is not a BF16 noise floor, significance or useful-effect threshold.
  Missing pairs are unavailable, never zero. Same-sign residuals across seeds
  remain descriptive. Raw scores and existing primary counts are unchanged.

### Future authorized GPU run

Do not start a GPU automatically. First obtain fresh resource authority and
verify exact instance55581615/access/host/boot/GPU identity, retained inputs,
price and available time. Its historical paths in the disabled template are
not proof of access. If another resource is needed, revise the resource binding
explicitly; do not silently substitute it or reacquire assets.

1. Complete/audit the existing score diagnostic. Crop entry checks its exact
   parent protocol and successful/reaped exit. No training or repeated diagnostic.
2. Stage/read back this distinct source kit. Fill a new request from the
   disabled template, including `score_diagnostic_output`, actual source-kit
   inventory hash, fresh authority note, host identity and absolute original
   window/Stop/budget fields. The resource validator allows at most1hour research
   plus20minutes custody and≤$5additional; these are prospective caps, not current
   spending approval or a promise the full work will fit. Never reset a shared
   session clock to obtain more time.
3. Linux, existing BF16 80GB-class GPU, pinned existing runtime and assets only.
   From the extracted kit with `PYTHONPATH=/absolute/kit/src:/absolute/kit`:

```sh
python -u -B -m experiments.leaf_crop_screen.release --request /absolute/new-request.json
```

The supervisor claims an exclusive launch marker and owns one independent GNU
timeout process group (INT, then KILL10). It verifies raw inputs, three checkpoints,
three identical saved geometries and source identity before native load. There
is one base load, three checkpoint restores, no optimizer, reset or retries.
Progress includes actual elapsed time and pair/answer counts. If it cannot fit,
preserve partial evidence; do not drop pairs/seeds or silently extend.

### Closeout

```sh
python -m experiments.leaf_crop_screen.release --verify-output /absolute/run
python -m experiments.leaf_crop_screen.custody --output /absolute/run --archive /absolute/closed-crop-run.tar.gz --receipt /absolute/remote-readback.json
```

After copying that bounded archive to approved Mac storage, run byte-only
destination verification:

```sh
python -m experiments.leaf_crop_screen.custody --verify /absolute/mac/closed-crop-run.tar.gz --receipt /absolute/mac/readback.json
```

Verify every member count/size/hash. Native success requires clean exit, all
planned pairs and independent JSON metric recomputation. Failures retain raw
rows/logs/tracebacks; no automatic retry or relabelled completion. If failure
occurred before an output directory existed, preserve its small launch/process/
preflight/exit/log controls separately with a byte inventory. No new snapshots
or weights are produced, so the existing trained-checkpoint custody is unchanged.

Notify the human of exact instance, inventory, destination and verification
before an authorized compute Stop; independently confirm providerStopped.
Do not Destroy, cycle hosts or claim the stopped disk is permanent backup.

### Interpretation

On a caught failure, `partial-coverage.json` records evaluated versus planned
pairs/photos per checkpoint, observed corrections with a known same-pass
original, and each rule's available/missing/original-paired support. It contains
no complete-population accuracy. A forced kill may leave only raw JSONL/progress;
use those for explicitly incomplete accounting, never invent missing values.
If partial accounting itself fails, its separate error is retained without
hiding the original failure. A subset oracle is a lower bound for the full pool:
**do not stop this research direction for lack of opportunity on a partial run.**
Completed alternative corrections show possibility, not generalization.

Both populations were already exposed. Report source and disease support, not
only pooled accuracy. Repeated seeds are not independent photos. A rank reversal
can reflect numerical or model sensitivity; raw margin changes and correctness
effects must be shown. Joint-selector training and untouched confirmation remain
separate, conditional work. No automatic model promotion or demo prediction change.

Main is accountable; generated checks and self-review are not an independent
scientific review. Rubric: methodology, implementation, critical analysis and
reproducibility. [Frozen design](../superpowers/specs/2026-10-14-leaflab-crop-pair-screen-design.md).

---

## LEAFLAB_CROP_CONSISTENCY_RUN.md — Crop-supervised continuation — run guide

> Original path: `docs/research/LEAFLAB_CROP_CONSISTENCY_RUN.md`

## Crop-supervised continuation — run guide

Purpose: train a recognizer that handles crop variation, while keeping LeafLab's
normal whole-photo + two selected crops unchanged. This is a new training study,
not a repeat of the completed score/crop diagnostics.

### Fixed run

| Arm | Training presentations per photo | Loss |
| --- | --- | --- |
| A: continuation | Original pair twice | Supervised disease CE |
| B: crop_augmented | Original + sampled alternative | Supervised disease CE |
| C: crop_consistent | Same original + alternative as B | Supervised CE + 0.1 JS |

Three retained `equal_uniform` seeds: 17, 29, 43. Every arm restores its seed's
original checkpoint, then uses a fresh AdamW optimizer. One extra epoch over
580 Fit photos; effective batch 8; learning rate 0.0001; clip 1; no class weights.
Each arm: 73 updates, 580 photo events, 1,160 configurations, 3,480 complete-answer
sequences. Nine arms total. All arms use the same six-answer forward budget per
photo; C alone adds the consistency gradient. These defaults are prospective,
not tuned on the exposed development results.

Only the existing value adapters learn. The Qwen backbone and learned crop
scorer remain frozen. Alternative pairs are chosen by photo ID/seed/epoch from
the unchanged candidate pool, with no labels or oracle answers in the sampler.
The correct label supervises both configurations; consistency cannot replace it.
Three-disease normalized scores are loss inputs, not app confidence percentages.

### Before any paid run

Source preparation does not authorize Start or spending. Obtain a fresh explicit
training window/resource approval, then inspect the intended GPU identity and
available assets. Do not renew the expired diagnostic window or reuse its request.
Use an 80GB-class BF16 CUDA device and at least 10GiB working headroom; actual
six-sequence memory/throughput remains to be measured on this training path.

Prepared folder: `outputs/leaf_recognition/crop_consistency_20261014/prepared`.
`metadata/input-plan.json` maps only the 718 required photographs and three
retained adapter checkpoints to verified existing Mac custody. Masks, alternative
models, old diagnostic predictions and full public datasets are not required.
The scorer is already inside each retained checkpoint. Public Qwen weights are
separate pinned assets; reuse the Taiwan snapshot if it is still available.

To create a byte-only input transport from existing custody, without decoding:

```sh
PYTHONPATH="$LEAFLAB_REPO/src:$LEAFLAB_WORKTREE" "$LEAFLAB_PYTHON" -B -m experiments.leaf_crop_consistency.prepare \
  --repo "$LEAFLAB_REPO" \
  --transport-plan "$LEAFLAB_PREPARED/metadata/input-plan.json" \
  --output "$LEAFLAB_TRANSPORT"
```

These variables refer respectively to the existing primary repository, worktree,
generated-test Python, prepared folder and a new archive path. This command only
copies already-preserved bytes. Transfer only missing required payloads when the
remote host already has verified matching files; do not reacquire the dataset.
Never execute a real model or decode the archived photographs on the Mac.

### One Linux training command after authorization

Stage the source kit in a fresh directory and verify its inventory hash. Restore
the required inputs and retained parents, preserving exact paths and hashes.
The inactive `request-template.json` deliberately has `execute: false` and null
resource fields. Main fills a separate request with fresh instance/host/boot/GPU,
the approved original window, absolute research/compute deadlines, observed rate,
usage cap, staged kit inventory and absolute asset/output paths. Leave at least
20 minutes after research for verified off-instance preservation. Account for
bandwidth separately from the guard's conservative base-compute calculation.

From the extracted kit directory, using the host's existing compatible Python:

```sh
PYTHONPATH="$PWD/src:$PWD" python -u -B -m experiments.leaf_crop_consistency.release \
  --request /absolute/path/to/new-authorized-request.json
```

The supervisor owns an independent GNU timeout/process group. An exclusive
launch marker prevents duplicate release. It loads the backbone once, restores
each parent before each arm, records progress and retains failures without retry.
No downloads, Start, Stop or provider mutations are built into this command.
Run the supervisor detached only through the normal Main operator, retaining its
PID/birth and log; do not launch a second copy after an uncertain connection.

Inspect the real first sustained training cadence and projected remaining queue.
Do not silently change epochs, loss, seeds or conditions to make a deadline fit.
If an actual engineering failure occurs, preserve its traceback and partial
outputs; do not automatically repeat entered training.

### Outputs and interpretation

Each arm saves a new distinctly identified checkpoint, a training journal,
138 original-input greedy predictions, per-disease/source/role metrics, timing,
memory and parent provenance. The full report contains B−A, C−A and C−B deltas,
paired fixes/harms and all three seeds. Saved checkpoints receive a full tensor
readback on the GPU host; JSON metrics and file hashes can be audited on Mac:

```sh
PYTHONPATH="$PWD/src:$PWD" python -B -c \
  'from experiments.leaf_crop_consistency.run import audit_results; print(audit_results("/absolute/copied/run"))'
```

Require a clean supervisor exit and owned-process reaping as well as the result
audit. Back up the entire unique run, source kit, request, launch/process/exit
records and log to an inventoried Mac archive; verify every member size/hash/count.
Notify the instance, inventory, destination and readback outcome before a later
authorized exact compute Stop. Stopped disks are not the backup. Do not Delete.

Primary question: does C improve accuracy over matched A without reducing macro
recall across seeds? B−A tests crop diversity; C−B tests the extra consistency
term. If B helps and C adds no benefit, retain the simpler interpretation. Do not
claim a win against only the old checkpoint or choose a favorable seed.

The 138 photos are exposed development evidence, not independent confirmation.
No independent-photo cohort is admitted yet. A positive development candidate
still needs separately approved, provenance-checked independent photographs
before a confirmed-superiority claim. No automatic demo model promotion occurs.

---

## LEAFLAB_FROZEN_EVALUATION.md — Frozen Compact evaluation: engineering handoff

> Original path: `docs/research/LEAFLAB_FROZEN_EVALUATION.md`

## Frozen Compact evaluation: engineering handoff

15 October 2026. **Source package finished; fresh E1 data not admitted. Do not
start the GPU yet.** The evidence collector, one-shot native runner, release
guard and backup path are implemented/generated-tested. No real inference,
training, GPU action or demo change has occurred.

[Package directory](../../outputs/leaf_frozen_eval/preparation_20261015/README.md) ·
[Concrete data blocker](../../outputs/research_notes/2026-10-15_leaflab_fresh_evaluation_readiness.md).

### What is ready

- Compact: capture its actual ten input renderings, tensor identity, overview/
  detail/fused probabilities and prediction around one unchanged original call.
- Qwen A43: restore the retained continuation checkpoint for inference without
  changing its training provenance; capture actual three-view inputs, encoded
  tensor identities, generated tokens/text and original parser outcome.
- Both: record runtime and observed source-file identities; persist exclusive
  per-photo packets with every payload count/size/hash checked on readback.
- Analysis: accuracy, macro/per-class recall, source/disease confusion, false
  Early-blight predictions, all eight branch-correctness patterns, paired
  Compact/Qwen outcomes and the specified group-bootstrap intervals.
- Admission: reject exposed/overlapping identities, missing source–disease
  coverage, unpinned preparation, ambiguous grouping and C1 confirmation access.
  A valid metadata declaration is not independent proof of its factual claims.

The frozen Compact model does not return its internal attention tensor. The
collector explicitly records `not_exposed`; it does not recompute attention or
call it saliency. Existing model/renderer/default app source is unchanged.

### Implementation and commands

The additive package and tests are in the existing worktree:

`/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification/experiments/leaf_frozen_eval/`

Its modules are `protocol`, `preparation`, `collect`, `qwen`, `store`, `analysis`,
`run`, `native`, `release`, `kit` and `custody`. The standalone source archive
includes their actual local import closure and the original Compact provenance
dependencies: 106 payload files / 996,050 raw bytes; 265,106 compressed bytes.
SHA256 `9aa149d52514662014e574fafed34fa843605a304b9a3a5e61342bcfb837fe2e`.
Every archive member passed readback; eight isolated imports and compilation of
all 103 Python files succeeded without constructing models. This does not prove
native compatibility. The archive is explicitly `execution_released=false`.

From that worktree, use the existing Python and both source roots:

```sh
export PYTHONPATH=/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/src:/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification:/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification
/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -m experiments.leaf_frozen_eval.run --help
```

The metadata/audit CLI operations are `admit --manifest PATH --history PATH` (metadata
validation) and `audit --run DIRECTORY` (saved evidence readback/recomputation).
Neither starts inference. `evaluate_generated` rejects real cohorts; its fixture
decoder is not the real-image execution path. Collectors operate on exclusively
owned already-loaded evaluation objects, never a live app/shared model.

`collect_compact(model, metadata, image)` and `collect_qwen(recognizer, image)`
return packets; `write_packet(directory, packet)` publishes them once and
`read_packet(directory)` validates them. The new native integrator authenticates
the sealed source, cohort/history/admission, actual preparation and retained
checkpoint assets before inference. It constructs each frozen model once and
evaluates every manifest photo once per model, joining labels afterward. The
collector's observed files are not a replacement for the full release inventory.

### Inactive native run route

Only after actual E1 admission and fresh human resource authority, on Linux:

1. Read back/extract the source archive and retain its inventory SHA256
   `8df86c6b7acf2ac5eb6d56b99d969b0dd538114141fd56fa89de316189624e31`.
2. Stage the five small retained files following `retained-assets.json` in the
   package directory: 7,690,253 bytes, all checked as bytes on this Mac. Keep the
   four Compact paths; restore only the named A43 archive member as `a43.pt`.
   No checkpoint was loaded locally. The 14 public Qwen base files remain a
   separate pinned offline snapshot; they are not duplicated in this package.
3. Admit the data root containing `manifest.json`, `history.json`,
   `admission.json`, `population-evidence.json`, `history-evidence.json`,
   `preparation-mapping.json` and the referenced originals/prepared JPEGs.
   Mapping is an ordered list of `{image_id, receipt}` from `prepare_bytes` under
   the pinned runtime; its raw bytes use `protocol.json_bytes`. The native
   preflight regenerates and verifies it. An `admitted` string is not proof.
4. Check actual Python3.11.15, torch2.9.1+cu128, torchvision0.24.1+cu128,
   transformers5.19.0, Pillow12.2.0, numpy1.26.4 and CUDA BF16 compatibility.
   Compact remains CPU FP32/two threads; Qwen keeps the retained BF16/FP32-patch
   path, four threads, TF32 off. No fallback, quantization or model substitution.
5. Fill a **new** `request-template.json`: actual container/host/boot/GPU identity,
   raw metadata pins, absolute paths, original resource clock, finite approved
   spending/window and at least 20 minutes for preservation. The supplied
   template has `execute=false` and no authority; do not reuse old GPU windows.

The future, separately authorized commands are:

```sh
# KIT and REQUEST are the actual admitted Linux paths, not values supplied here.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$KIT/src:$KIT" python -B -m experiments.leaf_frozen_eval.release --request "$REQUEST"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$KIT/src:$KIT" python -B -m experiments.leaf_frozen_eval.run audit --run "$RUN"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$KIT/src:$KIT" python -B -m experiments.leaf_frozen_eval.custody preserve --run "$RUN" --inputs "$DATA" --kit "$KIT" --assets "$ASSETS" --output "$ARCHIVE"
```

The launcher owns one process group under an independent absolute-deadline GNU
timeout. It records actual process identity and success/failure, cannot reuse
its launch marker, and never retries. Preflight failure logs are preservable
even before the output directory exists. Incomplete results remain incomplete.
No launcher starts/stops a provider instance or downloads assets.

Use narrow input/asset directories: the five retained assets, not public base
weights. The conservative prospective backup bound and actual archive are
limited to 1GiB; this is a guard, not an actual inventory or fresh storage approval.
Copy only inventoried unique inputs/results/source/control files after the run;
on Mac, run the byte-only `custody verify --archive PATH` and verify every count,
size and hash. Notify exact inventory/destination/readback before the separately
authorized single compute Stop. Retain failures and check reaping/provider state.

### Preprocessing gap resolved in source

The archived `tomato_study.data.prepare_cohort` and `partial_annotations.letterbox`
match their retained kit manifest. The photo path is EXIF orientation → RGB →
Lanczos resize into a centered black 448×448 canvas → JPEG quality95/subsampling0.
The new photo-only helper matches the archived producer byte-for-byte across
eight generated EXIF cases under the current Pillow/JPEG runtime. This is not
a replay of real historical inputs or proof of cross-runtime JPEG equivalence;
future actual preparation must retain runtime versions, geometry and byte pins.

### What remains before execution

1. Admit a finite fresh E1 population: lawful sources, labels, source/class/group
   support, sampling/precision rationale, exposure/duplicate checks and prepared
   input receipts. Do not use the old138 as fresh evidence or open C1.
2. Bind actual admitted metadata/preparation and the five retained assets to the
   sealed source package. Native compatibility remains unmeasured; no automatic retries.
3. Obtain explicit current resource authority, then run/audit/preserve. No GPU
   needs to sit idle while the preceding items are unfinished.

Verification:108 generated/affected tests passed in4.33s for this package.
Main self-review only,
not independent reviewer approval. Test fixtures are not accuracy results.
This implements the [approved specification](../superpowers/specs/2026-10-15-leaflab-frozen-evaluation-design.md)
without selecting a new recognition method or promoting a model.

---

## LEAFLAB_FLOWERS102_RUN.md — Flowers 102 — initial GPU run

> Original path: `docs/research/LEAFLAB_FLOWERS102_RUN.md`

## Flowers 102 — initial GPU run

**15 October: this initial run is complete; do not relaunch it.** All six fits
and the remote tensor/metric audit passed. Mean validation accuracy: full
Compact87.12%, overview-only82.09%, with Compact ahead in all three seeds.
[Actual execution, results and custody status](../../outputs/research_notes/2026-10-15_leaflab_flowers102_execution.md).
The instructions below describe the original package, not renewed run authority.

**Purpose:** establish the full Compact baseline on the new main benchmark,
with an overview-only ablation. No refinement, Qwen training, final test or
tomato demo change is included in this first run.

Official splits: 1,020 train / 1,020 validation / 6,149 test, 102 categories.
Only train and validation enter the run package. Three seeds, twenty epochs;
same ImageNet initialization, train images, optimizer settings and update count.
Full Compact sees one overview and nine fixed detail tiles; the ablation sees
the overview. Their compute is measured separately, not claimed equal.

The complete portable commands and runtime/backup rules are in
[RUN_GUIDE.md](/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification/experiments/flowers102/RUN_GUIDE.md).
Current physical data/package verification and archive identity are recorded in
[the preparation checkpoint](../../outputs/research_notes/2026-10-15_leaflab_flowers102_preparation.md).

Any future GPU phase requires a fresh explicit bounded resource decision, actual host
identity and compatible CUDA environment. Use the included one-shot launcher;
do not start paid compute while data preparation is incomplete. Final validation
results may guide one refinement and its matched control; they do not prove a
contribution in advance. The official test phase remains separately closed.
