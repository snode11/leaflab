# Offline Qwen input diagnostic preparation

No native command is part of the original offline entry point below.

The original offline command prepares synthetic schema fixtures
and validates observation records. It does not load model weights, discover
images, accept snapshot/source paths, access credentials, call providers or alter
the app. A future real run needs separate scientific/resource authorization.

From the repository root, use the existing interpreter. Choose a fresh nonexistent
absolute output directory under a real, non-symlink parent; never reuse a run:

```sh
P=/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1
OUT="$PWD/diagnostic-generated-example"
"$P" -B -m experiments.leaf_qwen_diagnostic --help
"$P" -B -m experiments.leaf_qwen_diagnostic fixture --out "$OUT"
"$P" -B -m experiments.leaf_qwen_diagnostic validate --root "$OUT"
```

`fixture` creates invented metadata, pixels, tensors and text using the standard
library only. It performs zero model calls; its synthetic CPU/fake provenance is
not evidence of native compatibility. Generated CPU tests separately exercise
the unchanged runtime with fake processor/model delegates and existing torch/PIL.
That offline entry point has no install, run, native, model, snapshot, source or resume command.

Exit status: 0 complete and valid, 2 incomplete, 3 invalid/refused; argparse usage
errors are 2. Validation is read-only; it never repairs, overwrites or reruns.
The JSON summary compares supplied/received pixels, vision bytes, continuation
tokens, raw strings and parser labels in matched control pairs. Missing evidence
stays incomplete/null. There is no accuracy score or automatic causal diagnosis.

## Retention and boundaries

The API `observe(runtime, image, attempt=..., trial=...)` is for an already
authorized in-memory runtime, never a loader. Baseline delegates once and forwards
native references unchanged. It captures actual RGB384 at the processor boundary,
bounded token/mask/grid and full pixel tensor bytes, generation arguments/outputs,
continuation IDs, decode arguments and raw text. The frozen parser result is
separate. Canonical bit-preserving BF16 envelopes use no pickle or numeric cast.
The actual image-token ID is retained and the reader reconstructs its count.
Unsupported fields, representations or unresolved EOS/pad configuration refuse.

The six-source-cell control design is exercised only on invented metadata here:
original/canonical, uniform RGB128 gray/canonical, and two original-image cyclic
label orders, 24 scheduled attempts. Gray and order changes are never combined.
Alternating cases reverse trial order. No real candidate selection occurs.

Storage is local POSIX only, not NFS/FUSE/object storage. Exclusive destinations,
atomic no-replace files and fsync preserve append-only records with deduplicated
payloads. Retain 15 GiB free disk plus remaining output allowance. Caps: 96 MiB
total, 8 MiB/tensor, 256 KiB/JSON, 64 KiB/prompt, 32 KiB/raw response, 24 attempts,
16 events each; frozen context/output bounds remain 2048/32 tokens.

A failure stops the sequence. A durable generation-return marker distinguishes
returned output from an exception or unknown interrupted call. If persistence
itself fails, incomplete evidence cannot establish return; never infer permission
to retry. Records validate stage order, payloads, terminal bindings and controls.
Hashes detect inconsistency, not a coherent malicious rewrite or semantic error.
Temporary capture copies and CPU synchronization are not latency evidence.

Changed bytes/answers do not establish disease recognition; identical labels do
not prove vision was ignored. Gray inputs are out of distribution and six exposed
source examples cannot establish historical causality or generalization. The
existing negative result and specialist-only default are unchanged.

## Separate supervised control command — not permission to run

### Explicit future runtime setup and versioned refusal evidence

New execution requires **run schema 2** and produces **exit schema 2**.
Historical run1/exit1 records remain immutable, read-only, inspect-only evidence;
they cannot be dispatched by the corrected controller. Request, panel, approval,
journal and inventory stay schema 1. Future requests must bind the corrected
code bytes and obtain fresh independent authority; never edit old approvals.

The six-key software identity is the original five packages plus
`accelerate="1.12.0"`. The dependency gate checks distribution metadata after
authority/output-freshness validation but before driver inventory, output
creation, Torch/native preflight or model entry. The model worker repeats it.
The shared preflight still returns exactly its original five packages; the
wrapper compares that result with the five-key projection. Correct metadata is
not importability and not native readiness. There is no automatic installation.

These are **future installation forms only**, requiring separate authorized
operator/runtime setup. Here `P` is that separately approved runtime interpreter,
not an instruction to install into the Mac test environment:

```sh
"$P" -m pip install --index-url https://download.pytorch.org/whl/cu126 torch==2.11.0+cu126 torchvision==0.26.0+cu126
"$P" -m pip install -r experiments/leaf_qwen_diagnostic/requirements-native.txt
```

The direct requirements retain the approved environment and add Accelerate
1.12.0; they are not a complete transitive lock or compatibility certification.
Do not silently change indexes, quantize, add training/PEFT packages or remove
the fixed device map. No check/help/preparation command installs anything.

`first_refusal` in the new exit and independently retained live parent summary
is null or exactly `{source, stage, category}`. Source is assigned by the parent
from its owned I/O/model-worker channel, never supplied by the error frame.
Stages: authority, dependencies, native_preflight, runtime_load, journal_create,
attempt_capture, cleanup. In I/O, journal_create is coarse outer output initialization
and cleanup means outer logging/finalization; model runtime_load combines processor
and model work. These stages do not identify finer device/asset/weight substeps.

Categories are dependency_missing, dependency_version_mismatch,
dependency_probe_failed (only at dependencies), or operation_failed at the other
stages. Frames are closed canonical JSON capped at 256 bytes; no exception text,
traceback, path, model/image text or environment value is retained. Only the
first validated observed ordinary refusal is retained; cleanup cannot replace it.
An I/O refusal before output creation appears only in the independent parent
summary; no root is created merely to retain it. Complete exits require null.

Malformed/truncated frames, EOF, abrupt death, cancellation, deadlines and other
transport failures retain unknown/null detail, not a guessed operation cause.
A legacy minimal error frame also means unknown. Exit -9 alone still does not
prove OOM: owned cleanup may kill a lingering child. Existing stop reasons,
load/attempt accounting, cleanup deadlines and no retry/resume remain unchanged.

`native_control` is a separate opt-in engineering surface. Generated tests do not
establish native compatibility. No real panel, source/model access, CUDA execution,
rental, download, resource STOP, spending or transfer is authorized by this guide.
Do not invoke the native command until Main supplies the separate human-approved
host/resource packet and independent approval digest. Never create that approval
by hashing an approval-shaped file yourself.

Use the existing Python 3.11 interpreter (`P` above), with bytecode disabled. The
following are **future command forms**, not a instruction to select/run now.
The operator supplies absolute real paths `REQUEST`, `PANEL`, `RUN`, `APPROVAL`
and `OUT` from the accepted packet. `REQUEST` must be named `request.json` and
`PANEL` must be named `panel.json`, both siblings of `RUN`; no alternate search or
fallback is supported. `APPROVAL_SHA` comes independently from Main's decision,
not from the candidate approval itself. The root must be fresh and private.

```sh
export PYTHONDONTWRITEBYTECODE=1
"$P" -B -m experiments.leaf_qwen_diagnostic.native_control --help
"$P" -B -m experiments.leaf_qwen_diagnostic.native_control check --request "$REQUEST"
# Separate metadata action, only after explicit panel-preparation authorization:
"$P" -B -m experiments.leaf_qwen_diagnostic.native_control prepare-panel --request "$REQUEST" --out "$PANEL"
# Separate native/resource authority required; never part of check or preparation:
"$P" -B -m experiments.leaf_qwen_diagnostic.native_control run --manifest "$RUN" --approval "$APPROVAL" --expected-approval-sha256 "$APPROVAL_SHA"
"$P" -B -m experiments.leaf_qwen_diagnostic.native_control inspect --root "$OUT"
```

`check` reads only bounded authority/code metadata, prints no selected IDs and
does not select cases, import ML, probe CUDA or read pixels/snapshot files.
`prepare-panel` admits the pinned 580 train records/452 groups and freezes the
fixed six-cell/24-slot panel; it does not read images. Missing cells refuse.
Neither action implies native readiness. The exact records and fields are in
`control_authority.py`; unknown/duplicate keys and mismatched pins refuse.

The native dispatcher has no fake/factory/skip option. It checks exact source,
code, panel/manifest, model revision, host/GPU, software, snapshot receipt and
active approval interval. It uses one local pretrained CUDA:0/BF16/SDPA runtime
and exactly the observer; no warmup, baseline probe, fit, retry or resume. The
first operational error stops; a completed invalid parsed label is retained,
not retried or silently removed. No precision/device fallback or recipe repair.
The load counter counts dispatched load phases (including a failed preflight);
only a loaded acknowledgement followed by validated observations and cleanup
supports a completed run. Failed counters do not prove a model was loaded.

The parent supervises the native child even if CUDA blocks. Limits are 600 s
load/asset verification, 60 s each observed attempt, 30 s aggregate cleanup,
60 s finalization, 2400 s entire job including admission; later deadlines never
reset the total. It reserves cleanup/finalization before dispatch, drains capped
stdout/stderr and terminates/reaps only owned processes. Device/RSS telemetry is
sampled (24/32 GiB); inter-sample peaks remain unobserved. A kernel-stuck child
or missing telemetry yields unconfirmed cleanup, not successful completion.

The opt-in shared budget is **92 MiB journal + 4 MiB outer = 96 MiB**, checked
before writes, with final-record and temporary-publication headroom. The existing
offline journal default stays 96 MiB. Each stdout/stderr log is at most 1 MiB,
truncation is explicit, and 15 GiB free space remains reserved. No deletion of
unrelated files, broad archive or duplicate asset copy is part of this command.

After a separately authorized run, retain the bounded `journal/`, `control.json`,
`panel.json`, `approval.json`, logs, `exit.json` and `inventory.json`. Inventory
hashes all prior outputs and explicitly excludes itself. `inspect` validates
read-only with no repair; it cannot independently attest live exit. Preserve the
parent terminal summary through the approved operator channel and independently
confirm host/process exit and inventory before minimal copy-back to the Mac.
Verify 15 GiB Mac free space first; if blocked, preserve remote evidence and
report to Main, do not delete user files or start a second transfer. Stop only
the exact later-authorized instance after verified backup using its approved
deadline/STOP policy; no old rental approval is reusable. There is **no resume**.

Exit codes: 0 validated/complete, 2 operational partial (also argparse usage),
3 refused/invalid. Missing files after interruption remain missing. A completed
journal alone is insufficient: require exact authority, observed live exit,
confirmed cleanup and bounded complete output inventory. Six source cases/18
matched controls are exploratory; do not rank accuracy, claim significance or
infer that unchanged labels prove Qwen ignored vision.
