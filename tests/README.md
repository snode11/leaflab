# Test layout

| Directory | Coverage |
| --- | --- |
| [leaflab/](leaflab/README.md) | Application, storage, and workstation tests. This suite has its own layout guide. |
| [repo/](repo/) | The `project.py` command, storage guard, and pre-commit hook. |
| [experiments/](experiments/) | Standalone experiment modules, the demo benchmark, and visual collection selection. |
| [analysis/](analysis/) | Leaf core comparison reporting and second-opinion feasibility analysis. |
| [leaf_reference/](leaf_reference/) | Reference models, evaluators, exports, and the investigator and full-refinement rental kits. |
| [leaf_refinement/](leaf_refinement/) and [leaf_adaptation/](leaf_adaptation/) | Refinement and adaptation training, evaluation, and campaign runners. |
| [leaf_adaptation_rental/](leaf_adaptation_rental/) and [leaf_dino_followup/](leaf_dino_followup/) | Rental operations, checkpoint relocation, and DINO follow-up experiments and benchmarks. |
| [leaf_second_opinion/](leaf_second_opinion/) | Collection, campaign supervision, analysis, and export. |
| [leaf_inference/](leaf_inference/) and [leaf_interactive/](leaf_interactive/) | Prediction backends, interactive sessions, and reference retrieval. |
| [presentation/](presentation/) | The expert packet, Decision Playground, and counterexample workshop. |

Look for shared builders and fake backends in a suite’s `_support.py` or `_support/` package. Pytest discovers shared fixtures through `conftest.py`. The [standalone acceptance scripts](../scripts/acceptance/) exercise upload descriptions and visual assistant workflows.
