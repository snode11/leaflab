# Review the connected LeafLab demo

29 October 2026 · private team handoff · saved results only.

Use repository **oba00/leaflab**, branch **codex/team-demo-2026-10-26**.
This connects the earlier tools; it does not replace them or change their results.
Tomato opens first. Flowers keeps its own study, models and class map.

## 1. Source, dependencies and existing evidence

Follow [TEAM_DEMO.md sections 1–3](guides/TEAM_DEMO.md): clone this branch, use Python
3.11+, install `.[demo-test]`, install the locked Contact dependencies, and
install/verify the private `team-demo-evidence-2026-10-26` asset with
`tools/team_demo_assets.py`. That original sidecar is still needed by the saved
research APIs and frontend tests. Do not install research/ML dependencies.

Run the storage preflight before downloads/builds. The existing 512 MiB setup
allowance covers the two small saved-evidence downloads and their installation,
dependencies and Contact build. Reuse existing matching files. No weights,
training data archive, old runtime directory or cache should be copied.

Build Contact **in your own checkout** using `npm run build` from `apps/contact`.
Do not build over someone else's running preview. The build creates a hash-bound
`src/leaflab/web/contact` directory and stays out of Git.

## 2. Get the presenter photographs and saved results

The additional private release is `unified-demo-2026-10-29`. It contains only
manifest-listed UI/evidence assets: **285 files / 31,221,648 expanded bytes**.
The ZIP is **20,253,258 bytes**, not a model bundle. It excludes workspace state,
cookies, jobs, screenshots, checkpoints and environments. Original attributions
and rights remain in the bundle; private team access is not public publication.

From the repository root, with GitHub CLI authenticated as your own member:

```sh
gh release download unified-demo-2026-10-29 --repo oba00/leaflab \
  --pattern leaflab-presenter-evidence-2026-10-29.zip --dir .team-demo-downloads
shasum -a 256 .team-demo-downloads/leaflab-presenter-evidence-2026-10-29.zip
```

The SHA-256 must be exactly:

```text
203d18c26189bcff2910a145af8102e636eff293b711d192009a04593e314401
```

Stop on a mismatch. Do not bypass it or download a model as a substitute.
After checking the hash, extract to a **new** directory:

```sh
test ! -e .team-demo-downloads/presenter-2026-10-29 && \
  unzip -q .team-demo-downloads/leaflab-presenter-evidence-2026-10-29.zip \
  -d .team-demo-downloads/presenter-2026-10-29
```

If it already exists, reuse the verified copy; do not overwrite it. The two
manifest hashes are listed in [the publication record](archive/demo-iterations/2026-10-29_connected_demo_and_unified_workbench.md#unified-workbench--source-and-saved-asset-release).
Each served member is checked against its own byte/hash entry.

## 3. Launch the current read-only demo

Run from the physical repository root with the demo Python environment active:

```sh
mkdir -p outputs/team-unified-20261029
PYTHONPATH=src python -B tools/presenter/serve_unified_workbench.py prepare \
  --presenter-root "$PWD/.team-demo-downloads/presenter-2026-10-29" \
  --source-root "$PWD/apps/presenter" \
  --contact-root "$PWD/src/leaflab/web/contact" \
  --output "$PWD/outputs/team-unified-20261029/composition.json"
PYTHONPATH=src python -B tools/presenter/serve_unified_workbench.py serve \
  --manifest "$PWD/outputs/team-unified-20261029/composition.json" \
  --workspace "$PWD/outputs/team-unified-20261029/session-1" \
  --legacy-root "$PWD" --port 8768
```

Open **http://127.0.0.1:8768/presenter/**. Use **Saved replay** when prompted;
the unavailable fresh-inference mode is explicit, not an error fallback.
Keep the terminal open. Ctrl+C stops only your own review server.

Preparation refuses to replace an existing composition. Serving requires a new
session directory, so use `session-2` for a later run; never point it at an old
native workspace. After source/build changes, prepare a new named composition.
Changed pinned files intentionally refuse to load. If the port is occupied,
choose another port rather than terminating an unknown process.

## 4. What to check

1. **Tomato:** whole/wider/close saved inputs, all three class scores; Backgrounds
   with all 12 photographs; Decision lab; historical and public comparisons.
2. **Flowers:** compare a correction and a regression; Pull apart Whole / Details /
   Together; explore all 102 classes, teaching and the pairing control.
3. **Research:** open a receipt, method, adaptive negative result and full atlas.
   Return to the same image, draft, branch and study selector without resetting.
4. Keep observations and export the notebook. Test keyboard and reduced motion,
   including 1440×900 and 1280×800 desktop layouts.

Use [the actual browser QA](archive/demo-iterations/2026-10-29_connected_demo_and_unified_workbench.md#unified-leaflab-workbench) as the review checklist.
It is not a promise that every device/projector or every missing asset was tested.
The standalone older Contact routes remain available for regression checks.

## 5. Automated checks

```sh
node --test apps/presenter/tests/*.test.mjs
cd apps/contact
npm test
npm run typecheck
cd ../..
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -B -m pytest -q \
  tests/leaflab/presenter/test_unified_workbench.py \
  tests/leaflab/presenter/test_presenter_assets.py \
  tests/leaflab/presenter/test_contact_static.py tests/leaflab/app/test_app_server.py \
  tests/leaflab/presenter/test_presenter_bundle.py tests/leaflab/presenter/test_presenter_extension.py \
  tests/leaflab/presenter/test_presenter_journey.py -p no:cacheprovider
```

Fresh inference on arbitrary uploads needs separately admitted trained weights
and a compatible CPU runtime; it is deliberately not part of this review setup.
No new training is required to review the demo. Tomato has no validated
healthy/background rejection, and crop truth is unknown. The Flowers headline
comes from the full retained study, not selected examples or presentation clicks.

Please report the tool, exact case/selector, browser, screen size and steps for
any defect. Keep negative results, source labels and populations intact when
suggesting presentation changes.
