"""Render RAVD Figures 2-5 (v3) in IJCAI small-multiple grouped bar-chart style.

Visual grammar aligned with IJCAI-25/26 reference papers (Graph-Contrastive Fig. 2,
AriGraph Fig. 3/4, POLO Fig. 6/7, TSCNet Fig. 2/8, HyperXRec Fig. 5, Robot-BT Fig. 3):
  - Exact typeset figure widths: single-column 3.3 in, double-column 7.0 in.
  - Times serif typography at final 1:1 scale: ticks 7.0 pt, axis labels/titles 7.5 pt,
    regular weight throughout (no bold titles, sub-captions, or callouts).
  - Four-sided 0.6 pt closed frames, light horizontal y-gridlines, thin solid y = 0 line.
  - Soft pastel fills with darker same-hue 0.6 pt edges; diagonal hatching ('////') for
    the secondary factor instead of a second color palette.
  - Global support encoding (Figs. 3-5): solid fill + solid border for statistically
    supported contrasts; 35% fill opacity + dashed border for unresolved contrasts.
  - Dataset palette: CUB (#F2A7A0 / #B5524A), Aircraft (#9DC3E6 / #3E6FA8),
    Cars (#A9D8B8 / #3D8A5A).
  - All numbers loaded dynamically via load_all_data() and paper_numbers.tex.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib as mpl
from matplotlib import colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Patch, Rectangle
import numpy as np

REPO = Path(__file__).resolve().parents[1]
EVIDENCE = REPO / "paper/ijcai2027/evidence"
OUT_DIR = REPO / "paper/ijcai2027/figures/generated_test"
PAPER_NUMBERS = REPO / "paper/ijcai2027/tables/generated_test/paper_numbers.tex"

if str(EVIDENCE) not in sys.path:
    sys.path.insert(0, str(EVIDENCE))
import generate_tables as gt  # noqa: E402

# Fixed dataset palette (fill, 0.6pt edge)
DS_COLORS: dict[str, tuple[str, str]] = {
    "cub": ("#F2A7A0", "#B5524A"),
    "aircraft": ("#9DC3E6", "#3E6FA8"),
    "cars": ("#A9D8B8", "#3D8A5A"),
}

# Contrast-type palette for Figure 5 (explicitly documented in Fig. 5 legend)
PRIOR_COLORS: dict[str, tuple[str, str]] = {
    "Identity": ("#9DC3E6", "#3E6FA8"),
    "Shape": ("#F2A7A0", "#B5524A"),
}

INK = "#1A1A1A"
FRAME = "#262626"
GRID = "#EAECEF"
WHISKER = "#111111"
DASH_PATTERN = (0, (2.4, 1.5))

STYLE = {
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 7.0,
    "axes.labelsize": 7.5,
    "axes.titlesize": 7.5,
    "axes.titleweight": "normal",
    "axes.labelweight": "normal",
    "xtick.labelsize": 7.0,
    "ytick.labelsize": 7.0,
    "legend.fontsize": 7.0,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "text.color": INK,
    "axes.edgecolor": FRAME,
    "axes.linewidth": 0.6,
    "hatch.linewidth": 0.5,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
}


def fmt_signed(v: float, decimals: int = 2) -> str:
    thresh = 0.5 * (10 ** (-decimals))
    s = f"{v:+.{decimals}f}" if abs(v) >= thresh else f"+{0.0:.{decimals}f}"
    return s.replace("-", "\u2212")


def apply_frame(ax: plt.Axes, *, ygrid: bool = True, zero_line: bool = False) -> None:
    """Apply 4-sided 0.6pt closed frame, light horizontal grid, and optional y=0 line."""
    for side in ("top", "right", "bottom", "left"):
        ax.spines[side].set_visible(True)
        ax.spines[side].set_color(FRAME)
        ax.spines[side].set_linewidth(0.6)
    ax.tick_params(
        axis="both",
        colors=INK,
        width=0.55,
        length=2.2,
        pad=1.8,
        direction="out",
    )
    if ygrid:
        ax.grid(axis="y", color=GRID, linewidth=0.45, linestyle="-", zorder=0)
    if zero_line:
        ax.axhline(0.0, color=FRAME, linewidth=0.6, linestyle="-", zorder=2)
    ax.set_axisbelow(True)


def save_pdf(fig: plt.Figure, filename: str) -> None:
    """Export PDF preserving exact figsize MediaBox (no bbox_inches='tight')."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / filename
    fig.savefig(
        out,
        format="pdf",
        bbox_inches=None,
        metadata={"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"},
    )
    plt.close(fig)
    print(f"Wrote {out}")


def load_all_data() -> dict:
    s1 = gt.read_json(EVIDENCE / gt.STAGE1_REPORT)
    s2 = gt.read_json(EVIDENCE / gt.STAGE2_REPORT)
    prior = gt.read_json(EVIDENCE / gt.PRIOR_REPORT)
    decomp_ca = gt.read_json(EVIDENCE / gt.DECOMP_CUB_AIR)
    seed_counts: dict[str, int] = {}
    effects = gt.paper_effects(s1, s2, seed_counts)
    swap_rows = gt.recipe_swap(s1, s2)
    s2_contrasts, s2_arms = gt._index_s2(s2)
    pn_text = PAPER_NUMBERS.read_text(encoding="utf-8")
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^}]+)\}", pn_text))
    return {
        "s1": s1,
        "s2": s2,
        "prior": prior,
        "decomp_ca": decomp_ca,
        "effects": effects,
        "seed_counts": seed_counts,
        "swap_rows": swap_rows,
        "s2_contrasts": s2_contrasts,
        "s2_arms": s2_arms,
        "macros": macros,
    }


def draw_grouped_bar(
    ax: plt.Axes,
    x: float,
    height: float,
    lo: float | None,
    hi: float | None,
    *,
    width: float,
    fill_hex: str,
    edge_hex: str,
    supported: bool = True,
    hatch: str | None = None,
    white_fill: bool = False,
    zorder: int = 3,
) -> None:
    """Draw a grouped bar with 0.6pt border, optional '////' hatch, and 2pt-cap whisker."""
    if white_fill:
        fc = mcolors.to_rgba("#FFFFFF", 1.0)
    else:
        fc = mcolors.to_rgba(fill_hex, 1.0 if supported else 0.35)

    hatch_color = mcolors.to_rgba(edge_hex, 1.0 if supported else 0.45)
    border_color = mcolors.to_rgba(edge_hex, 1.0 if supported else 0.85)
    border_ls = "-" if supported else DASH_PATTERN

    # Layer 1: fill (and hatch if present) with zero outer stroke so PDF dashes stay clean
    ax.bar(
        x,
        height,
        width=width,
        facecolor=fc,
        edgecolor=hatch_color if hatch else "none",
        linewidth=0.0,
        hatch=hatch,
        zorder=zorder,
    )
    # Layer 2: crisp 0.6pt solid or dashed rectangular border
    ax.bar(
        x,
        height,
        width=width,
        facecolor="none",
        edgecolor=border_color,
        linewidth=0.6,
        linestyle=border_ls,
        zorder=zorder + 1,
    )

    if lo is not None and hi is not None:
        err_lo = max(0.0, height - lo)
        err_hi = max(0.0, hi - height)
        ax.errorbar(
            [x],
            [height],
            yerr=[[err_lo], [err_hi]],
            fmt="none",
            ecolor=WHISKER,
            elinewidth=0.6,
            capsize=2.0,
            capthick=0.6,
            zorder=zorder + 2,
        )


def make_legend_patch(
    fill_hex: str,
    edge_hex: str,
    label: str,
    *,
    supported: bool = True,
    hatch: str | None = None,
    white_fill: bool = False,
) -> Patch:
    fc = mcolors.to_rgba("#FFFFFF", 1.0) if white_fill else mcolors.to_rgba(
        fill_hex, 1.0 if supported else 0.35
    )
    ec = mcolors.to_rgba(edge_hex, 1.0 if supported else 0.80)
    return Patch(
        facecolor=fc,
        edgecolor=ec,
        linewidth=0.6,
        linestyle="-" if supported else DASH_PATTERN,
        hatch=hatch,
        label=label,
    )


# ==============================================================================
# FIGURE 2: Crop-Replay BN States (Single-column 3.3 in, 2 panels: CUB | Aircraft)
# ==============================================================================
def render_fig2_replay_bn(data: dict) -> None:
    s2_arms = data["s2_arms"]
    effects = data["effects"]

    fig = plt.figure(figsize=(3.3, 1.31))
    gs = fig.add_gridspec(
        1, 2, left=0.128, right=0.992, top=0.855, bottom=0.255, wspace=0.08
    )

    xs = np.array([0.0, 0.98, 2.08, 3.06])
    bw = 0.56
    x_labels = ["$G$", "Train-BN\n(saved)", "Train-BN\n(recal.)", "Replay$_{\\mathrm{bn}}$"]

    arm_keys = [
        ("Stage1", "G_modern", "recal", False),
        ("W4", "train_update", "raw", True),
        ("W4", "train_update", "recal", False),
        ("Stage1", "Replay_bn", "raw", False),
    ]

    for idx, (ds, title, eff_key) in enumerate(
        (("cub", "CUB", "CubRecal"), ("aircraft", "Aircraft", "AirRecal"))
    ):
        ax = fig.add_subplot(gs[idx])
        apply_frame(ax, ygrid=True, zero_line=False)
        fill_hex, edge_hex = DS_COLORS[ds]

        means: list[float] = []
        his: list[float] = []
        for xi, (grp, arm, view, is_saved) in zip(xs, arm_keys, strict=True):
            summary = s2_arms[grp, ds, arm, view]
            m = float(summary["mean"]["macro_recall_pct"])
            lo, hi = (float(v) for v in summary["ci95"]["macro_recall_pct"])
            draw_grouped_bar(
                ax,
                float(xi),
                m,
                lo,
                hi,
                width=bw,
                fill_hex=fill_hex,
                edge_hex=edge_hex,
                supported=True,
                hatch="////" if is_saved else None,
                white_fill=is_saved,
            )
            means.append(m)
            his.append(hi)
            ax.text(
                float(xi),
                hi + 0.32,
                f"{m:.1f}",
                fontsize=6.5,
                color=INK,
                ha="center",
                va="bottom",
                zorder=6,
            )

        # Thin bracket above Train-BN (saved) and Train-BN (recal.) showing paired shift
        diff_mean = float(effects[eff_key][0])
        y_top_pair = max(his[1], his[2]) + 2.45
        tick_h = 0.55
        ax.plot(
            [xs[1], xs[1], xs[2], xs[2]],
            [y_top_pair - tick_h, y_top_pair, y_top_pair, y_top_pair - tick_h],
            color=INK,
            linewidth=0.55,
            zorder=6,
        )
        ax.text(
            0.5 * (xs[1] + xs[2]),
            y_top_pair + 0.22,
            fmt_signed(diff_mean, 2),
            fontsize=6.6,
            color=INK,
            ha="center",
            va="bottom",
            zorder=6,
        )

        ax.set_title(title, fontsize=7.5, fontweight="normal", pad=3.2, color=INK)
        ax.set_xticks(xs)
        ax.set_xticklabels(x_labels, fontsize=6.5, linespacing=0.92)
        ax.tick_params(axis="x", pad=1.6)
        ax.set_xlim(-0.54, 3.60)
        ax.set_ylim(68.0, 88.6)
        ax.set_yticks([70, 75, 80, 85])
        if idx == 0:
            ax.set_ylabel("Test MR (%)", fontsize=7.5, labelpad=2.0)
        else:
            ax.set_yticklabels([])

    save_pdf(fig, "fig_replay_bn.pdf")


# ==============================================================================
# FIGURE 3: Full-Width 6-Panel Small Multiples (Double-column 7.0 in)
# ==============================================================================
def render_fig3_mechanism_ci(data: dict) -> None:
    effects = data["effects"]

    fig = plt.figure(figsize=(7.0, 1.38))
    # 6 panels in 1 row with a wider separation between (a) [0..2] and (b) [3..5]
    # Use a 7-column GridSpec where column 3 is an empty spacer column.
    gs = fig.add_gridspec(
        1,
        7,
        left=0.056,
        right=0.996,
        top=0.735,
        bottom=0.255,
        width_ratios=[1.0, 1.0, 1.0, 0.22, 1.0, 1.0, 1.0],
        wspace=0.10,
    )

    panels = [
        (0, "Pair", "$R - V$"),
        (1, "Mismatch", "$V - G$"),
        (2, "Net", "$R - G$"),
        (4, "Local", "$R - D$"),
        (5, "Borrow", "$D - G$"),
        (6, "Prior", "$M - G$"),
    ]

    # Fixed 5-configuration order: MNv3-L (CUB, Air, Cars), Swin-T (CUB, Air)
    configs = [
        ("Cub", "cub", False),
        ("Air", "aircraft", False),
        ("Cars", "cars", False),
        ("SwinCub", "cub", True),
        ("SwinAir", "aircraft", True),
    ]
    xs = np.array([0.0, 0.72, 1.44, 2.44, 3.16])
    bw = 0.56

    axes_list: list[plt.Axes] = []
    for p_idx, (col_i, suf, title) in enumerate(panels):
        ax = fig.add_subplot(gs[0, col_i])
        apply_frame(ax, ygrid=True, zero_line=True)
        axes_list.append(ax)

        for xi, (pref, ds, is_swin) in zip(xs, configs, strict=True):
            key = pref + suf
            if key not in effects:
                continue  # Leave untested configuration (Swin-T M-G) blank
            m, lo, hi, sup, _, _ = effects[key]
            fill_hex, edge_hex = DS_COLORS[ds]
            draw_grouped_bar(
                ax,
                float(xi),
                float(m),
                float(lo),
                float(hi),
                width=bw,
                fill_hex=fill_hex,
                edge_hex=edge_hex,
                supported=bool(sup),
                hatch="////" if is_swin else None,
            )

        ax.set_title(title, fontsize=7.5, fontweight="normal", pad=2.8, color=INK)
        ax.set_xlim(-0.52, 3.68)
        ax.set_ylim(-3.35, 3.40)
        ax.set_yticks([-3, -2, -1, 0, 1, 2, 3])
        if p_idx == 0:
            ax.set_ylabel("Paired diff. (pp)", fontsize=7.5, labelpad=2.0)
        else:
            ax.set_yticklabels([])

        # Clean student-cluster x-labels + subtle ticks at each of the 5 bar slots
        ax.set_xticks([0.72, 2.80])
        ax.set_xticklabels(["MNv3-L", "Swin-T"], fontsize=6.8)
        ax.set_xticks(xs, minor=True)
        ax.tick_params(axis="x", which="minor", length=1.5, width=0.45, color=FRAME)
        ax.tick_params(axis="x", which="major", length=0.0, pad=2.8)

    # Regular-weight subfigure labels centered below groups (a) [0..2] and (b) [3..5]
    x_a = 0.5 * (axes_list[0].get_position().x0 + axes_list[2].get_position().x1)
    x_b = 0.5 * (axes_list[3].get_position().x0 + axes_list[5].get_position().x1)
    fig.text(
        x_a,
        0.035,
        "(a) Reference decomposition",
        fontsize=7.5,
        fontweight="normal",
        color=INK,
        ha="center",
        va="bottom",
    )
    fig.text(
        x_b,
        0.035,
        "(b) Target substitutions",
        fontsize=7.5,
        fontweight="normal",
        color=INK,
        ha="center",
        va="bottom",
    )

    # Single-row frameless legend at top
    leg_handles = [
        make_legend_patch(*DS_COLORS["cub"], "CUB"),
        make_legend_patch(*DS_COLORS["aircraft"], "Aircraft"),
        make_legend_patch(*DS_COLORS["cars"], "Cars"),
        make_legend_patch("#FFFFFF", "#4B5563", "Swin-T", hatch="////", white_fill=True),
        make_legend_patch("#CBD5E1", "#4B5563", "Unresolved", supported=False),
    ]
    fig.legend(
        handles=leg_handles,
        loc="upper center",
        bbox_to_anchor=(0.525, 1.00),
        ncol=5,
        frameon=False,
        fontsize=7.0,
        handlelength=1.25,
        handleheight=0.8,
        handletextpad=0.35,
        columnspacing=1.35,
    )

    save_pdf(fig, "fig_mechanism_ci.pdf")


# ==============================================================================
# FIGURE 4: Native vs. Swapped Regional Recipes (Single-column 3.3 in)
# ==============================================================================
def render_fig4_recipe_swap(data: dict) -> None:
    swap_rows = data["swap_rows"]
    decomp_ca = data["decomp_ca"]
    effects = data["effects"]
    s2_contrasts = data["s2_contrasts"]
    macros = data["macros"]

    lam_info = {
        ("cub", "native"): float(macros["CubNativeLambda"]),
        ("cub", "swap"): float(macros["CubSwapLambda"]),
        ("aircraft", "native"): float(macros["AirNativeLambda"]),
        ("aircraft", "swap"): float(macros["AirSwapLambda"]),
    }
    tau_info = {
        ("cub", "native"): float(decomp_ca["cub"]["tau"]["mean"]),
        ("cub", "swap"): float(swap_rows["cub", "swap_tau"]),
        ("aircraft", "native"): float(decomp_ca["aircraft"]["tau"]["mean"]),
        ("aircraft", "swap"): float(swap_rows["aircraft", "swap_tau"]),
    }

    fig = plt.figure(figsize=(3.3, 1.32))
    gs = fig.add_gridspec(
        1, 2, left=0.128, right=0.992, top=0.735, bottom=0.255, wspace=0.09
    )

    c_specs = [
        ("R-G", "Net", "RegKL", "G_modern", "$R-G$"),
        ("V-G", "Mismatch", "VFixed", "G_modern", "$V-G$"),
        ("D-G", "Borrow", "Donor", "G_modern", "$D-G$"),
        ("R-D", "Local", "RegKL", "Donor", "$R-D$"),
    ]
    xc = np.arange(len(c_specs), dtype=float)
    bw = 0.34
    off = 0.19

    for idx, (ds, pref, sub_lbl) in enumerate(
        (("cub", "Cub", "(a) CUB"), ("aircraft", "Air", "(b) Aircraft"))
    ):
        ax = fig.add_subplot(gs[idx])
        apply_frame(ax, ygrid=True, zero_line=True)
        fill_hex, edge_hex = DS_COLORS[ds]

        t_nat, t_swp = tau_info[ds, "native"], tau_info[ds, "swap"]
        l_nat, l_swp = lam_info[ds, "native"], lam_info[ds, "swap"]
        ax.set_title(
            f"$\\tau$ {t_nat:.2f}$\\rightarrow${t_swp:.2f}, "
            f"$\\lambda$ {l_nat:.2f}$\\rightarrow${l_swp:.2f}",
            fontsize=6.8,
            fontweight="normal",
            pad=2.8,
            color=INK,
        )

        for ci, (ck, suf, left_arm, right_arm, _) in enumerate(c_specs):
            # Native bar (from Stage 1 paired bootstrap effects)
            m_nat, lo_nat, hi_nat, sup_nat, _, _ = effects[pref + suf]
            draw_grouped_bar(
                ax,
                float(xc[ci] - off),
                float(m_nat),
                float(lo_nat),
                float(hi_nat),
                width=bw,
                fill_hex=fill_hex,
                edge_hex=edge_hex,
                supported=bool(sup_nat),
            )

            # Swapped bar: use precomputed 95% CI from s2_contrasts if present, else 5-seed min-max
            swp_seeds = list(swap_rows[ds, "swap"][ck].values())
            m_swp = float(np.mean(swp_seeds))
            s2_key = ("W2", ds, left_arm, right_arm, "paired")
            if s2_key in s2_contrasts and s2_contrasts[s2_key].get("ci95_pp") is not None:
                c_entry = s2_contrasts[s2_key]
                lo_swp, hi_swp = (float(v) for v in c_entry["ci95_pp"])
                q_bh = c_entry.get("q_bh")
                sup_swp = bool(q_bh is not None and float(q_bh) <= float(macros["FdrLevel"]))
            else:
                lo_swp, hi_swp = float(min(swp_seeds)), float(max(swp_seeds))
                sup_swp = False

            draw_grouped_bar(
                ax,
                float(xc[ci] + off),
                m_swp,
                lo_swp,
                hi_swp,
                width=bw,
                fill_hex=fill_hex,
                edge_hex=edge_hex,
                supported=sup_swp,
                hatch="////",
                white_fill=True,
            )

        ax.set_xticks(xc)
        ax.set_xticklabels([c[4] for c in c_specs], fontsize=6.7)
        ax.set_xlim(-0.56, 3.56)
        ax.set_ylim(-3.25, 3.40)
        ax.set_yticks([-2, 0, 2])
        if idx == 0:
            ax.set_ylabel("Paired diff. (pp)", fontsize=7.5, labelpad=2.0)
        else:
            ax.set_yticklabels([])

        pos = ax.get_position()
        fig.text(
            0.5 * (pos.x0 + pos.x1),
            0.03,
            sub_lbl,
            fontsize=7.5,
            fontweight="normal",
            color=INK,
            ha="center",
            va="bottom",
        )

    leg_handles = [
        make_legend_patch("#CBD5E1", "#4B5563", "Native"),
        make_legend_patch("#FFFFFF", "#4B5563", "Swapped", hatch="////", white_fill=True),
        make_legend_patch("#CBD5E1", "#4B5563", "Unresolved", supported=False),
    ]
    fig.legend(
        handles=leg_handles,
        loc="upper center",
        bbox_to_anchor=(0.54, 1.01),
        ncol=3,
        frameon=False,
        fontsize=6.9,
        handlelength=1.25,
        handleheight=0.78,
        handletextpad=0.32,
        columnspacing=0.95,
    )

    save_pdf(fig, "fig_recipe_swap.pdf")


# ==============================================================================
# FIGURE 5: Class-Prior Identity & Shape (Single-column 3.3 in)
# ==============================================================================
def render_fig5_prior(data: dict) -> None:
    primary = data["prior"]["primary"]
    macros = data["macros"]
    fdr = float(macros["FdrLevel"])
    margin = float(macros["MarginPP"])

    by_key: dict[tuple[str, str], dict] = {}
    for row in primary:
        kind = "Identity" if row["right"] == "ClassMeanPerm" else "Shape"
        by_key[row["dataset"], kind] = row

    fig = plt.figure(figsize=(3.3, 1.18))

    # --- Top compact frameless schematic strip: ClassMean -> Perm -> Flat ---
    ax_top = fig.add_axes([0.04, 0.775, 0.94, 0.215])
    ax_top.set_xlim(0.0, 10.0)
    ax_top.set_ylim(0.0, 1.35)
    ax_top.axis("off")

    def draw_mini_dist(x0: float, heights: list[float], name: str) -> None:
        bw_s = 0.22
        gap_s = 0.05
        y0 = 0.14
        for idx_b, h in enumerate(heights):
            is_target = idx_b == 0
            fc = "#262626" if is_target else "#B8C0CC"
            ec = "#1A1A1A" if is_target else "#5B6472"
            ax_top.add_patch(
                Rectangle(
                    (x0 + idx_b * (bw_s + gap_s), y0),
                    bw_s,
                    h,
                    facecolor=fc,
                    edgecolor=ec,
                    linewidth=0.45,
                )
            )
        span = 5 * bw_s + 4 * gap_s
        ax_top.plot([x0 - 0.05, x0 + span + 0.05], [y0, y0], color=FRAME, linewidth=0.55)
        ax_top.text(
            x0 + 0.5 * bw_s,
            0.0,
            "$y$",
            fontsize=6.2,
            color=INK,
            ha="center",
            va="bottom",
        )
        ax_top.text(
            x0 + 0.5 * span,
            0.96,
            name,
            fontsize=6.6,
            fontweight="normal",
            color=INK,
            ha="center",
            va="bottom",
        )

    # Non-target mass conserved: 0.44 + 0.26 + 0.14 + 0.06 = 0.90 = 4 * 0.225
    draw_mini_dist(0.25, [0.74, 0.44, 0.26, 0.14, 0.06], "ClassMean")
    ax_top.add_patch(
        FancyArrowPatch(
            (1.75, 0.46),
            (3.98, 0.46),
            arrowstyle="-|>",
            mutation_scale=5.5,
            linewidth=0.55,
            color=FRAME,
        )
    )
    ax_top.text(2.86, 0.55, "permute $c\\neq y$", fontsize=6.1, color=INK, ha="center", va="bottom")

    draw_mini_dist(4.15, [0.74, 0.14, 0.44, 0.06, 0.26], "Perm")
    ax_top.add_patch(
        FancyArrowPatch(
            (5.65, 0.46),
            (8.18, 0.46),
            arrowstyle="-|>",
            mutation_scale=5.5,
            linewidth=0.55,
            color=FRAME,
        )
    )
    ax_top.text(6.92, 0.55, "flatten non-target", fontsize=6.1, color=INK, ha="center", va="bottom")

    draw_mini_dist(8.35, [0.74, 0.225, 0.225, 0.225, 0.225], "Flat")

    # --- Single-row frameless legend explicitly stating color = contrast type ---
    leg_handles = [
        make_legend_patch(*PRIOR_COLORS["Identity"], "Identity (ClassMean \u2212 Perm)"),
        make_legend_patch(*PRIOR_COLORS["Shape"], "Shape (Perm \u2212 Flat)"),
    ]
    fig.legend(
        handles=leg_handles,
        loc="upper center",
        bbox_to_anchor=(0.54, 0.775),
        ncol=2,
        frameon=False,
        fontsize=6.6,
        handlelength=1.15,
        handleheight=0.75,
        handletextpad=0.30,
        columnspacing=0.80,
    )

    # --- Main grouped bar chart ---
    ax = fig.add_axes([0.135, 0.155, 0.855, 0.475])
    apply_frame(ax, ygrid=True, zero_line=True)

    # Unlabeled very light gray +/-0.5 pp practical equivalence band
    ax.axhspan(-margin, margin, facecolor="#ECEFF3", edgecolor="none", zorder=1)

    datasets = [("cub", "CUB"), ("aircraft", "Aircraft"), ("cars", "Cars")]
    xd = np.arange(len(datasets), dtype=float)
    bw = 0.28
    off = 0.165

    for i, (ds, _) in enumerate(datasets):
        for kind, dx in (("Identity", -off), ("Shape", +off)):
            row = by_key[ds, kind]
            m = float(row["mean_pp"])
            lo95, hi95 = (float(v) for v in row["ci95_pp"])
            sup = float(row["q_bh"]) <= fdr
            fill_hex, edge_hex = PRIOR_COLORS[kind]
            draw_grouped_bar(
                ax,
                float(xd[i] + dx),
                m,
                lo95,
                hi95,
                width=bw,
                fill_hex=fill_hex,
                edge_hex=edge_hex,
                supported=sup,
            )

    ax.set_xticks(xd)
    ax.set_xticklabels([d[1] for d in datasets], fontsize=7.0)
    ax.set_xlim(-0.56, 2.56)
    ax.set_ylim(-1.95, 2.05)
    ax.set_yticks([-2, -1, 0, 1, 2])
    ax.set_ylabel("Paired diff. (pp)", fontsize=7.5, labelpad=2.0)

    save_pdf(fig, "fig_prior.pdf")


def main() -> None:
    data = load_all_data()
    with mpl.rc_context(STYLE):
        render_fig2_replay_bn(data)
        render_fig3_mechanism_ci(data)
        render_fig4_recipe_swap(data)
        render_fig5_prior(data)


if __name__ == "__main__":
    main()
