"""Shrunk targets and configurations derived from the archived class-mean runs."""
from .. import train
from ..gcal_plan import check
from .plan import BACKBONES, WORK, endpoints

ARMS = {("mnv3l", "cars"): "cars_calibrated_arm", ("swint", "cars"): "cars_calibrated_arm",
        ("swint", "cub"): "swint_class_mean_arm", ("swint", "aircraft"): "swint_class_mean_arm",
        ("mnv3l", "cub"): "audit_arm", ("mnv3l", "aircraft"): "audit_arm"}


def shrink(mean, aligned, rho):
    """Both endpoints are returned bit for bit because each weight is exactly 0 or 1 there."""
    return (1 - rho) * mean + rho * aligned


def run_name(student, dataset, rho, seed):
    return f"shrink_{student}_{dataset}_r{round(rho * 1000):04d}_s{seed}"


def config(mean, rho):
    """Derive one run from the calibrated class-mean configuration of the same pair and seed."""
    student = BACKBONES[mean["student_backbone"]]
    c = {k: v for k, v in mean.items() if k != ARMS[student, mean["dataset"]]}
    c.update(shrinkage_rho=float(rho), output_dir=str((WORK / "runs").resolve()),
             run_name=run_name(student, c["dataset"], rho, c["seed"]))
    return c


def validate(c):
    """Undo the derivation and compare with the archived class-mean configuration."""
    rho, dataset, seed = c["shrinkage_rho"], c["dataset"], c["seed"]
    student = BACKBONES.get(c["student_backbone"])
    check(type(rho) is float and 0 <= rho <= 1 and round(rho, 3) == rho, "shrinkage_rho needs three decimals in [0, 1]")
    check(type(seed) is int and (student, dataset, seed, "M") in endpoints(), "unregistered shrinkage pair or seed")
    row = endpoints()[student, dataset, seed, "M"]
    mean = {k: v for k, v in c.items() if k != "shrinkage_rho"}
    mean.update({"run_name": row["run_name"], ARMS[student, dataset]: "Mc"})
    check(c["run_name"] == run_name(student, dataset, rho, seed) and ARMS[student, dataset] not in c
          and train.config_sha256(mean) == row["config_sha256"], "configuration differs from the archived class-mean run")
