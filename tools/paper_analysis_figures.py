"""Generate publication-grade IJCAI-27 vector PDF figures from frozen Stage-1 and Stage-2 JSONs.

Writes three cohesive Times/STIX vector PDF figures into ``paper/ijcai2027/figures/generated_test/``:
  - fig_framework.pdf            (controlled framework, counterfactual controls, losses, 4-way BN modes)
  - fig_bn_dynamics.pdf          (Pillar 1: single-source Delta 95% CIs, pure Dev trajectories, Swin-T)
  - fig_mechanism_continuum.pdf  (Pillar 2: dataset comparisons, tau-swap & OOF, MNv3-L vs Swin-T)

Test contrasts use the frozen reports. Validation trajectories and regional weights use the
corresponding development summaries and run configurations.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Polygon
from matplotlib.lines import Line2D
from PIL import Image

if __package__:
    from .paper_analysis_tables import paired_t_interval
else:
    from paper_analysis_tables import paired_t_interval

REPO = Path(__file__).resolve().parents[1]
RETURNS = REPO / "outputs/ravd/returns"
STAGE1_REPORT = RETURNS / "20261209_analysis_v1_测试集正式结果/report/analysis_test_report.json"
STAGE2_REPORT = RETURNS / "20261211_Stage2_测试集正式结果/results.json"
EFFB0_DEV_CONTRASTS = RETURNS / "20261209_EffB0_E4/contrasts.json"
DECOMP_CA = RETURNS / "20261209_E4区域目标表/decomposition.json"
DECOMP_CARS = RETURNS / "W8_Cars_开发集/decomposition.json"
CARS_VAL_SUMMARY = RETURNS / "W8_Cars_开发集/validation_summary.json"
BIRD_IMG_PATH = REPO / "paper/ijcai2027/figures/assets/bird_example.jpg"
OUT_DIR = REPO / "paper/ijcai2027/figures/generated_test"

FIGURE_NAMES = (
    "fig_framework.pdf",
    "fig_bn_dynamics.pdf",
    "fig_mechanism_continuum.pdf",
)

# Unified Okabe-Ito / IJCAI restrained academic palette
C_BLUE = "#2F6690"      # CUB / Primary RegKL
C_BLUE_BG = "#F2F7FB"
C_CORAL = "#C85A48"     # Aircraft / Donor
C_CRIMSON = "#B03A2E"   # Callout emphasis
C_TEAL = "#2A8C82"      # Replay_bn / Cars / Spatial alignment
C_TEAL_BG = "#F0F8F6"
C_OCHRE = "#B88428"     # VFixed / Counterfactuals
C_OCHRE_BG = "#FBF7EE"
C_SLATE = "#64748B"     # Neutral baseline / exploratory / descriptive
C_DARK = "#1E293B"      # High-contrast ink
C_MUTED = "#475569"     # Secondary text
C_SPINE = "#64748B"
C_GRID = "#E2E8F0"

MINUS = "\u2212"        # True typographic minus sign


def _fmt_signed(val: float, dec: int = 2) -> str:
    if abs(val) < 1e-12:
        val = 0.0
    sign = "+" if val >= 0 else MINUS
    return f"{sign}{abs(val):.{dec}f}"


def _apply_serif_style() -> None:
    """Unified Times/STIX serif styling across all figures to match IJCAI-27 body typography."""
    mpl.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "STIX Two Text", "STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8.0,
        "axes.titlesize": 8.6,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.0,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7.5,
        "axes.edgecolor": C_SPINE,
        "axes.linewidth": 0.72,
        "xtick.major.width": 0.65,
        "ytick.major.width": 0.65,
        "xtick.major.size": 2.6,
        "ytick.major.size": 2.6,
        "xtick.color": C_DARK,
        "ytick.color": C_DARK,
        "text.color": C_DARK,
        "axes.labelcolor": C_DARK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "axes.unicode_minus": True,
    })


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


def _load_data() -> dict:
    s1 = json.loads(STAGE1_REPORT.read_text(encoding="utf-8"))
    s2 = json.loads(STAGE2_REPORT.read_text(encoding="utf-8"))
    ef_dev = json.loads(EFFB0_DEV_CONTRASTS.read_text(encoding="utf-8"))
    decomp_ca = json.loads(DECOMP_CA.read_text(encoding="utf-8"))
    decomp_cars = json.loads(DECOMP_CARS.read_text(encoding="utf-8"))
    cars_val = json.loads(CARS_VAL_SUMMARY.read_text(encoding="utf-8"))

    s1_jobs: dict[tuple[str, str, str, str], dict[int, float]] = {}
    for j in s1["jobs"]:
        key = (j["group"], j["dataset"], j["arm"], j["selection_source"])
        s1_jobs.setdefault(key, {})[int(j["seed"])] = float(j["macro_recall_pct"])

    return {
        "s1c": {c["name"]: c for c in s1["contrasts"]},
        "s1_jobs": s1_jobs,
        "s2c": {(c["group"], c["dataset"], c["left"], c["right"], c["kind"]): c for c in s2["contrasts"]},
        "ef_dev": ef_dev,
        "decomp": {
            "cub": decomp_ca["cub"],
            "cars": decomp_cars["cars"],
            "aircraft": decomp_ca["aircraft"],
        },
        "cars_val": cars_val,
        "coefficients": _regional_coefficients(s2, decomp_cars["cars"]),
    }


def _save_pdf(fig: plt.Figure, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, format="pdf", bbox_inches="tight", pad_inches=0.03,
                metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


# =============================================================================
# FIGURE 1: Unified Serif Framework Diagram w/ Bird Sample & Explicit Losses
# =============================================================================
def build_fig_framework(out_path: Path) -> None:
    _apply_serif_style()
    fig, ax = plt.subplots(figsize=(7.80, 3.09))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 42.5)
    ax.axis("off")

    def rbox(x, y, w, h, fc="white", ec="#CBD5E1", lw=0.8, rad=0.9, ls="-", z=2, alpha=1.0):
        ax.add_patch(FancyBboxPatch(
            (x, y), w, h,
            boxstyle=f"round,pad=0.22,rounding_size={rad}",
            facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=z, alpha=alpha,
        ))

    def arrow(x1, y1, x2, y2, col="#475569", lw=0.95, rad=0.0, z=5):
        ax.add_patch(FancyArrowPatch(
            (x1, y1), (x2, y2),
            arrowstyle="-|>,head_length=3.6,head_width=2.0",
            color=col, linewidth=lw, connectionstyle=f"arc3,rad={rad}", zorder=z,
        ))

    def mini_grid(gx, gy, size, colors, z=4, border="#475569"):
        cell = size / 3.0
        for r in range(3):
            for c in range(3):
                idx = r * 3 + c
                ax.add_patch(Rectangle(
                    (gx + c * cell, gy + (2 - r) * cell), cell, cell,
                    facecolor=colors[idx], edgecolor="white", linewidth=0.45, zorder=z,
                ))
        ax.add_patch(Rectangle((gx, gy), size, size, facecolor="none", edgecolor=border, linewidth=0.65, zorder=z + 1))

    # Three soft pastel zones
    zones = [
        (0.3, 0.8, 28.0, 37.2, C_BLUE_BG, "#C4D7E9", "(a) Frozen Calibrated Teacher", C_BLUE),
        (29.7, 0.8, 25.0, 37.2, C_OCHRE_BG, "#E6D7B8", "(b) Counterfactual Controls", "#8C5E12"),
        (56.1, 0.8, 43.6, 37.2, C_TEAL_BG, "#BFE0D8", "(c) Student Pathways & Losses", "#22665C"),
    ]
    for x0, y0, w0, h0, fc, ec, title, tc in zones:
        rbox(x0, y0, w0, h0, fc=fc, ec=ec, lw=0.85, rad=1.1, z=0)
        rbox(x0 + 0.55, y0 + h0 - 0.1, w0 - 1.1, 3.15, fc="white", ec=ec, lw=0.75, rad=0.75, z=2)
        ax.text(x0 + w0 / 2, y0 + h0 + 1.48, title, ha="center", va="center",
                fontsize=7.3, fontweight="bold", color=tc, zorder=3)

    # Stage (a): Bird sample + 3x3 grid -> Frozen Teacher -> OOF tau
    ix, iy, isz = 1.2, 16.4, 8.2
    ax.add_patch(Rectangle((ix + 0.32, iy - 0.32), isz, isz, facecolor="#CBD5E1", edgecolor="none", alpha=0.55, zorder=1))
    bird = np.asarray(Image.open(BIRD_IMG_PATH).convert("RGB"))
    ax.imshow(bird, extent=[ix, ix + isz, iy, iy + isz], aspect="auto", zorder=2)
    ax.add_patch(Rectangle((ix, iy), isz, isz, facecolor="none", edgecolor=C_BLUE, lw=0.95, zorder=3.5))
    for k in (1, 2):
        ax.plot([ix + k * isz / 3, ix + k * isz / 3], [iy, iy + isz], color="white", lw=0.75, alpha=0.92, zorder=3.6)
        ax.plot([ix, ix + isz], [iy + k * isz / 3, iy + k * isz / 3], color="white", lw=0.75, alpha=0.92, zorder=3.6)
    ax.add_patch(Rectangle((ix + isz * 0.25, iy + isz * 0.25), isz * 0.5, isz * 0.5,
                           facecolor="none", edgecolor="#FDE047", lw=1.25, ls="-", zorder=4.2))
    ax.add_patch(Rectangle((ix + isz * 0.25, iy + isz * 0.25), isz * 0.5, isz * 0.5,
                           facecolor=C_CORAL, alpha=0.14, edgecolor="none", zorder=4.0))
    ax.text(ix + isz / 2, iy + isz + 1.25, "10 Views", ha="center", va="bottom",
            fontsize=7.2, fontweight="bold", color=C_BLUE, zorder=4)
    ax.text(ix + isz / 2, iy - 1.35, "Image $x$\n$3\\!\\times\\!3$ crops $R_j$",
            ha="center", va="top", fontsize=7.1, color=C_DARK, linespacing=1.18, zorder=4)

    tx1, tx2, ty_bot, ty_top = 11.2, 20.6, 14.2, 26.8
    ax.add_patch(Polygon([
        (tx1, ty_bot), (tx2, ty_bot + 1.5), (tx2, ty_top - 1.5), (tx1, ty_top)
    ], closed=True, facecolor="white", edgecolor=C_BLUE, linewidth=1.0, zorder=3))
    rbox(tx1 + 1.7, ty_top - 0.85, 6.0, 2.5, fc="#EBF3FA", ec=C_BLUE, lw=0.7, rad=0.55, z=4)
    ax.text(tx1 + 4.7, ty_top + 0.4, "Frozen", ha="center", va="center",
            fontsize=7.1, fontweight="bold", color=C_BLUE, zorder=5)
    ax.text((tx1 + tx2) / 2, (ty_bot + ty_top) / 2 - 0.25, "DINOv2-B\nor ViT-B\n+ Linear",
            ha="center", va="center", fontsize=7.1, fontweight="bold", color=C_DARK, linespacing=1.22, zorder=4)
    arrow(ix + isz + 0.30, iy + isz / 2, tx1 - 0.25, iy + isz / 2, col=C_BLUE, lw=0.95)

    bx, by, bw, bh = 22.1, 13.6, 5.4, 13.8
    rbox(bx, by, bw, bh, fc="white", ec="#B8CDE0", lw=0.8, rad=0.65, z=3)
    ax.text(bx + bw / 2, by + bh - 1.55, r"OOF $\tau$", ha="center", va="center",
            fontsize=7.1, fontweight="bold", color=C_BLUE, zorder=4)
    for k, hbar in enumerate([0.8, 3.4, 0.55, 0.35, 0.25]):
        ax.add_patch(Rectangle((bx + 0.52 + k * 0.90, by + 6.9), 0.64, hbar,
                               facecolor=C_BLUE if k == 1 else "#CBD5E1", edgecolor="none", zorder=4))
    ax.text(bx + bw / 2, by + 5.75, r"low $\tau$", ha="center", va="center", fontsize=7.1, color=C_MUTED, zorder=4)
    for k, hbar in enumerate([1.2, 1.9, 1.35, 1.0, 0.85]):
        ax.add_patch(Rectangle((bx + 0.52 + k * 0.90, by + 2.0), 0.64, hbar,
                               facecolor=C_CORAL if k == 1 else "#E2C9C3", edgecolor="none", zorder=4))
    ax.text(bx + bw / 2, by + 0.95, r"high $\tau$", ha="center", va="center", fontsize=7.1, color=C_MUTED, zorder=4)

    arrow(tx2 + 0.2, 20.5, bx - 0.25, 20.5, col=C_BLUE, lw=0.95)
    ax.text(14.3, 5.4, r"$q_j = \mathrm{softmax}(t_j / T\tau)$",
            ha="center", va="center", fontsize=7.1, color=C_DARK, zorder=4)
    ax.text(14.3, 2.5, r"5-fold OOF temp. $\tau$",
            ha="center", va="center", fontsize=7.1, color=C_MUTED, zorder=4)

    # Stage (b): 4 Counterfactual Target Cards
    base_colors = [
        "#2F6690", "#4E79A7", "#7EA4C8",
        "#4EA397", "#2A7B72", "#88C5BC",
        "#A8C6DF", "#6897BA", "#C4D8E9",
    ]
    perm_colors = [base_colors[i] for i in [4, 7, 0, 8, 2, 6, 3, 1, 5]]
    donor_colors = [
        "#C85A48", "#E08B79", "#F0B6A8",
        "#D46A56", "#B24635", "#E89F8F",
        "#F2C6BC", "#DC7C69", "#F6D9D2",
    ]
    mean_colors = ["#8ABFB7"] * 9

    cards = [
        (29.3, r"True Grid ($q_j$)",            "Aligned (or OOF)",          base_colors,  C_TEAL,  "#206258"),
        (21.2, r"VFixed ($q_{\pi(j)}$)",        "Deranged grid",             perm_colors,  C_OCHRE, "#7F5410"),
        (13.1, r"Donor ($q_j^{\mathrm{don}}$)", "Same-class img",            donor_colors, C_CORAL, "#963325"),
        (5.0,  r"ClassMean / $\tau$-Swap",      r"$\bar{q}_{y,-k}$ & $\tau$", mean_colors,  C_BLUE,  "#284E78"),
    ]
    cx, cw, ch = 30.8, 21.8, 6.3
    bus_l, bus_r = 29.0, 53.9
    ax.plot([bx + bw + 0.25, bus_l], [20.5, 20.5], color=C_SPINE, lw=0.95, zorder=3)
    ax.plot([bus_l, bus_l], [8.15, 32.45], color=C_SPINE, lw=0.95, zorder=3)
    ax.plot([bus_r, bus_r], [8.15, 32.45], color=C_SPINE, lw=0.95, zorder=3)

    for cy, title, sub, gcols, ec, tc in cards:
        rbox(cx, cy, cw, ch, fc="white", ec=ec, lw=0.85, rad=0.7, z=3)
        mini_grid(cx + 0.7, cy + 1.05, 4.1, gcols, z=4, border=ec)
        ax.text(cx + 5.4, cy + 4.25, title, ha="left", va="center",
                fontsize=7.1, fontweight="bold", color=tc, zorder=4)
        ax.text(cx + 5.4, cy + 1.80, sub, ha="left", va="center",
                fontsize=7.1, color=C_MUTED, zorder=4)
        ymid = cy + ch / 2
        arrow(bus_l, ymid, cx - 0.25, ymid, col=ec, lw=0.85, z=4)
        ax.plot([cx + cw + 0.25, bus_r], [ymid, ymid], color=C_SPINE, lw=0.85, zorder=3)

    ax.text(42.2, 2.3, r"Calibrated $\lambda = r\mu$",
            ha="center", va="center", fontsize=7.1, style="italic", color=C_DARK, zorder=4)

    arrow(bus_r, 28.6, 57.1, 28.6, col=C_BLUE, lw=1.05, z=5)
    ax.plot([bus_r, 55.15, 55.15], [32.45, 32.45, 11.4], color=C_TEAL, lw=1.0, zorder=4)
    arrow(55.15, 11.4, 57.1, 11.4, col=C_TEAL, lw=1.05, z=5)

    # Stage (c): Student Pathways with Explicit Loss Terms & Neutral BN Modes
    px, pw = 57.4, 27.9
    rbox(px, 22.0, pw, 13.7, fc="white", ec=C_BLUE, lw=0.95, rad=0.8, z=3)
    ax.text(px + pw / 2, 34.3, "Single-Pass Pooling (RegKL)", ha="center", va="center",
            fontsize=7.1, fontweight="bold", color=C_BLUE, zorder=4)

    fx, fy = px + 1.3, 28.1
    for k in range(3):
        ax.add_patch(Rectangle((fx + k * 0.45, fy + k * 0.36), 3.4, 3.4,
                               facecolor=["#C8DDF0", "#95BCE0", "#5C8EC2"][k],
                               edgecolor="white", lw=0.55, zorder=4 + k * 0.1))
    ax.text(fx + 2.1, fy - 0.55, "Map $F$", ha="center", va="top", fontsize=7.1, color=C_MUTED, zorder=5)
    arrow(fx + 4.8, fy + 2.0, fx + 7.1, fy + 2.0, col=C_BLUE, lw=0.85)
    mini_grid(fx + 7.5, fy + 0.25, 3.6, base_colors, z=4, border=C_BLUE)
    ax.text(fx + 9.3, fy - 0.55, "Pool $f_j$", ha="center", va="top", fontsize=7.1, color=C_MUTED, zorder=5)
    arrow(fx + 11.6, fy + 2.0, fx + 13.9, fy + 2.0, col=C_BLUE, lw=0.85)
    rbox(fx + 14.3, fy + 0.15, 10.6, 3.8, fc=C_BLUE_BG, ec=C_BLUE, lw=0.75, rad=0.55, z=4)
    ax.text(fx + 19.6, fy + 2.05, "Shared head\n$h(f_j),\\; h(g)$", ha="center", va="center",
            fontsize=7.1, color=C_DARK, linespacing=1.15, zorder=5)

    rbox(px + 1.0, 22.55, pw - 2.0, 2.35, fc="#EDF4FA", ec="#C4D7E9", lw=0.6, rad=0.45, z=4)
    ax.text(px + pw / 2, 23.72, r"$\mathcal{L}_G + \lambda\,\mathcal{L}_{\mathrm{KL}}\!\left(q_j \parallel h(f_j)\right)$",
            ha="center", va="center", fontsize=7.1, color=C_DARK, zorder=5)

    rbox(px, 2.1, pw, 18.6, fc="white", ec=C_TEAL, lw=0.95, rad=0.8, z=3)
    ax.text(px + pw / 2, 19.35, "Crop Replay (4 BN Modes)", ha="center", va="center",
            fontsize=7.1, fontweight="bold", color="#22665C", zorder=4)

    cw_bn = 12.75
    bn_cards = [
        (px + 0.9,   12.05, "train-BN",               "update BN stats",  "#F8FAFC", "#94A3B8", C_DARK),
        (px + 14.25, 12.05, "eval-BN",                "fixed BN stats", "#F8FAFC", "#94A3B8", C_DARK),
        (px + 0.9,   5.95,  "PreciseBN",              "post-hoc recalib.", "#F8FAFC", "#94A3B8", C_DARK),
        (px + 14.25, 5.95,  "ReplayBN", "batch stats only", "#E6F4F1", C_TEAL,   "#1C5C53"),
    ]
    for bx0, by0, btit, bsub, bfc, bec, btc in bn_cards:
        is_ours = (bec == C_TEAL)
        rbox(bx0, by0, cw_bn, 5.15, fc=bfc, ec=bec, lw=1.05 if is_ours else 0.75, rad=0.55, z=4)
        ax.text(bx0 + cw_bn / 2, by0 + 3.60, btit, ha="center", va="center",
                fontsize=7.1, fontweight="bold", color=btc, zorder=5)
        ax.text(bx0 + cw_bn / 2, by0 + 1.48, bsub, ha="center", va="center",
                fontsize=7.1, color=C_MUTED, zorder=5)

    rbox(px + 1.0, 2.65, pw - 2.0, 2.35, fc="#EAF5F3", ec="#BFE0D8", lw=0.6, rad=0.45, z=4)
    ax.text(px + pw / 2, 3.82, r"$\mathcal{L}_G + \lambda\,\mathcal{L}_{\mathrm{replay}}\!\left(q_j \parallel h(\bar{F}(x_j))\right)$",
            ha="center", va="center", fontsize=7.1, color=C_DARK, zorder=5)

    dx, dy, dw, dh = 87.4, 6.4, 11.4, 25.4
    rbox(dx, dy, dw, dh, fc="white", ec=C_DARK, lw=1.05, rad=0.85, z=3)
    rbox(dx + 0.3, dy + dh - 5.4, dw - 0.6, 5.1, fc=C_DARK, ec=C_DARK, lw=0.5, rad=0.65, z=4)
    ax.text(dx + dw / 2, dy + dh - 2.85, "Deployed\nStudent", ha="center", va="center",
            fontsize=7.2, fontweight="bold", color="white", linespacing=1.15, zorder=5)

    ax.add_patch(Rectangle((dx + 3.7, dy + 14.5), 4.0, 4.0, facecolor=C_BLUE_BG, edgecolor=C_BLUE, lw=0.85, zorder=4))
    ax.text(dx + dw / 2, dy + 16.5, "$x$", ha="center", va="center", fontsize=7.4, fontweight="bold", color=C_BLUE, zorder=5)
    arrow(dx + dw / 2, dy + 14.2, dx + dw / 2, dy + 11.5, col=C_DARK, lw=0.9)
    ax.text(dx + dw / 2, dy + 6.1, "$h(g)$ only\nSingle view\nMNv3-L\nEffB0\nSwin-T (LN)",
            ha="center", va="center", fontsize=7.1, color=C_DARK, linespacing=1.22, zorder=4)

    arrow(px + pw + 0.3, 28.6, dx - 0.3, 22.0, col=C_DARK, lw=0.95)
    arrow(px + pw + 0.3, 11.4, dx - 0.3, 15.0, col=C_DARK, lw=0.95)

    _save_pdf(fig, out_path)


# =============================================================================
# FIGURE 2: Pillar 1 — Single-Source Stats per Marker + 3-Style Grammar
# =============================================================================
def build_fig_bn_dynamics(data: dict, out_path: Path) -> None:
    _apply_serif_style()
    s1c, s1_jobs = data["s1c"], data["s1_jobs"]
    s2c, ef_dev, cars_val = data["s2c"], data["ef_dev"], data["cars_val"]

    fig = plt.figure(figsize=(6.88, 2.57))
    ax0  = fig.add_axes([0.063, 0.255, 0.358, 0.49])
    ax1a = fig.add_axes([0.489, 0.255, 0.151, 0.49])
    ax1b = fig.add_axes([0.659, 0.255, 0.118, 0.49])
    ax2  = fig.add_axes([0.827, 0.255, 0.163, 0.49])

    def _s1_boot(name: str) -> tuple[float, float, float, str]:
        c = s1c[name]
        st = "sig" if c["verdict"] == "confirmed" else "ns"
        return float(c["mean_pp"]), float(c["interval_pp"][0]), float(c["interval_pp"][1]), st

    def _s2_boot(key: tuple) -> tuple[float, float, float, str]:
        c = s2c[key]
        st = "sig" if bool(c["reject_bh_005"]) else "ns"
        return float(c["mean_pp"]), float(c["ci95_pp"][0]), float(c["ci95_pp"][1]), st

    def _s1_desc(ds: str, arm_key: tuple[str, str, str, str]) -> tuple[float, float, float, str]:
        g_map = s1_jobs[("modern_ft_mnv3l_mech", ds, "G_modern", "recal")]
        a_map = s1_jobs[arm_key]
        diffs = [a_map[s] - g_map[s] for s in sorted(g_map)]
        return (*paired_t_interval(diffs), "desc")

    # Panel (a): MNv3-L Delta Test MR vs G_mod (Single-Source 95% CIs)
    modes_a = [
        ("train-BN\n(raw)",
         _s2_boot(("W4", "cub", "train_update/raw", "Stage1/G_modern", "paired")),
         _s2_boot(("W4", "aircraft", "train_update/raw", "Stage1/G_modern", "paired"))),
        ("train-BN\n(recal)",
         _s2_boot(("W4", "cub", "train_update/recal", "Stage1/G_modern", "paired")),
         _s2_boot(("W4", "aircraft", "train_update/recal", "Stage1/G_modern", "paired"))),
        ("eval-BN\n(raw)",
         _s1_boot("p2_mnv3l_cub_raw_crop_replay_vs_G_modern"),
         _s1_boot("p2_mnv3l_aircraft_raw_crop_replay_vs_G_modern")),
        ("Precise\nBN",
         _s1_desc("cub", ("modern_ft_mnv3l_bnfix", "cub", "crop_replay_val_recal", "recal")),
         _s1_desc("aircraft", ("modern_ft_mnv3l_bnfix", "aircraft", "crop_replay_val_recal", "recal"))),
        ("Replay\nBN",
         _s1_desc("cub", ("modern_ft_mnv3l_bnfix", "cub", "crop_replay_crop_bn_batch", "raw")),
         _s1_desc("aircraft", ("modern_ft_mnv3l_bnfix", "aircraft", "crop_replay_crop_bn_batch", "raw"))),
        ("RegKL",
         _s1_boot("p3_cub_region_uniform_vs_G_modern"),
         _s1_boot("p3_aircraft_region_uniform_vs_G_modern")),
    ]

    xa = np.arange(len(modes_a))
    dx = 0.165
    ax0.axhline(0.0, color=C_SPINE, ls="--", lw=0.85, zorder=1)
    ax0.axhspan(-0.25, 0.25, color="#F1F5F9", zorder=0)

    def _plot_pt_a(xpos, rec, col, mk):
        m, lo, hi, st = rec
        if st == "desc":
            eb = ax0.errorbar(xpos, m, yerr=[[m - lo], [hi - m]], fmt="D", color=C_SLATE,
                              mfc="#CBD5E1", mec=col, mew=0.95,
                              markersize=3.7, elinewidth=0.9, capsize=1.6, zorder=3)
            eb[-1][0].set_linestyle("--")
        else:
            ax0.errorbar(xpos, m, yerr=[[m - lo], [hi - m]], fmt=mk, color=col,
                         mfc=col if st == "sig" else "white", mec=col, mew=1.0,
                         markersize=4.4 if mk == "o" else 4.2, elinewidth=1.0, capsize=1.8, zorder=3)

    for i, (lbl, c_rec, a_rec) in enumerate(modes_a):
        _plot_pt_a(xa[i] - dx, c_rec, C_BLUE, "o")
        _plot_pt_a(xa[i] + dx, a_rec, C_CORAL, "s")

        am, alo, ahi, status = a_rec
        mark = ("*" if i == 0 else "†") if status == "sig" else ""
        if i == 0:
            ax0.text(xa[i] + dx, alo - 0.55, _fmt_signed(am) + mark,
                     ha="center", va="top", fontsize=7.5, fontweight="bold", color=C_CRIMSON)
        elif i == 2:
            cm, _, chi, c_status = c_rec
            ax0.text(xa[i] - dx, chi + 0.40, _fmt_signed(cm) + ("†" if c_status == "sig" else ""),
                     ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_BLUE)
            ax0.text(xa[i] + dx + 0.16, am + 0.05, _fmt_signed(am) + mark,
                     ha="left", va="center", fontsize=7.5, fontweight="bold", color=C_CRIMSON)
        elif i == 5:
            ax0.text(xa[i] + dx, ahi + 0.45, _fmt_signed(am) + mark,
                     ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_CORAL)

    ax0.set_xticks(xa)
    ax0.set_xticklabels([m[0] for m in modes_a], fontsize=7.5)
    ax0.set_xlim(-0.55, len(modes_a) - 0.40)
    ax0.set_ylim(-16.6, 5.8)
    ax0.set_yticks([-15, -10, -5, 0, 4])
    ax0.set_ylabel("Δ test MR vs. Gmod (pp)")
    ax0.yaxis.grid(True, color=C_GRID, ls="--", lw=0.55, zorder=0)
    ax0.set_axisbelow(True)
    ax0.set_title("(a) MNv3-L BN modes", pad=7)
    ax0.set_xlabel("Raw Gmod for eval-BN, recal Gmod otherwise", fontsize=7.5, labelpad=2)

    # Panel (b1): EffB0 Aircraft (Pure Dev MR, unified PreciseBN naming)
    ef_arms = [
        ("Gmod", "G_modern/raw"),
        ("Precise\nBN", "crop_replay/val_recal"),
        ("Replay\nBN", "crop_replay/crop_bn_batch"),
    ]
    x1a = np.arange(len(ef_arms))
    for i, (lbl, key) in enumerate(ef_arms):
        sel_dev = float(ef_dev["arm_means_pct"]["aircraft"][key])
        ep60_rec = float(np.mean([r["epoch60_recal_recall"] for r in ef_dev["bn_trajectory"]["aircraft"][key]]) * 100.0)
        drop = ep60_rec - sel_dev
        if drop < -1.5:
            ax1a.annotate("", xy=(x1a[i], ep60_rec + 0.8), xytext=(x1a[i], sel_dev - 0.8),
                          arrowprops=dict(arrowstyle="-|>,head_length=0.45,head_width=0.25", color=C_CORAL, lw=1.3), zorder=3)
            ax1a.text(x1a[i], ep60_rec - 1.15, f"{ep60_rec:.1f}\n({_fmt_signed(drop, 1)})",
                      ha="center", va="top", fontsize=7.5, fontweight="bold", color=C_CRIMSON, linespacing=1.05)
        else:
            ax1a.plot([x1a[i], x1a[i]], [ep60_rec, sel_dev], color=C_CORAL, lw=1.0, zorder=3)
        ax1a.scatter(x1a[i], sel_dev, s=34, color=C_CORAL, edgecolor="white", linewidth=0.55, zorder=4)
        ax1a.scatter(x1a[i], ep60_rec, s=30, facecolor="white", edgecolor=C_CORAL,
                     marker="s", linewidth=1.1, zorder=5)

    h_b1 = [
        Line2D([0], [0], marker="o", color="none", mfc=C_CORAL, mec="white", ms=4.8, label="Selected"),
        Line2D([0], [0], marker="s", color="none", mfc="white", mec=C_CORAL, mew=1.0, ms=4.5, label="Recal at 60"),
    ]
    ax1a.legend(handles=h_b1, loc="upper center", frameon=False, fontsize=7.4, handlelength=1.0, borderaxespad=0,
                handletextpad=0.2, labelspacing=0.18, borderpad=0.15)
    ax1a.set_xticks(x1a)
    ax1a.set_xticklabels([a[0] for a in ef_arms], fontsize=7.5)
    ax1a.set_xlim(-0.55, 2.55)
    ax1a.set_ylim(54.5, 96.0)
    ax1a.set_yticks([60, 70, 80, 90])
    ax1a.set_ylabel("Dev MR (%)", labelpad=2)
    ax1a.yaxis.grid(True, color=C_GRID, ls="--", lw=0.55, zorder=0)
    ax1a.set_axisbelow(True)
    ax1a.set_title("(b1) EffB0 Aircraft", pad=7)

    # Panel (b2): Cars Dev (Pure Dev MR, unified Teal hue & PreciseBN)
    c_arms = cars_val["arms"]
    cars_specs = [
        ("Precise\nBN", "crop_replay_recal"),
        ("Replay\nBN", "crop_replay_bn"),
    ]
    x1b = np.arange(len(cars_specs))
    ax1b.set_facecolor("#F5FAF8")
    for i, (lbl, key) in enumerate(cars_specs):
        rec_v = float(np.mean([v["recal"]["macro_recall_pct"] for v in c_arms[key]["by_seed"].values()]))
        raw_v = float(np.mean([v["raw"]["macro_recall_pct"] for v in c_arms[key]["by_seed"].values()]))
        drop = raw_v - rec_v
        if drop < -1.0:
            ax1b.annotate("", xy=(x1b[i], raw_v + 0.85), xytext=(x1b[i], rec_v - 0.85),
                          arrowprops=dict(arrowstyle="-|>,head_length=0.45,head_width=0.25", color=C_TEAL, lw=1.3), zorder=3)
            ax1b.text(x1b[i], raw_v - 1.85, f"{_fmt_signed(drop, 2)}",
                      ha="center", va="top", fontsize=7.5, fontweight="bold", color=C_DARK)
        else:
            ax1b.plot([x1b[i], x1b[i]], [raw_v, rec_v], color=C_TEAL, lw=1.0, zorder=3)
            ax1b.text(x1b[i], raw_v - 1.85, f"{_fmt_signed(drop, 2)}",
                      ha="center", va="top", fontsize=7.5, fontweight="bold", color=C_TEAL)
        ax1b.scatter(x1b[i], rec_v, s=34, color=C_TEAL, edgecolor="white", linewidth=0.55, zorder=4)
        ax1b.scatter(x1b[i], raw_v, s=30, facecolor="white", edgecolor=C_TEAL,
                     marker="^", linewidth=1.1, zorder=5)

    h_b2 = [
        Line2D([0], [0], marker="o", color="none", mfc=C_TEAL, mec="white", ms=4.8, label="Recal"),
        Line2D([0], [0], marker="^", color="none", mfc="white", mec=C_TEAL, mew=1.0, ms=4.7, label="Raw"),
    ]
    ax1b.legend(handles=h_b2, loc="lower center", frameon=False, fontsize=7.4, handlelength=1.0,
                handletextpad=0.2, labelspacing=0.18, borderpad=0.2)
    ax1b.set_xticks(x1b)
    ax1b.set_xticklabels([a[0] for a in cars_specs], fontsize=7.5)
    ax1b.set_xlim(-0.55, 1.55)
    ax1b.set_ylim(54.5, 96.0)
    ax1b.set_yticks([60, 70, 80, 90])
    ax1b.set_yticklabels([])
    ax1b.yaxis.grid(True, color=C_GRID, ls="--", lw=0.55, zorder=0)
    ax1b.set_axisbelow(True)
    ax1b.set_title("(b2) Cars dev", pad=7)

    # Panel (c): BN-Free Swin-T (RegKL & Replay only)
    sw_arms = [
        ("RegKL", "RegKL"),
        ("Replay", "crop_replay"),
    ]
    xc = np.arange(len(sw_arms))
    dxc = 0.20
    ax2.axhline(0.0, color=C_SPINE, ls="--", lw=0.85, zorder=1)
    ax2.axhspan(-0.10, 0.10, color="#F1F5F9", zorder=0)

    for i, (lbl, key) in enumerate(sw_arms):
        for ds, col, mk, off in [("cub", C_BLUE, "o", -dxc), ("aircraft", C_CORAL, "s", +dxc)]:
            c = s2c[("5a", ds, key, "G_modern", "paired")]
            m = float(c["mean_pp"])
            lo, hi = float(c["ci95_pp"][0]), float(c["ci95_pp"][1])
            sig = bool(c["reject_bh_005"])
            ax2.errorbar(xc[i] + off, m, yerr=[[m - lo], [hi - m]], fmt=mk, color=col,
                         mfc=col if sig else "white", mec=col, mew=1.0,
                         markersize=4.6, elinewidth=1.05, capsize=2.0, zorder=3)
            ax2.text(xc[i] + off, hi + 0.16, _fmt_signed(m) + ("*" if sig else ""),
                     ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=col)

    ax2.set_xticks(xc)
    ax2.set_xticklabels([a[0] for a in sw_arms], fontsize=7.5)
    ax2.set_xlim(-0.58, len(sw_arms) - 0.42)
    ax2.set_ylim(-0.35, 4.45)
    ax2.set_yticks([0, 1, 2, 3, 4])
    ax2.yaxis.grid(True, color=C_GRID, ls="--", lw=0.55, zorder=0)
    ax2.set_axisbelow(True)
    ax2.set_title("(c) BN-free Swin-T", pad=7)

    handles = [
        Line2D([0], [0], marker="o", color=C_BLUE, mfc=C_BLUE, ms=4.7, lw=1.0, label="CUB-200 (a, c)"),
        Line2D([0], [0], marker="s", color=C_CORAL, mfc=C_CORAL, ms=4.5, lw=1.0, label="Aircraft (a, c)"),
        Line2D([0], [0], marker="o", color=C_DARK, mfc=C_DARK, ms=4.4, lw=1.0, label="Filled for † or * (BH q ≤ 0.05)"),
        Line2D([0], [0], marker="o", color=C_DARK, mfc="white", mew=1.0, ms=4.4, lw=1.0, label="Open if n.s."),
        Line2D([0], [0], marker="D", color=C_SLATE, ls="--", mfc="#CBD5E1", mec=C_SLATE, mew=0.95, ms=3.8, lw=0.9, label="Descriptive (dashed)"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.505, 0.956),
               ncol=5, frameon=False, fontsize=7.5, handlelength=1.15, columnspacing=0.75, handletextpad=0.35)

    _save_pdf(fig, out_path)


# =============================================================================
# FIGURE 3: Pillar 2 — Counterfactual Decomposition w/ 3-Style Marker Grammar
# =============================================================================
def build_fig_mechanism_continuum(data: dict, out_path: Path) -> None:
    _apply_serif_style()
    s1c, s2c, dec = data["s1c"], data["s2c"], data["decomp"]

    coef = data["coefficients"]
    fig = plt.figure(figsize=(6.70, 2.69))
    ax0 = fig.add_axes([0.068, 0.185, 0.216, 0.585])
    ax1 = fig.add_axes([0.440, 0.185, 0.138, 0.585])
    ax2 = fig.add_axes([0.840, 0.185, 0.151, 0.585])
    for xpos, title in [(0.174, "(a) MNv3-L by dataset"),
                        (0.520, r"(b) $\tau$-swap and CUB OOF"),
                        (0.873, "(c) Student comparisons")]:
        fig.text(xpos, 0.927, title, fontsize=8.6, fontweight="bold", ha="center", va="center")

    datasets = [("cub", "CUB"), ("cars", "Cars"), ("aircraft", "Aircraft")]
    positions = np.arange(len(datasets))
    x_labels = [
        f"{name}\nτ {dec[ds]['tau']['mean']:.3f}\nλ {coef['native', ds]:.3f}"
        for ds, name in datasets
    ]

    def _pt_s1(k):
        c = s1c[k]
        return float(c["mean_pp"]), float(c["interval_pp"][0]), float(c["interval_pp"][1]), (c["verdict"] == "confirmed")

    def _pt_s2(k):
        c = s2c[k]
        return float(c["mean_pp"]), float(c["ci95_pp"][0]), float(c["ci95_pp"][1]), bool(c["reject_bh_005"])

    ax0.axhline(0.0, color=C_SPINE, ls="--", lw=0.8, zorder=1)
    ax0.axhspan(-0.12, 0.12, color="#F1F5F9", zorder=0)

    series = [
        ("RegKL", C_BLUE, "o", -0.27, [
            _pt_s1("p3_cub_region_uniform_vs_G_modern"),
            _pt_s2(("5b", "cars", "RegKL", "G_modern", "paired")),
            _pt_s1("p3_aircraft_region_uniform_vs_G_modern"),
        ]),
        ("ClassMean", C_TEAL, "^", -0.09, [
            _pt_s2(("W3", "cub", "ClassMean", "Stage1/G_modern", "paired")),
            _pt_s2(("5b", "cars", "ClassMean", "G_modern", "paired")),
            _pt_s2(("W3", "aircraft", "ClassMean", "Stage1/G_modern", "paired")),
        ]),
        ("Donor", C_CORAL, "s", +0.09, [
            _pt_s1("p3_cub_donor_vs_G_modern"),
            _pt_s2(("5b", "cars", "Donor", "G_modern", "paired")),
            _pt_s1("p3_aircraft_donor_vs_G_modern"),
        ]),
        ("Gmod+LS", C_SLATE, "D", +0.27, [
            _pt_s2(("W3", "cub", "G_modern_ls", "Stage1/G_modern", "paired")),
            _pt_s2(("5b", "cars", "G_modern_ls", "G_modern", "paired")),
            _pt_s2(("W3", "aircraft", "G_modern_ls", "Stage1/G_modern", "paired")),
        ]),
    ]
    for lbl, col, mk, dx, pts in series:
        for xi, (m, lo, hi, sig) in zip(positions, pts, strict=True):
            ax0.errorbar(xi + dx, m, yerr=[[m - lo], [hi - m]], fmt=mk, color=col,
                         mfc=col if sig else "white", mec=col, mew=1.0,
                         markersize=4.5, elinewidth=0.95, capsize=1.8, zorder=3)

    ax0.set_xticks(positions)
    ax0.set_xticklabels(x_labels, fontsize=7.5)
    ax0.set_xlim(-0.50, len(datasets) - 0.50)
    ax0.set_ylim(-3.2, 3.2)
    ax0.set_yticks([-3, -2, -1, 0, 1, 2, 3])
    ax0.set_ylabel("Δ test MR vs. Gmod (pp)")
    ax0.yaxis.grid(True, color=C_GRID, ls="--", lw=0.55, zorder=0)
    ax0.set_axisbelow(True)

    h_a = [
        Line2D([0], [0], marker="o", color=C_BLUE, mfc=C_BLUE, ms=4.5, lw=0, label="RegKL"),
        Line2D([0], [0], marker="^", color=C_TEAL, mfc=C_TEAL, ms=4.5, lw=0, label="ClassMean"),
        Line2D([0], [0], marker="s", color=C_CORAL, mfc=C_CORAL, ms=4.3, lw=0, label="Donor"),
        Line2D([0], [0], marker="D", color=C_SLATE, mfc=C_SLATE, ms=4.1, lw=0, label="Gmod+LS"),
    ]
    ax0.legend(handles=h_a, loc="lower center", bbox_to_anchor=(0.50, 1.02), ncol=2, frameon=False,
               fontsize=7.5, handlelength=1, handletextpad=0.35, columnspacing=0.7, labelspacing=0.15,
               borderaxespad=0, borderpad=0.12)

    # The left column names the contrast. Each row has its own mean and regional coefficient.
    groups_b = [
        ("Aircraft swap", "aircraft", "W2", [
            (arm, "Stage1/" + arm, "paired") for arm in ("RegKL", "Donor", "VFixed")
        ] + [("RegKL", "VFixed", "paired")]),
        ("CUB swap", "cub", "W2", [
            ("RegKL", "Donor", "difference_of_differences"),
            ("RegKL", "VFixed", "difference_of_differences"),
            ("RegKL", "Donor", "paired"),
            ("RegKL", "VFixed", "paired"),
        ]),
        ("CUB OOF", "cub", "Tail A", [
            ("RegKL", "Donor", "paired"),
            ("RegKL", "VFixed", "paired"),
        ]),
    ]
    nrows = sum(1 + len(items) for _, _, _, items in groups_b)
    ax1.set_xlim(-3.5, 3.5)
    ax1.set_ylim(-0.55, nrows - 0.45)
    ax1.set_xticks([-3, 0, 3])
    ax1.set_yticks([])
    ax1.spines["left"].set_visible(False)
    ax1.axvline(0, color=C_SPINE, ls="--", lw=0.75, zorder=1)
    ax1.xaxis.grid(True, color=C_GRID, ls="--", lw=0.55)
    ax1.set_axisbelow(True)
    coords = ax1.get_yaxis_transform()
    y = nrows - 1
    for header, ds, group, items in groups_b:
        is_swap = group == "W2"
        old, new = coef["native", ds], coef[group, ds]
        weight = f"{old:.3f} → {new:.3f}" if is_swap else f"{new:.3f}"
        ax1.add_patch(Rectangle((-1.02, y - 0.47), 3.30, 0.94, transform=coords,
                                clip_on=False, facecolor="#EDF2F7", edgecolor="none", zorder=2))
        for x, heading, align in [(-0.98, header, "left"), (1.40, "Δ MR", "right"),
                                  (2.22, "λ change" if is_swap else "λ", "right")]:
            ax1.text(x, y, heading, transform=coords, ha=align, va="center",
                     fontsize=7.5, fontweight="bold", color=C_MUTED, zorder=4)
        y -= 1
        for left, right, kind in items:
            c = s2c[group, ds, left, right, kind]
            m = float(c["mean_pp"])
            lo, hi = map(float, c["ci95_pp"])
            delta = kind == "difference_of_differences"
            vs_original = right.startswith("Stage1/")
            is_bh = c["bh_family"] == "stage2_core"
            if is_bh != (not delta and not vs_original):
                raise ValueError(f"Unexpected correction family for {group}, {ds}, {left} vs {right}, {kind}")
            label = left if vs_original else f"{left} − {right}"
            if delta:
                label = f"Δ({label})"
            sig = is_bh and c["reject_bh_005"]
            color = C_BLUE if is_bh else C_SLATE
            fill = (C_BLUE if sig else "white") if is_bh else "#CBD5E1"
            bars = ax1.errorbar(m, y, xerr=[[m - lo], [hi - m]], fmt="o" if is_bh else "D",
                                color=color, mfc=fill, mec=color, mew=0.9, markersize=4.0,
                                elinewidth=1.0, capsize=1.5, zorder=3)
            if not is_bh:
                bars[-1][0].set_linestyle("--")
            ax1.text(-0.04, y, label, transform=coords, ha="right", va="center", fontsize=7.5)
            ax1.text(1.40, y, _fmt_signed(m) + ("*" if sig else ""), transform=coords,
                     ha="right", va="center", fontsize=7.5, color=color, fontweight="bold")
            ax1.text(2.22, y, weight, transform=coords, ha="right", va="center", fontsize=7.5)
            y -= 1
    ax1.set_xlabel("MR difference (pp, 95% CI)", labelpad=2)
    h_b = [
        Line2D([], [], marker="D", color=C_SLATE, ls="--", mfc="#CBD5E1", ms=4, lw=0.95,
               label="Swap − original (unadjusted p)"),
        Line2D([], [], marker="o", color=C_BLUE, mfc=C_BLUE, ms=4.3, lw=1.0,
               label="Within swap or OOF (BH q, * if q ≤ 0.05)"),
    ]
    ax1.legend(handles=h_b, loc="lower center", bbox_to_anchor=(0.60, 1.01),
               ncol=1, frameon=False, fontsize=7.5, handlelength=1.4,
               borderaxespad=0, borderpad=0.12, handletextpad=0.4, labelspacing=0.15)


    forest_c = [
        ("CUB\n(MNv3-L)", s1c["p3_cub_P1_region_uniform_vs_vfixed"], s1c["p3_cub_donor_vs_G_modern"], "s1"),
        ("Cars\n(MNv3-L)", s2c[("5b", "cars", "RegKL", "VFixed", "paired")], s2c[("5b", "cars", "Donor", "G_modern", "paired")], "s2"),
        ("Aircraft\n(MNv3-L)", s1c["p3_aircraft_P1_region_uniform_vs_vfixed"], s1c["p3_aircraft_donor_vs_G_modern"], "s1"),
        ("CUB\n(Swin-T)", s2c[("5a", "cub", "RegKL", "VFixed", "paired")], s2c[("5a", "cub", "Donor", "G_modern", "paired")], "s2"),
        ("Aircraft\n(Swin-T)", s2c[("5a", "aircraft", "RegKL", "VFixed", "paired")], s2c[("5a", "aircraft", "Donor", "G_modern", "paired")], "s2"),
    ]
    yc = np.arange(len(forest_c))[::-1]
    ax2.axhspan(-0.55, 1.5, color="#F8FAFC", zorder=0)
    ax2.axvline(0.0, color=C_SPINE, ls="--", lw=0.8, zorder=1)
    ax2.axhline(1.5, color="#CBD5E1", ls=":", lw=0.7, zorder=1)

    dy = 0.18
    for i, (lbl, c_sp, c_dn, src) in enumerate(forest_c):
        for c, col, mk, off in [(c_sp, C_TEAL, "o", +dy), (c_dn, C_CORAL, "s", -dy)]:
            m = float(c["mean_pp"])
            lo, hi = (float(c["interval_pp"][0]), float(c["interval_pp"][1])) if src == "s1" else (float(c["ci95_pp"][0]), float(c["ci95_pp"][1]))
            sig = (c["verdict"] == "confirmed") if src == "s1" else bool(c["reject_bh_005"])
            ax2.errorbar(m, yc[i] + off, xerr=[[m - lo], [hi - m]], fmt=mk, color=col,
                         mfc=col if sig else "white", mec=col, mew=1.0,
                         markersize=4.3, elinewidth=1.05, capsize=1.8, zorder=3)

    ax2.set_yticks(yc)
    ax2.set_yticklabels([r[0] for r in forest_c], fontsize=7.5)
    ax2.set_xlim(-3.5, 3.5)
    ax2.set_ylim(-0.55, 4.55)
    ax2.set_xticks([-3, 0, 3])
    ax2.set_xlabel("MR difference (pp, 95% CI)", labelpad=2, loc="right")
    ax2.xaxis.grid(True, color=C_GRID, ls="--", lw=0.55, zorder=0)
    ax2.set_axisbelow(True)

    h_c = [
        Line2D([0], [0], marker="o", color=C_TEAL, mfc=C_TEAL, lw=1.0, ms=4.1, label="RegKL − VFixed"),
        Line2D([0], [0], marker="s", color=C_CORAL, mfc=C_CORAL, lw=1.0, ms=4.0, label="Donor − Gmod"),
    ]
    ax2.legend(handles=h_c, loc="lower center", bbox_to_anchor=(0.25, 1.02), ncol=1, frameon=False,
               fontsize=7.5, handlelength=1.05, labelspacing=0.15, borderaxespad=0, borderpad=0.12)

    _save_pdf(fig, out_path)


def main() -> int:
    _apply_serif_style()
    data = _load_data()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_fig_framework(OUT_DIR / "fig_framework.pdf")
    build_fig_bn_dynamics(data, OUT_DIR / "fig_bn_dynamics.pdf")
    build_fig_mechanism_continuum(data, OUT_DIR / "fig_mechanism_continuum.pdf")
    print(f"Generated {len(FIGURE_NAMES)} figures in {OUT_DIR.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
