"""Recompute CUB step-one validation macro recall per seed from saved selected predictions."""
import json
from fractions import Fraction
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent.parent
G_DIR = HERE.parent / "20261204_确认与复现" / "runs"
R_DIR = HERE / "step1_raw" / "runs" / "single_image_region_dev"
SEEDS = (17, 29)


def macro(path):
    with np.load(path, allow_pickle=False) as a:
        y, p, ids = a["labels"], a["fused_probs"], a["image_ids"]
    support = np.bincount(y, minlength=200)
    assert len(ids) == 1000 and np.all(support == 5)
    hits = np.bincount(y[p.argmax(1) == y], minlength=200)
    return Fraction(int(hits.sum()), 5 * 200), ids.tolist(), y.tolist()


def run(name, s):
    d = G_DIR if name == "G" else R_DIR
    run_name = f"cub_mnv3l_sv_lr1e-04_s{s}" if name == "G" else f"cub_mnv3l_{name}_s{s}"
    return macro(d / run_name / "val_predictions_selected.npz"), run_name


def pair(name):
    return [run(name, s) for s in SEEDS]


g = pair("G")
ref = [(x[0][1], x[0][2]) for x in g]
rows = {}
names = ["G", "mixup", "cutmix"] + [f"{m}_x{k}" for m in ("whole_ensemble", "region_uniform", "crop_replay",
                                                        "patch_region") for k in (25, 100)] + ["region_vfixed_x25"]
for n in names:
    p = pair(n)
    for i, ((score, ids, y), _) in enumerate(p):
        assert (ids, y) == ref[i], n
    scores = [x[0][0] for x in p]
    diffs = [(a - b[0][0]) * 100 for a, b in zip(scores, g)]
    rows[n] = {"by_seed": [float(x * 100) for x in scores], "mean": float(sum(scores) / 2 * 100),
               "vs_G_by_seed_pp": [float(d) for d in diffs], "vs_G_mean_pp": float(sum(diffs) / 2),
               "sources": [str(Path("..") / ("../20261204_确认与复现/runs" if n == "G" else "step1_raw/runs/single_image_region_dev") / r) for _, r in p]}
print(json.dumps(rows, indent=1, ensure_ascii=False))
