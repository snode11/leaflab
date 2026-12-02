# Current LeafLab demo — team setup and review

2 November 2026. Repository: `oba00/leaflab`; branch:
`codex/team-demo-2026-10-26`.

## What this publication contains

The current desktop image workbench, not a new redesign:

- Tomato opens first with explicit whole-photo and crop Run actions.
- Flowers names its ordinary-teaching A17 and view-matched B17 students.
- Image bench, Pixel Reveal, Keep / Remove, Region Scanner, Zoom Ladder,
  Tile Lab and Response Reel remain available.
- Compare changes and Inside the answer keep the selected source and completed
  response. Saved scores, drafts and new execution are different states.
- Original photographs, exact submitted inputs, all class scores, the ten
  captured views and the complete study remain inspectable where available.
- Research detours preserve the return context. Earlier saved tools remain.

This push includes source, generated frontend entry, tests and this guide.
It does not include the PPT, model weights, environments, downloaded archives,
raw experiment outputs, uploads or the presenter's private session journal.
It does not deploy a public website or authorize new training.

## Get the source

In an existing clean team checkout:

```sh
git fetch origin
git switch codex/team-demo-2026-10-26
git pull --ff-only origin codex/team-demo-2026-10-26
```

Keep local edits safe before switching branches. Do not reset someone else's
work. For a new checkout, clone the branch directly:

```sh
git clone --branch codex/team-demo-2026-10-26 https://github.com/oba00/leaflab.git
cd leaflab
```

## Assets and runtime — separate from Git

The latest workshop reads the existing private
`LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip` in place. Obtain that exact
reviewed packet from the project owner if you do not already have it. Its
manifest reader checks the retained evidence; do not substitute another expert
ZIP, unpack a duplicate data tree or fetch model weights just to inspect source.

The packet is different from the older private Release assets described in
[TEAM_DEMO.md](guides/TEAM_DEMO.md). Those instructions still support the earlier
retained-only application; they alone do not provision this latest workshop.

For actual new predictions, the selected asset root must also contain the
existing admitted Tomato Compact and Flowers A17/B17 weights, their required
metadata and a compatible PyTorch/Pillow runtime. Use the existing team model
setup; never commit these files. **Models & status** reports missing assets.
Do not represent an unavailable model as a live prediction.

Generated tests below need Python 3.11+, pytest and Pillow, not ML weights.
The existing `.[demo-test]` extra pins these test dependencies. Frontend tests
need Node and the locked Contact development dependencies, including esbuild.
Follow [TEAM_DEMO.md](guides/TEAM_DEMO.md) for dependency setup and the existing storage
preflight; reuse an installed environment where possible.

## Start the current app

From the repository root, with the appropriate existing Python environment
activated, replace the three example paths below with your own approved paths:

```sh
PYTHONPATH=src:tools PYTHONDONTWRITEBYTECODE=1 python -B \
  tools/workshop/serve_counterexample_workshop.py \
  --archive /absolute/path/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --assets-root /absolute/path/existing-leaflab-assets \
  --workspace /absolute/path/new-private-demo-session \
  --port 53800
```

The workspace parent must exist; the session directory must be new. Open
**http://127.0.0.1:53800/demo** on that same computer. It redirects to the
Tomato-first presenter entry. This local address is not a remote access link.
Opening the app does not load a model or submit inference.

Keep one server per workspace. Stop it with Ctrl-C and wait for its closure
receipt before resuming the *same* workspace with `--resume-closed` added to
the same command. Resuming verifies the existing journal and preserves its
used allowance; it does not replay completed jobs. If closure verification
fails, investigate the exact session rather than deleting its receipts,
creating a replacement to reset its budget, or weakening the checks.

A new session starts with a bounded allowance of 16 inputs. Existing approved
sessions can have a different preserved limit; do not copy the presenter's
private journal or assume this publication grants an extension.

## Operate it

1. In Tomato, check the named model and availability. **Run whole photograph**
   creates a genuine local CPU response. Draw a crop, then explicitly
   **Run this crop**. Moving a rectangle alone leaves an unscored draft.
2. Switch to Flowers. Pick a supplied reference or local photo and a tool.
   The action states whether it runs A17 and B17 on a new input or loads an
   exact completed response. Draft edits do not execute either model.
3. Open Compare changes or Inside the answer from the completed input. Inspect
   exact pixels and saved scores. Optional branch mixing is labelled arithmetic,
   not another fitted model or new inference.
4. Use Response Reel to compare completed inputs. Playback never submits jobs.
   Keep unfavorable results and verify that the correct control is displayed.
5. Visit complete research evidence separately. A selected photo is not an
   accuracy estimate; the Flowers study is not evidence of Tomato improvement.

Tomato ranks only three disease categories. Healthy/background/unknown rejection
is not validated, and crop truth may be unknown. A high raw score is not
diagnostic certainty. DINOv2 is training-only here; Qwen is historical saved
Tomato evidence. No teacher, GPU rental or new training is needed for the demo.

## Reproduce source checks without running models

```sh
node --test apps/presenter/tests/*.test.mjs apps/decision-playground/tests/*.test.mjs
node tools/build_presenter_entry.mjs --check

PYTHONPATH=src:tools:tests/leaflab:tests/presentation \
PYTHONDONTWRITEBYTECODE=1 python -B -m pytest \
  tests/presentation/test_counterexample_workshop.py \
  tests/presentation/test_workshop_sources.py \
  tests/presentation/test_workshop_paint.py \
  tests/presentation/test_workshop_tiles.py \
  tests/presentation/test_workshop_tomato.py \
  tests/leaflab/demo/test_demo_service.py \
  tests/leaflab/demo/test_demo_http.py \
  tests/leaflab/presenter/test_presentation_workbench.py -q -p no:cacheprovider
```

The generated entry is checked in to match the served demo. When deliberately
editing its authored frontend sources, rebuild it with
`node tools/build_presenter_entry.mjs`, then rerun the checks. Do not rebuild
over another person's active preview without coordination.

The tests use generated data/fake engines; they are not a fresh-machine native
inference certification. Browser and real-model acceptance was previously
performed on the presentation computer. A teammate must verify their own
runtime and assets before claiming the same live capability.

Publication verification: **607 frontend tests and 250 backend tests passed**;
the generated entry matches its authored sources, and staged storage/size
checks passed. A controller-test teardown was corrected to await read-only
startup checks before removing its simulated document. That correction does
not change app behavior, run a model, or alter the live demonstration journal.
