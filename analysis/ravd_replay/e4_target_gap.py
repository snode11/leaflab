"""CPU-only, training-image analysis of the E4 regional target controls."""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.special import rel_entr

from experiments.ravd import perms, single_targets
from experiments.ravd.evaluate import atomic_output, write_json

from .e4_mech_jobs import CHERN_DEFAULTS

SEEDS = {"aircraft": 170731, "cub": 942761}
N_BOOT = 20_000
DIFF_SALT = "e4-target-gap-diffclass"
ARMS = {"vfixed": "错配", "donor": "donor", "diffclass": "不同类"}
METRICS = {
    "js": "JS", "kl_a_q": "KL(a‖q)", "kl_q_a": "KL(q‖a)", "true_prob": "真类概率",
    "argmax_agree": "与原目标最大类一致率", "argmax_true": "最大类为真类的比例",
}
RATIOS = {
    "gap_vfixed": "错配归一化差距", "gap_donor": "donor 归一化差距",
    "prob_vfixed": "错配真类概率比", "prob_donor": "donor 真类概率比",
    "prob_diffclass": "不同类真类概率比",
}


def interpretation(differences):
    lines = ["本分析只是描述性的，不改变 P1、P2 的判读。Aircraft 上两项仍为“未决”。"]
    for arm, name, target, hypothesis in (
        ("vfixed", "固定错配", "错配", "P1"), ("donor", " donor ", " donor ", "P2")
    ):
        gap_lo, gap_hi = differences[f"gap_{arm}"]["ci95"]
        prob_lo = differences[f"prob_{arm}"]["ci95"][0]
        if gap_hi < 0 and prob_lo > 0:
            lines.append(f"Aircraft 上的{name}对照强度较弱，{target.lstrip()}目标仍保留大部分真类信息，{hypothesis} 的检验力因此受限。")
        elif gap_lo > 0:
            lines.append(f"Aircraft 的{target}对照更强，{hypothesis} 未决不是检验力不足造成的。")
        elif gap_lo <= 0 <= gap_hi:
            lines.append(f"两个数据集的{target}对照强度没有可区分的差异，Aircraft 上 {hypothesis} 未决不能归因于对照偏弱。")
        else:
            lines.append(f"Aircraft 的{target}归一化差距较小，但真类概率比的差值区间未整体高于 0，未满足将 {hypothesis} 未决归因于对照偏弱的预设条件。")
    lines.append("固定错配保留每张图的九个区域目标。九区平均真类概率逐图不变，因此两数据集的错配真类概率比恒为 1，差值恒为 0。")
    return lines


def distribution(values):
    values = np.asarray(values, dtype=np.float64)
    assert values.ndim == 1 and values.size and np.isfinite(values).all()
    p10, median, p90 = np.quantile(values, [0.1, 0.5, 0.9])
    return dict(mean=float(values.mean()), median=float(median), p10=float(p10), p90=float(p90))


def different_class_rows(ids, labels, folds):
    """Use select_donors' salted minimum and ID tiebreak with other-class eligibility."""
    names = ids.tolist()
    result = np.empty(len(names), dtype=np.intp)
    for i, name in enumerate(names):
        candidates = np.flatnonzero((labels != labels[i]) & (folds != folds[i]))
        assert candidates.size, f"no other-class cross-fold candidate for {name}"
        prefix = f"{DIFF_SALT}|{name}|"
        result[i] = min(candidates, key=lambda c: (
            hashlib.sha256((prefix + names[c]).encode("utf-8")).digest(), names[c]
        ))
    return result


def load_training(dataset):
    paths = CHERN_DEFAULTS[dataset]
    crop = Path(paths["region_targets_path"])
    donor = Path(paths["donor_region_targets_path"])
    oof = Path(paths["formal_head_path"]).with_name("oof_view_logits.npz")
    with np.load(crop, allow_pickle=False) as z:
        ids, labels, q = z["image_ids"], z["labels"], z["region_targets"]
        crop_meta = json.loads(str(z["metadata"]))
        assert crop_meta["kind"] == "crop" and crop_meta["T"] == 4
    assert q.ndim == 3 and q.shape[:2] == (len(ids), 9)
    assert ids.dtype.kind == "U" and len(np.unique(ids)) == len(ids)
    assert labels.dtype.kind in "iu" and labels.shape == ids.shape
    assert np.all((labels >= 0) & (labels < q.shape[-1]))
    assert np.isfinite(q).all() and (q >= 0).all()
    np.testing.assert_allclose(q.sum(axis=-1, dtype=np.float64), 1.0, rtol=0, atol=1e-6)
    with np.load(oof, allow_pickle=False) as z:
        np.testing.assert_array_equal(ids, z["image_ids"])
        folds = z["folds"]
    assert folds.shape == ids.shape and np.array_equal(np.unique(folds), np.arange(5))
    with np.load(donor, allow_pickle=False) as z:
        meta = json.loads(str(z["metadata"]))
        assert meta["kind"] == "crop_donor" and meta["T"] == 4
        np.testing.assert_array_equal(z["image_ids"], ids)
        np.testing.assert_array_equal(z["labels"], labels)
        same = z["donor_rows"]
        assert same.dtype.kind in "iu" and same.shape == ids.shape
        assert np.all((same >= 0) & (same < len(ids)))
        np.testing.assert_array_equal(z["donor_ids"], ids[same])
        np.testing.assert_array_equal(same, single_targets.select_donors(ids.tolist(), labels, folds))
        assert np.all(labels[same] == labels) and np.all(folds[same] != folds)
        np.testing.assert_array_equal(z["region_targets"], q[same])
    diff = different_class_rows(ids, labels, folds)
    assert np.all(labels[diff] != labels) and np.all(folds[diff] != folds)
    mapping = perms.cycle_table(ids.tolist(), perms.SALT_VFIXED)
    assert np.all(np.sort(mapping, axis=1) == np.arange(9))
    assert np.all(mapping != np.arange(9)) and all(map(perms.is_single_nine_cycle, mapping))
    sources = {"crop": str(crop), "donor": str(donor), "training_fold_index": str(oof)}
    return q, labels, same, diff, mapping, sources


def kl(p, q):
    return rel_entr(p, q).sum(axis=-1)


def js(p, q):
    mid = (p + q) * 0.5
    return (kl(p, mid) + kl(q, mid)) * 0.5


def true_probability(p, labels):
    values = p[np.arange(len(labels))[:, None], np.arange(9), labels[:, None]]
    # Canonical summation order preserves the within-image permutation identity exactly.
    return np.sort(values, axis=1).mean(axis=1)


def image_metrics(q, labels, same, diff, mapping):
    n = len(labels)
    metrics = {arm: {key: np.empty(n) for key in METRICS} for arm in ARMS}
    original = np.empty(n)
    within = np.empty(n)
    for start in range(0, n, 128):
        sl = slice(start, start + 128)
        raw = q[sl].astype(np.float64)
        y = labels[sl]
        rows = np.arange(len(y))[:, None]
        moved = raw[rows, mapping[sl]]
        np.testing.assert_array_equal(moved[rows, np.argsort(mapping[sl], axis=1)], raw)
        original[sl] = true_probability(raw, y)
        # Remove only storage rounding of the softmax sum for information divergences.
        p = raw / raw.sum(axis=-1, keepdims=True)
        best = raw.argmax(axis=-1)
        within[sl] = sum(js(p[:, j], p[:, k]) for j, k in combinations(range(9), 2)) / 36
        for arm, alt in (("vfixed", moved), ("donor", q[same[sl]]), ("diffclass", q[diff[sl]])):
            alt = np.asarray(alt, dtype=np.float64)
            a = alt / alt.sum(axis=-1, keepdims=True)
            m = metrics[arm]
            m["js"][sl] = js(a, p).mean(axis=1)
            m["kl_a_q"][sl] = kl(a, p).mean(axis=1)
            m["kl_q_a"][sl] = kl(p, a).mean(axis=1)
            m["true_prob"][sl] = true_probability(alt, y)
            top = alt.argmax(axis=-1)
            m["argmax_agree"][sl] = (top == best).mean(axis=1)
            m["argmax_true"][sl] = (top == y[:, None]).mean(axis=1)
    np.testing.assert_array_equal(metrics["vfixed"]["true_prob"], original)
    return metrics, original, within


def estimands(image_means):
    """Five ratios of image means and the mean of per-image pairwise JS."""
    mis_js, donor_js, ref_js, mis_y, donor_y, ref_y, original_y, within = image_means.T
    assert np.all(ref_js > 0) and np.all(original_y > 0)
    return np.column_stack((mis_js / ref_js, donor_js / ref_js, mis_y / original_y,
                            donor_y / original_y, ref_y / original_y, within))


def bootstrap(metrics, original, within, labels, seed):
    values = np.column_stack([*(metrics[a]["js"] for a in ARMS),
                              *(metrics[a]["true_prob"] for a in ARMS), original, within])
    point = estimands(values.mean(axis=0, keepdims=True))[0]
    draws = np.empty((N_BOOT, len(point)))
    rng = np.random.default_rng(seed)
    strata = [values[labels == c] for c in np.unique(labels)]
    for start in range(0, N_BOOT, 128):
        block = draws[start:start + 128]
        totals = np.zeros((len(block), values.shape[1]))
        for group in strata:
            sample = rng.integers(len(group), size=(len(block), len(group)))
            totals += group[sample].sum(axis=1)
        block[:] = estimands(totals / len(labels))
    assert point[2] == 1 and np.all(draws[:, 2] == 1)
    return point, draws


def estimates(point, draws):
    return {key: {"estimate": float(point[j]),
                  "ci95": np.quantile(draws[:, j], [0.025, 0.975]).tolist(),
                  "bootstrap_distribution": distribution(draws[:, j])}
            for j, key in enumerate((*RATIOS, "within_image_pairwise_js"))}


def dataset_result(dataset):
    q, labels, same, diff, mapping, sources = load_training(dataset)
    metrics, original, within = image_metrics(q, labels, same, diff, mapping)
    point, draws = bootstrap(metrics, original, within, labels, SEEDS[dataset])
    intervals = estimates(point, draws)
    within_summary = distribution(within)
    within_summary["mean_ci95"] = intervals.pop("within_image_pairwise_js")["ci95"]
    result = {
        "inputs": sources, "n_train": len(labels), "n_regions": q.shape[1],
        "n_classes": q.shape[-1], "temperature": 4,
        "original_true_probability": distribution(original),
        "targets": {arm: {k: distribution(v) for k, v in m.items()} for arm, m in metrics.items()},
        "within_image_pairwise_js": within_summary, "ratios": intervals,
    }
    return result, point, draws


def four(item):
    return " / ".join(f"{item[k]:.6f}" for k in ("mean", "median", "p10", "p90"))


def interval(item):
    lo, hi = item["ci95"]
    return f"{item['estimate']:.6f} [{lo:.6f}, {hi:.6f}]"


def markdown(result):
    lines = ["# E4 区域目标差异", "", "## 判读", "", *result["interpretation"], ""]
    for ds, label in (("aircraft", "Aircraft"), ("cub", "CUB")):
        d = result["datasets"][ds]
        lines.extend([f"## {label}", "", f"训练图像 {d['n_train']} 张。下表各格依次为均值 / 中位数 / P10 / P90。"
                      "每张图先平均九个区域，散度使用自然对数，概率和一致率使用 0 至 1。",
                      "", f"原目标真类概率（同一口径）为 {four(d['original_true_probability'])}。", "",
                      "| 目标 | " + " | ".join(METRICS.values()) + " |",
                      "|" + "---|" * (len(METRICS) + 1)])
        for arm, name in ARMS.items():
            cells = [four(d["targets"][arm][k]) for k in METRICS]
            lines.append("| " + " | ".join([name, *cells]) + " |")
        lines.append("")
    lines.extend(["## 图内区域差异", "", "每图计算 36 个不同位置对的平均 JS，再跨图汇总。", "",
                  "| 数据集 | 均值 / 中位数 / P10 / P90（nat） | 均值的 95% 区间 |", "|---|---|---|"])
    for ds, d in result["datasets"].items():
        within = d["within_image_pairwise_js"]
        lo, hi = within["mean_ci95"]
        lines.append(f"| {ds} | {four(within)} | [{lo:.6f}, {hi:.6f}] |")
    lines.extend(["", "## 归一化差距与真类概率比", "",
                  "归一化差距以不同类同位置的平均 JS 为分母；真类概率比以原目标的平均真类概率为分母。"
                  "各比值先分别对图像取均值，再相除。每个数据集独立按类重抽训练图像 20,000 次，"
                  "同一图的所有指标一起抽取。方括号内为 95% 百分位区间。", "",
                  "| 指标 | Aircraft | CUB | Aircraft − CUB |", "|---|---|---|---|"])
    for k, label in RATIOS.items():
        cols = [interval(result["datasets"][ds]["ratios"][k]) for ds in ("aircraft", "cub")]
        lines.append("| " + " | ".join([label, *cols, interval(result["aircraft_minus_cub"][k])]) + " |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out.resolve()
    root = Path(__file__).resolve().parents[2]
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    command = shlex.join([sys.executable, "-m", "analysis.ravd_replay.e4_target_gap", "--out", str(out)])
    result = {"commit": commit, "command": "CUDA_VISIBLE_DEVICES='' " + command,
              "bootstrap": {"unit": "training_image", "strata": "class", "replicates": N_BOOT,
                            "dataset_seeds": SEEDS, "interval": "percentile_95"},
              "salts": {"vfixed": perms.SALT_VFIXED, "donor": single_targets.SALT_DONOR, "diffclass": DIFF_SALT},
              "datasets": {}}
    points, draws = {}, {}
    for ds in SEEDS:
        result["datasets"][ds], points[ds], draws[ds] = dataset_result(ds)
    delta = estimates(points["aircraft"] - points["cub"], draws["aircraft"] - draws["cub"])
    result.update(aircraft_minus_cub=delta, interpretation=interpretation(delta))
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "target_gap.json", result)
    with atomic_output(out / "REPORT.md") as stream:
        stream.write(markdown(result).encode("utf-8"))


if __name__ == "__main__":
    main()
