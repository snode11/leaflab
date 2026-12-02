# LeafLab Documentation Index

All documentation for `leaflab` is organized below by role and compatibility status.

> **Compatibility boundary:** Files marked **(SHA256/code-pinned)** are read directly at their exact paths and verified by byte size / SHA256 by `catalog/research-studies.json`, `src/leaflab/studies/contact_details.py`, `src/leaflab/research/catalog.py`, `apps/contact`, `apps/presenter`, or `tools/`. Keep their paths and bytes unchanged.

---

## 1. Current Entry & Active Guides

- [`CURRENT_DEMO_20261102.md`](CURRENT_DEMO_20261102.md) — **Start here:** current desktop demo setup, operation, and verification (2 November 2026).
- [`UNIFIED_WORKBENCH_TEAM.md`](UNIFIED_WORKBENCH_TEAM.md) *(code-referenced)* — Unified connected workbench team review guide.
- [`team_demo_assets.json`](team_demo_assets.json) *(code-referenced)* — Exact SHA256 descriptor for the private team demo evidence pack.
- [`guides/TEAM_DEMO.md`](guides/TEAM_DEMO.md) — Earlier 26 October retained-only team demo setup and test guide.
- [`guides/SETUP.md`](guides/SETUP.md) — Developer environment setup and model-free generated test commands.
- [`guides/ASSETS_AND_RIGHTS.md`](guides/ASSETS_AND_RIGHTS.md) — Obtaining optional datasets/checkpoints, attribution, and admission rights *(merged from `TEAM_ASSET_SETUP.md` + `OPTIONAL_ASSETS.md`)*.
- [`guides/GIT_STORAGE.md`](guides/GIT_STORAGE.md) — Git storage guardrails and cleanup policy.
- [`guides/CONTRIBUTING.md`](guides/CONTRIBUTING.md) — Contribution workflow and scientific boundary rules.
- [`guides/2026-10-04_second_opinion_source_campaign.md`](guides/2026-10-04_second_opinion_source_campaign.md) *(code-referenced)* — Second-opinion source-only campaign package format.

---

## 2. Research Evidence & Papers (`docs/research/`)

### Primary Findings, Reviews & Papers *(SHA256/code-pinned where noted)*
- **Flowers102 Final Test & Synthesis:**
  - [`research/FLOWERS102_RESEARCH_REVIEW.md`](research/FLOWERS102_RESEARCH_REVIEW.md) *(pinned)*
  - [`research/FLOWERS102_FINAL_TEST_FINDINGS.md`](research/FLOWERS102_FINAL_TEST_FINDINGS.md) *(pinned)*
  - [`research/FLOWERS102_FINAL_TEST_METHODS.md`](research/FLOWERS102_FINAL_TEST_METHODS.md) *(pinned)*
  - [`research/FLOWERS102_FINAL_TEST_CLASSES.md`](research/FLOWERS102_FINAL_TEST_CLASSES.md) *(pinned)*
  - [`research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md`](research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md) *(pinned)*
- **Flowers102 Stage Findings (all pinned by `catalog/research-studies.json`):**
  - [`research/FLOWERS102_BASELINE_FINDINGS.md`](research/FLOWERS102_BASELINE_FINDINGS.md)
  - [`research/FLOWERS102_DINOV2_FINDINGS.md`](research/FLOWERS102_DINOV2_FINDINGS.md)
  - [`research/FLOWERS102_COVERAGE_FINDINGS.md`](research/FLOWERS102_COVERAGE_FINDINGS.md) & [`research/FLOWERS102_COVERAGE_BRANCH_FINDINGS.md`](research/FLOWERS102_COVERAGE_BRANCH_FINDINGS.md)
  - [`research/FLOWERS102_PAIRED_BRANCH_FINDINGS.md`](research/FLOWERS102_PAIRED_BRANCH_FINDINGS.md)
  - [`research/FLOWERS102_SOFT_FUSION_FINDINGS.md`](research/FLOWERS102_SOFT_FUSION_FINDINGS.md)
  - [`research/FLOWERS102_DISTILLATION_FINDINGS.md`](research/FLOWERS102_DISTILLATION_FINDINGS.md)
  - [`research/FLOWERS102_VIEW_TRANSFER_FINDINGS.md`](research/FLOWERS102_VIEW_TRANSFER_FINDINGS.md) & [`research/FLOWERS102_VIEW_TRANSFER_METHODS.md`](research/FLOWERS102_VIEW_TRANSFER_METHODS.md)
  - [`research/FLOWERS102_FINAL_EVALUATION_FINDINGS.md`](research/FLOWERS102_FINAL_EVALUATION_FINDINGS.md)
  - [`research/FLOWERS102_PARITY_COMPATIBILITY_FINDINGS.md`](research/FLOWERS102_PARITY_COMPATIBILITY_FINDINGS.md)
  - [`research/FLOWERS102_VALIDATION_REPLAY_V2_FINDINGS.md`](research/FLOWERS102_VALIDATION_REPLAY_V2_FINDINGS.md)
- **Phase II Adaptive Teaching Policy:**
  - [`research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md`](research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md) *(pinned)*
  - [`research/PHASE_II_TEACHING_NORMALIZED_STUDY_FAILURE_20261019.md`](research/PHASE_II_TEACHING_NORMALIZED_STUDY_FAILURE_20261019.md) *(pinned)*
  - [`research/PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md`](research/PHASE_II_TEACHING_POLICY_PILOT_PROTOCOL.md) *(pinned)*
  - [`research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md`](research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md) *(code-referenced)*
- **Second-Opinion Study & Tomato Guidance:**
  - [`research/SECOND_OPINION_PAPER.md`](research/SECOND_OPINION_PAPER.md) — Draft paper: *When a Second Opinion Hurts*.
  - [`research/all_arms_by_panel.csv`](research/all_arms_by_panel.csv) *(code-referenced)* & [`research/second_opinion_summary.json`](research/second_opinion_summary.json).
  - [`research/LEAFLAB_BALANCED_GUIDANCE_RUN.md`](research/LEAFLAB_BALANCED_GUIDANCE_RUN.md) *(code-referenced)*.
- **Completed-Studies Evidence Register:**
  - [`finishing/2026-10-20/evidence-register.json`](finishing/2026-10-20/evidence-register.json) *(SHA256-pinned across backend & Contact tests)*.

### Merged Intermediate Research Archives (`docs/research/archive/`)
49 unpinned intermediate methods, readiness checklists, specs, class appendices, and GPU/VM ops logs losslessly merged into 7 thematic files:
- [`research/archive/FLOWERS102_METHODS_AND_SPECS.md`](research/archive/FLOWERS102_METHODS_AND_SPECS.md) *(11 files)*
- [`research/archive/FLOWERS102_READINESS_AND_PARITY.md`](research/archive/FLOWERS102_READINESS_AND_PARITY.md) *(7 files)*
- [`research/archive/FLOWERS102_INTERMEDIATE_CLASSES.md`](research/archive/FLOWERS102_INTERMEDIATE_CLASSES.md) *(3 files)*
- [`research/archive/PHASE_II_TEACHING_SPECS_AND_REVIEW.md`](research/archive/PHASE_II_TEACHING_SPECS_AND_REVIEW.md) *(5 files)*
- [`research/archive/PHASE_II_TEACHING_PILOT_AND_PROFILE.md`](research/archive/PHASE_II_TEACHING_PILOT_AND_PROFILE.md) *(8 files)*
- [`research/archive/PHASE_II_TEACHING_GPU_AND_VM_OPS.md`](research/archive/PHASE_II_TEACHING_GPU_AND_VM_OPS.md) *(9 files)*
- [`research/archive/LEAFLAB_TOMATO_RUN_GUIDES.md`](research/archive/LEAFLAB_TOMATO_RUN_GUIDES.md) *(6 files)*

---

## 3. Presenter & Expert Handoff Packages *(Code-Referenced)*

- [`presenter-live/`](presenter-live/) — Live presenter scripts (`INTEGRATION.md`, `PRESENTATION_RUN_OF_SHOW.md`, `PRESENTER_SCRIPT.md`) consumed by `apps/presenter/`.
- [`expert_demo_handoff/2026-10-30-ambitious/`](expert_demo_handoff/2026-10-30-ambitious/) — External expert demo commission brief (`00_`–`09_*.md`) and review/verification scripts (`RUN_REVIEW.py`, `VERIFY_PACKAGE.py`) consumed by `tools/workshop/serve_decision_playground.py` and `tests/presentation/`.

---

## 4. Merged Historical Archives (`docs/archive/`)

- [`archive/2026-10-06_earlier_handoff_overview.md`](archive/2026-10-06_earlier_handoff_overview.md) — 6 October 2026 handoff overview *(merged from `CURRENT_STATUS`, `ACADEMIC_CONTEXT`, `RESEARCH_PLAN`, `RESEARCH_VIEW`, `RESEARCH_EVIDENCE`, `IMAGE_DESCRIPTIONS`)*.
- [`archive/design_specs_and_plans_202610.md`](archive/design_specs_and_plans_202610.md) — 26–30 October 2026 workbench design specs & plans *(merged from `docs/superpowers/`)*.
- [`archive/demo-iterations/`](archive/demo-iterations/) — 35 dated QA, review, and verification logs merged into 5 chronological digests:
  - [`2026-10-05_06_early_verification.md`](archive/demo-iterations/2026-10-05_06_early_verification.md) *(2 files)*
  - [`2026-10-26_27_team_demo_and_light_table.md`](archive/demo-iterations/2026-10-26_27_team_demo_and_light_table.md) *(11 files)*
  - [`2026-10-28_teaching_and_field_guide.md`](archive/demo-iterations/2026-10-28_teaching_and_field_guide.md) *(9 files)*
  - [`2026-10-29_connected_demo_and_unified_workbench.md`](archive/demo-iterations/2026-10-29_connected_demo_and_unified_workbench.md) *(7 files)*
  - [`2026-10-30_decision_playground.md`](archive/demo-iterations/2026-10-30_decision_playground.md) *(6 files)*

---

## 5. Project Governance & Chronological Logs (`docs/project-logs/`)

- [`project-logs/registers_and_source_of_truth.md`](project-logs/registers_and_source_of_truth.md) *(merged from `source_of_truth.md`, `open_questions.md`, `risk_register.md`, `rubric_matrix.md`)*
- [`project-logs/assignment_register.md`](project-logs/assignment_register.md)
- [`project-logs/contribution_matrix.md`](project-logs/contribution_matrix.md)
- [`project-logs/decisions.md`](project-logs/decisions.md)
- [`project-logs/next_actions.md`](project-logs/next_actions.md)
- [`project-logs/project_status.md`](project-logs/project_status.md)
- [`project-logs/thread_registry.md`](project-logs/thread_registry.md)
- [`project-logs/weekly_reports.md`](project-logs/weekly_reports.md)

---

## Related Indexes

- Repository entry: [`../README.md`](../README.md)
- Experiment packages & scripts: [`../experiments/README.md`](../experiments/README.md)
- Outputs & evidence artifacts: [`../outputs/README.md`](../outputs/README.md)
