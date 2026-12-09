"""Generate the 30 BN runs from completed diag_R4 configurations and the checkpoint inventory."""
from __future__ import annotations

import argparse
from pathlib import Path

from experiments.ravd import selection, train
from . import RESOLUTION, STUDENT_BACKBONE
from .bn_diagnostic import read
from .jobs_c import MODERN_EPOCHS, MODERN_RECIPE, e4_jobs


def matrix():
    for job in e4_jobs():
        if job.arm not in ("crop_replay", "region_uniform"):
            continue
        groups = ("val_recal", "crop_bn_batch") if job.arm == "crop_replay" else ("val_recal",)
        for group in groups:
            name = f"bnfix_{group}_{job.tag}_{job.arm}_s{job.seed}"
            yield name, group, job


def config_for(original, name, group, job):
    if (original["run_name"], original["dataset"], original["method"], original["seed"], original["recipe"],
        original["input_resolution"], original["student_backbone"], original["epochs"], original["selection_metric"]) != (
            job.run_name, job.dataset, job.arm, job.seed, MODERN_RECIPE, RESOLUTION, STUDENT_BACKBONE,
            MODERN_EPOCHS, "macro_recall"):
        raise ValueError(f"unexpected E4 configuration for {job.run_name}")
    batch = group == "crop_bn_batch"
    return train.validate_config({**original, "run_name": name, "val_bn_recal": True,
                                  "selection_source": "raw" if batch else "recal",
                                  "crop_bn_mode": "batch_stats" if batch else "frozen"})


def generate(source, inventory, output):
    catalog = read(inventory)
    root = Path(catalog["directory"])
    entries = {row["run"]: row for row in catalog["runs"]}
    if len(entries) != len(catalog["runs"]):
        raise ValueError("duplicate E4 checkpoint inventory entry")
    files = {}
    jobs = []
    for name, group, job in matrix():
        item = entries[job.run_name]
        if ((item["dataset"], item["arm"], item["seed"], item["final_epoch"])
                != (job.dataset, job.arm, job.seed, MODERN_EPOCHS) or item["sizes"]["last.pt"] <= 0):
            raise ValueError(f"invalid checkpoint inventory entry for {job.run_name}")
        config = config_for(read(source / job.run_name / "config.json"), name, group, job)
        files[name + ".json"] = config
        jobs.append({"run_name": name, "group": group, "dataset": job.dataset, "arm": job.arm,
                     "seed": job.seed, "config": name + ".json", "original_run": job.run_name,
                     "original_last": str(root / job.run_name / "last.pt")})
    files["manifest.json"] = {"jobs": jobs}
    selection._publish(output, files)
    return output / "manifest.json"


def load_jobs(manifest):
    rows = read(manifest)["jobs"]
    expected = {name: (group, job) for name, group, job in matrix()}
    if len(rows) != len(expected) or {r["run_name"] for r in rows} != expected.keys():
        raise ValueError("expected the complete 30-run BN matrix")
    for row in rows:
        name = row["run_name"]
        group, job = expected[name]
        if (row["group"], row["dataset"], row["arm"], row["seed"], row["original_run"], row["config"]) != (
                group, job.dataset, job.arm, job.seed, job.run_name, name + ".json"):
            raise ValueError(f"incorrect BN matrix entry for {name}")
        if Path(row["original_last"]).parts[-2:] != (job.run_name, "last.pt"):
            raise ValueError(f"incorrect E4 checkpoint path for {name}")
    return rows


def checked_config(manifest, row, reference):
    cfg = read(manifest.parent / row["config"])
    name = row["run_name"]
    _, group, job = next(item for item in matrix() if item[0] == name)
    if cfg != config_for(read(reference / "config.json"), name, group, job):
        raise ValueError(f"configuration differs from its paired E4 run: {name}")
    return cfg


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="E4 run directories under diag_R4")
    p.add_argument("inventory", type=Path, help="BN diagnostic checkpoint_inventory.json")
    p.add_argument("output", type=Path, help="output directory for the configs and manifest.json")
    args = p.parse_args(argv)
    print(generate(args.source, args.inventory, args.output))


if __name__ == "__main__":
    main()
