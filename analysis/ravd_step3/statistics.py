"""Frozen confirmatory families and paired contrasts between teachers."""
from __future__ import annotations

from fractions import Fraction

from experiments.ravd import single_stats as stats, single_step3, single_step3_jobs as jobs


def confirm(inputs):
    if inputs.split != "test":
        raise PermissionError("confirmation requires authorized test predictions")
    matrix = inputs.matrix
    reg = matrix.reg
    roles = {entry["name"]: role for role, entry in reg["methods"].items()}
    datasets = {name: {} for name in jobs.PRIMARY}

    def family(field):
        pairs = []
        for row in reg[field]:
            dataset, a, b = row["dataset"], row["a"], row["b"]
            for name in (a, b):
                if name not in datasets[dataset]:
                    datasets[dataset][name] = inputs.series(dataset, role=roles[name])
            pairs.append((dataset, a, b))
        return pairs

    h1, h2 = family("primary_family"), family("secondary_family")
    secondary, replication = [], {}
    for dataset in jobs.PRIMARY:
        a, b = (f"effb0/{matrix.role_name(role)}" for role in ("main", "comparator"))
        for name, role in ((a, "main"), (b, "comparator")):
            datasets[dataset][name] = inputs.series(dataset, role=role, student="effb0")
        secondary.append((dataset, a, b))
        replication[dataset] = (a, b)
        if not reg["methods"]["main"]["edge_ranking"]:
            for method in (jobs.SWAPPED_READOUT[matrix.role_method("main")], jobs.STRIP_CONTROL):
                datasets[dataset][method] = inputs.series(dataset, method=method)
                secondary.append((dataset, matrix.role_name("main"), method))
    spec = reg["statistics"]
    report, _ = stats.analyze(datasets, h1, h2, secondary,
                              n_boot=spec["n_boot"], rng_seed=spec["rng_seed"], n_seeds=len(matrix.seeds),
                              alpha=spec["familywise_alpha"], threshold_pp=spec["h1"]["min_effect_pp"])
    directions = {r["dataset"]: {"point_pp": r["point_estimate_pp"],
                                  "positive": Fraction(r["point_estimate_pp_exact"]) > 0}
                  for r in report["secondary"] if (r["method"], r["comparator"]) == replication[r["dataset"]]}
    report["efficientnet_b0"] = {"datasets": directions, "both_positive": all(r["positive"] for r in directions.values())}
    tested = report["h2"]["tested"]
    positive = {roles[r["comparator"]]: r["lower_bound_positive"] for r in report["h2"]["contrasts"]}
    image_specific = positive["fixed_mismatch"] and positive["cross_image_donor"]
    report["h2"]["claims"] = {"position_correspondence": positive["fixed_mismatch"],
                             "image_specific": image_specific if tested else None}
    if reg["methods"]["main"]["edge_ranking"]:
        report["h2"]["claims"]["deletion_readout"] = (
            image_specific and positive["direct_region_ranking"] and positive["same_strip_ranking"] if tested else None)
    return report


DINO = ("DINOv2/M", "DINOv2/G")
VIT = ("ViT/M", "ViT/G")
GATE = (single_step3.ENTROPY_GATE, jobs.BUDGET)


def teacher_contrasts(data, spec):
    """Return intervals and their replicate vectors in the shared bootstrap order."""
    draws = stats.bootstrap(data, (DINO, VIT, GATE), n_boot=spec["n_boot"], rng_seed=spec["rng_seed"])
    differences = {kind: draws[DINO][kind] - draws[VIT][kind] for kind in draws[DINO]}

    def paired(pair):
        return [100 * (data.metrics[pair[0]][s].macro_recall - data.metrics[pair[1]][s].macro_recall)
                for s in data.seeds]

    def summary(values, samples):
        point = sum(values) / len(values)
        alpha = spec["familywise_alpha"]
        band = stats.percentile_interval(samples["seeds_resampled"], 1, alpha)
        return {"point_pp": float(point), "point_pp_exact": str(point), "seed_ids": list(data.seeds),
                "per_seed_pp": list(map(float, values)), "coverage": 1 - alpha, "interval_pp": list(band),
                "fixed_models_interval_pp": list(stats.percentile_interval(samples["fixed_models"], 1, alpha)),
                "includes_zero": band[0] <= 0 <= band[1]}

    result = summary([a - b for a, b in zip(paired(DINO), paired(VIT))], differences)
    result["evidence"] = "区间跨零，证据不足" if result["includes_zero"] else "区间位于零的一侧"
    return {"difference_in_differences": result, "entropy_minus_uniform": summary(paired(GATE), draws[GATE])}, differences


def h3(inputs):
    matrix = inputs.matrix
    result = {}
    for dataset in jobs.PRIMARY:
        runs = {}
        for pair, teacher in ((DINO, jobs.STRONG_TEACHER), (VIT, jobs.WEAK_TEACHER)):
            runs[pair[0]] = inputs.series(dataset, teacher=teacher, role="main")
            runs[pair[1]] = inputs.series(dataset, teacher=teacher, method="A")
        for method in GATE:
            runs[method] = inputs.series(dataset, teacher=jobs.WEAK_TEACHER, method=method)
        data = stats.align(runs, len(matrix.seeds))
        result[dataset], _ = teacher_contrasts(data, matrix.reg["statistics"])
    aircraft = result["aircraft"]["difference_in_differences"]
    return {"datasets": result, "aircraft_direction_refuted": Fraction(aircraft["point_pp_exact"]) <= 0,
            "n_boot": matrix.reg["statistics"]["n_boot"], "rng_seed": matrix.reg["statistics"]["rng_seed"]}
