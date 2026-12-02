# A-093 — connected Tomato and Flowers Field Guide

## Authority and purpose

The user approved Main's recommendation to connect the existing frozen A/B
models to an image-to-guide interaction. The subsequent corrected two-task
expert package explicitly retains Tomato first and Flowers alongside it; Main
may choose the integration. This is implementation authority, not authority for
new training, rentals, public publication or replacement of research outcomes.

One desktop workspace asks a useful question, accepts a real photograph and
returns actual model labels, uncalibrated scores and appropriately labelled
visual references. Tomato and Flowers are permanently visible task choices.
Keep the existing ivory/green/lilac Flowers visual language. Existing research,
teaching tools, saved results, observation notes and old URLs remain available.

## Chosen approach

Implement in the existing React app and authenticated loopback Python server.
Use a new field-guide route rather than replacing an existing saved-result
route. A fresh entry opens Tomato Field Guide; explicit prior links are retained.
The expert's selected photographs provide labelled example inputs, not hardcoded
answers for the live action. Saved replay is separately labelled and never a
fallback for failed inference. Do not copy the standalone prototype or start a
second product.

Tomato uses the existing exact Compact inference endpoint. Flowers uses a new
bounded paired endpoint, which executes A/17 and B/17 sequentially on identical
uploaded bytes. Original checkpoints, constructor flags, preprocessing, class
order and fusion remain unchanged. Both returned labels and score vectors must
come from those two actual forwards. They are not inferred from correctness
flags, copied from dataset labels or fitted during this task. The DINO teacher
is not loaded. CPU inference remains distinct from the historical CUDA study.

## Server interfaces

- Existing `/api/demo/jobs`: Tomato request/recovery contract is unchanged.
- `GET /api/demo/flower-guides/readiness`: schema
  `leaflab_flower_guide_readiness_v1`, boolean `ready`, readable `reason`, and
  `models` containing exact A/B model identities. Presence is not parity proof.
- `POST /api/demo/flower-guides`: closed body `command_id`, `data_base64`.
  Response is the existing queued job envelope (`id`, `task_id`, `status`).
- `GET /api/demo/flower-guides/<command_id>`: recover that same job without a
  repeat forward. Existing job limits, serial ownership, child timeout and
  closure/cancellation apply across Tomato, Flowers and crop requests.
- Completed paired result: schema `leaflab_flower_guide_v1`, origin
  `live_inference`, `request_id`, `task_id: flowers`, `input`, `models: {A, B}`
  (each a full `leaflab_demo_prediction_v1`), `execution` (2 student forwards,
  0 teacher/controller), and measured `timing`. Both nested inputs and request
  identities must agree. A has ordinary/17/epoch15 and its pinned checkpoint;
  B remains view_matched/17/epoch20 and its existing pin.
- `GET /api/demo/field-guide/catalog`: compact task/class/example/reference
  metadata. `GET /api/demo/field-guide/images/<id>` returns only a manifest-bound
  image. Main owns this asset service and provides its exact client type before
  frontend binding. No arbitrary filesystem path, remote fetch or model path
  is accepted from HTTP.

## Client behavior

The photograph stays the visual anchor. Choose a supplied example, drop an
image or use the file chooser; one primary action runs the selected task.
Task switches preserve each task's chosen input and completed result. A fresh
request makes prior output explicitly previous; late responses cannot be shown
under a different image/task. Failure retains the last completed result with
clear status, without substituting a saved answer. Uncertain submissions offer
recovery of their exact known ID, not automatic re-submission.

Flowers shows ordinary A and matched-view B on the same image, their real top
labels and score differences, and an expandable complete 102-class comparison.
Known dataset reference labels appear only on exact verified example IDs;
uploaded photographs do not acquire invented ground truth or correctness flags.
Catalogue references are training examples selected by class, not similarity
search, model attention or explanations of its decision. Missing reference
assets remain explicitly unavailable rather than wrong-class substitutions.

Use short result/reference reveal and selection effects; do not animate numeric
counting, fake scanning, attention, training or latency. Reduced motion produces
the same state immediately. Native button keys must work; global Space must
not steal activation. Preserve focus on returns and accessible status messages.
Export includes exact input/model/request identities, scores, origin and limits.

## Scientific and storage boundaries

Tomato's historical 133/138 vs121/138 and public 5/10 remain separate, qualified
populations. Its scores are not medical certainty or reliable unknown rejection.
Flowers' 86.82%→91.21% mean macro recall belongs to the complete benchmark,
not an uploaded photograph, Tomato or a new CPU evaluation. Retain regressions,
all-class access and negative findings; this interface introduces no new gain.

Reuse canonical weights and compatible runtime; no model copies, downloads or
full experiment extraction. Asset admission records source/hash/rights/split;
new small image material stays outside Git. Preserve the static 10MiB cap by
removing redundant compiled payloads or serving bounded data through existing
API patterns, never by silently lifting the cap. Preflight passed for16MiB of
initial source/build/image writes; increase the honest estimate before any
larger acquisition. Preserve original user tabs, unsaved notes and runtime.

## Ownership and acceptance

Main owns integration, routing, asset admission, native checks and browser QA.
Registered A owns paired runtime/service; registered B owns the focused client
surface. Registered C provides one proportional combined independent review
after stabilization. No replacement team or remote/provider assignment.

Require test-first contract/race/failure/keyboard regressions; preserve existing
tests; verify actual A/B inference and same-input identity; compare retained
native predictions on admitted examples within the existing tolerance. Test
Tomato-first, both task switches, supplied and newly chosen images, known
failure, reference comparison, request recovery, exports, old research/notes
return and reduced motion in a fresh browser workspace. Final served assets
must match the built manifest. Do not claim human comprehension, projector
rehearsal, botanical field validity or scientific approval from internal checks.

Affected rubric: working application, method communication, evaluation integrity,
reproducibility and presentation. Final QA records evidence, limitations, changed
files and remaining handoff; no automatic Git push or new training follows.
