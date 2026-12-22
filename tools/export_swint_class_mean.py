"""Export the Swin-T class-mean study to the anonymous evidence package, without machine paths."""
import argparse
import json
from pathlib import Path

from experiments.ravd.swint_class_mean.plan import WORK, load

INPUTS = Path("paper/ijcai2027/evidence/inputs")
REUSED = ("model_id", "run_name", "epoch", "mr_pct")


def package():
    refs, plan = load()
    plan = {k: v for k, v in plan.items() if k not in ("targets", "references_sha256")}
    plan["reuse"] = {d: {arm: {s: {k: row[k] for k in REUSED} for s, row in seeds.items()}
                         for arm, seeds in arms.items()} for d, arms in refs["runs"].items()}
    datasets = json.loads((WORK / "outcomes.json").read_bytes())
    return {"plan": plan, "outcomes": dict(plan=plan, datasets=datasets),
            "report": json.loads((WORK / "analysis.json").read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare the package with the local return")
    args = parser.parse_args()
    for name, value in package().items():
        path = INPUTS / f"swint_class_mean_{name}.json"
        text = json.dumps(value, indent=2, allow_nan=False) + "\n"
        if "/home/" in text or "sha256" in text:
            raise SystemExit(f"{name} still holds a machine path or hash")
        if args.check:
            if json.loads(path.read_bytes()) != value:
                raise SystemExit(f"{path} differs from the local return")
        elif name != "report":  # The evidence script computes the report from the outcomes.
            path.write_text(text, encoding="utf-8")
    print("Package matches the local return" if args.check else "Exported the plan and outcomes")


if __name__ == "__main__":
    main()
