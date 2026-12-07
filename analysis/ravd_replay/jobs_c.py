"""Version C (mechanistic extension branch) job generation for E3 and E4 (Section 6).

Generates configs, calibration commands, and queues for:
- E3 (diag_R3): DINOv2 x {cub, aircraft} x 5 seeds x 3 arms = 30 jobs:
    * region_uniform
    * crop_replay_deploy_grid (352^2)
    * crop_replay_deploy_176 (176^2, no 2x upsampling; 2 calibrations)
- E4 (diag_R4): DINOv2 x {cub, aircraft} x 5 seeds x 4 arms = 40 jobs under the modern
  fine-tuning recipe (trainable_stages=0, BN train on overview / eval on crops, batch_size=12,
  drop_last=True, lr_head=1e-3, lr_encoder=1e-4, weight_decay=1e-4, CosineAnnealingLR 60 epochs
  eta_min=1e-6, synchronized horizontal flip):
    * G_modern
    * region_uniform (2 calibrations under modern recipe)
    * crop_replay (2 calibrations under modern recipe)
    * G_modern_rrc (RRC scale [0.6, 1.0], ratio [0.75, 4/3] + hflip, online frozen DINOv2 448^2, T=4)
  Plus a 1-epoch smoke test config for G_modern_rrc before queuing all 10 full jobs.

Note: Version C configs use extension fields (deploy_crop_size, modern_ft recipe, online_rrc)
to be implemented on the separate Version C branch; they are NOT run on Version A or B.
Never writes to step4_main / step4_mechanism.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import shlex
from typing import NamedTuple

import numpy as np

from experiments.ravd import selection
from experiments.ravd.single_dev_jobs import read

from . import DATASETS, FORBIDDEN_RUN_DIRS, RESOLUTION, SEEDS, STUDENT, STUDENT_BACKBONE

E3_ARMS = ("region_uniform", "crop_replay_deploy_grid", "crop_replay_deploy_176")
E4_ARMS = ("G_modern", "region_uniform", "crop_replay", "G_modern_rrc")

MODERN_RECIPE = "modern_ft"
MODERN_EPOCHS = 60
MODERN_ETA_MIN = 1e-6
RRC_SCALE = [0.6, 1.0]
RRC_RATIO = [0.75, 4.0 / 3.0]
RRC_TEACHER_SIZE = 448


class JobC(NamedTuple):
    group: str      # "R3" or "R4"
    dataset: str
    arm: str
    seed: int

    @property
    def tag(self) -> str:
        return f"{self.dataset}_dinov2_{STUDENT}"

    @property
    def run_name(self) -> str:
        return f"diag_{self.group}_{self.tag}_{self.arm}_s{self.seed}"


def e3_jobs() -> list[JobC]:
    return [JobC("R3", dataset, arm, seed) for dataset in DATASETS for arm in E3_ARMS for seed in SEEDS]


def e4_jobs() -> list[JobC]:
    return [JobC("R4", dataset, arm, seed) for dataset in DATASETS for arm in E4_ARMS for seed in SEEDS]


def _assert_safe_output_dir(path: str | Path) -> None:
    forbidden = set(Path(path).parts) & FORBIDDEN_RUN_DIRS
    if forbidden:
        raise ValueError(f"refusing to write exploratory jobs into v4 directory: {sorted(forbidden)}")


def _check_positive_calibration(cal: dict, *, expected_method: str, batch_size: int = 12,
                                label: str = "") -> float:
    if cal.get("method") != expected_method:
        raise ValueError(f"{label}: expected calibration method {expected_method!r}, got {cal.get('method')!r}")
    if (cal.get("seed") != 17 or len(cal.get("image_ids", ())) != 8
            or any(len(batch) != batch_size for batch in cal["image_ids"])):
        raise ValueError(f"{label}: calibration requires seed 17 and 8 full batches of size {batch_size}")
    ratio = cal.get("ratio")
    if type(ratio) not in (int, float) or not np.isfinite(ratio) or ratio <= 0:
        raise ValueError(f"{label}: invalid positive calibration ratio")
    return float(ratio)


def _check_paired_calibrations(cal: dict, ref: dict, *, label: str) -> None:
    for key in ("initial_state_sha256", "image_ids", "kd_weight", "scale_inputs", "target_sha256"):
        if cal.get(key) != ref.get(key):
            raise ValueError(f"{label}: unpaired calibration ({key} differs from reference)")


class SpecC:
    """Spec for Version C (E3, E4) job generation.

    Spec JSON fields:
    - ``d1_d3_configs``: directory with D1/D2 DINOv2 configs (used as clean base templates for paths/seeds)
    - ``work``: output directory for generated configs and queues
    - ``runs``: server (or test) run root where ``diag_R3`` and ``diag_R4`` will be written
    - ``dino_g_configs``: ``{"cub": "...", "aircraft": "..."}`` (standard G s17 templates)
    - ``e3_deploy_176_scales``: ``{"cub": "...", "aircraft": "..."}`` (target paths for E3 176^2 calibration)
    - ``e3_crop_replay_scales``: ``{"cub": "...", "aircraft": "..."}`` (reference DINOv2 crop_replay calibration)
    - ``e4_modern_g_configs``: ``{"cub": "...", "aircraft": "..."}`` (modern-recipe G s17 base configs for E4 calibration)
    - ``e4_scales``: ``{"region_uniform": {"cub": "...", "aircraft": "..."}, "crop_replay": {"cub": "...", "aircraft": "..."}}``
    - ``dino_teacher_weights``: path to DINOv2 weights for online 448^2 forward in ``G_modern_rrc`` (optional ``dino_hub_dir``)
    """

    def __init__(self, path: Path):
        path = Path(path).resolve()
        raw = read(path)
        base = path.parent
        self.base = base
        self.d1_d3_configs = (base / raw["d1_d3_configs"]).resolve()
        self.work = (base / raw["work"]).resolve()
        self.runs = str(raw["runs"])
        if not Path(self.runs).is_absolute():
            self.runs = str((base / self.runs).resolve())
        _assert_safe_output_dir(self.runs)

        self.dino_g_configs = {d: str(raw["dino_g_configs"][d]) for d in DATASETS}
        self.e3_deploy_176_scales = {d: str(raw["e3_deploy_176_scales"][d]) for d in DATASETS}
        self.e3_crop_replay_scales = {d: str(raw["e3_crop_replay_scales"][d]) for d in DATASETS}
        self.e4_modern_g_configs = {d: str(raw["e4_modern_g_configs"][d]) for d in DATASETS}
        self.e4_scales = {
            arm: {d: str(raw["e4_scales"][arm][d]) for d in DATASETS}
            for arm in ("region_uniform", "crop_replay")
        }
        self.dino_teacher_weights = raw.get("dino_teacher_weights")
        self.dino_hub_dir = raw.get("dino_hub_dir")

        def _local_map(key: str, fallback: dict[str, str]) -> dict[str, Path]:
            override = raw.get(key, {})
            return {
                d: (base / override[d]).resolve() if d in override else (base / fallback[d]).resolve()
                for d in DATASETS
            }

        self.e3_deploy_176_scales_local = _local_map("e3_deploy_176_scales_local", self.e3_deploy_176_scales)
        self.e3_crop_replay_scales_local = _local_map("e3_crop_replay_scales_local", self.e3_crop_replay_scales)
        e4_local = raw.get("e4_scales_local", {})
        self.e4_scales_local = {
            arm: {
                d: (base / e4_local[arm][d]).resolve()
                if arm in e4_local and d in e4_local[arm]
                else (base / self.e4_scales[arm][d]).resolve()
                for d in DATASETS
            }
            for arm in ("region_uniform", "crop_replay")
        }


def _template(spec: SpecC, run_name: str) -> dict:
    path = spec.d1_d3_configs / f"{run_name}.json"
    if not path.is_file():
        raise ValueError(f"missing D1–D3 template config: {path}")
    return read(path)


def prepare(spec: SpecC, *, include_e3: bool = True, include_e4: bool = True) -> dict:
    """List missing calibrations (2 for E3, 4 for E4) and exact Version C commands."""
    missing: dict[str, dict] = {}
    if include_e3:
        for dataset in DATASETS:
            local_p = spec.e3_deploy_176_scales_local[dataset]
            if local_p.is_file():
                continue
            tpl = _template(spec, f"diag_D2_{dataset}_dinov2_{STUDENT}_crop_replay_s{SEEDS[0]}")
            cmd = shlex.join([
                "python", "-m", "experiments.ravd.single_training",
                "--base", spec.dino_g_configs[dataset],
                "--method", "crop_replay",
                "--replay-source", "deploy_grid",
                "--deploy-crop-size", "176",
                "--targets", tpl["region_targets_path"],
                "--out", spec.e3_deploy_176_scales[dataset],
            ])
            missing[f"E3/{dataset}/crop_replay_deploy_176"] = {
                "file": spec.e3_deploy_176_scales[dataset],
                "local_check_path": str(local_p),
                "command": cmd,
            }
    if include_e4:
        for dataset in DATASETS:
            tpl = _template(spec, f"diag_D2_{dataset}_dinov2_{STUDENT}_crop_replay_s{SEEDS[0]}")
            for arm in ("region_uniform", "crop_replay"):
                local_p = spec.e4_scales_local[arm][dataset]
                if local_p.is_file():
                    continue
                cmd = shlex.join([
                    "python", "-m", "experiments.ravd.single_training",
                    "--base", spec.e4_modern_g_configs[dataset],
                    "--method", arm,
                    "--targets", tpl["region_targets_path"],
                    "--out", spec.e4_scales[arm][dataset],
                ])
                missing[f"E4/{dataset}/{arm}"] = {
                    "file": spec.e4_scales[arm][dataset],
                    "local_check_path": str(local_p),
                    "command": cmd,
                }
    return missing


def _build_e3_config(spec: SpecC, job: JobC, deploy_176_ratios: dict[str, float]) -> dict:
    if job.arm == "region_uniform":
        base = _template(spec, f"diag_D1_{job.tag}_region_uniform_s{job.seed}")
        cfg = copy.deepcopy(base)
    elif job.arm == "crop_replay_deploy_grid":
        base = _template(spec, f"diag_D2_{job.tag}_crop_replay_deploy_grid_s{job.seed}")
        cfg = copy.deepcopy(base)
    elif job.arm == "crop_replay_deploy_176":
        base = _template(spec, f"diag_D2_{job.tag}_crop_replay_deploy_grid_s{job.seed}")
        cfg = copy.deepcopy(base)
        cfg["method_params"] = {
            "kd_weight": 0.25,
            "scale_multiplier": 0.25,
            "replay_source": "deploy_grid",
            "deploy_crop_size": 176,
        }
        cfg["coef_a"] = 0.25 * deploy_176_ratios[job.dataset]
        cfg["gradient_scale_path"] = spec.e3_deploy_176_scales[job.dataset]
    else:
        raise ValueError(f"unknown E3 arm {job.arm!r}")

    out_dir = str(Path(spec.runs) / "diag_R3")
    _assert_safe_output_dir(out_dir)
    cfg["run_name"] = job.run_name
    cfg["output_dir"] = out_dir
    return cfg


def _apply_modern_recipe(cfg: dict, *, epochs: int = MODERN_EPOCHS) -> dict:
    cfg["trainable_stages"] = 0
    cfg["batch_size"] = 12
    cfg["drop_last"] = True
    cfg["lr_head"] = 1e-3
    cfg["lr_encoder"] = 1e-4
    cfg["weight_decay"] = 1e-4
    cfg["epochs"] = epochs
    cfg["recipe"] = MODERN_RECIPE
    cfg["lr_scheduler"] = {"name": "cosine", "T_max": epochs, "eta_min": MODERN_ETA_MIN}
    cfg["bn_mode"] = {"overview": "train", "crops": "eval"}
    return cfg


def _build_e4_config(spec: SpecC, job: JobC, e4_ratios: dict[str, dict[str, float]],
                     *, epochs: int = MODERN_EPOCHS, run_name_override: str | None = None) -> dict:
    if job.arm == "G_modern":
        base = _template(spec, f"diag_D1_{job.tag}_G_s{job.seed}")
        cfg = copy.deepcopy(base)
        cfg["method"] = "A"
        cfg["method_params"] = {"kd_weight": 0.25}
        cfg["coef_a"] = 0
        cfg["coef_b"] = 0
    elif job.arm == "G_modern_rrc":
        base = _template(spec, f"diag_D1_{job.tag}_G_s{job.seed}")
        cfg = copy.deepcopy(base)
        cfg["method"] = "A"
        cfg["method_params"] = {
            "kd_weight": 0.25,
            "online_rrc": {
                "scale": list(RRC_SCALE),
                "ratio": list(RRC_RATIO),
                "hflip": True,
                "teacher_backbone": "dinov2_vitb14",
                "teacher_resolution": RRC_TEACHER_SIZE,
                "temperature": 4.0,
                "teacher_weights_path": spec.dino_teacher_weights,
                "hub_dir": spec.dino_hub_dir,
            },
        }
        cfg["coef_a"] = 0
        cfg["coef_b"] = 0
    elif job.arm == "region_uniform":
        base = _template(spec, f"diag_D1_{job.tag}_region_uniform_s{job.seed}")
        cfg = copy.deepcopy(base)
        cfg["method_params"] = {"kd_weight": 0.25, "scale_multiplier": 0.25}
        cfg["coef_a"] = 0.25 * e4_ratios["region_uniform"][job.dataset]
        cfg["gradient_scale_path"] = spec.e4_scales["region_uniform"][job.dataset]
    elif job.arm == "crop_replay":
        base = _template(spec, f"diag_D2_{job.tag}_crop_replay_s{job.seed}")
        cfg = copy.deepcopy(base)
        cfg["method_params"] = {"kd_weight": 0.25, "scale_multiplier": 0.25}
        cfg["coef_a"] = 0.25 * e4_ratios["crop_replay"][job.dataset]
        cfg["gradient_scale_path"] = spec.e4_scales["crop_replay"][job.dataset]
    else:
        raise ValueError(f"unknown E4 arm {job.arm!r}")

    _apply_modern_recipe(cfg, epochs=epochs)
    out_dir = str(Path(spec.runs) / "diag_R4")
    _assert_safe_output_dir(out_dir)
    cfg["run_name"] = run_name_override or job.run_name
    cfg["output_dir"] = out_dir
    return cfg


def _make_queue(queue_name: str, configs: list[dict], *, per_gpu: int) -> dict:
    return {
        "schema": "ravd_job_queue_v1",
        "queue_name": queue_name,
        "gpus": [0, 1, 2, 3],
        "per_gpu": per_gpu,
        "num_workers": 4,
        "gpu_hour_budget": 1.7976931348623157e+308,
        "jobs": [{"config": cfg["run_name"] + ".json"} for cfg in configs],
    }


def write_smoke_rrc(spec: SpecC, *, dataset: str = "cub", seed: int = SEEDS[0]) -> dict:
    """Write the 1-epoch single-L40 smoke config for G_modern_rrc (Section 6.2 & Section 8.3)."""
    job = JobC("R4", dataset, "G_modern_rrc", seed)
    run_name = f"diag_R4_smoke_{job.tag}_G_modern_rrc_s{seed}_e1"
    cfg = _build_e4_config(spec, job, {"region_uniform": {}, "crop_replay": {}},
                           epochs=1, run_name_override=run_name)
    out_dir = str(Path(spec.runs) / "diag_R4_smoke")
    _assert_safe_output_dir(out_dir)
    cfg["output_dir"] = out_dir
    artifacts = {run_name + ".json": cfg}
    selection._publish(spec.work, artifacts)
    return {"smoke_config": str(spec.work / (run_name + ".json")), "run_name": run_name, "epochs": 1}


def write_jobs(spec: SpecC, *, include_e3: bool = True, include_e4: bool = True,
               queues: bool = False) -> dict:
    """Write E3 (30 jobs -> diag_R3) and/or E4 (40 jobs -> diag_R4) configs and optional queues."""
    absent = prepare(spec, include_e3=include_e3, include_e4=include_e4)
    if absent:
        raise ValueError("missing Version C calibrations (run prepare first):\n" +
                         "\n".join(item["file"] for item in absent.values()))

    deploy_176_ratios: dict[str, float] = {}
    if include_e3:
        for dataset in DATASETS:
            cal = read(spec.e3_deploy_176_scales_local[dataset])
            ref = read(spec.e3_crop_replay_scales_local[dataset])
            tpl = _template(spec, f"diag_D2_{dataset}_dinov2_{STUDENT}_crop_replay_s{SEEDS[0]}")
            if cal.get("replay_source") != "deploy_grid" or cal.get("deploy_crop_size") != 176:
                raise ValueError(f"E3/{dataset}: calibration must record replay_source='deploy_grid' and deploy_crop_size=176")
            _check_paired_calibrations(cal, ref, label=f"E3/{dataset}/crop_replay_deploy_176")
            deploy_176_ratios[dataset] = _check_positive_calibration(
                cal, expected_method="crop_replay", batch_size=tpl["batch_size"],
                label=f"E3/{dataset}/crop_replay_deploy_176",
            )

    e4_ratios: dict[str, dict[str, float]] = {"region_uniform": {}, "crop_replay": {}}
    if include_e4:
        for dataset in DATASETS:
            ru = read(spec.e4_scales_local["region_uniform"][dataset])
            cr = read(spec.e4_scales_local["crop_replay"][dataset])
            _check_paired_calibrations(ru, cr, label=f"E4/{dataset}")
            if ru.get("scale_inputs", {}).get("trainable_stages") != 0:
                raise ValueError(f"E4/{dataset}: calibration must use trainable_stages=0 (full backbone)")
            e4_bs = ru["scale_inputs"]["batch_size"]
            e4_ratios["region_uniform"][dataset] = _check_positive_calibration(
                ru, expected_method="region_uniform", batch_size=e4_bs, label=f"E4/{dataset}/region_uniform"
            )
            e4_ratios["crop_replay"][dataset] = _check_positive_calibration(
                cr, expected_method="crop_replay", batch_size=e4_bs, label=f"E4/{dataset}/crop_replay"
            )

    artifacts: dict[str, object] = {}
    e3_single, e3_replay = [], []
    e4_single, e4_replay, e4_rrc = [], [], []

    if include_e3:
        for job in e3_jobs():
            cfg = _build_e3_config(spec, job, deploy_176_ratios)
            artifacts[cfg["run_name"] + ".json"] = cfg
            if job.arm == "region_uniform":
                e3_single.append(cfg)
            else:
                e3_replay.append(cfg)

    if include_e4:
        for job in e4_jobs():
            cfg = _build_e4_config(spec, job, e4_ratios)
            artifacts[cfg["run_name"] + ".json"] = cfg
            if job.arm == "crop_replay":
                e4_replay.append(cfg)
            elif job.arm == "G_modern_rrc":
                e4_rrc.append(cfg)
            else:
                e4_single.append(cfg)

    config_names = list(artifacts)
    artifacts["replay_c_job_configs.json"] = [str(spec.work / name) for name in config_names]
    if queues:
        if e3_single:
            artifacts["diag_R3_single.queue.json"] = _make_queue("diag_R3_single", e3_single, per_gpu=3)
        if e3_replay:
            artifacts["diag_R3_replay.queue.json"] = _make_queue("diag_R3_replay", e3_replay, per_gpu=2)
        if e4_single:
            artifacts["diag_R4_single.queue.json"] = _make_queue("diag_R4_single", e4_single, per_gpu=2)
        if e4_replay:
            artifacts["diag_R4_replay.queue.json"] = _make_queue("diag_R4_replay", e4_replay, per_gpu=2)
        if e4_rrc:
            artifacts["diag_R4_rrc.queue.json"] = _make_queue("diag_R4_rrc", e4_rrc, per_gpu=1)

    selection._publish(spec.work, artifacts)
    counts = {}
    if include_e3:
        counts["R3"] = len(e3_single) + len(e3_replay)
    if include_e4:
        counts["R4"] = len(e4_single) + len(e4_replay) + len(e4_rrc)
    return counts


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("prepare", "configs", "queues"):
        p = sub.add_parser(cmd)
        p.add_argument("spec", type=Path)
        p.add_argument("--e3-only", action="store_true")
        p.add_argument("--e4-only", action="store_true")
    smoke = sub.add_parser("smoke-rrc")
    smoke.add_argument("spec", type=Path)
    smoke.add_argument("--dataset", choices=DATASETS, default="cub")
    smoke.add_argument("--seed", type=int, default=SEEDS[0])
    args = parser.parse_args(argv)
    try:
        spec = SpecC(args.spec)
        if args.command == "smoke-rrc":
            print(json.dumps(write_smoke_rrc(spec, dataset=args.dataset, seed=args.seed), indent=2, ensure_ascii=False))
            return 0
        if args.e3_only and args.e4_only:
            parser.error("--e3-only and --e4-only are mutually exclusive")
        include_e3 = not args.e4_only
        include_e4 = not args.e3_only
        if args.command == "prepare":
            absent = prepare(spec, include_e3=include_e3, include_e4=include_e4)
            print(json.dumps({"missing": absent}, indent=2, ensure_ascii=False))
            return int(bool(absent))
        counts = write_jobs(spec, include_e3=include_e3, include_e4=include_e4, queues=args.command == "queues")
        print(json.dumps(counts, indent=2, ensure_ascii=False))
        return 0
    except (KeyError, ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
