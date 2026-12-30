"""Reconstruct anonymous paper settings from training, calibration and teacher records.

--check only reads files. --out DIR writes a separate training_settings.json
with null for unavailable settings. Missing or conflicting evidence exits 1.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import median

import numpy as np

if __package__:
    from . import export_teacher_summaries as teachers
else:
    import export_teacher_summaries as teachers

MOBILE, EFFICIENT, SWIN = "mobilenet_v3_large", "efficientnet_b0", "swin_t"
PAIRS = {MOBILE: ("aircraft", "cub", "cars"), EFFICIENT: ("aircraft", "cub"), SWIN: ("aircraft", "cub")}
PREREG = "returns/20261209_analysis_v1_预注册/prereg_analysis_v1.json"
OFFICIAL = "returns/20261209_analysis_v1_测试集正式结果"
CARS_REPORT = Path("returns/20261230_L40_training_settings/run/w8_cars/teacher/teacher_report.json")
CALIBRATIONS = (
    "returns/20261204_单图区域开发/*/run/single-image-region-dev/scales/*.json",
    "returns/20261206_D1-D3验证集诊断/calibrations/*/*.json",
    "returns/20261207_*/calibrations/**/*.json",
    "returns/20261209_补充实验启动/*/cal/*.json",
    "returns/20261222_SwinT参照核查/cal/*.json",
    "cars_calibrated/cal/*.json",
)
CONFIGS = (
    "returns/20261206_D1-D3验证集诊断/configs/diag_D1_*.json",
    "returns/20261207_版本C_E3_E4/configs/diag_R4_*_s[0-9]*.json",
    "returns/20261208_E4_BN修正重跑/configs/bnfix_*.json",
    "returns/20261210_补充实验汇总/runs/*/*/config.json",
    "w3_reg_baselines/configs/w3_*.json",
    "replay_class_mean/configs/*.json",
    "returns/**/w8_*/config.json",
    "returns/**/configs/w8_*.json",
)


def required_fields():
    yield "short.epochs"
    for model in (MOBILE, EFFICIENT):
        yield f"short.trainable_stages.{model}"
    for ds in teachers.DATASETS:
        for teacher in teachers.TEACHERS:
            for field in ("coef_a", "reference_coef_a"):
                yield f"region_uniform_cal.diag_D1_{ds}_{teacher}.{field}"
        yield f"region_sdd.{ds}.coef_a"
    yield "G_modern_ls.label_smoothing"
    yield "calibration.seed"
    yield "calibration.batches"
    yield "teacher.folds"
    yield "teacher.lambda_grid"
    for teacher in teachers.TEACHERS:
        for ds in teachers.DATASETS:
            yield f"teacher.selected_l2.{teacher}.{ds}"
    yield "teacher.selected_l2.dinov2.cars"
    for model, datasets in PAIRS.items():
        for ds in datasets:
            for arm in ("crop_replay", "regional"):
                yield f"modern_coef_a.{model}.{ds}.{arm}"
    for ds in teachers.DATASETS:
        yield f"modern_coef_a.{MOBILE}.{ds}.swap"
    yield f"modern_coef_a.{MOBILE}.cub.oof"


def teacher_settings(root, audit):
    for teacher, subdir in teachers.TEACHERS.items():
        datasets = (*teachers.DATASETS, "cars") if teacher == "dinov2" else teachers.DATASETS
        for ds in datasets:
            key = f"teacher.selected_l2.{teacher}.{ds}"
            folder = teachers.CACHE / subdir / ds
            reports = [folder / "teacher_report.json"]
            if ds == "cars":
                reports.append(CARS_REPORT)
            for path in reports:
                if not (root / path).is_file():
                    continue
                report = json.loads((root / path).read_bytes())
                audit.observe(key, report.get("lambda"), f"{path}.lambda")
                if report.get("lambda_table"):
                    audit.observe(key, teachers.best_row(report)["lambda"], f"{path}.lambda_table[best]")
                grid = [row.get("lambda") for row in report.get("lambda_table", [])]
                audit.observe("teacher.lambda_grid", grid, f"{path}.lambda_table")
                oof = report.get("fit_info", {}).get("oof")
                audit.observe("teacher.folds", len(oof) if oof else None, f"{path}.fit_info.oof")
                tau = report.get("tau")
                audit.observe("teacher.folds", len(tau) if tau else None, f"{path}.tau")
            if ds != "cars":
                for source, record in teachers.snapshots(root, teacher, ds):
                    audit.observe(key, record["lambda"], source)
                    audit.observe("teacher.folds", len(record["tau"]), f"{source}.tau")
                    if "folds" in record:
                        audit.observe("teacher.folds", len(record["folds"]), f"{source}.folds")
            head = folder / "formal_head.npz"
            if (root / head).is_file():
                with np.load(root / head, allow_pickle=False) as data:
                    audit.observe(key, data["lam"].item(), f"{head}.lam")
            oof = folder / "oof_heads.npz"
            if (root / oof).is_file():
                with np.load(root / oof, allow_pickle=False) as data:
                    audit.observe("teacher.folds", len(data["tau"]), f"{oof}.tau")


def scale_id(path):
    # D1 uses the same filename under separate teacher-specific settings.
    return path.parts[-3:] if path.parent.name == "scales" else (path.name,)


def calibrations(root, audit):
    scales = {}
    for pattern in CALIBRATIONS:
        for path in sorted(root.glob(pattern)):
            record = json.loads(path.read_bytes())
            source = path.relative_to(root)
            audit.observe("calibration.seed", record.get("seed"), source)
            if "run_name" in record:
                continue
            for name in ("image_ids", "global_norms", "auxiliary_norms"):
                batches = record.get(name)
                audit.observe("calibration.batches", len(batches) if batches else None, f"len({source}.{name})")
            inputs = record["scale_inputs"]
            key = inputs["student_backbone"], inputs["dataset"], scale_id(path)
            ratios = scales.setdefault(key, [])
            ratios.append((f"{source}.ratio", record.get("ratio")))
            if record.get("global_norms") and record.get("auxiliary_norms"):
                ratio = median(record["global_norms"]) / median(record["auxiliary_norms"])
                if ratio != record.get("ratio"):
                    ratios.append((f"{source} median(global_norms)/median(auxiliary_norms)", ratio))
    return scales


def configs(root):
    """Combine preregistered jobs with their frozen copies and returned run configs."""
    names = set()
    for path in (PREREG, f"{OFFICIAL}/prereg_analysis_v1.json", f"{OFFICIAL}/frozen_analysis_v1.json"):
        if not (root / path).is_file():
            continue
        record = json.loads((root / path).read_bytes())
        if "preregistration" in record:
            record = record["preregistration"]["record"]
            path += ".preregistration.record"
        for i, job in enumerate(record["jobs"]):
            cfg = job["train_config"]
            names.add(cfg["run_name"])
            yield f"{path}.jobs[{i}].train_config", cfg
    for path in sorted((root / "returns").rglob("config.json")):
        if path.parent.name in names:
            yield path.relative_to(root), json.loads(path.read_bytes())
    for pattern in CONFIGS:
        for path in sorted(root.glob(pattern)):
            yield path.relative_to(root), json.loads(path.read_bytes())
    for path in sorted(root.glob("returns/20261209_E4机制对照*/smoke.json")):
        for name, cfg in json.loads(path.read_bytes())["inputs"]["configs"].items():
            yield f"{path.relative_to(root)}.inputs.configs.{name}", cfg


def coefficient_key(cfg):
    name, model, ds = cfg["run_name"], cfg["student_backbone"], cfg["dataset"]
    pair = re.fullmatch(r"(diag_D1_(?:cub|aircraft)_(?:dinov2|vitb16))_mnv3l_region_uniform(_cal)?_s\d+", name)
    if pair:
        field = "coef_a" if pair[2] else "reference_coef_a"
        return f"region_uniform_cal.{pair[1]}.{field}"
    if cfg.get("recipe") != "modern_ft":
        return None
    prefix = f"modern_coef_a.{model}.{ds}"
    if name.startswith("w2_tauswap_"):
        return f"{prefix}.swap"
    if name.startswith("tail_a_cub_oof_"):
        return f"{prefix}.oof"
    if cfg["method"] == "region_sdd" and model == MOBILE:
        return f"region_sdd.{ds}.coef_a"
    if cfg["method"].startswith("region_uniform"):
        return f"{prefix}.regional"
    if cfg["method"] == "crop_replay":
        return f"{prefix}.crop_replay"
    return None


def extract(root=teachers.RAVD):
    audit = teachers.Audit("training_settings.json")
    scales = calibrations(root, audit)
    teacher_settings(root, audit)
    for source, cfg in configs(root):
        model = cfg["student_backbone"]
        if cfg.get("recipe") != "modern_ft":
            audit.observe("short.epochs", cfg.get("epochs"), f"{source}.epochs")
            if model in (MOBILE, EFFICIENT):
                audit.observe(f"short.trainable_stages.{model}", cfg.get("trainable_stages"), source)
        params = cfg.get("method_params", {})
        if "_G_modern_ls_" in cfg["run_name"]:
            audit.observe("G_modern_ls.label_smoothing", params.get("label_smoothing"), source)
        key = coefficient_key(cfg)
        if key:
            audit.observe(key, cfg.get("coef_a"), f"{source}.coef_a")
            scale = scale_id(Path(cfg.get("gradient_scale_path") or ""))
            for location, ratio in scales.get((model, cfg["dataset"], scale), []):
                factor = params.get("scale_multiplier")
                weight = ratio * factor if teachers.numeric(ratio) and teachers.numeric(factor) else None
                audit.observe(key, weight, f"{location} * {source}.method_params.scale_multiplier")
    cars = Path("returns/W8_Cars_开发集/decomposition.json")
    if (root / cars).is_file():
        value = json.loads((root / cars).read_bytes())["cars"]["coef_a"]
        audit.observe(f"modern_coef_a.{MOBILE}.cars.regional", value, f"{cars}.cars.coef_a")
    for key in required_fields():
        audit.require(key)
    return [audit]


def main(argv=None, **paths):
    return teachers.run(extract, __doc__, argv, **paths)


if __name__ == "__main__":
    raise SystemExit(main())
