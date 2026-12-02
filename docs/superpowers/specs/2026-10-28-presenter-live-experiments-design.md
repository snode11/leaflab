# Presenter workbench: actual input experiments

## Authority and choice

The user accepted the external workbench's direction but rejected stretching
six saved reveals into a five-minute demonstration. Main proposed real Tomato
crop submission and actual A/B Flowers inference using existing models; the user
then explicitly authorized Main to solve it. This is the approved bounded
design, not a request for another approval cycle or a wholesale redesign.

Keep the expert's ivory/forest/lilac/terracotta desktop composition. Do not
replace existing app entry points, user browser tabs, workspaces or saved results.
No new training, teacher extraction, model/data download, GPU/provider action,
external upload, dependency installation or automatic Git publication.

Alternatives considered: padding the replay does not add capability; asking a
new expert would delay an integration the existing runtime can support. Adopt
the working presenter front end and extend only its real-input operations.

## Behavior

Tomato opens first. Native readiness is checked without loading a model. The
presenter explicitly runs the original photograph, draws/moves a crop on that
same original, and submits the oriented integer pixel bounds to the unchanged
`/api/demo/tomato-experiments` endpoint. The original result remains pinned;
the completed crop's image, all three scores and label are compared with it.
A draft has no prediction. Changing a region does not invent/reuse a result.
Own JPEG/PNG/WebP input is supported using the existing admitted model.

Flowers sends one exact photograph to `/api/demo/flower-guides` and displays the
real A17/B17 responses together. The teacher and optimizer never execute. A
different candidate does not inherit the previous case's scores. Keep the
known correction and regression and complete study available; sampled cases
are disclosed as selected demonstrations, not a new benchmark.

When the actual native service is ready, the primary actions run it. Saved
replay is an explicit, visible alternative, never the automatic result of a
failed live command. The existing offline route remains useful. The same
serial client retains one known command ID through uncertainty; recovery is
GET-only. An old completion cannot replace a newer candidate. No duplicate POST.
Pending/error UI holds a clearly labelled previous completed result and input.

Scores stay uncalibrated and closed-set. Crop truth is unknown; the original
source reference is not a verified crop diagnosis. Own photos receive no
automatic reference/correctness label. Existing 6,149-photo Flowers metrics,
all gains/harms and negative findings remain unchanged and separate from demos.

## Implementation boundaries

- Front end: adopt only authored text code under `apps/presenter/`; use vanilla
  JavaScript, existing fonts/CSS and Node's built-in test runner. Asset/data
  bundle stays private, outside Git, under its byte/SHA manifest.
- Backend: additive optional `/presenter/` mount in the existing native Handler,
  configured by absolute `LEAFLAB_PRESENTER_ROOT`. It issues the original private
  session cookie at the new entry and preserves exact Host/Origin/API policy.
  No changes to scientific engines or native inference endpoint contracts.
- Main stages a bounded private live-preview bundle and a fresh private server
  workspace. Reuse the canonical existing Python environment and model assets;
  no copying weights. Existing native app and review preview stay untouched.
- Main alone executes real CPU/browser checks. Existing A owns mount/generated
  backend tests; existing B owns the presenter client/generated front-end tests.
  Existing C performs one combined review after stabilization. No replacements.

## Acceptance

Generated tests precede implementation for new geometry/session/mount behavior.
Require pointer-to-oriented-pixel mapping, minimum32×32/bounds rejection,
candidate/result separation, stale completion handling, serial ownership,
explicit replay fallback, known-ID recovery and mounted entry/authentication.

Main must then operate the actual browser against actual CPU models: original
Tomato, a freely chosen crop, an adjusted crop, Flowers correction and
regression, one own-file path, evidence return and exported binding. Verify
request/input/model identities, actual crop pixels, all score vectors, owned
worker closure, no teacher/training and no duplicate native submissions.
Test keyboard/motion/two desktop sizes and failures in the same test workspace.
Do not call generated stubs real inference. Physical projection and human timed
rehearsal remain separate. Five minutes is a useful investigation budget, not
an enforced wait or a guaranteed human duration.

## Remaining limits

The incoming local ZIP lacks its final directory, although all131 presenter
files and113 source assets were checked. Reuse those verified members and our
canonical retained records; do not claim complete upstream ZIP custody or
silently invent its missing source/tools. New app production must be independently
verifiable. Keep this review limitation in the handoff.
