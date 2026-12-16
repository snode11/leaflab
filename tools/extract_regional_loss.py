"""Extract the logged regional loss of the main MNv3-L target substitutions.

Reads the archived per-epoch training histories of the CUB and Aircraft runs that
enter the main comparisons (RegKL, VFixed, Donor, ClassMean) and writes
paper/ijcai2027/evidence/inputs/regional_loss.json for the table generators.

The logged ``loss_components.local`` value is the regional term of the training
objective, T^2 times the mean KL over images and the nine grid sites, before it is
multiplied by the regional coefficient lambda. Each value is the mean over the
training minibatches of one epoch.

Run from the repository root:  python tools/extract_regional_loss.py [--check]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RETURNS = Path("outputs/ravd/returns")
OUT = Path("paper/ijcai2027/evidence/inputs/regional_loss.json")
MODELS = Path("paper/ijcai2027/evidence/models.csv")

SEEDS = (101, 211, 307, 401, 503)
DATASETS = ("cub", "aircraft")
ARMS = {
    "RegKL": ("20261208_E4_BN修正重跑/runs", "bnfix_val_recal_{ds}_dinov2_mnv3l_region_uniform_s{seed}"),
    "VFixed": ("20261209_E4机制对照结果/runs", "e4_mech_val_recal_{ds}_dinov2_mnv3l_region_uniform_vfixed_s{seed}"),
    "Donor": ("20261209_E4机制对照结果/runs", "e4_mech_val_recal_{ds}_dinov2_mnv3l_region_uniform_donor_s{seed}"),
    "ClassMean": (
        "20261210_补充实验汇总/runs/w3_reg_baselines",
        "w3_reg_baselines_{ds}_dinov2_mnv3l_region_uniform_class_mean_s{seed}",
    ),
}
EPOCHS = 60


def _read(path: Path) -> dict | list:
    return json.loads(path.read_bytes())


def _evidence_runs(root: Path) -> set[str]:
    import csv

    with (root / MODELS).open(newline="", encoding="utf-8") as stream:
        return {row["run_name"] for row in csv.DictReader(stream) if row["selected_view"] == "1"}


def extract(root: Path) -> dict:
    evidence_runs = _evidence_runs(root)
    datasets: dict[str, dict] = {}
    for ds in DATASETS:
        coef = None
        arms: dict[str, list] = {}
        for arm, (folder, pattern) in ARMS.items():
            records = []
            for seed in SEEDS:
                name = pattern.format(ds=ds, seed=seed)
                if name not in evidence_runs:
                    raise ValueError(f"{name} is not a selected model in {MODELS}")
                run = root / RETURNS / folder / name
                history = _read(run / "history.json")
                config = _read(run / "config.json")
                record = _read(run / "run_record.json")
                if len(history) != EPOCHS or [e["epoch"] for e in history] != list(range(1, EPOCHS + 1)):
                    raise ValueError(f"{name}: expected epochs 1..{EPOCHS}")
                if int(config["seed"]) != seed or config["dataset"] != ds:
                    raise ValueError(f"{name}: config does not match seed or dataset")
                if coef is None:
                    coef = float(config["coef_a"])
                elif float(config["coef_a"]) != coef:
                    raise ValueError(f"{name}: regional coefficient differs within {ds}")
                selected = int(record["selected_epoch"])
                local = [float(e["loss_components"]["local"]) for e in history]
                records.append({
                    "run_name": name,
                    "seed": seed,
                    "method": config["method"],
                    "selected_epoch": selected,
                    "local_epoch1": local[0],
                    "local_selected": local[selected - 1],
                    "local_final": local[-1],
                })
            arms[arm] = records
        datasets[ds] = {"coef_a": coef, "arms": arms}
    return {
        "description": (
            "Logged regional loss term (T^2 times mean KL over images and nine sites, before the "
            "regional coefficient) from per-epoch training histories, MNv3-L main target substitutions."
        ),
        "student": "mobilenet_v3_large",
        "teacher": "dinov2",
        "epochs": EPOCHS,
        "sources": sorted({f"{RETURNS.as_posix()}/{folder}" for folder, _ in ARMS.values()}),
        "datasets": datasets,
    }


def main(argv=None, *, root: Path = REPO) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="compare with the stored extract without writing")
    args = cli.parse_args(argv)
    text = json.dumps(extract(root), indent=2, ensure_ascii=False) + "\n"
    target = root / OUT
    if args.check:
        same = target.is_file() and target.read_text(encoding="utf-8") == text
        print("Regional loss extract matches." if same else f"{OUT} differs from the archived histories.")
        return 0 if same else 1
    target.write_text(text, encoding="utf-8")
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
