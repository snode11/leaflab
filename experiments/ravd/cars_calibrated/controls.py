"""Exact W8 derivations, including the single shared Swin-T gradient scale."""
import math
from statistics import median

from analysis.ravd_replay import w8_swint_jobs as w8
from .. import train
from ..gcal_plan import check, read
from .plan import METHODS, SEEDS, STUDENTS, WORK, load, native


def scale_path():
    return w8.calibration_file((WORK / "cal").resolve(), "cars", "region_uniform")


def swin_base(refs):
    paths = dict(refs["templates"]["cars"], pretrained_state_path=refs["templates"]["cub"]["pretrained_state_path"])
    return w8._base("cars", paths, (WORK / "runs").resolve())


def swin_coefficient(refs):
    base, path = swin_base(refs), scale_path()
    report = read(path)
    ratio = w8._check_positive_calibration(report, expected_method="region_uniform",
                                            batch_size=base["batch_size"], label=str(path))
    expected = {k: base[k] for k in ("dataset", "student_backbone", "trainable_stages",
                                      "input_resolution", "batch_size", "recipe")}
    for key in ("pretrained_state_path", "manifest_path", "formal_head_path", "teacher_global_cache"):
        expected[key] = refs["inputs"]["cub" if key == "pretrained_state_path" else "cars"][key]
    check(report["scale_inputs"] == expected and report["kd_weight"] == .25 and report["initial_state_sha256"]
          and report["target_sha256"] == refs["inputs"]["cars"]["region_targets_path"], "Swin-T scale inputs")
    g, r = report["global_norms"], report["auxiliary_norms"]
    value = w8.MECH_SCALE_MULTIPLIER * ratio
    check(len(g) == len(r) == 8 and all(math.isfinite(x) and x > 0 for x in g + r)
          and ratio == median(g) / median(r) and math.isfinite(value) and value > 0, "Swin-T gradient norms")
    return value


def config(refs, student, arm, seed):
    check(student in STUDENTS and arm in METHODS and type(seed) is int and seed in SEEDS, "unregistered Cars cell")
    c = native(refs, "cars", arm, seed)
    if student == "swint":
        base = swin_base(refs)
        c.update({k: base[k] for k in (*w8.TRAIN_PATHS, "input_resolution", "student_backbone",
                                       "trainable_stages", "val_bn_recal", "selection_source")})
        if arm != "Gc":
            c.update(coef_a=swin_coefficient(refs), gradient_scale_path=str(scale_path()))
        common = {k: v for k, v in base.items() if k not in ("method", "method_params", "coef_a",
                                                              "seed", "run_name", "output_dir")}
        check(all(c[k] == v for k, v in common.items()), "W8 Swin-T recipe")
    c.update(run_name=f"cars_calibrated_{student}_{arm}_s{seed}", output_dir=str((WORK / "runs").resolve()),
             method_params=dict(c["method_params"], global_target="formal_cal"))
    if arm == "Mc":
        c["cars_calibrated_arm"] = "Mc"
    return c


def validate(c):
    refs = load()
    students = {"mobilenet_v3_large": "mnv3l", "swin_t": "swint"}
    arms = {method: arm for arm, method in METHODS.items()}
    check(c["dataset"] == "cars" and c["student_backbone"] in students and c["method"] in arms,
          "unregistered Cars student, dataset or arm")
    expected = config(refs, students[c["student_backbone"]], arms[c["method"]], c["seed"])
    check(train._json_sha256(c) == train._json_sha256(expected), "unregistered Cars configuration")


def specs(refs, queue):
    check(queue in ("anchors", "paired"), "unknown queue")
    if queue == "anchors":
        for student, d in zip(STUDENTS, ("cars", "cub"), strict=True):
            c = native(refs, d, "Rc", 101)
            c.update(run_name=f"anchor_{d}_{student}_R_s101", output_dir=str((WORK / "runs").resolve()))
            yield student, "anchor", train.validate_config(c)
        return
    for student in STUDENTS:
        for seed in SEEDS:
            for arm in METHODS:
                yield student, arm, train.validate_config(config(refs, student, arm, seed))
