# Phase II Adaptive Teaching Policy — GPU Checks, VM Diagnosis & Infrastructure Readiness Archive

Consolidated CUDA/GPU validation, host admission, memory detection, monitor lifecycle, idle-work investigation, and VM lifecycle diagnosis logs.

Merged from **9** unpinned intermediate research documents (full text preserved losslessly; SHA256-pinned primary findings remain unchanged at `docs/research/`).

## Contents

- [PHASE_II_TEACHING_PREPARATION_READINESS.md — Teaching preparation revision — source verified, GPU run not authorized](#phase_ii_teaching_preparation_readinessmd-teaching-preparation-revision-source-verified-gpu-run-not-authorized)
- [PHASE_II_TEACHING_MEMORY_READINESS.md — Teaching runner memory detection — local readiness](#phase_ii_teaching_memory_readinessmd-teaching-runner-memory-detection-local-readiness)
- [PHASE_II_TEACHING_MONITOR_LIFECYCLE_READINESS.md — Teaching monitor lifecycle repair — local readiness](#phase_ii_teaching_monitor_lifecycle_readinessmd-teaching-monitor-lifecycle-repair-local-readiness)
- [PHASE_II_TEACHING_GPU_CHECK_READINESS.md — Teaching GPU check runner — local source readiness](#phase_ii_teaching_gpu_check_readinessmd-teaching-gpu-check-runner-local-source-readiness)
- [PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md — CUDA validation completed; runtime forecast remains unstable](#phase_ii_teaching_gpu_check_findingsmd-cuda-validation-completed-runtime-forecast-remains-unstable)
- [PHASE_II_TEACHING_HOST_ADMISSION_20261018.md — Teaching validation — host admission closeout, 18 October 2026](#phase_ii_teaching_host_admission_20261018md-teaching-validation-host-admission-closeout-18-october-2026)
- [PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md — Retained GPU check: exact comparisons pass; procfs exit monitoring fails](#phase_ii_teaching_retained_gpu_check_20261018md-retained-gpu-check-exact-comparisons-pass-procfs-exit-monitoring-fails)
- [PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md — Teaching runner: VM lifecycle diagnosis, repair and closeout](#phase_ii_teaching_vm_diagnosis_20261018md-teaching-runner-vm-lifecycle-diagnosis-repair-and-closeout)
- [PHASE_II_TEACHING_IDLE_WORK.md — Phase II teaching policy: GPU idle-work investigation](#phase_ii_teaching_idle_workmd-phase-ii-teaching-policy-gpu-idle-work-investigation)

---

## PHASE_II_TEACHING_PREPARATION_READINESS.md — Teaching preparation revision — source verified, GPU run not authorized

> Original path: `docs/research/PHASE_II_TEACHING_PREPARATION_READINESS.md`

## Teaching preparation revision — source verified, GPU run not authorized

17 October 2026 · Main-only source implementation; A/B/C hold

### Outcome

The approved conservative optimization is implemented and **139 generated checks pass**. The previous pilot used CUDA for teacher and student computation; repeated CPU image preparation was its largest timed bucket, not evidence of CPU training. The revised code additionally rejects native model/gradient/optimizer-moment placement outside CUDA. No GPU was restarted or rented, no scientific inputs were executed on the Mac, and native speedup remains unmeasured.

The [approved design](../superpowers/specs/2026-10-17-teaching-preparation.md) preserves every scientific setting. The [sealed source-only revision](../../outputs/phase_ii/teaching_preparation_20261017/preparation-v2-source.tar.gz) is portable but is **not an execution release**. Its authority template remains explicitly unapproved. The original v1 package and archived results are unchanged.

### Implemented changes

| Waste or risk | Source change | Equivalence / fairness safeguard |
|---|---|---|
| Repeated JPEG decode, crop and bilinear resize | Cache exact resized RGB uint8 views in a bounded in-memory LRU | Row provenance, geometry, flip, view kind and transform version in key; original float32 normalization order retained; no disk/input duplication |
| Preparing all sixteen candidate views for recognition-only probes | Prepare only ten recognition views | Same probe population, labels, order, chunk size and float64 losses |
| Preparing an unused placeholder probe on ordinary updates | Keep validated batch metadata but do not materialize unused pixels | Probe access fails if no feedback probe was prepared |
| Rebuilding random teaching inputs for diagnostic feedback | Reuse the paid teaching adapter and attach only probes | Teaching preparation/transfers charged before diagnostic work; probes cannot warm the training cache |
| Repeated host-to-device input/target transfers across temporary branches | Stage detached adapter-owned tensors once, reuse recognition stacks | Created outside inference mode; no learner feature/output caching; forward batch sizes, gather order and losses unchanged |
| Accidental CPU model work | CUDA-only model/buffer checks and committed-update gradient/moment audits | CPU scalar AdamW step counters allowed; first-update and endpoint placement receipts added |

The cache is capped at10GiB and reduced when OS-reported available RAM would leave less than4GiB headroom. Full train flip-state plus validation resized uint8 coverage is about9.52GB (8.87GiB), excluding transient normalized batches and other process memory; this is an analytical storage count, not a measured peak. Every independent endpoint starts cold. Probe pixels bypass the reusable cache, preventing excluded random diagnostics from subsidizing later method preparation. Continuations start cold too and pay actual preparation misses; future cost results must disclose this conservative lifecycle rather than assume uninterrupted warm-cache timing. Admission headroom is not a guarantee against unrelated memory pressure.

Input bytes are verified at admission and decoded/hash-checked on cache miss. Cached pixels pin those admitted bytes; the code does not repeatedly reread the same file on a hit. Inputs must remain immutable during the admitted run. All validation and train cache identities remain separate.

### GPU versus CPU

Archived v1 native entry rejects absent CUDA and constructs the student with `.cuda()`; teacher/head placement and input transfers use CUDA. The native student peak was2,860,223,488allocated bytes and3,374,317,568reserved bytes. This confirms GPU allocation, **not** a sustained utilization percentage. The retained source and successful native model operations establish GPU model execution; no claim of continuous4090 saturation is made.

Intentional CPU work remains: image decoding/cropping/normalization, small controller fits, reporting and checkpoint serialization. Moving resize/normalization toGPU, changing feature/probe forward batching, mixed precision, compilation, batch size, optimizer, schedule or feedback frequency was not approved and was not done. Cache storage does not imply the model trains onCPU.

### Other work reviewed and retained

- 4,221temporary optimizer/probe steps per complete trajectory are required by the frozen measurement design, not accidental duplicate training.
- Full learner-state forks, RNG restoration, state digests, finite-value checks and checkpoint readbacks are expensive but scientifically required; none was removed.
- Teacher extraction and readback, chronological refits, same-seed numerical diagnostics, shadow assessments and all declared validation curves remain intact.
- Features depend on the current learner and must be recomputed. Tests explicitly reject treating cached inputs as permission to cache changing features.
- Initialization, synchronous file writes, controller fits and transfer/synchronization overhead can still consume time. This revision does not claim to eliminate all overhead or establish a full-queue completion estimate.

### Verification and source custody

Test-first checks initially failed on seven missing optimization interfaces; the memory-budget check also failed before implementation. Final proportional suite: `tests/teaching_pilot`, `tests/teaching_profile`, `tests/teaching_policy_v2`, `tests/teaching_policy` — **139 passed in33.52s** using the existing local test environment, no installation. All fixtures use artificial pixels and tiny randomly initialized networks, not retained images or trained models.

The new checks establish bit-for-bit normalized-input equality against the literal original expression at sizes2,17,224; exact crop/flip/coordinate equivalence; immutable bounded eviction; stale-identity rejection; no unused/probe candidate preparation; reuse of teaching storage; recognition reuse after inference-mode access; identical generated losses, gradients and AdamW-updated parameters; no stale learner features; cold-per-trajectory integration; and CPU rejection by native placement guards. Existing replay, failure restoration, leakage, metric, checkpoint and full generated-run checks remain passing.

No native CUDA equivalence/performance test was run for this revision. Actual4090 throughput, complete-path timing after feedback begins, GPU utilization, CUDA parity and new peak memory remain release gates for a separately approved bounded admission. A short capacity test must not again substitute for whole-queue feasibility, including teacher work, all twelve endpoints, any cost continuation, backup and shutdown.

Byte comparison confirms frozen `contracts.py` and historical `teaching_profile`, `teaching_policy`, `teaching_policy_v2` source are unchanged. The revision contains100payloads /1,988,963bytes (93unchanged baseline payloads, five replaced, two added). Compressed source archive553,465bytes, SHA256 `5da09cbe3fa5419fb7f92d0433bcfb338903b12c982a0eef7b82b774bb440771`; all source payload counts/sizes/hashes and archive members verified. Config, population, input pins, requirements and unapproved authority template are byte-identical to v1. [Verification receipt and changed-file hashes](../../outputs/phase_ii/teaching_preparation_20261017/source-verification.json).

Editable source remains in the existing isolated workspace at `/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification`. No merge, push, worktree deletion or unrelated-file cleanup was performed.

### Review and handoff

Files changed: pilot `images.py`, `native.py`, `adapter.py`, `runner.py`, README; new `devices.py` and generated `test_preparation.py`; approved design/plan, source-only package/receipt, reporting and compact records. No source change is applied to the completed native run or used to revise its measured timings.

Affected rubric areas: implementation effort, technical depth, methods integrity and reproducibility. Evidence: [pilot findings](PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md), archived timing/source, generated test output and byte-verification receipt. Assumptions/limitations are stated above; no speedup, new scientific result, novelty or independent-person approval is claimed. Main combined self-review found the loss, view counts, batch sizes, RNG/split/metric boundaries and cost-cache isolation preserved. The debugging/design/test-first/verification workflows shaped those safeguards; reports independently separate measurement, selection, recognition and cost.

Next handoff: human review of this source revision and the negative/partial pilot evidence. GPU execution, restart, rental or another scientific run requires fresh bounded authority. No new automation is created or implied.

---

## PHASE_II_TEACHING_MEMORY_READINESS.md — Teaching runner memory detection — local readiness

> Original path: `docs/research/PHASE_II_TEACHING_MEMORY_READINESS.md`

## Teaching runner memory detection — local readiness

18 October 2026 · Main · A-047

The requested memory repair is implemented, tested and packaged for a bounded
GPU validation. **316 affected tests pass; 203 checks pass against the packaged
code.** Each suite explicitly skips two Linux-only tests on this Mac. Counts
overlap. Scientific settings and the complete 176-case validation manifest are
unchanged. No GPU was contacted, restarted or rented during this repair.

### Repair

The previous runner accepted only a unified cgroup v2 hierarchy. The
[preserved host diagnostic](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/payload/host-admission-diagnostic.json)
instead shows the memory controller in cgroup v1, with a hybrid `0::` entry and
a container subtree mounted at `/sys/fs/cgroup/memory`.

The new reader selects the actual memory controller and maps the process path
relative to the mount root. It reads v1 hard limits and current usage, applies
visible ancestor constraints, and handles the numeric unlimited sentinel without
assuming unlimited host RAM. Memory-plus-swap constraints are included when
exposed; missing enabled counters are rejected. Existing v2 behavior is retained,
with an additional mount-change check during sampling.

For subtree mounts, the reader requires the kernel's hierarchical cap. It uses
occupied host RAM, plus occupied swap for memory-plus-swap limits, as a conservative
snapshot estimate of hidden parent usage. This avoids assuming that hidden
siblings use no memory. The estimate may reject a busy shared host; it is not
a reservation or a mathematical bound on kernel charges. The original **10 GiB
cache cap and 4 GiB reserve** remain intact. Missing, malformed, duplicate,
indirect or changing evidence blocks admission.

Interface and accounting details were checked against the
[Linux memory-controller documentation](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v1/memory.html),
[Linux 5.15 hierarchy-cap implementation](https://github.com/torvalds/linux/blob/v5.15/mm/memcontrol.c#L3747),
and [mountinfo root semantics](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html).
The hidden-parent estimate is an engineering inference; the kernel's usage and
precharge counters are not exact instantaneous allocation budgets.

### Local verification and review

The old code first failed the new v1/hybrid and subtree regressions. Tests now
cover the archived membership/mount topology using generated memory counters,
parent/sibling pressure, hidden hierarchy caps, unlimited values, low memory,
swap constraints, missing/malformed/duplicate counters, unsafe paths, and changes
to membership, mounts and limits during sampling. The actual stopped host's
current counters are not known from these fixtures.

The first complete affected run passed 312 tests before the last review changes.
The final run passed **316 tests, two Linux-only skips**, in 35.80 seconds.
A pre-existing generated scheduler warning remains. The packaged-code run passed
**203 tests, two skips**, in 3.84 seconds, with imports explicitly checked to come
from the new bundle. An initial packaged-test invocation had fixture import-path
errors; its corrected final invocation passed. These are local generated and
metadata checks, including harmless subprocesses and existing tiny learners.
No real images, pretrained models or retained tensors/checkpoints ran on Mac.

Main's bounded internal technical review found one missing-both-swap-counters
case. Two failing regressions were added before the fix. Follow-up review found
no remaining material issue in that scope. This is internal review, not
independent-person or institutional approval.

### Packaged handoff

- [Runner v11 verification](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v11-memory/source-verification.json):
  35 payloads, inventory `54223f2b43175e04190ce061795dd566a6902fca46036a462ddbb1053d26aaf4`.
- [Runner archive](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v11-memory/runner-source.tar.gz):
  36 members, 257,541 bytes; every member read back and verified.
- [Study v3 inventory](../../outputs/phase_ii/teaching_gpu_check_20261017/package-study-v3-memory/bundle/INVENTORY.json):
  51 payloads; inventory `979ac63be025fc196d10e00a6f51482547f687e65bc42415fafa955c3abe338a`.
  Only its operational dependency pin changes; it embeds the repaired reader.
- [Combined byte/test verification](../../outputs/phase_ii/teaching_gpu_check_20261017/memory-v11-verification.json),
  [affected test results](../../outputs/phase_ii/teaching_gpu_check_20261017/memory-v11-final-tests.xml),
  [packaged test results](../../outputs/phase_ii/teaching_gpu_check_20261017/memory-v11-sealed-final-tests.xml).

All 98 scientific v1 and 100 preparation v2 payloads still match their original
pins. The 176-case manifest remains
`5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`.
The former v10 package and all preserved failures remain immutable. No loss,
optimizer, RNG, precision, image preparation, cache policy, seed, split, epoch,
batch, metric or scientific workload setting changed.

### First action on the next GPU check

After unpacking the source-only runner, run this small check with the available
system Python **before** installing/building a runtime or transferring inputs:

```sh
python3 -I -B teaching_gpu_check/preflight.py
```

It imports only standard-library code and prints memory JSON: `ready` with exit0,
or `blocked` with exit2 and the reason. This is memory admission only. Repeat it
under the pinned runtime, then run the two Linux lifecycle tests and the existing
bounded CUDA/exactness/timing validation. A valid host, full CUDA check and measured
forecast remain prerequisites for the study. A GPU-model change is not indicated
by this memory-parser defect. Instance 56499504's last independently verified
state remains Stopped; this local repair performed no provider action.

### Scope, provenance and next handoff

Source changes in the existing isolated preparation worktree:
`tools/teaching_gpu_check/{environment.py,memory_v1.py,preflight.py,README.md}`,
its environment/new-memory tests, and the study packager/test dependency pin.
New source packages and this readiness record are local artifacts; no commit,
merge or public upload was performed. Compact assignment/status/next/decision/
contribution/weekly/registry records retain the prior history.

The Initiator explicitly requested implementation and local testing. Main owned
the repair and integration; A/B/C remained on hold. The debugging and test-first
workflows produced the reproducer and regressions; final verification checked
the actual packaged bytes. Affected rubric: implementation depth, reproducibility
and critical evaluation. No speedup, recognition gain, twelve-run duration,
novelty, grade or submission approval is claimed. Human review and institutional
disclosure requirements remain applicable. The handoff is ready for GPU validation.

### 18 October 14:05 Shanghai — current-instance study handoff

The later user-supplied instance 56505236 passed live memory admission, the
pinned runtime and both real Linux lifecycle tests. Its single native check is
running; this is not yet full-study clearance. The Initiator explicitly approves
all twelve unchanged runs on this same GPU after all checks pass, with no routine
question or shutdown between stages. Older automatic-Stop instructions do not
apply to this retained instance.

During handoff preparation, Main reproduced a stale hard-coded prior instance
in the study evidence loader. Study v4 now requires the current authority's
instance, hostname, boot and GPU to match the preserved check, and enforces the
v11 source pin. It also requires inventoried supervisor/outer birth and matching
successful parent-reap evidence. The worker repeats the same admission. This is
an operational evidence repair, not a scientific or running-check modification.

The regression first rejected valid new-instance custody. The final affected
suite passed 335 tests with two Mac/Linux-only skips and the pre-existing tiny
generated scheduler warning; 83 study tests then passed against the sealed
package with import paths checked. Early packaged-harness layout/import errors
were corrected; they were not GPU failures. Bounded internal review found no
additional material blocker in this change. No real image, pretrained model or
retained tensor ran on Mac.

[Study v4 package evidence](../../outputs/phase_ii/teaching_gpu_check_20261017/study-v4-package.json)
records all 51 payloads/985,545 bytes and every archive member. Only study
`evidence.py`, `run.py` and its generated evidence tests differ from v3. All
scientific v1/v2 payloads, the v11 check/monitor and 176-case manifest remain
byte-identical. [Affected tests](../../outputs/phase_ii/teaching_gpu_check_20261017/study-v4-local-tests.xml)
and [sealed study tests](../../outputs/phase_ii/teaching_gpu_check_20261017/study-v4-sealed-study-tests.xml)
support the local claim, not native success or a measured speedup.

Main remains accountable under A-047; A/B/C are on hold. The affected rubric
surfaces are implementation depth, reproducibility and critical evaluation.
Next handoff: tested session-only custody/reaping operator, complete native
acceptance, off-instance check custody, then a finite measured study schedule.
Do not repeat extraction, validation issuance or change scientific settings.

At 14:12 Shanghai the session-only study/custody handoff also passes ten focused
tests under the local isolated Python 3.11 runtime. Main's combined internal
review corrected comparison ordering and ensured completed but non-clearing
checks can still be preserved without granting study acceptance. The custody
proof is distinct from the sealed v4 metadata acceptance gate. The exact source
pins and future command/deadline sequence are in the execution checkpoint.
An abrupt OOM/SIGKILL with missing final lifecycle JSON still needs a separately
reviewed non-native custody recovery; it is not permission to rerun science or
stop this retained GPU. No new helper, study source or authority was deployed.

---

## PHASE_II_TEACHING_MONITOR_LIFECYCLE_READINESS.md — Teaching monitor lifecycle repair — local readiness

> Original path: `docs/research/PHASE_II_TEACHING_MONITOR_LIFECYCLE_READINESS.md`

## Teaching monitor lifecycle repair — local readiness

18 October 2026 · Main only · A-047 · A/B/C hold

The requested local repair is complete and packaged. **281 affected tests pass;
two Linux-only tests are explicitly skipped on this Mac.** Packaged monitor code
passes122 focused tests with the same two skips. No GPU was contacted, restarted,
rented or used, and no new native attempt or automation was created.

### Cause and repair

The [preserved failure](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md) records an exact
worker generation with empty argv and sampled state R,0.350seconds after its
receipt was written. The old monitor only reconciled Z-state teardown. New tests
first reproduced that rejection; the repair no longer treats either R/Z state or
a receipt as proof of successful exit.

The monitor opens a Linux pidfd while the strictly identified worker is blocked
on the admission socket, rechecks identity and keeps that descriptor until
terminal cleanup. Empty argv, disappearing procfs fields or a disappearing GPU
context enter a bounded two-second reconciliation. Every still-observable
identity field must match; the bound pidfd must confirm termination, followed
by a fresh NVIDIA process query confirming absence. Changed generations,
namespaces, commands, parents, competing processes, inaccessible metadata and
persistent uncertainty remain failures. No automatic retry was added.

GNU timeout remains the responsible parent and independent hard deadline guard.
The controller reaps it and records its status in a per-case exit receipt.
Exit0 plus a matching complete result receipt, correct source/case/mode/worker
identity and absence of a failure record are required before acceptance.
The study wrapper now uses the same receipt check and its packager rejects the
superseded v9 monitor.

This division follows [Linux pidfd documentation](https://man7.org/linux/man-pages/man2/pidfd_open.2.html):
polling observes termination, while waiting for a nonchild's exit status is not
provided by that handle. The existing parent structure was checked against local
GNU `gtimeout --help`, including timeout124, internal-failure125 and propagated
child exit status. No additional supervisor or scientific worker was introduced.

### Verification

| Evidence | Result and boundary |
|---|---|
| Original focused baseline |84passed before edits |
| Regression red/green |R/empty race reproduced; missing termination, wrong receipt and fresh-query race rejected after repair |
| Full affected suite |281passed,2Linux-only skips,37.84s; one pre-existing generated scheduler warning |
| Packaged monitor suite |122passed,2Linux-only skips,3.66s; imports asserted to come from sealed bundle |
| Sealed generated check |Six fresh tiny workers, four exact A/A and A/B comparisons, six verified state readbacks and successful exit receipts |
| Sealed generated study |12tiny endpoints and3continuations; expected negative hurdle outcome retained, not real recognition evidence |
| Byte/JSON audit |Every payload of scientificv1/v2, oldv9, newv10 and studyv2 verifies; full33-member runner archive readback matches |

Counts overlap and are not summed. Tests use generated fixtures, synthetic
procfs/NVIDIA responses and real local pipes, sockets, subprocesses and GNU
gtimeout. No real image, pretrained model, retained tensor or checkpoint was
executed on Mac. A first packaged-test command had an invalid Python path
separator; it was corrected, and the final sealed test explicitly asserts its
module paths. This was a test invocation issue, not a further source change.

The Docker CLI is installed but its local daemon is not running. Therefore real
Linux pidfd/procfs integration and actual CUDA teardown are **not yet verified**.
The two skipped tests are metadata-only tests for a direct child and the actual
GNU-timeout/grandchild topology; both must pass on an authorized Linux host
before native admission. Mac fixture success is not native clearance.

### Frozen science and deliverables

The98-file scientificv1 and100-file preparationv2 packages are byte-identical.
The full176-case manifest remains
`5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`.
No loss, model, optimizer, RNG, image preparation, batch, epoch, seed, split,
metric, device or precision setting changed. Existing raw custody archives and
failed attempts remain immutable; historic CUDA comparisons are not new results.

- [Runner v10 source verification](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v10-lifecycle/source-verification.json):32payloads/904,625B;
  inventory`682b01247975b96ca6d4063e388a13591bd2a58ed0f05712fb5fe68be8f38f2e`.
- [Study v2 inventory](../../outputs/phase_ii/teaching_gpu_check_20261017/package-study-v2-lifecycle/bundle/INVENTORY.json):48payloads/958,897B;
  inventory`6187e72d03e9801e57313e58e036928db7c90d02467f6d3a37d7afe0ec83bbb7`.
- [Combined verification](../../outputs/phase_ii/teaching_gpu_check_20261017/lifecycle-v10-verification.json),
  [full tests](../../outputs/phase_ii/teaching_gpu_check_20261017/lifecycle-v10-final-tests.xml),
  [sealed tests](../../outputs/phase_ii/teaching_gpu_check_20261017/lifecycle-v10-sealed-tests.xml),
  [implementation plan](../superpowers/plans/2026-10-18-teaching-monitor-lifecycle.md).

Changed implementation files in the existing isolated worktree:
`tools/teaching_gpu_check/{lifecycle.py,telemetry.py,context_binding.py,run.py,README.md}`;
`tools/teaching_study/{worker.py,seal.py}`. Tests add lifecycle, exit-reconciliation
and exit-status coverage and update monitor/context/path/packager fixtures.
The study worker change is receipt metadata only. Source stays in the managed
worktree and new local sealed packages; nothing was committed, pushed or merged.

### Self-review, limitations and next handoff

Main performed the combined review: strict admission, fd cleanup, parent status,
bounded uncertainty, foreign GPU detection, late monitor failures, receipt
identity, study packaging and frozen-source bytes. Review found and closed a
fresh-query race during exit wait, with a failing regression before repair.
This is Main self-review, not independent-person approval. Debugging/test-first
workflows guided the regression and verification sequence.

Affected rubric: implementation depth, reproducibility and honest evaluation;
no scientific benefit, originality, grade or institutional approval claim.
Human review remains required for submission. Whole-study speedup and duration
remain unknown because the previous native timing/trace/forecast gate failed.

Next handoff: ready for a separately authorized bounded Linux/GPU validation,
not automatic full-study execution. No restart or rental is authorized now.
Previously stopped56424804 remains the last independently verified provider
state; no fresh provider observation was made. Old native authority/heartbeat
must not be reused. Historical closeout inventories describe their then-current
record snapshots; new dated record entries do not rewrite those archived hashes.

---

## PHASE_II_TEACHING_GPU_CHECK_READINESS.md — Teaching GPU check runner — local source readiness

> Original path: `docs/research/PHASE_II_TEACHING_GPU_CHECK_READINESS.md`

## Teaching GPU check runner — local source readiness

17 October 2026 · Main only · A/B/C hold.

### Current: lifecycle repair locally ready — 18 October

The new explicit local-only request is complete:281affected tests pass/2Linux
skips, sealed122pass/2skips, byte-identical scientificv1/v2 and176-case manifest.
Admission-bound pidfd, bounded teardown reconciliation, fresh GPU absence,
parent exit-status and expected-receipt checks replace zombie-only acceptance.
Newrunner v10 and studyv2 are sealed; oldv9 and failedcustody unchanged. No native
Linux/CUDA clearance, fullstudyforecast, GPU contact/restart/rental or automation.
[Current readiness and evidence](PHASE_II_TEACHING_MONITOR_LIFECYCLE_READINESS.md).

### Historical: corrected native check failed; GPU stopped — 18 October02:48Shanghai

20exact comparisons and227CUDAtraining audits pass, but44of176controlleraccepted
cases (45written receipts) leave timing/trace/stableforecast incomplete. The new
lifecycle snapshot shows samegeneration emptycmdline/stateR; the narrow Z-only
repair does not cover it. No fix/retry/fullstudy. Localstudybundle shares the
failed monitor and is NOT native-cleared.537new payloads fullyverified onMac,
oneStop56424804/API200 and independentExited/Stopped complete. Source/science
and originalpartialpilot remain unchanged. Read the
[corrected-check findings](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md) before any
future proposal; no old authority or heartbeat permits another launch.

### Historical: approved corrected check active — 18 October02:36Shanghai

Human explicitly approves sameGPU corrected validation, conditional unchanged
full study, then verified preservation/Stop while sleeping. Sole corrected1
release02:24:57Shanghai, instance56424804;35receipts/20exact comparisons and124
training CUDA audits now pass. Timing/trace/completeforecast remain pending;
no whole-study speedup/time or fullstudy release is claimed.

Corrected source v9 passes180local checks and sealed generatedA/A/A/B acceptance.
Separate study source passes242local tests plus a sealed generated12endpoint /
3continuation run. It imports frozenv2, verifies retainedteacher identity and
1,020train targets, keeps originalteacherseconds in standalone costs, performs
no teacher extraction, and preserves nativeCUDA/RNG/checkpoint/metric semantics.
Frozen factory AST matches after normalizing its import path. Large evidence
readbacks occur after the short context challenge, before scientific execution;
a cooperative cutoff reserves60seconds inside thehardbound for failure state.

Study bundle: `outputs/phase_ii/teaching_gpu_check_20261017/package-study-v1/bundle`;
44payloads935,731B, inventoryb4086376f1e093b90411edb4a4462badd6fe21aeea5f47e73e84653fbffe102c.
Archive45members261,952B, SHA4c06b8c106b278855092404a4b4e4c6eefa8b075a30e2ada7c0442d4b0497124.
Fileschanged: isolatedtools/teaching_study, correctedauthoritycontract/test and
Mainoperationalrecords. Rubric: implementationdepth, controlledevaluation,
reproducibility. Maincombinedself-review only; no independent-person approval.
Limitations: generated tests are notCUDA evidence; sampled equality is notall-step
proof; timingforecast and fullstudy acceptance remain unfulfilled. Next handoff:
Main completecheck/custody, tested once-only nativeoperator and forecast-derived
authority; no studyoperatorupload/root/release exists yet. No merge/PR/cleanup.

### Latest: native equality passed; timing failed; local repair — 17 October18:14UTC

Same instance56424804 remains running under the human's keep-GPU instruction.
No replacement, restart or Stop. The twelve-run study is not cleared or started.
Main only; A/B/C hold. Earlier spending/Stop limits were explicitly superseded.

#### Native evidence and limits

All30equivalence cases across the immutable prior25case prefix and new5cases
completed:10groups and20baseline-repeat/baseline-revision comparisons are exact.
Coverage includes preparation, full1,020validation, seed17/29/43warmup, all four
policy feedback fixtures and additional seed29feedback. Completed training audits
show cuda:0,148gradient tensors,296optimizer moment tensors, cpu_fallback=false.
This is direct device evidence, not an inference from the GPU name/utilization.

Controller accepted49cases:30equivalence plus19timing. A50th receipt was written
before teardown monitoring failed; preserved does not mean controller-accepted.
Full timing/trace coverage, cold-cache calibration, stable speedup and twelve-run
forecast are absent. Partial random no-fit feedback was6.547s versus3.559s, but
that pair is not a whole-study estimate. No recognition, interaction, cost-match
or novelty claim follows; Flowers remains development/history.

At18:05:06.218UTC the monitor rejected its known worker's identity after the
receipt at18:05:05.851. Workers were reaped; fresh owned absence verified. The
failed sample lacks mismatching process fields, so exact cause is not proven.
A generated metadata-only Linux child confirmed stateZ/empty command line with
retained namespace; replaying that state locally reproduces the same error.
This supports a teardown race, not a measured CPU fallback or hardware failure.

#### Local repair, verification and custody

v8 accepts only an already bound, same-generation zombie with unchanged parent,
session and namespace, then requires fresh GPU absence within a2s metadata-only
wait. Live empty commands, reused IDs, changed parents/namespaces and unknown GPU
processes still fail closed. Errors retain observed identity details. Explicit
worker paths must agree between dispatcher and monitor; default path unchanged.

203local tests passed20.33s (166runner plus37generated future-study helper tests),
with one pre-existing generated scheduler warning.84tests imported sealed v8
monitor/path code directly and passed2.78s. Six sealed generated workers passed
four exact comparisons and six state readbacks. No real assets ran onMac.
98v1/100v2scientific and27v8runner payloads were freshly byte-verified; scientific
source pins/settings and176case manifest unchanged. v8inventorySHA:
`d8ac73b69f44becf3f97cb21c3e366d315957ec92a183f288518d1bc661bdb5f`.
Archive244,683B SHA:
`249e8089d62780b07ea88466b8778b191a0b93583cee40997eea795847fc83dc`.

Repair is local only, not deployed/native-revalidated. Failedv7 remains immutable.
Timeout-only prefix admission rejects this monitoring failure/timing prefix;
never bypass it. Another native attempt needs failure-aware scope/provenance
rules. The separate future-study prototype is incomplete/unsealed and refuses
release; it is not part of v8.

Prior314payload custody remains verified. New315payloads/601,588,514B are fully
verified onMac: every count/size/SHA matches;209JSONfiles and1,386JSONLrows parse
with zero errors. Archive526,983,232B. Mac processing was bytes/JSON only.

Evidence: [custody](../../outputs/preservation/teaching_gpu_check_56424804_20261017_continue1/mac-custody-verification.json),
[tests](../../outputs/phase_ii/teaching_gpu_check_20261017/session-1724/exit-race-tests.xml),
[source](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v8-exit-race/source-verification.json),
[generated acceptance](../../outputs/phase_ii/teaching_gpu_check_20261017/generated-v8-exit-race-acceptance/summary.json).
Rubric: implementation, controlled evaluation, reproducibility. Changed files:
operational run/telemetry, tests/README in existing isolated worktree; project
checkpoint/current/next/assignment/contribution/weekly/registry and this record.
Assumptions/limits: trusted exclusive GPU/driver, sampled equality not an all-step
theorem, actual failed identity snapshot missing. Main combined self-review only;
no independent-person approval. Next handoff: failure-aware native decision,
then complete validation before conditional study—not an automatic retry.

### Historical: NVIDIA CUDA Docker runner locally ready — 17 October16:43UTC

18 October00:43Shanghai. Initiator redirected the scarce/expensive VM route to
NVIDIA CUDA Docker and explicitly requested a local fix without more questions.
The local source milestone is complete. **Ready for a separately authorized short
GPU validation check—not the twelve-run study.** Nothing was rented, restarted,
contacted, uploaded or executed on a GPU. No provider state was freshly queried;
15:07:57UTCStopped remains historical evidence. No automation was created.

#### Repair and safety boundary

New explicit `container_cuda_context` mode uses ordinary container `/proc`; it
does not need host-proc mounts or a full VM. Fresh authority binds the exact
container/provider ID, boot, PID1 birth, namespace, exclusive GPU and the specific
binding method. Existing host-mapped/VM modes remain intact. Original provider
start/deadline and human-restart rules do not reset or broaden.

An inherited private socket first identifies the exact timeout-owned local
worker. Starting from an idle GPU, that worker retains its CUDA primary context
and performs a finite unpredictable allocate/allocate/free/free challenge.
Five stable process-memory observations must match exactly on the approved GPU.
The challenge buffers are freed before the scientific fixture, while the primary
context remains held until worker process exit. Extra/replaced GPU processes,
unavailable counters, wrong deltas, stale local births, missing messages or
context loss stop the check. Only the owned local child session can be signalled;
NVIDIA's reported host PID is never used for process control.

This is **controlled-lifecycle correlation, not OS namespace mapping or
adversarial-host attestation**. It assumes trusted exclusive-GPU allocation and
truthful driver telemetry; it is not a guess based on process name, sole PID or
one memory value. Sampled monitoring cannot exclude all activity between samples.
The historical2085885↔853 pairing is still not retrospectively proven. This new
method must be explicitly selected in fresh authority; no silent fallback exists.

The API choices follow [Vast's Docker allocation documentation](https://docs.vast.ai/guides/instances/docker-environment),
[NVIDIA primary-context semantics](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__PRIMARY__CTX.html),
[CUDA allocation/free interfaces](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__MEM.html)
and [NVML compute-process counters](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html).
Documentation supports those interfaces, not measured compatibility on a specific
offer. Local tests cannot exercise the real Linux driver or its reporting latency.
If exact memory deltas are unavailable, the native check fails without tolerance
widening or automatic retry. GNU timeout still independently bounds each worker;
its [source](https://raw.githubusercontent.com/coreutils/coreutils/master/src/timeout.c)
uses fork/exec, while actual descriptor delivery is additionally required by the
native handshake rather than assumed from the template name.

#### Verification and preserved handoff

- **281 affected tests passed in48.26s**, with the existing generated
  optimizer/scheduler warning; zero failures/errors/skips.
- **124 final sealed Docker/environment/monitor/report checks passed in0.88s.**
  Generated procfs, real Unix sockets/harmless local children and fake driver
  boundaries cover nonce/sequence errors, unexpected GPU processes, identity
  reuse, exact deltas, timeout/cleanup, descriptor inheritance and Mac refusal.
- **Six final sealed generated workers passed four exact A/A/A/B comparisons
  and six full-state readbacks**, for ordinary and feedback work. Only generated
  PNGs/tiny CPU learners ran on Mac; no real images/models/retained tensors/CUDA.
- All98v1/100v2/20v3/22v4/24interim-v5/24final-v5 payload counts, sizes and SHA256s
  verified. All22 editable source/test/README payloads match the final seal.
  Scientific source pins and all176case-manifest bytes are unchanged.

Final package:
`outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v5-docker-final/teaching_gpu_check`.
24payloads/856,538B; inventorySHA
`962c8a71479591834359e412c13bde2bf198042a98bfb8b3ae21b91651734254`.
Archive237,604B/25members, all member count/size/SHA readbacks pass; archiveSHA
`a7e5b2122cdbe91780ea600f9286777551cee2c728c6b488ea0e7cf855f85ea9`.
ManifestSHA remains
`5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`.
The earlier v5 seal is retained as superseded evidence, not the deployment target.
Final review found and regression-fixed a socket-cleanup gap and a case where
missing metadata could be confused with a live worker's exit.

[Source verification](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v5-docker-final/source-verification.json) ·
[Local acceptance](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v5-docker-final/local-acceptance.json) ·
[Full tests](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v5-docker-final/affected-tests.xml) ·
[Sealed tests](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v5-docker-final/sealed-docker-monitor-tests.xml) ·
[Generated outcome](../../outputs/phase_ii/teaching_gpu_check_20261017/generated-v5-docker-final-acceptance/summary.json).

#### Remaining native gates and self-review

The target remains one CUDA GPU with the same Python3.11/torch2.11.0+cu126/
torchvision0.26.0+cu126/numpy1.26.4/Pillow12.2.0 runtime. The NVIDIA CUDA template
name does not guarantee these packages, capacity or setup feasibility. No local
dependency changes or installation are included. Actual offer/runtime checks,
fresh bounded cost/deadline/custody authority and then native admission precede
any release; this readiness notification requests no action and spends nothing.

Scientific batch sizes, epochs, seeds, image transformations, loss/optimizer,
teacher observations and comparison tolerances stay unchanged. The native check
still rejects CPU model/input/gradient/optimizer placement. It must establish
native exactness, speedup and full-path coverage before a twelve-run time estimate
is accepted. None of those native results is claimed from local tests.

Handshake overhead is separately reported and counted in the physical check
window. Driver startup is conservatively added back to forecast initialization;
full-path speedup uses scientific samples, not the handshake. There is no free
setup/cache warming, longer deadline, teacher re-extraction or full-study launch.

Main combined self-review checked gate ordering, identity/nonce/context lifetime,
failure cleanup, original clocks, timing accounting, unchanged source pins and
custody. No independent-person approval is claimed; A/B/C remain on hold.
Rubric impact: implementation depth, experimental control, reproducibility and
critical evaluation—not new recognition/policy results or novelty. Changed
editable files: runner context_binding/environment/telemetry/run/worker/report/
seal, README and corresponding context/environment/telemetry/runner/report tests;
new source/generated receipts and compact checkpoint/readiness/plan/status/next/
decision/assignment/contribution/weekly/registry records. Prior packages/results
and unrelated worktree contents are preserved. Next handoff: bounded GPU-check
readiness notification; do not rent/restart automatically.

### Latest: full Linux VM runner locally ready — 17 October 16:03 UTC

18 October 00:03 Shanghai. Initiator approved local adaptation/testing only,
unchanged scientific settings and no rental. This source milestone is complete.
No GPU was rented, restarted, contacted or run; last provider observation remains
the historical 15:07:57 UTC Stopped confirmation, not a new live status check.

#### What changed

The new explicit `linux_vm` mode targets direct execution in a full Linux KVM
guest with systemd, not Docker inside that guest. Controller and workers require
bounded VM/container/chroot/private-user detection plus exact boot, PID1 birth,
PID namespace and authority binding. Monitoring uses guest `/proc` and retains
exact timeout-parent, worker birth, argv/request and GPU-PID proof. Unknown,
reused or competing GPU processes still fail closed. VM identity is operational
metadata, not cryptographic provider attestation. Removing `CONTAINER_ID` cannot
turn container mode into VM mode; if present in VM mode it must match the approved
provider instance. Guest boot never resets the provider-start deadline clock.

A second VM compatibility defect was corrected: the prior memory reader assumed
`memory.max` existed at the cgroup root. The replacement accepts the real unified
root without memory limit files, but checks all visible finite ancestor limits
and MemAvailable. Missing child counters, unsafe paths, hidden roots or ambiguous
mounts fail closed. Cache cap10GiB/reserve4GiB and all scientific settings remain
unchanged. No privileged mounts, namespace changes or automatic setup are added.

The design follows [Vast's full VM environment](https://docs.vast.ai/guides/instances/virtual-machines),
the separate checks in the [systemd virtualization manual](https://raw.githubusercontent.com/systemd/systemd/main/man/systemd-detect-virt.xml),
and the kernel's [non-root memory interface](https://docs.kernel.org/admin-guide/cgroup-v2.html).
These document interfaces, not proof of any particular rentable host's behavior.

#### Verification and immutable handoff

- **231 affected tests passed in48.29s**, one existing generated optimizer/scheduler
  warning. New VM tests first failed before implementation; an additional
  missing-container-variable regression failed before the strict-mode fix.
- **70 sealed VM/monitor tests passed in0.29s**, including malformed/missing
  environment evidence, nested containers, stale identity, unknown GPU processes,
  direct guest mapping, memory hierarchy and legacy exit/reap checks.
- **Six fresh sealed generated workers passed four exact A/A/A/B comparisons**
  and six full-state readbacks. Generated PNGs/tiny CPU learners only; no real
  images, retained tensors, pretrained models or CUDA execution on Mac.
- All98v1/100v2/20v3/22v4payload count/size/SHA checks passed. Frozen science source
  pins and all176case manifest bytes are identical. Prior packages/results stay
  untouched. No native speedup, CUDA parity or complete12run estimate is claimed.

New package: `outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v4-vm/teaching_gpu_check`.
22payloads/819,314B; inventorySHA
`d08b7dbeaa452013eb4f062b2f0d847bed355851b01e76bdcf2028b82463a8c1`.
Archive227,738B SHA
`90892df997e4ddc62ddd8cf86c721e51f5c02e283b44ea4e00ee449d610957b3`;
every archived member count/size/SHA verified. Case manifest remains
`5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`.
[Source verification](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v4-vm/source-verification.json),
[local acceptance](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v4-vm/local-acceptance.json),
[sealed test results](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v4-vm/sealed-environment-monitor-tests.xml),
[generated outcome](../../outputs/phase_ii/teaching_gpu_check_20261017/generated-v4-vm-acceptance/summary.json).

#### Assumptions, review and next handoff

Ready at the **local source** gate for a future bounded VM check, not permission
to rent or release a study. Supported target is KVM/systemd, cgroup-v2, direct guest
procfs, one CUDA GPU and the already pinned Python3.11/PyTorch runtime. The default
VM image is not assumed to provide those packages. Before a rental, verify a
suitable image/runtime/setup path and obtain fresh budget, absolute deadlines and
custody/Stop authority; VM provisioning time counts inside the original bounds.
Then actual native admission, A/A/A/B, CUDA device audits, full-path timings and
coverage-dependent forecasting must pass. Failure remains partial/no retry.

Main combined self-review checked gate ordering, process identity, unchanged
clocks/science, memory failure behavior, native Mac refusal and preserved outputs.
No independent-person review is fabricated; A/B/C remain on hold. Rubric impact:
implementation depth, methodological control and reproducibility, not recognition
improvement, novel tasks or positive policy evidence. Changed editable files:
`tools/teaching_gpu_check/{environment,native,run,worker,telemetry,seal}.py`, README,
`tests/teaching_gpu_check/{test_environment,test_telemetry,test_runner}.py`; new
sealed/generated evidence plus plan/readiness/current/next/decision/assignment/
contribution/weekly/registry/checkpoint records. Existing unrelated changes remain.

### Provider compatibility finding at 15:46 UTC

**Do not rent or restart yet.** The local repair is intact, but the old Vast
Docker instance is not cleared for it. The latest “go” continues local
compatibility investigation, not spending or remote execution authority.

Vast documents environment, hostname and port options for standard Docker
instances; it does not promise a host procfs view or document `--pid=host` there.
Its current public CLI parser does not recognize `--pid=host`. The parser accepts
some volume syntax, but that is not proof the service permits host `/proc` mounts.
Do not try privileged mounts, namespace escape, driver replacement or guessed
options. No retained admission record establishes such a mount on56353164.
[Docker environment](https://docs.vast.ai/guides/instances/docker-environment) ·
[Official CLI option parser](https://github.com/vast-ai/vast-cli/blob/master/vastai/utils.py#L131-L167).

Linux's NSpid hierarchy is relative to the procfs mount; a local-only hierarchy
does not reveal an inaccessible outer PID. The public NVML process-name API is
a lookup, not an authenticated host/container mapping. Public NVIDIA kernel
source includes internal namespace handling, but its existence does not establish
a supported mapping interface in the pinned installed driver/NVML combination.
Neither a matching process name, sole GPU process, memory amount nor CUDA
self-report substitutes for verified ownership. The historical2085885↔853 mapping
remains uncaptured, not retrospectively proven.
[Linux status semantics](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) ·
[NVML process lookup](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlSystemQueries.html) ·
[NVIDIA Linux process handling](https://github.com/NVIDIA/open-gpu-kernel-modules/blob/main/kernel-open/nvidia/os-interface.c).

The practical alternatives are:

1. **Recommended design direction: a full Linux GPU VM, running the check directly
   in the guest, not a nested container.** Vast documents this supported environment
   and process-tracing support. A common guest process namespace is the intended
   way to avoid this mapping boundary; it still needs live admission, not a claim
   of proven compatibility. VM creation is slower, disk overhead is higher and
   available hosts are fewer. This is an environment change, not evidence that a
   faster GPU is required. No VM has been selected or purchased.
2. **Keep Docker only with provider-confirmed, approved host-process visibility.**
   This may preserve the existing runtime/assets, but support confirmation and
   exact mount availability are unresolved. No support message was sent.
3. Ignoring unresolved GPU PIDs would remove the current unknown-process safeguard;
   it is rejected, not implemented as a fallback.

[Vast VM capabilities and trade-offs](https://docs.vast.ai/guides/instances/virtual-machines).

Before the recommended VM route could be rental-ready, local work must explicitly
bind the environment type and proc view, avoid treating `CONTAINER_ID` as proof of
an isolated PID namespace, preserve exact birth/parent/session checks, and test
VM/container refusal paths, resource counters and fresh-session authority. Runtime
and source/input delivery must also fit the unchanged finite check and custody
bounds. This is a proposed compatibility direction, not an implemented VM mode or
permission to rebuild an environment, change drivers, broaden data access or spend.

Fresh verification this turn: **32 sealed monitor regressions passed in0.19s**.
Every inventoried payload in scientific v1(98), preparation v2(100) and the final
monitor runner(20) passes byte/size/SHA readback. Their inventory pins and the
176-case manifest SHA remain unchanged. No new source edit or full-suite repeat;
the earlier193-test result remains dated evidence, not a new run. No real images,
models or retained tensors were executed. No GPU/SSH/authenticated-provider,
restart/rental/upload/install/Stop or automation action occurred. Latest observed
providerStopped remains15:07:57UTC, not a fresh live-state assertion.

Affected rubric: implementation feasibility, reproducibility and critical
evaluation only. Assumption: a future approved environment can supply the same
pinned scientific runtime; native equivalence/speed and twelve-run time remain
unmeasured. Main self-review checked that documentation support is not confused
with exact-host proof, a parsed CLI flag is not server permission, and none of
these alternatives weakens scientific or custody gates. Files changed: this
readiness section and compact checkpoint/status/next/decision/plan/assignment/
contribution/weekly/registry records. No independent-person review is claimed;
A/B/C remain on hold. Next handoff: human choice of VM-compatible local preparation
or provider-confirmed Docker visibility; no rental-ready notification yet.

### Latest local repair — after the closed native attempt

**The monitoring fix is locally verified and sealed. No GPU was restarted or
contacted. Native deployment still requires verified host PID visibility.**
The human authorized this local fix/test only, with scientific settings fixed.

The old monitor unconditionally opened container `/proc/<NVIDIA PID>/cmdline`.
The repair uses an explicit trusted host proc view, cross-checking boot, namespace,
NSpid hierarchy, birth ticks and command against local procfs. Ownership is bound
to the exact spawned timeout supervisor, worker birth, parent/session and request
arguments—not a process name, numeric coincidence or a single GPU process.
Unknown, unreadable, reused or competing processes still fail closed. A known
exit race needs previous verified ownership and a fresh GPU query showing absence;
a visible reused host generation is rejected first. Sampling cannot exclude all
activity between samples, so whole-host continuous exclusivity is not claimed.

Raw GPU/process queries, mapping evidence and errors are retained. The controller
checks monitoring while waiting, stops/reaps only its own child session on error,
never signals a GPU-reported PID, and never retries. The monitor is joined and
checked, including a final idle sample, before publishing a successful summary.

**Deployment prerequisite:** a trusted readable host proc view must already exist,
be bound in fresh authority as `gpu_proc_root`, and be passed as `--gpu-proc-root`.
No mounts, privileges or container settings were changed. Container-local NSpid
alone cannot prove a host mapping. Availability on stopped56353164 is **unknown**;
it is not cleared for another native launch. Missing visibility rejects before
scientific asset verification or workers. Do not restart/rent on local test success.
Linux defines the hierarchy relative to the procfs mount in
[proc_pid_status](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html);
NVIDIA notes its [compute process list is dynamic](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html).
These explain the defensive design, not the uncaptured historical2085885↔853 mapping.

Verification:19 expected regression failures preceded the repair. Self-review
added a failing host-PID-reuse/exit test and corrected check ordering. Final
affected suite: **193 passed in48.13s**, one pre-existing generated scheduler
warning. Final sealed monitor: **32 passed in0.20s**. Sealed generated runner:
six fresh workers, four exact A/A/A/B ordinary/feedback comparisons, native=false.
Tests cover namespace mappings, PID coincidences/reuse, wrong boot/birth/namespace/
parent/request, competing work, permissions, query failures, exits, final failures,
and an actual harmless local child reaped on simulated monitor failure. Only
generated pixels/tiny CPU learners ran onMac; no real images, retained tensors,
pretrained model or CUDA execution. No native speedup/parity/forecast is measured.

Final source: [package-runner-v3-monitor-final](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v3-monitor-final/),
20payloads/799,397bytes, every size/hash and archive member verified;
archive222,247bytes SHA256`8e76faba040036abd69b7a817bc581005d2440ca11be06cb4f9f5a1b00ae77ae`;
inventorySHA`a5745349c095813a8914796b17bd6be09d94ca5280e7e1c84b441a9b3de04a2d`.
The earlier local `package-runner-v3-monitor` candidate is superseded and retained,
not deployed. Failed v2 source/evidence remain immutable. Fresh byte verification
passes both scientific packages (98/100files); all pins and176case manifestSHA
`5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`
are unchanged. Scientific settings, CUDA placement guards and resource limits stay fixed.

Affected rubric: implementation depth, reproducibility and critical evaluation,
not recognition/novelty. Files changed: separate harness telemetry/run/seal/README,
new generated monitoring tests, final package/verification outputs, compact plan,
checkpoint/status/next/decision/assignment/contribution/weekly/registry records.
Main combined self-review only; A/B/C hold, no substituted team or independent
approval. Debugging, test-first and verification workflows drove the regression
fix and evidence checks. Next handoff: human readiness review; resolve host-view
availability and fresh bounded authority before a native attempt. No SSH/provider,
restart/rental/upload/install/Stop repeat or recreated automation in this repair.

### Latest native outcome — 23:08 Shanghai, 17 October

**Native readiness is blocked by a monitoring failure. The instance is stopped
and the evidence is preserved.** The source-only milestone below remains history,
not a successful GPU validation claim.

The human restarted the same instance and then accepted Main's short-check-only
budget/shutdown packet. Main bound the separate harness to the actual new
container birth while retaining the original rental timestamp. This operational
revision passed22focused generated tests (one existing scheduler warning) and
was sealed as `package-runner-v2-restart`:19payloads/776,105bytes, inventorySHA
`6507acefc4aa36164db6756d96fd43aacb199786a71670eca29822a2c4452e4e`.
The scientific v1/v2 packages, manifest,176cases and all scientific settings
remained unchanged. Admission/equivalence staging deadlines accommodated the
human-restart/approval interval; the total40-minute restart bound and ten-minute
custody reserve were not extended. No native retry was authorized or performed.

The sole native release ran15:03:17–15:03:37UTC. The first baseline preparation
case completed in15.370716s, with2.104827s fixture setup and a verified full-state
checkpoint readback of18,138,919bytes. The model was placed onCUDA and peak
allocated memory was18,019,328bytes. **There were zero real or temporary training
updates, zero model-input/training device audits, and no paired comparisons.**
GPU allocation is not proof of sustained GPU utilization or training throughput.

The telemetry thread received GPU process ID2085885 from NVIDIA and immediately
tried `/proc/2085885/cmdline`, which did not exist. The actual case worker's
container PID was853. This exposes the monitor's assumption that NVIDIA process
IDs are directly readable in the container's `/proc`. Host/container PID namespace
mismatch is a plausible explanation; process-lifetime visibility is another
possibility. No live mapping was captured, so the exact mapping is not claimed.
This is a monitoring/integration failure, not evidence of a faulty4090, CPU
fallback, numerical mismatch or performance regression. Controller failure was
explicit, workers were reaped, and the fresh owned-process scan was empty.

Results: A/A repeatability **not measured**; A/B equivalence **not measured**;
speedup **not measured**; twelve-run/continuation estimates **incomplete**.
The unchanged old13.17h student projection is historical baseline evidence only,
not a measurement of the preparation revision. Do not release the full study.

Custody: [new session archive](../../outputs/preservation/teaching_gpu_check_56353164_20261017_1450/)
contains20unique payloads/38,184,453bytes, with33,480,856-byte compressed archive
SHA256`e911b80185080ab23390c0de0a9c57dda5be09e9c199857d064de31ee4992d9b`.
All destination counts/sizes/SHA and15JSON readbacks passed. Duplicate source
mounts/upload archives were excluded; the separately sealed source packages are
retained locally. No real image/model/tensor work ran onMac. An initial local
verifier invocation preceded receipt download and failed before extraction;
after the sole transfer completed, actual verification passed. This was not a
native retry or missing-payload acceptance.

After exact inventory/destination/verification notification, Main issued oneStop
at15:06:27UTC; the API returnedHTTP200/success. Independent refreshed Safari
confirmed exact56353164 CurrentStatusExited/IntendedStatusStopped by15:07:57UTC,
before the earlier15:30:43UTC limit. No Delete/restart or recreated monitor.
Prior pilot source/results/custody remain unchanged.

Self-review: failure and incomplete gates are explicit; no independent-person
approval or scientific improvement is claimed. The test-first and verification
workflows validated the session binding and custody, but local fixtures did not
catch this native monitoring integration defect. Affected rubric: implementation
depth, reproducibility and critical evaluation, not recognition/novelty. Files
changed: separate harness safety binding/tests/readme/new source package, session
authority/control/verifier, terminal receipts and compact project records.
Next handoff: local evidence-led monitoring diagnosis and generated regression
coverage, preserving strict unknown-process rejection; any new native attempt
requires separate scope/resource approval. A/B/C remain on hold.

### Outcome

The separate finite check runner is built, locally tested and sealed. **Source
preparation is ready; no native GPU check or resource action is authorized or
claimed.** Scientific v1/v2 packages, all scientific settings, original pilot
results/custody and the closed instance/heartbeat remain unchanged.

Human authority: “prepare and test the runner locally first,” unchanged science,
no rental/restart. Generated PNGs, synthetic targets and tiny CPU learners are the
only image/model/tensor execution inputs on the Mac. Reading original population,
source and preservation-inventory JSON for case identities is metadata work, not
retained-model/feature execution. No SSH/provider/upload/install action occurred.

### Built artifacts

- Editable source: `/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification/tools/teaching_gpu_check/`.
- Generated tests: same worktree, `tests/teaching_gpu_check/`.
- [Sealed runner and usage](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v1/teaching_gpu_check/README.md).
- [Fixed case manifest](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v1/teaching_gpu_check/cases.json).
- [Source/archive verification](../../outputs/phase_ii/teaching_gpu_check_20261017/package-runner-v1/source-verification.json).
- [Sealed-runner generated self-test](../../outputs/phase_ii/teaching_gpu_check_20261017/generated-readiness/summary.json).

Source package: **19 payload files / 773,369 bytes**, archive **214,672 bytes**.
Every payload size/hash and archive member readback verified. Inventory SHA256
`2168b0b11a21d3a1beda5b7fc0b5605f3d3d8cdf546c8cdfa0621d015502ab8c`;
manifest SHA256 `5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`;
archive SHA256 `8ff7388c6443c259dcb33e40d7516117b9be84d040768ccd96c9447c91808756`.
The manifest includes source pins, retained-file/checkpoint hashes, selected
class-covering preparation IDs, fixed case/seed/schedule/version order and
deterministic frozen-source recipes for batches/flips/menus/history cutoffs.

### Verification

Fresh proportional suite: **160 passed, one warning, 48.50 seconds** using the
existing Python environment; no dependency installation. Command from the
isolated worktree:

```sh
/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -m pytest tests/teaching_gpu_check tests/teaching_pilot tests/teaching_profile tests/teaching_policy_v2 tests/teaching_policy -q
```

The additional 21 checks cover finite counts/deadlines, stale or excessive
authority, source integrity, container memory, exact comparison/nonfinite values,
incomplete forecasts, LRU cold starts, reporting arithmetic, CUDA rejection,
native CLI refusal on Mac before asset reads, frozen thread/CUDA environment,
past-only controller-fit/sampler restoration, and actual isolated generated
ordinary/feedback replay. One existing deep-copied optimizer/scheduler warning
appears in the generated history-reconstruction test; tests and state/fit
comparisons pass. This is not evidence of a native scheduler result.

The **sealed** CLI then separately passed its generated smoke acceptance: six
fresh interpreters, four exact A/A and A/B comparisons, six verified full-state
checkpoint readbacks, ordinary committed updates and complete 27-temporary-step
first-stage feedback cases. Scientific operation counts, consumed-input hashes,
logits/losses, gradient/state/RNG digests, choices and final full states agree.
Generated acceptance output is 725 files / 14,021,701 bytes, including clean
source mounts and generated pictures; no public input/environment acquisition.

An initial integrity failure identified one pre-existing untracked baseline
Python cache file. Every inventoried baseline payload was unchanged. The runner
now verifies packages, permits only adjacent compiler bytecode as non-imported
extra material, and imports clean exact-inventory copies. Historical packages
were neither edited nor cleaned. An initial combined-suite collection collision
was resolved by giving the new tests their own module namespace. No native retry
occurred. Test-first, systematic-debugging and verification workflows kept these
local failures distinct from scientific or GPU evidence.

### Native behavior prepared, not yet exercised

- Independent version interpreters and actual imported source hashes; baseline
  self-repeat before revision comparison. No teacher extraction/full-study entry.
- Fixed default native configuration; R/A/I/C, 17/29/43, batch 12, 60 epochs,
  cadence, probes, losses, optimizer, deterministic flags, two-thread settings
  and the 200-total-epoch continuation cap are not changed.
- CUDA checks cover model/buffers, consumed model inputs, gradients and moments
  after ordinary and feedback commits. CPU image preparation is expected;
  legitimate CPU scalar AdamW counters are exempt. GPU activity needs actual
  utilization/clock/power/process samples and CPU/CUDA traces, not allocation alone.
- Full learner/RNG reset and retained past-only controller/shadow/sampler history.
  Endpoints with earlier schedule histories are engineering fixtures, not original
  intermediate-epoch reconstructions. No missing training is silently replayed.
- 176 finite worker cases across equivalence, paired timing, boundaries, cache and
  trace coverage. Main timing matrix is 960 committed updates / 48 feedbacks.
  Wall time is synchronized; comparison instrumentation is excluded from timing.
- Host/cgroup memory checks, explicit warm calibration, complete working-set
  fill/readback and cold-per-trajectory LRU costs. Unsafe or changing capacity
  cannot support a full-queue warm-cache claim.
- Coverage-aware twelve-endpoint forecast includes all 61,200 real / 50,652
  temporary updates, 156 validations and 732 checkpoint write/readbacks. Teacher,
  setup/custody and optional cost matching stay separate. The continuation output
  is a cap-based allowance, not invented matched-budget results; required actual
  continuation updates remain unknown until endpoint standalone budgets exist.
- Partial deadline/failure remains partial. Independent GNU timeouts bound workers;
  interruption reaps the owned worker session. No automatic retry, extension,
  full-study dispatch or recreated monitor. Runner does not issue provider Stop.

### Self-review, limits and handoff

Main combined self-review covers plan alignment, authority, reset/history leakage,
version isolation, no CPU fallback, work/timing arithmetic, cache fairness,
failure/partial reporting and custody separation. No independent-person review or
approval is claimed. The completion workflow keeps the externally managed dirty
detached worktree at `0830578254b4fa9360e99d72d36a376d7755313d` intact; no commit,
merge, push or cleanup. `git diff --check` passed for tracked changes; new source
and tests were exercised and byte-inventoried separately.

Limits: CPU-generated checks cannot establish NVIDIA equivalence or acceleration.
Exact hashes provide byte-identity evidence, but a hash-only input/gradient
mismatch does not itself give numerical discrepancy; actual retained tensor
differences do. The proposed 40-minute resource window may yield incomplete native
coverage. Two timing orders are planning evidence, not a confidence interval;
seed/history variation and historical-baseline calibration remain explicit gates.
No local timing is used to forecast native speed or a twelve-run completion time.

Affected rubric: implementation effort/depth, reproducibility, controlled
evaluation and resource-aware critical discussion. No new scientific result,
recognition gain, interaction qualification or novelty claim. Files changed:
separate runner/tests/source package, this readiness note and compact plan,
checkpoint/status/next/assignment/contribution/weekly/registry/decision records.

Next handoff: human review of source readiness. Before any paid/native action,
obtain fresh exact-host/action, total-cost and absolute-deadline authority, bind
the sealed runner/manifest, confirm runtime/assets and designate custody/Stop.
Reserve closeout within the same clock; preserve unique outputs off-instance,
verify every count/size/hash, notify the human, Stop once and independently verify
Stopped. Passing this future check still does not authorize all twelve runs.

---

## PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md — CUDA validation completed; runtime forecast remains unstable

> Original path: `docs/research/PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md`

## CUDA validation completed; runtime forecast remains unstable

19 October18:39UTC: the reviewed operational recovery now runs on the same host.
All four completed seed17 learner/optimizer/fullstate/RNG endpoints were restored
and challenged on CUDA without replay; fresh random29 reached38/5100updates,
0newteacherforwards. Total fixed endpoints complete remains4/12. Engineering and
state-preservation gates passed; final measurement/selection/recognition/cost and
continuation audits remain open. This is no new novelty/new-task or Flowers
recognition-benefit claim; old failed random29CostBook stays unknown, not inferred.
Evidence:telemetry-gap-review/release4/{actual-startup,first-progress}.json.

19 October18:29UTC: reviewed monitor-stage and exact-worker cancellation repairs
passed their affected Linux engineering gates once; all generated workers reaped,
new small evidence copy byte/strictJSON verified. See telemetry-gap-review/release4/
linux-results/copy-proof.json. Study still4/12fixed/no newtraining; retained4/fresh8
await fresh actual admission and four native CUDA/fullstate/RNG challenges. This
adds no selection/recognition/novelty/new-task proof, does not close the unknown
failed random29CostBook, and changes neither the102classrows nor scientific gates.

19 October17:58UTC: controlled LinuxCPU-only cancellation experiments are new
ENGINEERING evidence only: wrapper-signalled modes ended-9at5s; exact worker-only
SIGINT allowed clean7s drain/parent0/allownedabsent. Their two unique small
source/log/summary copies are size/SHA/strictJSONverifiedonce; see telemetry-gap-
review/{timeout-signal-main-result,worker-signal-main-result}.md. Parallel isolated
recovery4/cancellation4/monitor4 remain undeployed and do not change science.
4/12fixed endpoints complete; failed random29partial4972 is not an audited exact
resume or closed failed CostBook. All102historicalclassrows, final scientific
hurdles and price-free cost distinctions remain unchanged; no selection/recognition/
novelty/new-task benefit, historicalsender or GPUfault is established. Flowers is
still development only. Next: proportional composed verification/independent
review and actual fresh admission, retaining all4completed without replay.


19 October17:23UTC: outputfix2 terminal failure custody is verifiedoff-instance
(2666payloads/1.17GBraw/399MBarchive), not scientificacceptance.4/12fixed endpoints
complete, random29partial4972/5100. Generated timingexperiments/15Mainchecks and
internalreview show different stage delays can yield the same16.35s recoveryrow;
historicalcause unresolved, no productionfix/recognition/selection/costbenefit.
No exactpartialstate or completefailedCostBook claim. Earlierresults/costs retained.

19 October16:54UTC: outputfix2 failed after four completed fixed endpoints;
random29 partial4972/5100. GPU-statistics timeout preceded a16.35s accepted-evidence
reference gap, not a proven16.35s command/GPU stall. Native/controller closure and
current idle responsive GPU are observed; no hardware root cause established.
Missing partial current/state leaves exact resume/cost closure unverified.
Engineering failure, scientific measurement and cost gates remain separate;
earlier completed endpoint costs/history are retained, custody pending.

19 October15:44UTC: cubic17 completed60epochs/5100updates; once-only endpoint
byte SHA matches native verified readback.4/12fixed endpoints are complete and
random29 is training on the same GPU with acceptedCUDA/telemetry/noCPUfallback.
Physical5583.339450656902s(93.06min) includes208.9881276730448s diagnostics.
Standalone6674.753547905857s includes historical sharedteacher/preparation charge;
all recorded new teacher forwards remain0. Cache3060entries/38077562880B/0evictions.
Full-study speed/cost conclusions, continuations and custody remain pending.

19 October14:11UTC: nested17 completed60epochs/5100updates; Main's opaque endpoint
byte hash matches native verified readback. This brings fixed endpoints to3/12;
cubic17 is training on the same GPU with acceptedCUDA/telemetry/noCPUfallback.
Physical5625.5133675120305s(93.76min) includes214.17913216748275s diagnostics.
Standalone6711.7364602665475s includes historical sharedteacher/preparation charge;
recorded new teacher forwards remain0. Cache3060entries/38077562880B/0evictions.
Full-study speed/cost conclusions, continuations and custody remain pending.

19 October12:39UTC: additive17 completed its60epoch/5100update fixed trajectory;
Main's opaque endpoint byte hash matches the native verified receipt. Nested17
continues with acceptedCUDA/telemetry/noCPUfallback. Additive physical cost is
5553.937762724003s(92.57min), including205.40394100127742s diagnostics. Hypothetical
standalone6648.936046644725s includes historical sharedteacher/preparation charge,
not a teacher rerun. This is2/12fixed endpoints, not a full-study forecast or cost
benefit. Both earlier failed attempts remain separately accounted; custody pending.

19 October11:03UTC: reviewed outputfix2 now has native CUDA full-state/RNG reuse
verification for completed random17 and45 fresh additive17 updates, no CPUfallback.
The file-monitor repair and continuous freshness-bound launch are operational
changes; no new full-study speed, recognition or cost result follows. Same GPU
is Running for useful work. A pre-native stale-observation refusal ran no science
and all85 associated incoming/operator files are verified off-instance.

19 October10:43UTC: telemetryfix1 ended during additive17 at4516updates/epoch54
after an output-monitor indirect-file error, not a proven CUDA fault. Failure
custody is complete1127payloads/1128readbacks. A generated atomic-rename race
reproduces the defect class; its repair passed26 actual Linux checks. Exact native
triggering path is unknown. Same-host recovery is not yet issued; no new measured
study speed, recognition or cost outcome follows.

19 October08:48UTC recovery addendum: following human repair direction, a new
operational packet passed95 combined tests and3 launch-helper regressions plus
combined internal review. One ordinary3s sampling-query timeout can recover only
within the existing10s fresh-evidence bound; incomplete samples never become
accepted evidence. Identity/resource faults and sustained evidence loss remain
fatal. Native recovery verified the retained random17 full learner/optimizer/RNG
state onCUDA, then additive17 restarted and reached188updates/epoch3. The GPU was
not stopped/restarted and science/source settings are unchanged. Old failure and
partial work remain separate; no new full-study speed, accuracy or cost result
is established. New-root final custody is not yet issued.

19 October08:11UTC terminal addendum: the unchanged optimized study failed during
additive17 at step4404/epoch52 after one3s GPU-statistics telemetry timeout was
latched as fatal. Random17alone is complete. No arithmetic mismatch/CPUfallback
or hardware cause is established. All1086unique study payloads/1087readbacks
are now verified onMac; return120/nullsummary remain failure, not scientific
clearance. GPU remainsRunning but training is idle. See the
[diagnosis and custody](PHASE_II_TEACHING_NORMALIZED_STUDY_FAILURE_20261019.md).
Earlier engineering parity/ordinary-path benefit and dated partial updates remain
valid within their stated scope; no new native retry or source change was issued.

19 October06:45UTC partial-execution addendum: the prospective normalized-cache
study has completed only random-17, the first of12 declared trajectories. It
reached60 epochs,5,100 real updates,233 feedback episodes and13 scheduled curves
from epoch0 through60. Physical time was4,353.126424338901s; the recorded
diagnostic subset was1,508.2898240380455s. Standalone accounting was
4,145.238825222856s and includes the historical shared-teacher charge; it is not
evidence that the teacher was rerun physically, and the trajectory records zero
new teacher forwards. The normalized cache ended with3,060 entries /
38,077,562,880 bytes and zero evictions. Its first CUDA audit records148 model
parameters,148 gradients and296 optimizer-moment tensors on CUDA with no CPU
fallback.

Main independently matched the current-host endpoint bytes (18,168,359 bytes,
SHA256 `817054c29caf287a2538ed84f38741a4fea30f4b80b4b0f5205074555a0230b3`)
against the native readback declaration. Main separately recorded the closed
summary's size (9,219,089 bytes) and SHA256
`2b6a58b9d5ad992e6db8178a006c2f0cb683fcc39cd68bee2d411476d30ac541`;
there was no comparison to a prior independent summary pin. These are in-place
byte observations, not off-instance or whole-study custody. The
second trajectory, additive-17, was at epoch1/update64 under the same worker
lineage with no reported failure, summary or exit. One completed arm must not
be extrapolated to the remaining11. No full-study, scientific-hurdle, novelty,
recognition or class-result conclusion is made.

19 October05:34UTC Main release update: actual successful-nine byte custody is
complete (1121payloads/1122readbacks, every count/size/SHA/strictJSON verified).
Both-chain validation and the positive assessment support Main's recorded
engineering decision. The unchanged optimized12 sequence23375 started once on
the retained GPU; first random17 has140 committed CUDA updates, no CPU fallback.
No completed scientific endpoint or whole-study runtime forecast follows. The
earlier addenda below retain their historical pre-release status and failures.

19 October normalized-preparation timing addendum: the repaired continuation
accepted the exact37-case prefix and all nine unfinished cases, yielding46
accepted cases from47 physical receipts; the earlier physical case38 remains an
excluded failure, not a success. All20 reconstructed comparisons are exact, all46
accepted checkpoints pass readback, and180 recorded CUDA audits report no CPU
fallback. The two complete warm-path observations are13.35342845087871s and
13.54303748998791s for v1 versus10.408556561917067s and10.765774925006554s for
the normalized-cache candidate (v1/v2 ratios1.28293 and1.25797).

The price-free engineering assessment is eligible for Main review. Its ordinary-
path model measures0.143053361348575s saved per update, charges57.36792207835242s
of additional cold preparation, and therefore places the model break-even at
401.02463540556215 ordinary updates. At the declared5,100 ordinary updates this
is729.5721428777324s gross and672.20422079938s net modeled saving. This is not a
whole-study completion estimate: feedback, diagnostics, fitting, evaluation,
checkpointing, orchestration and any continuation remain separately measured
work. It does not repair either historical failed attempt, establish a scientific
endpoint or imply a recognition gain. Closeout custody and the twelve-trajectory
study are subsequent gates; neither is claimed started by this record.

19 October local-preparation addendum: a separate normalized CPU-float32 cache
candidate is implemented/generated-tested and sealed for future native checks.
Exact normalization/roles/RNG/targets remain unchanged; probes stay uncached and
each trajectory pays a cold reset. Full payload35.4625GiB needs36GiBcache plus
8GiBreserve. Generated30-worker/20exact and12-study fixtures verify wiring, not
new CUDA/recognition. Synthetic warm timing improves9.73× but cold build is
slower; decode/resize/CUDA/diagnostics were excluded, so no study speedup/ETA is
inferred. Future acceptance measures complete warm paths and conservatively
charges extra full-cache cold cost against5100 ordinary updates, with actual
RAM/noeviction/CUDA/fullstate and Macbytecustody. Historical176 and its negative
forecast are unchanged; no new endpoint, selection or cost-matched result.
[Local handoff](../../outputs/phase_ii/teaching_host_56556307_20261018/preparation-optimization/rental-handoff.md).

19 October02:47Shanghai closeout: the user ended the new study before any of its
12 endpoints completed. It reached random17step1964/epoch24/76feedback episodes;
one intentional worker SIGINT preserved a verified full failure-state checkpoint.
All278unique payloads/104662559B and279destination readbacks passed size/SHA;
217JSON/4953JSONL parsed. Exact56556307 was Stopped once after custody and its
provider console independently showed Inactive. This is a cancelled partial,
not a recognition result, clean study completion or numerical/CUDA failure.

A saved1190-update checkpoint attributes58.25% of physical time to preparation,
20.76% to diagnostic work,15.11% to training and0.34% to storage. Passive sampling
found no active CPU-quota/I/O/swap contention. These are partial random17 bucket
measurements, not all-arm timing or a deployed speedup. A local generated-only
normalized-input-cache repair is now in progress; old source/results remain
immutable. Future native parity/RAM/whole-path timing remains mandatory before a
fresh uniform study. [Audit](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six/study-admission/performance-audit-20261019.json).

18 October18:11UTC live-study addendum: successful release55703 now trains
random-17 atstep44/epoch1. First-update native audit confirms CUDA model,
gradients and optimizer moments with cpu_fallback=false; no failure observed.
All12 are queued unchanged, not complete. Teacher reuse makes0new forwards.
The runtime uncertainty and all historical engineering results below remain
unchanged; final recognition/class/cost results require completed trajectories.

### Prospective study admission —18 October18:07UTC

The Initiator explicitly accepted uncertain runtime and requested all12 unchanged
runs after correctness/CUDA. The saved forecast remains false, with its original
16 instability rows and estimates. A separately bound operational risk-acceptance
record now admits that timing uncertainty; it does not turn a failed stability
test into a pass or relax any correctness, CUDA, identity, custody or source gate.
The narrow wrapper passed Main30focused tests and combined internal review.

The32GiB disk has18GB conservative usable free space. Source-based retained
output is approximately3.55GB plus telemetry. A6GiB raw-output cap plus equal-size
archive and64MiB reserve requires12.952GB, leaving about5.05GB on that basis.
No different instance, teacher extraction or scientific-setting change is needed.
An initial pre-release authority omission was refused before any worker; exactly
two existing container metadata fields were reconciled with old records retained.
First native release admission is active; no new endpoint or class result is yet
claimed. [Direction](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six/study-admission/uncertain-runtime-direction.json),
[review](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six/study-admission/combined-review-r5.md),
[storage budget](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six/study-admission/storage-assessment.md).

### Current result —18 October17:29UTC

All176 engineering cases are now complete: the verified170-case prefix plus
exactly six newly executed cases. All20 exact comparisons match, all176 native
checkpoint readbacks pass, and all1,662 training device audits report CUDA without
CPU fallback. The new controller exited0, its parent was reaped, and no owned
worker or GPU compute process remained. The earlier TimeoutError/-9 is retained
as an unattributed historical failure; it was not relabeled or counted twice.

The measured full-path baseline/optimized ratios were1.264651 and1.213350 in the
two orderings: approximately1.21–1.26× speed, or17.6–20.9% less measured time.
This establishes an engineering improvement on the sampled paths. It is not a
measured speedup of a completed twelve-trajectory study.

The stable-forecast gate failed. The baseline estimator predicts30,365.036s for
one seed's four arms against15,807.681s in the historical run, a92.09% difference;
16 component pairs differ by more than10%. The optimized central estimate for
all12 trajectories is73,814.532s (20.5h), with a94,745.380s (26.3h) planning
allowance. These are unstable engineering estimates, not confidence bounds or
promised completion times. The separate58,729.846s continuation allowance is a
cap-based provision, not an observed cost-matched budget.

Metadata-only arithmetic reproduces the baseline estimate exactly. Residual
overhead contributes38.144s and repeat subtraction35.365s across four arms, so
neither explains the14,557.354s discrepancy. Current operations are broadly
slower than the historical run. Host metadata identifies AMD EPYC7542 and a
15.36-core cgroup quota with few throttled periods; it does not establish a GPU
fault or isolate the cause of the timing difference. Further attribution is
recorded in the [read-only forecast diagnosis](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six/forecast-diagnosis.md).

| Gate | Current evidence |
|---|---|
| Measurement correctness |176 cases,20 exact comparisons,176 checkpoint readbacks and1,662 CUDA audits pass. |
| Timing and study admission |Full timing coverage exists; stability/calibration fails, so the current study gate remains closed. |
| Selection and recognition |No new scientific endpoint or class-result row was created by these engineering checks. |
| Cost matching |No new matched-budget continuation occurred; the allowance is not a measured result. |

The new archive contains144 unique payload files/977,216,897B. Its165,119,731B
archive and every destination member were verified on Mac;145 closed-file
readbacks,81 JSON files and663 JSONL rows passed. The verifier reconstructed the
exact176-case union against the already verified original archive. No tensors
were deserialized on Mac. The GPU remains running under the current instruction.

Evidence: [complete summary](../../outputs/preservation/teaching_check_56556307_20261018_remaining6/payload/run1/summary.json),
[new custody proof](../../outputs/preservation/teaching_check_56556307_20261018_remaining6/mac-custody-verification.json),
[local study review](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six/study-admission/combined-review.md).
The separate study packet passed Main's46 focused tests and source verification;
no study authority, upload or launch occurred. Rubric impact is implementation,
reproducibility and critical evaluation. Main owns the remaining timing decision;
this report adds no novelty, independent-task, pairing or recognition claim.

### Remaining-six recovery started —18 October17:08UTC

The new, locally tested operational runner passed five actual Linux lifecycle
tests and was launched once. It reuses the verified170-case prefix and executes
only the six unfinished cases; the interrupted case restarts from its frozen
request, not from incomplete output. The scientific files, manifest and settings
are unchanged. Historical TimeoutError/-9 remains an unattributed failure.

Real callback progress now governs stall detection; elapsed planning estimates
do not terminate healthy work. This is an operational recovery milestone, not
full176 validation, a measured speedup, recognition result or study clearance.
The same GPU remains running. Next: exact176 union, complete stable forecast,
clean exit and verified new custody, then the conditionally approved12 runs.

### Verified backup and new continuation direction —18 October16:35UTC

The original failed check is fully preserved in the approved Mac archive. The
once-only verifier checked every2,170 payload file (4,080,405,079B),2,171 closed-file
readbacks including the inventory,1,469 JSON files and10,563 JSONL rows. It confirms
170 completed receipts,20 exact comparisons and1,658 CUDA training audits. No real
tensors were deserialized on Mac. This is failure-byte custody, not full176-case
validation or scientific/study clearance.

At16:28:34UTC the human explicitly approved the proposed repair/test and reuse of
those170 checks, running only the six unfinished cases, then unchanged12 only if
all validation gates pass. A new isolated failure-aware entry is under local
implementation/review; no native continuation has been released. The historical
TimeoutError/-9 remains an unattributed failure, and the interrupted case is not
counted as complete. Planning estimates will not terminate valid advancing work.

Evidence: [Mac custody proof](../../outputs/preservation/teaching_check_56556307_20261018/mac-custody-verification.json)
and [human continuation direction](../../outputs/phase_ii/teaching_host_56556307_20261018/remaining-six-direction.json).
Main owns integration; implementation/reproducibility/critical-evaluation claims
only. Selection, recognition, all102 class results and cost-matching conclusions
remain unchanged. Next handoff: tested remaining-six entry, then complete union
and forecast validation before any study release.

### Current custody update —18 October16:17UTC

A fresh read-only terminal audit confirms170 checkpoint readbacks,20 exact
comparisons and1,658 passing CUDA training audits. These are the completed check
cases, not a complete176-case validation, stable forecast or twelve-run result.
The native failure and unproven signal provenance described below are unchanged.

The human's16:05:05UTC correction supersedes Main-selected elapsed ceilings:
planning estimates must not terminate healthy correct work. This does not turn
the existing incomplete result into a pass. The original slow SFTP was interrupted
once locally after exact identity checks and reaped with exit1; its440,795,136B
prefix is retained and independently matches the remote first-N bytes. One
reviewed eight-range copy fetches only the remaining3,059,407,507B. Its initial
73.91s moved234,242,048B (~3.17MB/s); this is a transport observation, not a study
speedup or finish guarantee. Full off-instance member/JSON verification remains
pending. The GPU is retained, with no provider or scientific action.

Evidence: [transport readiness](../../outputs/phase_ii/teaching_host_56556307_20261018/custody-recovery/main-readiness.json),
[actual prefix readback](../../outputs/phase_ii/teaching_host_56556307_20261018/custody-recovery/prefix-readback.json)
and [once-only transport issuance](../../outputs/phase_ii/teaching_host_56556307_20261018/custody-recovery/state/recovery-issued.json).
Main owns integration;40 focused generated tests and combined internal review
support implementation/provenance only, not independent-person or scientific
approval. Historical methods, all102class rows, selection/recognition outcomes
and cost-matching conclusions remain unchanged. Next handoff is verified failure
custody and the outstanding native-validation decision, not a success claim.

### Current retained-host addendum —18 October15:50UTC

Instance56556307 reached170/176 accepted cases and170 physical state-readback
receipts before its fixed15:49:35UTC deadline. All20 exact comparisons matched.
The controller recorded the exact fixed-deadline TimeoutError; the next
continuation-v2 case had no receipt and its owned timeout/worker was reaped with
returncode-9. The outer parent reaped1 and fresh owned-process/GPU-compute scans
were empty. This is incomplete validation, not full-study clearance.

The sealed controller checks its deadline while monitoring a child and kills
the still-owned process group on an exception before recording the return code.
That strongly explains this combination, but no durable signal-sender record
excludes a separate SIGKILL cause. The separately tested remaining-case suffix
accepts only a clean between-case deadline or an exact owned exit124; it rejects
this-9 terminal. No suffix or twelve-run study was released. The GPU remains
running under the human's instruction; no Stop/restart occurred.

The last pre-terminal15:45:54 snapshot had1,654 passing CUDA training audits
and no CPU fallback. That is a dated partial count, not the final custody count.
Complete timing, traces, stable measured speedup and the twelve-run forecast
are not established. Measurement checks do not establish selection benefit,
recognition improvement or cost matching. No new endpoint/class result exists;
Flowers remains development/history, not a novel task or pairing proof.

Failure preservation was issued once as exec14175 at15:51UTC and completed0 at
15:55:13UTC:2,170 payloads/4,080,405,079B,2,171 archive members,3,500,202,643B
compressed; every remote archive member was verified. One Mac transfer82370
started15:55:32. Its first113s copied38,731,776B; the observed slow rate threatens
the custody window if sustained. A bounded remaining-byte transport recovery is
being tested locally, with no active-copy duplication or remote issuance yet.
Actual off-instance custody remains pending; no destination success is claimed.
Primary provenance is the [execution checkpoint](../../outputs/research_notes/2026-10-17_phase_ii_teaching_pilot_execution.md),
read-only terminal95408 and sealed source; native source/settings remain unchanged.
Self-review: the finite controller deadline and its kill-cleanup semantics did
not support the prepared continuation mode. Local suffix readiness was not proof
that the original terminal would be eligible. Affected criteria are implementation,
methodology, reproducibility and critical evaluation, not a scientific improvement.
Main is accountable; internal review is not independent-person approval. Files
changed are this addendum, methods/classes/findings boundaries and compact records.
Next handoff: verify failure custody, retain the GPU and disclose the native hold.

### Historical corrected check —instance56424804

18 October 2026 · Corrected check closed; instance 56424804 stopped · Main-only review

### Outcome

The optimized preparation code matched the frozen baseline in all **20 exact
comparisons** across ten tested groups. **227 training-device audits** confirm
CUDA inputs/model work, gradients and optimizer moments, with no recorded CPU
fallback. These are useful engineering results, not a completed twelve-run study.

The corrected check failed in process monitoring after **44 of 176 cases were
accepted**. A 45th worker had written its completion receipt before the monitor
rejected its identity. Timing and trace coverage are incomplete, so no validated
whole-study speedup or twelve-run completion estimate is available. The full
study was not launched. The failure was preserved and the GPU stopped once;
the provider independently showed **Exited / Stopped** by 17 October 18:48:09 UTC
(18 October 02:48:09 Shanghai).

### What passed, and what did not

| Engineering gate | Evidence | Status |
|---|---|---|
| Exact-result comparison | 30 equivalence cases, ten groups, baseline repeat and baseline–revision comparison per group | 20/20 exact on the tested cases |
| Actual CUDA use | 227 audits; each reports cuda:0, 148 gradient tensors and 296 optimizer-moment tensors; no CPU fallback | Passed for completed training checks |
| Full-state custody | 45 native checkpoint readback receipts; 816,250,971 checkpoint bytes reconcile with the verified archive inventory | Verified for retained cases |
| Timing and trace coverage | 15 physical timing receipts; only 14 accepted, following 30 accepted equivalence cases; no complete trace phase | Incomplete |
| Stable speedup and full-study forecast | Complete two-order coverage and calibration were not reached | Not established |
| Monitored execution lifecycle | Repeated identity rejection during a worker's final lifecycle transition | Failed |
| Full study and cost continuation | No full-study root, upload or release | Not run |

Source: [byte/JSON reduction](../../outputs/phase_ii/teaching_gpu_check_20261017/corrected1-json-analysis.json),
[native failure](../../outputs/preservation/teaching_gpu_check_56424804_20261017_corrected1/payload/run1/failure.json)
and [custody verification](../../outputs/preservation/teaching_gpu_check_56424804_20261017_corrected1/mac-custody-verification.json).
The written-but-unaccepted last receipt is retained; it is not silently counted
as controller success. Missing cases are not numerical failures or zero-valued timings.

### The new evidence identifies a gap in the monitor repair

The final rejected sample at 18:38:38.656 UTC records the expected worker PID,
parent, process group, session, birth ticks and namespace. Its command line was
empty, but the process-state read was **R**, not **Z**. The last worker receipt
was written about 0.350 seconds earlier. The preceding accepted sample showed
the same bound CUDA context and GPU activity.

The narrow repair accepted an empty command line only for a confirmed zombie
of the same admitted generation. This sample therefore did not meet its exit
exception and raised `CUDA binding local worker identity differs`. The guard
then failed closed and reaped the worker. A process-exit observation race is
strongly supported; the saved samples do not provide an atomic view of every
kernel lifecycle transition. No new reproduction or repair was attempted after
this failure. In particular, the evidence does not justify broadly accepting a
live process with missing identity information.

This is a monitoring-integration failure, not an observed GPU OOM, numerical
mismatch, or CPU fallback. Local tests had covered the zombie case but did not
establish correctness for this native transition. The locally sealed study
wrapper shares the monitor and must **not** be described as native-cleared.

### Methods and scope

The sole corrected release was 17 October 18:24:57.632 UTC on the same RTX 4090,
instance 56424804, host 513356/machine 139183. It used the already prepared Linux
Python 3.11.16 / PyTorch 2.11.0+cu126 runtime. No installation, teacher extraction,
scientific setting change, automatic retry, new rental or restart occurred in
this corrected attempt. Independent GNU timeouts bounded the controller and workers.

The immutable baseline and conservative preparation revision retain their
original source inventories. Scientific seeds 17/29/43, R/A/I/C policies,
60 epochs, batch 12, crops, interpolation, objective, optimizer, evaluation,
precision and randomness rules were unchanged. Preparation equivalence,
1,020-image validation, three-seed warmup and selected feedback fixtures cover
the declared ten equivalence groups. A/A comparison checks baseline repeatability;
A/B checks the revision against the baseline. Equality is sample-specific, not
a theorem covering every future training step.

The engineering revision caches exact prepared outputs and removes unused or
duplicated preparation. It does not move resizing to a different numerical
implementation, change batch sizes, or replace the scientific policy. Existing
train-only teacher targets are reused. Of the 45 receipts, 42 include a teacher
forward counter and report zero; three preparation receipts omit that counter,
which is not recoded as a measured zero. No extraction entry was launched.

The planned full study would require twelve fixed endpoints before random
cost continuation. It would charge original teacher work honestly in standalone
method accounting while recording physical reuse separately. Neither this
planned accounting nor the generated local twelve-endpoint fixture is an actual
new study result. See the [frozen pilot methods](PHASE_II_TEACHING_POLICY_PILOT_METHODS.md)
and [prospective check plan](../superpowers/plans/2026-10-17-teaching-gpu-check.md).

### Scientific findings and classes remain separate

| Scientific gate | Effect of this engineering check |
|---|---|
| Measurement of useful interaction | No new balanced study evidence; original partial-pilot finding remains |
| Selection quality | No new completed multi-seed comparison |
| Recognition | No new fixed endpoints; validation fixtures are equality checks, not new endpoint results |
| Total-cost superiority | No cost-matched continuation; no efficiency-superiority claim |

The [original findings](PHASE_II_TEACHING_POLICY_PILOT_FINDINGS.md) still report
four completed seed-17 endpoints, negative nested-recognition direction and
incomplete replication. The [102-class appendix](PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md)
is unchanged numerically. No missing seed/class row is filled from a check fixture.
Flowers remains development/history, not novelty, a new independent task or
teacher–student pairing proof. Faster preparation, even if later fully verified,
would not repair a failed scientific criterion.

### Preservation and shutdown

The corrected attempt's 537 unique payloads total 1,572,956,469 bytes. The
538-member compressed archive is 1,376,428,587 bytes, SHA256
`ec63c8482ebd967e39f680571dc6640b252d6b97a55a13dfbab34e7d77a10cc7`.
Its inventory SHA256 is
`9fc6c7414a5ae60421df8c1827ea3cb96506420da872788a8cac34793cc5198e`.

All destination counts, sizes and hashes passed; 346 JSON files and 1,972 JSONL
rows parsed without errors. This includes comparisons, checkpoint/readbacks,
monitor bindings and lifecycle evidence, failures, source/operator references,
authority and launch/exit receipts. The sealed v9 source was also verified
locally byte for byte. Earlier attempts' 314 and 315 payloads remain separately
verified. Public input/environment duplicates were excluded; original teacher,
geometry, policy history, checkpoints and predictions remain in the original
pilot archive and are not reacquired as duplicate inputs.

The [Mac archive](../../outputs/preservation/teaching_gpu_check_56424804_20261017_corrected1/)
was verified before the user-facing custody notification and one scoped Stop at
18:47:04.463 UTC. The [API receipt](../../outputs/preservation/teaching_gpu_check_56424804_20261017_corrected1/stop-api-receipt.json)
and [independent provider readback](../../outputs/preservation/teaching_gpu_check_56424804_20261017_corrected1/provider-stopped-readback.json)
are separate from the immutable native archive. No Delete or restart occurred.
Stopped provider storage is not assumed permanent or cost-free. Mac work was
limited to source/generated fixtures, byte custody and JSON analysis—no real
image, model, feature or tensor execution.

### Review and next handoff

Main's combined self-review reconciled case identities, comparison uniqueness,
all 45 checkpoint receipts against the verified inventory, CUDA audit counts,
failure timing and shutdown evidence. No independent-person or institutional
approval is claimed. A/B/C remained on hold. Two preliminary read-only JSON
queries assumed absent fields; the final reducer uses the actual schema and
does not fabricate missing counters. Raw evidence was not changed.

Rubric impact: implementation depth, experimental control, reproducibility and
honest results/discussion; no grade or novelty claim. Files changed: this report,
dated findings/methods/classes addenda, JSON reduction/custody tools and compact
project records. Scientific source packages and archived payloads are untouched.
The report workflow was used for evidence separation and provenance; delivery
remains the explicitly requested local Markdown, without publication.

Next handoff is human review of the monitor-lifecycle evidence. No further
native retry, full-study release, restart or rental is authorized by this closed
attempt. A future repair must preserve strict ownership checks and obtain new
failure-aware native validation authority; none was silently performed here.

---

## PHASE_II_TEACHING_HOST_ADMISSION_20261018.md — Teaching validation — host admission closeout, 18 October 2026

> Original path: `docs/research/PHASE_II_TEACHING_HOST_ADMISSION_20261018.md`

## Teaching validation — host admission closeout, 18 October 2026

### Outcome

The approved check on instance **56499504** did not reach scientific execution.
The sealed runner requires a unified cgroup v2 memory hierarchy, but this host
exposes cgroup v1 memory controls in a hybrid layout. Calling the unchanged
runner's memory-admission function reproduced `ValueError: unified cgroup v2 required`.
This is an operational compatibility limitation, not evidence of an RTX 4090,
CUDA, numerical-equivalence or training-performance failure.

Two real Linux process-lifecycle tests passed, with zero skips, using system
Python 3.12.3. They establish limited pidfd/parent-timeout behavior on this host;
they do **not** validate the pinned Python runtime or CUDA training.

Setup and transfer were cancelled after exact process-birth verification.
All unique pre-shutdown outputs were copied and byte-verified on the Mac.
One Stop request succeeded at **05:25:41.798 UTC / 13:25:41.798 Shanghai**.
The independent provider console subsequently showed **Exited / Stopped / Inactive**,
recorded at 05:26:39 UTC. No Delete, restart, new rental or automatic retry occurred.
The user's later suggestion to retain the instance arrived after the Stop had
already succeeded; Main disclosed that ordering immediately.

### Scope and method

Main owned this A-047 follow-on; A/B/C stayed on hold. Fresh human go-ahead covered
pinned setup and one bounded validation, not the full study. Main selected finite
operational deadlines; these were not invented quotations of human limits.
The original provider start remained 04:51:04.393351 UTC.

Target identity: `root@64.64.224.51:30114`, hostname `42026f64fc4b`, provider host
392559 / machine 103782, RTX 4090 UUID
`GPU-dc1dadf0-abc2-88d1-e6f1-f88dbbfa5db2`, boot
`ded76736-e5bf-4c42-92d7-32a3594f4bbf`. Ubuntu 24.04.5 was running in an
unprivileged container. The first-use SSH key was accepted and stored, not
independently provider-attested.

The default environments were not the pinned Python 3.11.16 runtime. A checksum-
verified official CPython source build began, under GNU timeout, but was cancelled
before installation. CUDA packages were not installed and the native runner was
not released. A partial public-input transfer was cancelled; no images or retained
model/tensor artifacts were decoded or executed on the Mac or by this attempt.

The sealed v10 memory-admission function was invoked using the observed Linux
metadata. `/proc/self/cgroup` included a v1 memory-controller row and a hybrid
row; unified `cgroup.controllers`, `memory.max` and `memory.current` were absent.
The runner's explicit v2-only check rejected that layout. It was not bypassed.

Only these existing metadata tests ran on the host:

- `test_real_linux_pidfd_survives_child_reap_without_pid_guess`
- `test_real_linux_timeout_grandchild_bound_while_waiting`

Both passed in the recorded 0.11-second pytest execution on `/usr/bin/python3`
3.12.3. The prior local v10 test evidence remains separately dated; counts are
not added together as independent experiments.

### Evidence gates and scientific boundaries

| Gate | This attempt |
| --- | --- |
| Host memory admission | Rejected: unsupported v1/hybrid layout |
| Linux lifecycle metadata | 2 passed, 0 skipped; system Python only |
| Pinned runtime and complete CUDA check | Not reached; 0/176 native cases |
| New exact-result comparisons / CUDA-use audits | None; prior-host evidence is historical |
| Speedup and complete twelve-run forecast | Not measured |
| Measurement / selection / recognition / cost conclusions | No new scientific evidence or conclusion |
| Student endpoints, class predictions, test access | None; all prior class-level findings unchanged |
| Custody and shutdown | Verified pre-shutdown payloads; independently Stopped |

Scientific v1/v2 packages, seeds 17/29/43, R/A/I/C methods, 60 epochs, batch 12,
1,020 train / 1,020 validation images, test exclusion, endpoint ordering and the
random-continuation cap stayed unchanged. No teacher extraction was repeated.
Flowers remains development/history, not novelty, a new task or pairing proof.
The existing [corrected-check findings](PHASE_II_TEACHING_GPU_CHECK_FINDINGS.md)
and [monitor readiness](PHASE_II_TEACHING_MONITOR_LIFECYCLE_READINESS.md) retain
their original evidence boundaries.

### Preservation and exceptions

Approved storage-only destination:
`outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1`.
The archive holds **22 unique payload files / 131,985 bytes**, plus its inventory:
23 members, 24,818 compressed bytes. Every destination member, size and SHA-256
matched; 15 JSON files parsed and their terminal/test/authority outcomes were checked.
Public inputs, environment builds and already-preserved source-package duplicates
were excluded; their pins and the unique operators/logs/authority/test fixtures remain.

Archive SHA-256: `45040aa06a0a6bbf7a3f69785e607e3b566dd579811b1fc1672a563c5f84358a`.
Inventory SHA-256: `d895dc6559e245024cf69af2cae1a45bb1526bfcb6327480b822ca07d82e2ded`.

The first custody builder rejected a pytest convenience symlink before producing
an inventory or archive. A premature copy therefore failed with missing files.
The original preservation entry was not repeated. A separate metadata-only
completion recorded that failure and alias, retained its real target files, and
verified the completed archive. No external symlink was followed.

The post-Stop attempt to copy the newly created remote Stop receipt/issuance files
failed because SSH closed. The exact successful API response is preserved from
tool stdout, clearly labeled as a transcription; the provider-state readback is
separate. Those two remote post-Stop files are **not** claimed as byte-copied.
All 22 inventoried pre-Stop payloads were safely copied before shutdown.
Stopped provider storage is not guaranteed permanent custody; it was not deleted.

Primary local evidence:

- [Admission diagnostic](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/payload/host-admission-diagnostic.json)
- [Linux test result](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/payload/metadata-linux-tests.json)
- [Terminal outcome](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/payload/terminal-outcome.json)
- [Mac custody verification](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/mac-custody-verification.json)
- [Stop API readback](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/stop-api-readback.json)
- [Independent stopped readback](../../outputs/preservation/teaching_gpu_check_56499504_20261018_lifecycle1/provider-stopped-readback.json)

### Self-review, limitations and next handoff

Main should have checked the cgroup layout **before** starting the runtime build
and transfer. That ordering gap caused avoidable setup work. Future preflight
should establish host-memory compatibility and lifecycle capabilities first.

Supporting cgroup v1 is a focused compatibility change, but not a safe one-line
removal of the v2 guard. It needs correct mount/controller mapping, effective
memory-limit and usage accounting, nested/hidden-limit handling, unlimited-limit
sentinels, and fail-closed tests. The frozen cache budget must not silently switch
to whole-host free RAM. There is no verified repair duration or native clearance yet.

Next handoff: human review of this blocked check; scope any local compatibility
repair and tests before another GPU validation. No automatic restart/rental/native
retry is authorized. The sealed v10 package is immutable and remains unchanged.

Rubric impact: implementation depth, reproducibility, methodology and critical
evaluation through transparent failure handling; no recognition improvement,
originality, grade or institutional acceptance. This is Main self-review, not
independent-person approval. Human review and any institution-required AI disclosure
remain necessary.

Files changed in this milestone: the new session's authority/setup/control/diagnostic/
custody operators and receipts; this report; execution checkpoint; compact status,
next-actions, decision, assignment, contribution, weekly and registry records.
Existing scientific source, old archives and unrelated working-tree edits were preserved.

---

## PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md — Retained GPU check: exact comparisons pass; procfs exit monitoring fails

> Original path: `docs/research/PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md`

## Retained GPU check: exact comparisons pass; procfs exit monitoring fails

18 October 2026 · Main-owned A-047 · Instance56505236 nowStopped

Latest09:35UTC: humanended4090 and supplied3090VM for diagnosis/fix only, then
Stop/report. Bothhosts independentlyExited/Stopped after verifiedMac custody.
The VMpath repair and actualLinux/tinyCUDA diagnostics add no scientific
endpoint, v1/v3 real-image equivalence or complete forecast. Earlier live-state
handoff text is historical. [FinalVM closeout](PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md).

Current handoff, 08:38 UTC: the failed check is preserved with complete Mac
destination byte/JSON readback and a separately reviewed verifier-contract
exception. At 08:09:53 UTC the human explicitly authorized a local monitor
repair/test and one fresh failure-aware optimized check, then the unchanged
twelve-run study only if every new gate passes. The narrow repair is sealed in
v13: 365 sealed generated checks pass, two Linux-only tests await the retained
host, and 116 operator/custody/builder checks pass (overlapping earlier core
tests, not new scientific observations). A separately typed proof verifies
failure custody without changing the old verifier's failed outcome. Final
combined review is closing explicit new-Linux-test and operator-hash launch
bindings; the 176 scientific recipes and preparation-v3 pin are unchanged.
No fresh native check or study has been released. The retained GPU is running.

### Outcome

The original v11 engineering check failed after **147 of 176 cases were accepted**.
A 148th worker wrote its completion receipt before monitoring failed. All **20
exact v1/v2 comparisons** retain no differences, and **1,452 recorded training
device audits** report CUDA work. These are engineering checks, not completed
student trajectories or new scientific endpoints.

The failure is an unhandled `ProcessLookupError` while reading a disappearing
procfs file during worker shutdown. The full timing/trace coverage and stable
twelve-run forecast were not completed. No optimized-v3 GPU check or new full
study was launched. At that failure no lifecycle action had occurred; the later
explicit human shutdown was completed after verified preservation. No restart.

### What the evidence does and does not establish

| Gate | Recorded outcome |
| --- | --- |
| Baseline repeat and v1/v2 exactness | 20/20 comparisons have no difference in ten declared groups |
| CUDA use | 1,452 recorded input/model/gradient/moment training audits; no recorded CPU fallback |
| Complete native schedule | Failed: 147 accepted, 148 written, 176 required |
| Exit monitoring | Failed during a procfs read before pidfd/GPU-disappearance reconciliation completed |
| Final owned-process absence | Later, separately observed; workers reaped and matching outer return code 1 |
| Optimized preparation-v3 | Local generated tests only; not deployed or CUDA-cleared |
| Full timing/forecast or speedup | Not established |
| Twelve-run scientific results | No new endpoints, class results or cost continuations |

A correct CUDA placement audit does not prove sustained GPU utilization or
hardware performance. Conversely, this monitor exception is not evidence of a
faulty RTX 4090, GPU OOM, numerical disagreement or CPU fallback. Earlier measured
preparation overhead remains a separate software-efficiency issue, documented
in the [idle-work investigation](PHASE_II_TEACHING_IDLE_WORK.md).

### Methods and frozen conditions

The sole native check release was 18 October at approximately 05:56 UTC through
the reaping supervisor, release session 78927. It used the retained RTX 4090 on
instance 56505236, provider host 166545/machine 28904. Original provider birth
1792302124.3279767 is retained, not reset. The existing pinned Linux runtime is
Python 3.11.16, PyTorch 2.11.0+cu126 and torchvision 0.26.0+cu126. The two actual
Linux lifecycle metadata tests and source/input staging had passed before this
release; they were not repeated in the present turn.

The original v1 source inventory is
`bc7a0b3ea89b0eccd6860e8045ffa66f8e6205ee50e1dca12046279fabdb0469`.
The conservative v2 comparison source is
`257729c0064809f9bc8ad7ac294360d899f8b38c79144b4dc798c27130160a66`.
The v11 runner inventory is
`54223f2b43175e04190ce061795dd566a6902fca46036a462ddbb1053d26aaf4`.
Its exact 176-case manifest is
`5cd06f2217b833cdba413e58d04b5401c216d3382d5b579a6cf82bb0ac109572`.

The check uses fresh isolated case workers for exactness, two-order component
timing and trace coverage. Its retained snapshots and short update fixtures do
not replace full trajectories. Independent GNU timeouts bound controller and
worker work. The research cutoff was 07:42:51 UTC; this run failed earlier at
07:17:35 UTC, not because that cutoff was extended or reached.

Scientific conditions remain R/A/I/C × seeds 17/29/43, 60 epochs, batch 12,
1,020 training and 1,020 validation photographs, and no 6,149-test access. The
34,680 train-only teacher observations were reused, not extracted again. Loss,
optimizer/scheduler, precision, RNG/restoration, geometry, metrics, cache
fairness and the twelve-endpoints-before-random-continuation rule remain frozen.
The [full pilot methods](PHASE_II_TEACHING_POLICY_PILOT_METHODS.md) remain the
scientific method record, including historical teacher-cost accounting.

### Root cause and remaining safety proof

The final launcher traceback shows `BoundWorkerExited` entering the expected
same-generation exit path. `exit_identity.observe()` then reads `/proc/.../stat`
and catches only `FileNotFoundError`. The read instead raises
`ProcessLookupError: [Errno 3] No such process`; the telemetry thread latches it
and the controller reports `telemetry admission/activity evidence failed`.

The last error sample records worker 53703, start ticks 59198421, expected
parent/PGID/SID 53702, empty argv and state Z. NVIDIA still lists that bound PID
with `[No data]`. This establishes a disappearing-proc exception-handling gap,
not an observed changed generation. It does not establish that pidfd termination
and fresh GPU absence had already passed: the exception occurred before those
checks completed. Their requirements must remain in any future repair.

The controller records 147 accepted cases; the archive retains the extra 148th
receipt without recoding it as accepted success. The native exit reports
`workers_reaped=true`; the supervisor records matching outer PID 30175, reaped
with actual return code 1. Later fresh exact-host queries found no native owned
or GPU compute process. Legacy `exit.next` Stop text is not current authority;
the latest human instruction keeps this GPU running.

The separately sealed v12 optimized-check runner contains byte-identical
`telemetry.py`, SHA-256
`bac477186703e10201d3ce93fd704ff33111bbaeb0771c12fbe45ce8289256b0`.
It is held, not deployed. The [read-only diagnosis](../../outputs/research_notes/2026-10-18_retained_gpu_procfs_exit_diagnosis.md)
states a potential narrow repair boundary but does not claim a repair or new
native validation.

### Local optimization work remains a separate result

The v3 candidate packs native-owned preparation/transfer banks and aggregates
the identical gradient-finiteness predicate. Its scientific settings and
arithmetic are unchanged, but its source bytes are explicitly new. Main's 471
generated passes with two Linux-only skips include affected source and runner
tests; a sealed runner run passed 293 tests with the same two expected skips.
A final bounded readiness run passed 114 tests. Counts overlap and are not new
scientific samples. The sealed scientific candidate also passed its separate
178-test generated suite.

The [combined internal gate review](../../outputs/reviews/2026-10-18_teaching_idle_gate_internal_review.md)
accepted local preparation only, with no open findings. Retained local harness
failures were corrected and preserved; the final provenance supplement records
its post-run harness-hash limitation. None of this clears the newly observed
native monitor defect, proves v3 CUDA equality/speed, or authorizes a retry.

### Failure preservation

The original tested preserver was uploaded once and invoked once, session 25335,
with a separate 1,200-second bound and standard-library byte operations only.
It completed with exit 0. The remote inventory contains **1,898 unique payloads,
3,624,221,973 bytes**; the archive has **1,899 members, 3,120,441,881 bytes**.
Archive SHA-256:
`a0c9fdf4d7550d9cf43773512d8855045f2df0e88edbbcd016f39a45f91102bb`.
Inventory SHA-256:
`64e9e40fac7882a4e2fe8e02c485250d96fd0c09a4ab2735b75ed8fd25ba3978`.
Every remote tar member was verified before the preservation receipt.

Archive and receipt transfer to the approved Mac destination
`outputs/preservation/teaching_gpu_check_56505236_20261018_memory1`
was slow in session 36614. After guarded local-client cancellation, an exact
649,927,680-byte local/remote prefix hash match and unchanged complete remote
archive SHA, Main resumed the same partial using one reviewed SFTP transfer,
session 68168, which completed with exit 0. The GPU and remote archive were not
changed. Main then independently re-read every extracted destination file:
1,898 payloads / 3,624,221,973 bytes plus the inventory, 1,899 files total. Every
count, size and SHA matched; all 1,278 JSON documents and 9,254 rows in 249 JSONL
files parsed strictly. No symlink was present. The archive excludes explicitly
inventoried public/environment/import-source duplicates while retaining unique
source, operators, authority, receipts, failures, logs, telemetry and readbacks.
No tensors are deserialized and no real images/models/features are run on Mac.

The old Mac verifier ran once as session 70900 and failed on a real contract
mismatch: it assumes every checkpoint is `readback.pt`, whereas four native
checkpoint/continuation cases intentionally declare `random-17/measured.pt` or
`engineering-crossing.pt`. The declared targets match both receipt and inventory
bytes/SHA. The old failure is retained, the helper was not rerun or patched, and
no original `mac-custody-verification.json` was fabricated. Main's separate
read-only corroboration and the [custody-contract review](../../outputs/reviews/2026-10-18_retained_check_custody_contract_review.md)
accept documentary byte/JSON terminal-failure custody only. The review retains
the important verifier mismatch; it is not successful old-helper or native-check
acceptance. Both supplements live outside the inventoried payload in the approved
Mac destination.

### Scientific gates and all-class status

Measurement of useful interaction, prospective selection quality, validation
recognition and total-cost superiority remain separate scientific decisions.
This failed engineering check adds no balanced multi-seed study evidence and
does not change any of those outcomes. The original four seed-17 endpoints,
partial random-29 state and negative/incomplete findings remain as reported.
No check fixture or missing seed is substituted into endpoint results.

All 102 rows in the [class appendix](PHASE_II_TEACHING_POLICY_PILOT_CLASSES.md)
remain numerically unchanged. No new per-class confidence interval or external
test claim is made. Flowers remains development/history, not novelty, a new
task or teacher–student pairing proof.

### Authority, self-review and handoff

The same GPU remains running. No Stop, Start, restart, rental, installation,
teacher extraction, completion-proof fabrication, fresh native release or study
launch occurred. The earlier extension was not silently converted into retry
authority: the human separately replied "Repair, test, and run one check,"
observed at 08:09:53 UTC / epoch1792310993. Main now prepares the narrow local
ESRCH repair and explicit failed-parent entry under that decision. Old source
packages and failed evidence remain immutable; the new monitor source will have
distinct pins and must pass generated and actual Linux/CUDA gates. No complete
timing/speedup or study clearance is inferred from this repair authority.

Rubric impact: implementation depth, reproducibility, experimental rigor and
honest partial/negative reporting. Evidence is native logs/receipts, source-byte
readbacks, local generated verification and the execution checkpoint. Main's
bounded internal reviews are not independent-person or institutional approval;
human submission review remains required. Files changed: this report, linked
diagnosis/readiness/review artifacts and compact records, not the frozen native
source or scientific predictions. Next handoff: finish verified Mac failure
custody documentation, retain the running GPU, complete the approved local
repair and source-bound one-check preparation, and admit the conditional study
only after every new validation gate passes.

---

## PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md — Teaching runner: VM lifecycle diagnosis, repair and closeout

> Original path: `docs/research/PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md`

## Teaching runner: VM lifecycle diagnosis, repair and closeout

18 October 2026 · Main-owned A-047 · engineering evidence only

### Outcome

The VM monitoring path is repaired and has passed focused Linux/process and CUDA-context diagnostics. The RTX3090 VM56527617 was stopped once after verified off-instance preservation; independent provider readback reports **Current: Exited; Intended: Stopped**. The prior RTX4090 instance56505236 is also stopped. Both disks were retained; neither was destroyed, deleted or restarted. No replacement was rented and no follow-up remains active.

This is readiness for the next controlled native validation, **not clearance to launch the twelve-run study**. Real-image equivalence for preparation-v3, the pinned scientific runtime, complete timing/trace coverage and a reliable twelve-run duration remain unmeasured on this VM. No new scientific endpoint or class result was produced.

### What was wrong

The retained container's original v11 failure was an uncaught `ProcessLookupError`/ESRCH while procfs files disappeared during shutdown. The worker had written a receipt, but that did not prove that termination and fresh GPU-disappearance checks had completed. The narrow container fix preserves strict generation checks and requires a previously bound pidfd; it does not accept arbitrary empty command lines or all OS errors.

Inspection on the full Ubuntu VM found a separate routing gap: `linux_vm` never entered that pidfd admission path. Its older direct-PID mapping therefore could not inherit the container repair merely because the same source file was present. The new VM path uses a metadata-only inherited-socket rendezvous before source copying, PyTorch, fixture construction or CUDA work. It independently validates the worker and exact GNU-timeout parent, brackets `pidfd_open` with identical identity reads, writes durable admission evidence, then releases the worker.

During shutdown, every still-observable worker/parent birth, namespace, command and NSpid must match. Only ENOENT/ESRCH means an unavailable procfs observation; EACCES, EIO, changed generations, wrong/competing GPU PIDs and missing birth receipts fail. Completion still requires the matching saved birth, terminated pidfd, two consecutive fresh empty NVIDIA process observations, a successful reaped timeout parent and the original result validator. Pre-CUDA empty GPU inventory is normal, not exit evidence.

Earlier launch preparation also exposed avoidable pytest cache files inside a sealed source tree. The diagnostic operators now disable bytecode, plugin autoload **and** `-p no:cacheprovider`; the latter is necessary because plugin-autoload suppression alone does not disable pytest's built-in cache. Historical failed launch/cache records remain intact. No native experiment began in that corrected4090 attempt.

### Verification actually performed

| Evidence | Observed outcome and limit |
| --- | --- |
| Test-first VM repair | Initial19 failures; additional targeted failures exposed missing parent/birth checks, exit races and disconnect handling before correction |
| Frozen packet2, Main local verification |301 passed,3 explicitly Linux-only skips on Mac; generated fixtures only |
| Actual VM metadata suite |303 passed,1 failed,0 skipped; the sole failure was a hard-coded Mac archive path in a test fixture, not production code |
| Portable fixture correction | Same4448-byte archived metadata, adjacent lookup; focused equivalent case passed1/0/0/0. Original failed suite remains failed and separately preserved. Aggregate coverage is304 distinct cases, not a retroactively green original run |
| Actual driver primitive | Own64MiB allocation;64 uint32 values filled and read back exactly; own context closed; no model, image, teacher or scientific RNG |
| Actual production launcher/monitor topology | Three synthetic CUDA-context workers, exact NVIDIA PIDs3352/3396/3441, direct guest mapping, GNU-timeout rc0/reaped, pidfd termination and repeated GPU absence |
| Scientific receipt boundary | Each synthetic worker explicitly reports engineering-only/native-measured false. The unchanged scientific validator rejected all three, as required |
| Cleanup/integrity | Measured owned processes and GPU compute inventory empty; no fd leak;31 source files unchanged |
| Internal review | Combined C0/I0/M0, engineering-only; not independent-person or institutional approval |

The initial full metadata invocation took7.22 seconds. The three CUDA topology fixtures together took about43.3 seconds, including finite dwell and NVIDIA/identity queries. Neither duration estimates student training time or proves sustained GPU efficiency. Low dashboard utilization during these checks is not evidence of CPU training: no student training was attempted.

### Host, source and methods

The human-rented host was Ubuntu22.04.5, kernel6.8.0-59-generic, systemd PID1, KVM/direct guest procfs, Python3.10.12 and RTX3090/24GiB, driver580.95.05. Boot was `b49be8af-6b9b-42c0-a51f-685904d5525c`, PID1 ticks121, namespace `pid:[4026531836]`, GPU `GPU-890a9ed4-8bde-24df-fa98-1d298aa96e45`, provider host63709/machine57401. Live memory admission passed with the unchanged10GiB cache/4GiB reserve policy. Only isolated pytest8.4.2 test dependencies were installed; no scientific runtime, OS or driver installation was performed.

The diagnostic source inventory is `e6aca073f300c23a59b5fe7d2a5b699b8a12248a2fc8ad2f8a9b0e795e2976f1` (31 files/225385 bytes). Packet2 is77016 bytes, SHA `0567ce20c6c00fac6a01ac87c4e9dcaf4deba1c1992ecb11972213d44721b689`. Packet1 was superseded locally before any upload and remains historical. The actual source/test hashes, test-first evidence and narrow file changes are in the [implementation report](../../outputs/phase_ii/teaching_vm_diagnosis_20261018/implementation-report.md) and [combined review](../../outputs/reviews/2026-10-18_vm_lifecycle_combined_review.md).

The CUDA primitive uses the driver's memory fill/copy operations, documented by [NVIDIA](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__MEM.html). This is a small API/ownership diagnostic, not numerical model equivalence or a throughput benchmark.

All scientific settings and prior sealed scientific sources remain unchanged: R/A/I/C×17/29/43,60epochs,batch12,1020train/1020validation,34680 retained train-only teacher observations, no6149-test access, fixed losses/optimizer/scheduler/precision/RNG/geometry, twelve endpoints before random-cost continuation and200-total-epoch random cap. No teacher extraction or real image/model/tensor/feature execution occurred on the Mac or this diagnostic VM. Flowers remains development/history, not a novel independent task or pairing proof.

### Separate scientific gates

| Gate | Current status |
| --- | --- |
| Measurement: exact outputs/state/RNG and complete runtime observations | Prior v1/v2 engineering comparisons retained; no new v1/v3 real-image equality/complete176 clearance |
| Selection: policy histories, seed/episode/fit integrity | No new policy history or selection outcome from this diagnosis |
| Recognition: fixed endpoints/all102classes | Unchanged historical seed17 four-arm results; missing seeds are not filled by fixtures |
| Cost matching and twelve-run duration | No new complete-path forecast or matched-cost result; driver/context timings must not be extrapolated |

### Preservation and shutdown

The approved Mac destination is `outputs/preservation/teaching_vm_diagnosis_56527617_20261018`. Once-only remote preservation10508 produced4822 regular payloads/926105 bytes and1428 symlink metadata records; links were not followed or recreated. Public test-dependency environment duplicates were excluded. The471241-byte archive SHA is `c9a531ee098d42629455582bf2dfc909c191426c4e5c712c8ac9b0a0d817e84c`; inventory SHA is `55569fb7df0af75dc0edc3ff7bd6d315177bfdf4a67bf3d48b8e43e643faece9`.

Copy42683 and Mac verifier76050 exited0. Every destination member and the inventory were independently reread for count, size and SHA. All333 valid JSON documents,154 JSONL files and two intentionally invalid generated negative fixtures were accounted for without converting failures into successes. The typed proof separately binds the original303/1 failure and equivalent portable1-case pass. No tensors were deserialized. [Custody proof](../../outputs/preservation/teaching_vm_diagnosis_56527617_20261018/mac-byte-json-proof.json) and [provider readback](../../outputs/preservation/teaching_vm_diagnosis_56527617_20261018/provider-stopped-readback.json) are retained.

Main notified the human of exact instance, inventory, destination and verification before submitting one Stop at about09:33UTC. Independent refreshed/expanded provider readback at09:35UTC confirmed Exited/Stopped. This was well before the Main-selected09:50 diagnostic/10:05 custody bounds. Stop retained disks; it is not permanent archival storage, a guarantee of restart, or deletion of storage. No further provider action is authorized or scheduled.

### Readiness, limitations and next handoff

The monitor repair is ready for a freshly admitted Linux GPU's controlled real-work check. A more expensive GPU is not a remedy for the diagnosed monitor exception; neither this check nor dashboard utilization establishes which GPU completes the full study fastest. Before another paid run, prepare the current-source sealed validation and study operators locally, use a genuinely direct Linux VM or separately admitted container path, retain the pinned Python3.11/PyTorch/CUDA scientific environment, and keep cache/test artifacts outside source seals. Do not reuse instance-bound4090 operators or stale study acceptance pins.

The next actual GPU must first pass real-image v1/v3 equality, complete state/optimizer/RNG readbacks and stable complete-path timing/forecast gates. Only those measurements can justify a full twelve-run schedule. The current human request does not rent another host or authorize a study on a different host, and no new routine approval was requested while the human was away.

Affected rubric: implementation depth, reproducibility, experimental controls and critical evaluation. Provenance is direct source/test/runtime receipts plus AI-assisted Main integration and bounded internal review; no fabricated results, approvals or independent-person claims. Files changed: four VM lifecycle source files, two narrow source tests, isolated diagnostic/portable-fixture/custody operators and project records; old scientific packages and result tables unchanged. Self-review: source hashes, original failure retention, actual Linux/CUDA evidence, absence and custody/Stop were checked; full scientific clearance and speedup are explicitly not claimed. Next handoff: Initiator readiness/resource decision after return, no automatic rent/restart/study.

---

## PHASE_II_TEACHING_IDLE_WORK.md — Phase II teaching policy: GPU idle-work investigation

> Original path: `docs/research/PHASE_II_TEACHING_IDLE_WORK.md`

## Phase II teaching policy: GPU idle-work investigation

18 October 2026 — Main-owned A-047. Local candidate ready; CUDA verification pending, not a speedup claim.

09:35UTC closeout: the later VMmonitor repair passed actualLinux and tiny
CUDA-context diagnostics; this is NOT a preparation-v3 real-image speedup or
equivalence measurement. Both56505236/56527617 areStopped with verifiedMac
custody. Newrental/fullstudy notissued. Older live-state paragraphs below retain
their historical meaning. [VM closeout](PHASE_II_TEACHING_VM_DIAGNOSIS_20261018.md).

07:29 UTC update: the still-unmodified v11 check failed during procfs exit
monitoring after 147 accepted/148 written cases. All 20 exact v1/v2 comparisons
pass, but timing/trace coverage and the full forecast are incomplete. V3 was not
deployed. The separately sealed v12 runner shares the same monitor and is held;
local 471/293/114 test counts overlap and do not clear the native failure. Main
is preserving the old failure and keeps 56505236 running. See the
[retained-check report](PHASE_II_TEACHING_RETAINED_GPU_CHECK_20261018.md) for the
causal boundary, custody state and pending material human decision.

### Finding

The model and training audits execute on CUDA, but the pipeline leaves the GPU waiting. Low utilization does not by itself show a slow or faulty RTX 4090. Both validation-only overhead and repeated full-study preparation are present.

Existing v2 native receipts on retained instance 56505236 show:

| Measured operation | Wall seconds | Preparation | Features | Feedback | Training |
| --- | ---: | ---: | ---: | ---: | ---: |
| Warmup, 20 updates | 10.0004 | 6.3378 | — | — | 3.4868 |
| Additive early, 20 updates | 21.5180 | 6.8645 | 5.1383 | 5.4881 | 3.5583 |
| Additive late, 20 updates | 23.2047 | 6.9263 | 5.2390 | 5.5710 | 3.4504 |

Other accounted buckets explain the difference from wall totals. Fixture construction is separate (about 5.1–5.3 seconds for these cases). The validation explicitly warms the image-view cache before these timing operations. Thus repeated resizing alone does not explain the warm preparation cost. Buckets mix CPU work, transfers and synchronization; they are not GPU-kernel occupancy measurements.

At 06:34:01 UTC, cgroup metadata exposed about 61.44 CPUs of quota, zero recent CPU/I/O pressure and only 0.0978 cumulative throttled seconds. Memory use was 6.41 GB against a 72.83 GB limit. This read does not support a host CPU quota, throttling or I/O-pressure explanation for the sampled idle time; it is not proof about all future load.

### Causes and bounded repairs

1. Native preparation still normalizes fresh tensors, scans/clones them in the generic adapter, transfers image/target tensors individually and later stacks recognition inputs. A candidate packed native-owned path can preserve literal pixel arithmetic and all forward batch shapes while reducing clone/transfer overhead. The generic untrusted-input isolation contract must remain.
2. The gradient safety audit materializes a CUDA boolean on the host for each parameter. Aggregating the same per-gradient finiteness predicates before one host read per device can retain refusal before optimizer/scheduler steps without per-parameter waits. Loss, gradients, optimizer, scaler, RNG and state must remain exact.
3. Each of the 176 validation cases deliberately starts a fresh worker, loads fixture evidence and writes/reads checkpoints. This contributes idle gaps but is not per-batch overhead in the full study: the study uses one worker and one teacher-cache load for all 12 trajectories. No required validation audit will be removed to improve utilization.

Deferred: generic state-fork redesign (mutation-restoration risk), normalization lookup tables (generated local tests were slower), GPU resizing/AMP/batch changes (outside scientific constraints), and small duplicate startup file hashes (not the steady-state bottleneck).

### Local repair outcome

Both bounded fixes are implemented in a distinct preparation-v3 candidate. Native preparation now packs four teaching/target banks plus a probe-recognition bank when needed, scans each packed bank once and stages each bank once. Recognition consumers use ordered contiguous slices with fallback for other orders. Adding probes preserves existing teaching objects/storage. The generic adapter keeps its clone/isolation contract. Native teacher targets are explicitly float32; review caught and corrected a cast-before-check path that could otherwise hide a complex imaginary nonfinite value.

The gradient audit retains each `isfinite(gradient).all()` predicate, aggregates compatible-device Boolean flags and materializes one aggregate per reached device group. Generated single-device tests measure two Boolean host reads total (the unchanged loss check plus the gradient aggregate), independent of 1/8/24 gradient tensors. The original code measured 9/25 reads for 8/24 gradients. No CUDA elapsed-time claim follows from those generated counts.

Main's final four-suite run passed 178 generated tests in 32.17 seconds. A separate run from the sealed candidate, with production module-path checks, passed the same 178 tests in 30.78 seconds. Counts overlap, not 356 independent tests. Both XML records have zero failures/errors/skips; 178 unique nodes cover all 119 test-function families in the declared 22 source test files. Generated tests cover exact features, losses, real/temporary updates, state/RNG, ledgers, invalid-input refusal, inference-first use, probe attachment and transfer granularity.

The [combined bounded internal review](../../outputs/reviews/2026-10-18_teaching_idle_work_internal_review.md) accepts local sealing with no open findings. This is not independent-person or native execution approval. Detailed [gradient](../../outputs/research_notes/2026-10-18_idle_gradient_implementation.md) and [preparation](../../outputs/research_notes/2026-10-18_idle_preparation_implementation.md) reports retain RED/GREEN evidence.

Candidate: `outputs/phase_ii/teaching_idle_20261018/package-preparation-v3`, 103 payloads / 2,040,935 bytes. Inventory SHA-256 `62214a3598f58df5c77edd250860d87a18d785995531282d17feada907e243fe`; archive 564,922 bytes / 104 members, SHA-256 `610fa8c5bda94f4ea28732985dd54992f292e1eae2ff0c73b97981f5e06f9d80`. Main reverified every package/archive member after sealed testing. Configuration, population, input pins, requirements and the unapproved authority template are byte-identical to v2. Old archives were not edited. Only three production files differ, plus two new test files and provenance metadata.

### Verification and provenance

At 06:32:36 UTC, the original immutable v11 validation had 72 physical completion receipts and no terminal failure. All 20 exact comparisons had already passed. It continues under its original independent research timeout, untouched. No candidate is deployed and no full study is released.

At 06:39:06 UTC it had advanced to 84 receipts / 756 CUDA training audits / 20 exact comparisons, with no terminal failure or exit. Instance 56505236 remained running. These are old v2 results, not candidate v3 CUDA proof.

Evidence sources: native `run1/timing-*/receipt.json` cost buckets read on the exact retained host; worktree `experiments/teaching_pilot/{native,images,adapter,runner}.py` and `experiments/teaching_policy/episode.py`; frozen source archives and active-check receipts remain unchanged. Exact worker identity and operational readbacks are recorded in the [execution checkpoint](../../outputs/research_notes/2026-10-17_phase_ii_teaching_pilot_execution.md).

Local tests use generated pixels/tiny models only. They cannot establish CUDA speed or real-data equality; a separately pinned candidate needs applicable GPU equality and complete-path timing gates before study use. The existing v2 evidence is not automatically proof for changed source. No teacher re-extraction or Mac real-data/model/tensor execution is authorized.

### Scope, self-review and handoff

Affected rubric criteria: implementation depth, reproducibility, fairness and measurement integrity. No new scientific result, novelty claim, task or pairing proof is asserted; Flowers remains development/history. All scientific settings, audits, cache lifecycle and cost accounting remain frozen. Main integrates one combined bounded internal review; A/B/C remain on hold. Institutional/human submission review remains required.

Files changed in this milestone: the plan, findings note and compact records; worktree `experiments/teaching_policy/episode.py`, `experiments/teaching_pilot/{adapter,native}.py`, two new generated tests, byte-only candidate sealer and the distinct inventoried candidate. Self-review: correctness/device use is separated from efficiency; scientific settings are unchanged while source bytes are explicitly versioned; observed old-code times are distinguished from unmeasured candidate speedup. Next handoff: prepare/test a distinct finite non-overlapping candidate GPU gate, preserve the current terminal check once, then verify candidate equality, memory, complete-path timing and forecast before study use. Do not substitute old v2/v4 acceptance for new source. Instance 56505236 stays running throughout.
