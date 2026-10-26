# Gemma 3 Cross-Family Result Validation

## Overall assessment: Ready to share with caveats

The secondary `google/gemma-3-4b-it` comparison is complete, internally consistent,
and suitable for the FYP results chapter as a negative cross-family experiment. It
does not replace the frozen six primary conditions or the separate referral study.

## Evidence and provenance

- Result root: `outputs/fyp_gemma_e428b99/results/gemma_cross_family_e428b99`
- Source commit: `e428b99417eb910884ce53120ff2a3bddd8ef1e9`
- Gemma revision: `093f9f388b31de276ce2de164bdc2081324b9767`
- Manifest SHA-256: `2dda99467a0e5c83fec8c8f69cc3b79cd64ec62a45b41f6af085c204bf4443c3`
- Checksum inventory SHA-256: `bc9233c1f05ee4c45db59ffc72f62d1d68031f8899c76636c2a6a7a0a2498ed8`
- All 372 copied files passed checksum verification on macOS.
- The accepted Qwen, Gemma, and EfficientNet prediction files each contain 360
  exactly aligned records. Sample order, truth, label order, group identity, manifest,
  benchmark, vocabulary, prompt semantics, and repeat are authenticated by the
  research workflow.
- The full Gemma run completed in 265.17 seconds on the RTX 3080. The authenticated
  one-image BF16 smoke peaked at 8,320.65 MiB. Exact rerun resumed in 8.12 seconds
  with an unchanged manifest digest and no inference.

## Independently verified calculations

| Condition | Valid outputs | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| Qwen3-VL-4B | 360/360 | 43.89% | 39.52% |
| Gemma 3 4B IT | 360/360 | 29.72% | 29.66% |
| EfficientNet-B0 | 360/360 | 99.44% | 99.44% |

Gemma minus Qwen accuracy is **-14.17 percentage points**. The frozen 10,000-draw
label-stratified analysis-block bootstrap gives a 95% interval of **[-18.61, -9.72]
points**. The macro-F1 difference is **-9.86 points**, with a 95% interval of
**[-14.19, -5.70] points**. Both intervals exclude zero.

The exact paired cases sum to 360: Qwen-only correct 81, Gemma-only correct 30,
both correct 77, and both wrong 172. Gemma is therefore not competitive overall,
although its 30 unique rescues show that the two VLM families do not make identical
errors.

## Error pattern and interpretation

Gemma trails Qwen on Apple, Corn, Grape, Potato, and Squash. It is modestly better
on the pooled Tomato subset (+4.44 points), but remains weak there in absolute terms
(17.78% accuracy). Its most visible collapse is toward
`tomato_septoria_leaf_spot`, which receives 170 false positives. Gemma has zero F1
for `potato_late_blight`, `tomato_bacterial_spot`, and `tomato_mosaic_virus`.

EfficientNet correctly handles all 30 Gemma-only Qwen rescues: the emitted
complementarity report records zero cases where Gemma rescues an EfficientNet error.
The cross-family VLM extension therefore strengthens the central project conclusion:
general VLM behavior depends on model family and contains complementary errors, but
the fine-tuned specialist remains overwhelmingly stronger for this fixed-domain,
exact-label task.

## Required caveats

- This is one frozen 360-image PlantVillage-derived benchmark and one repeat per VLM;
  it is not evidence of clinical utility or field generalization.
- The bootstrap quantifies paired benchmark uncertainty, not model-training or
  prompt-selection uncertainty.
- The experiment compares frozen local checkpoints under the same exact-label
  interface; it is not a claim that Qwen universally outperforms Gemma.
- No result-driven prompt editing, quantization, fine-tuning, additional arm, or rerun
  should be introduced after observing these outcomes.

## Rubric impact and next handoff

The result adds an independently implemented VLM family, exact provenance,
record-level paired analysis, uncertainty intervals, error decomposition, and a
reproducible negative result. This materially supports Technical Depth, Experimental
Design, Results and Discussion, Reproducibility, and viva defence. The next handoff
is to integrate this bounded conclusion into the final written report and
presentation; no further local model extension is needed.
