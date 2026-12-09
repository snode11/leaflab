"""Generate, schedule, and summarize the 10 EfficientNet-B0 G_modern (val_recal) validation runs.

Matrix: DINOv2 x {cub, aircraft} x 5 seeds (101, 211, 307, 401, 503) x G_modern (val_recal) = 10 jobs,
with optional paired validation summary against an EfficientNet-B0 E4 work directory.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import fcntl
from functools import partial
import json
from pathlib import Path
import signal
import subprocess
import sys
from time import sleep

import numpy as np

from experiments.ravd import evaluate, selection, train
from . import DATASETS, SEEDS
from .bn_diagnostic import read
from .bn_schedule import Journal, card_locks, utc
from .bnfix_checks import check_history
from .bnfix_schedule import interrupt_on_term, launch, schedule
from .bnfix_summary import sorted_predictions, verify_selected
from .effb0_e4_jobs import (EFFB0_BACKBONE, EFFB0_KD_WEIGHT, EFFB0_RESOLUTION, EffB0Job,
                            _add_source_args, _assert_safe_dir, _modern_base_fields,
                            checked_config as _effb0_checked_config, load_dataset_paths,
                            load_jobs as load_effb0_e4_jobs)
from .jobs_c import MODERN_EPOCHS, MODERN_RECIPE
from .stats_common import (align_dataset, bootstrap_dataset_pairs, dataset_rng_seeds,
                           format_contrast_table, load_run_prediction, summarize_contrast)

SCHEMA = "ravd_effb0_gmodern_recal_v1"
STOP_WAIT_SECONDS = 90
N_BOOT = 20_000

G_VAL_RECAL = "G_modern/val_recal"
G_VAL_RECAL_RAW = "G_modern/val_recal/raw"
G_RAW = "G_modern/raw"
UNIFORM = "region_uniform/val_recal"
CROP_RECAL = "crop_replay/val_recal"
CROP_BATCH = "crop_replay/crop_bn_batch"

ALIGNED_PAIRS = (
    (UNIFORM, G_VAL_RECAL),
    (CROP_BATCH, G_VAL_RECAL),
    (CROP_RECAL, G_VAL_RECAL),
    (G_VAL_RECAL, G_RAW),
    (G_VAL_RECAL, G_VAL_RECAL_RAW),
)
PRIMARY_PAIRS = {(UNIFORM, G_VAL_RECAL)}


def matrix() -> list[EffB0Job]:
    return [
        EffB0Job(dataset, "G_modern", "A", "val_recal", seed)
        for dataset in DATASETS
        for seed in SEEDS
    ]


def config_for(job: EffB0Job, ds_paths: dict[str, str], output_dir: str) -> dict:
    if (job.arm, job.method, job.group) != ("G_modern", "A", "val_recal"):
        raise ValueError(f"unexpected job for EffB0 G_modern val_recal: {job}")
    _assert_safe_dir(output_dir)
    cfg = _modern_base_fields(job.dataset, ds_paths, seed=job.seed, run_name=job.run_name, output_dir=output_dir)
    cfg.update(
        method="A",
        method_params={"kd_weight": EFFB0_KD_WEIGHT},
        coef_a=0,
        val_bn_recal=True,
        selection_source="recal",
    )
    return train.validate_config(cfg)


def generate(paths: dict[str, dict[str, str]], output: Path, *, runs_dir: str) -> Path:
    _assert_safe_dir(runs_dir)
    output = output.resolve()
    files: dict[str, object] = {}
    jobs = []
    for job in matrix():
        cfg = config_for(job, paths[job.dataset], runs_dir)
        files[job.run_name + ".json"] = cfg
        jobs.append({
            "run_name": job.run_name,
            "group": job.group,
            "dataset": job.dataset,
            "arm": job.arm,
            "method": job.method,
            "seed": job.seed,
            "config": job.run_name + ".json",
            "student_backbone": EFFB0_BACKBONE,
            "input_resolution": EFFB0_RESOLUTION,
        })
    files["manifest.json"] = {
        "schema": SCHEMA,
        "student_backbone": EFFB0_BACKBONE,
        "input_resolution": EFFB0_RESOLUTION,
        "epochs": MODERN_EPOCHS,
        "jobs": jobs,
    }
    selection._publish(output, files)
    return output / "manifest.json"


def load_jobs(manifest: Path) -> list[dict]:
    data = read(manifest)
    if data.get("schema") != SCHEMA:
        raise ValueError(f"expected manifest schema {SCHEMA!r}, got {data.get('schema')!r}")
    rows = data["jobs"]
    expected = {job.run_name: job for job in matrix()}
    if len(rows) != len(expected) or {r["run_name"] for r in rows} != expected.keys():
        raise ValueError(f"expected the complete {len(expected)}-run EffB0 G_modern val_recal matrix, got {len(rows)}")
    for row in rows:
        job = expected[row["run_name"]]
        if (row["group"], row["dataset"], row["arm"], row["method"], row["seed"], row["config"],
                row["student_backbone"], row["input_resolution"]) != (
                job.group, job.dataset, job.arm, job.method, job.seed, job.run_name + ".json",
                EFFB0_BACKBONE, EFFB0_RESOLUTION):
            raise ValueError(f"incorrect EffB0 G_modern val_recal manifest entry for {job.run_name}")
    return rows


def checked_config(manifest: Path, row: dict) -> dict:
    cfg = _effb0_checked_config(manifest, row)
    if (cfg["method"], cfg.get("coef_a"), cfg.get("selection_source"), cfg.get("val_bn_recal"),
            cfg.get("recipe")) != ("A", 0, "recal", True, MODERN_RECIPE):
        raise ValueError(f"config is not EffB0 G_modern val_recal: {row['run_name']}")
    return cfg


def _prepare_inputs(manifest: Path, work: Path, rows: list[dict]) -> None:
    configs = work / "configs"
    configs.mkdir(exist_ok=True)
    for row in rows:
        cfg = checked_config(manifest, row)
        evaluate.write_json(configs / row["config"], cfg)
    evaluate.write_json(configs / "manifest.json", {**read(manifest), "jobs": rows})


def _verify_inputs(work: Path, rows: list[dict]) -> None:
    manifest = work / "configs" / "manifest.json"
    if read(manifest)["jobs"] != rows:
        raise ValueError("prepared manifest differs from requested EffB0 G_modern val_recal jobs")
    for row in rows:
        checked_config(manifest, row)


def run_scheduler(manifest: Path, work: Path, locks: Path, *,
                  workers: int = 4, eval_workers: int = 8, max_per_card: int = 2,
                  resume: bool = False) -> int:
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    journal = Journal(work)
    with interrupt_on_term(), (work / ".schedule.lock").open("a+") as instance:
        fcntl.flock(instance, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not resume and any((work / p).exists() for p in ("events.jsonl", "runs", "complete.json", "STOP.json")):
            raise ValueError("use a fresh scheduling directory")
        try:
            if resume and (work / "STOP.json").exists():
                (work / "STOP.json").rename(work / f"STOP.{utc()}.json")
            rows = load_jobs(manifest)
            (work / "logs").mkdir(exist_ok=True)
            lock_fds: list[int] = []
            with card_locks(locks, journal, lock_fds) as devices:
                start = partial(launch, lock_fds=tuple(lock_fds))
                if resume:
                    _verify_inputs(work, rows)
                    if (work / "complete.json").exists():
                        return 0
                else:
                    _prepare_inputs(manifest, work, rows)
                journal.event("scheduler", workers=workers, eval_workers=eval_workers,
                              max_per_card=max_per_card, resume=resume, matrix="effb0_gmodern_recal")
                counts = schedule(rows, work, devices, workers, journal, eval_workers=eval_workers,
                                  max_per_card=max_per_card, resume=resume, start=start)
                if not counts["completed"]:
                    raise RuntimeError("all runs failed; see failed.json")
                evaluate.write_json(work / "complete.json", {"utc": utc(), **counts})
        except BaseException as exc:
            journal.stop(reason=str(exc) or type(exc).__name__)
            raise
    return 0


def supervise(manifest: Path, work: Path, locks: Path, *,
              workers: int = 4, eval_workers: int = 8, max_per_card: int = 2,
              resume: bool = False) -> int:
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    complete = work / "complete.json"
    journal = Journal(work)
    command = [
        sys.executable, "-m", "analysis.ravd_replay.effb0_gmodern_recal", "schedule",
        str(manifest), str(work), str(locks),
        "--workers", str(workers), "--eval-workers", str(eval_workers),
        "--max-per-card", str(max_per_card),
    ]
    resume_flag = resume or any((work / f).exists() for f in ("events.jsonl", "STOP.json", "runs"))
    stopping = False
    child = None
    forwarded = False

    def forward_term():
        nonlocal forwarded
        if child is not None and not forwarded:
            forwarded = True
            child.terminate()

    def terminate(signum, frame):
        nonlocal stopping
        stopping = True
        forward_term()

    previous = signal.signal(signal.SIGTERM, terminate)
    rc = 1
    try:
        for attempt in range(6):
            if complete.is_file():
                return 0
            if attempt:
                for _ in range(60):
                    sleep(1)
                    if stopping:
                        return 128 + signal.SIGTERM
                    if complete.is_file():
                        return 0
                journal.event("supervisor_restart", attempt=attempt, returncode=rc)
            if stopping:
                return 128 + signal.SIGTERM
            forwarded = False
            child = subprocess.Popen(command + (["--resume"] if resume_flag or attempt else []))
            if stopping:
                forward_term()
            stop_waited = 0
            while True:
                try:
                    rc = child.wait(timeout=1)
                    break
                except subprocess.TimeoutExpired:
                    if stopping:
                        forward_term()
                        stop_waited += 1
                        if stop_waited >= STOP_WAIT_SECONDS:
                            return 128 + signal.SIGTERM
            child = None
            if stopping:
                return 128 + signal.SIGTERM
        return 0 if complete.is_file() else (rc if rc > 0 else 1)
    finally:
        signal.signal(signal.SIGTERM, previous)


def _load_e4_reference(e4_work: Path, inputs: dict, errors: list[str]) -> None:
    manifest = e4_work / "configs" / "manifest.json"
    try:
        rows = load_effb0_e4_jobs(manifest)
    except Exception as exc:
        errors.append(f"EffB0 E4 参考清单：{exc}")
        return
    for row in rows:
        name, ds, arm, group, seed = (row[k] for k in ("run_name", "dataset", "arm", "group", "seed"))
        directory = e4_work / "runs" / name
        try:
            cfg = _effb0_checked_config(manifest, row)
            if read(directory / "config.json") != cfg:
                raise ValueError("参考作业配置与清单不符")
            pred, record, _ = load_run_prediction(
                directory, expected_run_name=name, expected_dataset=ds,
                expected_seed=seed, max_epoch=MODERN_EPOCHS,
            )
            if record["config_sha256"] != train.config_sha256(cfg):
                raise ValueError("参考作业记录与配置不符")
            inputs[ds][f"{arm}/{group}"][seed] = pred
        except Exception as exc:
            errors.append(f"参考作业 {name}：{exc}")


def summarize(work: Path, *, effb0_e4_work: Path | None = None, device: str | None = None,
              workers: int = 4, data_paths: dict | None = None, n_boot: int = N_BOOT) -> dict:
    manifest = work / "configs" / "manifest.json"
    errors: list[str] = []
    jobs: list[dict] = []
    counts = {"selected": 0, "total": 0}
    inputs = {ds: defaultdict(dict) for ds in DATASETS}
    contrasts = {}
    distributions = defaultdict(dict)
    seeds = dataset_rng_seeds()
    try:
        rows = load_jobs(manifest)
    except Exception as exc:
        errors.append(f"作业清单：{exc}")
        rows = []
    counts["total"] = len(rows)

    for row in rows:
        name, ds, seed = row["run_name"], row["dataset"], row["seed"]
        directory = work / "runs" / name
        try:
            cfg = checked_config(manifest, row)
            if read(directory / "config.json") != cfg:
                raise ValueError("训练配置与作业清单不同")
            pred, record, _ = load_run_prediction(
                directory, expected_run_name=name, expected_dataset=ds,
                expected_seed=seed, max_epoch=MODERN_EPOCHS,
            )
            if record["config_sha256"] != train.config_sha256(cfg):
                raise ValueError("训练记录与配置不同")
            history = read(directory / "history.json")
            check_history(history, MODERN_EPOCHS)
            best = max(history, key=lambda h: h["val_metrics"]["macro_recall"])
            best_raw = max(history, key=lambda h: h["val_metrics_raw"]["macro_recall"])
            epoch = best["epoch"]
            if record["selected_epoch"] != epoch:
                raise ValueError("选中轮次与 val_recal 首个最佳轮次不同")

            inputs[ds][G_VAL_RECAL][seed] = pred
            inputs[ds][G_VAL_RECAL_RAW][seed] = sorted_predictions(directory / "val_predictions_selected_raw.npz")
            distributions[ds][seed] = epoch
            if device is not None:
                verify_selected(directory, cfg, epoch, best["val_metrics"], device, workers, data_paths or {})
                counts["selected"] += 1
            jobs.append({
                "run_name": name,
                "dataset": ds,
                "seed": seed,
                "selected_epoch": epoch,
                "raw_best_epoch": best_raw["epoch"],
                "raw_macro_recall_pct": best["val_metrics_raw"]["macro_recall"] * 100.0,
                "recal_macro_recall_pct": best["val_metrics"]["macro_recall"] * 100.0,
                "raw_nll": best["val_metrics_raw"]["nll"],
                "recal_nll": best["val_metrics"]["nll"],
            })
        except Exception as exc:
            errors.append(f"{name}：{exc}")

    if effb0_e4_work is not None:
        _load_e4_reference(effb0_e4_work, inputs, errors)

    pairs = ALIGNED_PAIRS if effb0_e4_work is not None else ((G_VAL_RECAL, G_VAL_RECAL_RAW),)
    if not errors:
        for ds in DATASETS:
            keys = sorted({k for pair in pairs for k in pair})
            aligned = align_dataset({k: inputs[ds][k] for k in keys}, ds)
            ps, draws = bootstrap_dataset_pairs(aligned, pairs, dataset_seed=seeds[ds], n_boot=n_boot)
            contrasts[ds] = {
                f"{a} − {b}": summarize_contrast(
                    ps[a, b], draws[a, b],
                    level="主要" if (a, b) in PRIMARY_PAIRS else "辅助",
                )
                for a, b in pairs
            }
    return {
        "schema": SCHEMA,
        "passed": not errors,
        "errors": errors,
        "acceptance": counts,
        "effb0_e4_work": str(effb0_e4_work) if effb0_e4_work is not None else None,
        "n_boot": n_boot,
        "jobs": jobs,
        "contrasts": contrasts,
        "epoch_distributions": {ds: {str(k): v for k, v in sorted(distributions[ds].items())} for ds in DATASETS},
    }


def _render_report(result: dict) -> str:
    lines = ["# EfficientNet-B0 G_modern (val_recal) 统一选轮验证结果", ""]
    if not result["passed"]:
        lines.append("## 未通过验收")
        lines.append("")
        for err in result["errors"]:
            lines.append(f"- {err}")
        return "\n".join(lines) + "\n"
    for ds in DATASETS:
        lines.extend([f"## {ds}", "", *format_contrast_table(result["contrasts"][ds], include_flips=False), ""])
    lines.extend([
        "## 逐作业验证指标",
        "",
        "| 作业 | 选轮 (val_recal) | 原始最佳轮 | 同轮 raw (%) | 同轮 recal (%) | raw NLL | recal NLL |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for job in result["jobs"]:
        lines.append(
            f"| {job['run_name']} | {job['selected_epoch']} | {job['raw_best_epoch']} | "
            f"{job['raw_macro_recall_pct']:.3f} | {job['recal_macro_recall_pct']:.3f} | "
            f"{job['raw_nll']:.6f} | {job['recal_nll']:.6f} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="generate the 10 EffB0 G_modern val_recal configs + manifest.json")
    _add_source_args(p_gen)
    p_gen.add_argument("--out", type=Path, required=True)
    p_gen.add_argument("--runs-dir", required=True)

    p_sch = sub.add_parser("schedule", help="run the 10 jobs on 4x L40 with flock locks")
    p_sch.add_argument("manifest", type=Path)
    p_sch.add_argument("work", type=Path)
    p_sch.add_argument("locks", type=Path)
    p_sch.add_argument("--workers", type=int, default=4)
    p_sch.add_argument("--eval-workers", type=int, default=8)
    p_sch.add_argument("--max-per-card", type=int, default=2)
    p_sch.add_argument("--resume", action="store_true")
    p_sch.add_argument("--supervise", action="store_true")

    p_sum = sub.add_parser("summarize", help="audit the 10 runs and compute aligned validation contrasts")
    p_sum.add_argument("work", type=Path)
    p_sum.add_argument("--effb0-e4-work", type=Path, help="existing 40-run EffB0 E4 work directory for aligned contrasts")
    p_sum.add_argument("--out", type=Path, help="directory for contrasts.json and REPORT.md (default: work)")
    p_sum.add_argument("--device", help="verify selected.pt predictions on this device (e.g. cuda:0)")
    p_sum.add_argument("--workers", type=int, default=4)
    p_sum.add_argument("--n-boot", type=int, default=N_BOOT)

    args = parser.parse_args(argv)
    if args.command == "generate":
        paths = load_dataset_paths(templates_dir=args.templates, spec_path=args.spec,
                                   chern_defaults=args.chern_defaults)
        print(generate(paths, args.out, runs_dir=args.runs_dir))
        return 0
    if args.command == "schedule":
        fn = supervise if args.supervise else run_scheduler
        return fn(args.manifest, args.work, args.locks, workers=args.workers,
                  eval_workers=args.eval_workers, max_per_card=args.max_per_card, resume=args.resume)
    out = (args.out or args.work).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = summarize(args.work.resolve(), effb0_e4_work=args.effb0_e4_work.resolve() if args.effb0_e4_work else None,
                       device=args.device, workers=args.workers, n_boot=args.n_boot)
    evaluate.write_json(out / "contrasts.json", result)
    with evaluate.atomic_output(out / "REPORT.md") as stream:
        stream.write(_render_report(result).encode("utf-8"))
    print(json.dumps({"passed": result["passed"], "errors": result["errors"],
                      "selected_verified": result["acceptance"]}, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
