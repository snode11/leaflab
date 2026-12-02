# Flower Lab - current team source and presentation

9 November 2026. Private repository: [oba00/leaflab](https://github.com/oba00/leaflab). Source branch: **codex/team-demo-2026-10-26**.

## Get the current code

Keep your local edits safe. In an existing clean checkout:

```sh
git fetch origin
git switch codex/team-demo-2026-10-26
git pull --ff-only origin codex/team-demo-2026-10-26
```

For a new checkout, clone directly onto that branch:

```sh
git clone --branch codex/team-demo-2026-10-26 https://github.com/oba00/leaflab.git
cd leaflab
```

Do not use main and assume it has this branch's current demo. Do not reset a teammate's local work. Private repository access is required for source and Releases.

## Edit the presentation and scripts

[Download the current presentation assets here](https://github.com/oba00/leaflab/releases/tag/flower-lab-team-2026-11-09).

| File | Use |
| --- | --- |
| LeafLab_Final_Defense_2026-11-05.pptx | Current 32-slide editable PowerPoint. All slides remain visible. |
| LeafLab_Final_Defense_2026-11-05.pdf | Unchanged visual preview, not the editable source. |
| LeafLab_Final_Member_1_2026-11-05.pdf / Member_1.md | Member 1's current speaking and editable source. |
| LeafLab_Final_Member_2_2026-11-05.pdf / Member_2.md | Member 2's current speaking and editable source. |
| LeafLab_Member_3_Images6_2026-11-09.zip | **Current Member 3 replacement**: short script, screenshot guide, exact new-photo results and recovery steps. |
| LeafLab_Final_Team_Guide_2026-11-05.pdf / Team_Guide.md | Whole-project explanation; its older demo/timing passages are superseded by the new Member 3 route. |
| LeafLab_Final_QA_2026-11-05.pdf / QA.md | Separate question preparation, not extra slides in the main deck. |
| Instrument Sans / Instrument Serif font files and OFL notices | Install before opening PowerPoint; preserve licenses. |

The PPTX and PDF are shared unchanged. The older date in their filenames is intentional. The PowerPoint's Member 3 notes and preview image have **not** been rewritten to describe images-6. Use the current Member 3 PDF/Markdown for delivery, or deliberately update those notes in your own copy. Members 1/2 and the scientific values remain unchanged. Fill actual presenter names yourselves.

New Member 3 route: slide 29 hands over; **slide 30 opens the browser**; return to **slide 31**, finish **slide 32**. It uses one supplied image for Zoom Ladder, Keep/Remove, Pixel Reveal, actual-capture/branch inspection, Tile Lab and blur/black-and-white. It keeps adverse outcomes visible. Browser target **5:30**, team target **20:30**, ceiling **21:00**. These are planned times; rehearse all three members and check the actual projector. Optional fresh inference belongs after the timed talk.

The exact release asset bytes and SHA256 values are in [the asset manifest](flower-lab-team-2026-11-09.assets.json). The assets are private team review material, not permission for public photo redistribution. No models, datasets, caches or private session journals are included.

## Run or test the app

The current entry is **/flower-lab**; /demo also opens Flower Lab. All seven tools remain: Crop, Keep/Remove, Pixel Reveal, Region Scanner, Zoom Ladder, Tile Lab and Stress test. Response Reel, Compare pixels, Pull apart, the stored-score calculator and Whole study remain connected. The earlier workbench is /workshop; Tomato was not deleted.

### What source alone does and does not provide

- Generated software tests need Python 3.11+, the project's pytest/Pillow test dependencies, and Node with the locked Contact development dependencies. They do not need real models or training data.
- The running workshop also requires the existing verified evidence packet below. It is already available as a private Release asset; reuse your matching local copy.
- **New real predictions require the separately admitted A17/B17 checkpoints, their exact metadata and a compatible local PyTorch/Pillow runtime.** Code or the presentation ZIP alone is not a model installation. Obtain the minimal admitted files through the existing [team asset handoff](../guides/ASSETS_AND_RIGHTS.md); do not download an upstream base and call it our trained student.
- The presenter's 13 images-6 records, manual mask and 160-input journal remain on the presenter's computer. The Member 3 packet contains screenshots and result projections, not a portable live journal. A new teammate session will not automatically contain those 13 native responses.

### Existing evidence packet

Before downloads, run the project storage preflight. The 64 MiB bound here covers this one 44,740,109-byte packet and small metadata only; dependency installation needs its own estimate. Do not make a duplicate if you already have the matching packet.

```sh
python3 tools/storage_guard.py --preflight --incoming-bytes 67108864
gh release download decision-playground-2026-10-30 --repo oba00/leaflab \
  --pattern LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --dir outputs/decision-playground-assets
shasum -a 256 outputs/decision-playground-assets/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip
```

Required SHA256: `3a31c65d8bee3a6ebfce3ef2ef35d2cfef1a6ee479a01c4d6ca827c98639e225`. The server reads this archive in place. Do not unpack a duplicate data tree, alter the manifest or use an unrelated expert ZIP.

### Local Flower Lab with provisioned native assets

Use your existing approved Python environment and replace the three absolute example paths with your own. The parent of the new private session directory must already exist; do not reuse someone else's active journal.

```sh
PYTHONPATH=src:tools PYTHONDONTWRITEBYTECODE=1 python -B \
  tools/serve_counterexample_workshop.py \
  --archive /absolute/path/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --assets-root /absolute/path/approved-leaflab-assets \
  --workspace /absolute/path/new-private-demo-session \
  --port 53800
```

Open **http://127.0.0.1:53800/flower-lab on that computer**. A localhost link is not hosted access to the presenter's laptop. Use an unused port rather than stopping an unknown service. Opening or editing never runs a model. **Run** creates an actual paired request; **Load** retrieves an exact existing response; Reel playback and branch mixing are read-only. Keep failed and unfavorable results. Never present a preview or missing response as a prediction.

Stop only your own manual server with Ctrl-C; wait for its closure receipt. Resuming the same session adds --resume-closed to the same invocation and preserves the allowance. Do not copy the owner's private journal, reset a limit, use capacity-grant flags for setup, train, or rent a GPU to rehearse. The macOS opener is owner-installation tooling, not a fresh-machine installer.

### Existing model-free alternative

If you only need to inspect the earlier retained research UI without provisioned models, use [the saved Decision Playground setup](../archive/demo-iterations/2026-10-30_decision_playground.md#decision_playground_teammd-run-the-extended-decision-playground). It is a clearly separate retained-data mode, not a claim that fresh Flower Lab predictions run without models.

## Source checks

Install the existing [demo/test dependencies](../guides/TEAM_DEMO.md) in your own environment, without installing research dependencies just to review source. Then:

```sh
node --test apps/presenter/tests/*.test.mjs apps/decision-playground/*.test.mjs
node tools/build_presenter_entry.mjs --check

PYTHONPATH=src:tools:tests/leaflab:tests/presentation PYTHONDONTWRITEBYTECODE=1 \
python -B -m pytest -q -p no:cacheprovider \
  tests/presentation/test_counterexample_workshop.py \
  tests/presentation/test_workshop_sources.py \
  tests/presentation/test_workshop_paint.py \
  tests/presentation/test_workshop_tiles.py \
  tests/presentation/test_workshop_tomato.py \
  tests/presentation/test_workshop_startup.py \
  tests/presentation/test_open_flower_lab.py \
  tests/presentation/test_flower_lab_routes.py \
  tests/leaflab/test_demo_service.py tests/leaflab/test_demo_http.py \
  tests/leaflab/test_presentation_workbench.py tests/test_storage_guard.py
```

The separate feature-transfer research unit tests require the existing research Torch environment; they are not a prerequisite for editing the demo or presentation. Historical PPT authoring utilities may contain maintainer-specific artifact-library paths. **Use the editable PPTX to edit slides**; do not run every historical authoring script as a teammate setup step.

## Interpretation and remaining checks

The complete official-test comparison remains A 86.82% versus B 91.21% mean macro recall, independently rounded +4.40 percentage points, across three fitted seeds. The demo uses the fixed seed-17 students. The larger AI teacher is a training-time model, not another model run by the image controls.

An uploaded photo or its artificial edits do not reproduce an accuracy estimate, validate unknown-class rejection, or prove that B always wins. Top-class scores are not calibrated certainty. The selected-class delta compares each student with its own matched control; Tile Lab uses its intact-grid control. All corrections and regressions remain part of the complete study.

Fresh-machine native provisioning, human timed rehearsal, actual names/contributions, physical projection and human visual acceptance remain separate checks. This publication does not change experiments, regenerate the deck, launch model jobs or claim independent scientific approval.
