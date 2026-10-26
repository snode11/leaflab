# Frozen metadata verifiers

Packaged from the existing Main-owned `leaf-reference-preparation` worktree on
14 October 2026. These are **metadata-only** components of the already frozen
diagnostics, not new experiment implementations.

- `score/{protocol,analysis,workflow}.py`: `experiments/leaf_score_adjustment/`.
- `crop/{protocol,geometry,interactions,analysis,workflow}.py`:
  `experiments/leaf_crop_screen/`, including the analysis-v2 saved-score extension.
- Package initializers are retained. Only imports from
  `experiments.leaf_score_adjustment` / `experiments.leaf_crop_screen` are relocated
  to `leaflab.studies._frozen.score` / `.crop`.

The provenance test compares every substantive file with the source worktree
under exactly this import-namespace transformation. No algorithm, score,
threshold, population, offset, candidate or analysis rule changes are introduced.
Native loaders, release operators, acquisitions and GPU authority are NOT packaged.
The importer calls `verify_output`, never the workflow's injectable `run` helper;
the latter is used only by generated tests with a fake scorer and no images.

The original source kits and their verification records remain authoritative:

- `outputs/leaf_recognition/score_adjustment_20261014/source-verification.json`
- `outputs/leaf_recognition/crop_screen_20261014/analysis-v2-source-verification.json`

Real imports additionally require the exact frozen protocol digest. Any future
experiment change requires an explicitly versioned adapter rather than relaxing
this importer. App verification means byte binding and metadata recomputation;
it is not independent observation of a native run or approval to deploy a model.
