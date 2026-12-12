"""Prepare and audit class-prior controls from sealed development inputs on chern."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import entr

from . import single_targets as targets, single_training, train

DATASETS = ("cub", "aircraft", "cars")
SEEDS = (101, 211, 307, 401, 503)
ARMS = {"ClassMean": "ClassMean", "RegKL": "RegKL", "G_modern": "G_mod", "G_modern_ls": "G_mod+LS"}
BASE = "region_uniform_class_mean"
TOL = 1e-6


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def sources(stage2):
    frozen = read(stage2)
    reuse, configs = [], {}
    for row in frozen["stage1"] + frozen["stage2"]:
        if row["group"] not in ("Stage1", "W3", "5b") or row["arm"] not in ARMS:
            continue
        ds, seed = row["dataset"], row["seed"]
        directory = Path(row["directory"])
        if not directory.is_dir() or directory.name != row["run_name"]:
            raise ValueError(f"reference directory mismatch: {directory}")
        entry = {k: row[k] for k in ("dataset", "seed", "run_name", "directory")}
        reuse.append(dict(entry, arm=ARMS[row["arm"]]))
        if row["arm"] == "ClassMean":
            cfg = read(directory / "config.json")
            if (train.config_sha256(cfg) != row["config_sha256"] or cfg["run_name"] != row["run_name"]
                    or (cfg["dataset"], cfg["seed"]) != (ds, seed)
                    or Path(cfg["output_dir"]) / cfg["run_name"] != directory):
                raise ValueError(f"source configuration mismatch: {directory}")
            train.validate_config(cfg)
            if (cfg["method"] != BASE or cfg["recipe"] != "modern_ft" or cfg["epochs"] != 60
                    or cfg["student_backbone"] != "mobilenet_v3_large" or cfg["input_resolution"] != 352
                    or cfg["selection_source"] != "recal" or not cfg["val_bn_recal"]
                    or cfg["method_params"] != {"kd_weight": 0.25, "scale_multiplier": 0.25}):
                raise ValueError(f"unexpected ClassMean settings: {directory}")
            configs[ds, seed] = cfg
    expected = {(d, s, a) for d in DATASETS for s in SEEDS for a in ARMS.values()}
    if len(reuse) != len(expected) or {(r["dataset"], r["seed"], r["arm"]) for r in reuse} != expected:
        raise ValueError("incomplete or duplicate reference jobs")
    for ds in DATASETS:
        for key in ("manifest_path", "formal_head_path", "region_targets_path", "control_targets_path",
                    "teacher_view_cache", "teacher_global_cache"):
            if len({configs[ds, seed][key] for seed in SEEDS}) != 1:
                raise ValueError(f"{ds} disagrees across seeds on {key}")
    return reuse, configs


def target_path(root, ds, variant, seed):
    suffix = f"_s{seed}" if variant == "perm" else ""
    return root / "targets" / f"{ds}_crop_class_mean_{variant}{suffix}.npz"


def entropy(q):
    return entr(q.astype(np.float64)).sum(-1)


def max_error(a, b):
    return float(np.abs(a.astype(np.float64) - b).max())


def check_dataset(root, configs, ds):
    cfg = configs[ds, 101]
    manifest = Path(cfg["manifest_path"])
    inputs = targets.class_mean_inputs(manifest, Path(cfg["formal_head_path"]).parent)
    dataset, ids, labels, tau, means, counts, _ = inputs
    base = single_training.SingleImageTrainingData(cfg).targets.numpy()
    if dataset != ds or not np.array_equal(base, means):
        raise ValueError(f"{ds} regenerated ClassMean differs from the original")
    rows = [r for r in read(manifest)["records"] if r["split"] == "train"]
    folds = np.array([r["fold"] for r in rows])
    _, groups = np.unique(np.stack([labels, folds], axis=1), axis=0, return_index=True)
    n, _, classes = base.shape
    if classes < 6:
        raise ValueError("top-five retention requires at least five non-target classes")
    i = np.arange(n)
    true = base[i, :, labels]
    h = entropy(base)
    non_target = np.arange(classes) != labels[:, None]
    top = np.argsort(-np.where(non_target, base[:, 0], -np.inf), kind="stable")[:, :5]

    def generate(variant, seed):
        path = target_path(root, ds, variant, seed)
        targets.write_class_mean(path, inputs, "crop_class_mean_" + variant, seed)
        with np.load(path, allow_pickle=False) as table:
            for key, expected in (("image_ids", ids), ("labels", labels), ("tau", tau), ("donor_counts", counts)):
                np.testing.assert_array_equal(table[key], expected)
            q = table["region_targets"]
        if q.shape != base.shape or not np.all(q == q[:, :1]) or not np.all(np.isfinite(q) & (q >= 0)):
            raise ValueError(f"invalid regional distributions: {path}")
        return q

    flat = generate("flat", None)
    other = flat[:, 0][non_target].reshape(n, -1)
    spread = float(np.ptp(other, axis=1).max())
    flat_true = max_error(flat[i, :, labels], true)
    mass_error = max_error(flat.sum(-1, dtype=float), 1)
    expected = (1 - true[:, 0].astype(float)) / (classes - 1)
    if flat_true or spread or mass_error > TOL or not np.array_equal(other[:, 0], expected.astype(flat.dtype)):
        raise ValueError(f"{ds} flat check failed: {flat_true}, {spread}, {mass_error}")
    errors = int(np.count_nonzero(base[groups, 0].argmax(-1) != labels[groups]))
    result = dict(dataset=ds, images=n, classes=classes, class_folds=len(groups), wrong_argmax=errors,
                  wrong_argmax_fraction=errors / len(groups), random_top5=5 / (classes - 1),
                  class_mean_entropy=float(h.mean()), flat_entropy=float(entropy(flat).mean()),
                  flat=dict(passed=True, true_max=flat_true, non_target_range_max=spread,
                            row_sum_error_max=mass_error, path=str(target_path(root, ds, "flat", None))),
                  sources={k: cfg[k] for k in ("manifest_path", "formal_head_path", "region_targets_path",
                                                "control_targets_path", "teacher_view_cache")}, perm=[])
    ordered = np.sort(base, axis=-1)
    for seed in SEEDS:
        q = generate("perm", seed)
        maps = np.stack([targets.class_mean_permutation(classes, ds, seed, y) for y in range(classes)])
        if not np.array_equal(np.sort(maps), np.broadcast_to(np.arange(classes), maps.shape)):
            raise ValueError(f"{ds} {seed} invalid permutation")
        fixed = maps == np.arange(classes)
        if not np.array_equal(fixed, np.eye(classes, dtype=bool)):
            raise ValueError(f"{ds} {seed} invalid fixed points")
        np.testing.assert_array_equal(q[i[:, None], 0, maps[labels]], base[:, 0])
        h_perm = entropy(q)
        deviations = dict(entropy_max=max_error(h_perm, h), true_max=max_error(q[i, :, labels], true),
                          sorted_max=max_error(np.sort(q), ordered))
        if max(deviations.values()) > TOL:
            raise ValueError(f"{ds} {seed} permutation check failed: {deviations}")
        moved = maps[labels[:, None], top]
        retained = (moved[:, :, None] == top[:, None, :]).any(-1).mean(-1)
        result["perm"].append(dict(seed=seed, passed=True, fixed_non_targets=0, **deviations,
                                   entropy=float(h_perm.mean()), top5=float(retained.mean()),
                                   top5_class_fold=float(retained[groups].mean()),
                                   path=str(target_path(root, ds, "perm", seed))))
    result["top5"] = float(np.mean([r["top5"] for r in result["perm"]]))
    return result


def report(results):
    lines = ["# 类别先验置换对照 · 训练前操纵检查", "",
             "三个数据集的置换与摊平核对均通过。数据来自密封开发清单的训练行。逐行检查覆盖九个区域，熵使用自然对数。"
             "平均熵与前五名保留率按训练图像等权，类别平均误判率按真类与折的组合等权。"
             "前五名按非目标概率降序、同分按类别索引升序选取，统计置换后仍在原集合的比例。", "",
             "置换的熵、真类概率、排序向量最大绝对偏差均须不超过 1e-6，非目标固定点须为零。"
             "摊平表须保留真类概率，非目标概率相等并符合均分公式。", ""]
    for d in results:
        f = d["flat"]
        lines.extend([f"## {d['dataset']}", "",
                      f"训练图像 {d['images']} 张。类平均 argmax ≠ y 的比例为 "
                      f"{d['wrong_argmax']}/{d['class_folds']}（{d['wrong_argmax_fraction']:.4%}）。"
                      f"前五名平均保留率 {d['top5']:.4%}，随机参照 5/(C−1) 为 {d['random_top5']:.4%}。", "",
                      f"摊平通过，真类概率最大偏差 {f['true_max']:.3g}，非目标行内最大极差 "
                      f"{f['non_target_range_max']:.3g}，行和最大偏差 {f['row_sum_error_max']:.3g}。", "",
                      "|种子|熵最大偏差|真类最大偏差|排序最大偏差|非目标固定点|原平均熵|置换平均熵|摊平平均熵|前五名保留率|",
                      "|---|---|---|---|---|---|---|---|---|"])
        for r in d["perm"]:
            lines.append(f"|{r['seed']}|{r['entropy_max']:.3g}|{r['true_max']:.3g}|{r['sorted_max']:.3g}|"
                         f"{r['fixed_non_targets']}|{d['class_mean_entropy']:.9f}|{r['entropy']:.9f}|"
                         f"{d['flat_entropy']:.9f}|{r['top5']:.4%}|")
        lines.append("")
    return "\n".join(lines)


def freeze(root, reuse, configs, commit):
    from analysis.ravd_replay.jobs_c import _make_queue
    from tools.gpu_pool import load_pool_jobs

    delivery = root / "return"
    checks = read(delivery / "checks.json")
    if checks["code_commit"] != commit or [d["dataset"] for d in checks["datasets"]] != list(DATASETS):
        raise ValueError("missing checks for this revision")
    for d in checks["datasets"]:
        if (not d["flat"]["passed"] or [r["seed"] for r in d["perm"]] != list(SEEDS)
                or not all(r["passed"] for r in d["perm"])):
            raise ValueError("manipulation checks incomplete")
    queue = delivery / "configs"
    queue.mkdir()
    jobs, anchors, all_configs = [], [], []
    for (ds, seed), source in sorted(configs.items()):
        for variant in (["perm", "flat", "anchor"] if seed == 101 else ["perm", "flat"]):
            anchor = variant == "anchor"
            name = f"prior_{ds}_class_mean_{variant}_s{seed}"
            cfg = dict(source, run_name=name, output_dir=str(root / "runs"))
            if not anchor:
                cfg.update(method=BASE + "_" + variant, control_targets_path=str(target_path(root, ds, variant, seed)))
            path = queue / (name + ".json")
            save(path, cfg)
            saved = train.validate_config(path)
            changed = sorted(k for k in source.keys() | saved.keys() if source.get(k) != saved.get(k))
            allowed = ["output_dir", "run_name"] if anchor else ["control_targets_path", "method", "output_dir", "run_name"]
            if changed != allowed or saved["coef_a"].hex() != source["coef_a"].hex():
                raise ValueError(f"copy mismatch: {name}")
            single_training.check_calibrations(saved)
            single_training.SingleImageTrainingData(saved)
            entry = dict(dataset=ds, seed=seed, run_name=name, directory=str(root / "runs" / name),
                         arm={"anchor": "ClassMean", "perm": "ClassMeanPerm", "flat": "ClassMeanFlat"}[variant],
                         method=saved["method"], source_run=source["run_name"], changed_fields=changed,
                         coef_a=saved["coef_a"], source_coef_a=source["coef_a"], bit_equal=True)
            (anchors if anchor else jobs).append(entry)
            all_configs.append(saved)
    save(queue / "queue.json", _make_queue("class_prior", all_configs, per_gpu=2))
    if len(load_pool_jobs([queue / "queue.json"], [], [])) != 33 or len(jobs) != 30 or len(anchors) != 3:
        raise ValueError("unexpected queue size")

    def pairs(contrasts):
        return [dict(dataset=d, left=a, right=b) for d in DATASETS for a, b in contrasts]

    primary = pairs([("ClassMean", "ClassMeanPerm"), ("ClassMeanPerm", "ClassMeanFlat")])
    secondary = pairs([("ClassMeanFlat", "G_mod+LS"), ("ClassMeanFlat", "G_mod"),
                       ("ClassMeanPerm", "G_mod"), ("ClassMean", "ClassMeanFlat")])
    secondary.extend(dict(dataset=a["dataset"], left=a["run_name"], right=a["source_run"], seeds=[101])
                     for a in anchors)
    save(delivery / "frozen.json", dict(
        schema="ravd_class_prior_frozen_v1", code_commit=commit, seeds=SEEDS, salt=targets.CLASS_MEAN_SALT,
        jobs=jobs, anchors=anchors, reuse=reuse, queue="configs/queue.json", checks="checks.json",
        anchor_rule="All three must match selected epoch and bitwise validation macro recall at every epoch. "
                    "Otherwise rerun the other 12 ClassMean jobs and use all 15 current-code runs for comparisons. "
                    "Keep original Stage 2 Table 3 values and disclose anchor results.",
        selection="recal validation macro recall maximum, earliest tied epoch",
        primary_bh_family=primary, secondary=secondary,
        secondary_summary=["mean_difference_pp", "percentile_95", "winning_seeds"],
        equivalence_bounds_pp=[-0.5, 0.5],
        decisions={"difference": "q <= 0.05; direction by sign of mean difference",
                   "practical_equivalence": "q > 0.05 and lower90 > -0.5 and upper90 < 0.5 pp",
                   "unresolved": "otherwise"},
        statistics=dict(script="experiments/ravd/single_stats.py", metric="official_test_macro_recall_pp",
                        n_boot=20000, rng_seed=20270112, image_resampling="class_stratified",
                        training_seed_resampling="paired", shared_draws="all arms within dataset",
                        intervals="percentile 95% and 90% from same draws", p="two-sided zero-centered bootstrap",
                        correction="BH within six primary contrasts only", secondary_testing=False),
        failure_rule="Nonfinite loss: missing, no retry or replacement, disclose paired seed intersection. "
                     "Infrastructure failure: identical configuration retry allowed.",
        disclosure="Designed after Stage 2 results. New-arm test results unseen at freeze."))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "freeze"])
    parser.add_argument("stage2", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("commit")
    args = parser.parse_args()
    reuse, configs = sources(args.stage2)
    root = args.root.resolve()
    if args.action == "check":
        (root / "targets").mkdir(parents=True)
        delivery = root / "return"
        delivery.mkdir()
        results = [check_dataset(root, configs, ds) for ds in DATASETS]
        save(delivery / "checks.json", dict(code_commit=args.commit, tolerance=TOL, datasets=results))
        (delivery / "REPORT.md").write_text(report(results), encoding="utf-8")
    else:
        freeze(root, reuse, configs, args.commit)


if __name__ == "__main__":
    main()
