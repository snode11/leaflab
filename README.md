# LeafLab

Private research repository for fine-grained plant recognition and per-view knowledge distillation (RAVD), together with the LeafLab Python application and preserved historical experiment packages.

## Current research (`docs/current/`)

Active research focuses on reliability-aware view-matched distillation (RAVD) in [`experiments/ravd/`](experiments/ravd/) with tests in [`tests/ravd/`](tests/ravd/):

- [Research plan](docs/current/FLOWERS102_DISTILLATION_RESEARCH_PLAN.md) — overall hypotheses, baselines, and evaluation design.
- [Execution plan](docs/current/RAVD_EXECUTION_PLAN.md) — local/server workflow, staging, and acceptance gates.
- [Frozen configuration v0](docs/current/RAVD_CONFIG_V0.md) — frozen hyperparameter, dataset, and baseline settings.
- [Theory](docs/current/RAVD_THEORY.md) — propositions, lemmas, and pre-training diagnostics.
- [Final thesis files](docs/current/FINAL_THESIS_FILES.md) — pointer to the LaTeX thesis edition in [`paper/final/`](paper/final/README.md) and signed submission records.

**Thesis raw-data release:** the [private Flowers102 raw-data release](https://github.com/oba00/leaflab/releases/tag/flowers102-thesis-raw-2026-12-01) contains the original training and final-test archives, all 12 selected checkpoints, and a tested [recovery and analysis guide](https://github.com/oba00/leaflab/releases/download/flowers102-thesis-raw-2026-12-01/START_HERE.md). If an old record refers to `/workspace/flowers102_view_transfer_56207047_20261016`, extract the training archive anywhere and open its `run/` folder (ask Virayatta separately for the recovery key; it is not on GitHub).

## Local LeafLab application (`src/leaflab/` & `apps/leaflab/`)

`src/leaflab/` provides the local Python application server, storage layer, and retained-evidence views. Real image descriptions and new-image classification are optional and remain unavailable until their exact local assets, provenance, and platform-specific runtime admission are satisfied. No model weights, datasets, or private app workspaces are bundled in Git.

### Clone and start (macOS source launch)

```bash
git clone https://github.com/snode11/leaflab.git
cd leaflab
export LEAF_PYTHON="$(command -v python3.11)"
test -n "$LEAF_PYTHON" && test -x "$LEAF_PYTHON"
"$LEAF_PYTHON" --version
export LEAF_LEGACY_ROOT="$PWD"
export LEAF_WORKSPACE="$HOME/Library/Application Support/LeafLab-team"
bash 'apps/leaflab/Launch LeafLab.command'
```

Python 3.11 with SQLite, a browser, a non-symlink checkout, and at least 15 GiB free disk are required. See [SETUP.md](docs/guides/SETUP.md) for environment setup, model-free checks, and focused test commands.

## Documentation and repository map

- **Documentation index:** [docs/README.md](docs/README.md)
- **Setup and focused checks:** [docs/guides/SETUP.md](docs/guides/SETUP.md)
- **Contribution workflow:** [docs/guides/CONTRIBUTING.md](docs/guides/CONTRIBUTING.md)
- **Optional assets and rights:** [docs/guides/ASSETS_AND_RIGHTS.md](docs/guides/ASSETS_AND_RIGHTS.md)
- **Git storage rules:** [docs/guides/GIT_STORAGE.md](docs/guides/GIT_STORAGE.md)

| Directory | Contents |
| --- | --- |
| `experiments/` | Research packages and scripts, including `experiments/ravd/` ([index](experiments/README.md)). |
| `src/leaflab/` | Python application server, evidence/studies services, recognition utilities, and web assets. |
| `tests/` | Automated test suites for RAVD, LeafLab app/recognition, deployment reference, and repository tools ([index](tests/README.md)). |
| `apps/leaflab/` | macOS source launcher scripts for the local LeafLab application. |
| `catalog/` | Research study catalogs and preserved JSON evidence data (`catalog/data/`). |
| `outputs/` | Tracked compact evidence receipts, reports, notes, and RAVD frozen records ([index](outputs/README.md)). |
| `paper/` | Final thesis LaTeX sources and figures ([paper/final/README.md](paper/final/README.md)). |
| `scripts/` & `tools/` | Bounded helper scripts and Git storage guardrails ([tools/README.md](tools/README.md)). |

## Boundaries

Large models, raw datasets, private session workspaces, and caches stay out of Git (enforced by [`tools/storage_guard.py`](tools/storage_guard.py)). There is no bundled `.app`, trained checkpoint, image archive, turnkey training command, or blanket license grant. Native Windows is unsupported; WSL and Linux browser bootstrap are unverified.
