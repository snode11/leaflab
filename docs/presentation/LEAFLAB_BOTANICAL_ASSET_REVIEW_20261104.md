# Botanical refinement — independent asset review

Date: 2026-11-04. Scope: Task 1 and Global Constraints in the refinement plan, the revised design, and the two new files in the supplied asset-review diff. The diff was inspected once. This review does not cover the unfinished 32-slide candidate.

## Verdict

**Spec compliant and quality approved within the asset-selection scope.** Ready for the specified slide authoring, with the existing exposure/selection qualifications retained. Critical: 0. Important: 0. Minor actionable findings: 0.

The selected photographs support content-related visual richness: a coherent primrose input/geometry example, a genuine saved intervention, and an attractive but explicitly selected test correction. The external cover photograph is illustrative, not an extra model success. The rejected generated sprig is not approved by this verdict.

## Independently verified evidence

- **Three training-reference originals:** exact bytes, image dimensions, archive manifest hashes, catalogue rows, and API-to-file mappings agree for primrose 6736, pocket orchid 5091, and artichoke 4103. Their completed original-input receipts bind the same source/input SHA and fixed A17/B17 checkpoint hashes. All six 102-score vectors are finite, normalized within floating-point tolerance, and have the recorded reference class as their maximum. Compact response projections preserve the original predictions. The orchid's uploaded source ID does not erase its exact match to a training photograph.
- **Ten primrose teaching captures:** every private PNG is byte-identical to the corresponding capture in both students' saved response `c5a356765b1a4fcbaa9b150f12a86d35`. All ten 224×224 dimensions, indices, integer bounds, and decoded RGB hashes agree. These are actual student inputs, not teacher captures or official-test evidence.
- **Original/centre-cover pair:** original receipt `c5a356765b1a4fcbaa9b150f12a86d35` and cover receipt `47d32172083b4263a7c1802a8347ce85` match their exact retained input files, receipt hashes, input/RGB hashes, source identity, dimensions, and fixed model pins. Both labels remain Pink primrose. Raw common-class scores are 0.9999997019767761 for both originals, then A17 0.5008832812309265 and B17 0.9296271204948425 after the cover. Direct pixel comparison found only gray128 inside `[188,125,563,375]` and **zero changed pixels outside**. Edited-input truth and general robustness are not established.
- **Water-lily correction:** the 667×500 photograph SHA `f14ebea7f81804a4540f03d2bd78a6bb866cefdb3b44ec8a3b22b1c997a3bc0f` matches the presentation metadata and the manifest-verified archived native example for request `2637a13f9d274fd3962865b2d6955d41`. The full saved predictions agree: A17 selects Siam tulip (class 38, top score 0.5465580224990845); B17 selects Water lily (class 72, top score 0.486433744430542), matching the official-test reference. This is a deliberately selected, previously examined correction, not estimated prevalence. The two top scores concern different classes and must not be presented as a common-class confidence comparison.
- **Cover photograph:** the supplied JPEG matches SHA `4403b60b5c55a87e4595910e6c46711ddf5f3151a11db5ba21e189de07de78a8`, 4,691,819 bytes, and 4447×3744 pixels. Its manifest retains Fischer.H attribution, the Commons source and CC BY-SA 4.0 links, and an explicit not-evaluated illustrative role. No saved prediction or study membership is assigned to it. This review did not perform a fresh external licensing audit.
- **Optional artichoke crop statement:** receipt `6f04bad299eb452b99c076888e0251ec` binds the same artichoke source and fixed models; its recorded A Sweet-pea / B Artichoke labels agree with the selection guide. It remains exploratory and does not establish edited-input truth.

Independently viewed the five selected original photographs, the exact covered primrose input, and the selected Detail 3 capture. Their visual roles are suitable; final slide scale, framing, and caption legibility remain to be reviewed.

## Reviewed manifest bindings

Private root: `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.botanical-polish-20261104.WeDFT8`.

| Manifest | SHA256 |
|---|---|
| `selected-assets.json` | `19864ac85c485af9a9e8285d50241cf4368aede2be88fb75a3846a2845daa2b1` |
| `teaching-inputs.json` | `40750a190d6cbaace46fe0efc550b2ffc54e9b80b30f6a74fc053a7978b95cd1` |
| `selected-test-example.json` | `443bf58ab910750cf1a0ac4740c33d3a7ab77c36280ca45d8c36fe19381e4816` |
| `demo-input-pair.json` | `47ebe49aba44bf7216f42a278e2c3a771876bcad86ca125cb2b49211111358b0` |
| `cover-photo.json` | `0326f8552c530de2ca61b2b8675dceacd96c4e2da3dd2373adf0a490a1e938a0` |

## Required final-usage checks

- Exclude the generated sprig from the PPTX, previews, and delivery. Its rejected private SHA is `b2b68fd90403749728d42af277fc88c146dd19be5aa65f95daa8b1c211bf1c0b`. Ignore the old `decoration` field and any superseded placement suggestions; the revised design controls usage.
- Keep the primrose original, ten captures, and geometry together. Detail 5 is `[187,125,563,375]`; the saved centre cover is `[188,125,563,375]`. Do not silently substitute one rectangle for the other.
- Carry selected/training-reference/unknown-edited-truth qualifications onto the relevant slides, keep class scores distinct from macro recall, and preserve complete full-study gains/harms and unresolved mechanism wording.
- Check the final cover credit and illustrative caption, selected saved official-test caption on the conclusion, and updated nonspoken source bindings. Final native editability, narration preservation, 32-slide integrity, generated-art absence, and actual rendered usage require the separate candidate review.

The data-validation skill guided this bounded source/meaning check. No author suite, asset-preparation script, browser, service, model, tensor read, training, inference, or Git operation was run. No source receipt, image, app, or deck was changed; only this report was written.
