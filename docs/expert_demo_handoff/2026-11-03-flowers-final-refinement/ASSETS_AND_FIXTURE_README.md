# Asset and result reference

This is a small design fixture, not the full dataset or a new evaluation.

## The included photograph

`Assets/flowers-74.jpg` is the retained Oxford Flowers 102 photograph used by the current local demo. It is 667 × 500 pixels, with a whole-photograph dataset reference of **passion flower**, zero-based class index **76**. It was previously examined and deliberately selected. It is not a freshly sampled unseen image.

Recorded credit: Oxford Flowers 102 / original photographer. Original photograph rights remain with their owners. The retained image carries a visible photographer credit. Preserve it. The supplied project scope is private educational review; this package does not grant a new public-publication license.

The publisher address and exact source hash are in `Evidence/SOURCE_AND_LABELS.json`. The 102 class names in that file use zero-based vector indices. Keep vector order unchanged.

## Existing responses, not new model runs

`Evidence/EXISTING_RESULT_FIXTURE.json` contains a lossless numeric projection of two completed local records:

| Input | Record ID | Included pixels |
| --- | --- | --- |
| Whole-image PNG control | `3b25ac03477a46d5b53ee9be5a32403d` | `Assets/whole-image-control.png` |
| Keep-painted image, about 14.70% of source visible | `fcfc0a85965b4d0da09c32fbcc124af9` | `Assets/keep-painted-input.png` |

Both rows contain the exact two model identities, all 102 final class scores, overview and pooled-detail vectors, and all ten capture metadata records. They omit embedded base64 image payloads, unrelated raw request fields and logits to keep the package small. This is a curated projection, not a substitute for the original full receipt or a complete attempt history.

The exact source JPEG and decoded/re-encoded PNG control have different byte hashes; their identities must not be conflated. The painted input has unknown ground truth. Its whole-source reference does not validate what remains in the edited image.

`Assets/captured-overview.png` and `Assets/captured-detail-03.png` are real 224 × 224 preprocessing captures from model A's whole-image-control record, view indices 0 and 3. They are not teacher inputs, generated examples, saliency or per-tile predictions. Other captures' metadata are present in the fixture, but their image bytes are deliberately not duplicated here.

## Current source and screenshots

The selected code and three screenshots are from the existing app, not a built version of the proposed redesign. Test files contain artificial unit-test values; those are engineering fixtures, never scientific or demonstration evidence. Use only the named result fixture and canonical reports for real numerical mockups.

## Presentation fonts

`Presentation/Fonts/` contains Instrument Sans and Instrument Serif files and their original SIL Open Font License texts, carried from the current presentation pack. Install them to review the editable deck accurately. Font inclusion does not require the new interface to keep the old typography.

No model weights, tensors, training data cache or credentials are included. Do not present this archive as a runnable authenticated model deployment.
