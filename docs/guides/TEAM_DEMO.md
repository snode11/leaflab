# Run and test the current LeafLab demo

**30 October: the separately preserved Decision Playground is now also available.**
Use the [extended-playground setup](../archive/demo-iterations/2026-10-30_decision_playground.md) for the liked
photo bench, two-photo challenge wall and102-flower class/error lens. This uses
one small private retained-evidence packet read directly, without model/training
setup or duplicate extraction. The unified Tomato/Flowers workbench below is
still available and has not been replaced.

**29 October: start with the [unified workbench setup](../UNIFIED_WORKBENCH_TEAM.md).**
The current review branch is `codex/team-demo-2026-10-26`; it connects Tomato,
Flowers, Pull apart and the retained research tools at `/presenter/`.
Use the private saved-evidence downloads, not the owner's local preview URL.
No model download, new training or GPU is needed for this saved-results demo.
The new source and asset download are separate from the 26 October release.

The unified review server intentionally refuses native inference. Actual earlier
CPU runs are documented in [the native presenter QA](../archive/demo-iterations/2026-10-29_connected_demo_and_unified_workbench.md),
but their old localhost ports are not teammate services. The optional native
integration requires separately admitted weights/runtime and is not enabled by
the review setup. Failed native work never becomes a saved result implicitly.

The sections below retain the existing Contact setup and evidence installer.
Follow the unified guide for the **current entry and full connected flow**.
Field Guide and the older tools remain available; this is not a replacement of
previous results. [Current browser verification](../archive/demo-iterations/2026-10-29_connected_demo_and_unified_workbench.md)
records tested behavior and its remaining limits.

The existing **Claim Test / advanced instrument** remains reachable at explicit
old URLs, including `#/tomato/light-table`, `#/tomato/live` and
`#/flowers/phases/fixed`. Tomato opens first; Flowers is a separate teaching study.
The same saved results, exact inputs, graphs, tables, receipts and exports work
without a GPU or model download. Selecting a crop/background replays saved
evidence; it does not improve the recognizer or run new inference.

The Flowers adaptive page now includes a saved-run workbench: inspect all 12
R/A/N/C endpoints, switch score/seed, compare with same-seed Random, or click a
plotted run to pin its exact pair. URL choices survive the study receipt and Back.
The original four negative requirements remain separate. The linked
[measurement diagnosis](../research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md)
explains why near-zero qualifying feedback checks are not near-zero recognition.
This feature uses the same evidence sidecar below; no new assets or ML setup.

Use the existing private repository: <https://github.com/oba00/leaflab>.
Private-repository membership is required for both code and saved-evidence
download. Do not make the evidence public or redistribute photographs without
checking the preserved publisher notices and project authority.

## 1. Clone and check storage

```sh
git clone --branch codex/team-demo-2026-10-26 https://github.com/oba00/leaflab.git
cd leaflab
python3 tools/storage_guard.py --preflight --incoming-bytes 536870912
```

The 512MiB estimate covers dependencies, a build, saved evidence, transport and
temporary setup copies. Admission requires25GiB free reserve plus twice the
declared bytes, and Git storage at most1GiB. Reuse an existing matching checkout,
environment and evidence first; do not clone or download duplicate model stores.
Never bypass the storage guard or add models/data/caches to Git.

## 2. Python and the private saved-evidence download

Use Python3.11+ and a Node version accepted by the lockfile's Vite engine
(`^20.19.0 || >=22.12.0`). The owner's runtime uses Python3.11.15; the independent
clean teammate environment was tested with Python3.11.10 and Node23.8.0.
Tests use pytest8.4.1 and Pillow12.2.0. Native Windows launch behavior
has not been verified; the shell commands below target macOS/POSIX environments.
WSL can use the manual-server path, but is not claimed independently tested.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[demo-test]'
export LEAF_PYTHON="$PWD/.venv/bin/python"
```

Install only the demo/test extra, **not** research/ML requirements. It does not
install Torch, transformers, a model or training data.

With GitHub CLI authenticated as your own authorized account:

```sh
mkdir -p .team-demo-downloads
gh release download team-demo-evidence-2026-10-26 --repo oba00/leaflab \
  --pattern 'leaflab-team-demo-evidence-2026-10-26.zip' --dir .team-demo-downloads
python tools/team_demo_assets.py install \
  .team-demo-downloads/leaflab-team-demo-evidence-2026-10-26.zip
python tools/team_demo_assets.py verify
```

Alternatively download that named asset from the repository's private Releases
page and supply its local path to the same installer. The reviewed descriptor
is [team_demo_assets.json](../team_demo_assets.json). The installer verifies archive
and every payload hash, rejects traversal/symlink/unlisted members, runs storage
admission and never replaces a conflicting existing file. Identical installed
files are verified and reused. A missing/corrupt input is an error, not a fake
result or silently skipped scientific test. Keep the canonical files; after
verification the transport ZIP is redownloadable and need not be retained.

The sidecar contains only exact saved-demo/test evidence and selected images:
six Tomato readbacks/captures, historical/public/context metadata and photos,
frozen teaching readbacks, the retained Flowers example and exact cached Context
PNGs. It excludes weights, optimizers, full source/training datasets, full photo archives, rental
directories, environments, credentials and verbose training logs. Raw saved
payloads and generated builds deliberately remain outside Git. Source hashes,
labels, scores and population boundaries are not weakened to make setup pass.

## 3. Install locked frontend dependencies and test

From the repository root, with `LEAF_PYTHON` still set:

```sh
cd apps/contact
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm run typecheck
npm test
cd ../..
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src "$LEAF_PYTHON" -B -m pytest -q -p no:cacheprovider \
  tests/leaflab/presenter/test_team_demo_assets.py \
  tests/leaflab/demo/test_saved_tomato_trials.py \
  tests/leaflab/demo/test_tomato_review.py \
  tests/leaflab/demo/test_context_demo.py \
  tests/leaflab/research/test_teaching_cases.py \
  tests/leaflab/presenter/test_contact_static.py
```

The complete frontend suite reads real pinned evidence, so provision the
private sidecar **before** running it. Generated transport/geometry tests are
explicitly synthetic; they are not new model performance. The asset-regenerator
`scripts/build-walk-assets.py` is historical maintainer tooling for an original
design ZIP, not a prerequisite: all needed authored UI assets/fonts/notices are
already supplied. `npm run dev` alone has no Python API and is not the complete
demo; use the built app with the Python server.

Build output is `src/leaflab/web/contact/`, with its size/hash/MIME allowlist.
Build only your own checkout, never another person's active private build.
Wheel packaging must include emitted `.txt` evidence assets as well as JS/CSS.
Large Vite chunk/runtime-font-resolution warnings are not proof of a broken
delivery; the verified application assets and fonts must actually load.

## 4. Open the app

On macOS, after building:

```sh
bash './apps/contact/Launch CONTACT.command'
```

The launcher uses this checkout's build and your `.venv` (or explicit
`LEAF_PYTHON`), in a separate teammate workspace. It does not copy models, migrate
old in-memory results, overwrite the owner's demo or start training. Existing
`CONTACT_WORKSPACE` and `LEAFLAB_CONTACT_BUILD_ROOT` overrides remain explicit.

Manual server (also the non-macOS/POSIX route):

```sh
LEAFLAB_CONTACT_BUILD_ROOT="$PWD/src/leaflab/web/contact" \
  "$LEAF_PYTHON" -B -m leaflab.app --serve \
  --workspace "$PWD/outputs/team-demo-workspace" --legacy-root "$PWD" --port 8767
```

Open <http://127.0.0.1:8767/contact/#/tomato/live>. The loopback document sets
its private HttpOnly session cookie; API calls still require it and exact local
Host/write Origin. Keep the server terminal running. If the port is occupied,
choose another explicit port; do not stop an unknown server. Stop only your own
manual server with Ctrl+C after preserving any new live result you need.

## 5. Check the same saved-results flow

1. Tomato opens first. Compare E01 and E02, switch the three recorded E02 regions
   and the full-frame control. Predict first is optional. No crop-truth/cure is
   implied; E01's failed late-blight recognition remains a failure.
2. Explain shows ten authentic captures and three aggregate branches. Capture8
   changes selected pixels/geometry, not the nine saved score values. Trace is
   one short cancellable pixel copy; reduced motion keeps facts static. Hover
   must not whiten the photo; Retry must not steal later focus.
3. The public ten-photo check keeps all failures/reference tiers visible.
   Context Trial offers12 saved photographs and three backgrounds; scores move
   without a new model call. These are exposed checks, not field accuracy.
4. Historical groups are119 both correct,14 Compact-only,2 Qwen-only and3 both
   wrong. Commit a group, hover another, then inspect exactly its matching rows.
   Full identifiers, filters and exports must agree; missing originals stay
   unavailable rather than borrowing a neighbor.
5. Flowers fixed teaching uses6,149 official-test photos and three fitted seeds.
   Follow the B−A gain into a regression, related `c-b:17:4`, source and exact
   return. An all-seed B−A regression export contains417 records, not25 displayed.
6. The Comparison Lens shows the **same** C−D interval on two labelled scales.
   Zero is crossed: pairing-specific benefit is unresolved, not equivalent.
7. Adaptive has four overall Not met decisions. The Additive selection subcheck
   alone passes. Stage1/756,0/1,020,0/1,020 and distinct1/30 anchors are separate.
   Bridge is a separate exposed-validation supplement, not a repair or pooled
   leaderboard. Research retains38 stages, not38 independent successes.
8. Inspect the retained Flowers example's ten captures and all102×3 score values.
   Finish then Resume must preserve exact selected work, scores and scroll.
   Test keyboard, narrow320/390 layouts and system reduced motion as well.

## Scope and troubleshooting

- Missing saved evidence: install/verify the exact sidecar; do not fabricate
  values, change hashes or download entire model/rental folders.
- Live Run unavailable: expected without separately admitted trained checkpoints
  and compatible CPU runtime. The saved presentation and tests need neither
  training nor GPU. See [optional native assets](ASSETS_AND_RIGHTS.md) only when
  that is your actual task; a public initializer is not our trained recognizer.
- Do not expose this server on a public interface or share cookies/tokens.
- Loopback startup uses its literal numeric identity rather than waiting for
  reverse DNS. Offline/slow name resolution must not block the local app.
- Human comprehension, real projection, native browser zoom, full assistive
  technology/device and institutional/scientific acceptance are not automated
  test claims. This handoff does not repair disease recognition.
- [Team verification](../archive/demo-iterations/2026-10-26_27_team_demo_and_light_table.md) records the actual tested
  publishing snapshot, asset/download identities and final commit/publication
  status. Earlier `VERIFICATION.json`/`HANDOFF_MANIFEST.json` are historical
  exports, not claims about this newer build.
