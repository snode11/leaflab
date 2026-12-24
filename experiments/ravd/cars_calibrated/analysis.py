"""Reconstruct the single Cars family from anonymous correctness vectors."""
import numpy as np

from .. import nine_plan, single_stats, train
from ..gcal_plan import check
from ..swint_class_mean.evaluation import macro
from .plan import METHODS, PAIRS, PLAN, SEEDS, STUDENTS, load


def decode(outcomes, refs):
    check(set(outcomes) == {"labels", "selections"}, "unexpected outcome fields")
    labels = outcomes["labels"]
    spec = refs["official"]["cars"]
    check(len(labels) == spec["n_images"] and train._json_sha256(labels) == spec["labels_sha256"]
          and set(labels) == set(range(spec["classes"])), "official label order")
    rows = outcomes["selections"]
    expected = {(s, a, k) for s in STUDENTS for a in METHODS for k in SEEDS}
    check(len(rows) == len(expected) and {(r["student"], r["arm"], r["seed"]) for r in rows} == expected,
          "incomplete or duplicate Cars pairs")
    y = np.asarray(labels)
    ids, eye = np.arange(len(y)), np.eye(spec["classes"], dtype="u1")
    runs, scores = {}, {}
    for r in rows:
        check(set(r) == {"student", "arm", "seed", "epoch", "mr", "bits"} and type(r["epoch"]) is int
              and 1 <= r["epoch"] <= 60 and type(r["seed"]) is int, "invalid selection")
        mr = macro(labels, r["bits"])
        check(float(mr) == r["mr"], "outcome MR mismatch")
        key = r["student"], r["arm"]
        scores.setdefault(key, {})[r["seed"]] = mr * 100
        wrong = np.frombuffer(r["bits"].encode(), dtype="u1") == ord("0")
        runs.setdefault(key, {})[r["seed"]] = single_stats.Predictions(ids, y, eye[(y + wrong) % len(eye)])
    return runs, scores


def analyze(outcomes):
    refs = load()
    runs, scores = decode(outcomes, refs)
    spec = PLAN["statistics"]
    check(spec["draws"] == nine_plan.PLAN["statistics"]["n_boot"], "bootstrap count drift")
    pairs = [((s, a), (s, b)) for s in STUDENTS for a, b in PAIRS]
    rows = []
    for row in nine_plan._paired(runs, pairs, spec["root"]):
        s, a = row.pop("left")
        _, b = row.pop("right")
        for key in ("t", "t_p", "df"):
            del row[key]
        rows.append(dict(row, student=s, left=a, right=b))
    check(len(rows) == 6, "Cars family size")
    nine_plan._adjust(rows)
    for r in rows:
        r["decision"] = ("未能分辨" if r["q"] > spec["alpha"] or not r["mean_pp"]
                         else "positive" if r["mean_pp"] > 0 else "negative")
    groups = dict(refs["prior"])
    means = {}
    for student in STUDENTS:
        means[student] = {a: float(sum(scores[student, a].values()) / len(SEEDS)) for a in METHODS}
        groups["cars_" + student] = all(r["decision"] == "positive" for r in rows
                                       if r["student"] == student and r["left"] == "Rc")
    check(len(groups) == 6, "six-group coverage")
    return dict(statistics=spec, mean_mr_pct=means, family=rows, simultaneous=groups, passed=sum(groups.values()),
                disclosure=PLAN["disclosure"], interpretation=PLAN["interpretation"])
