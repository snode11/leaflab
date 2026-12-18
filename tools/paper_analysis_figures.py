"""Render the anonymous paper's vector figures from the same contrasts as the text."""
from __future__ import annotations

import math
import re

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

if __package__:
    from . import paper_analysis_tables as tables
else:
    import paper_analysis_tables as tables

INPUTS = tables.REPO / tables.EVIDENCE_INPUTS
OUT_DIR = tables.REPO / "paper/ijcai2027/figures/generated_test"
INK, BLUE, RUST, MUTED = "#1A1A1A", "#1D5FA7", "#C0392B", "#5C646E"
mpl.rcParams.update({"font.family": "serif", "font.size": 8.5, "pdf.fonttype": 42,
                     "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
                     "text.color": INK, "mathtext.fontset": "stix"})


def canvas(height):
    fig = plt.figure(figsize=(7, height / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 504), ylim=(height, 0))
    ax.set_axis_off()
    return ax


def label(ax, x, y, text, color=INK, bold=False, align="left"):
    ax.text(x, y, text, color=color, weight="bold" if bold else "normal", ha=align, va="center")


def band(ax, y, height, color="#F2F7FB"):
    ax.add_patch(Rectangle((0, y), 504, height, facecolor=color, edgecolor="none", zorder=-5))


def save(ax, name):
    ax.figure.savefig(OUT_DIR / name, metadata={"CreationDate": None, "Creator": "Matplotlib"})
    plt.close(ax.figure)


def framework():
    if __package__:
        from . import render_fig1_framework
    else:
        import render_fig1_framework
    render_fig1_framework.main()


def axis(ax, x, y, end, ticks, scale):
    for v in ticks:
        u = x + scale * v
        ax.plot([u, u], [y, end], color="#5C646E" if v == 0 else "#EAECEF", lw=.8, zorder=-1)
        label(ax, u, end + 10, str(v).replace("-", "−"), MUTED, align="center")


def interval(ax, x, y, scale, data, color, num, marker="o"):
    m, lo, hi, supported, *_ = data
    ax.plot([x + scale * lo, x + scale * hi], [y, y], color=color, lw=1.6)
    ax.plot(x + scale*m, y, marker, markersize=5.6, markeredgewidth=1.3,
            mec=color, mfc=color if supported else "white")
    label(ax, num, y, f"{m:+.2f}".replace("-", "−"), color, align="right")


def bn(effects):
    ax = canvas(79)
    band(ax, 0, 18)
    label(ax, 4, 9, "Crop replay with shared BN updates: recalibrated minus raw test MR (pp)", bold=True)
    axis(ax, 162, 20, 60, range(-1, 7), 47)
    for i, (ds, name) in enumerate([("Cub", "CUB"), ("Air", "Aircraft")]):
        label(ax, 4, 30+i*20, name)
        interval(ax, 162, 30+i*20, 47, effects[ds+"Recal"], BLUE, 498)
    save(ax, "fig_bn_dynamics.pdf")


def swap(s2):
    decomp = tables.read_json(INPUTS / "decomp_cub_air.json")
    weights = tables.read_json(INPUTS / "training_settings.json")["modern_coef_a"]["mobilenet_v3_large"]
    ax = canvas(63)
    band(ax, 0, 20)
    for x, title in [(5, "MNv3-L"), (105, "Local temperature τ"), (310, "Regional weight λ")]:
        label(ax, x, 10, title, bold=True)
    for i, ds in enumerate(("cub", "aircraft")):
        tau, = {float(re.search(r"_t(\d+p\d+)_", j["run_name"])[1].replace("p", "."))
                for j in s2["jobs"] if j["group"] == "W2" and j["dataset"] == ds}
        cfg = tables.read_json(INPUTS / f"swap_{ds}.json")
        native, swapped = weights[ds]["regional"], weights[ds]["swap"]
        if (not all(math.isfinite(x) and x > 0 for x in (native, swapped))
                or native != decomp[ds]["coef_a"] or swapped != cfg["coef_a"]):
            raise ValueError(f"Inconsistent regional coefficients for {ds}")
        y = 31+20*i
        label(ax, 5, y, "CUB" if not i else "Aircraft")
        label(ax, 105, y, f"{decomp[ds]['tau']['mean']:.3f}   →   {tau:.2f}", BLUE)
        label(ax, 310, y, f"{native:.3f}   →   {swapped:.3f}", RUST)
    save(ax, "fig_swap.pdf")


def quant_figures():
    if __package__:
        from . import render_quant_figures
    else:
        import render_quant_figures
    render_quant_figures.main()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    s2 = tables.read_json(INPUTS / "stage2_report.json")
    data = tables.paper_effects(tables.read_json(INPUTS / "stage1_report.json"), s2)
    framework()
    quant_figures()
    bn(data)
    swap(s2)


if __name__ == "__main__":
    main()
