# Controlled leaf refinement

This separate package implements the approved A-041 DINOv2 spatial-moment study.
It does not replace the accepted `leaf_reference` producer or current deployment.
The local implementation passed its
[combined independent review](../../outputs/research_notes/2026-09-24_substantive_refinement_implementation_review.md)
with no outstanding findings: 246 integrated tests passed, with the existing
workflow separately regression-tested. Generated tests and an initialized-head
CPU benchmark are not a new accuracy result or permission to start an experiment.
The subsequent authorized local campaign is now complete: nine source fits,
a valid **no-go**, and no final-model or external-comparison phase. See
[actual execution evidence](../../outputs/research_notes/2026-09-24_substantive_refinement_local_run.md).

On the same 580 source-held images, the new candidate achieved 524/580 (90.34%)
versus the existing method's 535/580 (92.24%). It was better than the new plain
control, but did not satisfy the pre-set improvement and per-cell safeguards.
The existing model remains selected; this is not an accuracy improvement.

## Model

One frozen original no-register DINOv2 ViT-S/14, EXIF-oriented RGB resized directly
to 280×280. Use 384-dimensional CLS and 400 patch tokens. P uses CLS/mean; A adds a
32-dimensional projection and squared mean; M substitutes regional population
variance. The three-class head has 2,307 (P) or 13,635 (A/M) trainable parameters.
A/M share initialization and samples. This is our controlled adaptation of
established methods, not a new foundation model or invention of second-order
pooling. Patch tokens are contextual features, not lesion masks.

Only `early_blight`, `late_blight`, `leaf_mold`; no validated healthy/unknown
classifier. No calibrated confidence or treatment recommendation.

## Developer checks

From the project root, using the existing explicit Python 3.11 environment:

```bash
python3 project.py refinement
python3 project.py test-refinement
```

The first command checks presence only and starts no model or network operation.
The second runs the new packages' generated tests plus root command tests; it
does not run scientific experiments. `python3 project.py demo` still runs the
accepted old CPU model, not a randomly initialized new head.

Public original encoder is retained once at
`outputs/leaf_refinement/assets/dinov2_vits14/`. Its admission record pins original
source, weights and license; the runtime never downloads or installs dependencies.
Source remains attributed to Meta under the retained Apache 2.0 license. Exact
acquisition details are in that directory's `ACQUISITION.md`.

## Measured engineering feasibility

Retained receipt:
`outputs/leaf_refinement/readiness_20260924/cpu_feasibility.json`.
This actual laptop CPU 2-thread/FP32 check used 12 predetermined source-training
images and their central-half crops; 3 warmups/20 calls per case. Worst per-image p95
was 68.1 ms (P), 62.4 ms (A), 43.3 ms (M); process peak RSS 504,758,272 bytes. These are
initialized-head engineering numbers, not trained accuracy, full-browser latency,
field performance or a comparison between statistically matched timings.

The explicit engineering benchmark command is below. Do not rerun unchanged
evidence routinely; it intentionally refuses to overwrite a prior receipt.

```bash
.worktrees/qwen-paired/.venv/bin/python -B -m experiments.leaf_refinement.readiness \
  --admission outputs/leaf_refinement/assets/dinov2_vits14/admission.json \
  --source-manifest outputs/leaf_reference/deployment_20260924/provenance/source.json \
  --image-root outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2 \
  --output outputs/leaf_refinement/readiness_20260924/cpu_feasibility.json
```

## Scientific boundaries

580 train/138 exposed validation/940 exposed comparison and original group folds fixed.
50 terminal epochs, balanced source/class/group batches, no held/target fitting,
no hyperparameter sweep. Prospective exact source gates decide 9/12/15 total head fits
and 0/2,820/5,640 comparison predictions. Scientific failure is preserved, not repaired
by changing thresholds. No-go retains the accepted old model. Final trained states
must pass their own deployment check; the initialized benchmark does not grant it.

The controlling [spec](../../docs/superpowers/specs/2026-09-24-substantive-leaf-refinement-design.md)
and [implementation plan](../../docs/superpowers/plans/2026-09-24-substantive-leaf-refinement.md)
define all gates. New scientific execution requires an accepted complete package
and bounded execution/resource decision. No GPU or paid API is started by this
README or by importing this package.

Keep one shared encoder and regenerate one identity-bound feature cache if needed.
Do not duplicate base weights per head, export optimizer state or back up regenerable
feature caches. Preserve negative evidence and reproducibility records.

## Prepared execution and deployment

Authenticated small incumbent/source records are retained at
`outputs/leaf_refinement/prepared_20260924/`; their preparation receipt identifies
the eight selected original archive members. These are metadata and existing
source-held predictions, not new fits or target predictions. Images and weights
remain at their existing canonical locations.

The finite runner has explicit separate entry points:

```bash
python3 project.py check-refinement --config /absolute/run.json --config-sha256 EXACT_SHA256
python3 project.py run-refinement --config /absolute/run.json --config-sha256 EXACT_SHA256
```

`check-refinement` authenticates metadata without loading models, reading images
or starting a process. `run-refinement` is scientific execution, not a readiness
check: it requires the complete pinned configuration and an explicit original
clock, deadline, phase bounds and cumulative budget. The implementation milestone
created neither an execution configuration nor a rental. Its subsequent authorized
local execution used `outputs/leaf_refinement/study_20260924/run.json` and its
recorded original two-hour clock; do not reuse or reset that completed run's clock
for another experiment. The exact closed schema and resume/watchdog behavior are documented in the
[C implementation handoff](../../outputs/research_notes/2026-09-24_substantive_refinement_implementation_member_c.md).

After a successful source-gated campaign, `deployment.prepare_deployment` builds
the training-only reference bank from the retained source cache and checks the
primary trained head. Its final CPU measurements call the actual interactive
session, including decoding, previews, provenance and reference retrieval. A
failed check cannot publish a deployment manifest. The separately pinned manifest
then enables:

```bash
python3 project.py inspect --manifest /absolute/deployment.json --manifest-sha256 EXACT_SHA256 --port 8769
```

This does not change the old `demo` command. There is currently no new trained
deployment manifest; the generated browser walkthrough is software evidence only.
