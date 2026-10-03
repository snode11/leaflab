# DINO follow-up: fixed, complete batch

This isolated package prepares the approved follow-up without changing the
completed DINO screen. Local preparation is not execution authorization.
Current verification is recorded in
`outputs/research_notes/2026-09-26_dino_followup_implementation.md`.

## What runs in the next approved GPU session

| Phase | Fixed scope |
|---|---|
| Engineering profile | Source-only full-batch B/R CUDA check, bounded before the queue |
| Additional source fits | 12: two new base seeds × three original folds × B/R |
| Final source fits | 6: three base seeds × B/R, each using the same 580 source images |
| Final-state seal | Authenticate all six final states before reading comparison pixels |
| Matched prediction | 6 complete streams on the same 940 leaf images |
| CPU engineering | Prespecified final R, twelve source-fitting images, two CPU threads |
| Evaluation/export | Three-seed source analysis, per-dataset comparison and selected-only archive |

B adapts DINO's last four blocks, final norm and classifier; R uses the same adaptation with
the fixed 0.001 L2-SP anchor. Both use the already accepted recipe. DINOv2 and
L2-SP are attributed prior methods, not newly invented algorithms.
Base seed20260926 retains its historical six fold fits; new bases20261026 and
20261126 add independent training seeds without base+fold collisions. No
architecture, crop, epoch, coefficient or best-checkpoint search is introduced.

The old six checkpoint files are not copied or rerun. Only their authenticated
small receipts/predictions are reused. All 138 exposed validation pixels stay
out of this batch. Leaf-only decisions, labels, groups and splits are unchanged.

## Entry points and safeguards

- `bundle`: small no-copy transfer inventory, verification and explicit fresh configuration.
- `runner` / `operator`: finite detached queue, bounded accounting, status and owned-process cleanup.
- `train`: seed-aware fold/final fitting, strict portable restore and sealed prediction.
- `profile` / `cpu`: bounded engineering measurements; neither selects models using target results.
- `evaluate`: paired whole-group, both-arm/all-seed bootstrap and per-source reporting.
- `export` / `backup`: closed selected membership and streamed verification without full extraction.

Use `python -m experiments.leaf_dino_followup.bundle --help` and the operator
guide below. The generated `resource-input.template.json` contains null limits
and `execution_authorized=false`; it deliberately cannot run. There is no
implicit current balance, rate, fresh spending allowance or rental start.

The queued CPU phase measures the **rental host's CPU**, not the laptop. The
same bounded CPU tool can later measure the selected model on the Mac after
verified backup; those measurements must be labelled separately.

## Interpretation and preservation

Primary source evidence is mean paired R−B group/cell E over three training
seeds, with seed variation separate from a conditional group bootstrap. There
are 580 source images, not 1,740 independent observations. Original uncertainty
is preserved and automatic promotion is always false.

PlantSeg39 is a same-source diagnostic. PlantCity842 and Imtiaz59 are previously
exposed exploratory transfer panels. Report them separately, not as one field
accuracy number. No new Qwen or paid API run is part of this package.

Return only the 18 new selected states, prediction/metric/receipt/provenance
records and required operator records. Do not return base weights, datasets,
environments, optimizers, caches or duplicate historical checkpoints. Check
incoming size and at least15GiB laptop headroom before transfer.

Binding design: `docs/superpowers/specs/2026-09-26-dino-followup-design.md`.
Run guide: `outputs/guides/2026-09-26_dino_followup_gpu_run.md`.
Monitoring guide: `outputs/guides/2026-09-26_dino_followup_monitor.md`.

Rubric impact: controlled implementation, evaluation and reproducibility.
Generated tests establish code contracts only; real CUDA/Linux behavior,
runtime, new accuracy and final-model laptop performance remain unmeasured
until a separately authorized run. No automatic spending or provider action.
