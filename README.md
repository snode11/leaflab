# LeafLab — the image workbench

**Thesis experiments:** the [private Flowers102 raw-data release](https://github.com/oba00/leaflab/releases/tag/flowers102-thesis-raw-2026-12-01) contains the original training and final-test archives, all 12 selected checkpoints, and a tested [recovery and analysis guide](https://github.com/oba00/leaflab/releases/download/flowers102-thesis-raw-2026-12-01/START_HERE.md).
If an old record refers to `/workspace/flowers102_view_transfer_56207047_20261016`, extract the training archive anywhere and open its `run/` folder. Ask Virayatta separately for the recovery key; it is not on GitHub. The [thesis files](docs/research/FINAL_THESIS_FILES.md) and the presentation below are separate.

**Current team handoff, 9 November 2026:** use the
[Flower Lab setup and presentation guide](docs/releases/FLOWER_LAB_TEAM_20261109.md).
The presentation is now Flowers-only: seven image tools compare the ordinary
and view-matched A17/B17 students. Tomato and the earlier workbench remain at
their explicit routes; they are not part of the current talk.

The [private team Release](https://github.com/oba00/leaflab/releases/tag/flower-lab-team-2026-11-09)
contains the unchanged **editable 32-slide PowerPoint**, preview PDF, Member 1/2
scripts, team/Q&A guides, fonts/licenses and the **new images-6 Member 3 pack**.
Use that Member 3 pack instead of the older demo script in the PowerPoint notes.
The source branch is `codex/team-demo-2026-10-26`; model weights and private
running-demo journals are not Git files or part of that presentation Release.

The dated entries below are retained history, not a competing current setup.

**Current demo, 2 November 2026:** start with the
[current demo setup and test guide](docs/CURRENT_DEMO_20261102.md) (or browse the
full documentation index in [docs/README.md](docs/README.md), [experiments/README.md](experiments/README.md),
and [outputs/README.md](outputs/README.md)).
The desktop demo opens in Tomato and keeps Flowers, image experiments,
Compare changes, Inside the answer and Response Reel connected. Models and
execution states are labelled explicitly; selecting or editing an image does
not run a model. The Flowers theme and earlier research views are preserved.

The source is on **`codex/team-demo-2026-10-26`**. This is a source publication,
not a hosted website or a bundled model installation. New local CPU inference
requires the separately provisioned frozen model assets and compatible runtime.
Large models, raw results, private session journals and caches stay out of Git.

## Earlier retained-only build

**Start with [the teammate setup and test guide](docs/guides/TEAM_DEMO.md).** This
26 October update opens in Tomato, keeps the Flowers theme, and connects saved
Tomato trials, paired outcomes, context/background checks, Flowers teaching,
adaptive findings, Bridge and the 38-stage research catalog in one app.

The full saved-results presentation works without training, a GPU or model
downloads. The private evidence pack is a separate small Release asset, not Git
data. Provision it before building/testing; missing/corrupt evidence is not
silently mocked or skipped. Fresh live recognition is a separate optional
runtime, not a prerequisite or a newly verified capability.

- [Run, test and inspect the full flow](docs/guides/TEAM_DEMO.md)
- [Current verification and limits](docs/archive/demo-iterations/2026-10-26_27_team_demo_and_light_table.md)
- [Exact private evidence descriptor](docs/team_demo_assets.json)
- [Storage rules](docs/guides/GIT_STORAGE.md)
- [Frontend source and architecture](apps/contact/README.md)

The existing GitHub history is preserved. The sections below describe the
earlier October export; they are historical context, **not current setup
instructions or the default screen**. Earlier `HANDOFF_MANIFEST.json` and
`VERIFICATION.json` are also historical records.

## Earlier private team source and evidence

LeafLab compares specialist image classifiers with vision-language models in a
bounded tomato-leaf study. This private repository is for teammate development
and evidence review. **Describe image** is now the default page. For immediate
model-free use, select **Research**: it presents retained results for 15
conditions across three datasets, selected runtime evidence and source-study
findings. **Inspect Qwen4B changes**, inside Research, opens the retained
940-case pretrained/LoRA comparison. Missing historical previews are expected.

**Real descriptions and new-image classification are optional and unavailable
until their exact local assets, provenance and platform-specific runtime
admission are satisfied.** Import/preview is not inference. Describe image uses
the pinned pretrained Qwen4B, not a leaf-trained adapter; its text is fallible
description, not diagnosis or treatment advice. No model, dataset, private app
workspace or native acceptance receipt is bundled.

## Clone and start

Ask the owner for repository access first; a private URL alone grants no access.
In a terminal, clone into a new directory (do not clone over an existing copy):

```bash
git clone https://github.com/oba00/leaflab.git
cd leaflab
export LEAF_PYTHON="$(command -v python3.11)"
test -n "$LEAF_PYTHON" && test -x "$LEAF_PYTHON"
"$LEAF_PYTHON" --version
export LEAF_LEGACY_ROOT="$PWD"
export LEAF_WORKSPACE="$HOME/Library/Application Support/LeafLab-team"
bash 'apps/leaflab/Launch LeafLab.command'
```

This is the documented **macOS source-launch** path: Python 3.11 with SQLite, a
browser, a real non-symlink checkout and at least 15 GiB free disk are required.
The explicit interpreter override avoids a historical maintainer-only default.
The launcher creates a separate private workspace. Select **Research** rather
than expecting the default Describe image page to find absent models.

[SETUP.md](docs/guides/SETUP.md) gives a model-free evidence check, developer dependency
setup, focused Python/JavaScript tests and troubleshooting. No npm build or
Torch/Transformers installation is needed for metadata use.

## Current research result

See [Earlier handoff overview (6 October 2026)](docs/archive/2026-10-06_earlier_handoff_overview.md)
for the delivered files, verification scope, and Research panel definitions and limitations.
The completed 580-image source-development second-opinion study did **not** establish a gain
over specialist-only. Keep the specialist default: this repository does not
enable or justify automatic Qwen overrides. The paper is a draft for human
academic review, not a publication or generalization claim.

The historical Inspector panel (940 cases) and the newer exploratory source
study (580 images/452 groups) are different populations. Do not merge them or
treat either as a new pristine test set. Research is read-only: opening panels
does not train, run inference, retune routing or regenerate reports. Keep the
three dataset panels separate; seed variation is not a confidence interval,
and runtime measurements from different scopes are not direct speed comparisons.

## Choose your next step

- **Browse all docs:** [documentation index](docs/README.md).
- **Use or debug the app:** [setup and focused checks](docs/guides/SETUP.md).
- **Make a change:** [contribution workflow](docs/guides/CONTRIBUTING.md).
- **Understand the results:** [earlier handoff & academic context](docs/archive/2026-10-06_earlier_handoff_overview.md).
- **Obtain optional files:** [asset setup, rights and admission limits](docs/guides/ASSETS_AND_RIGHTS.md).
  Inventory what you already have; request only missing required states/records. Keep them outside Git.

`src/leaflab/` contains app/model interfaces and browser code; `tests/` contains
generated checks; `experiments/` contains research producers ([index](experiments/README.md));
`scripts/` contains bounded tools; `apps/leaflab/` contains source launchers. Historical
`catalog/` and `project.py` entries may name omitted archives. Selected small
`outputs/` ([index](outputs/README.md)) are evidence, not the full original workspace or turnkey training input.

## Verification and boundaries

[HANDOFF_MANIFEST.json](HANDOFF_MANIFEST.json) and
[VERIFICATION.json](VERIFICATION.json) remain unchanged **3 October baseline**
records from the original prepared delivery
(`2736385705329302c473b60a2b5f37ef5adb41c1`). They are not current-tree manifests
or test certificates for later changes; consult [Earlier handoff overview](docs/archive/2026-10-06_earlier_handoff_overview.md).
Do not rewrite them to make changed source appear part of the old verification.

There is no bundled `LeafLab.app`, trained state, image archive, environment,
turnkey training command or blanket license grant. Native Windows is unsupported;
WSL and Linux browser bootstrap are unverified. Source availability, private
access and passing generated tests do not establish fresh-machine portability,
native inference readiness, redistribution rights or institutional approval.
