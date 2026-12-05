"""Traceable Markdown tables for validation, confirmation and mechanism results."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from experiments.ravd import evaluate
from experiments.ravd.data.dataset import file_sha256
from .matrix import read_json
from .predictions import stop_rule


def write_text(path, text):
    with evaluate.atomic_output(path) as stream:
        stream.write((text.rstrip() + "\n").encode("utf-8"))


def link(path):
    name = Path(path).name
    return f"[{name}]({quote(name)})"


def number(value):
    return "—" if value is None else f"{value:.6g}"


def interval(bounds):
    return "[" + ", ".join(map(number, bounds)) + "]"


def table(headers, rows):
    def row(values):
        return "| " + " | ".join(str(v).replace("|", "\\|") for v in values) + " |"
    return "\n".join([row(headers), row(["---"] * len(headers)), *(row(values) for values in rows)])


def confirmation(report, source):
    cited = link(source)
    h1 = report["h1"]["verdict"] == "pass"
    headline = "两个数据集均达到预注册收益标准。" if h1 else "跨两个数据集的优势未达到预注册标准。"
    out = ["## 测试集确认", headline + " " + cited,
           "宏召回先计算每个类别识别正确的比例，再给每个出现的类别相同权重。差值的单位是百分点（pp）。"
           "区间同时反映照片和训练种子的波动。固定模型区间只重抽照片。",
           f"H1 要求两地的平均差均达到 +{number(report['settings']['threshold_pp'])} pp，且调整后的区间下界均大于零。"
           "通过 H1 才检验位置对应和本图标签的贡献（H2）。 " + cited]
    outcomes = {"meets_criterion": "达到标准", "excludes_prespecified_gain": "排除预设收益",
                "undecided": "未决", "not_met": "未达到标准"}
    rows = []
    for family, contrasts in (("H1", report["h1"]["contrasts"]), ("H2", report["h2"]["contrasts"]),
                              ("次要", report.get("secondary", []))):
        for r in contrasts:
            decision = "描述性对比"
            if family == "H1":
                decision = outcomes[r["outcome"]]
            if family == "H2":
                decision = ("下界为正" if r["lower_bound_positive"] else "下界未超过零") if h1 else "未启动检验"
            rows.append([family, r["dataset"], f"{r['method']} − {r['comparator']}", number(r["point_estimate_pp"]),
                         number(100 * r["coverage"]) + "%", interval(r["interval_pp"]),
                         interval(r["fixed_models_interval_pp"]), decision, cited])
    out.append(table(["家族", "数据", "方法对比", "平均差 pp", "覆盖率", "区间 pp", "固定模型区间 pp", "判断", "来源"], rows))
    if report["h2"]["tested"]:
        claims = report["h2"]["claims"]
        if claims["image_specific"]:
            out.append("主方法同时优于固定错配和跨图标签对照，支持与位置对应、本图特有的信号解释。 " + cited)
        elif claims["position_correspondence"]:
            out.append("固定错配对照支持位置对应。跨图标签对照对本图特有信号的证据不足。 " + cited)
        else:
            out.append("固定错配对照对位置机制的证据不足。 " + cited)
        if "deletion_readout" in claims:
            out.append(("删除读出的独立贡献满足预设条件。" if claims["deletion_readout"]
                        else "删除读出的独立贡献尚未满足预设条件。") + " " + cited)
    e = report["efficientnet_b0"]
    out.extend(["### EfficientNet-B0 的方向",
                table(["数据", "主方法减 C*（pp）", "方向", "来源"],
                      ([d, number(v["point_pp"]), "正" if v["positive"] else "零或负", cited]
                       for d, v in e["datasets"].items())),
                ("两地点估计均为正，满足跨架构方向一致的条件。" if e["both_positive"]
                 else "两地点估计未同时为正，跨架构方向一致的条件未满足。") + " " + cited])
    return out


def _teacher_table(report, source, split):
    cited = link(source)
    rows = []
    for dataset, contrasts in report["datasets"].items():
        for key, label in (("difference_in_differences", "DINOv2 的增量减 ViT 的增量"),
                           ("entropy_minus_uniform", "ViT 熵门控减预算匹配均匀项")):
            r = contrasts[key]
            rows.append([dataset, label, number(r["point_pp"]), interval(r["interval_pp"]),
                         interval(r["fixed_models_interval_pp"]),
                         "区间跨零，证据不足" if r["includes_zero"] else "区间在零的一侧", cited])
    return [f"## 教师是否影响区域信号的收益 · {split}",
            "每位教师的增量都是同一学生下主方法减整图基线 G。差中差使用相同照片和配对种子，报告未调整区间。",
            table(["数据", "对比", "平均差 pp", "区间 pp", "固定模型区间 pp", "区间判读", "来源"], rows),
            (f"Aircraft 的{split}点估计为零或负，触及方向预测的推翻条件。" if report["aircraft_direction_refuted"]
             else f"Aircraft 的{split}点估计为正，方向符合预测。") + " 此判断只涉及所测的两套教师。 " + cited]


def _mechanism_tables(report, source, split):
    cited = link(source)
    out = [f"## 遮挡、误判与鸟类部位 · {split}",
           "在原图遮住相邻裁剪各自独有的条带，比较面积归一化后的真类间隔下降量。符合率在每张图内先平均，"
           "再对照片和种子平均。平局记半分。固定错配学生和只学整图的 G 学生接受同样的遮挡。"]
    for dataset, r in report["datasets"].items():
        raw = link(r["raw"])
        rows = []
        for order, desc in (("teacher_order", "真实顺序"), ("teacher_order_on_paired_edges", "真实顺序（可错配边）"),
                            ("mismatched_order", "固定错配顺序（同批边）")):
            group = r["occlusion"][order]
            rows.append([desc, group["n_photos"], group["n_edges"],
                         *(number(group["models"][m]["mean"]) for m in ("main", "fixed_mismatch", "G")),
                         cited + " · " + raw])
        out.extend([f"### {dataset}", table(["教师顺序", "照片", "有效边", "主方法", "固定错配学生", "G", "来源"], rows)])
        flows = r["neighbor_flow"]
        out.append("近邻类对由训练图的折外教师误判锁定。表中负差表示主方法平均每次训练少发生的近邻误判。")
        out.append(table(["主方法减对照", "平均张数差", "区间（张）", "固定模型区间（张）", "来源"],
                         (["C*" if ref == "comparator" else ref, number(v["mean"]), interval(v["interval"]),
                           interval(v["fixed_models_interval"]), cited] for ref, v in flows["main_minus"].items())))
        names = r["locked_pairs"]["class_names"]
        out.append("<details><summary>逐类对的误判流向</summary>\n\n" +
                   table(["类 A", "类 B", "A→B 主方法减 C*", "B→A 主方法减 C*", "A→B 主方法减 G", "B→A 主方法减 G", "来源"],
                         ([names[p["a"]], names[p["b"]], *map(number, p["mean_difference"]["comparator"]),
                           *map(number, p["mean_difference"]["G"]), cited] for p in flows["per_pair"])) +
                   "\n\n</details>")
        if "parts" in r:
            parts = r["parts"]
            out.append("CUB 按裁剪内可见部位计数。任一端点属于子组的边在该组计一次，同一条边可属于多个子组。"
                       "纯背景沿用鸟框覆盖率低于 5% 且没有可见部位的定义。低分界值取训练折外分数的第 20 百分位。"
                       f"本次界值为 {number(parts['training_low_cutoff'])}。持出图使用正式头及折温度均值评分。 "
                       f"坐标方向不匹配而排除 {parts['excluded_orientation']} 张图。 {cited}")
            labels = {"background": "纯背景", "non_background": "非纯背景", "low_score_with_part": "低分但含部位"}
            rows = [[labels.get(k, k.replace("visible_parts_", "可见部位数 ")), v["n_crops"], v["n_photos"],
                     v["n_edges"], *(number(v["models"][m]["mean"]) for m in ("main", "fixed_mismatch", "G")), cited]
                    for k, v in parts["strata"].items()]
            out.append(table(["子组", "裁剪", "照片", "有效边", "主方法符合率", "固定错配学生", "G", "来源"], rows))
    return out


def assemble(inputs, directory):
    matrix = inputs.matrix
    directory = Path(directory)

    def product(name, kind, split):
        path = directory / name
        item = read_json(path)
        if (item["kind"] != kind or item["split"] != split or item["preregistration_digest"] != matrix.digest
                or item["frozen_digest"] != (inputs.frozen_digest if split == "test" else None)):
            raise ValueError(f"{path}: analysis belongs to a different registration, unlock or split")
        return item["result"]

    collected = product("collect.json", "collect", None)
    if collected != matrix.inventory():
        raise ValueError("collect.json differs from the current matrix; rerun collect")
    stop = product("stop-rule.json", "stop-rule", "val")
    if stop != stop_rule(type(inputs)(matrix, "val")):
        raise ValueError("stop-rule.json differs from the current predictions; rerun stop-rule")
    cited = link("stop-rule.json")
    stop_decision = stop["decision"] == "stop"
    title = "验证集" if inputs.split == "val" else "官方测试集"
    out = [f"# 单图识别确认矩阵 · {title}",
           f"预注册作业已完成 {collected['completed']} / {collected['expected']}。 " + link("collect.json"),
           "表格的来源列链接到计算结果。各 JSON 的 sources 字段列出原始预测、清单和相应的检查点文件。",
           "## 验证集停止规则",
           "各列使用相同训练种子的两份预测。差值为主方法减去开发阶段选定的最强对手 C* 的验证宏召回，单位为百分点。",
           table(["数据", *map(str, matrix.seeds), "均值", "来源"],
                 ([d, *map(number, r["per_seed_pp"]), number(r["mean_pp"]), cited] for d, r in stop["datasets"].items())),
           ("至少一个数据集的平均差小于或等于零，停止方法验证并保持测试封存。" if stop_decision
            else "两个验证平均差均为正。正式测试还需要匹配的预注册记录、冻结配置和解锁文件。") + " " + cited]
    if inputs.split == "test":
        out.extend(confirmation(product("confirm.json", "confirm", "test"), "confirm.json"))
        if (directory / "generate-test.json").exists():
            generated = product("generate-test.json", "generate-test", "test")
            out.append(f"本次 `generate-test` 清单列出 {len(generated['predictions'])} 个获准检查点的测试预测文件。 "
                       + link("generate-test.json"))
    else:
        out.append("本报告中的验证成绩只用于停止决策和描述性分析。测试预测由独立子命令 `generate-test` 在解锁后生成。")
    for kind, render in (("h3", _teacher_table), ("mechanism", _mechanism_tables)):
        splits = ("val", "test") if inputs.split == "test" else ("val",)
        available = [s for s in splits if (directory / f"{kind}-{s}.json").is_file()]
        if not available:
            if stop_decision:
                out.append(f"{kind} 的验证集产物尚未生成。")
                continue
            raise ValueError(f"missing {kind} analysis for {' or '.join(splits)}")
        for split in available:
            name = f"{kind}-{split}.json"
            data = product(name, kind, split)
            if kind == "mechanism":
                for row in data["datasets"].values():
                    path = directory / Path(row["raw"]).name
                    if file_sha256(path) != row["raw_digest"]:
                        raise ValueError(f"{path}: raw measurements differ from mechanism analysis")
            out.extend(render(data, name, "验证集" if split == "val" else "测试集"))
    return "\n\n".join(out)
