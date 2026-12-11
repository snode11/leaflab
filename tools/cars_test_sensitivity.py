"""Stanford Cars duplicate sensitivity from archived Stage-2 official predictions.

Run on the host containing the prediction paths recorded in the official results:
    python tools/cars_test_sensitivity.py --official /path/to/return/results.json --out /new/return
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
from itertools import combinations
import json
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.stats import false_discovery_control

REPO = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(REPO))
from experiments.ravd import single_stats as stats

SEEDS = (101, 211, 307, 401, 503)
CARS_STREAM = int(np.random.SeedSequence(stats.RNG_SEED).spawn(3)[2].generate_state(1)[0])
PRIMARY = {arm: ("raw" if arm == "crop_replay_bn" else "recal") for arm in (
    "G_modern", "G_modern_ls", "RegKL", "VFixed", "Donor", "ClassMean", "crop_replay_recal", "crop_replay_bn")}
METRICS = ("macro_recall_pct", "accuracy_pct", "nll")
ZERO = "__zero_correct__"


def require(condition, context):
    if not condition:
        raise ValueError(str(context))


def exclusions(audit):
    images = {}
    edges = set()
    for pair in audit["cross_split_pairs"]:
        splits = pair["actual_splits"]
        require(len(splits) == 2 and splits.count("test") == 1, pair)
        t = splits.index("test")
        d = 1 - t
        test, other = pair["image_ids"][t], pair["image_ids"][d]
        target, label = pair["labels"][t], pair["labels"][d]
        kind, distance = pair["kind"], pair["hamming_distance"]
        require(splits[d] in ("train", "val") and test.startswith("cars_test/") and
                other.startswith("cars_train/") and (test, other) not in edges, pair)
        require(kind in ("exact", "near") and 0 <= distance <= 4 and
                (kind != "exact" or distance == 0), pair)
        edges.add((test, other))
        image = images.setdefault(test, {"test_id": test, "test_label": target, "matches": []})
        require(image["test_label"] == target, test)
        image["matches"].append({"matched_id": other, "matched_split": splits[d], "matched_label": label,
                                 "kind": kind, "hamming_distance": distance, "same_label": target == label})
    all_images = [images[k] for k in sorted(images)]
    for image in all_images:
        image["matches"].sort(key=lambda m: m["matched_id"])
    same = [image for image in all_images if any(m["same_label"] for m in image["matches"])]
    n_same = sum(m["same_label"] for image in all_images for m in image["matches"])
    require(len(edges) == 34 and n_same == audit["same_class_pairs"] == 2 and
            len(images) == audit["test_images_in_cross_pairs"] == 31 and audit["hamming_distance_max"] == 4,
            "Cars duplicate audit counts or threshold differ")
    return {name: {"size": len(rows), "test_ids": [i["test_id"] for i in rows], "images": rows}
            for name, rows in (("S", same), ("A", all_images))}


def state_key(arm):
    if "/" in arm:
        return arm
    return f"{arm}/{PRIMARY[arm]}"


def read_cars(official):
    report = json.loads(official.read_bytes())
    stat = report["statistics"]
    require(report["split"] == "official_test" and stat["rng_seed"] == stats.RNG_SEED == 20270111
            and stat["dataset_seeds"]["cars"] == CARS_STREAM and stat["n_boot"] == stats.N_BOOT == 20000
            and stat["family_size"] == 95, "incompatible official statistics")
    def cars(section):
        return [r for r in report[section] if r["dataset"] == "cars" and r["group"] == "5b"]

    jobs, arms, contrasts = (cars(s) for s in ("jobs", "arm_summaries", "contrasts"))
    require(len(jobs) == 40 and {(j["arm"], j["seed"]) for j in jobs} ==
            {(a, s) for a in PRIMARY for s in SEEDS}, "Cars model inventory")
    expected_states = {state_key(a) for a in PRIMARY} | {"crop_replay_bn/recal"}
    require(len(arms) == 9 and {a["arm"] + "/" + a["view"] for a in arms} == expected_states,
            "Cars arm summaries")
    core = [c for c in contrasts if c["bh_family"] == "stage2_core"]
    extra = [c for c in contrasts if c["bh_family"] is None]
    require(all(c["kind"] == "paired" and c["seed_ids"] == list(SEEDS) for c in contrasts)
            and len(contrasts) == 36 and len(core) == 28 and len(extra) == 8, "Cars comparisons")
    require({frozenset((c["left"], c["right"])) for c in core} == {frozenset(x) for x in combinations(PRIMARY, 2)}
            and {(c["left"], c["right"]) for c in extra} ==
            {("crop_replay_bn/recal", a + "/recal") for a in PRIMARY if a != "crop_replay_bn"} |
            {("crop_replay_bn/recal", "crop_replay_bn/raw")}, "Cars comparison membership")

    by_state = defaultdict(dict)
    paths, receipt = set(), []
    for j in jobs:
        arm, seed, view, name = j["arm"], j["seed"], j["selection_source"], j["run_name"]
        require(view == PRIMARY[arm] and name.startswith("w8_cars_"), name)
        available = {v for v, m in j["test_states"].items() if m["status"] == "available"}
        require(available == ({"raw", "recal"} if arm == "crop_replay_bn" else {view}), name)
        for v in sorted(available):
            m = j["test_states"][v]
            path = Path(m["predictions"])
            require(path.parent.name == name and path.name == f"test_predictions_selected_{v}.npz"
                    and path not in paths and m["n_images"] == 8041, (name, v, path))
            require(hashlib.sha256(path.read_bytes()).hexdigest() == m["prediction_sha256"], path)
            pred = stats.load_predictions(path)
            require(pred.probs.shape == (8041, 196), path)
            by_state[f"{arm}/{v}"][seed] = pred
            paths.add(path)
            receipt.append({"arm": arm, "seed": seed, "run_name": name, "selected_epoch": j["selected_epoch"],
                            "view": v, "primary": v == view, "prediction_path": str(path),
                            "official_full_metrics": {metric: m[metric] for metric in METRICS}})
    require(len(paths) == 45 and set(by_state) == expected_states, "Cars prediction inventory")
    return by_state, receipt, arms, contrasts, exclusions(report["datasets"]["cars"]["duplicate_audit"])


def interval(draws):
    return list(stats.percentile_interval(draws, family_size=1))


def ancillary_draws(data, nll):
    """Overall accuracy and NLL under the same stratified photo and paired-seed draws."""
    keys = sorted(data.correct)
    per_image = np.stack([v for k in keys for v in (data.correct[k] * 100., nll[k])])
    matrix = np.ascontiguousarray(per_image.reshape(-1, len(data.labels)).T)
    scores = {k: np.empty((2, stats.N_BOOT)) for k in keys}
    start = 0
    for sc, pc in stats.resample_counts(data.labels, len(data.seeds), stats.N_BOOT, CARS_STREAM):
        end = start + len(sc)
        per_seed = (pc.astype(float) @ matrix).reshape(len(sc), len(keys), 2, len(data.seeds)) / len(data.labels)
        means = (per_seed * sc[:, None, None, :]).sum(axis=3) / len(data.seeds)
        for i, k in enumerate(keys):
            scores[k][:, start:end] = means[:, i, :].T
        start = end
    return scores


def summarize(runs, contrasts, excluded):
    reference = next(iter(runs.values()))[SEEDS[0]]
    if excluded:
        keep = ~np.isin(reference.image_ids, excluded)
        require(int((~keep).sum()) == len(excluded), "excluded Cars IDs absent or duplicated")
        runs = {k: {s: stats.Predictions(*(a[keep] for a in pred)) for s, pred in by_seed.items()}
                for k, by_seed in runs.items()}
    data = stats.align(runs)
    require(data.seeds == SEEDS and data.num_classes == 196, "Cars classes or seeds")
    support = np.bincount(data.labels, minlength=data.num_classes)
    n = len(data.labels)
    indices = np.arange(n)
    nll = {k: np.stack([-np.log(by_seed[s].probs[indices, data.labels].astype(np.float64))
                        for s in data.seeds]) for k, by_seed in runs.items()}
    pairs = [(state_key(c["left"]), state_key(c["right"])) for c in contrasts]
    keys = sorted(runs)
    zero = np.zeros((len(SEEDS), n), dtype=bool)
    boot = stats.bootstrap(data._replace(correct={**data.correct, ZERO: zero}),
                           [*pairs, *((k, ZERO) for k in keys)], n_boot=stats.N_BOOT, rng_seed=CARS_STREAM)
    extra = ancillary_draws(data, nll)
    arms = {}
    for k in keys:
        per_seed = {str(seed): dict(zip(METRICS, (100 * float(data.metrics[k][seed].macro_recall),
                    100 * data.metrics[k][seed].top1, float(nll[k][i].mean())))) for i, seed in enumerate(SEEDS)}
        arm, view = k.split("/")
        arms[k] = {"arm": arm, "view": view, "primary": view == PRIMARY[arm],
                   "per_seed": per_seed, "seed_ids": list(SEEDS),
                   "mean": {m: float(np.mean([r[m] for r in per_seed.values()])) for m in METRICS},
                   "ci95": dict(zip(METRICS, (interval(boot[k, ZERO]["seeds_resampled"]),
                                               interval(extra[k][0]), interval(extra[k][1])))),
                   "macro_recall_sample_sd_pct": statistics.stdev(r[METRICS[0]] for r in per_seed.values()),
                   "fixed_models_macro_recall_ci95_pct": interval(boot[k, ZERO]["fixed_models"])}

    comparisons = []
    for template, (a, b) in zip(contrasts, pairs, strict=True):
        exact, seed_diffs = stats._paired_seed_differences(data, a, b)
        point = float(sum(exact, Fraction(0)) / len(exact))
        draws = boot[a, b]["seeds_resampled"]
        extreme = int(np.count_nonzero(np.abs(draws - point) >= abs(point)))
        wins = sum(x > 0 for x in exact)
        row = {"left": template["left"], "right": template["right"], "primary": template["bh_family"] is not None,
               "mean_pp": point, "ci95_pp": interval(draws), "fixed_models_ci95_pp": interval(boot[a, b]["fixed_models"]),
               "positive_seeds": wins, "tied_seeds": sum(x == 0 for x in exact),
               "negative_seeds": sum(x < 0 for x in exact), "n_seeds": len(exact), "seed_win_rate": wins / len(exact),
               "per_seed_pp": dict(zip(map(str, SEEDS), seed_diffs["macro_recall_pp"])),
               "p_two_sided": (1 + extreme) / (stats.N_BOOT + 1), "p_extreme_draws": extreme, "q_bh": None}
        for i, (m, field) in enumerate(zip(METRICS[1:], ("accuracy_difference_pp", "nll_difference"))):
            values = {s: x[m] - arms[b]["per_seed"][s][m] for s, x in arms[a]["per_seed"].items()}
            row[field] = {"mean": float(np.mean(list(values.values()))), "per_seed": values,
                          "ci95": interval(extra[a][i] - extra[b][i])}
        comparisons.append(row)
    return {"n_images": n, "remaining_per_class": support.tolist(), "empty_labels": np.flatnonzero(support == 0).tolist(),
            "arms": arms, "contrasts": comparisons}


def p_text(x):
    return f"{x:.6f}" if x < .001 else f"{x:.4f}"


def check_full(full, official_arms, templates, receipts):
    """Reject discrepancies at the published precision before any filtered bootstrap."""
    errors = []
    def compare(context, actual, expected, fmt):
        x, y = np.atleast_1d(actual), np.atleast_1d(expected)
        if x.shape != y.shape or [fmt(v) for v in x] != [fmt(v) for v in y]:
            errors.append(f"{context}: reproduced {actual!r}, official {expected!r}")

    for model in receipts:
        k = model["arm"] + "/" + model["view"]
        seed = str(model["seed"])
        for m, expected in model["official_full_metrics"].items():
            fmt = "{:.4f}".format if m == "nll" else "{:.3f}".format
            compare((k, seed, m), full["arms"][k]["per_seed"][seed][m], expected, fmt)
    for ref in official_arms:
        k = ref["arm"] + "/" + ref["view"]
        arm = full["arms"][k]
        require(ref["seed_ids"] == arm["seed_ids"] and ref["primary"] == arm["primary"], k)
        for m in METRICS:
            fmt = "{:.4f}".format if m == "nll" else "{:.3f}".format
            for field in ("mean", "ci95"):
                compare((k, m, field), arm[field][m], ref[field][m], fmt)
        for field in ("fixed_models_macro_recall_ci95_pct", "macro_recall_sample_sd_pct"):
            compare((k, field), arm[field], ref[field], "{:.3f}".format)
    for row, ref in zip(full["contrasts"], templates, strict=True):
        pair = (row["left"], row["right"])
        for field in ("mean_pp", "ci95_pp", "fixed_models_ci95_pp"):
            compare((pair, field), row[field], ref[field], "{:.3f}".format)
        for field in ("positive_seeds", "tied_seeds", "negative_seeds", "n_seeds", "p_extreme_draws"):
            compare((pair, field), row[field], ref[field], int)
        compare((pair, "p"), row["p_two_sided"], ref["p_two_sided"], p_text)
        for s in map(str, SEEDS):
            compare((pair, s), row["per_seed_pp"][s], ref["per_seed_pp"][s], "{:.3f}".format)
        for field in ("accuracy_difference_pp", "nll_difference"):
            fmt = "{:.4f}".format if field == "nll_difference" else "{:.3f}".format
            for m in ("mean", "ci95"):
                compare((pair, field, m), row[field][m], ref[field][m], fmt)
        row["q_bh"] = ref["q_bh"]
        require(ref["q_bh"] is None if not row["primary"] else
                (ref["q_bh"] <= .05) == ref["reject_bh_005"], (pair, "official q"))
    if errors:
        raise ValueError("Full Cars reproduction failed\n" + "\n".join(errors))
    return {"matched": True, "model_states": len(receipts), "arm_states": len(official_arms), "paired_contrasts": len(templates),
            "p_extreme_counts_matched": len(templates), "official_bh_family_size": 95}


def sensitivity(full, filtered):
    for k, arm in filtered["arms"].items():
        arm["mean_change_from_full"] = {m: arm["mean"][m] - full["arms"][k]["mean"][m] for m in METRICS}
    core = [row for row in filtered["contrasts"] if row["primary"]]
    for row, q in zip(core, false_discovery_control([c["p_two_sided"] for c in core], method="bh"), strict=True):
        row["q_bh"] = float(q)
    directions, significance = [], []
    for row, base in zip(filtered["contrasts"], full["contrasts"], strict=True):
        row["mean_change_from_full_pp"] = row["mean_pp"] - base["mean_pp"]
        if not row["primary"]:
            continue
        label = f"{row['left']} − {row['right']}"
        if np.sign(row["mean_pp"]) != np.sign(base["mean_pp"]):
            directions.append(label)
        before, after = base["q_bh"] <= .05, row["q_bh"] <= .05
        if before != after:
            significance.append({"comparison": label, "full_q": base["q_bh"], "filtered_q": row["q_bh"],
                                 "full_significant": before, "filtered_significant": after})
    return {"direction_changes": directions, "significance_changes": significance,
            "significant_primary": sum(row["q_bh"] <= .05 for row in core)}


def source():
    name = Path(__file__).resolve().relative_to(REPO).as_posix()
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", name, "experiments/ravd/single_stats.py",
                    "experiments/ravd/stats.py"], cwd=REPO, check=True)
    commit = subprocess.check_output(["git", "log", "-1", "--format=%H", "--", name], cwd=REPO, text=True).strip()
    require(len(commit) == 40, "report source requires the committed analysis script")
    return {"commit": commit, "path": name, "url": f"https://github.com/snode11/leaflab/blob/{commit}/{name}"}


def report_markdown(result):
    schemes = result["schemes"]
    names = ("full", "without_S", "without_A")
    changes = result["comparison_to_official"]
    sets = result["exclusions"]
    full = schemes["full"]
    official_count = sum(c["q_bh"] <= .05 for c in full["contrasts"] if c["primary"])
    summary = []
    for label in ("S", "A"):
        x = changes["without_" + label]
        summary.append(f"排除 {label} 后，{len(x['direction_changes'])}/28 项改变方向，"
                       f"{len(x['significance_changes'])}/28 项改变显著性判定，{x['significant_primary']} 项显著")
    lines = ["# Stanford Cars 官方测试集去重敏感性分析", "",
             f"完整口径下，正式 95 项校正族中有 {official_count} 项 Cars 主线比较达到 q ≤ 0.05。"
             + "。".join(summary) + "。方向按宏召回率配对差的正负判断。去重后的 q 各自在 28 项 Cars 主线内校正，"
             "与完整口径的比较同时涉及样本和校正族变化。正式结论仍以原 95 项族为准。"]
    for k, x in changes.items():
        label = k[-1]
        if x["direction_changes"]:
            lines.extend(["", f"排除 {label} 后改变方向的比较为 " + "、".join(x["direction_changes"]) + "。"])
        if x["significance_changes"]:
            names_q = [f"{c['comparison']}（q {p_text(c['full_q'])} → {p_text(c['filtered_q'])}）"
                       for c in x["significance_changes"]]
            lines.extend(["", f"排除 {label} 后改变显著性判定的比较为 " + "、".join(names_q) + "。"])
    lines.extend(["", "## 样本与统计口径", "",
                  f"完整、去 S、去 A 分别保留 {full['n_images']:,}、{schemes['without_S']['n_images']:,}、"
                  f"{schemes['without_A']['n_images']:,} 张测试图。S 包含同标签匹配涉及的 {sets['S']['size']} 张测试图，"
                  f"A 包含全部 34 对匹配涉及的 {sets['A']['size']} 张测试图。每张测试图只排除一次。",
                  "", "40 个模型提供 40 份冻结选轮的主预测，另有 crop_replay_bn 在同一选中轮的 5 份 recal 预测。"
                  "crop_replay_bn 的主口径为 raw，其余七臂均为 recal。计算只读取既有逐图预测。",
                  "", f"每个口径在保留的照片上重新按真实类别分层，有放回重抽照片并配对重抽五个种子，共 20,000 次。"
                  f"Cars 子流 {CARS_STREAM} 由根种子 20270111 派生。每条区间取 2.5% 和 97.5% 线性分位数。"
                  "双侧 p = (1 + 满足 |重抽差 − 观测差| ≥ |观测差| 的次数) / 20,001。"
                  "胜数指左项宏召回率严格较高的配对种子数，平局计入分母。"
                  "完整口径的臂均值、区间、逐种子差、胜数和 p 均通过正式 5b 逐项复核。"])
    empty = {k: schemes[k]["empty_labels"] for k in names if schemes[k]["empty_labels"]}
    lines.extend(["", ("排空类别的从零起算标签为 " + str(empty) + "。宏召回与分层抽样仅使用该口径有照片的类别。")
                  if empty else "三个口径均保留全部 196 类，各类计数见 JSON。"])
    def table(headers, rows):
        lines.extend(["", "| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"])
        lines.extend("| " + " | ".join(map(str, row)) + " |" for row in rows)
    def cell(value, bounds, spec=".3f"):
        return f"{value:{spec}} ［{bounds[0]:{spec}}, {bounds[1]:{spec}}］"
    cols = ["完整", "去 S", "去 A"]
    lines.extend(["", "## 八臂宏召回率", "",
                  "表中为种子均值和 95% 区间（%）。ΔS、ΔA 均为去重后减完整口径，单位为百分点（pp）。"])
    rows, secondary = [], []
    for key in sorted(full["arms"]):
        arm = full["arms"][key]
        view = arm["view"] + ("（主）" if arm["primary"] else "（同轮）")
        versions = [schemes[k]["arms"][key] for k in names]
        m = METRICS[0]
        rows.append([arm["arm"], view, *[cell(v["mean"][m], v["ci95"][m]) for v in versions],
                     *[f"{v['mean_change_from_full'][m]:+.3f}" for v in versions[1:]]])
        secondary.append([arm["arm"], view, *[cell(v["mean"]["accuracy_pct"], v["ci95"]["accuracy_pct"])
                         + " / " + cell(v["mean"]["nll"], v["ci95"]["nll"], ".4f") for v in versions]])
    table(["臂", "口径", *cols, "ΔS pp", "ΔA pp"], rows)
    lines.extend(["", "### Top-1 与 NLL", "", "每格依次为 Top-1 准确率（%）和 NLL，均附 95% 区间。"])
    table(["臂", "口径", *cols], secondary)
    for primary, title in ((True, "28 项主线配对差"), (False, "8 项同轮与统一 recal 补充差")):
        lines.extend(["", "## " + title, "", "每格依次列出宏召回率均差 pp［95% 区间］、胜 / 配对、双侧 p"
                      + (" 和 BH q。完整列使用正式 95 项族的 q，去重列使用各自 28 项族的 q。"
                         if primary else "。补充差只报告未校正 p。")])
        rows = []
        for i, row in enumerate(full["contrasts"]):
            if row["primary"] != primary:
                continue
            variants = [schemes[k]["contrasts"][i] for k in names]
            cells = []
            for v in variants:
                cell_text = cell(v["mean_pp"], v["ci95_pp"], "+.3f")
                cell_text += f" · {v['positive_seeds']}/{v['n_seeds']} · p {p_text(v['p_two_sided'])}"
                if primary:
                    cell_text += " · q " + p_text(v["q_bh"])
                cells.append(cell_text)
            rows.append([row["left"] + " − " + row["right"], *cells,
                         *[f"{v['mean_change_from_full_pp']:+.3f}" for v in variants[1:]]])
        table(["左项 − 右项", *cols, "ΔS pp", "ΔA pp"], rows)
    lines.extend(["", "## 排除集与逐对审计", "",
                  "每行对应一条匹配。集合列标示测试图所属的排除集，“同标签”标示当前匹配是否满足 S 的条件。"
                  "两侧标签均从 0 起算。exact 表示文件字节相同，near 表示 64 位 dHash 汉明距离不超过 4 的近重复。"])
    table(["测试图 ID", "测试标签", "匹配分区", "匹配对象 ID", "对象标签", "kind", "汉明距离", "同标签", "集合"],
          ([img["test_id"], img["test_label"], m["matched_split"], m["matched_id"], m["matched_label"], m["kind"],
            m["hamming_distance"], "是" if m["same_label"] else "否", "S、A" if img["test_id"] in sets["S"]["test_ids"] else "A"]
           for img in sets["A"]["images"] for m in img["matches"]))
    src = result["source"]
    lines.extend(["", f"计算脚本取自 snode11/leaflab 的 main 分支提交 {src['commit'][:12]}。"
                  f"[汇总脚本]({src['url']}) · [逐种子及逐项结果](results.json)", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official", required=True, type=Path, help="official Stage-2 results.json")
    parser.add_argument("--out", required=True, type=Path, help="new directory for the two sensitivity reports")
    args = parser.parse_args()
    official, out = args.official.resolve(), args.out.resolve()
    require(not out.exists() and not out.is_relative_to(official.parent), "use a new, separate output directory")
    src = source()
    runs, receipt, arms, contrasts, sets = read_cars(official)
    print("Reproducing full Cars statistics", flush=True)
    full = summarize(runs, contrasts, [])
    check = check_full(full, arms, contrasts, receipt)
    print("Full Cars reproduction matched; computing filtered cohorts", flush=True)
    reference = next(iter(runs.values()))[SEEDS[0]]
    labels = dict(zip(reference.image_ids, reference.labels, strict=True))
    require(len(labels) == 8041 and all(i.startswith("cars_test/") for i in labels)
            and all(labels.get(i["test_id"]) == i["test_label"] for i in sets["A"]["images"]),
            "Cars exclusion identity or test label mismatch")
    schemes, changes = {"full": full}, {}
    for k in ("S", "A"):
        name = "without_" + k
        schemes[name] = summarize(runs, contrasts, sets[k]["test_ids"])
        changes[name] = sensitivity(full, schemes[name])
        print(f"{name}: {schemes[name]['n_images']} photos", flush=True)
    result = {"schema": "cars_official_duplicate_sensitivity_v1", "source": src, "official_results": str(official),
              "metric": "macro_recall", "seed_ids": list(SEEDS), "bootstrap_replicates": stats.N_BOOT,
              "rng_root": stats.RNG_SEED, "cars_rng": CARS_STREAM, "interval": "two-sided percentile 95%, linear",
              "resampling": "photos within observed classes and paired seeds, on each retained cohort",
              "p_value": "(1 + count(abs(draw - observed) >= abs(observed))) / (B + 1)",
              "q_families": {"full": "95 original Stage-2 tests, archived q values", "without_S": "28 Cars primary",
                             "without_A": "28 Cars primary", "supplementary": None}, "alpha": .05,
              "empty_class_policy": "omit empty labels from macro recall and stratified draws",
              "full_reproduction": check, "prediction_files": receipt, "exclusions": sets, "schemes": schemes,
              "comparison_to_official": changes}
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        bundle = Path(temp) / "cars"
        bundle.mkdir()
        (bundle / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                                             encoding="utf-8")
        (bundle / "REPORT.md").write_text(report_markdown(result), encoding="utf-8")
        bundle.rename(out)


if __name__ == "__main__":
    main()
