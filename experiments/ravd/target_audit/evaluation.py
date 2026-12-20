"""Single-GPU inference and anonymous correctness export after published selection verification."""
import argparse
import os
from pathlib import Path

from tools.gpu_pool import GpuLockManager, NvidiaSmiProbe
from .. import nine_evaluation, single_stats
from ..gcal_plan import check, read
from ..nine_development import git
from .development import LOCKS, persist, verify
from .plan import NEW, DATASETS, SEEDS, WORK


def authorize():
    commit, frozen = verify()
    check(read(WORK / "verified.json") == {"commit": commit}, "verification receipt")
    rows = frozen["runs"]
    expected = {(d, a, s) for d in DATASETS for a in NEW for s in SEEDS}
    check(len(rows) == len(expected) and {(r["dataset"], r["arm"], r["seed"]) for r in rows} == expected,
          "paired run coverage")
    return commit, frozen


def infer(commit, rows, gpu, *, work=WORK):
    sources = read(Path("outputs/ravd/nine/official.json"))
    persist(work / "official.json", {d: sources[d] for d in DATASETS})
    names = []
    for row in rows:
        name = row["run_name"]
        dest = work / "inference" / name
        if not dest.exists():
            names.append(name)
        else:
            receipt(commit, row, work=work)
    if not names:
        return
    locks = GpuLockManager(LOCKS)
    check((LOCKS / f"gpu{gpu}.lock").is_file() and locks.acquire(gpu), "shared GPU lock unavailable")
    try:
        snap = NvidiaSmiProbe().query((gpu,))[gpu]
        check(not snap.apps, "inference requires an idle GPU")
        os.environ["CUDA_VISIBLE_DEVICES"] = snap.uuid
        nine_evaluation.infer(commit, rows, names, work=work)
    finally:
        locks.release_all()


def receipt(commit, row, *, work=WORK):
    name = row["run_name"]
    path = work / "inference" / name
    rec = read(path / "run_record.json")
    file = path / "test_predictions_selected.npz"
    check(rec["commit"] == commit and rec["name"] == name and rec["epoch"] == row["epoch"]
          and rec["prediction_blob"] == git("hash-object", str(file)), name)
    return rec, file


def export(commit, frozen):
    datasets = {}
    for d in DATASETS:
        runs = {a: {} for a in NEW}
        selections = []
        for row in frozen["runs"]:
            if row["dataset"] != d:
                continue
            rec, file = receipt(commit, row)
            arm, seed = row["arm"], row["seed"]
            runs[arm][seed] = single_stats.load_predictions(file)
            selections.append(dict(arm=arm, seed=seed, epoch=row["epoch"], mr=rec["metrics"]["macro_recall"]))
        aligned = single_stats.align(runs)
        check(list(aligned.seeds) == SEEDS, "seed order")
        for item in selections:
            a, s = item["arm"], item["seed"]
            check(abs(float(aligned.metrics[a][s].macro_recall) - item["mr"]) < 1e-12, "inference MR")
            item["bits"] = "".join("1" if x else "0" for x in aligned.correct[a][SEEDS.index(s)])
        datasets[d] = dict(labels=aligned.labels.tolist(), selections=selections,
                           confidence_gaps=frozen["precheck"]["confidence_gaps"][d])
    persist(WORK / "audit_outcomes.json", dict(plan=frozen["plan"], datasets=datasets))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("infer", "export"))
    parser.add_argument("--gpu", type=int, default=0)
    args = parser.parse_args()
    commit, frozen = authorize()
    if args.action == "infer":
        infer(commit, frozen["runs"], args.gpu)
    export(commit, frozen)


if __name__ == "__main__":
    main()
