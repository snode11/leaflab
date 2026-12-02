# Scientific truth, assets and implementation map

## Keep populations and meanings separate

| Evidence | Valid presentation | Do not claim |
| --- | --- | --- |
|Tomato historical comparison|Compact133/138 vs Qwen A43 121/138 on exposed development photographs, under different input pipelines|General field-diagnosis accuracy, identical-input causal superiority or Flowers transfer to Tomato|
|Tomato public-photo screen|5/10 source-label matches; Late blight4/7, Early blight1/1, Leaf mold0/2; mixed source-label strength|A representative clinical/field evaluation or a repaired recognizer|
|Tomato background screen|12 exposed photos,36 saved inputs, no top-label flips|Independent new validation or a guaranteed dramatic model change|
|Frozen DINOv2 recognizer|99.61% on1,020 exposed validation images in an earlier comparison|The compact student's official-test result|
|Flowers fixed teaching, official test|A86.8187%, B91.2143%, C91.6900%, D91.5136% mean **macro recall**;6,149 photos,102 classes,3 separately fitted seeds|Accuracy interchangeable with macro recall, a seed ensemble or a measured Tomato gain|
|B−A|+4.3956pp macro recall;98.75% conditional basic interval[3.6805,5.1030];1,182 corrections/417 regressions|1,182 unique independent photographs or a promise every upload improves|
|C−B|+0.4756pp;98.75% interval[0.1001,0.8439]|A large new mechanism demonstrated merely by that score|
|C−D pairing control|+0.1764pp; interval[-0.0692,0.4194], directional/all-seed rule failed|Pairing-specific mechanism proved; equivalence proved; all adaptation useless|
|Flowers adaptive study|12 fixed runs,3 original continuations,9 cost matches completed; overall four benefit criteria not met|Near-zero measurement-qualified feedback is near-zero classification accuracy|
|Bridge VM/REL|Separate supplementary validation comparisons, retaining R/A/N/C results without rerunning them|Repair of the original failed adaptive gates or an official-test confirmation|
|Feature transfer F−C|−0.457516pp mean;95% interval[-1.111111,0.196078];all3 seeds negative;no promotion|A successful new repair or a reason to hide the existing B−A finding|

Study1 A/B/C/D and Study2 Random/Additive/Nested/Cubic are different recipes and
populations. Reused letters are not a pooled leaderboard. All exact precision,
seeds, intervals, class metrics and source trails remain in `evidence/`.

## Where to look in the package

- `evidence/reports/`: authoritative findings/methods/classes, including full
  official-test and supplementary/negative reports.
- `evidence/frozen-source-data/`: exact compact inputs for Tomato, Flowers,
  adaptive measurement, Bridge and the38-stage research catalogue.
- `replay/teaching/`: full source-backed correction/regression exports for all
  four fixed-teaching contrasts; the portable server pages these without fitting.
- `evidence/feature-transfer/`: final analysis and negative report.
- `evidence/native-demo/`: actual A-093 compatibility checks and selected native
  results/exports. Their CPU outputs are not a new accuracy benchmark.
- `assets/catalogue.json` and `assets/photo-index.json`: all13 declared example
  photographs plus210 training class references, with exact bytes/SHA/source
  membership. Actual files may be deduplicated into their canonical packet path.
- `source/`: current complete frontend, local app/runtime/study/storage source,
  focused tests, dependency locks and native asset manifest. No installed
  dependency tree, virtual environment, model weights or full dataset.
- `presentation/`: existing30-concept storyboard and time/word allocation;
  source-backed slide projections. This is not a finished PPTX.
- `screenshots/` and `GALLERY.html`: actual earlier/current captures, labelled
  by build and rejection status. `reference-videos/` are negative references.

## Architecture and entry points

The current working tree includes uncommitted A-093 additions and earlier work;
its Git HEAD alone is not an exact snapshot of the preceding A-092 app.

Frontend: `source/apps/contact/src/`.

- `main.tsx` / `field-guide-entry.ts`: A-093 fresh entry; this is where the
  unapproved replacement of the main opening occurred.
- `light-table/`: preceding connected tools; old entry helper/routes remain.
- `App.tsx`, `navigation.ts`: same-app routing and held state.
- `field-guide/`: new task-separated input/native-result/reference UI; optional
  reusable implementation, not an accepted final design.
- `studies/`, `evidence/`, `walk/`, `demo-experience/`: full research depth.

Python: `source/src/leaflab/`.

- `app/demo.py`: bounded serial worker service and known-ID recovery.
- `demo/runtime.py`, `assets.py`, `flower_guide.py`: exact frozen recognition,
  A17 ordinary/B17 corresponding-view pair, class/source admission and validation.
- `app/field_guide_assets.py`: bounded pinned image catalogue, not similarity.
- `app/context_demo.py`, `saved_trials.py`, `tomato_review.py`: retained Tomato.
- `studies/`: completed-study/contrast/case/catalogue adapters.

Existing native endpoints: POST `/api/demo/jobs` for Tomato, POST
`/api/demo/flower-guides` for an exact A/B pair, with GET recovery of the same
known32-hex command ID. The same image bytes go to both Flowers students. No
teacher/controller/optimizer runs during this inference. Original architecture,
preprocessing, selected epochs, constructor flags and fusion must be preserved.

The native app requires separately admitted local trained weights and the
matching CPU environment. Their small manifest/source/hash map is included;
weight files are deliberately not copied. A full private native installation
is not implied by the portable preview. Ask for specific missing assets rather
than downloading a model zoo or refitting completed experiments.

## Portable review, without ML installation

Open `START_HERE.html` for the offline gallery. To operate the preceding app,
run `python3 RUN_REVIEW.py --version previous` and open its printed loopback URL.
`--version rejected` shows the latest rejected surface; native runs are disabled
and explicitly unavailable, not replaced with invented answers. Current actual
native outputs can be inspected in the screenshots/JSON exports.

The portable server uses standard Python only, exact captured responses and
declared assets. It blocks all POST/PUT/PATCH/DELETE. It does not access the
owner's workspace, download, load a model, train, or contact an external host.
This is a review aid, not the final product. Unknown/missing records remain
unavailable. `VERIFY_PACKAGE.py` checks hashes before use.

## Rights and missing capabilities

Private educational/expert review only. Preserve original dataset/publisher
attribution and per-photo rights. No public deployment/publication permission is
inferred. Catalogue references are training examples, not diagnostic standards,
nearest neighbours, learned attention or proof of why a model answered.
Live acquisition, calibration, segmentation, unknown rejection and improved
field robustness require explicit engineering/research proposals if desired.
