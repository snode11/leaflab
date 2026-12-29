"""Exact configuration derivation and inverse verification for CUB RepR and RepM."""
from __future__ import annotations

from .. import train
from ..gcal_plan import check
from .plan import BACKBONES, COEF_A, DATASET, NEW_ARMS, RESOLUTIONS, SEEDS, STUDENTS, VIEWS, WORK, load, native

_STUDENTS_BY_BACKBONE = {backbone: student for student, backbone in BACKBONES.items()}


def config(refs: dict, student: str, arm: str, seed: int) -> dict:
    check(student in STUDENTS and arm in NEW_ARMS and type(seed) is int and seed in SEEDS,
          "unregistered replay_class_mean cell")
    base = native(refs, student, seed)
    check(base["dataset"] == DATASET and base["method"] == "crop_replay"
          and base["student_backbone"] == BACKBONES[student]
          and base["input_resolution"] == RESOLUTIONS[student]
          and base["coef_a"] == COEF_A[student]
          and base["crop_bn_mode"] == "frozen"
          and base["recipe"] == "modern_ft"
          and base["epochs"] == 60
          and base["selection_metric"] == "macro_recall"
          and base["selection_source"] == VIEWS[student]
          and base["val_bn_recal"] is (student == "mnv3l")
          and base["method_params"] == {"kd_weight": 0.25, "scale_multiplier": 0.25}
          and "control_targets_path" not in base, "archived crop_replay template mismatch")
    params = dict(base["method_params"], global_target="formal_cal")
    c = dict(
        base,
        run_name=f"replay_class_mean_{student}_{arm}_s{seed}",
        output_dir=str((WORK / "runs").resolve()),
        method_params=params,
        replay_class_mean_arm=arm,
    )
    if arm == "RepM":
        params["replay_target"] = "class_mean"
        c["control_targets_path"] = refs["targets"]["control_targets_path"]
    return c


def validate(c: dict) -> None:
    refs = load()
    arm = c.get("replay_class_mean_arm")
    backbone = c.get("student_backbone")
    seed = c.get("seed")
    check(c.get("dataset") == DATASET and backbone in _STUDENTS_BY_BACKBONE
          and arm in NEW_ARMS and type(seed) is int and seed in SEEDS
          and isinstance(c.get("method_params"), dict),
          "unregistered replay_class_mean dataset, student, arm or seed")
    student = _STUDENTS_BY_BACKBONE[backbone]
    expected = config(refs, student, arm, seed)
    check(train._json_sha256(c) == train._json_sha256(expected),
          "unregistered replay_class_mean configuration")


def specs(refs: dict, queue: str):
    check(queue in ("anchors", "paired"), "unknown queue")
    if queue == "anchors":
        for student in STUDENTS:
            c = native(refs, student, 101)
            c.update(run_name=f"anchor_cub_{student}_crop_replay_s101",
                     output_dir=str((WORK / "runs").resolve()))
            yield student, "anchor", train.validate_config(c)
        return
    for student in STUDENTS:
        for seed in SEEDS:
            for arm in NEW_ARMS:
                yield student, arm, train.validate_config(config(refs, student, arm, seed))
