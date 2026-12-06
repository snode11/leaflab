"""Paired validation gate and registered comparisons in percentage points."""
from __future__ import annotations

from fractions import Fraction

from experiments.ravd import single_stats as stats
from .matrix import FAMILIES


def _gate_result(reg, differences):
    enabled = reg["validation_gate"]["enabled"]
    datasets = {}
    for pair, (seeds, deltas, mean) in zip(reg["primary_family"], differences, strict=True):
        datasets[pair["dataset"]] = {
            "student": pair["student"], "method": pair["a"], "comparator": pair["b"],
            "seed_ids": list(seeds), "per_seed_pp": list(map(float, deltas)),
            "mean_pp": float(mean), "mean_pp_exact": str(mean), "positive": mean > 0,
        }
    stop = enabled and not all(row["positive"] for row in datasets.values())
    return {"enabled": enabled, "datasets": datasets, "decision": "stop" if stop else "proceed"}


def gate(inputs):
    if inputs.split != "val":
        raise ValueError("the gate requires validation predictions")
    matrix = inputs.matrix
    differences = []
    for p in matrix.reg["primary_family"]:
        a, b = p["a"], p["b"]
        aligned = stats.align({m: inputs.series(p["dataset"], student=p["student"], method=m) for m in (a, b)},
                              len(matrix.seeds))
        deltas = [100 * (aligned.metrics[a][s].macro_recall - aligned.metrics[b][s].macro_recall)
                  for s in aligned.seeds]
        differences.append((aligned.seeds, deltas, sum(deltas) / len(deltas)))
    return _gate_result(matrix.reg, differences)


def analyze(inputs, *, include_matrix):
    matrix = inputs.matrix
    reg = matrix.reg
    datasets = {d: {} for d in reg["datasets"]}
    required = {(p["dataset"], p["student"], p[side])
                for field in FAMILIES for p in reg[field] for side in ("a", "b")}
    allowed = {e["run_name"] for e in inputs.entries if e["checkpoint_name"] == "selected.pt"}
    for key, names in matrix.series_names.items():
        dataset, student, method = key
        if key not in required:
            if not include_matrix or (inputs.split == "test" and not allowed.issuperset(names.values())):
                continue
        datasets[dataset][f"{student}/{method}"] = inputs.series(dataset, student=student, method=method)

    def contrasts(field):
        return [(p["dataset"], f"{p['student']}/{p['a']}", f"{p['student']}/{p['b']}") for p in reg[field]]

    spec = reg["statistics"]
    report, _ = stats.analyze(datasets, *(contrasts(field) for field in FAMILIES),
                              n_boot=spec["n_boot"], rng_seed=spec["rng_seed"], n_seeds=len(matrix.seeds),
                              alpha=spec["familywise_alpha"], threshold_pp=spec["h1"]["min_effect_pp"])
    for dataset in report["datasets"].values():
        students = {}
        for key, metrics in dataset.pop("methods").items():
            student, method = key.split("/", 1)
            students.setdefault(student, {})[method] = metrics
        dataset["students"] = students
    report["reported"] = report.pop("secondary")
    families = (report["h1"]["contrasts"], report["h2"]["contrasts"], report["reported"])
    for field, rows in zip(FAMILIES, families, strict=True):
        for p, row in zip(reg[field], rows, strict=True):
            row.update(name=p["name"], student=p["student"], method=p["a"], comparator=p["b"])
    for row in report["reported"]:
        row["direction_only"] = row["comparator"] == reg["methods"]["comparator"]["name"]
        if row["direction_only"]:
            delta = Fraction(row["point_estimate_pp_exact"])
            row["direction"] = "positive" if delta > 0 else "negative" if delta < 0 else "zero"
            for field in ("interval_pp", "fixed_models_interval_pp", "coverage", "quantile_levels", "family_size"):
                del row[field]
    if inputs.split == "val":
        report["gate"] = _gate_result(reg, (
            (r["per_seed"]["seed_ids"], r["per_seed"]["macro_recall_pp"], Fraction(r["point_estimate_pp_exact"]))
            for r in report["h1"]["contrasts"]))
    return report
