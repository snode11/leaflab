# Flowers feature-transfer proposal — assessment, not execution

27 October 2026. The user supplied the Flowers Repair ZIP and plan as ideas.
This assessment does not start training, inference, rental or asset transfers.

## Recommendation and important distinction

This is a plausible next **recognition experiment**, separate from the finished
saved-results demo and the negative adaptive study. Keep the existing C results
and all old criteria unchanged. Test a new learning signal rather than trying
to make the old interaction statistic cross its threshold.

The candidate is **B + feature loss**, not C + feature loss: it removes R.
F−B isolates the added feature objective; F−C tests whether the whole recipe
beats the stronger current recipe. The shuffled-feature control tests
image-specific matching within class, not exclusively detail geometry.

## Checks performed

Read the supplied overview, pasted request, complete primary protocol and JSON
specification without extracting or executing the archive. Compared them with
the retained methods and native model/target source, read as text only.

- The native model exposes 576-D encoder output before its 128-D branches,
  trains encoder blocks 8 onward and freezes BN running statistics. The proposal
  is consistent with this original 20-epoch model, not the later fully trainable
  60-epoch bridge recipe.
- Target source writes per-photo `(10,768)` float32 features and `(10,102)`
  float64 logits. The aggregate cache contains logits, not those features;
  a future implementation must read the authenticated per-photo shards.
- The 576×768 projector adds 442,368 training parameters. Removing it can keep
  the deployed architecture unchanged; output parity still needs native tests.
- The original archive is still present at the canonical project's
  `outputs/preservation/flowers102_view_transfer_56207047_20261016`.
  The archive is 270,383,271 bytes. All **1,022 NPZ inventory entries** are
  present with matching file sizes (49,354,752 bytes combined), including
  per-photo shards, aggregate and global targets. Native source is present too.
  This is a metadata-presence check, **not renewed SHA authentication, array
  deserialization, a teacher pass or proof of runtime compatibility**. Nothing
  was copied or downloaded.

Feature hints and learned mappings have precedent in
[FitNets](https://arxiv.org/abs/1412.6550); the
[projector study](https://proceedings.neurips.cc/paper_files/paper/2022/hash/4ec0b6648bdf487a2f1c815924339022-Abstract-Conference.html)
supports testing a projection between the feature and classification objectives.
These motivate the experiment, not a promised Flowers gain or originality claim.

## Before any execution

Authenticate source, initializer, images, IDs, geometry and features; isolate
projector RNG; verify teacher detach, encoder gradients, distance sign/reduction,
λ=0 equivalence, optimizer defaults and export parity. Do not silently extract
new targets or mix flipped inputs with the documented unflipped cache.

The proposal is four conditions B/C/F/F-shuffle × three seeds, 20 epochs and
1,700 updates each. Its +0.5 pp promotion rule is a proposed development target,
not a forecast. Report every seed and harm; no automatic coefficient sweep or
fallback. Any later official-test use is an exposed-benchmark follow-up, not
untouched confirmation.

Three GPU-hours plus conditional setup is the expert's **planning cap**, not a
measured runtime or spending approval. No current GPU availability or price was
checked. No hardware was rented or started.

The adaptive appendix remains a separate successor. Useful marginal actions can
coexist with zero mixed interaction in an additive-update example; that does
not prove the complete historical Adam failure mechanism. Future selection
needs benefit outside its selector panel against a strong fixed recipe.
[Validation-guided weighting](https://proceedings.mlr.press/v80/ren18a.html) is
relevant prior art, not a method already validated in this project.

**Status:** recommended for a bounded future experiment, not implemented or
native-validated. New training is needed to test a better model; none is needed
to use the completed demo. Existing no-new-training authority remains intact.
