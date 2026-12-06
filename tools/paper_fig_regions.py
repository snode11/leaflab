"""Draw regional teacher signals from the returned training caches.

From the repository root: PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/paper_fig_regions.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.special import softmax

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.ravd import single_targets
from experiments.ravd.evaluate import atomic_output, write_json
from experiments.ravd.losses import TEMPERATURE


RETURNS = Path("outputs/ravd/returns")
CACHES = RETURNS / "20261203_教师缓存_GPU"
MANIFESTS = RETURNS / "20261202_环境与数据/manifests"
OUTPUT = Path("paper/ijcai2027/figures/generated_regions")
DATASETS = {"cub": "CUB", "aircraft": "Aircraft", "flowers": "Flowers"}
TEACHERS = {"DINOv2": "teacher", "ViT-B/16": "teacher_tv_vit_b16"}
PERCENTILES = (50, 75, 90)
SELECTION_RULE = {
    "population": "All training images, separately for each dataset and teacher.",
    "confuser": "Highest OOF overview logit excluding the true class; ties use the lowest class index.",
    "score": "Range (max minus min) of nine raw formal logit margins m = t[y] - t[c].",
    "sort": "Ascending score, then ascending image_id as an unmodified string.",
    "percentiles": PERCENTILES,
    "rank": "Empirical inverse CDF: one-based rank ceil(N * percentile / 100), without interpolation.",
}
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 8, "axes.labelsize": 8,
    "axes.titlesize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "pdf.fonttype": 42, "pdf.use14corefonts": False, "text.usetex": False,
    "figure.facecolor": "white", "savefig.facecolor": "white", "savefig.bbox": None,
}


def select_examples(ids, margins):
    """Return (percentile, one-based rank, row) for observed images."""
    order = np.lexsort((ids, np.ptp(margins, axis=1)))
    result = []
    for percentile in PERCENTILES:
        rank = (len(order) * percentile + 99) // 100
        result.append((percentile, rank, int(order[rank - 1])))
    return result


def build_pair(manifest, directory, teacher):
    """Build both plot records. All checks and selections precede rendering."""
    inputs = single_targets._edge_inputs(manifest, directory)
    ids, labels, folds = inputs["ids"], inputs["labels"], inputs["folds"]
    raw, confusers = inputs["formal"], inputs["nominated"]
    catalog = json.loads(manifest.read_bytes())
    dataset, names = catalog["dataset"], catalog["class_names"]
    meta = json.loads((directory / "train_views.json").read_bytes())["meta"]
    class_order = json.dumps(names, ensure_ascii=False, separators=(",", ":")).encode()
    if hashlib.sha256(class_order).hexdigest() != meta["class_order_sha256"]:
        raise ValueError("class order differs from the training cache")

    report = json.loads((directory / "teacher_report.json").read_bytes())
    with np.load(directory / "oof_view_logits.npz", allow_pickle=False) as oof:
        global_tau = oof["tau_per_image"]
        if not np.array_equal(global_tau, np.asarray(report["tau"])[folds]):
            raise ValueError("per-image temperatures differ from the reported fold temperatures")
        oof_local = oof["logits"][:, 1:]
        if not np.isfinite(oof_local).all():
            raise ValueError("nonfinite OOF local logits")
        local_tau, comparison = single_targets.local_temperatures(oof_local, labels, folds, global_tau)

    local = raw[:, 1:]
    rows = np.arange(len(ids))
    margins = local[rows, :, labels].astype("f8") - local[rows, :, confusers].astype("f8")
    j, k = inputs["j"], inputs["k"]
    directions = single_targets._edge_labels(local, labels, confusers, j, k)
    sources = {"manifest": str(manifest)}
    for name in ("teacher_report.json", "train_views.json", "formal_view_logits.npz", "oof_view_logits.npz"):
        sources[name] = str(directory / name)
    common = {"dataset": dataset, "teacher": teacher, "n_train": len(ids), "sources": sources}

    def class_record(index):
        return {"index": int(index), "name": names[index]}

    samples = []
    for percentile, rank, i in select_examples(ids, margins):
        y, c = labels[i], confusers[i]
        probs = softmax(local[i] / (TEMPERATURE * local_tau[i]), axis=-1)
        overview = softmax(raw[i, 0] / (TEMPERATURE * global_tau[i]))
        top = np.argsort(-raw[i, 0], kind="stable")[:5]
        samples.append({
            "percentile": percentile, "rank": rank, "image_id": str(ids[i]), "fold": int(folds[i]),
            "true_class": class_record(y), "confuser": class_record(c),
            "tau_local": float(local_tau[i]), "tau_overview": float(global_tau[i]),
            "region_margins": margins[i].tolist(), "margin_range": float(np.ptp(margins[i])),
            "p_true": probs[:, y].tolist(), "p_confuser": probs[:, c].tolist(),
            "edges": [{"j": int(a + 1), "k": int(b + 1), "b_jk": float(value), "valid": bool(valid)}
                      for a, b, value, valid in zip(j, k, directions[i], inputs["valid"][i], strict=True)],
            "overview_top5": [{**class_record(h), "probability": float(overview[h])} for h in top],
        })
    suffix = "" if teacher == "DINOv2" else "_tv_vit_b16"
    largest_margin = max(abs(m) for s in samples for m in s["region_margins"])
    largest_probability = max(s["overview_top5"][0]["probability"] for s in samples)
    selection = {**common, "pdf": f"regions_{dataset}{suffix}.pdf", "temperature_selection": comparison,
                 "class_order_sha256": meta["class_order_sha256"], "samples": samples,
                 "margin_color_limit": max(1, math.ceil(largest_margin)),
                 "overview_axis_max_percent": 10 * math.ceil(10 * largest_probability)}
    hits = (local.argmax(axis=-1) == labels[:, None]).sum(axis=0).reshape(3, 3)
    accuracy = {**common, "correct": hits.tolist(), "accuracy": (hits / len(ids)).tolist()}
    return selection, accuracy


def display_name(record):
    """Keep the manifest spelling in JSON, with compact, human-readable typography in the plot."""
    return re.sub(r"^\d{3}\.", "", record["name"]).replace("_", " ")


def percent(value, *, soft=False):
    """Keep tiny nonzero probabilities legible and distinguish saturation from a perfect count."""
    if 0 < value < 0.001:
        mantissa, exponent = f"{100 * value:.0e}".split("e")
        return f"{mantissa}e{int(exponent)}".replace("-", "−")
    if value >= 0.9995 and (soft or value < 1):
        return ">99.9"
    return f"{100 * value:.1f}"


def ink(rgba):
    """Choose the higher-contrast of black and white using relative sRGB luminance."""
    rgb = np.asarray(rgba[:3])
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return "black" if linear @ [0.2126, 0.7152, 0.0722] > np.sqrt(0.0525) - 0.05 else "white"


def draw_regions(ax, sample, color):
    from matplotlib.patches import Rectangle

    ax.set(xlim=(-0.5, 2.5), ylim=(2.5, -0.5))
    ax.set_axis_off()
    for v, (margin, py, pc) in enumerate(zip(sample["region_margins"], sample["p_true"],
                                              sample["p_confuser"], strict=True)):
        row, col = divmod(v, 3)
        fill = color.to_rgba(margin)
        ax.add_patch(Rectangle((col - 0.39, row - 0.36), 0.78, 0.72, facecolor=fill, edgecolor="none"))
        ax.text(col, row - 0.15, percent(py, soft=True), ha="center", va="center", color=ink(fill), weight="bold")
        ax.text(col, row + 0.15, percent(pc, soft=True), ha="center", va="center", color=ink(fill))

    for edge in sample["edges"]:
        j, k = (np.array(divmod(edge[key] - 1, 3)[::-1]) for key in ("j", "k"))
        mid = (j + k) / 2
        if not edge["valid"]:
            ax.text(*mid, "×", ha="center", va="center")
            continue
        # Arrows occupy the white gutter. b=1 points back to the canonical edge's first endpoint.
        step = (k - j) * np.array([0.09, 0.12])
        if edge["b_jk"] == 1:
            step = -step
        style = "<->" if edge["b_jk"] == 0.5 else "-|>"
        ax.annotate("", xy=mid + step, xytext=mid - step,
                    arrowprops={"arrowstyle": style, "lw": 0.85, "color": "#222222",
                                "mutation_scale": 6, "shrinkA": 0, "shrinkB": 0})


def draw_overview(ax, sample, upper_percent):
    entries = sample["overview_top5"]
    y = np.arange(len(entries))
    probs = [r["probability"] for r in entries]
    ax.barh(y, probs, height=0.49, color="#31688e", zorder=2)
    limit = upper_percent / 100
    ax.set(xlim=(0, limit), ylim=(len(y) - 0.48, -0.52))
    ax.set_yticks(y, [display_name(r) for r in entries])
    ax.set_xticks([0, limit / 2, limit], ["0", f"{upper_percent / 2:g}", str(upper_percent)])
    ax.tick_params(axis="both", length=0, pad=3)
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", color="#c6cbd1", lw=0.5)
    for pos, p in zip(y, probs, strict=True):
        ax.text(1.04, pos, percent(p, soft=True), va="center", transform=ax.get_yaxis_transform())


def vector_colorbar(fig, color, bounds, ticks, labels):
    ax = fig.add_axes(bounds)
    bar = fig.colorbar(color, cax=ax, orientation="horizontal", ticks=ticks)
    bar.solids.set_rasterized(False)
    bar.solids.set_edgecolor("face")
    bar.set_ticklabels(labels)
    bar.outline.set_visible(False)
    ax.tick_params(length=2, pad=2, width=0.5)


def example_figure(panel):
    import matplotlib as mpl
    from matplotlib.figure import Figure

    fig = Figure(figsize=(6.9, 6.1))
    samples = panel["samples"]
    limit = panel["margin_color_limit"]
    color = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(-limit, limit), cmap="PuOr")
    fig.text(0.025, 0.975, f"{DATASETS[panel['dataset']]}   /   {panel['teacher']}", weight="bold")
    fig.text(0.975, 0.975, f"Training soft targets   ·   T = {TEMPERATURE:g}", ha="right")
    fig.text(0.025, 0.932, "Region probabilities (%)", weight="bold")
    fig.text(0.025, 0.904, "Upper  P(true y)     Lower  P(confuser c)")
    fig.text(0.54, 0.932, "Full view 0", weight="bold")
    fig.text(0.54, 0.904, "Five highest class probabilities (%)")

    for i, sample in enumerate(samples):
        top = 0.863 - i * 0.267
        fig.text(0.025, top, f"P{sample['percentile']}   ·   ID {sample['image_id']}", weight="bold")
        fig.text(0.275, top, f"y   {display_name(sample['true_class'])}      c   {display_name(sample['confuser'])}")
        ax = fig.add_axes([0.021, top - 0.219, 0.385, 0.205])
        draw_regions(ax, sample, color)
        bars = fig.add_axes([0.71, top - 0.192, 0.21, 0.172])
        draw_overview(bars, sample, panel["overview_axis_max_percent"])

    fig.text(0.025, 0.054, "Raw logit margin", va="center")
    vector_colorbar(fig, color, [0.182, 0.05, 0.18, 0.012], [-limit, 0, limit],
                    [f"−{limit}", "0", str(limit)])
    fig.text(0.436, 0.066, "Arrows point to the larger margin   ·   ↔ tie", va="center")
    fig.text(0.436, 0.035, "P50 / P75 / P90   Percentile of the margin range", va="center")
    return fig


def accuracy_figure(panels):
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    fig = Figure(figsize=(6.9, 3.65))
    color = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(0, 1), cmap="cividis")
    grid = fig.add_gridspec(2, 3, left=0.145, right=0.985, top=0.86, bottom=0.15, wspace=0.14, hspace=0.12)
    lookup = {(p["dataset"], p["teacher"]): p for p in panels}
    for row, teacher in enumerate(TEACHERS):
        for col, (dataset, name) in enumerate(DATASETS.items()):
            ax = fig.add_subplot(grid[row, col])
            ax.set(xlim=(0, 3), ylim=(3, 0), aspect="equal")
            ax.set_axis_off()
            if col == 0:
                ax.text(-0.12, 0.5, teacher, transform=ax.transAxes, va="center", ha="right", weight="bold")
            if row == 0:
                ax.set_title(name, weight="bold", pad=4)
            panel = lookup.get((dataset, teacher))
            if panel is None:
                ax.text(1.5, 1.5, "No returned cache", ha="center", va="center", color="#555555")
                continue
            for (r, c), value in np.ndenumerate(panel["accuracy"]):
                fill = color.to_rgba(value)
                ax.add_patch(Rectangle((c, r), 1, 1, fc=fill, ec="white", lw=1))
                ax.text(c + 0.5, r + 0.5, percent(value), ha="center", va="center", color=ink(fill))
    fig.text(0.025, 0.95, "Regional top-1 accuracy (%)", weight="bold")
    fig.text(0.975, 0.95, "Formal head   ·   Training images", ha="right")
    vector_colorbar(fig, color, [0.32, 0.078, 0.36, 0.02], [0, 0.5, 1], ["0", "50", "100"])
    return fig


def save_pdf(figure, path, sources):
    metadata = {"Title": path.stem, "Subject": "Source files\n" + "\n".join(dict.fromkeys(sources)),
                "CreationDate": None, "ModDate": None}
    with atomic_output(path) as stream:
        figure.savefig(stream, format="pdf", metadata=metadata)


def write_figures(out, selections, positions):
    import matplotlib as mpl

    with mpl.rc_context(STYLE):
        for panel in selections:
            save_pdf(example_figure(panel), out / panel["pdf"], panel["sources"].values())
        position_pdf = "regions_position_accuracy.pdf"
        save_pdf(accuracy_figure(positions), out / position_pdf,
                 [s for panel in positions for s in panel["sources"].values()])

    write_json(out / "regions_selection.json", {
        "selection_rule": SELECTION_RULE, "T": TEMPERATURE,
        "probabilities": "Full-class softmax of formal logits / (T * tau); local tau from local_temperatures, "
                         "overview tau from the image's OOF fold. Top five use raw logit order, ties by class index.",
        "regions": "Views 1..9, row-major; overview is view 0. Class indices are zero-based.",
        "edges": "Canonical j,k are six right then six down, one-based view IDs. Arrows point to the larger "
                 "raw margin: toward j for b_jk=1, k for 0, both for 0.5; a cross denotes invalid geometry.",
        "fill": "Raw margin, symmetric limits at the next enclosing integer (at least one) across all three examples.",
        "bar_axis": "From zero to the enclosing multiple of ten percent for the largest full-view probability "
                    "among the three examples, shared within each PDF.",
        "panels": selections,
    })
    write_json(out / "regions_position_accuracy.json", {
        "pdf": position_pdf, "metric": "Per-position formal local argmax equals the true zero-based class; "
                                        "ties use the lowest class index. Divide correct counts by n_train.",
        "layout": "View IDs 1..9 in row-major order. Color scale 0..1; annotations in percent.",
        "panels": positions,
        "missing": [{"dataset": d, "teacher": t, "reason": "No returned teacher cache"}
                    for t in TEACHERS for d in DATASETS
                    if not any(p["dataset"] == d and p["teacher"] == t for p in positions)],
    })


def main():
    selections, positions = [], []
    for teacher, subdir in TEACHERS.items():
        for dataset in DATASETS:
            directory = CACHES / subdir / dataset
            if (teacher, dataset) == ("ViT-B/16", "flowers") and not directory.is_dir():
                continue
            manifest = MANIFESTS / ("provisional" if dataset == "aircraft" else "") / f"{dataset}.json"
            print(f"Reading {teacher} / {dataset}", flush=True)
            panel, position = build_pair(manifest, directory, teacher)
            selections.append(panel)
            positions.append(position)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Matplotlib first imports and builds its font cache here, away from the read-only inputs.
    with TemporaryDirectory(dir=OUTPUT) as cache:
        os.environ["MPLCONFIGDIR"] = str(Path(cache).resolve())
        os.environ["XDG_CACHE_HOME"] = os.environ["MPLCONFIGDIR"]
        write_figures(OUTPUT, selections, positions)


if __name__ == "__main__":
    main()
