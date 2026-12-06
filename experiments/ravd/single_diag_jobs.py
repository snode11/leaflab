"""Build validation-only D1–D3 jobs. Run prepare, configs or queues with a spec JSON.

The fields are settings (step-3 setting entries), step3_job_configs (path to the step-3
list of config paths), work and runs. Paths are relative to their containing JSON.
prepare only prints missing files and commands. queues also publishes the configs it uses.
"""
from __future__ import annotations

import argparse
from itertools import product
import json
from pathlib import Path
import shlex
from typing import NamedTuple

from . import selection, single_diag as diag, single_step3_jobs as step3, single_training, train
from .single_dev_jobs import read

SEEDS = step3.SEEDS
DATASETS = step3.PRIMARY
TEACHERS = step3.TEACHERS
SETTINGS = tuple((d, t, "mnv3l") for d, t in product(DATASETS, TEACHERS))
COUNTS = {"D1": 100, "D2": 40, "D3": 50}
D1_ROWS = ("G", "G_cal", "G_oof", "region_uniform", "region_uniform_cal")
D2_ROWS = ("crop_replay", *diag.REPLAY_VARIANTS)
STRONG_ROWS = ("crop_replay", "region_uniform", "region_sdd")
WEAK_ROWS = ("crop_replay", "replay_region_rank")


class Fit(NamedTuple):
    group: str
    dataset: str
    teacher: str
    row: str
    seed: int

    @property
    def tag(self):
        return f"{self.dataset}_{self.teacher}_mnv3l"

    @property
    def strong(self):
        return self.group == "D3" and self.teacher == "dinov2"

    @property
    def run_name(self):
        return f"diag_{self.group}_{self.tag}_{self.row}_s{self.seed}"

    @property
    def source_row(self):
        if self.row.startswith("G"):
            return "G_025"
        if self.strong or self.group == "D2":
            return "crop_replay_x25"
        if self.group == "D3":
            return "replay_region_rank_x25"
        return "region_uniform_x25"

    @property
    def source_name(self):
        token = "_strong" if self.strong else ""
        return f"{self.tag}{token}_{self.source_row}_s{self.seed}"

    @property
    def rerun(self):
        return ((self.group == "D1" and self.row in ("G", "region_uniform"))
                or (self.group == "D2" and self.row == "crop_replay")
                or (self.strong and self.row == "crop_replay") or self.row == "replay_region_rank")


def fits():
    for dataset, teacher, _ in SETTINGS:
        groups = [("D1", D1_ROWS)]
        if teacher == "dinov2":
            groups += [("D2", D2_ROWS), ("D3", STRONG_ROWS)]
        else:
            groups.append(("D3", WEAK_ROWS))
        for group, rows in groups:
            for row, seed in product(rows, SEEDS):
                yield Fit(group, dataset, teacher, row, seed)


class Spec:
    def __init__(self, path):
        path = Path(path).resolve()
        spec, base = read(path), path.parent
        self.work, self.runs = (base / spec[k] for k in ("work", "runs"))
        self.settings = {}
        for entry in spec["settings"]:
            key = tuple(entry[k] for k in ("dataset", "teacher", "student"))
            if key not in SETTINGS:
                continue
            setting = step3.Setting(entry, base)
            if (key in self.settings or setting.g["input_resolution"] != 352 or setting.kd_weight != 0.25
                    or setting.g["method_params"].get("global_target", "formal_raw") != "formal_raw"):
                raise ValueError(f"duplicate or incompatible development G setting {key}")
            self.settings[key] = setting
        if set(self.settings) != set(SETTINGS):
            raise ValueError(f"missing diagnostic settings {set(SETTINGS) - self.settings.keys()}")
        listing = base / spec["step3_job_configs"]
        self.templates = {}
        for item in read(listing):
            cfg = read(listing.parent / item)
            name = cfg["run_name"]
            if name in self.templates:
                raise ValueError(f"duplicate step-3 run {name}")
            self.templates[name] = cfg


def _scale_keys(setting):
    common = ("region_uniform", "crop_replay")
    if setting.teacher == "dinov2":
        return (*common, "region_sdd", *diag.REPLAY_VARIANTS)
    return (*common, "region_rank")


def _teacher_files(setting):
    directory = Path(setting.g["formal_head_path"]).parent
    return [directory / name for name in ("teacher_report.json", "oof_heads.npz", "oof_view_logits.npz",
                                           "formal_view_logits.npz")]


def _teacher_command(setting, absent):
    # A partially returned teacher directory can already contain immutable artifacts.
    # Regenerate in an empty staging directory and copy just the missing files.
    g = setting.g
    args = ["python", "-m", "experiments.ravd.teacher_pipeline", "--manifest", g["manifest_path"],
            "--image-root", g["image_root"], "--teacher",
            "dinov2_vitb14" if setting.teacher == "dinov2" else "tv_vit_b16"]
    command = shlex.join(args) + ' --weights "$TEACHER_WEIGHTS" --out "$stage"'
    if setting.teacher == "dinov2":
        command += ' --hub-dir "$HUB_DIR"'
    copies = [f'cp -n "$stage/{p.name}" {shlex.quote(str(p))}' for p in absent]
    # Reuse any original caches and sidecars, including their recorded extraction code hashes.
    reuse = ('for cache in train_global train_views val_global val_views; do '
             'if [ -f "$teacher_dir/$cache.npz" ] && [ -f "$teacher_dir/$cache.json" ]; then '
             'ln -s "$teacher_dir/$cache.npz" "$teacher_dir/$cache.json" "$stage/" || exit 1; fi; done')
    steps = [f"teacher_dir={shlex.quote(str(absent[0].parent.resolve()))}", 'mkdir -p "$teacher_dir"',
             'stage=$(mktemp -d)', '''trap 'rm -rf -- "$stage"' EXIT''', reuse, command, *copies]
    return "(" + " && ".join(steps) + ")"


def missing(spec):
    report = {}
    for setting in spec.settings.values():
        entries = []
        absent = [p for p in _teacher_files(setting) if not p.is_file()]
        if absent:
            command = _teacher_command(setting, absent)
            entries.extend({"file": str(p), "command": command} for p in absent)

        def add(path, command):
            if not path.is_file():
                mkdir = "mkdir -p " + shlex.quote(str(path.parent)) + " && " if not path.parent.is_dir() else ""
                entries.append({"file": str(path), "command": mkdir + command})

        for kind in (("crop", "edges") if setting.teacher == "vitb16" else ("crop",)):
            add(setting.target(kind), step3._commands(setting, kind=kind))
        for key in _scale_keys(setting):
            if key in diag.REPLAY_VARIANTS:
                command = ["python", "-m", "experiments.ravd.single_training", "--base", str(setting.g_path),
                           "--method", "crop_replay", "--targets", str(setting.target("crop")),
                           "--out", str(setting.scale(key))]
                for param, value in diag.REPLAY_VARIANTS[key].items():
                    command.extend(("--" + param.replace("_", "-"), value))
                add(setting.scale(key), shlex.join(command))
            else:
                add(setting.scale(key), step3._commands(setting, scale=key))
        if entries:
            report[setting.tag] = entries
    return report


def _check_pairing(setting):
    reference = read(setting.scale("crop_replay"))
    for key in _scale_keys(setting):
        report = read(setting.scale(key))
        if (report["seed"] != 17 or len(report["image_ids"]) != 8
                or any(len(ids) != setting.g["batch_size"] for ids in report["image_ids"])
                or any(report[k] != reference[k] for k in ("initial_state_sha256", "image_ids"))):
            raise ValueError(f"{setting.tag}: unpaired gradient calibration {key}")


def _config(spec, fit):
    setting = spec.settings[fit.dataset, fit.teacher, "mnv3l"]
    template = spec.templates.get(fit.source_name)
    if template is None:
        raise ValueError(f"missing step-3 template {fit.source_name}")
    cfg = {**template, "method_params": dict(template["method_params"])}
    expected_method = "A" if fit.source_row == "G_025" else fit.source_row.removesuffix("_x25")
    if (cfg["method"] != expected_method or cfg["seed"] != fit.seed or cfg["dataset"] != fit.dataset
            or cfg.get("recipe") != ("strong" if fit.strong else None) or train.WALL_CLOCK_LIMIT in cfg
            or cfg["epochs"] != (60 if fit.strong else 20) or cfg["selection_metric"] != "macro_recall"
            or cfg["input_resolution"] != 352 or cfg["student_backbone"] != step3.STUDENTS["mnv3l"]
            or cfg["method_params"].get("kd_weight", 0.25) != 0.25
            or any(cfg[k] != setting.g[k] for k in ("manifest_path", "formal_head_path", "pretrained_state_path",
                                                      "teacher_global_cache", "teacher_view_cache"))):
        raise ValueError(f"incompatible step-3 template {fit.source_name}")
    params = cfg["method_params"]
    if expected_method == "A" and (cfg["coef_a"] or cfg["coef_b"]):
        raise ValueError(f"unexpected G coefficients in {fit.source_name}")
    expected_params = {} if expected_method == "A" else {"scale_multiplier": 0.25}
    if expected_method == "replay_region_rank":
        expected_params["rank_scale_multiplier"] = 0.25
    if {k: v for k, v in params.items() if k != "kd_weight"} != expected_params:
        raise ValueError(f"unexpected parameters in {fit.source_name}")
    if expected_method != "A":
        scale = "crop_replay" if expected_method == "replay_region_rank" else expected_method
        paths = {"gradient_scale_path": setting.scale(scale), "region_targets_path": setting.target("crop")}
        if expected_method == "replay_region_rank":
            paths.update(rank_gradient_scale_path=setting.scale("region_rank"), edge_targets_path=setting.target("edges"))
        if any(Path(cfg[k]).resolve() != p.resolve() for k, p in paths.items()):
            raise ValueError(f"step-3 targets or scales differ from setting {setting.tag}")

    if fit.row in ("G_cal", "G_oof", "region_uniform_cal"):
        params["global_target"] = "oof_cal" if fit.row == "G_oof" else "formal_cal"
    elif fit.row in diag.REPLAY_VARIANTS:
        params.update(diag.REPLAY_VARIANTS[fit.row])
        cfg.update(coef_a=0.25 * setting.ratio(fit.row), gradient_scale_path=str(setting.scale(fit.row)))
    elif fit.strong and fit.row != "crop_replay":
        cfg.update(method=fit.row, coef_a=0.25 * setting.ratio(fit.row), gradient_scale_path=str(setting.scale(fit.row)))
    elif fit.group == "D3" and fit.teacher == "vitb16" and fit.row == "crop_replay":
        cfg.update(method="crop_replay", coef_a=0.25 * setting.ratio("crop_replay"), coef_b=0)
        del cfg["edge_targets_path"], cfg["rank_gradient_scale_path"], params["rank_scale_multiplier"]
    cfg.update(run_name=fit.run_name, output_dir=str(spec.runs / f"diag_{fit.group}"))
    return train.validate_config(cfg)


def write_jobs(spec, *, queues=False):
    absent = missing(spec)
    if absent:
        raise ValueError("missing diagnostic inputs (run prepare):\n" +
                         "\n".join(i["file"] for items in absent.values() for i in items))
    for setting in spec.settings.values():
        _check_pairing(setting)
    groups = {k: [] for k in COUNTS}
    artifacts, checked = {}, set()
    for fit in fits():
        cfg = _config(spec, fit)
        name = fit.run_name + ".json"
        if name in artifacts or fit.run_name in spec.templates:
            raise ValueError(f"duplicate run name {fit.run_name}")
        # The training seed and output location do not enter the gradient-scale check.
        signature = json.dumps({k: v for k, v in cfg.items() if k not in ("seed", "output_dir", "run_name")},
                               sort_keys=True)
        if cfg["method"] != "A" and signature not in checked:
            single_training.check_calibrations(cfg)
            checked.add(signature)
        groups[fit.group].append(cfg)
        artifacts[name] = cfg
    counts = {k: len(v) for k, v in groups.items()}
    if counts != COUNTS or sum(counts.values()) != 190:
        raise ValueError(f"unexpected diagnostic matrix size {counts}")
    artifacts["diag_job_configs.json"] = [str(spec.work / name) for name in artifacts]
    if queues:
        for group, configs in groups.items():
            for old, queue in step3.queues(group, configs).items():
                name = "diag_" + old.removeprefix("step3_")
                artifacts[name + ".queue.json"] = {**queue, "queue_name": name}
    selection._publish(spec.work, artifacts)
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "configs", "queues"))
    parser.add_argument("spec", type=Path)
    args = parser.parse_args(argv)
    try:
        spec = Spec(args.spec)
        if args.command == "prepare":
            absent = missing(spec)
            print(json.dumps({"missing": absent}, indent=2, ensure_ascii=False))
            return int(bool(absent))
        print(json.dumps(write_jobs(spec, queues=args.command == "queues")))
    except (KeyError, ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
