# Live presenter integration

The current presenter is an additive `/presenter/` route, not a replacement for
the existing LeafLab app or its saved work. Its code is in `apps/presenter/`.
Its image/data/evidence bundle and private server workspace remain outside Git.

## What actually executes

- Tomato: existing frozen three-category Compact model. Original and free
  oriented-pixel crops use `/api/demo/tomato-experiments`.
- Flowers: the pinned A17 and B17 students run sequentially on exactly the same
  image through `/api/demo/flower-guides`. No teacher or optimizer executes.
- CPU float32, two Torch threads per admitted child, serial inference. No GPU,
  new training, model download or scientific protocol changes are required.
- Saved replay is an explicit separate mode. A failed live run never turns into
  an apparently successful saved result.

JPEG, PNG and WebP inputs are limited to 8 MiB. Crop bounds refer to the oriented
original pixels and must be at least 32 × 32. A session accepts at most sixteen
commands; known-ID recovery uses GET, not a new submission. Export results
before closing the local server. Runtime limits do not justify fabricated data.

## Existing local prerequisites

Reuse the approved `demo-assets.json` registry and the pinned Tomato/A17/B17
weights in the canonical project. Do not copy models into `apps/presenter`, Git
or this private UI bundle. Readiness is metadata-only; an actual successful
model load/run is a separate check. A teammate without the approved weights can
use explicitly labelled replay, not pretend that inference has been installed.

Use the already configured project Python environment with Torch, torchvision,
NumPy and Pillow. Do not install another environment or silently download
weights. The UI itself has no build step or additional JavaScript dependency.

## Reproducible UI admission

`tools/presenter/stage_presenter_live.py` validates the source presenter manifest, adopts
the reviewed source under `apps/presenter`, verifies the bound retained evidence,
and creates an independent SHA/size manifest plus a staging receipt. It refuses
an existing destination, symlinks, source drift, serialized models and arrays.
The source package is not modified. Its incomplete ZIP is not being represented
as fully preserved or independently complete.

The command requires explicit `--review-root`, `--source-root`, `--doc-root` and
new `--destination` paths. Use `docs/presenter-live` for current presenter notes.
The helper runs the repository storage preflight before writing. It never
extracts an arbitrary archive or traverses model/dataset trees.

## Private serving

Set `LEAFLAB_PRESENTER_ROOT` to the admitted private bundle and serve the existing
`leaflab.app` against a new private workspace and the canonical legacy root.
Open `http://127.0.0.1:<actual-port>/presenter/`. The entry establishes the
existing private same-origin session cookie; no secret needs to appear in the
URL. Do not print the workspace’s instance record, cookie or token.

Existing user app servers, ports, tabs and saved results must be left alone.
Native jobs run only after an explicit action. Main’s actual inference/browser
verification is recorded separately from generated unit and HTTP tests.

## Scientific boundaries

Tomato scores are closed-set and uncalibrated. Original source labels are not
verified crop labels. An upload acquires no automatic reference label. The
Flowers headline comes from the completed official-test study, not from the
three selected demonstration photographs or from live clicks. Corrections,
regressions and negative follow-ups remain available together.
