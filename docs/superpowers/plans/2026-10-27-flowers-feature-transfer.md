# Flowers feature transfer — implementation plan

> **For agentic workers:** use the executing-plans and test-driven-development
> workflows. Reuse the current isolated worktree and registered persistent
> owners; do not create substitute agents or touch the running demo.

**Goal:** deliver a tested, source-bound preparation plus current GPU/cost
recommendation. No rental, upload, native model execution or training.

**Architecture:** additive `experiments/flowers_feature_transfer/` modules that
reuse authenticated original frozen source by explicit location, with synthetic
mechanics tests under `tests/flowers_feature_transfer/`. Do not fork an entire
old experiment or load real scientific assets locally. Compact preparation
reports belong in `docs/research/`; large assets remain canonical only.

**Specification:** [preparation contract](../specs/2026-10-27-flowers-feature-transfer.md).

## Task 1 — Member A: feature method and bounded runner

- [x] Read the supplied primary protocol and retained source (text only).
- [x] Write failing generated tests for feature normalization/reduction/detach,
  projector/base RNG isolation, shuffle semantics, lambda-zero equivalence,
  base-only export and native/authority fail-closed entry.
- [x] Implement `model.py`, `objective.py`, `protocol.py`, `run.py`, `README.md`
  (and small source-binding utility if necessary), without editing upstream.
- [x] Wire the 12-fit queue, source optimizer/selection, correct feature shards,
  diagnostics (five batches at epochs 1/5/10/20), selected/last state and explicit native preconditions. Native
  execution remains unperformed, not simulated by a passing unit test.
- [x] Observe RED→GREEN; provide a concise source/test handoff.

## Task 2 — Member C: assets and paired analysis

- [x] Inventory required canonical source/cache/image/initializer assets using
  strict metadata and byte hashes only. No NPZ/checkpoint/image deserialization.
- [x] Own only `assets.py`, `analysis.py`, matching `test_assets.py` /
  `test_analysis.py`, and `docs/research/FLOWERS_FEATURE_TRANSFER_ASSETS_20261027.md`.
- [x] Tests first for immutable source binding, train-only target IDs, metadata
  rejection, paired full-seed-vector resampling, per-class metrics/gains/harms,
  and promotion criteria. Use generated fixtures only.
- [x] Expose asset-check and analysis helpers with documented interfaces; tell
  A their names. Distinguish present/hash-authenticated from native-verified.

## Task 3 — Main: pricing and integration

- [x] Read design and record preparation-only authority; 8 MiB storage preflight.
- [x] Verify historical runtime/memory basis and current official GPU pricing.
- [x] Integrate disjoint owner files and run the affected generated suite.
- [x] Obtain one combined independent CV review; fix material issues and rerun
  affected checks. No unrelated demo suite or old custody replay.
- [x] Publish a concise preparation/readiness/cost report and update latest
  project/next/contribution/weekly/registry records once, preserving history.
- [x] Report exact recommendation, estimated duration/spend and pending native
  gates. Wait for a training start instruction; do not rent or run automatically.

Final preparation evidence: 77 generated tests passed in 22.62 seconds;
same combined internal CV review accepted C0/I0/M0 after count-tie and short
identity-timeout corrections. Native execution, actual new runtime/gain and
spending remain unperformed; the GPU recommendation is a planning estimate.
