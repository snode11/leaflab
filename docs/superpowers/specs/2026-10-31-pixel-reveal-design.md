# Pixel Reveal — an additive image-operated experiment

The user requests a more ambitious and advanced demonstration. Their standing
direction is to make sound implementation decisions without another approval
loop, preserve the Flowers theme and Tomato entry, and retain useful earlier
tools. This is Main's selected design, not external expert or human acceptance.

## Alternatives and decision

1. Richer replay/score graphics: low execution risk, but would not add a new
   intervention beyond the existing crop/cover/scan/zoom tools.
2. **Pixel Reveal, selected:** freely paint an arbitrary shape, keep or hide its
   pixels, explicitly measure the same submitted image with A17/B17, and compare
   against each model's recorded whole-image answer. This adds direct manipulation
   and a meaningful experiment without a new trained model.
3. A learned segmentation or adaptive selection model: potentially worthwhile
   research, but needs a separate data/training/evaluation decision. Not included.

## User experience

Add a fifth independent workshop instrument: **Paint what the model can see**.
The existing photo chooser, all 204 training references, uploads and old tools
stay intact. The retained Tomato-first presenter remains the main product entry;
the Flowers Decision Playground remains available at `/studio`.

The large image is a drawing surface. A circular brush selects a shape; **Keep
painted pixels** greys everything else, while **Hide painted pixels** does the
opposite. Both retain the source canvas size. Brush size, undo, clear, keyboard
movement/stamping and a hold-to-see-original control act immediately, without
inference. A visible brush ring and short purposeful reveal transitions follow
actual input changes. Scores never animate through fabricated numbers.

One explicit **Test painted view** action operates both frozen students. Whole
controls are reused if present; otherwise the existing original/PNG parity gate
runs first. Actual results identify source, mode, mask, checkpoint and input.
Drawing or changing mode makes a new draft and cannot relabel the last completed
result. Saved painted trials reopen their exact mask and results with no POST.
Both favorable and unfavorable outcomes remain in the complete ledger/export.

## Deterministic pixels and ownership

- Binary selection grid: **256 × 256**, row-major/MSB-first packed bits,
  **8,192 bytes**, canonical base64 in a closed request descriptor.
- New kinds: `paint_keep` and `paint_hide`; `bounds: null`; additional `mask`
  field required only for those kinds. Legacy request descriptors/keys unchanged.
- Expand the selection to the oriented source with nearest-neighbour sampling.
  Preserve selected original RGB pixels; replace the opposite selection with
  exactly `[128,128,128]`. No source image rescaling, generated content or alpha.
- Record mask SHA, grid shape, actual selected/visible pixel counts and fill.
  Reject invalid base64/length, empty/full effective masks, extra fields and
  oversized requests before native admission. Request limit **16 KiB** for
  painted jobs; legacy jobs stay bounded at **2,048 bytes**.
- Existing immutable intent/input/result custody, serial ownership, recovery,
  complete export and cumulative **64-pair cap** remain authoritative.
- At most **four new paired CPU tests** for this task's actual verification;
  no teacher forwards, training, model downloads, GPU or automatic retry.

## Visual and scientific boundaries

Keep the existing ivory, forest green, lilac and terracotta palette and fonts.
Desktop principal controls at least18px; main result labels26px or greater and
figures36px or greater. The photograph dominates. An operation is immediately
understandable from the changed pixels, not a required paragraph or guessing game.
Use stable canvas/control nodes during pointer capture; reduced motion and
keyboard operation must preserve the same information. Accessible native dialog
retains Escape/focus return. No pointer-coordinate errors on portrait images.

This is a **manual selection**, not segmentation, lesion detection, attention or
a causal explanation. Grey fill is out of distribution. Flowers remains a
closed102-class recognizer; class scores are uncalibrated. Training references,
reviewed photos and uploads are not new benchmark evidence. Keep whole-image
reference labels separate from unknown transformed-input truth.

## Verification and release

Test masks/pixel complements, coverage, requests, deduplication and source identity
before implementation. Test frontend undo/state, keyboard, stale drafts,
matched control comparisons, replay, failures and no hidden runs. Exercise the
full old/new browser flow at1294×853 and1600×1000, including reduced motion,
portrait mapping, return context and all scores/captures. Confirm old receipts
unchanged and new inputs independently match the mask specification.

Deploy backend changes only after actual quiescence, verified native closure,
then the existing closed-resume mechanism. Preserve the journal and remaining
budget; do not start another owner to bypass limits. Do not claim browser or
native acceptance from generated/mock tests alone. Leave PPT and prior user tabs
unchanged. No publication is implied by this request.
