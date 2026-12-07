"""Version A (releases/e40ca15) job generation, ViT hard calibration check, and Section 5.3 reuse audit.

Generates configs and queues for:
- E1 (diag_R1): DINOv2 x {cub, aircraft} x 5 seeds crop_replay_vfixed (10 jobs), copied from D2 crop_replay.
- Baseline rerun checks (diag_R1): {dinov2, vitb16} x {cub, aircraft} x seed 101 crop_replay (4 jobs).
- E2 (diag_R2): ViT-B/16 x {cub, aircraft} x 5 seeds crop_replay_hard (10 jobs), copied from D3 ViT crop_replay,
  plus 2 calibration commands and explicit pairing check against existing ViT crop_replay calibrations.
- Fallback (60 jobs): same-batch rerun of all paired baseline endpoints on Version A if any Section 5.3
  cross-batch reuse condition fails.

Never modifies releases/e40ca15 and refuses any output_dir inside step4_main / step4_mechanism.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import shlex
from typing import NamedTuple

import numpy as np

from experiments.ravd import selection, single_diag as diag, single_stats as stats, single_step3_jobs as step3
from experiments.ravd import single_training, train
from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.single_dev_jobs import read

from . import DATASETS, FORBIDDEN_RUN_DIRS, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE, TEACHERS
from .stats_common import load_run_prediction

RERUN_SEED = 101
REUSE_PROB_ATOL = 1e-6

E1_ALLOWED_DIFFS = frozenset(("method", "run_name", "output_dir"))
RERUN_ALLOWED_DIFFS = frozenset(("run_name", "output_dir"))
E2_ALLOWED_TOP_DIFFS = frozenset(("method_params", "coef_a", "gradient_scale_path", "run_name", "output_dir"))
E2_ALLOWED_PARAM_DIFFS = frozenset(("replay_target",))

SHARED_INPUT_KEYS = (
    "manifest_path",
    "teacher_global_cache",
    "teacher_view_cache",
    "formal_head_path",
    "weight_table_path",
    "pretrained_state_path",
    "teacher_global_cache_sidecar",
    "teacher_view_cache_sidecar",
)


class JobA(NamedTuple):
    group: str      # "R1" or "R2" (or "R1_fallback" / "R2_fallback")
    kind: str       # "e1", "rerun", "e2", "fallback"
    dataset: str
    teacher: str
    row: str
    seed: int
    source_group: str
    source_row: str

    @property
    def tag(self) -> str:
        return f"{self.dataset}_{self.teacher}_{STUDENT}"

    @property
    def source_name(self) -> str:
        return f"diag_{self.source_group}_{self.tag}_{self.source_row}_s{self.seed}"

    @property
    def run_name(self) -> str:
        return f"diag_{self.group}_{self.tag}_{self.row}_s{self.seed}"


def e1_jobs() -> list[JobA]:
    return [
        JobA("R1", "e1", dataset, "dinov2", "crop_replay_vfixed", seed, "D2", "crop_replay")
        for dataset in DATASETS for seed in SEEDS
    ]


def rerun_jobs() -> list[JobA]:
    out = []
    for teacher in TEACHERS:
        source_group = "D2" if teacher == "dinov2" else "D3"
        for dataset in DATASETS:
            out.append(JobA("R1", "rerun", dataset, teacher, "crop_replay_rerun",
                            RERUN_SEED, source_group, "crop_replay"))
    return out


def e2_jobs() -> list[JobA]:
    return [
        JobA("R2", "e2", dataset, "vitb16", "crop_replay_hard", seed, "D3", "crop_replay")
        for dataset in DATASETS for seed in SEEDS
    ]


def fallback_jobs() -> list[JobA]:
    """All 60 paired baseline endpoints to rerun on Version A if Section 5.3 reuse check fails."""
    out = []
    # Both teachers: crop_replay and G (40 jobs)
    for teacher in TEACHERS:
        replay_src = "D2" if teacher == "dinov2" else "D3"
        for dataset in DATASETS:
            for seed in SEEDS:
                out.append(JobA("R1_fallback", "fallback", dataset, teacher, "crop_replay",
                                seed, replay_src, "crop_replay"))
                out.append(JobA("R1_fallback", "fallback", dataset, teacher, "G",
                                seed, "D1", "G"))
    # DINOv2 only: crop_replay_overview and crop_replay_hard (20 jobs)
    for row in ("crop_replay_overview", "crop_replay_hard"):
        for dataset in DATASETS:
            for seed in SEEDS:
                out.append(JobA("R1_fallback", "fallback", dataset, "dinov2", row,
                                seed, "D2", row))
    return out


def _assert_safe_output_dir(path: str | Path) -> None:
    parts = set(Path(path).parts)
    forbidden = parts & FORBIDDEN_RUN_DIRS
    if forbidden:
        raise ValueError(f"refusing to write exploratory jobs into v4 directory: {sorted(forbidden)}")


def _load_template(d1_d3_configs_dir: Path, run_name: str) -> dict:
    path = Path(d1_d3_configs_dir) / f"{run_name}.json"
    if not path.is_file():
        raise ValueError(f"missing D1–D3 template config: {path}")
    cfg = read(path)
    if cfg.get("run_name") != run_name:
        raise ValueError(f"template run_name mismatch in {path}: expected {run_name}, got {cfg.get('run_name')}")
    return cfg


def _validate_base_template(cfg: dict, job: JobA) -> None:
    expected_method = "A" if job.source_row == "G" else "crop_replay"
    if (cfg["method"] != expected_method or cfg["dataset"] != job.dataset or cfg["seed"] != job.seed
            or cfg["student_backbone"] != STUDENT_BACKBONE or cfg["input_resolution"] != RESOLUTION
            or cfg["epochs"] != 20 or cfg["selection_metric"] != "macro_recall"
            or "recipe" in cfg or train.WALL_CLOCK_LIMIT in cfg
            or cfg["method_params"].get("kd_weight", 0.25) != 0.25):
        raise ValueError(f"incompatible D1–D3 template for {job.run_name}: {job.source_name}")
    if job.kind == "e2":
        # Section 5.2: E2 must copy from D3 ViT crop_replay, never from step-3 weak-teacher templates.
        if (not job.source_name.startswith("diag_D3_") or "edge_targets_path" in cfg
                or "rank_gradient_scale_path" in cfg
                or cfg["method_params"] != {"kd_weight": 0.25, "scale_multiplier": 0.25}):
            raise ValueError(f"E2 template must be a clean D3 ViT crop_replay config: {job.source_name}")
    elif job.kind in ("e1", "rerun"):
        if cfg["method_params"] != {"kd_weight": 0.25, "scale_multiplier": 0.25}:
            raise ValueError(f"unexpected method_params in replay template {job.source_name}")


def check_vit_hard_calibration(hard_cal: dict, ref_cal: dict, *, batch_size: int = 12,
                               dataset: str = "") -> None:
    """Explicitly verify Section 5.2 pairing between ViT crop_replay_hard and ViT crop_replay calibrations."""
    tag = f"vitb16/{dataset}" if dataset else "vitb16"
    if (hard_cal.get("method") != "crop_replay"
            or diag.replay_variant(hard_cal) != "crop_replay_hard"
            or ref_cal.get("method") != "crop_replay"
            or diag.replay_variant(ref_cal) != "crop_replay"):
        raise ValueError(f"{tag}: unexpected method or replay variant in ViT calibration")
    if (hard_cal.get("seed") != 17 or ref_cal.get("seed") != 17
            or len(hard_cal.get("image_ids", ())) != 8
            or any(len(batch) != batch_size for batch in hard_cal["image_ids"])):
        raise ValueError(f"{tag}: ViT hard calibration requires seed 17 and 8 full batches of size {batch_size}")
    for key in ("initial_state_sha256", "image_ids", "kd_weight", "scale_inputs", "target_sha256"):
        if hard_cal.get(key) != ref_cal.get(key):
            raise ValueError(f"{tag}: unpaired ViT hard calibration ({key} differs from crop_replay calibration)")
    ratio = hard_cal.get("ratio")
    if type(ratio) not in (int, float) or not np.isfinite(ratio) or ratio <= 0:
        raise ValueError(f"{tag}: invalid positive calibration ratio in ViT hard calibration")


class SpecA:
    """Spec for Version A (E1, 4 baseline reruns, E2, and optional fallback) job generation.

    Spec JSON fields (paths relative to the spec JSON unless absolute):
    - ``d1_d3_configs``: directory containing ``diag_D1_*.json``, ``diag_D2_*.json``, ``diag_D3_*.json``
    - ``work``: output directory for generated configs and queues
    - ``runs``: server (or test) run root where ``diag_R1`` and ``diag_R2`` will be written
    - ``vit_g_configs``: ``{"cub": "...", "aircraft": "..."}`` (used by ``prepare`` for calibration commands)
    - ``vit_crop_replay_scales``: ``{"cub": "...", "aircraft": "..."}`` (existing ViT ``crop_replay.json``)
    - ``vit_hard_scales``: ``{"cub": "...", "aircraft": "..."}`` (target path for new ViT ``crop_replay_hard.json``;
      can also provide ``vit_hard_scales_local`` when generating server-path configs locally on Mac)
    """

    def __init__(self, path: Path):
        path = Path(path).resolve()
        raw = read(path)
        base = path.parent
        self.base = base
        self.d1_d3_configs = (base / raw["d1_d3_configs"]).resolve()
        self.work = (base / raw["work"]).resolve()
        # Keep runs as configured string (may be a server path like /home/ET/... when generated locally).
        self.runs = str(raw["runs"])
        if not Path(self.runs).is_absolute():
            self.runs = str((base / self.runs).resolve())
        _assert_safe_output_dir(self.runs)
        self.vit_g_configs = {d: str(raw["vit_g_configs"][d]) for d in DATASETS}
        self.vit_crop_replay_scales = {d: str(raw["vit_crop_replay_scales"][d]) for d in DATASETS}
        self.vit_hard_scales = {d: str(raw["vit_hard_scales"][d]) for d in DATASETS}
        local_hard = raw.get("vit_hard_scales_local", {})
        local_ref = raw.get("vit_crop_replay_scales_local", {})
        self.vit_hard_scales_local = {
            d: (base / local_hard[d]).resolve() if d in local_hard else (base / self.vit_hard_scales[d]).resolve()
            for d in DATASETS
        }
        self.vit_crop_replay_scales_local = {
            d: (base / local_ref[d]).resolve() if d in local_ref else (base / self.vit_crop_replay_scales[d]).resolve()
            for d in DATASETS
        }


def prepare_e2(spec: SpecA) -> dict:
    """Return missing ViT hard calibration files and exact calibration commands."""
    missing = {}
    for dataset in DATASETS:
        local_path = spec.vit_hard_scales_local[dataset]
        if local_path.is_file():
            continue
        template = _load_template(spec.d1_d3_configs, f"diag_D3_{dataset}_vitb16_{STUDENT}_crop_replay_s{RERUN_SEED}")
        out_path = spec.vit_hard_scales[dataset]
        cmd = shlex.join([
            "python", "-m", "experiments.ravd.single_training",
            "--base", spec.vit_g_configs[dataset],
            "--method", "crop_replay",
            "--replay-target", "hard",
            "--targets", template["region_targets_path"],
            "--out", out_path,
        ])
        missing[f"{dataset}_vitb16_{STUDENT}"] = {
            "file": out_path,
            "local_check_path": str(local_path),
            "command": cmd,
        }
    return missing


def build_job_config(spec: SpecA, job: JobA, *, vit_hard_ratios: dict[str, float] | None = None) -> dict:
    template = _load_template(spec.d1_d3_configs, job.source_name)
    _validate_base_template(template, job)
    cfg = copy.deepcopy(template)
    out_dir = str(Path(spec.runs) / f"diag_{job.group}")
    _assert_safe_output_dir(out_dir)

    if job.kind == "e1":
        cfg["method"] = "crop_replay_vfixed"
    elif job.kind == "e2":
        if vit_hard_ratios is None or job.dataset not in vit_hard_ratios:
            raise ValueError(f"missing ViT hard calibration ratio for {job.dataset}")
        cfg["method_params"]["replay_target"] = "hard"
        cfg["coef_a"] = 0.25 * vit_hard_ratios[job.dataset]
        cfg["gradient_scale_path"] = spec.vit_hard_scales[job.dataset]
    elif job.kind in ("rerun", "fallback"):
        pass
    else:
        raise ValueError(f"unknown job kind {job.kind!r}")

    cfg["run_name"] = job.run_name
    cfg["output_dir"] = out_dir
    return train.validate_config(cfg)


def verify_config_diff(new_cfg: dict, base_cfg: dict, kind: str) -> list[str]:
    """Check Section 5.3 rule 2: only the exact permitted fields differ from the D1–D3 template."""
    errors = []
    all_keys = set(new_cfg) | set(base_cfg)
    if kind == "e1":
        allowed = E1_ALLOWED_DIFFS
    elif kind in ("rerun", "fallback"):
        allowed = RERUN_ALLOWED_DIFFS
    elif kind == "e2":
        allowed = E2_ALLOWED_TOP_DIFFS
    else:
        raise ValueError(f"unknown kind {kind!r}")

    for key in sorted(all_keys):
        if new_cfg.get(key) == base_cfg.get(key):
            continue
        if key not in allowed:
            errors.append(f"disallowed config diff on field {key!r}")
            continue
        if kind == "e2" and key == "method_params":
            p_new = new_cfg.get("method_params", {})
            p_base = base_cfg.get("method_params", {})
            for pk in sorted(set(p_new) | set(p_base)):
                if p_new.get(pk) != p_base.get(pk) and pk not in E2_ALLOWED_PARAM_DIFFS:
                    errors.append(f"disallowed method_params diff on {pk!r}")
    return errors


def _make_queue(queue_name: str, configs: list[dict], *, per_gpu: int = 2) -> dict:
    return {
        "schema": "ravd_job_queue_v1",
        "queue_name": queue_name,
        "gpus": [0, 1, 2, 3],
        "per_gpu": per_gpu,
        "num_workers": 4,
        "gpu_hour_budget": float("inf") if False else 1.7976931348623157e+308,
        "jobs": [{"config": cfg["run_name"] + ".json"} for cfg in configs],
    }


def write_jobs(spec: SpecA, *, include_e1: bool = True, include_e2: bool = True,
               queues: bool = False, check_local_calibrations: bool = True) -> dict:
    """Write E1 + 4 baseline reruns (diag_R1) and/or E2 (diag_R2) configs and optional queues."""
    vit_hard_ratios: dict[str, float] = {}
    if include_e2:
        absent = prepare_e2(spec)
        if absent:
            raise ValueError("missing ViT hard calibrations (run prepare first):\n" +
                             "\n".join(item["file"] for item in absent.values()))
        for dataset in DATASETS:
            hard_cal = read(spec.vit_hard_scales_local[dataset])
            ref_cal = read(spec.vit_crop_replay_scales_local[dataset])
            tpl = _load_template(spec.d1_d3_configs, f"diag_D3_{dataset}_vitb16_{STUDENT}_crop_replay_s{RERUN_SEED}")
            check_vit_hard_calibration(hard_cal, ref_cal, batch_size=tpl["batch_size"], dataset=dataset)
            vit_hard_ratios[dataset] = float(hard_cal["ratio"])

    jobs_to_build: list[JobA] = []
    if include_e1:
        jobs_to_build.extend(e1_jobs())
        jobs_to_build.extend(rerun_jobs())
    if include_e2:
        jobs_to_build.extend(e2_jobs())

    groups: dict[str, list[dict]] = {}
    artifacts: dict[str, object] = {}
    checked: set[str] = set()
    for job in jobs_to_build:
        base_cfg = _load_template(spec.d1_d3_configs, job.source_name)
        cfg = build_job_config(spec, job, vit_hard_ratios=vit_hard_ratios)
        diff_errors = verify_config_diff(cfg, base_cfg, job.kind)
        if diff_errors:
            raise ValueError(f"{job.run_name}: {'; '.join(diff_errors)}")
        if check_local_calibrations:
            sig = json.dumps({k: v for k, v in cfg.items() if k not in ("seed", "output_dir", "run_name")},
                             sort_keys=True)
            if sig not in checked and Path(cfg["gradient_scale_path"]).is_file():
                single_training.check_calibrations(cfg)
                checked.add(sig)
        name = cfg["run_name"] + ".json"
        if name in artifacts:
            raise ValueError(f"duplicate config {name}")
        artifacts[name] = cfg
        groups.setdefault(job.group, []).append(cfg)

    config_names = list(artifacts)
    artifacts["replay_a_job_configs.json"] = [str(spec.work / name) for name in config_names]
    if queues:
        for group, cfgs in groups.items():
            qname = f"diag_{group}_replay"
            artifacts[qname + ".queue.json"] = _make_queue(qname, cfgs, per_gpu=2)

    selection._publish(spec.work, artifacts)
    return {group: len(cfgs) for group, cfgs in groups.items()}


def write_fallback_jobs(spec: SpecA, *, queues: bool = False) -> dict:
    """Write the 60 same-batch Version A baseline rerun configs (Section 5.3 fallback)."""
    all_jobs = fallback_jobs()
    if len(all_jobs) != 60:
        raise ValueError(f"expected 60 fallback jobs, got {len(all_jobs)}")
    artifacts: dict[str, object] = {}
    replay_cfgs, single_cfgs = [], []
    for job in all_jobs:
        base_cfg = _load_template(spec.d1_d3_configs, job.source_name)
        cfg = build_job_config(spec, job)
        diff_errors = verify_config_diff(cfg, base_cfg, "fallback")
        if diff_errors:
            raise ValueError(f"{job.run_name}: {'; '.join(diff_errors)}")
        name = cfg["run_name"] + ".json"
        artifacts[name] = cfg
        if cfg["method"] == "A":
            single_cfgs.append(cfg)
        else:
            replay_cfgs.append(cfg)

    config_names = list(artifacts)
    artifacts["replay_a_fallback_job_configs.json"] = [str(spec.work / name) for name in config_names]
    if queues:
        artifacts["diag_R1_fallback_replay.queue.json"] = _make_queue("diag_R1_fallback_replay", replay_cfgs, per_gpu=2)
        artifacts["diag_R1_fallback_single.queue.json"] = _make_queue("diag_R1_fallback_single", single_cfgs, per_gpu=3)
    selection._publish(spec.work, artifacts)
    return {"fallback_replay": len(replay_cfgs), "fallback_single": len(single_cfgs), "total": len(all_jobs)}


def _check_env_match(new_rec: dict, old_rec: dict, *, kind: str) -> list[str]:
    errors = []
    for field in ("code_sha256", "torch_version", "cuda_version", "cudnn_version", "gpu_name"):
        if new_rec.get(field) != old_rec.get(field):
            errors.append(f"{field} differs: new={new_rec.get(field)!r} vs old={old_rec.get(field)!r}")
    new_in = new_rec.get("input_sha256", {})
    old_in = old_rec.get("input_sha256", {})
    keys = list(SHARED_INPUT_KEYS) + ["region_targets_path"]
    if kind in ("e1", "rerun"):
        keys.append("gradient_scale_path")
    for k in keys:
        if new_in.get(k) != old_in.get(k):
            errors.append(f"input_sha256[{k!r}] differs: new={new_in.get(k)!r} vs old={old_in.get(k)!r}")
    return errors


def check_reuse(d1_d3_runs: Path, new_runs: Path, *, include_e2: bool = True,
                prob_atol: float = REUSE_PROB_ATOL) -> dict:
    """Audit Section 5.3 conditions 1–3 for cross-batch baseline reuse on Version A."""
    d1_d3_runs = Path(d1_d3_runs)
    new_runs = Path(new_runs)

    issues: list[dict] = []
    rerun_checks: dict[str, dict] = {}
    checked_jobs: list[str] = []

    jobs_to_check = list(e1_jobs()) + list(rerun_jobs()) + (list(e2_jobs()) if include_e2 else [])
    for job in jobs_to_check:
        new_dir = new_runs / f"diag_{job.group}" / job.run_name
        old_dir = d1_d3_runs / f"diag_{job.source_group}" / job.source_name
        try:
            new_pred, new_rec, new_cfg = load_run_prediction(
                new_dir, expected_run_name=job.run_name, expected_dataset=job.dataset,
                expected_seed=job.seed, max_epoch=20,
            )
            old_pred, old_rec, old_cfg = load_run_prediction(
                old_dir, expected_run_name=job.source_name, expected_dataset=job.dataset,
                expected_seed=job.seed, max_epoch=20,
            )
        except (OSError, ValueError, KeyError) as exc:
            issues.append({"run": job.run_name, "kind": job.kind, "reason": str(exc)})
            continue

        checked_jobs.append(job.run_name)
        env_errors = _check_env_match(new_rec, old_rec, kind=job.kind)
        for err in env_errors:
            issues.append({"run": job.run_name, "kind": job.kind, "condition": 1, "reason": err})

        if new_cfg is None or old_cfg is None:
            issues.append({"run": job.run_name, "kind": job.kind, "condition": 2,
                           "reason": "missing config.json in new or baseline run directory"})
        else:
            for err in verify_config_diff(new_cfg, old_cfg, job.kind):
                issues.append({"run": job.run_name, "kind": job.kind, "condition": 2, "reason": err})

        # Condition 2: validation image_ids, labels, and raw file order match.
        raw_new = stats.load_predictions(new_dir / "val_predictions_selected.npz")
        raw_old = stats.load_predictions(old_dir / "val_predictions_selected.npz")
        if not np.array_equal(raw_new.image_ids, raw_old.image_ids) or not np.array_equal(raw_new.labels, raw_old.labels):
            issues.append({"run": job.run_name, "kind": job.kind, "condition": 2,
                           "reason": "validation image_ids, labels or order differ from baseline"})

        if job.kind == "rerun":
            same_epoch = new_rec["selected_epoch"] == old_rec["selected_epoch"]
            pred_new = new_pred.probs.argmax(axis=1)
            pred_old = old_pred.probs.argmax(axis=1)
            mismatched_preds = int(np.count_nonzero(pred_new != pred_old))
            max_abs_diff = float(np.max(np.abs(new_pred.probs.astype(np.float64) - old_pred.probs.astype(np.float64))))
            passed = same_epoch and mismatched_preds == 0 and max_abs_diff <= prob_atol
            rerun_checks[job.run_name] = {
                "baseline_run": job.source_name,
                "new_selected_epoch": new_rec["selected_epoch"],
                "baseline_selected_epoch": old_rec["selected_epoch"],
                "same_selected_epoch": same_epoch,
                "mismatched_predictions": mismatched_preds,
                "max_abs_prob_diff": max_abs_diff,
                "prob_atol": prob_atol,
                "passed": passed,
            }
            if not passed:
                issues.append({
                    "run": job.run_name,
                    "kind": job.kind,
                    "condition": 3,
                    "reason": (f"rerun differs from {job.source_name}: epoch "
                               f"{new_rec['selected_epoch']} vs {old_rec['selected_epoch']}, "
                               f"mismatched_preds={mismatched_preds}, max_abs_prob_diff={max_abs_diff:.3e}"),
                })

    ok = len(issues) == 0 and len(rerun_checks) == 4
    return {
        "ok": ok,
        "reuse_allowed": ok,
        "action_if_failed": "停止跨批次复用，在版本 A 上同批重跑 60 个配对端点（jobs-a fallback-queues）。",
        "checked_jobs": len(checked_jobs),
        "expected_jobs": len(jobs_to_check),
        "rerun_checks": rerun_checks,
        "issues": issues,
    }


def reuse_markdown(report: dict) -> str:
    status = "通过（允许跨批次复用）" if report["ok"] else "未通过（须改用 60 作业同批重跑）"
    lines = [
        "# 版本 A 基线跨批次复用审计（第 5.3 节）",
        "",
        f"**结论：** {status}（已核对 {report['checked_jobs']} / {report['expected_jobs']} 个作业，问题数：{len(report['issues'])}）。",
        "",
        "## 4 个种子 101 复跑检查",
        "",
        "| 复跑作业 | 原作业 | 选轮（新 / 原） | 预测不一致图数 | 最大概率绝对差 | 通过 |",
        "|---|---|---|---:|---:|---|",
    ]
    for name, item in report["rerun_checks"].items():
        lines.append(
            f"| {name} | {item['baseline_run']} | "
            f"{item['new_selected_epoch']} / {item['baseline_selected_epoch']} | "
            f"{item['mismatched_predictions']} | {item['max_abs_prob_diff']:.3e} | "
            f"{'是' if item['passed'] else '否'} |"
        )
    if report["issues"]:
        lines += ["", "## 不通过项", ""]
        for issue in report["issues"]:
            cond = f"条件 {issue['condition']}：" if "condition" in issue else ""
            lines.append(f"- `{issue['run']}`（{issue['kind']}）：{cond}{issue['reason']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("prepare", "configs", "queues", "fallback-configs", "fallback-queues"):
        p = sub.add_parser(cmd)
        p.add_argument("spec", type=Path)
        if cmd in ("configs", "queues"):
            p.add_argument("--e1-only", action="store_true", help="Generate only diag_R1 (E1 + 4 reruns)")
            p.add_argument("--e2-only", action="store_true", help="Generate only diag_R2 (E2)")
            p.add_argument("--skip-calibration-file-check", action="store_true",
                           help="Skip local single_training.check_calibrations when generating server paths locally")
    reuse = sub.add_parser("check-reuse")
    reuse.add_argument("--d1-d3-runs", required=True, type=Path)
    reuse.add_argument("--new-runs", required=True, type=Path)
    reuse.add_argument("--e1-only", action="store_true")
    reuse.add_argument("--json", required=True, type=Path)
    reuse.add_argument("--markdown", required=True, type=Path)

    args = parser.parse_args(argv)
    try:
        if args.command == "check-reuse":
            if args.json.resolve() == args.markdown.resolve():
                parser.error("JSON and Markdown need different output paths")
            report = check_reuse(args.d1_d3_runs, args.new_runs, include_e2=not args.e1_only)
            for p in (args.json, args.markdown):
                p.parent.mkdir(parents=True, exist_ok=True)
            write_json(args.json, report)
            with atomic_output(args.markdown) as stream:
                stream.write(reuse_markdown(report).encode("utf-8"))
            return 0 if report["ok"] else 1

        spec = SpecA(args.spec)
        if args.command == "prepare":
            absent = prepare_e2(spec)
            print(json.dumps({"missing": absent}, indent=2, ensure_ascii=False))
            return int(bool(absent))
        if args.command in ("configs", "queues"):
            if args.e1_only and args.e2_only:
                parser.error("--e1-only and --e2-only are mutually exclusive")
            counts = write_jobs(
                spec,
                include_e1=not args.e2_only,
                include_e2=not args.e1_only,
                queues=args.command == "queues",
                check_local_calibrations=not args.skip_calibration_file_check,
            )
            print(json.dumps(counts, indent=2, ensure_ascii=False))
            return 0
        counts = write_fallback_jobs(spec, queues=args.command == "fallback-queues")
        print(json.dumps(counts, indent=2, ensure_ascii=False))
        return 0
    except (KeyError, ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
