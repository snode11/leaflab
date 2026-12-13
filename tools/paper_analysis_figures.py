"""Render the anonymous paper's vector figures from the same contrasts as the text."""
from __future__ import annotations

import json
import re

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

if __package__:
    from . import paper_analysis_tables as tables
else:
    import paper_analysis_tables as tables

RETURNS = tables.REPO / tables.RETURNS
OUT_DIR = tables.REPO / "paper/ijcai2027/figures/generated_test"
FIGURE_NAMES = ("fig_framework.pdf", "fig_pairing_net.pdf", "fig_mechanism_continuum.pdf",
                "fig_bn_dynamics.pdf", "fig_swap.pdf")
INK, BLUE, RUST, TEAL, MUTED = "#142E42", "#155B99", "#AA4527", "#036B62", "#405A6D"
mpl.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.3, "pdf.fonttype": 42,
                     "text.color": INK, "mathtext.fontset": "dejavusans"})


def canvas(height):
    fig = plt.figure(figsize=(7, height / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 504), ylim=(height, 0))
    ax.set_axis_off()
    return ax


def label(ax, x, y, text, color=INK, bold=False, align="left"):
    ax.text(x, y, text, color=color, weight="bold" if bold else "normal", ha=align, va="center")


def band(ax, y, height, color="#EDF3F7"):
    ax.add_patch(Rectangle((0, y), 504, height, facecolor=color, edgecolor="none", zorder=-5))


def save(ax, name):
    ax.figure.savefig(OUT_DIR / name, metadata={"CreationDate": None, "Creator": "Matplotlib"})
    plt.close(ax.figure)


def framework():
    ax = canvas(154)
    band(ax, 0, 19)
    label(ax, 5, 9, "Which teacher target reaches student region j?", bold=True)
    label(ax, 499, 9, "Same student, grid and regional weight", MUTED, align="right")
    for i, (arm, grid, note, color) in enumerate([
        ("RegKL", "abcdefghi", "Same image and site", BLUE),
        ("VFixed", "bcdefghia", "Sites reassigned", RUST),
        ("Donor", "ABCDEFGHI", "Same class, new image", TEAL),
        ("ClassMean", "mmmmmmmmm", "One class average", INK),
    ]):
        x = 63 + i * 126
        label(ax, x, 30, arm, color, True, "center")
        for j, target in enumerate(grid):
            cx, cy = x + (j % 3 - 1) * 21, 47 + (j // 3) * 16
            focus = j == 4
            ax.add_patch(Rectangle((cx-10, cy-7.5), 20, 15, color=color,
                                   alpha=1 if focus else .10, lw=0))
            label(ax, cx, cy, target, "white" if focus else color, focus, "center")
        label(ax, x, 97, note, align="center")
    band(ax, 109, 45, "#F0F6F4")
    label(ax, 5, 120, "Inside ClassMean", TEAL, True)
    label(ax, 111, 120, "Hold the probability of the true class fixed at every site.")
    label(ax, 5, 134, "ClassMeanPerm", TEAL, True)
    label(ax, 111, 134, "Reassign the remaining values to different wrong classes.")
    label(ax, 5, 148, "ClassMeanFlat", TEAL, True)
    label(ax, 111, 148, "Divide the remaining probability equally among wrong classes.")
    save(ax, FIGURE_NAMES[0])


def axis(ax, x, y, end, ticks, scale):
    for v in ticks:
        u = x + scale * v
        ax.plot([u, u], [y, end], color="#8197A5" if v == 0 else "#DCE5EB", lw=.8, zorder=-1)
        label(ax, u, end + 10, str(v).replace("-", "−"), MUTED, align="center")


def interval(ax, x, y, scale, data, color, num, marker="o"):
    m, lo, hi, supported, *_ = data
    ax.plot([x + scale * lo, x + scale * hi], [y, y], color=color, lw=1.6)
    ax.plot(x + scale*m, y, marker, markersize=5.6, markeredgewidth=1.3,
            mec=color, mfc=color if supported else "white")
    label(ax, num, y, f"{m:+.2f}".replace("-", "−"), color, align="right")


def pairing(effects):
    ax = canvas(132)
    band(ax, 0, 20)
    label(ax, 4, 10, "Student / dataset", bold=True)
    label(ax, 300, 10, "Mismatch effect   VFixed − G   (pp)", BLUE, True, "center")
    axis(ax, 316, 22, 114, range(-3, 3), 55)
    for i, (key, name) in enumerate([("Cub", "MNv3-L / CUB"), ("Air", "MNv3-L / Aircraft"),
                                     ("Cars", "MNv3-L / Cars"), ("SwinCub", "Swin-T / CUB"),
                                     ("SwinAir", "Swin-T / Aircraft")]):
        y = 31 + i * 18 + (3 if i >= 3 else 0)
        label(ax, 4, y, name)
        data = effects[key + "Mismatch"]
        color = (RUST if data[0] < 0 else TEAL) if data[3] else MUTED
        interval(ax, 316, y, 55, data, color, 493, "s" if data[4] is None else "o")
    ax.axhline(76, color="#C4D4DF", lw=.7)
    save(ax, FIGURE_NAMES[1])


def mechanism(effects):
    ax = canvas(86)
    band(ax, 0, 20)
    label(ax, 4, 10, "Aircraft − CUB", bold=True)
    for x, title, color, names in [
        (155, "RegKL − Donor", BLUE, ("LocalInteraction", "SwinLocalInteraction")),
        (357, "Donor − G", TEAL, ("BorrowInteraction", "SwinInteraction")),
    ]:
        label(ax, x + 35, 10, title, color, True, "center")
        axis(ax, x, 23, 67, (-3, -1, 0, 1, 3, 5), 16)
        for i, name in enumerate(names):
            data = effects[name]
            interval(ax, x, 34 + 22*i, 16, data, color, x+130, "s" if data[4] is None else "o")
    label(ax, 4, 34, "MNv3-L")
    label(ax, 4, 56, "Swin-T")
    save(ax, FIGURE_NAMES[2])


def bn(effects):
    ax = canvas(79)
    band(ax, 0, 18)
    label(ax, 4, 9, "Crop replay with shared BN updates: recalibrated minus raw test MR (pp)", bold=True)
    axis(ax, 162, 20, 60, range(-1, 7), 47)
    for i, (ds, name) in enumerate([("Cub", "CUB"), ("Air", "Aircraft")]):
        label(ax, 4, 30+i*20, name)
        interval(ax, 162, 30+i*20, 47, effects[ds+"Recal"], BLUE, 498)
    save(ax, FIGURE_NAMES[3])


def _regional_coefficients(s2: dict, cars: dict) -> dict[tuple[str, str], float]:
    """Read the regional multipliers for the runs used by the reported contrasts."""
    supplement = RETURNS / "20261210_补充实验汇总/runs"
    folders = {
        "W2": supplement / "w2_tau_swap",
        "Tail A": supplement / "tail_a_cub_oof",
    }
    methods = {"RegKL": "region_uniform", "VFixed": "region_uniform_vfixed", "Donor": "region_uniform_donor"}
    values: dict[tuple[str, str], set[float]] = {}
    for job in s2["stage1_reference_jobs"] + s2["jobs"]:
        group, dataset, arm = job["group"], job["dataset"], job["arm"]
        if group not in ("Stage1", "W2", "Tail A") or arm not in methods:
            continue
        if group == "Stage1":
            bundle = "20261208_E4_BN修正重跑" if arm == "RegKL" else "20261209_E4机制对照结果"
            root = RETURNS / bundle / "runs"
        else:
            root = folders[group]
        path = root / job["run_name"] / "config.json"
        cfg = json.loads(path.read_text(encoding="utf-8"))
        if any(cfg[k] != job[k] for k in ("run_name", "seed", "dataset")) or cfg["method"] != methods[arm]:
            raise ValueError(f"Run configuration does not match the reported job: {path}")
        weight = float(cfg["coef_a"])
        if not np.isfinite(weight) or weight <= 0:
            raise ValueError(f"Invalid regional coefficient in {path}")
        values.setdefault(("native" if group == "Stage1" else group, dataset), set()).add(weight)
    coefficients = {}
    for key, distinct in values.items():
        if len(distinct) != 1:
            raise ValueError(f"Regional coefficients disagree across arms or seeds for {key}: {distinct}")
        coefficients[key] = distinct.pop()
    # The Cars development export checks its recorded coefficient against the VFixed run configuration.
    coefficients["native", "cars"] = float(cars["coef_a"])
    if not np.isfinite(coefficients["native", "cars"]) or coefficients["native", "cars"] <= 0:
        raise ValueError("Invalid Cars regional coefficient")
    return coefficients


def swap(s2):
    decomp = tables.read_json(tables.REPO / tables.DECOMP_CUB_AIR)
    coeff = _regional_coefficients(s2, tables.read_json(tables.REPO / tables.DECOMP_CARS)["cars"])
    ax = canvas(63)
    band(ax, 0, 20)
    for x, title in [(5, "MNv3-L"), (105, "Local temperature τ"), (310, "Regional weight λ")]:
        label(ax, x, 10, title, bold=True)
    for i, ds in enumerate(("cub", "aircraft")):
        tau, = {float(re.search(r"_t(\d+p\d+)_", j["run_name"])[1].replace("p", "."))
                for j in s2["jobs"] if j["group"] == "W2" and j["dataset"] == ds}
        y = 31+20*i
        label(ax, 5, y, "CUB" if not i else "Aircraft")
        label(ax, 105, y, f"{decomp[ds]['tau']['mean']:.3f}   →   {tau:.3f}", BLUE)
        label(ax, 310, y, f"{coeff['native', ds]:.4f}   →   {coeff['W2', ds]:.4f}", RUST)
    save(ax, FIGURE_NAMES[4])


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    s2 = tables.read_json(tables.REPO / tables.STAGE2_REPORT)
    data = tables.paper_effects(tables.read_json(tables.REPO / tables.STAGE1_REPORT), s2)
    framework()
    pairing(data)
    mechanism(data)
    bn(data)
    swap(s2)


if __name__ == "__main__":
    main()
