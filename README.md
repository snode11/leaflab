# LeafLab — private team source and evidence

LeafLab compares specialist image classifiers with vision-language models in a
bounded tomato-leaf study. This private repository is for teammate development
and evidence review. Start with the **metadata-first Evidence screen**: its
retained 940-case Qwen pretrained/LoRA comparison works without model weights or
original images. Missing historical previews are expected.

**New-image classification is optional and unavailable until the owner supplies
the exact project states, provenance and platform-specific runtime admission.**
Import/preview is not inference. No model, dataset, private app workspace or
native acceptance receipt is bundled.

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
The launcher creates a separate private workspace. Select **Evidence** rather
than expecting the default **Check images** page to find absent models.

[SETUP.md](docs/SETUP.md) gives a model-free evidence check, developer dependency
setup, focused Python/JavaScript tests and troubleshooting. No npm build or
Torch/Transformers installation is needed for metadata use.

## Current research result

See [Current status and included evidence](docs/CURRENT_STATUS.md) for the
5 October update, exact delivered files and verification scope. The completed
580-image source-development second-opinion study did **not** establish a gain
over specialist-only. Keep the specialist default: this repository does not
enable or justify automatic Qwen overrides. The paper is a draft for human
academic review, not a publication or generalization claim.

The historical Inspector panel (940 cases) and the newer exploratory source
study (580 images/452 groups) are different populations. Do not merge them or
treat either as a new pristine test set.

## Choose your next step

- **Use or debug the app:** [setup and focused checks](docs/SETUP.md).
- **Make a change:** [contribution workflow](docs/CONTRIBUTING.md).
- **Understand the results:** [academic context](docs/ACADEMIC_CONTEXT.md) and
  [research status and remaining gates](docs/RESEARCH_PLAN.md).
- **Obtain optional files:** [owner/publisher asset guide](docs/TEAM_ASSET_SETUP.md)
  and [asset rights/admission limits](docs/OPTIONAL_ASSETS.md). Inventory what you
  already have; request only missing required states/records. Keep them outside Git.

`src/leaflab/` contains app/model interfaces and browser code; `tests/` contains
generated checks; `experiments/` contains research producers; `scripts/`
contains bounded tools; `apps/leaflab/` contains source launchers. Historical
`catalog/` and `project.py` entries may name omitted archives. Selected small
`outputs/` are evidence, not the full original workspace or turnkey training input.

## Verification and boundaries

[HANDOFF_MANIFEST.json](HANDOFF_MANIFEST.json) and
[VERIFICATION.json](VERIFICATION.json) remain unchanged **3 October baseline**
records from the original prepared delivery
(`2736385705329302c473b60a2b5f37ef5adb41c1`). They are not current-tree manifests
or test certificates for later changes; consult [Current status](docs/CURRENT_STATUS.md).
Do not rewrite them to make changed source appear part of the old verification.

There is no bundled `LeafLab.app`, trained state, image archive, environment,
turnkey training command or blanket license grant. Native Windows is unsupported;
WSL and Linux browser bootstrap are unverified. Source availability, private
access and passing generated tests do not establish fresh-machine portability,
native inference readiness, redistribution rights or institutional approval.
