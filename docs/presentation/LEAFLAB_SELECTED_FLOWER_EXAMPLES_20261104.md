# Selected flower examples for a clearer presentation

These are deliberate demonstration choices, not another sample used to estimate accuracy. The full official-test results, corrections and regressions remain the evidence for the study. All outputs below already exist; no new training or inference was performed to prepare this list.

## A visually clear starting point

**Pink primrose, catalogue training reference 6736.** Both A17 and B17 return Pink primrose on the original image. Its native 750×500 original is better suited to presentation than enlarging a 224×224 model capture. The source is a previously seen training photograph; do not describe this as an unseen success.

The whole-input receipt is `c5a356765b1a4fcbaa9b150f12a86d35`. Both recorded raw Pink-primrose scores are 0.9999997019767761. Scores are uncalibrated. This is not 100% certainty or an accuracy estimate.

The ten actual 224×224 captures were recovered directly from that completed response. Their original integer source bounds and RGB hashes are in the private `teaching-inputs.json`. They illustrate the real source-to-view pipeline; they are not 448×448 teacher captures or another official-test result.

## A meaningful input experiment with saved outcomes

Use that same primrose and the exact recorded centre cover `[188,125,563,375]` of its 750×500 canvas. This is saved receipt `47d32172083b4263a7c1802a8347ce85`.

| Same class score, raw 0–1 | Original | Centre covered |
| --- | ---: | ---: |
| A17 ordinary teaching |0.9999997019767761|0.5008832812309265|
| B17 view-matched teaching |0.9999997019767761|0.9296271204948425|

Both labels remain Pink primrose. A useful spoken observation is: “We hid the same area from both students. Their labels stay the same, but their scores respond differently.” Do not claim that this one chosen intervention proves general robustness, a causal mechanism, calibrated confidence, or correct edited-input truth.

The original and changed image bytes are copied from completed input files, not recreated in a browser or inferred from the rectangle. `demo-input-pair.json` binds both exact inputs and saved model outputs. The running demo was not altered; this is a presentation asset/selection guide, not a claim that the current browser automatically loads these records.

## A prettier example tied to an actual correction

**Water lily, previously examined official-test photo 254.** The original 667×500 image is attractive and its retained outputs show the contribution directly: A17 predicts Siam tulip; B17 predicts Water lily, matching the source reference. Saved paired request `2637a13f9d274fd3962865b2d6955d41`. This is a selected correction, not a typical-case claim. The corresponding source data and immutable photograph hash are in private `selected-test-example.json`.

The complete gain/harms slides remain in the talk. Neither this photo nor the primrose substitutes for the 6,149-photo, three-fitted-seed comparison.

## Other available strong saved recognitions

Artichoke training reference 4103 is correctly recognized by both students on the full image. One retained off-centre crop, receipt `6f04bad299eb452b99c076888e0251ec`, changes A's preferred class to Sweet pea while B keeps Artichoke. This is an exploratory crop response; edited-input truth is not verified. The whole image is aesthetically less suitable for the title than the other flowers, but useful for discussing input sensitivity.

The uploaded pocket-orchid photo was traced by exact bytes to catalogue training reference 5091. Both students correctly recognize it, but its background is mostly black and it must not be introduced as an unseen internet success.

## Photograph-only cover

The sharper Fischer.H passionflower is an authentic subject photograph used only for the cover. It has no assigned model prediction or dataset membership. Visible credit, CC BY-SA 4.0 link and source-page attribution belong with that image. It is not an extra success case.

## Latest visual direction

Keep the established Botanical Editorial identity. Visual richness comes from actual photographs, exact crop geometry, connected teacher-target/student-logit diagrams, paired seed results and the saved original/covered-input comparison. Do not add the generated decorative sprig or any unrelated illustrative filler.
