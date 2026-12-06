"""Validation macro recall, paired contrasts and the exploratory D1–D3 decision rules.

python -m experiments.ravd.single_diag_stats RUNS --json report.json --markdown report.md
Optionally add --step3 PATH/validation_results.json to tabulate between-run variation.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import math
from pathlib import Path

import numpy as np

from . import single_diag_jobs as jobs, single_stats as stats
from .evaluate import atomic_output, write_json
from .single_dev_jobs import read
from .train import config_sha256

SUPPORT, OPPOSITE, UNDECIDED = "支持", "相反", "未决"
D1 = (("G_cal", "G"), ("region_uniform", "G"), ("G_cal", "region_uniform"),
      ("region_uniform_cal", "G_cal"), ("G_oof", "G_cal"))
D2 = (("crop_replay", "region_uniform"), ("crop_replay", "crop_replay_deploy_grid"),
      ("crop_replay", "crop_replay_overview"), ("crop_replay_hard", "G"), ("crop_replay", "G"))
D3_STRONG = (("region_uniform", "crop_replay"), ("region_sdd", "crop_replay"))
D3_WEAK = (("replay_region_rank", "crop_replay"),)


def _method(teacher, strong, row):
    return "/".join((teacher, "strong" if strong else "standard", row))


def _load_dataset(runs, dataset):
    methods, records = {}, {}
    for fit in jobs.fits():
        if fit.dataset != dataset:
            continue
        directory = runs / f"diag_{fit.group}" / fit.run_name
        record = read(directory / "run_record.json")
        epoch = record.get("selected_epoch")
        if (record.get("status") != "completed" or type(epoch) is not int
                or not 1 <= epoch <= (60 if fit.strong else 20)):
            raise ValueError(f"unfinished run or invalid selected epoch: {directory}")
        config_path = directory / "config.json"
        if config_path.is_file():
            cfg = read(config_path)
            if (cfg["run_name"] != fit.run_name or cfg["seed"] != fit.seed or cfg["dataset"] != fit.dataset
                    or cfg["selection_metric"] != "macro_recall"
                    or config_sha256(cfg) != record.get("config_sha256")):
                raise ValueError(f"run record and diagnostic config differ: {directory}")
        pred = stats.load_predictions(directory / "val_predictions_selected.npz")
        if (pred.image_ids.ndim != 1 or pred.labels.shape != pred.image_ids.shape
                or pred.probs.ndim != 2 or len(pred.probs) != len(pred.image_ids)):
            raise ValueError(f"prediction rows differ in length or dimensions: {directory}")
        # Match photographs by ID even if predictions were exported in a different order.
        order = np.argsort(pred.image_ids)
        aligned = stats.Predictions(*(array[order] for array in pred))
        method = _method(fit.teacher, fit.strong, fit.row)
        methods.setdefault(method, {})[fit.seed] = aligned
        records[fit.run_name] = record
    data = stats.align(methods)
    if np.unique(data.labels).size != data.num_classes:
        raise ValueError(f"{dataset}: incomplete validation class support")
    return data, records


def _comparisons():
    for teacher in jobs.TEACHERS:
        for a, b in D1:
            yield "D1", teacher, False, a, b
    for a, b in D2:
        yield "D2", "dinov2", False, a, b
    for a, b in D3_STRONG:
        yield "D3", "dinov2", True, a, b
    for a, b in D3_WEAK:
        yield "D3", "vitb16", False, a, b


def _id(group, dataset, teacher, a, b):
    return f"{group}/{dataset}/{teacher}/{a}-{b}"


def _result(per_seed, draws):
    low, high = stats.percentile_interval(draws, family_size=1)
    mean = sum(per_seed) / len(per_seed)
    return {"mean_pp": float(mean), "mean_pp_exact": str(mean),
            "by_seed_pp": dict(zip(jobs.SEEDS, map(float, per_seed))), "positive_seeds": sum(x > 0 for x in per_seed),
            "interval_pp": [low, high], "direction": SUPPORT if low > 0 else OPPOSITE if high < 0 else UNDECIDED}


def _rules(contrasts):
    rules = {}

    def get(group, dataset, teacher, a, b):
        return contrasts[_id(group, dataset, teacher, a, b)]

    def mean(result):
        return Fraction(result["mean_pp_exact"])

    def add(name, conclusion, conditions, finding):
        rules[name] = {"conclusion": conclusion, "conditions": conditions, "finding": finding}

    def agreement(directions):
        return directions[0] if all(d == directions[0] for d in directions) else UNDECIDED

    conditions, directions, calibrated = {}, [], {}
    for teacher in jobs.TEACHERS:
        result = get("D1", "aircraft", teacher, "G_cal", "region_uniform")
        directions.append(result["direction"])
        conditions[f"{teacher} 区间支持或未决"] = result["direction"] in (SUPPORT, UNDECIDED)
        conditions[f"{teacher} 均差 ≥ 0"] = mean(result) >= 0
        calibrated[teacher] = get("D1", "aircraft", teacher, "region_uniform_cal", "G_cal")["direction"]
    temperature = SUPPORT if all(conditions.values()) else OPPOSITE if all(d == OPPOSITE for d in directions) else UNDECIDED
    add("D1.1/Aircraft/温度解释", temperature, conditions,
        "温度口径可解释 Aircraft 的原增益，撤回弱教师与 H3 相关的区域优于 G 表述。"
        if temperature == SUPPORT else "未满足撤回表述的条件。")
    post = agreement(list(calibrated.values()))
    add("D1.1/Aircraft/校准后区域增益", post, {f"{t} 区间支持": d == SUPPORT for t, d in calibrated.items()},
        "两位教师均有校准后区域增益。" if post == SUPPORT else "未建立两位教师共同的校准后区域增益。")
    for dataset in jobs.DATASETS:
        for teacher in jobs.TEACHERS:
            direction = get("D1", dataset, teacher, "G_oof", "G_cal")["direction"]
            add(f"D1.2/{dataset}/{teacher}/训练图记忆", direction, {"区间支持": direction == SUPPORT},
                "正式头的训练图记忆损害整图软目标。" if direction == SUPPORT else "未建立训练图记忆损害。")

    gap = mean(get("D2", "cub", "dinov2", "crop_replay", "region_uniform"))
    native = get("D2", "cub", "dinov2", "crop_replay", "crop_replay_deploy_grid")
    cross = get("D2", "cub-aircraft", "dinov2", "crop_replay", "crop_replay_deploy_grid")
    conditions = {"CUB 区间支持": native["direction"] == SUPPORT, "CUB 均差 ≥ gap/2": mean(native) >= gap / 2,
                  "CUB 减 Aircraft 区间支持": cross["direction"] == SUPPORT}
    supports = all(conditions.values())
    small = {"CUB 区间未决": native["direction"] == UNDECIDED, "CUB 均差 < gap/4": mean(native) < gap / 4}
    native_result = SUPPORT if supports else OPPOSITE if all(small.values()) else UNDECIDED
    add("D2.1/CUB/原生分辨率细节", native_result, {**conditions, **small},
        {SUPPORT: "原图细节是 CUB 偏好重放的主要来源。", OPPOSITE: "原生分辨率不是主要来源。",
         UNDECIDED: "原生分辨率的主要来源解释未决。"}[native_result] + "结论限于本取样流程，含插值与混叠。")
    for dataset in jobs.DATASETS:
        direction = get("D2", dataset, "dinov2", "crop_replay", "crop_replay_overview")["direction"]
        add(f"D2.2/{dataset}/区域教师分布", direction, {"区间支持": direction == SUPPORT},
            "位置对应的区域教师分布仍有贡献。" if direction == SUPPORT else "未建立区域教师分布的额外贡献。")
        hard = mean(get("D2", dataset, "dinov2", "crop_replay_hard", "G"))
        replay = mean(get("D2", dataset, "dinov2", "crop_replay", "G"))
        meets = replay > 0 and hard >= replay / 2
        add(f"D2.3/{dataset}/类增强", SUPPORT if meets else UNDECIDED,
            {"重放增益 > 0": replay > 0, "真标签增益 ≥ 重放增益/2": hard >= replay / 2},
            "多读九个裁剪达到重放增益的一半。" if meets else "未达到方案的一半增益条件。")
    for row, comparator in D3_STRONG:
        direction = get("D3", "aircraft-cub", "dinov2", row, comparator)["direction"]
        add(f"D3.1/强配方/{row}", direction, {"差中差区间支持": direction == SUPPORT},
            "强配方保留正向差中差。" if direction == SUPPORT else "未建立强配方保留正向差中差。")
    direction = get("D3", "aircraft", "vitb16", *D3_WEAK[0])["direction"]
    add("D3.2/Aircraft/弱教师排序", direction, {"排序减重放区间相反": direction == OPPOSITE},
        "弱教师下降可归因于排序项。" if direction == OPPOSITE else "不作下降归因。")
    return rules


def analyze(runs, step3_results=None):
    runs = Path(runs)
    contrasts, paired, scores, records = {}, {}, {}, {}
    comparisons = list(_comparisons())
    pairs = [(_method(t, strong, a), _method(t, strong, b)) for _, t, strong, a, b in comparisons]
    # Each dataset has independent image and seed streams. Within a dataset all contrasts
    # share draws, with each sampled seed contributing both sides of its comparison.
    streams = np.random.SeedSequence(stats.RNG_SEED).spawn(len(jobs.DATASETS))
    for dataset, stream in zip(jobs.DATASETS, streams):
        data, completed = _load_dataset(runs, dataset)
        records.update(completed)
        draws = stats.bootstrap(data, pairs, n_boot=stats.N_BOOT, rng_seed=int(stream.generate_state(1)[0]))
        for fit in jobs.fits():
            if fit.dataset == dataset:
                key = _method(fit.teacher, fit.strong, fit.row)
                scores[fit.run_name] = float(data.metrics[key][fit.seed].macro_recall)
        for (group, teacher, _, a, b), pair in zip(comparisons, pairs):
            key = _id(group, dataset, teacher, a, b)
            per_seed, _ = stats._paired_seed_differences(data, *pair)
            samples = draws[pair]["seeds_resampled"]
            paired[key] = per_seed, samples
            contrasts[key] = _result(per_seed, samples)

    for group, first, second, a, b in (("D2", "cub", "aircraft", *D2[1]),
                                       *(("D3", "aircraft", "cub", a, b) for a, b in D3_STRONG)):
        left, right = (paired[_id(group, dataset, "dinov2", a, b)] for dataset in (first, second))
        key = _id(group, first + "-" + second, "dinov2", a, b)
        contrasts[key] = _result([a - b for a, b in zip(left[0], right[0])], left[1] - right[1])

    versions = {r["code_sha256"] for r in records.values() if "code_sha256" in r}
    if len(versions) > 1:
        raise ValueError("diagnostic runs use different training code versions")
    initial = {}
    for fit in jobs.fits():
        digest = records[fit.run_name].get("initial_state_sha256")
        if digest is not None and initial.setdefault((fit.tag, fit.seed), digest) != digest:
            raise ValueError(f"unpaired initial states for {fit.run_name}")
    report = {"n_boot": stats.N_BOOT, "rng_seed": stats.RNG_SEED, "seeds": jobs.SEEDS, "coverage": 0.95,
              "resampling": "Independent dataset streams in CUB, Aircraft order. Within each dataset all methods "
                            "share the class-stratified photo and paired training-seed draws.",
              "macro_recall": scores, "contrasts": contrasts, "rules": _rules(contrasts)}
    if step3_results is not None:
        reference = read(Path(step3_results))["validation_macro_recall"]
        reruns = {}
        for fit in jobs.fits():
            if fit.rerun:
                group = "strong" if fit.strong else "weak_teacher" if fit.teacher == "vitb16" else "main"
                original = reference[group][fit.tag][fit.source_row]["by_seed"][str(fit.seed)]
                if not math.isfinite(original) or not 0 <= original <= 1:
                    raise ValueError(f"invalid step-3 macro recall for {fit.source_name}")
                reruns[fit.run_name] = {"step3_run": fit.source_name, "seed": fit.seed,
                                        "difference_pp": 100 * (scores[fit.run_name] - original)}
        report["step3_reruns"] = reruns
    return report


def markdown(report):
    lines = ["# D1–D3 验证集诊断", "",
             f"五种子配对宏召回差（pp）。按类分层抽图、配对重抽种子 {report['n_boot']:,} 次，"
             f"随机种子 {report['rng_seed']}。区间为未经多重校正的 95% 百分位区间。", "",
             "| 对比（前者减后者） | 均差 pp | 正种子 / 5 | 95% 区间 pp | 方向 |",
             "|---|---:|---:|---:|---|"]
    for key, result in report["contrasts"].items():
        lo, hi = result["interval_pp"]
        lines.append(f"| {key} | {result['mean_pp']:.4f} | {result['positive_seeds']} | "
                     f"[{lo:.4f}, {hi:.4f}] | {result['direction']} |")
    lines += ["", "| 判读规则 | 结论 | 条件 | 解释 |", "|---|---|---|---|"]
    for name, rule in report["rules"].items():
        flags = "，".join(f"{k}（{'是' if v else '否'}）" for k, v in rule["conditions"].items())
        lines.append(f"| {name} | {rule['conclusion']} | {flags} | {rule['finding']} |")
    if "step3_reruns" in report:
        lines += ["", "| 重跑 | 第三步运行 | 种子 | 重跑减原值 pp |", "|---|---|---:|---:|"]
        for name, item in report["step3_reruns"].items():
            lines.append(f"| {name} | {item['step3_run']} | {item['seed']} | {item['difference_pp']:.4f} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--markdown", required=True, type=Path)
    parser.add_argument("--step3", type=Path)
    args = parser.parse_args(argv)
    if args.json.resolve() == args.markdown.resolve():
        parser.error("JSON and Markdown need different output paths")
    report = analyze(args.runs, args.step3)
    for path in (args.json, args.markdown):
        path.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.json, report)
    with atomic_output(args.markdown) as stream:
        stream.write(markdown(report).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
