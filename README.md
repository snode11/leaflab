# LeafLab — private team handoff v2

This source handoff includes the latest **Check images / Saved tests** Test Bench
and the retained **Evidence** Model Change Inspector. The default screen accepts
uploads for fixed specialist checks and an optional separate Qwen classification.
**Weights and native acceptance receipts are not bundled: classification is
unavailable in this folder until separately authorized assets/runtime admission.**
Importing or previewing an image does not run a model.

The immediately runnable metadata workflow is **Evidence**: inspect the retained
Qwen3-VL-4B pretrained/LoRA comparison over 940 records (PlantCity 842, PlantSeg 39,
Imtiaz 59), save/reopen reports and export HTML/CSV/JSON. No model is loaded.
Original images are omitted, so historical image previews are unavailable.

## Start on macOS

Use your own Python **3.11**, a browser, a real absolute source directory and at
least **15 GiB free disk**. No maintainer-specific interpreter is required:

```bash
cd /absolute/path/to/leaflab-team-handoff-20261003-v2
export LEAF_PYTHON="$(command -v python3.11)"
test -n "$LEAF_PYTHON" && test -x "$LEAF_PYTHON"
export LEAF_LEGACY_ROOT="$PWD"
export LEAF_WORKSPACE="$HOME/Library/Application Support/LeafLab-team-v2"
bash 'apps/leaflab/Launch LeafLab.command'
```

The explicit override avoids the historical launcher's old interpreter default.
The app creates your separate private workspace; no private database or session
is included. Choose **Evidence** for the bundled comparison. Pillow is needed
for image admission/preview, not Inspector metadata. Never infer model readiness
from a visible button or from passing generated tests.

## Read next

- [Setup and exact generated test commands](docs/SETUP.md): independent Python,
  pytest/Pillow/NumPy and Node checks.
- [Contribution boundaries](docs/CONTRIBUTING.md): preserve scientific bytes,
  private state and ownership.
- [Get datasets and model files](docs/TEAM_ASSET_SETUP.md): pinned publisher
  downloads, checksums and storage guidance. Ask the project owner for trained
  checkpoints, adapters and large outputs when needed; keep all large files
  outside Git.
- [Optional assets and rights](docs/OPTIONAL_ASSETS.md): what is absent and why
  acquisition/native execution is not authorized by this handoff.
- [Academic context](docs/ACADEMIC_CONTEXT.md): exposed data, comparison meaning
  and software-versus-research claims.
- [Staged research roadmap](docs/RESEARCH_PLAN.md): when a VLM second opinion
  could help, beginning with a separately authorized saved-file audit.

`src/leaflab/` contains app/model interfaces and browser code; `tests/` generated
checks; `experiments/` retained scientific producers; `apps/leaflab/` source
launchers; `catalog/` and `project.py` historical navigation. `outputs/` contains
exactly 21 admitted small evidence files, not the full archive. The new roadmap
is self-contained; omitted original planning paths are provenance text only.

Consult [HANDOFF_MANIFEST.json](HANDOFF_MANIFEST.json) and
[VERIFICATION.json](VERIFICATION.json) for the original prepared handoff's
payload hashes, observed checks, independent review status and limitations.
These are preserved baseline records from commit
`2736385705329302c473b60a2b5f37ef5adb41c1`, not a manifest or test certificate for
later repository edits. Subsequent documentation changes are recorded in Git.
Neither those records nor the download guide establish native-model readiness.

This private repository contains the reviewed source handoff and subsequent
documented changes. It does not include images, weights, environments, an `.app`
bundle or a blanket license grant. The older local handoff is preserved.
macOS source launch is the documented path; native Windows is unsupported and
Linux browser bootstrap is not delivered. This is not fresh-machine,
native-model or full-study reproduction certification.
