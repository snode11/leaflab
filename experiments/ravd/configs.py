"""Build RAVD training configurations from a ravd_paths_v1 dataset inventory."""
from __future__ import annotations

from copy import deepcopy
import os
from pathlib import Path
import re

from . import jobs, selection, train


# RAVD冻结配置v0.md §2 (optimizer, batching and epoch selection), §§3–6 (no relative loss).
_TRAIN_DEFAULTS = {
    "batch_size": 12,
    "epochs": 20,
    "lr_head": 1e-3,
    "lr_encoder": 1e-4,
    "weight_decay": 1e-4,
    "drop_last": False,
    "selection_metric": "macro_recall",
    "coef_b": 0,
}
# RAVD冻结配置v0.md §§2, 8. MobileNetV3-Small has fixed trainable blocks in students.py.
_RESNET_STAGES = ("layer4",)
# Single-view geometry and the index of the first trainable feature block.
_SINGLE_VIEW_DEFAULTS = {
    "mobilenet_v3_large": {"input_resolution": 352, "trainable_stages": 12},
    "efficientnet_b0": {"input_resolution": 256, "trainable_stages": 6},
    "swin_t": {"input_resolution": 224, "trainable_stages": 0},
}
# RAVD冻结配置v0.md §8. The single-view L and A baselines have no per-view loss term.
_SINGLE_VIEW_COEF_A = 0
_BACKBONES = {"mobilenet_v3_small": "mnv3s", "resnet18": "rn18",
              "mobilenet_v3_large": "mnv3l", "efficientnet_b0": "effb0", "swin_t": "swint"}
_NAME = re.compile(r"[A-Za-z0-9_.-]+")
_TRAIN_PATHS = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
                "image_root")
_DATASET_FIELDS = {*_TRAIN_PATHS, "weights_dir", "pretrained_state_path", "teacher_report_path"}


def _path_string(value, field):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"{field} must be a nonempty path string without NUL")


def load_paths(path: str | Path) -> dict:
    """Read {schema, datasets}. Each dataset maps available backbone names to state paths.

    teacher_report_path may be null until the report is available. Path strings retain
    their original spelling and may refer to files on the training host.
    """
    paths = selection._json(Path(path).read_bytes())
    jobs._fields(paths, {"schema", "datasets"}, "paths")
    if paths["schema"] != "ravd_paths_v1":
        raise ValueError("expected schema ravd_paths_v1")
    datasets = paths["datasets"]
    if not isinstance(datasets, dict) or not datasets:
        raise ValueError("datasets must be a nonempty object")
    for name, entry in datasets.items():
        if not _NAME.fullmatch(name):
            raise ValueError(f"invalid dataset name {name!r}")
        jobs._fields(entry, _DATASET_FIELDS, name)
        for key in (*_TRAIN_PATHS, "weights_dir", "teacher_report_path"):
            if key == "teacher_report_path" and entry[key] is None:
                continue
            _path_string(entry[key], f"{name}.{key}")
        states = entry["pretrained_state_path"]
        if not isinstance(states, dict) or not states or states.keys() - _BACKBONES.keys():
            raise ValueError(f"{name}.pretrained_state_path must map supported backbones to paths")
        for backbone, state in states.items():
            _path_string(state, f"{name}.pretrained_state_path.{backbone}")
    return paths


def base_config(paths: dict, dataset: str, backbone: str, seed: int, run_name: str,
                output_dir: str | Path, **overrides) -> dict:
    """Build common fields. run_name supplies the configuration label, e.g. B_a0.5.

    Common inputs and training settings accept explicit overrides. weights_dir is
    carried to method_config, which produces the complete train.validate_config input.
    """
    if dataset not in paths["datasets"]:
        raise ValueError(f"dataset {dataset!r} is missing from paths")
    entry = paths["datasets"][dataset]
    if backbone not in _BACKBONES or backbone not in entry["pretrained_state_path"]:
        raise ValueError(f"no supported pretrained_state_path for {dataset}/{backbone}")
    if not isinstance(run_name, str) or not _NAME.fullmatch(run_name):
        raise ValueError("run_name label must match [A-Za-z0-9_.-]+")
    common = {
        **_TRAIN_DEFAULTS,
        **{key: entry[key] for key in (*_TRAIN_PATHS, "weights_dir")},
        "pretrained_state_path": entry["pretrained_state_path"][backbone],
        "trainable_stages": list(_RESNET_STAGES) if backbone == "resnet18" else None,
        **_SINGLE_VIEW_DEFAULTS.get(backbone, {}),
        **({"development_only": True} if dataset == "cars" else {}),
    }
    unknown = overrides.keys() - common.keys() - {"view_target_logits_path", "global_teacher_source"}
    if unknown:
        raise ValueError(f"unknown base_config overrides: {sorted(unknown)}")
    return {
        **common,
        **deepcopy(overrides),
        "dataset": dataset,
        "student_backbone": backbone,
        "seed": seed,
        "run_name": f"{dataset}_{_BACKBONES[backbone]}_{run_name}_s{seed}",
        "output_dir": os.fspath(output_dir),
    }


def oof_view_logits_path(formal_head_path: str) -> str:
    return str(Path(formal_head_path).with_name("oof_view_logits.npz"))


def _weight_table_path(directory, table, field):
    filename = os.fspath(table)
    _path_string(filename, field)
    if os.path.basename(filename) != filename or filename in (".", ".."):
        raise ValueError(f"{field} must be a single filename in weights_dir")
    return os.path.join(directory, filename)


def method_config(base: dict, method: str, method_params: dict, coef_a: float,
                  weight_table: str | Path | None = None, weight_table_nc: str | Path | None = None) -> dict:
    """Complete a training config. Single-view L and A require zero coef_a.

    Both weight tables take single filenames in weights_dir.
    """
    config = deepcopy(base)
    directory = config.pop("weights_dir")
    table_path = None
    if weight_table is not None:
        table_path = _weight_table_path(directory, weight_table, "weight_table")
    config.update(method=method, method_params=deepcopy(method_params), coef_a=coef_a,
                  weight_table_path=table_path)
    if weight_table_nc is not None:
        config["weight_table_nc_path"] = _weight_table_path(directory, weight_table_nc, "weight_table_nc")
    config = train.validate_config(config)
    if (config["student_backbone"] in _SINGLE_VIEW_DEFAULTS and method in ("L", "A")
            and config["coef_a"] != _SINGLE_VIEW_COEF_A):
        raise ValueError("coef_a must be zero for a single-view student")
    return config
