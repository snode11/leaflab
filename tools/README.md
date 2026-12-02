# LeafLab tools

## `tools/`

- Checks staged Git files and storage budgets before commits and bulk writes. [storage_guard.py](storage_guard.py)
- Verifies and installs the saved-demo assets listed in the team descriptor. [team_demo_assets.py](team_demo_assets.py)
- Builds the presenter frontend entry point from `apps/presenter/presentation-mode-source.mjs`. [build_presenter_entry.mjs](build_presenter_entry.mjs)

## `workshop/`

- Serves the local counterexample workshop and its image experiments. [serve_counterexample_workshop.py](workshop/serve_counterexample_workshop.py)
- Serves the Decision Playground using the verified demo packet. [serve_decision_playground.py](workshop/serve_decision_playground.py)
- Applies hand-painted selection masks to workshop images. [workshop_paint.py](workshop/workshop_paint.py)
- Registers uploaded and reference images and checks workshop storage limits. [workshop_sources.py](workshop/workshop_sources.py)
- Rearranges image tiles according to a supplied grid permutation. [workshop_tiles.py](workshop/workshop_tiles.py)
- Validates tomato requests and records their inputs and job state. [workshop_tomato.py](workshop/workshop_tomato.py)
- Checks workshop layout proportions at multiple desktop viewport sizes. [check_workshop_proportions_20261031.mjs](workshop/check_workshop_proportions_20261031.mjs)

## `presenter/`

- Verifies and stages a private presenter bundle. [stage_presenter_live.py](presenter/stage_presenter_live.py)
- Stages the optional measured-branch instrument for the presenter. [stage_presenter_extension.py](presenter/stage_presenter_extension.py)
- Stages a versioned UI release for a running presenter. [stage_presenter_journey.py](presenter/stage_presenter_journey.py)
- Stages the presentation workbench from its source files and composition manifest. [stage_presentation_workbench.py](presenter/stage_presentation_workbench.py)
- Prepares and serves a workbench preview from presenter and Contact assets. [serve_unified_workbench.py](presenter/serve_unified_workbench.py)
- Exports slide order, timings, speaker notes and the demo route. [leaflab_fifty_manifest_20261030.mjs](presenter/leaflab_fifty_manifest_20261030.mjs)

## `packaging/`

- Builds the expert handoff ZIP from source files, evidence and preview assets. [package_ambitious_demo_expert_20261030.py](packaging/package_ambitious_demo_expert_20261030.py)
