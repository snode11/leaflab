"""Extract the logged regional loss of the main MNv3-L target substitutions.

Reads the archived per-epoch training histories of the MNv3-L runs that enter the
main comparisons and the class-prior study (RegKL, VFixed, Donor, ClassMean, Perm and
Flat on CUB, Aircraft and Cars) and writes
paper/ijcai2027/evidence/inputs/regional_loss.json for the table generators.
Each selected epoch is checked against the archived Stage 1, Stage 2 and class-prior
reports.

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
REPORTS = tuple(
    Path("paper/ijcai2027/evidence/inputs") / name
    for name in ("stage1_report.json", "stage2_report.json", "prior_report.json")
)
FETCHED = "20261216_区域损失训练记录/runs"

SEEDS = (101, 211, 307, 401, 503)
DATASETS = ("cub", "aircraft", "cars")
ARM_NAMES = ("RegKL", "VFixed", "Donor", "ClassMean", "Perm", "Flat")
_MAIN_SUFFIX = {"RegKL": "", "VFixed": "_vfixed", "Donor": "_donor", "ClassMean": "_class_mean"}
_CUB_AIR = {
    "RegKL": ("20261208_E4_BN修正重跑/runs", "bnfix_val_recal_{ds}_dinov2_mnv3l_region_uniform_s{seed}"),
    "VFixed": ("20261209_E4机制对照结果/runs", "e4_mech_val_recal_{ds}_dinov2_mnv3l_region_uniform_vfixed_s{seed}"),
    "Donor": ("20261209_E4机制对照结果/runs", "e4_mech_val_recal_{ds}_dinov2_mnv3l_region_uniform_donor_s{seed}"),
    "ClassMean": (
        "20261210_补充实验汇总/runs/w3_reg_baselines",
        "w3_reg_baselines_{ds}_dinov2_mnv3l_region_uniform_class_mean_s{seed}",
    ),
}
_SOURCE_IDS = {
    _CUB_AIR["RegKL"][0]: "runs/main_substitutions",
    _CUB_AIR["VFixed"][0]: "runs/mechanism_controls",
    _CUB_AIR["ClassMean"][0]: "runs/regional_baselines",
    FETCHED: "runs/regional_loss_logs",
}
EPOCHS = 60


def run_source(ds: str, arm: str) -> tuple[str, str]:
    """Return the archive folder and run-name pattern of one dataset and arm."""
    if arm in ("Perm", "Flat"):
        return FETCHED, f"prior_{{ds}}_class_mean_{arm.lower()}_s{{seed}}"
    if ds == "cars":
        return FETCHED, f"w8_cars_dinov2_mnv3l_region_uniform{_MAIN_SUFFIX[arm]}_s{{seed}}"
    return _CUB_AIR[arm]


def _read(path: Path) -> dict | list:
    return json.loads(path.read_bytes())


def _evidence_runs(root: Path) -> set[str]:
    import csv

    with (root / MODELS).open(newline="", encoding="utf-8") as stream:
        return {row["run_name"] for row in csv.DictReader(stream) if row["selected_view"] == "1"}


def _archived_epochs(root: Path) -> dict[str, set[int]]:
    found: dict[str, set[int]] = {}

    def walk(node) -> None:
        if isinstance(node, dict):
            name = node.get("run_name") or node.get("run")
            if name and node.get("selected_epoch") is not None:
                found.setdefault(name, set()).add(int(node["selected_epoch"]))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for report in REPORTS:
        walk(_read(root / report))
    return found


def extract(root: Path) -> dict:
    evidence_runs = _evidence_runs(root)
    archived = _archived_epochs(root)
    datasets: dict[str, dict] = {}
    for ds in DATASETS:
        coef = None
        arms: dict[str, list] = {}
        for arm in ARM_NAMES:
            folder, pattern = run_source(ds, arm)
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
                if archived.get(name) != {selected}:
                    raise ValueError(f"{name}: selected epoch {selected} disagrees with the archived reports")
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
            "regional coefficient) from per-epoch training histories, MNv3-L target substitutions and "
            "class-prior controls."
        ),
        "student": "mobilenet_v3_large",
        "teacher": "dinov2",
        "epochs": EPOCHS,
        "sources": sorted({_SOURCE_IDS[run_source(ds, arm)[0]] for ds in DATASETS for arm in ARM_NAMES}),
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
