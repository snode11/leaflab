# Flowers feature transfer — completed run and GPU release

27 October 2026 · Main · verified closeout at 15:22 UTC / 23:22 Shanghai.

The experiment, backup and compute shutdown are complete. **Instance57958775
reports Current Status: Exited and Intended Status: Stopped.** Your demo,
unsaved results and selected model were not changed.

## Research result

All 12 matched fits completed: B/C/F/F_shuffle × seeds 17/29/43, 20 epochs and
1,700 updates each. All 24 selected/last native export parity checks passed;
the separate Linux CPU audit read all 24 full checkpoints and their retained
optimizer/RNG records. That audit did not replay CUDA RNG or re-run inference.

| Selected endpoint | Mean macro recall |
| --- | ---: |
| B: original view-matched teaching recipe | 92.287582% |
| C: B plus relational teaching | 92.875817% |
| F: B plus feature alignment | 92.418301% |
| F_shuffle: same-class cross-image feature control | 92.352941% |

F is **B plus features**, not C plus features. Its primary comparison against C
was **−0.457516 percentage points**, with a 95% paired interval of
**[−1.111111, +0.196078] pp**. All three seed differences were negative.
Corrections/regressions against C were 15/21, 18/20 and 17/23.
F−B (+0.130719 pp), F−F_shuffle (+0.065359 pp) and last-endpoint
results remain descriptive; their intervals include zero. No promotion or retry.

These are already-exposed 1,020-image validation results, not a new official-test
or field-generalization claim. Biological plant grouping is unknown. The
proposal did not demonstrate an improvement over C under this frozen recipe;
the result does not establish that feature transfer can never work. Internal
AI engineering reviews are not independent human/scientific approval.

## Verified backup

Canonical destination:
`/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027`

- 173 payload files, 697,243,918 uncompressed bytes, 102 strict JSON files.
- One 518,078,975-byte archive; every member size and SHA256 verified.
- Archive SHA256: `9518545ec6eb581498a00ee7a44a04b129008090b25ccf2b754ec9731eab75de`.
- Inventory SHA256: `10df407750c9b63eb1c2bf19ec968910150fe92ec3de2303cee90b225e1db429`.
- No duplicate bulk tree, local model deserialization or reinstallable runtime/input cache copy.

[Detailed results](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027/feature-transfer-report.md),
[byte verification](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027/verification.json),
[shutdown proof](/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/outputs/preservation/flowers_feature_transfer_57958775_20261027/provider-stopped-verification.json).
The detailed report, analysis, checkpoint-audit and native-exit files are the
only four small readable projections from the archive.

Two interrupted transfers retained their verified prefixes. After the user
confirmed a VPN/network change, a suffix-only recovery finished successfully.
No fresh full copy, source archive rebuild or scientific replay was performed.

## Release and cost

Backup verified at 15:17:22 UTC; user notified before Stop. The exact provider
Stop dialog was confirmed once at 15:19:19 UTC. Actual Exited/Stopped state was
inspected and recorded by 15:22:57 UTC. The final provider page was left open;
the demo workspace was never touched. No useful authorized GPU work remains.

Original provider start 12:08:23 UTC was never reset. At the quoted combined
US$0.4436296296/hour rate, cost through the stopped-verification observation is
at most about **US$1.44**, excluding transfer/tax; this is not the provider invoice
or the exact charged duration. The 12 measured fit times sum to 3,757.112575 s and
must not be confused with paid wall time. **Stopped storage remains about
US$1.10/day.** The instance was not destroyed.

## Next

Keep the existing demo model and report this bounded negative comparison.
No further training, rental or automatic retry is needed to close this run.
Any future successor experiment is a new decision, not an extension of this one.
The completed-run monitor was deleted after verified custody, actual stopped
state and this final handoff were saved. No follow-up automation remains for this run.
