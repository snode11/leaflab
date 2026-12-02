# Flowers feature transfer — GPU and cost before training

27 October 2026 · Main · preparation only. Public prices inspected in the browser
at **08:18:59 UTC**. No rental, reservation, transfer, native run or paid action.
The price-research workspace was finished; the existing demo workspace was not
changed. Quotes are public advertised rates, not a reserved offer or availability
guarantee.

## Recommended machine

**One NVIDIA RTX 4090 (24 GB), at least 32 GB host RAM, 6–8 available CPU threads,
and 50 GB SSD/container disk.** Prefer non-interruptible/on-demand, a compatible
CUDA/PyTorch image and adequate CPU allocation over the cheapest advertised GPU.
64 GB RAM is fine if bundled at the same price; **128 GB RAM is unnecessary for
this design**. No multi-GPU, A100 or H100 is required. 100 GB disk is sufficient
but not needed for this bounded experiment; do not buy more storage for it.

This is an engineering recommendation, not a measured minimum. The retained
original 20-epoch study used one 24 GB RTX 4090 and 50 GB disk. Its twelve fits
took **3,227.403 seconds (53.79 minutes)** combined, with peak allocated training
memory around **602.2 MiB**. Allocation is not total GPU reservation or host RAM.
Its complete native worker, including extraction/timing/audit, took about
57m50s. [Measured methods](FLOWERS102_VIEW_TRANSFER_METHODS.md#7-runtime-and-resource-observations).

The new projection adds 442,368 training-only parameters, not a second large
model. The existing aligned feature cache avoids loading/running DINO during
the new fits. Ten views × batch 12 × 3×224×224 float32 is about 68.9 MiB of
input tensors per batch; source loaders use four workers. Read/decode/prefetch
and host contention may limit a small CNN, so extra GPU memory or arbitrary
RAM increases are not a speed guarantee. Native preflight must measure actual
step time, memory and loader behavior on the chosen host without changing batch,
precision, augmentation or the frozen recipe to chase utilization.

## Duration and budget

- **Fits:** 4 conditions × 3 seeds, 20 epochs / 1,700 updates per fit. This is
  20,400 updates, not the long R/A/N/C adaptive study. Original results remain
  immutable; fresh B/C controls are part of this new matched experiment.
- **Planning estimate:** approximately 1–1.5 hours for the fits, and **2–3 paid
  hours total** with setup, native checks, export and result verification.
  This is an estimate from the prior 4090 run, not a benchmark of new code.
- **Allowance:** up to 3 hours for native checks/training/verification/export
  plus 1 setup/transfer hour: **4 paid hours total** in the proposed plan.
  Concrete gate failures must stop before further fits, and any revised compute
  plan must be reported rather than silently expanding it.

| Published pricing basis | USD per GPU-hour | 2–3 hours compute | 4-hour compute allowance |
| --- | ---: | ---: | ---: |
| Runpod Community, RTX 4090 | $0.34 | $0.68–$1.02 | $1.36 |
| Vast RTX 4090 market median | $0.51 | $1.02–$1.53 | $2.04 |
| Runpod Secure, RTX 4090 | $0.89 | $1.78–$2.67 | $3.56 |

Sources: [Runpod official pricing](https://www.runpod.io/pricing), inspected in
both Community and Secure modes (4090 listing: 24 GB VRAM / 41 GB RAM / 6 vCPUs);
[Vast official live pricing](https://vast.ai/pricing). Vast also displayed a
$0.13/hour starting price, but this is **not** used for budgeting because the
host configuration, reliability and available offer were not selected.

Runpod lists container disk at $0.10/GB/month and running volume disk at the
same rate; idle volume disk is $0.20/GB/month. At 50 GB, four hours prorated over
30 days is about **$0.028** per such disk, before billing-specific details. Avoid
adding both disk types without need. Vast storage/transfer charges are host
specific and must be read from the exact offer. Transfer charges, tax, deposits
or minimum account top-ups are not included in GPU-hour multiplication.

**Practical target: approximately US$1–3 on Community/Vast, with a US$5 planning
envelope for the short run and incidental storage/transfer.** This is a proposed
budget, not user approval to spend or a promised total. Secure fallback costs
more. Recheck the exact all-in offer immediately before any later authorized
start; do not rent a poorer CPU/storage host simply to match the headline rate.

## Before spending and before calling it ready

Source/cache/image/initializer byte authentication and generated tests are now
complete; see the [preparation handoff](FLOWERS_FEATURE_TRANSFER_READINESS_20261027.md).
On a later authorized host, perform CUDA/source/numerical controls before fits;
never mark them passed from local generated fixtures. No fresh teacher extraction
is planned. If a required cached feature is missing, stop and revise the plan,
not silently download a teacher or regenerate it.

Only train/validation inputs are permitted; the official test remains outside
the development package. Keep one useful result copy with exact off-instance
readback. Release idle compute after verified export/copy and notification under
the user's existing stop policy; do not leave a rental running for app work,
paper writing or human review. No current instance has been selected or started.

**Affected rubric:** controlled methodology, technical implementation,
reproducibility, cost-aware experimental design. An estimate or internal AI
review is not evidence of better recognition, novelty or institutional approval.
