# LeafLab Experiments Directory

This directory contains the Python research packages and experiment producers backing the LeafLab tomato-leaf and Flowers102 studies.

> **Compatibility boundary:** Many packages here are imported directly by `src/leaflab/`, `project.py`, `scripts/`, `tools/`, and `tests/`. Do not rename or move top-level package directories without updating those imports.

## Directory Map by Research Stage

### 1. Core App & Runtime Backends (Imported by `src/leaflab/` & `project.py`)

| Package / Script | Files | Role & Key Consumers |
|---|---:|---|
| `leaf_reference/` | 127 | Core tomato-leaf study suite (compact cross-source training, blindfold/automatic/combined/matched/relative/investigator experiments, deployment bundles). Imported by `src/leaflab/`, `project.py`, `scripts/`, and 100+ tests. See [`leaf_reference/README.md`](leaf_reference/README.md). |
| `leaf_refinement/` | 13 | Controlled DINOv2 feature cache, preprocessing, encoder admission, and refinement campaign. Imported by `src/leaflab/curation/`, `src/leaflab/evidence/`, `src/leaflab/leaf_guidance/`, `project.py`, and `leaf_adaptation/`. See [`leaf_refinement/README.md`](leaf_refinement/README.md). |
| `leaf_inference/` | 4 | Explicit local CPU inference workflow & backends (`compact` / `dino`). Imported by `src/leaflab/app/server.py`, `src/leaflab/models/legacy.py`, `src/leaflab/leaf_guidance/`, and `project.py`. |
| `leaf_interactive/` | 12 | Local leaf inspection adapter, incumbent model hooks, and reference browser. Imported by `src/leaflab/evidence/lens.py`, `src/leaflab/models/legacy.py`, and `project.py`. See [`leaf_interactive/README.md`](leaf_interactive/README.md). |
| `leaf_evidence_audit/` | 3 | Evidence-audit operator package. Imported by `src/leaflab/audit/`. See [`leaf_evidence_audit/README.md`](leaf_evidence_audit/README.md). |
| `leaf_evidence_guided/` | 3 | Guided recognition operator package. Imported by `src/leaflab/recognition/`. See [`leaf_evidence_guided/README.md`](leaf_evidence_guided/README.md). |

### 2. DINO Adaptation & Rental Campaigns

| Package / Script | Files | Role & Key Consumers |
|---|---:|---|
| `leaf_adaptation/` | 10 | Trainable DINO source-screen campaign, protocol, training, and evaluation. Imported by `leaf_dino_followup/` and `scripts/package_second_opinion_source.py`. See [`leaf_adaptation/README.md`](leaf_adaptation/README.md). |
| `leaf_adaptation_rental/` | 8 | CUDA rental operator, bundle, backup, and relocation utilities for DINO adaptation. Imported by `leaf_dino_followup/` and `scripts/package_second_opinion_source.py`. See [`leaf_adaptation_rental/README.md`](leaf_adaptation_rental/README.md). |
| `leaf_dino_followup/` | 14 | Fixed complete-batch DINO follow-up campaign and laptop CPU benchmarking. Imported by `leaf_dino_core.py` and `tests/leaf_dino_followup/`. See [`leaf_dino_followup/README.md`](leaf_dino_followup/README.md). |
| `leaf_dino_core.py` | 1 | Pinned plain-DINO CPU interface; imported by `leaf_inference/backends.py`. |
| `leaf_demo_benchmark.py` | 1 | Source-only CPU/engineering latency benchmark script; tested by [the benchmark tests](../tests/experiments/test_leaf_demo_benchmark.py). |

### 3. Second-Opinion, Reliability Distillation & Qwen Diagnostics

| Package / Script | Files | Role & Key Consumers |
|---|---:|---|
| `leaf_second_opinion/` | 25 | Source-only selective second-opinion study (contracts, selector, replay, CUDA smoke kit, analysis CLI). Imported by `scripts/second_opinion_*` and `tests/leaf_second_opinion/`. |
| `reliability_distillation/` | 31 | Reliability distillation, boundary census, native coreset/embedding, and Qwen teacher scoring/expansion pipelines. Imported by `src/leaflab/reliability/native_contracts.py`. |
| `leaf_qwen_diagnostic/` | 11 | Offline Qwen input diagnostic preparation, observer, and native control authority. Standalone diagnostic package (imports `leaf_second_opinion`). See [`leaf_qwen_diagnostic/README.md`](leaf_qwen_diagnostic/README.md). |

### 4. Flowers102 Teaching Bridge & Unseen/Context Screens

| Package / Script | Files | Role & Key Consumers |
|---|---:|---|
| `teaching_bridge/` | 5 | Additive missing-only Flowers102 teaching bridge (view-matched & relative teaching targets/analysis). Referenced by `tools/packaging/package_ambitious_demo_expert_20261030.py`. |
| `context_trial.py` | 1 | Twelve-photo frozen-CPU background-sensitivity screen; tested by `tests/leaflab/demo/test_context_trial.py`. |
| `tomato_unseen.py` | 1 | Bounded full-frame public-photo evaluation of the frozen demo; tested by `tests/leaflab/demo/test_tomato_unseen.py`. |
| `tomato_overlap.py` | 1 | Standalone utility reading prior fingerprint metadata in place without copying datasets. |
| `tomato_public_sources.py` | 1 | Standalone bounded CC-photo discovery/acquisition helper for public tomato-leaf photos. |
| `visual_collection_selection/` | 4 | Prospective visual collection selection metrics & protocol. Tested by `tests/experiments/test_visual_collection_selection.py`. See [`visual_collection_selection/README.md`](visual_collection_selection/README.md). |
