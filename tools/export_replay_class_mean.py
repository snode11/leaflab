"""Export the CUB crop-replay class-mean study to the anonymous evidence package, without machine paths."""
import argparse
import json
from pathlib import Path

from experiments.ravd.replay_class_mean.plan import PLAN, WORK

INPUTS = Path("paper/ijcai2027/evidence/inputs")
DISCLOSURE = ("At design, all preceding test results were visible, including uncalibrated crop replay on CUB. "
              "Existing test families and decisions are unchanged.")


def package():
    seeds, students = PLAN["seeds"], PLAN["students"]
    weights = {s: {json.loads((WORK / f"configs/replay_class_mean_{s}_{arm}_s{seed}.json").read_bytes())["coef_a"]
                   for arm in PLAN["new_arms"] for seed in seeds} for s in students}
    if any(w != {PLAN["settings"][s]["coef_a"]} for s, w in weights.items()):
        raise SystemExit("Both crop-replay arms must keep the registered coefficient of their student")
    settings = {s: {k: PLAN["settings"][s][k] for k in ("input_resolution", "epochs", "selection_source", "crop_bn_mode")}
                for s in students}
    plan = dict(dataset=PLAN["dataset"], teacher=PLAN["teacher"], students=students, seeds=seeds,
                new_arms=PLAN["new_arms"], reference_arms=["Gc", "Rc", "Mc"], settings=settings,
                regional_weight={s: w.pop() for s, w in weights.items()}, calibration=PLAN["calibration"],
                failures=PLAN["failures"], statistics=PLAN["statistics"], interpretation=PLAN["interpretation"],
                limitations=PLAN["limitations"], disclosure=DISCLOSURE)
    return {"plan": json.loads(json.dumps(plan)), "outcomes": json.loads((WORK / "outcomes.json").read_bytes())}


def check_report(report, returned):
    """The anonymous recomputation must equal the returned analysis."""
    both = {s: v["passes_both_tests"] for s, v in returned["verdicts"].items()}
    if (any(report[k] != returned[k] for k in ("mean_mr_pct", "per_seed_mr_pct", "families"))
            or {s: v["both"] for s, v in report["both_tests"].items()} != both):
        raise SystemExit("The evidence report differs from the returned analysis")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the package with the local return")
    args = parser.parse_args()
    for name, value in package().items():
        path = INPUTS / f"replay_class_mean_{name}.json"
        text = json.dumps(value, indent=2, allow_nan=False) + "\n"
        if "/home/" in text or "sha256" in text or not text.isascii():
            raise SystemExit(f"{name} still holds a machine path, a hash or non-English text")
        if not args.check:
            path.write_text(text, encoding="utf-8")
        elif json.loads(path.read_bytes()) != value:
            raise SystemExit(f"{path} differs from the local return")
    if args.check:
        check_report(json.loads((INPUTS / "replay_class_mean_report.json").read_bytes()),
                     json.loads((WORK / "analysis.json").read_bytes()))
    print("Package matches the local return" if args.check else "Exported the plan and outcomes")


if __name__ == "__main__":
    main()
