"""Export the calibrated Cars study to the anonymous evidence package, without machine paths."""
import argparse
import json
from pathlib import Path

from experiments.ravd.cars_calibrated.plan import PLAN, WORK

INPUTS = Path("paper/ijcai2027/evidence/inputs")
DISCLOSURE = ("At design, the uncalibrated MNv3-L test results on Cars and all CUB and Aircraft test results "
              "were visible. Existing test families and decisions are unchanged.")
INTERPRETATION = ("Both Rc-Gc and Rc-Mc must be positive with BH q<=0.05 to support local detail. Every direction is "
                  "reported, with the count over six student-dataset pairs. No equivalence or between-student tests.")


def package():
    keep = ("dataset", "students", "seeds", "arms", "design", "recipe", "calibration", "checks", "failures", "statistics")
    weights = {s: {json.loads((WORK / f"configs/cars_calibrated_{s}_{arm}_s{seed}.json").read_bytes())["coef_a"]
                   for arm in ("Rc", "Mc") for seed in PLAN["seeds"]} for s in PLAN["students"]}
    if any(len(w) != 1 for w in weights.values()):
        raise SystemExit("A student must share one regional coefficient across targets and seeds")
    plan = dict({k: PLAN[k] for k in keep}, epochs=60, regional_weight={s: w.pop() for s, w in weights.items()},
                interpretation=INTERPRETATION, disclosure=DISCLOSURE)
    return {"plan": json.loads(json.dumps(plan)), "outcomes": json.loads((WORK / "outcomes.json").read_bytes())}


def check_report(report, returned):
    """The anonymous recomputation must equal the returned analysis, whose unresolved label is Chinese."""
    label = {"未能分辨": "unresolved"}
    family = [dict(r, decision=label.get(r["decision"], r["decision"])) for r in returned["family"]]
    pairs = {k: v["both"] for k, v in report["both_tests"].items()}
    if (report["family"] != family or report["mean_mr_pct"] != returned["mean_mr_pct"]
            or pairs != returned["simultaneous"] or report["passed"] != returned["passed"]):
        raise SystemExit("The evidence report differs from the returned analysis")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the package with the local return")
    args = parser.parse_args()
    for name, value in package().items():
        path = INPUTS / f"cars_calibrated_{name}.json"
        text = json.dumps(value, indent=2, allow_nan=False) + "\n"
        if "/home/" in text or "sha256" in text or not text.isascii():
            raise SystemExit(f"{name} still holds a machine path, a hash or non-English text")
        if not args.check:
            path.write_text(text, encoding="utf-8")
        elif json.loads(path.read_bytes()) != value:
            raise SystemExit(f"{path} differs from the local return")
    if args.check:
        check_report(json.loads((INPUTS / "cars_calibrated_report.json").read_bytes()),
                     json.loads((WORK / "analysis.json").read_bytes()))
    print("Package matches the local return" if args.check else "Exported the plan and outcomes")


if __name__ == "__main__":
    main()
