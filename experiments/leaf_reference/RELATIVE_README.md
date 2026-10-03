# Relative leaf model

A compact classifier that compares spatial image features with nearby context.
The learned reference is not a labelled healthy region or a disease annotation.
This implementation does not establish an accuracy improvement.

## Four matched conditions

| Condition | Local evidence |
|---|---|
| `attention` | Absolute spatial features with attention pooling |
| `uniform` | Differences from the unweighted mean of valid neighboring features |
| `shuffled` | Learned reference weights on a fixed rewired spatial graph |
| `learned` | Learned reference weights on the actual eight-neighbor graph |

All use one MobileNetV3-Small encoder, 448-pixel images, the same absolute-feature
branch, source/class/group-balanced cross-entropy, ten epochs and seed 20260923.
Only the local-reference operation changes. Optional reference parameters mean
parameter counts differ slightly; report measured counts.

## Run locally

Use the existing Python environment from the project root. First inspect the
source-only dry run:

```bash
python -m experiments.leaf_reference.relative_pilot --config /absolute/path/to/pilot.local.json
```

After source admission, code review and runtime/storage checks, add `--run` to
execute the fixed four-condition pilot. It accepts only CPU execution and the
580-training/138-validation leaf cohort. It never starts a rented machine,
downloads weights, reads an external-test manifest or runs an API.

The JSON configuration names the source manifest, exact validation derivative,
pinned local ImageNet initializer and a new output directory. The run uses a
single lock and a shared two-hour wall-clock ceiling. Calling it again validates
the existing state; completed work is reused without refitting. An interrupted
run does not receive a new time allowance. Do not edit a live recipe or reuse an
output directory for a different experiment.

## Outputs

- `fits/`: selected weights, history and one rolling resume checkpoint per mode.
- `predictions/`: full source-validation probabilities and identity bindings.
- `evaluation/`: pooled and per-source validation metrics.
- `decision.json`: whether learned references beat the ordinary and simpler controls.
- `producer.json`, `state.json`: exact recipe, code, input and execution records.

The decision is about development evidence only. It does not authorize external
testing or fresh Qwen8B training. A failed control comparison is retained as a
negative result. Do not report the source-validation score as test accuracy.

This design builds on established relational reasoning and attention pooling;
the particular reference operation and its evaluation are the project work,
not a claim to have invented attention or MobileNet.
