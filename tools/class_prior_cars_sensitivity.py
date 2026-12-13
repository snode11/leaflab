"""Cars split sensitivity for the frozen class-prior comparisons.

Supply --official (prior results.json), --freeze (prior frozen.json),
--stage2 (the Stage 2 results.json used for reuse) and a new --out directory.
Only Cars prediction arrays and their official records are required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.stats import false_discovery_control

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments.ravd import single_stats as stats
from tools.cars_test_sensitivity import SEEDS, exclusions
from tools.cars_test_sensitivity import require as check

COHORTS = {"full": 8041, "without_S": 8039, "without_A": 8010}
ARMS = {"ClassMean": "ClassMean", "G_mod": "G_modern", "G_mod+LS": "G_modern_ls"}
PAIRS = [("ClassMean", "ClassMeanPerm"), ("ClassMeanPerm", "ClassMeanFlat")]


def cars(rows):
    return [r for r in rows if r["dataset"] == "cars"]


def validate_plan(official, f):
    spec = official["statistics"]
    check(
        official["schema"] == "ravd_class_prior_results_v1"
        and not official["missing"]
        and spec == f["statistics"]
        and spec["script"] == "experiments/ravd/single_stats.py"
        and spec["n_boot"] == stats.N_BOOT == 20000
        and spec["rng_seed"] == 20270112
        and spec["secondary_testing"] is False
        and f["seeds"] == list(SEEDS)
        and f["equivalence_bounds_pp"] == [-0.5, 0.5],
        "prior statistics",
    )
    streams = np.random.SeedSequence(spec["rng_seed"]).spawn(3)
    check(
        official["dataset_seeds"]
        == {ds: int(child.generate_state(1)[0]) for ds, child in zip(("cub", "aircraft", "cars"), streams)},
        "dataset streams",
    )
    check(
        [(r["dataset"], r["left"], r["right"]) for r in official["primary"]]
        == [(ds, *pair) for ds in ("cub", "aircraft", "cars") for pair in PAIRS],
        "BH family",
    )
    for row, ref in zip(f["primary_bh_family"], official["primary"], strict=True):
        check(row.items() <= ref.items() and ref["seed_ids"] == list(SEEDS), row)
    check(len(cars(f["secondary"])) == len(cars(official["secondary"])) == 5, "Cars secondary")
    check(
        len(official["anchors"]) == 3
        and all(
            a["passed"] and not a["mismatch"] and a["selected_epoch"] == a["reference_epoch"]
            for a in official["anchors"]
        ),
        "anchor rule",
    )


def inventory(official, f, stage2):
    meta = stage2["datasets"]["cars"]
    check(meta["counts"]["test"] == 8041 and meta["classes"] == 196, "Cars split")
    sets = exclusions(meta["duplicate_audit"])
    selected = {r["run_name"]: r for r in cars(official["jobs"])}
    old = {r["run_name"]: r for r in cars(stage2["stage1_reference_jobs"] + stage2["jobs"])}
    new = cars(f["jobs"] + f["anchors"])
    reused = [x for x in cars(f["reuse"]) if x["arm"] in ARMS]
    check(
        len(new) == len(cars(official["jobs"])) == len(selected) == 11
        and len(reused) == 15
        and {x["run_name"] for x in new} == set(selected),
        "Cars inventory",
    )
    (anchor,) = cars(official["anchors"])
    check(
        anchor["run_name"] == cars(f["anchors"])[0]["run_name"]
        and anchor["selected_epoch"] == selected[anchor["run_name"]]["selected_epoch"]
        and anchor["source_run"]
        == next(x["run_name"] for x in reused if x["arm"] == "ClassMean" and x["seed"] == 101)
        and anchor["reference_epoch"] == old[anchor["source_run"]]["selected_epoch"],
        "Cars anchor",
    )
    paths, receipts = {}, []
    for x in new + reused:
        name = x["run_name"]
        if x in new:
            job = record = selected[name]
            check(x.items() <= job.items(), name)
        else:
            job = old[name]
            check(job["arm"] == ARMS[x["arm"]] and job["seed"] == x["seed"], name)
            record = job["test_states"][job["selection_source"]]
            check(record["status"] == "available" and record["n_images"] == 8041, name)
        view = job["selection_source"]
        p = Path(record["predictions"])
        check(
            view == "recal"
            and p.parent.name == name
            and name not in paths
            and p.name == f"test_predictions_selected_{view}.npz"
            and hashlib.sha256(p.read_bytes()).hexdigest() == record["prediction_sha256"],
            p,
        )
        metrics = p.with_name(f"test_metrics_selected_{view}.json")
        m = json.loads(metrics.read_bytes())
        check(
            all(
                m[k] == job[k]
                for k in (
                    "run_name",
                    "dataset",
                    "selection_source",
                    "selected_epoch",
                    "config_sha256",
                    "checkpoint_sha256",
                )
            )
            and m["view"] == view
            and m["prediction_path"] == str(p)
            and m["n_images"] == 8041
            and m["prediction_sha256"] == record["prediction_sha256"]
            and m["test_ids_sha256"] == meta["test_ids_sha256"],
            metrics,
        )
        pred = stats.load_predictions(p)
        check(
            pred.probs.shape == (8041, 196)
            and pred.labels.shape == pred.image_ids.shape == (8041,)
            and hashlib.sha256(("\n".join(pred.image_ids) + "\n").encode()).hexdigest()
            == meta["test_ids_sha256"],
            p,
        )
        if paths:
            first = next(iter(paths.values()))
            check(
                np.array_equal(pred.image_ids, first.image_ids) and np.array_equal(pred.labels, first.labels),
                p,
            )
        paths[name] = pred
        receipts.append(
            {
                "run_name": name,
                "arm": x["arm"],
                "seed": x["seed"],
                "view": view,
                "selected_epoch": job["selected_epoch"],
                "file": p.name,
                "source": "stage2" if x in reused else "prior",
            }
        )
    labels = dict(zip(pred.image_ids, pred.labels, strict=True))
    check(
        len(labels) == 8041 and all(labels.get(i["test_id"]) == i["test_label"] for i in sets["A"]["images"]),
        "exclusion IDs or labels",
    )
    return paths, receipts, sets


def exact_ties(data, draws, rng_seed):
    """Certify equality on the integer lattice without changing the floating-point p test."""
    order = np.argsort(data.labels, kind="stable")
    sizes = np.bincount(data.labels).tolist()
    starts = np.cumsum([0] + sizes[:-1])
    # With K paired seeds and C classes of fixed sizes n_c, both the mean
    # and every draw are integer multiples of 100/(K*C*lcm(n_c)) pp.
    # Seed and image counts are integers. Absolute values and subtraction
    # preserve that lattice. Thus nonzero residuals are at least one such
    # step. The equality test below has zero tolerance, even for tiny steps.
    common = math.lcm(*sizes)
    weights = [common // n for n in sizes]
    ties, pending = {}, {}
    for pair, values in draws.items():
        a, b = pair
        full = values["seeds_resampled"]
        diff = data.correct[a].astype(np.int64) - data.correct[b]
        if not diff.any():
            ties[pair] = len(full)
            continue
        per_class = np.add.reduceat(diff[:, order], starts, axis=1)
        point = sum(w * int(x) for w, x in zip(weights, per_class.sum(axis=0)))
        mean = float(Fraction(100 * point, common * len(sizes) * len(data.seeds)))
        # Candidate search only. For Cars each normalized class sum is
        # bounded by 1, so even 196 serial float64 additions per seed
        # accumulate far less than 1e-9 pp of roundoff. Certify each candidate
        # by replaying identical counts, never by rounding a bootstrap draw.
        candidates = np.flatnonzero(np.abs(np.abs(full - mean) - abs(mean)) < 1e-9)
        ties[pair] = 0
        if candidates.size:
            pending[pair] = (diff[:, order], point, candidates)
    if pending:
        start = 0
        for seeds, photos in stats.resample_counts(data.labels, len(data.seeds), len(full), rng_seed):
            stop = start + len(seeds)
            for pair, (diff, point, ids) in pending.items():
                for i in ids[(ids >= start) & (ids < stop)] - start:
                    hits = np.add.reduceat((seeds[i] @ diff) * photos[i, order], starts)
                    draw = sum(w * int(x) for w, x in zip(weights, hits))
                    ties[pair] += int(abs(draw - point) == abs(point))
            start = stop
    return ties


def summarize(f, official, paths, excluded, n_images):
    """Cars blocks of official_prior.py::summarize, with a cohort mask and exact tie diagnostics."""
    ds = "cars"
    B = f["statistics"]["n_boot"]
    streams = official["dataset_seeds"]
    keep = ~np.isin(next(iter(paths.values())).image_ids, list(excluded))
    out = {"n_images": n_images, "primary": [], "secondary": []}
    arms = defaultdict(dict)
    for x in f["jobs"] + f["reuse"]:
        if x["dataset"] == ds and x["run_name"] in paths:
            arms[x["arm"]][x["seed"]] = paths[x["run_name"]]
    for block in ("paired", "anchor"):
        primary = [c for c in f["primary_bh_family"] if c["dataset"] == ds and block == "paired"]
        secondary = [
            c for c in f["secondary"] if c["dataset"] == ds and ("seeds" in c) == (block == "anchor")
        ]
        pairs = [(c["left"], c["right"]) for c in primary + secondary]
        names = sorted({a for pair in pairs for a in pair})
        if block == "anchor":
            arms = {a: {101: paths[a]} for a in names}
        seeds = sorted(set.intersection(*(set(arms[a]) for a in names)))
        check(seeds == ([101] if block == "anchor" else f["seeds"]), ds)
        runs = {a: {s: stats.Predictions(*(v[keep] for v in arms[a][s])) for s in seeds} for a in names}
        data = stats.align(runs, n_seeds=len(seeds))
        check(len(data.image_ids) == n_images and np.count_nonzero(np.bincount(data.labels)) == 196, ds)
        draws = stats.bootstrap(data, pairs, n_boot=B, rng_seed=streams[ds])
        ties = exact_ties(data, draws, streams[ds])
        for c in primary + secondary:
            a, b = c["left"], c["right"]
            per = [100 * (data.metrics[a][s].macro_recall - data.metrics[b][s].macro_recall) for s in seeds]
            v = float(sum(per, Fraction()) / len(per))
            full = draws[(a, b)]["seeds_resampled"]
            lo, lo90, hi90, hi = np.quantile(
                full, [0.025, 0.05, 0.95, 0.975], method=stats.QUANTILE_METHOD
            ).tolist()
            r = {
                **c,
                "ties": ties[a, b],
                "seed_ids": seeds,
                "mean_pp": v,
                "ci95_pp": [lo, hi],
                "winning_seeds": sum(x > 0 for x in per),
            }
            if c in primary:
                p = (1 + int(np.count_nonzero(np.abs(full - v) >= abs(v)))) / (B + 1)
                out["primary"].append(
                    dict(
                        **r,
                        ci90_pp=[lo90, hi90],
                        p_two_sided=p,
                        per_seed_pp=dict(zip(map(str, seeds), map(float, per))),
                    )
                )
            else:
                out["secondary"].append(r)
        del runs, data, draws

    check(len(out["primary"]) == 2 and len(out["secondary"]) == 5, "Cars family sizes")
    apply_family(f, official, out)
    return out


def apply_family(f, official, out):
    """Keep the four official non-Cars p values in the frozen six-test family."""
    family = [dict(r) for r in official["primary"] if r["dataset"] != "cars"] + out["primary"]
    check(len(family) == 6, "family size")
    bounds = f["equivalence_bounds_pp"]
    qs = false_discovery_control([r["p_two_sided"] for r in family], method="bh")
    for q, r in zip(qs, family):
        lo, hi = r["ci90_pp"]
        r["q_bh"] = float(q)
        r["decision"] = (
            "difference"
            if q <= 0.05
            else "practical_equivalence"
            if lo > bounds[0] and hi < bounds[1]
            else "unresolved"
        )

    out["bh_family"] = [
        {k: r[k] for k in ("dataset", "left", "right", "p_two_sided", "q_bh")} for r in family
    ]


def extreme(p, n):
    k = round(p * (n + 1)) - 1
    check(0 <= k <= n and (k + 1) / (n + 1) == p, ("invalid tail probability", p))
    return k


def check_full(full, official):
    checks = []
    n = official["statistics"]["n_boot"]
    for section in ("primary", "secondary"):
        for r, ref in zip(full[section], cars(official[section]), strict=True):
            check(all(r[k] == ref[k] for k in ("left", "right", "seed_ids")), (r, ref))
            delta = {
                "mean_pp": abs(r["mean_pp"] - ref["mean_pp"]),
                "winning_seeds": abs(r["winning_seeds"] - ref["winning_seeds"]),
            }
            for ci in ["ci95_pp", "ci90_pp"] if section == "primary" else ["ci95_pp"]:
                delta[ci] = max(abs(a - b) for a, b in zip(r[ci], ref[ci], strict=True))
            item = {"left": r["left"], "right": r["right"], "ties": r["ties"], "max_abs": delta}
            if section == "primary":
                check(r["per_seed_pp"].keys() == ref["per_seed_pp"].keys(), r)
                delta["per_seed_pp"] = max(
                    abs(x - ref["per_seed_pp"][s]) for s, x in r["per_seed_pp"].items()
                )
                item.update(
                    extreme_difference=extreme(r["p_two_sided"], n) - extreme(ref["p_two_sided"], n),
                    abs_p=abs(r["p_two_sided"] - ref["p_two_sided"]),
                    abs_q=abs(r["q_bh"] - ref["q_bh"]),
                    official_decision=ref["decision"],
                )
            checks.append(item)
    check(
        all(
            not any(x["max_abs"].values()) and abs(x.get("extreme_difference", 0)) <= x["ties"]
            for x in checks
        ),
        ("full reproduction mismatch", checks),
    )
    if not any(x.get("extreme_difference") for x in checks):
        check(
            all(
                r["q_bh"] == ref["q_bh"] and r["decision"] == ref["decision"]
                for r, ref in zip(full["primary"], cars(official["primary"]), strict=True)
            ),
            checks,
        )
    return checks


def analyze(official, f, stage2):
    validate_plan(official, f)
    paths, receipts, sets = inventory(official, f, stage2)
    print(f"Verified {len(paths)} Cars files. Reproducing full cohort.", flush=True)
    full = summarize(f, official, paths, [], COHORTS["full"])
    checks = check_full(full, official)
    print("Full reproduction passed", checks[:2], flush=True)
    schemes = {"full": full}
    for mask in ("S", "A"):
        key = "without_" + mask
        schemes[key] = summarize(f, official, paths, sets[mask]["test_ids"], COHORTS[key])
        print(key, schemes[key]["n_images"], flush=True)
    for scheme in schemes.values():
        for row, ref in zip(scheme["primary"], full["primary"], strict=True):
            row["p_extreme_draws"] = extreme(row["p_two_sided"], f["statistics"]["n_boot"])
            row["change_from_full"] = {
                k: row[k] - ref[k] for k in ("mean_pp", "winning_seeds", "p_two_sided", "q_bh")
            }
            row["change_from_full"]["decision_changed"] = row["decision"] != ref["decision"]
    return {
        "schema": "cars_class_prior_sensitivity_v1",
        "statistics": official["statistics"],
        "cars_rng": official["dataset_seeds"]["cars"],
        "equivalence_bounds_pp": f["equivalence_bounds_pp"],
        "inputs": receipts,
        "excluded_ids": {k: v["test_ids"] for k, v in sets.items()},
        "full_check": checks,
        "schemes": schemes,
    }


def report(result):
    schemes = result["schemes"]
    labels = {"full": "全量", "without_S": "去 S", "without_A": "去 A"}
    decisions = {"difference": "有差異", "practical_equivalence": "實務等效", "unresolved": "未定"}

    def name(r):
        if r["left"].startswith("prior_cars_class_mean_anchor_"):
            return "anchor − 原 ClassMean（101）"
        return r["left"] + " − " + r["right"]

    def ci(values):
        return f"[{values[0]:+.6f}, {values[1]:+.6f}]"

    lines = [
        "# Stanford Cars 類別先驗置換的去重敏感性",
        "",
        (
            "本分析只作描述性核對。正式結論以官方全量 8,041 張及原六項 BH 校正為準。"
            "S 排除有同標籤匹配的 2 張，A 排除全部 31 張疑似匹配圖。dHash 匹配不能證實重複。"
        ),
        "",
        (
            "依 official_prior.py 的 summarize() 與 frozen.json 的 reuse，ClassMean、G_mod、G_mod+LS "
            "採用 Stage 2 正式 results.json 指定的逐圖預測。Perm、Flat 和 anchor 來自置換研究正式 results.json。"
            "三個資料集的 anchor 均通過核對，seed 101 的 anchor 只用於描述性比較。"
            "各檔的選輪與視圖見 results.json 的 inputs。"
        ),
        "",
        (
            f"使用 single_stats.py，每個口徑按保留的 196 個真實類別分層抽圖，配對重抽種子 {', '.join(map(str, SEEDS))}。"
            f"根種子 20270112，Cars 子種子 {result['cars_rng']}。同口徑各組共用 20,000 次抽樣，"
            "兩種百分位區間取自相同抽樣。anchor 單獨沿用正式單種子區塊。"
            "雙側 p 取（以零為中心的極端次數 + 1）/ 20,001。各口徑只替換 Cars 兩個 p，"
            "沿用 CUB 與 Aircraft 四個正式 p。q ≤ 0.05 判有差異，否則 90% 區間嚴格落在 "
            "(−0.5, +0.5) pp 內判實務等效，其餘未定。"
        ),
        "",
        "## 主比較",
        "",
        "均值與區間為左減右的宏召回率差（pp）。勝數為差值大於零的種子數。Δ 為該口徑減全量，先相減再四捨五入。",
        "",
        "|比較|口徑|圖片|均值|95% 區間|90% 區間|勝數|p|六項 BH q|判定|Δ 均值|Δ p|Δ q|平手|",
        "|---|---|---:|---:|---|---|---:|---:|---:|---|---:|---:|---:|---:|",
    ]
    for i in range(2):
        for key, scheme in schemes.items():
            r = scheme["primary"][i]
            d = r["change_from_full"]
            lines.append(
                f"|{name(r)}|{labels[key]}|{scheme['n_images']:,}|{r['mean_pp']:+.6f}|"
                f"{ci(r['ci95_pp'])}|{ci(r['ci90_pp'])}|{r['winning_seeds']}/5|"
                f"{r['p_two_sided']:.8f}|{r['q_bh']:.8f}|{decisions[r['decision']]}|"
                f"{d['mean_pp']:+.6f}|{d['p_two_sided']:+.8f}|{d['q_bh']:+.8f}|{r['ties']}|"
            )
    lines += ["", "## 相對全量的判定", ""]
    for i, ref in enumerate(schemes["full"]["primary"]):
        changes = []
        for key in ("without_S", "without_A"):
            r = schemes[key]["primary"][i]
            direction = "方向相同" if r["mean_pp"] * ref["mean_pp"] > 0 else "方向不同或為零"
            status = "判定改變" if r["change_from_full"]["decision_changed"] else "判定不變"
            changes.append(f"{labels[key]} {direction}、{status}")
        lines.append(f"- {name(ref)} 在{'，'.join(changes)}。")
    lines += [
        "",
        "## 描述性比較",
        "",
        "僅列均值、95% 區間（pp）及平手數，不計算 p 或 q。",
        "",
        "|比較|口徑|均值|95% 區間|平手|",
        "|---|---|---:|---|---:|",
    ]
    for i in range(5):
        for key, scheme in schemes.items():
            r = scheme["secondary"][i]
            lines.append(f"|{name(r)}|{labels[key]}|{r['mean_pp']:+.6f}|{ci(r['ci95_pp'])}|{r['ties']}|")
    lines += [
        "",
        "## 全量重現核對",
        "",
        (
            "各欄為最大絕對差，極端次數差為重算減正式。平手須精確滿足 abs(draw − mean) = abs(mean)，"
            "以整數核定。極端次數差的絕對值不得超過同一比較的平手數。其餘重現欄位逐值相等。"
        ),
        "",
        "|比較|均值|95% 端點|90% 端點|逐種子|勝數|p|q|極端次數差|平手|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for x in result["full_check"]:
        d = x["max_abs"]
        values = [d.get(k, "—") for k in ("mean_pp", "ci95_pp", "ci90_pp", "per_seed_pp", "winning_seeds")]
        values.extend(x.get(k, "—") for k in ("abs_p", "abs_q", "extreme_difference", "ties"))
        lines.append("|" + name(x) + "|" + "|".join(map(str, values)) + "|")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("official", "freeze", "stage2", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    inputs = [args.official, args.freeze, args.stage2]
    out = args.out.resolve()
    check(
        not out.exists() and not any(out.is_relative_to(p.resolve().parent) for p in inputs),
        "use a separate new output directory",
    )
    result = analyze(*(json.loads(path.read_bytes()) for path in inputs))
    encoded = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    markdown = report(result)
    out.mkdir(parents=True, exist_ok=False)
    (out / "results.json").write_text(encoded, encoding="utf-8")
    (out / "REPORT.md").write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    main()
