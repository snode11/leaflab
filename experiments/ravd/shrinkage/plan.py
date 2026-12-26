"""Registered design and the archived endpoint runs of the six student and dataset pairs."""
from functools import lru_cache
from pathlib import Path

from .. import train
from ..cars_calibrated.plan import WORK as CARS
from ..gcal_plan import check, read
from ..nine_development import WORK as NINE
from ..swint_class_mean.plan import WORK as SWINT
from ..target_audit import controls as audit_controls, plan as audit_plan

HERE = Path(__file__).resolve().parent
WORK = Path("outputs/ravd/shrinkage")
SEEDS = [101, 211, 307, 401, 503]
BACKBONES = {"mobilenet_v3_large": "mnv3l", "swin_t": "swint"}
PAIRS = [(s, d) for s in ("mnv3l", "swint") for d in ("cars", "cub", "aircraft")]
FIXED = [.25, .5, .75]
XI = .02
GRID = [i / 10 for i in range(11)]
PLAN = dict(
    target="r = (1 - rho) * class mean + rho * aligned target at each of the nine sites. rho=0 is the archived "
           "calibrated class-mean run M, rho=1 the archived calibrated aligned run R. Everything else is inherited "
           "from M: calibrated global target, lambda, recipe, initialization, order, flips and epoch selection.",
    rule=dict(
        loss="Validation cross-entropy of the whole-image logits after fitting one inverse temperature at every "
             "weight vector. MNv3-L recomputes BN statistics on training images at every weight vector.",
        endpoints="Epoch-60 weights of M and R with the same seed, v = R - M.",
        slopes=f"Central differences with step {XI} at rho=0 and rho=1, averaged over five seeds before the ratio.",
        rho="clip(a0 / (a0 - a1), 0, 1) rounded to three decimals. Keep the value among 0, rho and 1 with the lowest "
            "seed-averaged loss. If a0 - a1 <= 0 compare only 0 and 1. One rho per pair."),
    arms="Rule: five seeds at the selected rho. If it is 0 or 1 the rule returns the archived endpoint. "
         "Fixed: five seeds at each of 0.25, 0.5 and 0.75 for every pair.",
    test=dict(root=20270801, draws=20000, alpha=.05, contrasts=["H-G", "H-R", "H-M"],
              family="Rule student H against calibrated G, R and M on six pairs, one BH family of 18. "
                     "Also report BY and Holm. H supports the method on a pair only if all three are positive "
                     "with q <= 0.05. Fixed rho students are descriptive.",
              sampling="Paired seeds and within-class images, as in the calibrated Cars analysis."),
    disclosure="All test results of G, R and M were seen at design time. rho uses training and validation data only.",
    failures="Retry OOM and crashes unchanged. Retry a nonfinite run once unchanged. No substitution or tuning.")


@lru_cache(maxsize=1)
def endpoints():
    """Map (student, dataset, seed, M or R) to the identity of its archived run."""
    rows = {}

    def add(student, dataset, seed, arm, work, name, digest, epoch):
        rows[student, dataset, seed, arm] = dict(run_name=name, folder=str(work / "runs" / name),
                                                 config_sha256=digest, epoch=epoch)

    arms = {"Rc": "R", "Mc": "M"}
    for work in (CARS, SWINT):
        for r in read(HERE.parent / work.name / "frozen.json")["runs"]:
            if r["arm"] in arms:
                add(r.get("student", "swint"), r.get("dataset", "cars"), r["seed"], arms[r["arm"]],
                    work, r["run_name"], r["config_sha256"], r["epoch"])
    sources, _ = audit_plan.load()
    means = {(r["dataset"], r["seed"]): r for r in read(HERE.parent / "target_audit/frozen.json")["runs"]
             if r["arm"] == "Mc"}
    for d in audit_plan.DATASETS:
        for seed in SEEDS:
            r = sources[d]["reuse"]["Rc00"][str(seed)]
            add("mnv3l", d, seed, "R", NINE, r["name"], r["config_sha256"], r["epoch"])
            c = audit_controls.config(sources[d], "Mc", seed)
            row = means[d, seed]
            check(row["run_name"] == c["run_name"], c["run_name"])
            add("mnv3l", d, seed, "M", audit_plan.WORK, c["run_name"], train.config_sha256(c), row["epoch"])
    check(set(rows) == {(*p, s, a) for p in PAIRS for s in SEEDS for a in "MR"}, "endpoint coverage")
    return rows
