"""Exact configuration derivation and inverse verification against W8 identities."""
from .. import train
from ..gcal_plan import check
from .plan import BASE, DATASETS, NEW, SEEDS, WORK, load


def recipe(c):
    check(c["student_backbone"] == "swin_t" and c["input_resolution"] == 224 and c["recipe"] == "modern_ft"
          and c["epochs"] == 60 and c["selection_metric"] == "macro_recall" and c["selection_source"] == "raw"
          and c["val_bn_recal"] is False and c["development_only"] is True, "Swin-T raw recipe")


def config(base, arm, target):
    d, seed = base["dataset"], base["seed"]
    check(d in DATASETS and seed in SEEDS and (arm in NEW or (arm == "anchor" and seed == 101)), "arm or seed")
    recipe(base)
    owner = "G" if arm == "Gc" else "R"
    check(base["method"] == BASE[owner][2] and "global_target" not in base["method_params"], "native method")
    c = dict(base, run_name=f"swint_class_mean_{d}_{arm}_s{seed}", output_dir=str((WORK / "runs").resolve()))
    if arm in ("M", "Mc"):
        c.update(method="region_uniform_class_mean", control_targets_path=target["control_targets_path"])
    if arm in ("Gc", "Rc", "Mc"):
        c["method_params"] = dict(base["method_params"], global_target="formal_cal")
    if arm == "Mc":
        c["swint_class_mean_arm"] = arm
    return c


def validate(c, arm="Mc"):
    """Recover the native config hash without access to the server calibration file."""
    check(isinstance(c["method_params"], dict), "method_params must be an object")
    refs, plan = load()
    d, seed = c["dataset"], c["seed"]
    check(d in DATASETS and type(seed) is int and seed in SEEDS, "unregistered dataset or seed")
    owner = "G" if arm == "Gc" else "R"
    ref = refs["runs"][d][owner][str(seed)]
    base = dict(c, run_name=ref["run_name"], method=BASE[owner][2], method_params=dict(c["method_params"]))
    base.pop("swint_class_mean_arm", None)
    base.pop("control_targets_path", None)
    base["method_params"].pop("global_target", None)
    check(train.config_sha256(base) == ref["config_sha256"], "archived configuration drift")
    expected = config(base, arm, plan["targets"][d])
    check(train._json_sha256(c) == train._json_sha256(expected), "unregistered Swin-T configuration")
