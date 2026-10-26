# Korea A100 — crop-supervised continuation

## Final closeout — 14 October 22:27 Shanghai

The fixed nine-arm run completed at 14:19:03 UTC with `status=completed`,
`error=null`, no automatic retry. All nine checkpoints passed actual tensor
roundtrip during training. The independent existing `audit_results` verifier
returned `verified_real`: nine checkpoints, 1,242 prediction rows, complete
training journals, matched inputs/parents and recomputed metrics/contrasts.
Each arm used 580 Fit photographs, 73 updates and 3,480 answer sequences;
138 exposed-development predictions per arm, zero invalid outputs.
Original greedy three-view deployment and all frozen settings were retained.

### Measured result

| Seed | Condition | Correct / 138 | Macro recall | Early / 14 | Late / 101 | Mold / 23 |
| --- | --- | --- | --- | --- | --- | --- |
| 17 | A: matched continuation | 116 | 72.41% | 9 | 93 | 14 |
| 17 | B: crop augmentation | 115 | 72.08% | 9 | 92 | 14 |
| 17 | C: augmentation + consistency | 116 | 73.53% | 9 | 92 | 15 |
| 29 | A: matched continuation | 116 | 71.29% | 9 | 94 | 13 |
| 29 | B: crop augmentation | 113 | 73.28% | 11 | 90 | 12 |
| 29 | C: augmentation + consistency | 115 | 73.94% | 11 | 92 | 12 |
| 43 | A: matched continuation | 121 | 79.47% | 10 | 94 | 17 |
| 43 | B: crop augmentation | 114 | 78.28% | 10 | 86 | 18 |
| 43 | C: augmentation + consistency | 115 | 78.61% | 10 | 87 | 18 |

Across-seed mean accuracy A/B/C: **85.27% / 82.61% / 83.57%**.
Mean macro recall: **74.39% / 74.55% / 75.36%**.
Mean per-class recall A/B/C: Early **66.67% / 71.43% / 71.43%**;
Late **92.74% / 88.45% / 89.44%**; Mold **63.77% / 63.77% / 65.22%**.
These are three-seed means over the same 138 photographs, not 414 independent
photographs or held-test results.

Matched paired fixes/harms, in seed order 17/29/43:
B−A **1/2, 2/5, 1/8**; C−A **2/2, 2/3, 1/7**;
C−B **1/0, 2/0, 1/0**. C improves on B in every seed without paired regressions,
but ties/loses to A overall. C versus A averages −1.69 percentage points accuracy
and +0.97 points macro recall; the Early/Mold recall gains do not offset the Late
blight losses. The frozen flags are `consistency_adds_to_diversity=true`,
`consistency_vs_continuation=false`, `crop_diversity=false`.
Do not promote B or C as a better overall recognizer or claim a novel algorithm.
This shows a small consistency contribution within an inferior augmentation
recipe, not an established product improvement or independent confirmation.

### Performance, preservation and Stop

All training/evaluation finished normally in about one hour. Per-arm training
356–374s, evaluation 31–35s; sustained approximately 1.58 photographs/sec.
No extra GPU probe, acquisition, retraining, condition, tolerance change or
hidden retry. At terminal observation GPU allocation was 0MiB and the original
2549/2615/2616 processes and owned groups were independently absent.

The existing `preserve-closed-run.py` ran once after reaping and audited the
completed run. All **58 payload files / 28,679,055 raw bytes** are independently
retained on Mac in
`outputs/preservation/leaflab_crop_continuation_55930472_20261014/`.
`crop-continuation-final1.tar.gz`: 59 members, 17,935,726 bytes,
SHA256 `7afd5f5c9203f8da947cce7783541850d7d6e0a02d5b36915f5bf1085e3fa450`.
Local byte-only verification exited 0 and matched every count, size and hash;
`mac-readback.json` records the result. All new checkpoints, predictions,
journals, logs, controls and the source kit are covered. Existing input custody,
public Qwen weights and runtime were intentionally not duplicated. No local
image decoding or model/tensor execution occurred.

Main notified the exact inventory, destination and verification before Stop.
Fresh provider GET matched instance55930472/host570254/machine147175, running;
fresh host/boot and owned-process/group absence checks passed. One PUT Stop
returned HTTP200/success at epoch1791987948.5053859 (14:25:48 UTC).
Provider UI independently progressed from Stopping to Inactive; expanded exact
instance55930472 showed **Current Status: Exited / Intended Status: Stopped**
by14:27UTC. Compute is stopped and disk retained; storage may remain billed.
The five-minute follow-up was deleted through the app, confirmed
`deleteStatus=deleted`. No Destroy, other-host action, new run or promotion.

Rubric: controlled methodology, implementation, critical interpretation and
reproducibility. Main self-review only; A/B/C hold, no invented independent
review. Next handoff: completed all-seed findings to the human;
future changes/independent-photo confirmation require a separate decision.
Files changed: this checkpoint, current/next records, contribution/weekly/thread
records and compact custody receipts. Historical evidence and sources preserved.

## Latest actual check — 14 October 22:09 Shanghai

Seven of nine arms are complete; seed43 crop augmentation is active at
248/580 photos, 31 updates in 156.680452s. Exact host, boot, GPU and original
2549/2615/2616 process births remain unchanged. No exit/failure marker; 25,363MiB
GPU memory, 54C, 90,919,268,352 disk bytes available. Sustained throughput remains
about 1.58 photos/sec. Approximately eleven minutes of training/evaluation remain
at the observed cadence, plus final audit and preservation; this is an estimate.

All three seed29 results now have independent prediction-count, accuracy,
per-class/macro-recall, matched-ID and checkpoint byte/SHA readback PASS.
Each has 580 Fit photos, 73 updates, 3,480 answer sequences and 138 development
predictions; no invalid outputs.

| Seed29 arm | Correct/138 | Macro recall | Early/Late/Mold correct |
| --- | --- | --- | --- |
| Matched continuation | 116 | 0.712923 | 9/94/13 |
| Crop augmentation | 113 | 0.732848 | 11/90/12 |
| Crop augmentation + consistency | 115 | 0.739448 | 11/92/12 |

Paired fixes/harms: B−A 2/5, C−A 2/3, C−B 2/0. Consistency improves Early
blight and macro recall in this seed, but loses one overall correct prediction
against matched continuation. Together with seed17, this is not an overall
accuracy win. No protocol change, promotion, independent-test claim or new run.
Seed43 and final audit/custody remain pending; fixed deadlines are unchanged.

## Latest actual check — 14 October21:40 Shanghai

All three seed17 arms completed with580Fitphotos/73updates and138development
predictions each. Independent prediction counts,accuracy,per-classrecall,macrorecall,
matched IDs and checkpointbyte/SHA readbacksPASS;0invalid allthree.

| Seed17 arm | Correct/138 | Macro recall | Early/Late/Mold correct | Train/eval seconds |
| --- | --- | --- | --- | --- |
| Matched continuation | 116 | 0.724115 | 9/93/14 | 365.006/32.041 |
| Crop augmentation | 115 | 0.720815 | 9/92/14 | 364.948/34.868 |
| Crop augmentation + consistency | 116 | 0.735307 | 9/92/15 | 374.370/33.071 |

Pairedfixes/harms:B−A1/2,C−A2/2,C−B1/0. This first seed does not establish an
accuracygain over itsmatchedbaseline. No queuechange or promotion; two seeds
remain. Allthree actualcheckpoint tensorroundtrip flagsPASS fromtheproducer.
NewBpin2,183,631B/c54dc5f5435364f3b4b188208d288a09259250a0d3345a3351a8900e27d05746;
Cpin2,183,717B/92f18f9b09fe6886bbb28b3b993f9fbb594e911fa98d01add7c64af657dc5176.

At13:39:55UTC sameworker2616 hasenteredseed29continuation(first8in4.921809s).
3/9complete,noerrors,97%GPU,25,363MiB,51C,90,931,798,016Bdiskfree.
Observedallarmcadence projects~40minremainingpluscustody; unchangedresearch
window still~3h08. Finalfullaudit/backup pending; no repeat setup or GPUprobes.

## Latest actual check — 14 October21:30 Shanghai

One of nine arms is complete: seed17 matched continuation,580Fitphotos,
73updates/3480answersequences in365.005713s;138original-view development
predictions in32.040608s. Actual checkpoint tensor roundtrip was performed by
the runner; independent small checkpoint byte/SHA and prediction-count/accuracy
readback now PASS. Checkpoint2,183,459B,
SHAa3c0080a96d9f25f3085bd04f049a04102fb4621739518b231da2993e1a8d7fc.
Baseline116/138correct,0invalid,macrorecall0.7241149581;
Early9/14,Late93/101,Mold14/23. This is a partial baseline result,not a new-method
gain or independent confirmation. Do not select/adjust the fixed queue from it.

Same worker2616 is already training seed17crop_augmented:328/580photos,
41updatesin205.755391s at13:29:57UTC. No failure/exit marker. Exacthost/boot/GPU
unchanged,25,361MiBresident,50C,90,937,856,000diskbytesfree. Fullremaining queue
at observed ~397s/arm projectsabout50min pluscloseout,versus~3h18researchleft;
C-armtime remains unmeasured. No relaunch,sourcechange,additionalmodeltest or
repeat acquisition. Final fullresult custody remains pending; monitoringcontinues.

## Initial release record

14 October 2026,21:22 Shanghai. Main-only execution of the frozen nine-arm
training comparison, not a diagnostic replay. The human started this new A100,
then explicitly approved **four hours / $5 total including setup and backup,
Stop earlier after verified Mac custody**. No new rental/purchase or old-host
action. Existing A/B/C stay on hold. No trained result yet.

## Resource and bounds

- Instance55930472,providerhost570254,machine147175,Korea.
- SSHroot@125.249.86.45:11103;hostname6c7ac7819943;
  boot976e775c-be0e-49ab-8bb1-05dccf13daee.
- A10080GBPCIe,GPU-3c94c032-61d2-681c-dbd7-0e44eeccd94c,driver595.84;
  initial81153MiBfree,107253080064diskbytesfree. UI128.9GBRAM; cgroup
  memory.max259498442752B is not claimed as the purchased allocation.
- Fresh current-instance provider GET supplies actual start1791983294.6597085,
  13:08:14.659708UTC, earlier than the initial proc1 observation13:09UTC.
  Four-hour computeStop17:08:14UTC/15October01:08:14Shanghai;
  research16:48:14UTC,20minpreservationreserve.
  Begin terminal preservation by16:40UTC. Never reset the clock between stages.
- Fresh provider rate$0.8277777778/hr; request uses conservative$0.83/hr,
  bandwidthdownload$2.666667/TB andupload$4/TB. Remaining$5envelope covers
  required small transfer. Added balance does not change experiment scope.

## Actual actions

First SSH connection closed before login; subsequent handshake required ordinary
new-host TOFU acceptance,then authentication succeeded. No old key replaced.
Instance identity independently matches authenticated provider UI. The new
container has no installedtorch/transformers,so only the proven required runtime
and pinned publicQwen14files are being provisioned directly from official sources.
No dataset download,instance-to-instancecopy,Gemma/Pixtralorindustrialassets.

Sole setup release14October13:14:04UTC:runtime timeout2163/SID2163,
Qwen timeout2164/SID2164,bothstartticks553828933,independent900sTERM/KILL5.
`setup-release.json`,per-job launch/exit/logs are under remoteROOT below.
Do not duplicate setup; read actual exits,receipts and child identities.

Byte-only local transport is complete:721payloads/59,577,287rawB,
60,282,880BtarSHA7f28b564a473791466a7d9a05f8d70bf90ddfced733dac25fae30142241d1132.
Only718requiredphotos+threepinnedretainedparents;everypayloadreadbackPASS.
Sourcekitunchanged250812BSHAc7bd315c9fa01e787897ba2497012fbe537cf5f28951e3f51677b0c50c037bed.
Both archives remotely extracted and all35source/721inputpayloads independently
size/hash/countPASS at13:15:10UTC. Runtimecompleted13:16:21UTC,exit0:
torch2.9.1+cu128,transformers5.19.0,CUDA12.8,cuDNN91002,A100BF16True.
Public Qwen completed13:18:19UTC in254.622263s; all14files/8,887,292,732B
size/SHA PASS, setup exit0. Both setup leaders absent before training release.

## Sole training launch

`issue-training.py` was invoked once,exec25008exit0. Supervisor2549/SID2549/
startticks553856152 launched13:18:36UTC. Actual timeout2615/SID2615/
startticks553856460 is bound to12560s/INT/KILL10,endingbeforetheunchangedresearch
cutoff. `request1.json`SHA44b3c2156654797ad76694c645331564a597379365d255864803a8bb899d5453.
Read `run1.launch.json`, `run1.process.json`, `run1.exit.json`, `run1.log`,
`run1/progress.json`, `supervisor1.log`. Never invoke the issuer again or duplicate
a launch after an uncertainconnection. Sourcekit and method remain unchanged.

Actual worker2616/PPID2615/PGID2615/SID2615/startticks553856460,
born13:18:39UTC. Real training entered13:19:14UTC. At13:21:14UTC the latest
published progress is seed17/continuation,168/580photos,21updates,in107.632169s;
88→168 takes50.545281s,about1.58photos/sec. First8 took6.670318s. No completed
arm/evaluation/accuracy yet. Rough fulltraining extrapolation is55min plus
evaluation/backup,comfortably below the remaining3h27research window; this is
not a completion promise or a measured C-arm runtime.

Six lightweight2-secondGPU samples show32–98%utilization,25,309MiBresident,
68.9–323.9W and44–48C; activity varies across CPU preparation/forward/backward.
Sustained photo throughput,not one high utilization sample,is the fit basis.
90,940,977,152diskbytesfree. No additional diagnostic/model run was launched.

`preserve-closed-run.py` is staged outside the immutable scientific kit. After
actual exit/reaping,run it once with the remote runtime: it audits completed
JSON metrics and archives all unique run1outputs/smallrootcontrols/sourcekit,
excluding already-preservedinputs/publicweights/runtime. Its byte-only
`--verify /absolute/local/archive.tar.gz` mode may run on Mac with the existing
generated-testPython; three generated fixtures PASS(valid,corrupt,duplicate).
Actual finalarchive/custody does NOT exist yet. Destination:
`outputs/preservation/leaflab_crop_continuation_55930472_20261014`.

Five-minute quiet follow-up `finish-korea-crop-training-and-preserve-results`
is ACTIVE. It expires absolutely14October17:20UTC,withcloseoutby16:40UTC and
Stopby17:08:14UTC; delete on earlierterminalcloseout. First scheduler request
lacked destination and was rejected without creation; corrected thread-bound
request created one automation. No effect on model execution or clocks.

ROOT`/workspace/leaflab_crop_continuation_55930472_20261014`.
Localcontrols`outputs/leaf_recognition/crop_consistency_20261014/korea-55930472`.
Preparedspec/source/tests remain those in the
[preparation checkpoint](2026-10-14_leaflab_crop_consistent_preparation.md).

## Next and evidence limits

Setup,readbackandsoleissuance are DONE; do not repeat them. Observe this actual
run's progress/remainingfit,then complete the fixed9arms(threeconditions×
seeds17/29/43). Keep originaldeployment
views,greedydecoding,580Fit/138exposeddevelopment,frozenparents/scorer/model.
No sweeps,heldtest,automaticretry or promotion. Source tests are not GPU results.

Independently audit metrics/predictions and remote tensor readback; preserve all
unique checkpoints,outputs,source/control/errorhistory in a modest inventoriedMac
archive. Verify everycount,size,hash; notify exactinventory/destination before
Stop55930472once and independentlyverifyStopped. NeverDelete. Macremainsstorage/
code/generatedtests/JSONonly. No realimage/model execution. Positive development
results still require separately admitted independent-photo confirmation.

Rubric:fairmethodology,implementation,reproducibility,honestinterpretation.
Selfreview:scientificsourceunchanged;newoperatorresourcesandboundedsetup only.
Next handoff:Mainactualrunandcustodyreport;no fabricatedreview/approval/results.
