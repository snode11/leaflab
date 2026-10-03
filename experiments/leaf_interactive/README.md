# Local leaf inspection

Separate interactive research software for the approved three-label task:
`early_blight`, `late_blight`, `leaf_mold`, in that order. This package does not
train, download, select or automatically load a model. Importing it starts no
server or ML runtime. The accepted existing production demo remains unchanged.

**Routes are explicit:** the incumbent route below uses the previously accepted
cross_source seed20260926 classifier. The original DINO classifier route remains
separate and still requires its own successful source gates; a failed DINO head
is never substituted. Main owns actual preparation, CPU/browser acceptance and
the combined review. Generated tests alone are not a real-demo completion claim.

## Accepted incumbent: prepare and launch

The classifier is the original ten-view MobileNetV3-Small overview/detail model.
Its accepted checkpoint is `cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad`,
selected in the authenticated 24 September selection record. Original
`deployment_app.predict_image` performs the forward and equal probability fusion;
this package does not recreate or change that prediction rule.

References use **a separate original frozen DINOv2 encoder**, solely for the
768-dimensional illustrative embedding. It is not the classifier's representation
or a causal explanation. No DINO disease head is loaded. The encoder, original
checkpoint, source images and source feature cache remain in their canonical
locations, referenced rather than copied.

Set the following shell variables to the existing admitted absolute paths:
`SELECTION`, `CHECKPOINT`, `SOURCE_MANIFEST`, `IMAGE_ROOT`, `DINO_ADMISSION`,
`FEATURE_CACHE`, and a **fresh** `INCUMBENT_OUTPUT` directory. Preparation is an
explicit Main operation, not an import or server-start side effect:

```sh
PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python -m experiments.leaf_interactive.incumbent \
  --selection-path "$SELECTION" --checkpoint-path "$CHECKPOINT" \
  --source-manifest "$SOURCE_MANIFEST" --image-root "$IMAGE_ROOT" \
  --dino-admission "$DINO_ADMISSION" --cache-root "$FEATURE_CACHE" \
  --output-root "$INCUMBENT_OUTPUT"
```

This reads exactly 580 existing training-cache entries and writes only
`references.json` and, last, `manifest.json`. Missing/corrupt cache refuses: no
extraction, fit, download or fallback. It authenticates the selected checkpoint,
receipt, selection, source and DINO asset, but does not construct a model or open
source pixels. Existing output directories refuse. Preserve the printed
`manifest_path` and external `manifest_sha256` in the integration receipt, then:

```sh
PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python -m experiments.leaf_interactive.incumbent_launch \
  --manifest "$INCUMBENT_MANIFEST" --manifest-sha256 "$INCUMBENT_MANIFEST_SHA256" --port 8769
```

The hash is the preparation receipt's expected hash, not a silently recomputed
replacement for altered manifest bytes. Startup checks pins before constructing
the exact classifier and feature-only retrieval encoder; CPU uses two threads.
No generated/engineering bypass. Occupied ports refuse; no existing demo is
stopped. Root `project.py investigate` integration belongs to Main.

For bounded engineering measurement, the same production boundary is
`incumbent_launch.load_runtime(manifest_path, *, expected_sha256)`, returning
`(session, reference_loader)`. It performs no predictions by itself. Measure outer
`session.upload(encoded)` plus `session.predict_baseline(new_upload_id)` for the
automatic product path, including view previews/hashes and retrieval. A fresh
upload per repetition prevents idempotent baseline reuse. For each focus timing,
use a fresh baseline/session and the specified central box; do not bypass the
two-attempt cap. `session.adapter.predict`, `session.adapter.reference_features`
and `session.bank.query` expose separately reportable components.

## Original DINO classifier composition (preserved)

Main's launcher supplies authenticated paths and receipt-derived digests, then
composes the existing interfaces in this order. This is an integration example,
not a standalone scientific runtime launcher:

```python
from experiments.leaf_refinement.runtime import load_predictor
from experiments.leaf_interactive.adapter import ModelAdapter
from experiments.leaf_interactive.references import load_reference_bank
from experiments.leaf_interactive.session import Session
from experiments.leaf_interactive.app import make_server

# Values below come from the launcher's admitted runtime/source/index receipts.
predictor = load_predictor(admission_path, head_dir, allow_engineering=False)
description = predictor.describe()
bank = load_reference_bank(
    source_manifest, index_path,
    source_sha256=admitted_source_sha256,
    index_sha256=admitted_index_sha256,
    encoder_identity=description['model_identity']['encoder'],
    preprocess_identity=description['preprocess_identity'],
)
session = Session(ModelAdapter(predictor), bank)
server = make_server(session, port=8769, reference_loader=resolve_reference_bytes)
# The launcher owns serve_forever(), shutdown() and server_close().
```

The narrow module launcher accepts only an explicit deployment manifest and an
external expected SHA-256. After Main admits a deployment, set
`DEPLOYMENT_MANIFEST` to its absolute manifest path and
`DEPLOYMENT_MANIFEST_SHA256` to the digest retained in the preparation receipt:

```sh
PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python -m experiments.leaf_interactive.launch \
  --manifest "$DEPLOYMENT_MANIFEST" \
  --manifest-sha256 "$DEPLOYMENT_MANIFEST_SHA256" --port 8769
```

`--help` imports no model runtime and binds no socket. `build_server(manifest_path,
manifest_sha256, *, port=8769)` refuses an occupied loopback port before model
imports, calls A's `validate_deployment(..., expected_sha256=...)` before loading,
joins the admitted bank/source, sets two CPU threads and loads the exact selected
trained head with `allow_engineering=False`. Loaded model/encoder/preprocessing
identities must match. The final server bind also refuses a port race; it never
takes over another service. There is no caller boolean to bypass deployment
verification and no generated mode in this launcher. Availability of this module
is not evidence that a trained deployment has been prepared or admitted.

`resolve_reference_bytes(opaque_image_id) -> bytes` must resolve only admitted
training members through safe local paths. The app checks returned bytes against
the bank's exact image SHA-256 before display. Never accept a browser filesystem
path. Expected manifest/index hashes must come from admitted receipts, not from
the supplied files themselves. No missing-bank or model-load failure may trigger
a generated/untrained fallback. `Session(adapter)` without a bank is supported
but visibly incomplete.

`ModelAdapter` expects A's duck-typed `describe()`,
`predict(oriented_rgb, *, mode='automatic', focus_box=None)` and
`reference_features(oriented_rgb)` methods. It checks versioned identities,
CPU/FP32, exact ordered labels, finite normalized scores, matching argmax and
timing. An `engineering_only` value other than exactly `False` is refused.
The local Python caller remains trusted; dependency injection is not a sandbox.

## Session and image semantics

- `upload(base64_image, *, known_group=None)` returns a fresh opaque upload ID
  and in-memory previews. The HTTP route accepts only `image`; a known group can
  come only from a trusted local resolver, never a browser assertion.
- `predict_baseline(upload_id)` creates an immutable automatic result. Reuse is
  idempotent. All three scores remain visible and uncalibrated.
- `predict_focus(upload_id, parent_event_id, box)` requires the latest event ID.
  `box` is `[left, top, right, bottom]` normalized on the oriented original.
  The full original and box go to the same predictor: floor left/top, ceil
  right/bottom, then the explicitly identified classifier recipe. For DINO that
  is one 280×280 view; for the incumbent it is the original overview plus nine
  fixed 224×224 views. The preview uses those same bounds and all actual views.
  Focus is a new image, **not whole-plus-focus fusion**.
- At most two focus attempts, including failures. Finite rejected coordinates
  are retained. `undo(upload_id)` adds history and restores baseline display;
  it neither removes attempts nor replenishes the budget.
- `reset()` invalidates previous uploads and late completions. One inference
  worker remains held through result publication. `export_record()` returns a
  copy containing all attempts, not the highest-confidence attempt.

Decode accepts a single JPEG/PNG/WebP frame, at most 8 MiB and 20 MP, with each
dimension at least 32 pixels. EXIF orientation is applied once; a fresh RGB image
drops metadata. Per-view square resizing may distort aspect ratio. A crop can be
smaller than the original upload minimum. Ten-view incumbent inputs and their
normalized float32 tensor hashes are not represented as a fictitious single280
input; per-view recipe, geometry, RGB hash and dimensions are exported.

## Reference bank

The file loader joins exactly the admitted 580 training images to an index with
these fields and no extra fields:

```text
schema_version: 1
source_manifest_sha256: <receipt-bound source digest>
encoder_identity: <exact predictor encoder identity>
preprocess_identity: <exact predictor preprocessing identity>
embedding_recipe: normalized-cls-and-mean-patch-v1
embeddings: {<training image_id>: <768 finite values>, ...}
```

Labels, source, group and image hashes come from the authenticated source manifest,
not index-supplied labels. The fixed embedding is the normalized concatenation of
normalized CLS and normalized mean normalized-patch features, independent of the
head. Retrieval uses cosine, image-ID tie breaks and one example per group: two
predicted-class matches and one for each other class. Known query groups and exact
copies are excluded; an exact copy also identifies its whole bank group. Unknown
upload group membership cannot otherwise be established.

References are illustrations, not causal explanations, lesion masks or proof of
disease. Hiding/reordering cards cannot change the baseline. Corrupt, missing or
insufficient references visibly mark an incomplete workflow.

## Local privacy and transport

`make_server(session, *, host='127.0.0.1', port=8769, generated_test=False,
reference_loader=None)` binds loopback only. Exact host/origin and per-server
token checks protect POST routes; request bodies are bounded to 12 MiB, socket
timeout is five seconds, and routes/fields are closed. No request content logging,
public hosting, arbitrary upload paths or external services. Responses are
no-store with restrictive browser content policy.

Uploaded pixels remain in process memory. Explicit JSON export includes input
hash, identities, transforms, references and complete history, but not photographs,
original filenames, EXIF/GPS or local paths. Input previews are separate from the
export. Reset clears the server session; downloaded exports remain user-owned.

Export provenance also includes oriented RGB dimensions and pixel SHA-256; each
prediction event binds that original identity/upload ID. Valid focus records its
integer crop bounds and crop pixel SHA-256, plus every actual RGB input
SHA-256 before normalization. Hashes use row-major uint8 RGB bytes; dimensions
are recorded separately. Invalid crops retain their rejected finite box but have
no fabricated crop/input hashes. UTC event start and monotonic duration are
retained for successes, failures and undo. These durations cover session work
(including retrieval where performed), unlike the predictor-only timing.
`user_assisted` and `not_an_automatic_benchmark_result` become true when reference
matches or any focus attempt occur, remain true through undo, and reset only with
the session. The immutable baseline itself is not rewritten by those flags.

## Generated verification only

From the repository root, using the existing environment without installation:

```sh
PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python -m pytest tests/leaf_interactive -q -p no:cacheprovider
```

For the explicitly generated browser fixture:

```sh
PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 .worktrees/qwen-paired/.venv/bin/python tests/leaf_interactive/test_app.py
```

This tests-only launcher binds `http://127.0.0.1:8770` or refuses if occupied. It
prints a temporary generated upload PNG path. The banner says **GENERATED TEST**;
scores, disagreement and drawn reference images are fixtures, not scientific
predictions. Stop that process with Ctrl-C when its walkthrough is complete.
There is no equivalent generated prediction mode in the production package.
HTTP exports carry `generated_test: true` and
`evidence_status: "generated fixture; no scientific predictions"` for this
fixture, so the downloaded record remains self-identifying outside the page.
Non-generated servers export `generated_test: false` and the research/non-clinical
status. This annotation does not relax the adapter's trained-predictor requirement.

Main reported a successful generated browser walkthrough of upload, baseline,
all scores, four reference cards, failed/successful focus, disagreement, two-attempt
limit, undo, reset and export-click without console errors. At 390 px, document
and body widths were both 390 px. Main also confirmed the downloaded JSON retained
baseline and both failed/successful focus attempts, and malformed-to-valid upload
recovery succeeded without reset. The subsequently added generated-export marker
has automated coverage and Main verified the corrected downloaded record carries
`generated_test: true` and explicit no-scientific-predictions status with no private
pixel/filename/EXIF/GPS/path keys. The generated QA server was then stopped at
Main's request. See the dated
[Member B handoff](../../outputs/research_notes/2026-09-24_substantive_refinement_implementation_member_b.md).

## Limits and ownership

No healthy/unknown detection, calibrated confidence, treatment advice, field
validation or human-assisted accuracy claim. Focus outcomes are separate from
automatic accuracy. Reference retrieval latency and trained-model deployment
readiness need their own actual evidence; generated tests do not establish them.

Member B owns this package/tests, A owns the predictor, and Main owns admission,
startup and integration. Rubric impact is reproducibility, usable software and
honest interpretation. The controlling sources are the approved
[design](../../docs/superpowers/specs/2026-09-24-substantive-leaf-refinement-design.md)
and [plan](../../docs/superpowers/plans/2026-09-24-substantive-leaf-refinement.md).
