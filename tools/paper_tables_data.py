"""Source selection, unit conversion and LaTeX formatting for validation products."""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import mean

from experiments.ravd import single_stats

RETURNS = Path("outputs/ravd/returns")
REPLICATION = Path("outputs/ravd/analysis/确认与复现_重算.json")
BENCHMARK = RETURNS / "20261204_效率与部位/benchmark/benchmark.json"
DEV = RETURNS / "20261203_CUB开发/runs"
REP = RETURNS / "20261204_确认与复现/runs"
DEV_SEEDS = (17, 29, 43)
SEEDS = (*DEV_SEEDS, 61, 83)

SETTINGS = {
    "CUB x MNv3-S": ("DINOv2", "CUB", "MNv3-S"),
    "Aircraft x MNv3-S": ("DINOv2", "Aircraft", "MNv3-S"),
    "CUB x ResNet-18": ("DINOv2", "CUB", "ResNet-18"),
    "ViT-B/16 teacher, CUB x MNv3-S": ("ViT-B/16", "CUB", "MNv3-S"),
    "ViT-B/16 teacher, Aircraft x MNv3-S": ("ViT-B/16", "Aircraft", "MNv3-S"),
}
METHODS = {
    "L": "$L$", "A": "$A$", "B_a1": "$B$", "bw_tc_g1": "$B_w$", "dravd_js1_b1": "D-RAVD",
    "B_oof": r"$B_{\mathrm{OOF}}$", "B_oof_w": r"$B_{\mathrm{OOF},w}$", "dkd_beta1": "DKD",
    "ls_kd1": "LS", "sdd_label": "SDD", "ferkd_true_e0.2_c1": "FerKD (c1)",
    "Vfixed": r"$V_{\mathrm{fixed}}$", "wm_tc_g1": "$W_m$", "ws_tc_g1": "$W_s$",
    "wraw_match_g1": r"$W_{\mathrm{raw}}$",
}
CONTRASTS = {"B - A": "$B-A$", "B - Vfixed": r"$B-V_{\mathrm{fixed}}$", "B_w - B": "$B_w-B$"}
# Benchmark identity is the backbone, number of input views and their side length.
SMALL = ("mobilenet_v3_small", 10, 224)
LARGE = ("mobilenet_v3_large", 1, 352)
EFFB0 = ("efficientnet_b0", 1, 256)
MODELS = {SMALL: "MobileNetV3-Small", ("resnet18", 10, 224): "ResNet-18",
          LARGE: "MobileNetV3-Large", EFFB0: "EfficientNet-B0"}
COST_RUNS = {SMALL: "mnv3s", LARGE: "mnv3l", EFFB0: "effb0"}
CAPTION = r"\pending{caption}"
PENDING = r"\pending{}"
TEX_SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
               "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def escape(text):
    return "".join(TEX_SPECIAL.get(c, c) for c in text)


def interval(bounds):
    lo, hi = bounds
    if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
        raise ValueError(f"invalid interval bounds: {bounds!r}")
    # Eliminate floating-point -0.00 noise (e.g. -7e-17) while preserving genuine tiny negatives.
    lo = 0.0 if abs(lo) < 1e-12 else lo
    hi = 0.0 if abs(hi) < 1e-12 else hi
    return f"$[{lo:.2f}, {hi:.2f}]$"


def read_json(path):
    return json.loads(path.read_bytes())


def source_comments(sources):
    return "".join(f"% Source: {path.as_posix()}\n" for path in sources)


def cell(value, fmt=".2f"):
    if value is None:
        return PENDING
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError(f"invalid numeric table cell: {value!r}")
    return f"${value:{fmt}}$"


def int_cell(value):
    if value is None:
        return PENDING
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"invalid integer table cell: {value!r}")
    return "$" + f"{value:,}".replace(",", "{,}") + "$"


def table(label, body, sources):
    return "\n".join([r"\begin{table*}[t]", r"\centering\small", r"\setlength{\tabcolsep}{4pt}",
                      rf"\caption{{{CAPTION}}}", rf"\label{{tab:{label}}}", *body,
                      r"\end{table*}", ""]) + source_comments(sources)


def row(cells):
    return " & ".join(cells) + r" \\"


def replication_table(replication, sources):
    settings = replication.get("settings", {})
    col_headers = [r"\shortstack{" + parts[1] + r"\\" + parts[2] + "}" for parts in SETTINGS.values()]
    lines = [
        r"\begin{tabular}{lrrrrr}",
        r"\toprule",
        row(["", r"\multicolumn{3}{c}{DINOv2 teacher}", r"\multicolumn{2}{c}{ViT-B/16 teacher}"]),
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}",
        row([r"\shortstack[l]{Method\\Five-seed MR (\%)}", *col_headers]),
        r"\midrule",
    ]
    group_breaks = {"dravd_js1_b1", "Vfixed"}
    for key, name in METHODS.items():
        if key in group_breaks:
            lines.append(r"\addlinespace[3pt]")
        means = [settings.get(s, {}).get("methods", {}).get(key, {}).get("mean_pp") for s in SETTINGS]
        lines.append(row([name, *(cell(v) for v in means)]))
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\medskip",
        r"\begin{tabular}{lrrr}",
        r"\toprule",
        row(["Setting", *CONTRASTS.values()]),
        row(["", r"\multicolumn{3}{c}{\footnotesize Paired mean difference [95\% image-bootstrap CI] (pp)}"]),
        r"\midrule",
    ])
    for setting, parts in SETTINGS.items():
        cells = [" / ".join(parts)]
        for key in CONTRASTS:
            contrast = settings.get(setting, {}).get("contrasts", {}).get(key, {})
            value, bounds = contrast.get("mean_pp"), contrast.get("ci95_pp")
            ci = PENDING if bounds is None or None in bounds else interval(bounds)
            cells.append(cell(value, "+.2f") + " " + ci if contrast else PENDING)
        lines.append(row(cells))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    return table("replication", lines, sources)


def benchmark_models(benchmark):
    if (benchmark["schema"] != "ravd_benchmark_v1" or benchmark["data"]["split"] != "val"
            or benchmark["data"]["dataset"] != "cub" or benchmark["settings"]["summary_unit"] != "ms"):
        raise ValueError(f"expected a CUB validation benchmark with timings in ms: {BENCHMARK}")
    indexed = {}
    for model in benchmark["models"]:
        key = (model["backbone"], model["num_views"], model["input_resolution"])
        if key in indexed:
            raise ValueError(f"duplicate benchmark model {key}")
        indexed[key] = model
    return indexed


def efficiency_table(models, sources):
    lines = [r"\begin{tabular}{llrrrrrr}", r"\toprule",
             row(["", "", "", "", r"\multicolumn{2}{c}{GPU median (ms)}",
                  r"\multicolumn{2}{c}{CPU median (ms)}"]),
             r"\cmidrule(lr){5-6}\cmidrule(lr){7-8}",
             row(["Model", r"Views $\times$ side", "Parameters", "MACs/image",
                  "Forward", "End-to-end", "Forward", "End-to-end"]), r"\midrule"]
    for idx, key in enumerate(dict.fromkeys([*MODELS, *models])):
        if idx > 0 and key == LARGE:
            lines.append(r"\addlinespace[3pt]")
        model = models.get(key, {})
        counts = [(model.get(field) or {}).get("total") for field in ("params", "macs_per_image")]
        medians = []
        for device in ("gpu", "cpu"):
            result = model.get(device) or {}
            timings = (result.get("timings_ms") or {}) if result.get("status") == "ok" else {}
            medians.extend((timings.get(stage) or {}).get("median") for stage in ("forward", "end_to_end"))
        lines.append(row([escape(MODELS.get(key, key[0])), rf"${key[1]}\times {key[2]}$",
                          *(int_cell(n) for n in counts), *(cell(v, ".3f") for v in medians)]))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    return table("efficiency", lines, sources)


def prediction_paths(short):
    # These are the five selected runs used by replication_recompute.py. Only
    # the first three ten-view B predictions came in the earlier CUB return.
    paths = {}
    for seed in SEEDS:
        if short == "mnv3s":
            directory = DEV if seed in DEV_SEEDS else REP
            variant = "B_a1"
        else:
            directory = REP
            variant = "sv_lr1e-04" if seed in DEV_SEEDS else "sv_selected"
        paths[seed] = directory / f"cub_{short}_{variant}_s{seed}" / "val_predictions_selected.npz"
    return paths


def cost_points(root, models, omitted):
    runs, sources = {}, []
    for key, short in COST_RUNS.items():
        macs = (models.get(key, {}).get("macs_per_image") or {}).get("total")
        paths = prediction_paths(short)
        missing = [str(p) for p in paths.values() if not (root / p).is_file()]
        if macs is None:
            missing.append(f"{BENCHMARK} [{key}, macs_per_image.total]")
        if missing:
            omitted.append(f"fig_cost_accuracy.pdf ({MODELS[key]}): missing " + ", ".join(missing))
            continue
        if type(macs) is not int or macs <= 0:
            raise ValueError(f"invalid per-image MAC count for {key}: {macs}")
        runs[key] = {s: single_stats.load_predictions(root / p) for s, p in paths.items()}
        sources.extend(paths.values())
    if not runs:
        return {}, []
    aligned = single_stats.align(runs, n_seeds=len(SEEDS))
    points = {}
    for key, metrics in aligned.metrics.items():
        if models[key]["num_classes"] != aligned.num_classes:
            raise ValueError(f"{key}: benchmark class count differs from validation predictions")
        points[key] = (models[key]["macs_per_image"]["total"] / 1e6,
                       float(100 * mean(run.macro_recall for run in metrics.values())))
    return points, sources
