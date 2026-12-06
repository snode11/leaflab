"""Chinese Markdown tables from the same prediction analysis as the JSON product."""
from __future__ import annotations

from .matrix import MAIN_ROLES, CONTROL_ROLES


def markdown(matrix, split, result, source):
    from analysis.ravd_step3.report import interval, link, number, table

    title = "验证集" if split == "val" else "官方测试集"
    decision = result["gate"]
    sections = [f"# RAVD v4 确认矩阵 · {title}",
                f"训练审计通过 {len(matrix.runs)} / {len(matrix.reg['jobs'])} 个作业。"
                f"逐类翻转计数、配对结果和输入路径见{link(source)}。",
                "## 验证门槛",
                "按同一学生、同一种子配对计算主方法减对照的宏召回差，单位为百分点（pp）。",
                table(["数据集", "学生", "方法", "对照", "逐种子差（种子 / pp）", "平均差 pp"],
                      ([dataset, r["student"], r["method"], r["comparator"],
                        "，".join(f"{s} / {number(d)}" for s, d in zip(r["seed_ids"], r["per_seed_pp"])),
                        number(r["mean_pp"])] for dataset, r in decision["datasets"].items()))]
    state = "启用" if decision["enabled"] else "关闭"
    sections.append(f"预注册验证门槛{state}，决策为 `{decision['decision']}`。"
                    + ("测试集保持封存。" if decision["decision"] == "stop" else "测试集读取须通过冻结记录与解锁文件校验。"))

    def absolute_scores(roles):
        rows = []
        for dataset, summary in result["datasets"].items():
            for student, methods in summary["students"].items():
                for role in roles:
                    method = matrix.reg["methods"][role]["name"]
                    if method in methods:
                        m = methods[method]
                        rows.append([dataset, student, method, summary["n_photos"], len(m["seed_ids"]),
                                     number(100 * m["mean_macro_recall"]), number(100 * m["mean_top1"]),
                                     number(m["mean_nll"])])
        return table(["数据集", "学生", "方法", "照片数", "种子数", "平均宏召回 %", "平均 Top-1 %", "平均 NLL"], rows)

    sections.extend(["## 主表", absolute_scores(MAIN_ROLES), "## 机制对照", absolute_scores(CONTROL_ROLES)])
    settings = result["settings"]
    sections.extend(["## H1 主比较",
                     f"每个数据集共用 {settings['n_boot']:,} 次类内照片与配对种子重抽样，随机种子为 "
                     f"{settings['rng_seed']}。两个平均差均须达到 +{number(settings['threshold_pp'])} pp，"
                     "且各自的 Bonferroni 区间下界均须大于零。"])
    if split == "val":
        sections.append("验证集上的 H1、H2 仅作描述，正式确认使用官方测试集。")
    outcomes = {"meets_criterion": "达到标准", "excludes_prespecified_gain": "排除预设收益",
                "undecided": "未决", "not_met": "未达到标准"}

    def comparison_table(rows, decisions):
        return table(["比较", "数据集", "学生", "方法", "对照", "平均差 pp", "覆盖率", "区间 pp", "固定模型区间 pp", "判读"],
                     ([r["name"], r["dataset"], r["student"], r["method"], r["comparator"], number(r["point_estimate_pp"]),
                       number(100 * r["coverage"]) + "%" if "coverage" in r else "—",
                       interval(r["interval_pp"]) if "interval_pp" in r else "—",
                       interval(r["fixed_models_interval_pp"]) if "fixed_models_interval_pp" in r else "—", verdict]
                      for r, verdict in zip(rows, decisions, strict=True)))

    h1, h2, reported = result["h1"]["contrasts"], result["h2"]["contrasts"], result["reported"]
    verdict = "达到" if result["h1"]["verdict"] == "pass" else "未达到"
    sections.extend([comparison_table(h1, [outcomes[r["outcome"]] for r in h1]),
                     f"{title}跨数据集 H1 {verdict}预注册标准。",
                     "### H2 机制比较", "两项机制比较构成单独的 Bonferroni 家族。正式推断以测试集 H1 通过为前提。"])
    if split == "test" and result["h2"]["tested"]:
        h2_decisions = ["下界为正" if r["lower_bound_positive"] else "下界未大于零" for r in h2]
    else:
        h2_decisions = ["描述性" if split == "val" else "H1 未通过，未检验"] * len(h2)
    sections.extend([comparison_table(h2, h2_decisions), "## 预注册 reported 比较"])
    directions = {"positive": "正", "negative": "负", "zero": "零"}
    sections.append(comparison_table(reported, [
        "仅看方向 · " + directions[r["direction"]] if r["direction_only"] else "描述性，区间未作多重调整"
        for r in reported]))
    sections.extend(["## 逐种子配对差与由对转错的图数",
                     "每个计数对应一个种子下的原图数。方向从对照到主方法。逐类计数保存在同名 JSON 的 flips 字段。"])
    rows = []
    for r in [*h1, *h2, *reported]:
        per, flips = r["per_seed"], r["flips"]
        for i, seed in enumerate(per["seed_ids"]):
            rows.append([r["name"], r["dataset"], r["student"], seed, number(per["macro_recall_pp"][i]),
                         number(per["top1_pp"][i]), number(per["nll_nats"][i]),
                         sum(flips["correct_to_wrong"][i]), sum(flips["wrong_to_correct"][i])])
    sections.append(table(["比较", "数据集", "学生", "种子", "宏召回差 pp", "Top-1 差 pp", "NLL 差",
                           "由对转错（图）", "由错转对（图）"], rows))
    return "\n\n".join(sections)
