# Earlier Team Handoff & Research Overview (6 October 2026)

Historical overview documents from the 6 October 2026 private team handoff (superseded as primary demo instructions by [the current demo guide](../CURRENT_DEMO_20261102.md)).

Merged from **6** original documents (full text preserved losslessly).

## Contents

- [CURRENT_STATUS.md — Current team handoff — 6 October 2026](#current-team-handoff--6-october-2026)
- [ACADEMIC_CONTEXT.md — Academic context and evidence limits](#academic-context-and-evidence-limits)
- [RESEARCH_PLAN.md — Second-opinion research: completed work and remaining gates](#second-opinion-research-completed-work-and-remaining-gates)
- [RESEARCH_VIEW.md — Research: use the retained results](#research-use-the-retained-results)
- [RESEARCH_EVIDENCE.md — Research evidence included for display](#research-evidence-included-for-display)
- [IMAGE_DESCRIPTIONS.md — Describe image](#describe-image)

---

## CURRENT_STATUS.md — Current team handoff — 6 October 2026

> Original path: `docs/CURRENT_STATUS.md`

## Current team handoff — 6 October 2026

This is the small private collaboration repository, not a copy of the owner's
whole research workspace. Start with [README](../../README.md) and [SETUP](../guides/SETUP.md).
The [latest app verification](demo-iterations/2026-10-05_06_early_verification.md#app-handoff-verification--6-october-2026) records the actual checks
and separates them from the older baseline receipts.

### What teammates can do now

| Task | Included / required |
|---|---|
| Read all retained model comparisons, runtime and development studies | Research: 15 conditions × 3 separate dataset panels, small bundled evidence; no model run |
| Describe an ordinary photo | Upload/preview/history code included; new text generation requires pinned Qwen base and compatible local Mac runtime, not bundled |
| Inspect model changes, save/reopen reports, export HTML/CSV/JSON | Included 940-row historical comparison; no weights or GPU needed; previews omitted |
| Work on the browser UI, persistence, APIs and tests | App source plus generated fixtures; use your own local workspace |
| Import and preview a new image | Pillow and your image; this alone does not classify it |
| Classify a new image with the trained specialist or Qwen | Request exact project states/admission metadata; obtain permitted public bases separately; native setup is not bundled |
| Read the latest academic findings | [Paper](../research/SECOND_OPINION_PAPER.md), [aggregate summary](../research/second_opinion_summary.json), [all-arm table](../research/all_arms_by_panel.csv) |
| Develop second-opinion research code without a GPU | Retained implementation and generated tests below; no real study is run |
| Reproduce or fine-tune models | Source is included, but ask the owner for exact preparation/checkpoint/provenance inputs and agree a separate bounded run; not turnkey |

The October 6 refresh adds the accepted upload-first Describe image and read-only
Research pages. [Describe image](#describe-image) remains distinct from
Leaf comparison and [Research](#research-use-the-retained-results). No app router was promoted;
opening the app does not download assets or run a model. The October 5 research
implementation, paper and selected results remain unchanged.

### Latest scientific result

The fixed source-only study completed: 580 images / 452 groups, 16 model loads,
6,389 prediction attempts and 252 CPU selector fits. These are not 252 newly
trained vision models. The excluded 138 validation and 940 comparison images
were not part of this source study; the app's older 940-row comparison is a
separate evidence population.

Compact classified 535/580 correctly; the fixed pretrained Qwen condition
classified 105/580 correctly. At the 20% per-fold ceiling, full benefit routing
used 10 calls, corrected 2 errors and introduced 5 harms. No nonzero-budget arm
improved overall correctness. The specialist remains the default; automatic
Qwen override was not promoted. Qwen's concentrated outputs are observed,
not a diagnosed universal model defect.

This is exploratory source-development evidence: cached expert-training
ancestry and exposure limit generalization, no bootstrap is reported, and
component cost replay is incomplete—not measured total routed latency. The
paper is an AI-assisted draft for human review, not a novelty or submission
certificate. Read all limitations before quoting results.

### Generated research checks

Optional environment, separate from ordinary app use; these commands install
small scientific/development dependencies from your configured package index,
not models or datasets. Use Python 3.11:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-research.txt
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/src" .venv/bin/python -B -m pytest -q \
  tests/leaf_second_opinion/test_contracts_admission.py \
  tests/leaf_second_opinion/test_features.py \
  tests/leaf_second_opinion/test_selector.py \
  tests/leaf_second_opinion/test_evaluation_replay.py \
  tests/leaf_second_opinion/test_source_package.py \
  tests/leaf_second_opinion/test_source_campaign_cli.py \
  -p no:cacheprovider
```

These exercise generated rows/fake interfaces, source-package closure and
missing-authority refusal. They do not access real image/model payloads or
reproduce accuracy. Older/full test trees can require optional assets or native
dependencies; they are not the onboarding command. No active run approval or
model runtime is shipped. Do not run native collect/train/inference merely to
check setup. The [historical campaign guide](../guides/2026-10-04_second_opinion_source_campaign.md)
describes a gated package format; its preparation-time statements are dated
context, not a claim that the recorded study remains unfinished.

### Files deliberately kept out

Datasets/images, pretrained weights, trained checkpoints/adapters, raw result
archives, virtual environments, caches, private SQLite stores, sessions,
credentials and active rental/operator state remain outside Git. Only selected
historical completion facts appear in explicitly labeled display projections;
see [Research evidence packaging](#research-evidence-included-for-display). Obtain publicly
downloadable assets using [TEAM_ASSET_SETUP](../guides/ASSETS_AND_RIGHTS.md#getting-datasets-and-model-files); request only
the necessary project-specific artifacts from the owner. A private repository
does not itself grant dataset/model redistribution rights.

The aggregate JSON is a clearly labeled selection of existing summary fields,
not a replacement for original receipts. The CSV is byte-preserved. The paper
body/tables/references are unchanged; its access appendix is adapted for this
checkout. Original full evidence, reviews and source-of-truth records remain
with the owner. Frozen historical evidence and the initial
[manifest](../../HANDOFF_MANIFEST.json)/[verification](../../VERIFICATION.json) are
preserved; they describe the original baseline, not this later revision.

### Collaboration and remaining human actions

Follow [CONTRIBUTING](../guides/CONTRIBUTING.md): one focused branch and pull request,
relevant tests, exact changed files and honest limitations. Preserve scientific
identities and protocol decisions; do not force-add ignored assets. Repository
access is owner-managed. The owner needs each teammate's GitHub username before
inviting them; no invitations or public release are implied by this handoff.

The next useful work is a teammate clone/start/test walkthrough and an assigned
code or writing contribution. Additional rentals, experiments or an automatic
training bootstrap are not prerequisites for sharing this version.

---

## ACADEMIC_CONTEXT.md — Academic context and evidence limits

> Original path: `docs/ACADEMIC_CONTEXT.md`

## Academic context and evidence limits

Updated 5 October 2026. [Current status](#current-team-handoff--6-october-2026) indexes the selected
reports, paper and delivery checks. This page attributes accepted findings; it
does not recompute them or certify native reproduction on the reader's machine.

The BSc project umbrella is **Image Classification and Analysis Using General
Vision-Language Models versus Specialized Models**. The current app contribution
combines upload-first behavioral testing with a retained model-change Inspector.
Neither a polished screen nor a successful generated test establishes new model
accuracy or algorithmic novelty.

### Included historical evidence

- [24 September comparison](../../outputs/reports/2026-09-24_leaf_model_comparison.md)
  and [JSON](../../outputs/reports/2026-09-24_leaf_model_comparison.json).
- [27 September core comparison](../../outputs/reports/2026-09-27_leaf_core_comparison.md)
  and [JSON](../../outputs/reports/2026-09-27_leaf_core_comparison.json).

The original 3 October baseline retained 21 small output files. Eleven authenticate the Inspector's
940 paired Qwen pretrained/LoRA rows; eight additional unique source JSONs and two
Markdown reports support interpretation. They are not a complete producer archive,
checkpoint bundle or future selector training set. Historical report/catalog links
may reference omitted material and are preserved as evidence, not portable guides.
The current refresh adds only Main's explicitly selected small evidence, listed
in CURRENT_STATUS; the original HANDOFF_MANIFEST/VERIFICATION remain unchanged.

The bounded labels are `early_blight`, `late_blight`, `leaf_mold`. The original roles
remain 580 source-training, 138 **exposed** validation and 940 comparison cases
(PlantCity 842, PlantSeg 39, Imtiaz 59). Dataset annotations are not new expert
diagnoses. The exposed validation/comparison panels are not pristine new tests.

Inspector Improved/Regressed categories require two valid outputs. Invalid/errors
remain in the complete accuracy denominator and unresolved category; improved minus
regressed need not equal total accuracy change. Filters do not redefine that
denominator. Missing/conflicting identities block publication, not silently shrink it.

### What the Test Bench means

Manual checks use original, encoding control, brightness factors 0.85 and 1.15,
and bounded mild blur. The three modified views compare with
the encoding control, not the original encoding. A changed output is sensitivity,
not proven error; an unchanged output may still be wrong. Invalid/unattempted
comparisons are unavailable, never stable. Scores are uncalibrated; Qwen has no
invented confidence. The same original-file digest does not imply identical tensors.

The app's new MPS/FP16/eager pretrained Qwen classifier is distinct from historical
CUDA/BF16 conditions and from captions. Its runtime acceptance is not bundled or
transferable merely because source code is present. Specialist internal multi-view
processing is not the same as the five explicit app views. No healthy/OOD rejection,
field reliability, diagnosis, treatment advice or causal benefit is established.

### Research and contribution

[RESEARCH_PLAN.md](#second-opinion-research-completed-work-and-remaining-gates) now records the completed exploratory source
study, rather than an unexecuted audit proposal. On 580 source-development images
in 452 groups, Compact was correct on 535 and pretrained Qwen on 105. At the
declared 20% ceiling, full benefit routing made ten calls, corrected two errors
and introduced five (net −3); the cheap S-only learner reached the same correct
count using three calls. Confidence used 115 calls with 12 corrections/54 harms.
No realized nonzero-budget arm improved overall correctness. Retain the specialist
default; these results do not promote automatic Qwen overrides.

This population is not the Inspector's 940-case panel. Cached expert-training
ancestry crosses selector evaluation folds, and model selection/source data were
exposed: the source readout is not leakage-free nested evaluation. No bootstrap
intervals were emitted. Component timing is incomplete; fewer calls are not proven
lower total cost. Qwen's 558 early-blight outputs were parser-valid, but their
cause remains unknown. Do not infer a prompt/hardware/mapping defect or universal
VLM failure from this observation. Oracle headroom is not learned performance;
uncertainty is not benefit.

The accepted descriptive readout and paper draft are indexed in CURRENT_STATUS.
Operational study completion and successful software repair do not mean scientific
improvement. The paper is a draft for human review, not a published article or
institutionally approved submission. New causal diagnosis, data/model changes,
experiments and native inference are not authorized by sharing this repository.

Member A owns data/specialists; B VLM/runtime; C evaluation/reproducibility; Main
integrates. Preserve implementation/review/integration attribution and negative
results. These project role labels include AI-team activity, not evidence of
human student authorship. Students remain responsible for understanding, revision,
contribution attribution, citations, applicable AI
disclosure and human submission review. This handoff supports implementation depth,
reproducibility and viva traceability, not guaranteed novelty, grades, authorship,
institutional approval or publication. Private distribution is not a rights waiver.

---

## RESEARCH_PLAN.md — Second-opinion research: completed work and remaining gates

> Original path: `docs/RESEARCH_PLAN.md`

## Second-opinion research: completed work and remaining gates

Updated 5 October 2026. This page supersedes the earlier proposal-only roadmap.
[Current status](#current-team-handoff--6-october-2026) indexes the selected evidence and paper
delivered with this refresh. It does not grant permission to execute another study.

### Question and implementation

Can information available **before** a Qwen call identify a likely correction
rather than a harmful override? Uncertainty alone is not incremental benefit:
an uncertain specialist can still be more accurate than the second model.

The completed source study fixed Compact `cross_source` as the primary expert,
DINO B as auxiliary evidence and pretrained Qwen3-VL-4B as the second opinion.
It used 580 exposed source-development images in 452 groups, historical held
folds of 197/193/190 images, and the ordered labels
`early_blight, late_blight, leaf_mold`. The 138 exposed validation images,
940 comparison cases and Rachin images were excluded from this study.

Pre-call feature blocks were specialist confidence/margin/entropy (S), DINO
signals and disagreement (D+A), and fixed encoding/brightness/blur responses (T).
Four configurations were S, S+D+A, S+T and S+D+A+T. Two logistic models estimated
correction probability minus harmful-override probability; matched difficulty
targets and fixed confidence/entropy/disagreement/transform controls were retained.
Truth, source IDs, Qwen answers, filenames and post-call timings were not router
features. Group/image identities supported joining, splits and deterministic ties.

The frozen accounting was 6,380 production predictions plus nine cold-timing
attempts, 16 model loads and 252 selector fits. Expert models were not trained
by this study; no final deployment selector was fitted. Call ceilings were
0/5/10/20/40/100%, applied within folds. Benefit policies could make fewer calls
when predicted benefit was nonpositive. Equal ceilings are not matched actual
calls or matched total cost.

### Completed milestones

| Milestone | Current status | What it does not establish |
|---|---|---|
| Cached 940-case feasibility audit | Completed; exposed retrospective pairing | A new untouched test or learned benefit |
| Source-only finite protocol and implementation | Completed with generated/runtime verification | General model readiness on another machine |
| Fixed 580-image collection and selector analysis | Completed; accepted descriptive negative readout | Leakage-free nested generalization |
| Paper synthesis | Draft complete; human academic review pending | Institutional approval, publication or human authorship |
| Automatic app routing | Not promoted | No hidden default Qwen override |
| Independent validation/new experiment | Not authorized by this handoff | No scheduled GPU run or turnkey training |

### Main finding

For this source cohort, specialist-only was correct on 535/580 images and
pretrained Qwen on 105/580. All Qwen strings were parser-valid; 558 predicted
early blight. That concentration is observed, not a diagnosed hardware, prompt
or mapping defect.

At the declared 20% ceiling (39+38+38=115 maximum calls):

| Strategy | Actual calls | Corrections | Harms | Net correct change |
|---|---:|---:|---:|---:|
| Specialist-only | 0 | 0 | 0 | 0 |
| Low confidence | 115 | 12 | 54 | −42 |
| Cheap S-only benefit | 3 | 0 | 3 | −3 |
| Full S+D+A+T benefit | 10 | 2 | 5 | −3 |

No realized nonzero-budget arm improved overall correctness. The full method
avoided much of the confidence rule's harm but did not beat specialist-only;
its equal correct count with the cheap control does not justify added complexity.
Keep the specialist default and preserve unsuccessful policies.

Corrections minus harms equals final correct count minus specialist correct
count. This is an accuracy accounting identity, not a macro-F1 formula or a new
routing objective. Macro-F1 must be reconstructed from the complete fixed-label
confusion matrix. Invalid/failed Qwen calls retain their status and consume cost;
operational fallback is distinct from raw standalone scoring.

### Limits that must travel with the result

Cached expert-training ancestry crosses selector evaluation folds, and
historical selection was exposed. Held-selector diagnostics are not leakage-free
nested expert-and-selector evaluation. The study emitted no bootstrap intervals;
no significance, equivalence or powered pass follows.

Source/group-weighted gains differ from pooled image gains. Transformed views,
folds and repeated policy decisions are not additional independent populations.
Recorded component-cost replay is incomplete; missing router/read/transfer/parse
costs are not zero, and overlapping durations cannot be added together. Fewer
calls do not establish lower end-to-end cost or latency.

The historical CUDA/BF16/SDPA Qwen recipe is not the app's separately admitted
MPS/FP16/eager profile. A valid label string is not an accurate diagnosis. No
healthy/OOD rejection, field validity, universal VLM conclusion or deployable
routing improvement is claimed.

### What teammates should do now

1. Use the metadata-first app and inspect the selected evidence through
   [CURRENT_STATUS.md](#current-team-handoff--6-october-2026).
2. Read/revise the paper with the actual human authors: verify understanding,
   contribution attribution, citations and applicable AI-use disclosure.
3. Develop bounded software changes with generated fixtures and the checks in
   [SETUP.md](../guides/SETUP.md); retain the original scientific bytes.
4. Request exact missing checkpoint/provenance files only for a separately
   selected task. [TEAM_ASSET_SETUP.md](../guides/ASSETS_AND_RIGHTS.md#getting-datasets-and-model-files) describes owner and
   publisher routes, not a complete training-input reconstruction.

A causal study of Qwen's concentration, a new model/prompt, independent nested
evaluation or automatic routing would need a separate frozen question, population,
controls, failure/cost accounting, access decision and resource allowance.
Do not manufacture a favorable result by replacing the primary pair, training
on exposed comparisons or silently revising the historical prompt.

Main coordinates; A owns specialists/data, B VLM/runtime and C evaluation.
Learning to defer and routing/cascading have prior literature; the linked paper
provides the bounded citations. This handoff adds no first-router claim, inherited
theoretical guarantee, public release permission or immediate experimental queue.

---

## RESEARCH_VIEW.md — Research: use the retained results

> Original path: `docs/RESEARCH_VIEW.md`

## Research: use the retained results

Start the app using [SETUP](../guides/SETUP.md), then choose **Research** in the sidebar.
This page reads bundled small evidence. It needs no weights, GPU or dataset
download, and creates no inference job or report merely by opening it.

### Model comparisons

Choose PlantCity (842 images), PlantSeg (39) or Imtiaz (59). Each table shows
fifteen recorded conditions, including specialists and VLMs. Expand **Evidence**
for the relative record path and pointer. Sources are separate: no pooled
headline or universal winner. Imtiaz has only one leaf-mold image.

Accuracy and Macro-F1 display percentages. Some rows are three-training-seed
means with sample SD; others are single conditions. SD is not a confidence
interval, and missing SD is not zero. Architectures, recipes and training
budgets differ. These examined panels are not fresh field validation.

Selected checkpoints are separate from the seed means. Their checkpoint byte
size is not RAM usage; historical retained evidence does not prove local model
readiness. **Inspect Qwen 4B changes** opens the 940-image Model Change Inspector.
It compares the one retained pretrained/LoRA pair, not every table condition.
Saved reports and selected report exports remain available without inference.
Dataset image previews are omitted from this source/metadata repository.

### Runtime and development

Measured runtime retains the recorded hardware, precision, units and measurement
scope for DINO B, Compact classifier and Compact application. The different
operations are not an equal-task speed ranking. Missing timings stay unmeasured.

Development studies retain Anchored DINO, Geometry, Patch and source-only second
opinion. Expand their recorded metrics/rules. A completed source no-go is a
scientific negative result, not a crashed job or promoted model. Geometry/Patch
six-cell weighting differs from second-opinion group-within-source weighting.
Cached ancestry, exposed data, uncertainty and incomplete replay-cost caveats
remain visible. No healthy/unknown screening or treatment claim is supported.

### Small document exports

Explicit buttons download only the core narrative, accepted second-opinion
narrative or all-arm CSV. No model, dataset or raw result archive is included.
These fixed documents are also directly readable under the paths in
[the catalog](../../src/leaflab/research/catalog.py). Use an ordinary browser if
an embedded browser cancels a download; the local UI acceptance observed that
limitation, without establishing its cause.

**Refresh evidence** reads again; it does not rerun or repair research. Missing,
unsafe or conflicting evidence makes only its dependent card unavailable. Do
not invent replacement values or weaken the checks. This checkout includes
the eighteen JSON dependencies and three documents; three JSON files are
clearly labeled sharing projections, not original verification receipts.
Read [RESEARCH_EVIDENCE](#research-evidence-included-for-display) for exact provenance and limits.

For a new photo use [Describe image](#describe-image), a separate explicit
local Qwen task requiring its own assets/runtime. Research results are not
automatically passed to Qwen. This feature improves evidence usability, not
scientific novelty, accuracy, general-domain diagnosis or deployment validity.

---

## RESEARCH_EVIDENCE.md — Research evidence included for display

> Original path: `docs/RESEARCH_EVIDENCE.md`

## Research evidence included for display

The finite eighteen-JSON/three-document list is code-owned in
[catalog.py](../../src/leaflab/research/catalog.py). All result populations, labels,
metrics, rules, uncertainty and scientific conclusions remain retained values.
No original archive, model, dataset, private workspace or executable approval
is bundled. Hash references to omitted artifacts are not those artifacts.

Ten JSON inputs and the core narrative were already in the October3 baseline.
This refresh adds byte-original Geometry audit, Geometry/Patch source gates
and completion inventories, the accepted second-opinion narrative and exact
all-arm CSV. Original gates and their SHA bindings are not rewritten.

Three other JSON inputs are deliberately **derived display copies, not original
verification receipts**. Each has `sharing_provenance` with the original relative
path/SHA256, retained fields, omitted fields and any nested field selection:

- Geometry `backup_verification.json`: only schema/status, historical verified
  flag/counts, archive size/hash, verification time/scope and no-extraction/
  model-load/promotion/synthetic flags. No private archive path or member map.
- Patch `backup_verification.json`: the same selected historical facts; no
  instance ID, filesystem paths, device/inode identities or member map.
- Second-opinion `summary.json`: population/limits/cost header, selected fields
  of all42 reference rows, and complete/router-time flags of each cost row.
  Preserve the campaign's false writer flag and independent closeout's true
  writer flag, exit0 and cleanup facts separately. Omit run/hardware identities,
  operator authority and unneeded payload. These are historical completion
  facts, not live provider status or model readiness.

Every retained field matches its original at the same position; no metric is
recalculated. The app validates the finite display contract, not the omitted
archive or full original receipt. Root original records remain unchanged with
the owner. Full evidence/reproduction therefore still requires owner-mediated
access and the original provenance chain. Never use these projections in place
of original experimental/backup validation inputs.

The older [shared academic summary](../research/second_opinion_summary.json),
[paper](../research/SECOND_OPINION_PAPER.md) and [full all-arm CSV](../research/all_arms_by_panel.csv)
remain unchanged. The CSV's additional catalog location is a small exact copy
for the fixed app download route, not a second large archive. Initial
HANDOFF_MANIFEST.json and VERIFICATION.json remain historical baseline records;
see [this refresh's verification](demo-iterations/2026-10-05_06_early_verification.md#app-handoff-verification--6-october-2026) for current coverage.

---

## IMAGE_DESCRIPTIONS.md — Describe image

> Original path: `docs/IMAGE_DESCRIPTIONS.md`

## Describe image

Start with [SETUP](../guides/SETUP.md). **Describe image** is the home screen: choose one
JPEG, PNG or WebP (up to8MiB/20megapixels), preview it, then explicitly press
**Describe**. Export HEIC first. No label, prompt or specialist questionnaire is
required. Import/preview alone runs no model.

### What a source-only clone can do

The upload, preview, unavailable-state UI, persistence, APIs and generated tests
are included. Actual new text needs the pinned pretrained Qwen3-VL-4B-Instruct
base and a compatible macOS Apple Silicon MPS FP16 environment. Neither weights
nor an owner's device-acceptance receipt is shipped. A fresh clone must show
unavailable until its own prerequisites are satisfied; do not fake readiness.
Linux, Windows, CUDA captioning and standalone distribution are not verified.

See [TEAM_ASSET_SETUP](../guides/ASSETS_AND_RIGHTS.md#getting-datasets-and-model-files) for public pinned base acquisition
and exact placement. Request only necessary project-specific inputs from the
owner. Captioning does not require leaf datasets, our LoRA adapter or trained
leaf checkpoints. Do not download an entire research workspace. No paid API or
GPU rental is required for the supported local Mac workflow. The launcher does
not install or download anything automatically.

### When the local runtime is ready

Cold loading and generation share a processing state; Cancel remains available.
The final result appears only after the parent confirms worker exit. Copy the
description, or select the readonly text if clipboard permission is unavailable.
Saved descriptions reopen without inference. Output is AI-generated and may be
wrong: not identification, diagnosis, treatment advice or proof of correctness.

Leaf comparison is a separate three-class tomato-leaf task with separately
trained checkpoints. Its optional Qwen classifier is not this captioning task.
Unfamiliar/non-leaf photos are not reliably rejected. [Research](#research-use-the-retained-results)
is retained comparison evidence, not a new upload result.

Photos and results stay in the private local workspace, not Git. Originals may
retain camera metadata; previews are metadata-stripped. Saved description photos
remain even if their Library case is removed. There is no description-history
deletion control in this version. Storage backups include descriptions/photos,
may contain EXIF, and are not encrypted; models and external archives are omitted.
Restore targets a fresh workspace; active attempts restore interrupted.

Failed/cancelled/interrupted attempts remain visible and never auto-retry.
After a connection loss, **Check pending request** looks up the same command;
it does not resubmit. An unconfirmed request blocks new submissions, including
after reload. Session storage holds only a small command identity, not photo
bytes or generated text. One shared local worker prevents competing model jobs.

Generated tests cover engineering/lifecycle boundaries, not caption quality.
The owner's prior bounded Mac acceptance is historical, not certification of
your machine. This integration does not establish a new algorithm or novelty.
