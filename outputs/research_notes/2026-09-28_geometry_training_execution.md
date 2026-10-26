# Fixed geometry training — new RTX 4090 execution

Main Supervisor · 28 September 2026 · A-041 continuation

## Authority and scope

The Initiator chose to rent a new RTX 4090 after the accepted package handoff,
then supplied `ssh -p 25941 root@116.127.115.18`. Execute the accepted fixed
M/A/C study on this new instance only. No old-instance action, deletion, paid
API, public service, new arm, recipe adjustment, target tuning or model promotion.
The Initiator explicitly authorized automatic closeout on 28 September:
"make sure stop instance after finish and then delete schedule". For this exact
new instance53141076, complete the fixed batch, download and verify all necessary
results on the laptop, confirm no required worker/transfer remains, then STOP
through the authenticated provider. Verify actual stopped/exited provider state,
record the closeout, notify the Initiator, and delete the existing monitor.
No further routine approval is needed. STOP preserves the disk; DESTROY, RECYCLE,
deletion, new experiments and other-instance lifecycle actions remain forbidden.

Source records: `2026-09-27_leaf_geometry_training_preparation.md`, accepted
spec/plan under `docs/superpowers/`, and the sole CV/PyTorch ACCEPT in
`2026-09-28_leaf_geometry_training_review.md`. Preserve the accepted 49-file
producer and its 1,592-member, 196,045,703-byte transfer inventory. Inventory
SHA256: `3c9e0cde9bb9e9e6b6a558019a9a1c2c8bd045c0f8bf16e902b9fb4db3579123`.

Exactly 27 source-fold fits; one complete source decision. Pass permits nine
full-source fits, all-nine seal, nine matched comparison streams, CPU timing,
evaluation and export. No-go exports all source/negative evidence without
final/comparison work. The 580/138-excluded/940 identities, labels, groups,
three seeds, 50 terminal epochs and paired batch-12 scientific recipes stay fixed.

## Independently observed rental and resource envelope

Authenticated provider response at epoch 1790583431.2969086 identified instance
53141076, actual/intended running, one RTX 4090, 24,564 MiB listed memory,
12 effective CPUs, 63,997 MiB RAM, 100 GB disk and USD0.4277777777777777/hour.
Original provider start: 1790583184.8321683 (2026-09-28 08:13:04.832 UTC).
Driver 550.144.03; GPU UUID GPU-526970ef-a4a0-3cf7-bb25-f64f31611e6d.
Fresh workspace free bytes 107,329,777,664; no scientific workload present.
Provider reliability 0.9899857 is below the earlier preferred 99.5%, not a
data-integrity guarantee. Detached bounded work and verified local backup remain
required. Unknown SSH host key was accepted only as a new key; no changed key
was bypassed. The full instance guide was read before setup.

Explicit `outputs/rental/vast_53141076/geometry_training_20260928/execution-input.json`
retains USD300 cumulative ceiling and USD120 reserve. USD14.34 is historical
observed spend, not a current bill. USD55.66 carries unresolved prior obligations
and additional conservative headroom (USD70 prior bound total, not a balance).
This fixed run is capped at USD7: 13 hours at USD0.50 guard plus USD0.50 for
storage/transfers. The original clock includes setup/idle; deadline
1790629984.8321683 (2026-09-28 21:13:04.832 UTC). No reset or automatic extension.
The full conditional branch plus preservation reserves 39,840 seconds:
profile300 + 36×fit900 + gate600 + seal120 + 9×prediction180 + CPU300 +
evaluation900 + preservation3600. These are upper bounds, not runtime estimates.
Keep 15 GiB disk headroom; output cap 8 GiB. Account credit is unknown.

## Preparation checkpoint

The empty default environment has no torch/numpy. Install an isolated Python3.11
environment at `/workspace/leaf_geometry_env`, retaining local acceptance versions
torch2.11.0 / torchvision0.26.0 / numpy1.26.4 / Pillow12.2.0 / pytest8.4.1.
Use official CUDA12.6 PyTorch wheels, not default CUDA13 wheels; driver is not
modified. CUDA12.x minor compatibility is documented by NVIDIA, but the genuine
three-arm source-only CUDA profile is the actual feasibility gate.
References: https://pytorch.org/get-started/previous-versions/ and
https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html.

Stage once into fresh `/workspace/leaf_geometry_training_20260928`; no redundant
local archive or old-rental migration. Before a single launch: one deployment
integrity/configuration receipt, Linux owned-process cleanup test, metadata check,
no competing workload/claims, fresh free-disk and rate/clock checks. The detached
operator profiles before training and refuses infeasible work without retuning.
Create quiet monitoring at launch. No training launch/completion is claimed here.

## Backup and handoff

Future local destination: `outputs/vast_results/geometry_training_20260928` on
the user's Mac. Retain selected suffix/head states, predictions, gate/metrics and
all necessary code/config/environment/cohort/filter/launch provenance. Reuse the
existing single local base and original source data. Check incoming size and
15 GiB laptop headroom, transfer once, verify outer SHA against independently
observed remote SHA and all required members without full extraction. Never
download repeated bases, datasets, caches, virtualenvs or optimizer histories.

Rubric impact: controlled method comparison, leakage prevention, reproducibility
and deployability. Assumptions: approved fixed experiment on the user-rented host;
no efficacy claim. Limitations: real CUDA fit/time/accuracy unmeasured, provider
balance unknown. Self-review: immutable science, fresh output, bounded spend and
minimal-backup gates preserved. Next handoff: Main operates; genuine defects go
to registered owners; no repeated scientific review for routine deployment.

### Deployment verification — 08:27 UTC

The sole streamed transfer completed with exit0 at 1790583995.655123, without a
local bulk copy. The accepted deployment helper verified all1,592 inventory
members once and wrote a fresh authorized configuration at
`/workspace/leaf_geometry_training_20260928/run-20260928T0827/config.json`.
Configuration SHA256 `9af6fedd307404c8f222647b26392d2e228f7d267b7596f29a44825c65197278`;
configuration validation ready with no blockers. Linux owned-process/lifecycle
checks:5passed in0.15s, exit0, including the formerly skipped cleanup test.
Actual installed Python3.11.16; torch2.11.0+cu126, torchvision0.26.0+cu126,
numpy1.26.4, Pillow12.2.0, pytest8.4.1. Python patch version is recorded, not
represented as identical to local3.11.15. No recipe or producer modification.

### Single launch and measured CUDA pass — 08:28 UTC

Operator launch acknowledged at1790584092.069528 (08:28:12 UTC), supervisor3171,
birth ticks1148734303, launch root
`/workspace/leaf_geometry_training_20260928/launch-20260928T0828`, token
`geometry-53141076-20260928T0828`. Producer identity
`a8f1511519bac150656f4ffb24787d3d76c20361dbcf6e67bba136285be49217`.
No retry or competing launch. Exact commands/config/PID are in launch.json.
Fresh preflight had no GPU workers, no output/launch/claim, metadata check ready,
and100,777,525,248 free workspace bytes.

The genuine three-arm CUDA profile passed in8.7367s on torch2.11.0+cu126.
M/A/C finite gradients and CPU reconstruction parity all true; peak allocated
1,359,916,544 /1,376,552,448 /1,376,552,448bytes. Paired measured training steps
were0.0419–0.0442s. Maximum padded single-fit estimate352.23s, below900s cap;
this is a profile heuristic, not a campaign completion guarantee.
At1790584124.1946292, operator statecampaign,1step started,0fits complete;
GPU88%,2,066MiBused. Source fitting started automatically after the profile.

Heartbeat `monitor-geometry-training-and-minimal-backup` is ACTIVE every10min,
quiet during normal unchanged progress. At launch, new-instance STOP-after-backup
authority was pending; the later explicit authorization above supersedes that.
Small configuration, launch/profile and full package-environment records are
being retained under `outputs/rental/vast_53141076/geometry_training_20260928`.
No bulk results yet and no backup-completion/accuracy claim.

### Early advancement — 08:30:50 UTC

Live supervisor3171 remains detached underPID1. First source fit
`source-20260926-M-fold-0` completed; its suffix.pt is28,485,615bytes.
The executor automatically advanced to `source-20260926-A-fold-0` at
1790584182.3861148. At1790584250.1649046:1/27 source fits complete, GPU89%,
2,086MiB used. No manual handoff or competing job was needed.
Eight small configuration/admission/claim/launch/profile/environment/transfer
records are now retained locally; config SHA matches the remote configuration
receipt. These are operator records, not completed scientific-result backup.
Existing Research Coordinator received one scoped records update; no scientific
owner/reviewer was awakened. Latest user-facing status may use this observed
progress, not predictions.

### Automatic closeout authorized — 08:36 UTC

The Initiator confirmed automatic STOP of53141076 after this fixed workload,
followed by monitor deletion. Preserve the verified-local-backup prerequisite
and provider-state confirmation. Update the existing10-minute heartbeat
`monitor-geometry-training-and-minimal-backup`, without creating a duplicate.
No running producer/configuration/scientific recipe or resource window changes.
If backup verification fails, preserve remote outputs and report the blocker;
do not stop early or claim completion. SSH loss or STOP CLI exit alone is not
proof of stopped state; uncertain outcomes require status inspection before retry.

### Monitor checkpoint — 08:51 UTC

Read-only observation at1790585471.5906606:16/27 source completion receipts,
up from9 at08:41UTC;17steps started. Active
`source-20261026-A-fold-2` began1790585392.7050428 (08:49:52UTC). The last three
suffix checkpoints advanced at08:47:09/08:48:30/08:49:51UTC, about28.49MB each.
Supervisor3171 is alive underPID1 with matching birth ticks1148734303;
operator statecampaign; both locks held. No exit/error/export, final fits or
comparison streams. Campaign log remains quiet while receipts/checkpoints and
jobs advance normally. GPU48%,2,086MiB; workspace free100,313,149,440bytes.
Last laptop free-space observation64,746,264KiB at08:41UTC is not a transfer
admission; recheck incoming size/headroom before backup. Original deadline and
allowance unchanged, no present resource concern. No intervention, duplicate
work, transfers, owner wake or lifecycle action. Keep the existing monitor and
approved verified-backup → STOP → provider confirmation → monitor deletion
sequence. No routine notification required.

### Complete source no-go and verified local backup — 09:11 UTC

All27 source fits completed; the fixed gate returned
`no_go_source_development`. This is a complete scientific negative result, not
an operator failure. The conditional nine final fits and comparison streams
were correctly skipped. Successful selected export and operator exit0 at
1790586323.6657598 (09:05:23.666UTC); accepted recipes/code remained unchanged.

The independently observed remote archive is716,090,387bytes with SHA256
`bea3c1fd577017a232d7bc54cd0d0803a5ffa168ccdc8cb316a09c436a81a2c6`.
One resumable transfer completed with exit0 into the actual Mac directory
`outputs/vast_results/geometry_training_20260928`; selected.tar.gz,
archive_manifest.json, export_receipt.json, complete.json and source_gate.json
are retained. Before transfer61,727,485,952bytes were free; afterward
60,936,318,976bytes remained, above the15GiB reserve.

The accepted packaged streaming verifier passed at1790586691.373014:
exact outer/member hashes,27 suffix states,27 held streams,0 comparison streams,
input/producer/receipt bindings and independently reconstructed source gate.
No full extraction or model loading. Evidence: backup_verification.json and
remote_backup_authority.json in that backup directory. Existing local base,
author source and original cohorts are reused; no redundant base/data downloads.
Final launch/status/exit records join the already retained config, admission,
profile, transfer and full environment records under
`outputs/rental/vast_53141076/geometry_training_20260928`.

Fresh post-backup remote checks at1790586764.9177518 found both locks released,
no required workers/transfers and no GPU processes. Authenticated provider state
at1790586725.7167172 identified exact53141076 as running; observed rate unchanged.
All authorized STOP prerequisites are met and recorded before taking it offline.
STOP not yet issued at this checkpoint; actual stopped state must still be
verified. The connected provider console is signed out; no alternate connected
browser was available. Preserve uncertainty if the in-container status channel
closes during STOP. No additional experiment, review or rental is authorized.

### STOP issued; final provider confirmation pending — 09:14 UTC

The Initiator reiterated automatic shutdown before leaving. After all verified
backup and idle prerequisites above, a fresh authenticated response at
1790586844.65806 still showed exact53141076 running. One authorized STOP was
sent at1790586844.6581037. The provider CLI returned0 at1790586845.7433896
(09:14:05.743UTC), then SSH closed before the post-stop authenticated status
could return. No repeated STOP or other lifecycle action was attempted.

Actual stopped/exited state and cessation of compute billing remain UNCONFIRMED.
The only connected browser is signed out of Vast, and no local Vast CLI is
installed. The Initiator was notified once to sign in for final verification;
do not spam reminders or repeatedly probe SSH. All required local results remain
verified in the recorded716MB backup. Preserve the instance/disk and original
spending records; storage charges may continue after STOP.

Update the existing monitor to verification-only closeout. It must not rerun,
redownload, rehash unchanged results, wake owners, or blindly repeat STOP.
When authenticated provider access is available, inspect only53141076. On
confirmed actual stopped/exited state, update closeout.json and this checkpoint,
notify the Initiator and delete the monitor. If a fresh authenticated observation
instead proves it still running with no new work, one bounded authorized STOP
retry is permitted followed by verification. No confirmation can be inferred
from SSH disconnection, intended state or CLI exit alone.

### Monitor removed at the Initiator's request — 09:23:50 UTC

The Initiator asked, "if done remove schedule", after being told the scientific
batch and verified backup are complete and the final provider stopped state is
still unconfirmed. This latest direct instruction supersedes the earlier rule
to retain monitoring until provider confirmation. The app tool confirmed deletion
of `monitor-geometry-training-and-minimal-backup` at09:23:50UTC. No replacement
monitor, repeated STOP or other lifecycle action was created or sent.

The716,090,387-byte local archive and verification remain unchanged. STOP was
sent once and returned0; actual stopped state/compute-billing cessation remain
unconfirmed. The provider console still displayed Login and disabled Instances
during this request. Do not equate monitor deletion with provider-state proof
or silently recreate the schedule. Further state verification can be completed
when authenticated access is available in a user-authorized continuation.
