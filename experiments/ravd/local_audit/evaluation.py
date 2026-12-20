"""Verified inference, anonymous export and paired family analysis."""
import argparse
from pathlib import Path

import numpy as np

from .. import nine_plan, single_stats
from ..gcal_plan import check, read
from ..target_audit.evaluation import infer, receipt
from .development import persist, verify
from .plan import ARMS, DATASETS, NEIGHBORHOOD, NEW, REUSED, SEEDS, WORK, contrasts, load


def authorize():
    commit, frozen = verify()
    check(read(WORK / "verified.json") == {"commit": commit}, "verification receipt")
    expected = {(d, a, s) for d in DATASETS for a in NEW for s in SEEDS}
    rows = frozen["runs"]
    check(len(rows) == len(expected) and {(r["dataset"], r["arm"], r["seed"]) for r in rows} == expected,
          "paired run coverage")
    return commit, frozen


def collect(commit, frozen):
    runs = {d: {a: {} for a in NEW} for d in DATASETS}
    datasets = {}
    for d in DATASETS:
        selections = []
        initial = {}
        for row in frozen["runs"]:
            if row["dataset"] != d:
                continue
            rec, file = receipt(commit, row, work=WORK)
            arm, seed = row["arm"], row["seed"]
            runs[d][arm][seed] = single_stats.load_predictions(file)
            selections.append(dict(arm=arm, seed=seed, epoch=row["epoch"], mr=rec["metrics"]["macro_recall"],
                                   regional_loss=row["regional_loss"]))
            if "initial_region" in row:
                initial[str(seed)] = row["initial_region"]
        aligned = single_stats.align(runs[d])
        check(list(aligned.seeds) == SEEDS and set(initial) == set(map(str, SEEDS)), "seed coverage")
        for item in selections:
            a, s = item["arm"], item["seed"]
            check(abs(float(aligned.metrics[a][s].macro_recall) - item["mr"]) < 1e-12, "inference MR")
            item["bits"] = "".join("1" if x else "0" for x in aligned.correct[a][SEEDS.index(s)])
        datasets[d] = dict(labels=aligned.labels.tolist(), selections=selections, initial_region=initial,
                           entropy=frozen["precheck"]["entropy"][d])
    persist(WORK / "audit_outcomes.json", dict(plan=frozen["plan"], datasets=datasets))
    return runs


def archived(runs, sources, index):
    """Accept only recalibrated selections keyed by the exact registered run names."""
    names = {r["name"] for src in sources.values() for rows in src["reuse"].values() for r in rows.values()}
    check(set(index) == names, "reference coverage")
    for d in DATASETS:
        check(set(runs[d]) == set(NEW), "new run coverage")
        for arm in REUSED:
            by_seed = runs[d][arm] = {}
            for s in SEEDS:
                row = sources[d]["reuse"][arm][str(s)]
                name = row["name"]
                ref = index[name]
                file = Path(ref["file"])
                check(file.parent.name == name and ref["view"] == "recal" and ref["epoch"] == row["epoch"], name)
                by_seed[s] = single_stats.load_predictions(file)
                metric = single_stats.align({arm: {s: by_seed[s]}}, n_seeds=1).metrics[arm][s]
                check(abs(float(metric.macro_recall * 100) - ref["mr_pct"]) < 1e-10, name)


def analyze(runs):
    spec = load()[1]["statistics"]
    check(set(runs) == set(DATASETS) and spec["draws"] == nine_plan.PLAN["statistics"]["n_boot"], "analysis plan")
    families = {f: [] for f in contrasts()}
    pairs = {(a, b): family for family, rows in contrasts().items() for a, b in rows.values()}
    streams = np.random.SeedSequence(spec["root"]).spawn(len(DATASETS))
    for d, stream in zip(DATASETS, streams, strict=True):
        arms = runs[d]
        check(set(arms) == set(ARMS) and all(set(v) == set(SEEDS) for v in arms.values()), "arm or seed coverage")
        seed = int(stream.generate_state(1, dtype=np.uint64)[0])
        for row in nine_plan._paired(arms, list(pairs), seed):
            for key in ("t", "df", "t_p"):
                del row[key]
            families[pairs[row["left"], row["right"]]].append(dict(row, dataset=d))
    for rows in families.values():
        nine_plan._adjust(rows)
        for r in rows:
            r["decision"] = ("unresolved" if r["q"] > spec["alpha"] or r["mean_pp"] == 0
                             else "positive" if r["mean_pp"] > 0 else "negative")
    unsupported = [r["left"] for r in families["neighborhood"]
                   if r["dataset"] == "aircraft" and r["right"] == "Gcal" and r["decision"] != "positive"]
    return dict(families=families, aircraft=dict(stable=not unsupported, unsupported=unsupported,
                                                 supported=len(NEIGHBORHOOD) - len(unsupported)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("infer", "export", "analyze"))
    parser.add_argument("--gpu", type=int, default=0)
    args = parser.parse_args()
    commit, frozen = authorize()
    if args.action == "infer":
        infer(commit, frozen["runs"], args.gpu, work=WORK)
    runs = collect(commit, frozen)
    if args.action == "analyze":
        archived(runs, load()[0], read(WORK / "references.json"))
        persist(WORK / "analysis.json", analyze(runs))


if __name__ == "__main__":
    main()
