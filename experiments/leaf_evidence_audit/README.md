# Evidence audit operator contract

Core implementation: `src/leaflab/audit/`. No model loader, download, native launch
or training runs on import. Explicit `auto-run` / `run` provide native execution.
All commands refuse to overwrite outputs. Real-image
preparation and prediction remain on an explicitly authorized remote host; Mac
supports generated fixtures and saved metadata/byte admission only.

## Automatic main path — no manual drawing

Use `leaf_evidence_disease_audit_v2`, the separately versioned automatic audit.
The prepared cohort has19 original PlantSeg validation images:5early blight,
3late blight,11leaf mold. Each has an existing published disease mask. This is
development-only, not a new untouched test cohort or the proposed150–300-image study.

Three retained conditions: pretrained Qwen3-VL-4B, its selected LoRA checkpoint,
and Gemma3-4B. Each receives12trials/image: six image variants (original, disease
removal, equal-area control removal, crop, blank, mismatch), five further original
label orders, and mapped A/B/C. Total684calls, three sequential model loads, no
training or automatic retries. This panel does not add new Compact/DINO audit
streams; their existing classifier/demo results remain separate.

Equal-area control pixels come from outside the published disease annotation,
**not necessarily healthy tissue**. No whole-leaf mask is invented, and this mode
does not measure background dependence. The original reviewed14-trial mode below
remains an optional validation extension, not a gate for the automatic mode.

### Future GPU command, only after fresh rental authority and staging

Fixed prepared staging root: `/workspace/leaflab_evidence_audit_20261013`.
The small handoff archive includes source, the19RGB/mask pairs, selected LoRA,
input queue and remapped runtime pins. Base model weights are excluded; copy/reuse
the exact existing snapshots listed in `existing-model-routes.json`. Do not use
the later Gemma4 guidance model in place of this retained Gemma3 condition.

Use a Linux CUDA/BF16 environment compatible with the retained
`experiments/leaf_reference/combined_requirements.txt`; those version pins are
prospective here, not proof of a newly rented host. Check imports/CUDA and disk
before loading models. No automatic installation, download or provider action.

From the staging root, after setting an actual authorized absolute deadline:

```sh
PYTHONPATH=src:. python -B -m experiments.leaf_evidence_audit auto-run \
  --queue input-queue.json --base assets/inputs --runtime runtime.json \
  --out /workspace/leaflab_evidence_audit_20261013/run-001 \
  --deadline-epoch "$LEAFLAB_AUDIT_DEADLINE_EPOCH"
```

One command runs preparation → pinned model verification → sequential inference →
report. Preparation and inference share one supervised process-group deadline;
TERM/KILL/reaping follows expiry, with no automatic retry/resume. Keep separate
preservation time before the approved provider Stop. Runtime config is not
spending/resource authority. Asset pins in the local handoff are expected retained
hashes; full shard bytes are verified on the destination before model use.

On success, `run-001/bundle/` and `run-001/attempt/` contain images, exact prompts,
raw responses, report and counts. Preserve **the entire run directory** including
launch/runtime/log/failure records off-instance, verify inventory sizes/hashes,
then use `admit` below with `run-001/bundle` and
`run-001/attempt/records.jsonl`. Notify custody before an authorized exact Stop.
Do not rerun a failed native attempt silently. Browser browsing never runs a GPU.

## Optional reviewed whole-leaf inputs — original v1

Manifest keys:

```json
{
  "schema_version": 1,
  "kind": "development",
  "scope": "development_only",
  "conditions": [
    {
      "id": "pretrained",
      "title": "Retained pretrained model",
      "model_id": "exact retained model identifier",
      "checkpoint_sha256": "64 lowercase hex characters",
      "recipe_sha256": "64 lowercase hex characters"
    }
  ],
  "items": [
    {
      "id": "leaf_001",
      "group_id": "original_leaf_001",
      "source": "dataset/source identifier",
      "label": "early_blight",
      "role": "development",
      "image": {"path": "images/001.png", "sha256": "actual raw-file SHA256"},
      "leaf_mask": {"path": "masks/001-leaf.png", "sha256": "actual raw-file SHA256"},
      "disease_mask": {"path": "masks/001-disease.png", "sha256": "actual raw-file SHA256"},
      "annotation": {
        "reviewed": true,
        "reviewer": "actual reviewer identity",
        "uncertainty": "actual annotation limitations"
      }
    }
  ]
}
```

This illustrates the shape, not a runnable scientific manifest. Supply 2–300 real
items, at least two labels in different original-leaf groups for mismatch controls,
and 1–8 pinned conditions. Labels: `early_blight`, `late_blight`, `leaf_mold`.
Masks must be binary 0/255 grayscale, exactly aligned to oriented RGB pixels;
disease must lie inside the whole leaf and leave enough non-disease area for an
equal-area control. Attention maps are not accepted as disease annotations.
Each input is bounded to 16 MiB / 2048² pixels; no image or model acquisition.
Use actual checkpoint/recipe digests, not hashes of names or fabricated pins.

## Prepare once, remotely

With the existing authorized Python environment and repository as working directory:

```sh
PYTHONPATH=src:. python -m experiments.leaf_evidence_audit prepare \
  --manifest /absolute/audit/manifest.json --base /absolute/audit/inputs \
  --out /absolute/audit/fresh-bundle
```

Output contains immutable lossless PNG variants/masks, `manifest.json`, and
`bundle.json` with 14 slots per image/condition. Original input files stay intact.

## Collect through an already-authorized predictor

`leaflab.audit.workflow.collect(bundle_dir, fresh_attempt_dir, predictor)` calls
`predictor(image_path, prompt, condition) -> raw_text` once per scheduled slot,
condition-major. The callback must bind the supplied model/checkpoint/recipe and
use the **supplied image and prompt**, not a pre-existing fixed-prompt shortcut.
Model loading/unloading, deterministic decoding, GPU supervision, budgets, timing
and off-instance preservation belong to the remote operator, not this function.
Existing pretrained/adapted loaders should be reused; no duplicate assets are needed.

Before each call, image size/hash is verified and an entered event is fsynced.
Raw returned text (≤32 KiB) or first failure class is retained and fsynced. The
first exception ends collection. The 64 MiB record ceiling is reserved before
entry; capacity exhaustion ends without another call. No automatic retry/resume.
An interrupted entered slot with no answer stays missing, never inferred successful.

The native connector in `native.py` forwards each exact supplied prompt and uses
the retained Qwen/Gemma loaders. Generated tensor tests verify the boundary; real
GPU execution remains unmeasured. Do not pass retained Qwen `generate(image)`
unchanged: it ignores audit prompts. Do not infer authority from these commands.

## Report and admit preserved outputs

```sh
PYTHONPATH=src:. python -m experiments.leaf_evidence_audit report \
  --bundle /absolute/audit/fresh-bundle \
  --records /absolute/audit/fresh-attempt/records.jsonl \
  --out /absolute/audit/fresh-report.json
PYTHONPATH=src:. python -m experiments.leaf_evidence_audit admit \
  --bundle /absolute/preserved/bundle \
  --records /absolute/preserved/records.jsonl \
  --root /absolute/path/to/LeafLab-project
```

Admission copies and checks every size/hash into
`outputs/leaf_evidence_audit/saved/`. Total PNG payload ≤256 MiB; this is a software
ceiling, not authority for new bulk downloads. Inventory excludes its own receipt.
No overwrite; preserve an earlier package before any separately approved replacement.
Reading recomputes report metrics from bound records instead of trusting cached totals.
The browser export includes every raw answer/slot and source summary, but **not PNG
bytes or the complete backup**. Preserve bundle, records, images and admission receipt.

The separate `example --root /absolute/project` command creates invented fixtures
and scripted outputs only; generated data cannot be admitted as a real audit. It
has already been run for the current project. Do not rerun into the same destination.

## Verification / handoff

Generated tests: `tests/leaflab/audit/test_evidence_audit.py` and `tests/leaflab/web/test_audit_web.mjs`.
Acceptance covers source immutability, mask geometry, fixed schedule, missing and
invalid outputs, exact parsing, paired denominators, failure/capacity stop, byte
corruption, authenticated GET-only routes, escaping and no heavy model import.
Main source self-review only. Published disease masks are byte-bound; new human
whole-leaf review, native audit results and efficacy are not established.
Rubric: methodology, implementation, evaluation and reproducibility.
