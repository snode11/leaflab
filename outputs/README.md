# LeafLab Outputs Directory

This directory stores two strictly separated classes of artifacts:

1. **Git-tracked compact evidence receipts & reports (51 files, ~4.7 MB):** explicitly allowlisted in `.gitignore` and verified by exact path/SHA256 in `catalog/research-studies.json`, `src/leaflab/research/catalog.py`, and `apps/contact/src/walk/data/pins.json`.
2. **Gitignored local demo assets (75 files, ~58.2 MB):** private retained outputs and demo images provisioned outside Git (see `docs/team_demo_assets.json` and `docs/CURRENT_DEMO_20261102.md`).

> **Do not move, rename, or edit pinned files in place.** The app's research catalog and contact/demo loaders perform strict `O_NOFOLLOW` path checks and SHA256/byte-size verification; altering pinned files causes HTTP `503` verification failures.

---

## 1. Live Demo Archive (Gitignored)

| Directory | Files | Size | Role |
|---|---:|---:|---|
| `decision-playground-assets/` | 1 | ~43.7 MB | Holds `LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip`, read in place by `tools/workshop/serve_counterexample_workshop.py --archive ...` (see [`docs/CURRENT_DEMO_20261102.md`](../docs/CURRENT_DEMO_20261102.md)). |

## 2. Private Demo Evidence Pack (Gitignored, SHA256-Pinned by `docs/team_demo_assets.json`)

| Directory | Files | Size | Role |
|---|---:|---:|---|
| `experiment_studio/` | 1 | ~5.8 MB | `20261024/native-session.raw.json` — saved Tomato trial records for Claim Test & Decision Microscope (`src/leaflab/app/saved_trials.py`). |
| `team_demo/` | 46 | ~3.4 MB | Context-sensitivity images (`context_inputs/01–12`) and historical Tomato demo thumbnails (`historical/T006–T088`). |
| `preservation/` | 2 | ~3.3 MB | Retained Flowers102 final-test outputs (`canonical.json`, `scoring-labels.json`) used by teaching comparison views. |
| `datasets/` | 10 | ~1.9 MB | `tomato_unseen_public_20261024/` — 10 public unseen Tomato leaf photographs (Bugwood/Wikimedia/EPPO). |
| `contact_redesign/` | 1 | ~1.2 MB | `20261022/study-first/session-preservation/flowers-*.json` — retained Flowers study-first session fixture. |
| `leaf_recognition/` *(gitignored subset)* | 4 | ~240 KB | `compact_case_assessment_20261015/selection.json` and `shared_error_audit_20261014/{coverage.csv,inline-sources.json,summary.json}` (also pinned in `src/leaflab/studies/contact_details.py`). |
| `context_trial/` | 5 | ~119 KB | `20261023/run12/` — 12-photo background-sensitivity trial cohort, outlines, scores, and summary (`src/leaflab/app/context_demo.py`). |
| `tomato_unseen/` | 5 | ~49 KB | `20261024/` — unseen public Tomato evaluation cohort, predictions, scores, summary, and verification (`src/leaflab/app/tomato_review.py`). |

## 3. Tracked Research Evidence, Reports & Notes (Git-Tracked, Path/SHA256-Pinned)

| Directory | Files | Size | Role & Pin Authority |
|---|---:|---:|---|
| `leaf_reference/` | 10 | ~2.6 MB | `deployment_20260924/cpu_benchmark.json` + `one_rental_20260923/references/` (940-case historical Qwen pretrained vs. LoRA comparison, manifest + JSONL streams). |
| `reports/` | 7 | ~1.1 MB | Core consolidated comparison reports (`2026-09-21` tomato summary, `2026-09-24` leaf model comparison, `2026-09-25` presentation evidence, `2026-09-27` 15-condition core comparison, `2026-10-08` semantic abstention limitations). Pinned by `src/leaflab/research/catalog.py` & `catalog/research-studies.json`. |
| `analysis/` | 10 | ~430 KB | Audited metrics & readouts: `5546bf0/`, `d7237f9/`, `e428b99/`, `dino_followup_audit_20260926/`, `geometry_source_audit_20260928/`, `second_opinion_source_20261005/`. Pinned by `src/leaflab/research/catalog.py` & `catalog/research-studies.json`. |
| `research_notes/` | 13 | ~163 KB | Chronological execution & diagnostic readouts (`2026-09-24` through `2026-10-15`) covering refinement, DINO audit, geometry/patch training, second-opinion readout, guided reliability, crop continuation, shared error audit, and Flowers102 execution. All 13 SHA256-pinned by `catalog/research-studies.json`. |
| `vast_results/` | 6 | ~161 KB | Small source-gate, completion, and backup verification JSON receipts for `geometry_training_20260928` and `patch_training_20260929`. Pinned by `src/leaflab/research/catalog.py`. |
| `leaf_interactive/` | 1 | ~81 KB | `incumbent_20260925/engineering.json` — compact incumbent engineering runtime record (`src/leaflab/research/catalog.py`). |
| `final_demo/` | 1 | ~20 KB | `20261021/bridge-projection.json` — Flowers adaptive bridge display projection used by completed-studies UI & tests. |
| `leaf_adaptation/` | 1 | ~4 KB | `followup_laptop_b_20260926/cpu_b.json` — laptop CPU benchmark record (`src/leaflab/research/catalog.py`). |
| `leaf_recognition/` *(tracked subset)* | 1 | ~2 KB | `balanced_20261014/completed/comparison.json` — pinned by `catalog/research-studies.json`. |
| `fyp_qwen_hierarchy_ec17c15/` | 1 | ~1 KB | `analysis/summary.json` — historical 360-sample Qwen hierarchy ablation summary (`catalog/research-studies.json`). |
