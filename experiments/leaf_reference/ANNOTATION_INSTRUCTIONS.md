# Independent human pilot: concern and comparison regions

This is a feasibility exercise, not disease diagnosis. The original pending 60-image pilot is preserved. Following the user's confirmed full-folder organ review, the new `leaf_pilot_v2/pilot.json` retains 51 original leaf targets and replaces nine excluded targets deterministically with retained source-training leaves, before reference availability inspection. Organ eligibility is now human-reviewed; reference availability and region choices remain unknown. Two actual people must each complete the entire new pilot independently. Do not consult source labels, filenames, predictions, the other person's answers or automatic annotation suggestions.

**Current priority is headless preparation; the website is deferred.** Genuine decisions may be entered with another local annotation tool and exported to the schemas below. UI guidance describes the required blinding/coordinate behavior, not a dependency on a running website.

## Before marking

- Use one stable non-identifying annotator pseudonym per person. No personal names required.
- The UI should display only an opaque photo number and the oriented photograph. Original IDs themselves can contain disease names: retain them only in private persistence records, not visible captions/tooltips.
- View the EXIF-transposed photograph; all rectangle coordinates refer to that displayed orientation. Do not rotate/crop the underlying image or label a different photograph.
- Keep the selected 60 IDs fixed. Do not substitute an easy image or skip a difficult example. Record `none` or `uncertain` honestly.

## One decision per photograph

1. Choose the intended organ target: `leaf`, `fruit`, `mixed`, or `uncertain`. An unambiguous target leaf may have incidental fruit in the background; a photo with genuinely mixed intended targets is `mixed`. Do not diagnose disease to decide this.
2. For a leaf, look for a **visible area of concern** and an **ordinary-looking comparison area on the same visible leaf**. Ordinary-looking does not mean verified healthy. Do not decide that the comparison belongs to the same leaf just because its colour is similar. If ownership is unclear, record `uncertain`.
3. Set `reference_status` to `usable` only when both selections can be made confidently on that visible leaf. `none` means you cannot find such a pair; `uncertain` means you cannot judge confidently. Preserve these distinct answers; neither counts as usable.
4. Draw two nonoverlapping rectangles: concern first, comparison second. Each must be at least 16 displayed-image pixels in both width and height (original oriented resolution, not browser CSS pixels). Leave a small gap: normalized rectangles that merely touch may overlap after pixel rounding.
5. For fruit/mixed/uncertain targets use `none` or `uncertain` and leave both boxes empty. For a leaf without a usable pair, boxes may remain empty. Do not force a mark for completion.
6. Confirm only your own actual judgement. `human_confirmed: true` is an attestation, not something software can independently authenticate. Never insert AI-generated or scripted decisions as human evidence. Synthetic test rows are not pilot data.

The app records elapsed seconds and may retain revisions; use it honestly, documenting long interruptions separately rather than interpreting them as marking effort. Undo/revision must not change the pilot identity. Human files are separate per annotator, outside source, bound to the exact pilot manifest digest. Private records preserve original image IDs; public redistribution is not authorized by this exercise.

## Interpretation and stop points

All 20 sampled photographs in a disease class remain in that class's feasibility denominator, including unavailable, uncertain and any newly disputed organ cases. Proposed gate: each annotator has at least 80% usable leaf pairs in each class and overall availability agreement is at least 80%; report uncertain counts separately. Different rectangles can both be defensible. This checks whether a comparison-region interaction is reproducible, not disease accuracy or farmer benefit. No region annotation automatically changes organ eligibility or resolves a disagreement with the prior organ review.

Adjudication, expanded annotations, training admission and paid-run approval are later decisions. The software cannot certify healthy tissue, physical plant identity, biological correctness or independent annotator identity. If usable support is poor, keep the failures and report the gate as failed; do not cherry-pick replacements.

## Data preparation interface

From the isolated checkout, using the existing Python environment:

```sh
PYTHONDONTWRITEBYTECODE=1 /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -m experiments.leaf_reference.data --cohort /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2/cohort.json --output /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/leaf_reference/preparation
```

This writes only small `inventory.json` and `pilot.json`, never copies image bytes, and refuses to change an existing manifest. Same-input reruns are idempotent. Seed defaults to `20260921`; rank is SHA-256 of `leaf-reference-pilot-v1|seed|image_id`, independent of input row order. Prefer 10 unique groups per class from each source; fill a source shortage from remaining groups of the other source, or fail if fewer than 20/class. Groups spanning labels or source roles cannot enter the pilot. Counts and source balance must be reported before annotation.

`load_manifest(path)` validates schema, declared hashes and safe existing paths, not actual file-content hashes or image decoding. `safe_image_path(item, image_root)` returns a contained regular path without symlinks. `validate_annotation(row, item, image_size)` requires oriented `(width, height)` and returns a sanitized copy with JSON-compatible box lists. Pixel starts use floor, ends use ceil; raster overlap is refused. Callers own file-level annotator/digest binding, actual image decoding and atomic document writes.

## Headless full-cohort import (only after genuine human work)

`admit(inventory_path, decisions_path, annotations_path, output_path, role="all")` imports, rather than generates, decisions. For every item in the **full inventory**, supply a decision row with exactly `image_id`, `eligibility` (`leaf`, `non_leaf`, `fruit`, `mixed`, `uncertain`), `human_confirmed: true`, and a nonempty `reason`. Generic `non_leaf` is an exclusion, not a guessed organ subtype. The document has `schema_version: 1`, `reviewer_id` (pseudonym), `manifest_sha256` (SHA-256 of exact inventory file bytes), and `decisions` (the complete list). Do not prefill unreviewed items as positive decisions. The supplied `leaf_pilot_v2/decisions.json` records the actual user TXT and explicit full-folder coverage confirmation: 1,658 leaf and 76 generic non-leaf decisions, with provenance. A partial pilot document cannot represent a full cohort review.

The annotation document has `schema_version: 1`, `annotator_id`, `manifest_sha256` bound to the **same inventory**, and `annotations`. Each row has exactly `image_id`, `annotator_id`, `human_confirmed`, `organ_target`, `reference_status`, `concern_box`, `reference_box`, `elapsed_seconds`. `revisions` may also be retained at document level. Every retained leaf **within the requested role** needs an actual human row, including unavailable or uncertain references. Absent other-role rows need no pixels read; any supplied extra row is still fully validated. The row person must match the envelope and organ must agree with the decision; generic non-leaf exclusions do not require a region row or invented organ subtype. Resolve disagreements by genuine adjudication, never automatic voting. This import does not replace C's two-person pilot agreement check.

Example invocation (paths name required human inputs, not files supplied by this preparation):

```sh
python -m experiments.leaf_reference.data admit --inventory /absolute/preparation/inventory.json --decisions /absolute/human/decisions.json --annotations /absolute/human/annotations.json --output /absolute/derivatives/leaf_source.json --role source
```

Use the same existing Python environment as above. Roles only project preserved records:

- `source`: PlantVillage/PlantSeg original train and validation.
- `validation`: PlantVillage/PlantSeg original validation only.
- `external`: PlantCity/Imtiaz original external, plus PlantSeg original test. Counts stay source/split-separated; PlantSeg test is not called external-domain evidence.
- `all`: all explicitly admitted leaf records, without split mutation.

Outputs are `leaf_source.json` and `leaf_source.annotations.json`. The latter's `manifest_sha256` is the exact SHA-256 of the new derivative, as required by training; parent inventory/annotation digests retain lineage. Only verified retained rows are rebound, with no generated judgements. Original documents and revisions remain untouched; the derivative starts an empty revision list with its parent link. Rerunning identical inputs is idempotent; differing existing outputs are refused.

Import verifies full inventory against its canonical source cohort, checks declared exact-SHA and group conflicts across splits/labels (and SHA assigned to incompatible groups), authenticates annotated image bytes, decodes oriented sizes and validates geometry. It reports image/group/usable-reference counts by source × split × class, including zero cells within represented source/split combinations. It does not infer near-duplicate absence or physical plant independence. Empty role output is refused. Missing class support is visible in the table and must be assessed by readiness/training gates, never fixed by duplication/resplitting. `training_authorized: false` explicitly separates data import from scientific or paid-run approval.

## New pilot versus source-training import: do not mix bindings

- `leaf_pilot_v2/person_a_template.json` and `person_b_template.json` bind the exact **new 60-image pilot**. They have empty person IDs, empty `annotations` and no default boxes, confirmations or timings. Copy each for a different actual person; set a genuine pseudonym and supply their own60 rows. These files measure pilot feasibility only. They cannot be passed off as source-training coverage.
- `leaf_pilot_v2/source_annotations_template.json` binds the original **1,734-image inventory**, as does the completed organ-only `decisions.json`. For `admit --role source`, genuine region/reference-status rows are required for all **718 retained source leaves (580train+138validation)**, not the940 held-out leaves. A `none`/`uncertain` row is honest unavailable evidence, not a usable training pair.
- Completed pilot rows cannot become source-training rows by merely changing the envelope digest. Later deliberate import must preserve their genuine person/row provenance and verify original ID/pixel/geometry identity; do not copy one person's rows into a second person's file. No automated pilot-to-training conversion is provided here.
- `prepare_leaf_pilot(leaf_inventory_path, original_pilot_path, output_dir, seed=20260922)` creates the new immutable pilot and replacement map; it reads no reference availability or results. Excluded slots are sorted by label/source/ID. For each, use an unused retained training group of the same label, same source preferred, ranked by SHA-256 of `leaf-reference-pilot-v2|seed|image_id` then ID. All nine actual replacements preserve source and label. Remaining51 stay fixed; every original file remains unchanged.

Human annotation and later scientific/resource gates remain unmet. Do not restart or upload to a paid instance merely because these templates and organ records exist.
