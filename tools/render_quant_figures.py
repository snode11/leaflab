"""Render RAVD Figures 2-5 (v3) in IJCAI small-multiple grouped bar-chart style.

Visual grammar aligned with IJCAI-25/26 reference papers (Graph-Contrastive Fig. 2,
AriGraph Fig. 3/4, POLO Fig. 6/7, TSCNet Fig. 2/8, HyperXRec Fig. 5, Robot-BT Fig. 3):
  - Exact typeset figure widths: single-column 3.3 in, double-column 7.0 in.
  - Times serif typography at final 1:1 scale: ticks 7.0 pt, axis labels/titles 7.5 pt,
    regular weight throughout (no bold titles, sub-captions, or callouts).
  - Four-sided 0.6 pt closed frames, light horizontal y-gridlines, thin solid y = 0 line.
  - Soft pastel fills with darker same-hue 0.6 pt edges; diagonal hatching ('////') for
    the secondary factor instead of a second color palette.
  - Global support encoding (Figs. 3 and 5): solid fill + solid border for statistically
    supported contrasts; 35% fill opacity + dashed border for unresolved contrasts.
  - Fig. 4 is a cell grid grouped by shared local temperature: shading encodes the mean
    paired difference, a dashed inner border marks unresolved or descriptive cells, and a
    solid frame marks each dataset's native recipe.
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
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Polygon, Rectangle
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
# FIGURE 2: Crop-Replay BN States (Single-column 3.31 in, LP-FT + Student mechanism + table)
# ==============================================================================
def _fig2_rbox(
    ax: plt.Axes,
    x0: float,
    y0: float,
    w: float,
    h: float,
    *,
    fc: str = "white",
    ec: str = INK,
    lw: float = 0.6,
    r: float = 0.55,
    ls: str | tuple = "-",
    zorder: float = 3,
) -> FancyBboxPatch:
    p = FancyBboxPatch(
        (x0, y0),
        w,
        h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc=fc,
        ec=ec,
        lw=lw,
        ls=ls,
        zorder=zorder,
    )
    ax.add_patch(p)
    return p


def _fig2_bn_pill(
    ax: plt.Axes,
    x_center: float,
    y_center: float,
    w: float,
    h: float,
    frac_whole: float,
    *,
    whole_c: str,
    crop_c: str,
    crop_ec: str,
    outline: str = INK,
    lw: float = 0.7,
    zorder: float = 5,
) -> None:
    x0, y0 = x_center - w / 2.0, y_center - h / 2.0
    clip_box = FancyBboxPatch(
        (x0, y0),
        w,
        h,
        boxstyle="round,pad=0,rounding_size=0.62",
        fc="none",
        ec="none",
        zorder=zorder,
    )
    ax.add_patch(clip_box)

    if frac_whole > 0.0:
        rw = Rectangle((x0, y0), w * frac_whole, h, fc=whole_c, ec="none", zorder=zorder)
        ax.add_patch(rw)
        rw.set_clip_path(clip_box)

    if frac_whole < 1.0:
        rc = Rectangle(
            (x0 + w * frac_whole, y0),
            w * (1.0 - frac_whole),
            h,
            fc=crop_c,
            ec=crop_ec,
            lw=0.0,
            hatch="////",
            zorder=zorder,
        )
        ax.add_patch(rc)
        rc.set_clip_path(clip_box)
        if 0.0 < frac_whole < 1.0:
            ax.plot(
                [x0 + w * frac_whole, x0 + w * frac_whole],
                [y0, y0 + h],
                color="white",
                lw=0.65,
                zorder=zorder + 0.3,
            )

    border = FancyBboxPatch(
        (x0, y0),
        w,
        h,
        boxstyle="round,pad=0,rounding_size=0.62",
        fc="none",
        ec=outline,
        lw=lw,
        zorder=zorder + 0.5,
    )
    ax.add_patch(border)


def _fig2_arrow(
    ax: plt.Axes,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    color: str,
    ls: str | tuple = "-",
    lw: float = 0.68,
    scale: float = 4.8,
    zorder: float = 2.6,
) -> None:
    ax.add_patch(
        FancyArrowPatch(
            (x0, y0),
            (x1, y1),
            arrowstyle="-|>",
            mutation_scale=scale,
            color=color,
            lw=lw,
            ls=ls,
            shrinkA=0.0,
            shrinkB=0.0,
            zorder=zorder,
        )
    )


def _fig2_whole_icon(ax: plt.Axes, x_center: float, y_center: float, whole_c: str, s: float = 2.55) -> None:
    x0, y0 = x_center - s / 2.0, y_center - s / 2.0
    _fig2_rbox(ax, x0, y0, s, s, fc=whole_c, ec="#0F172A", lw=0.45, r=0.32, zorder=3)
    pad = 0.38
    ax.add_patch(
        Rectangle(
            (x0 + pad, y0 + pad),
            s - 2 * pad,
            s - 2 * pad,
            fc="none",
            ec="white",
            lw=0.35,
            alpha=0.68,
            zorder=3.5,
        )
    )


def _fig2_crops_icon(ax: plt.Axes, x_left: float, y_center: float, crop_c: str, crop_ec: str) -> float:
    cell, step = 0.80, 0.96
    grid_w = 2 * step + cell
    y_top = y_center + grid_w / 2.0
    for i in range(3):
        for j in range(3):
            ax.add_patch(
                Rectangle(
                    (x_left + step * i, y_top - cell - step * j),
                    cell,
                    cell,
                    fc=crop_c,
                    ec=crop_ec,
                    lw=0.28,
                    zorder=3,
                )
            )
    return x_left + grid_w / 2.0


def render_fig2_replay_bn(data: dict) -> None:
    s2_arms = data["s2_arms"]
    effects = data["effects"]

    ink = "#0F172A"
    sub = "#475569"
    grey = "#78828E"
    frozen_fill = "#F1F5F9"
    frozen_edge = "#94A3B8"
    whole_c = "#2B5B94"
    crop_c = "#F5A94C"
    crop_ec = "#B86B11"
    lblue = "#DCEBFA"
    red_c = "#F49795"
    cell_edge = "#94A3B8"

    rows = []
    for ds_key, label, eff_key in (
        ("cub", "CUB", "CubRecal"),
        ("aircraft", "Aircraft", "AirRecal"),
    ):
        g = float(s2_arms["Stage1", ds_key, "G_modern", "recal"]["mean"]["macro_recall_pct"])
        s = float(s2_arms["W4", ds_key, "train_update", "raw"]["mean"]["macro_recall_pct"])
        r = float(s2_arms["W4", ds_key, "train_update", "recal"]["mean"]["macro_recall_pct"])
        rep = float(s2_arms["Stage1", ds_key, "Replay_bn", "raw"]["mean"]["macro_recall_pct"])
        diff_mean, diff_lo, diff_hi, supported, _, _ = effects[eff_key]
        rows.append(
            {
                "label": label,
                "G": g,
                "saved": s,
                "recal": r,
                "replay_bn": rep,
                "recal_diff": float(diff_mean),
                "recal_lo": float(diff_lo),
                "recal_hi": float(diff_hi),
                "recal_supported": bool(supported),
            }
        )

    col_w, fig_h = 3.31, 1.23
    h_units = fig_h / col_w * 100.0
    x0 = 14.2
    cw = (99.5 - x0) / 4.0
    cxs = [x0 + cw * (i + 0.5) for i in range(4)]
    rail_x = x0 - 1.35

    with mpl.rc_context({"hatch.linewidth": 0.45}):
        fig = plt.figure(figsize=(col_w, fig_h))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 100)
        ax.set_ylim(0, h_units)
        ax.axis("off")

        fs_head = 6.80
        fs_subhead = 5.70
        fs_num = 6.80

        y_title1 = h_units - 0.35
        y_title2 = h_units - 2.85
        y_buf = h_units - 6.95
        y_cnn = y_buf - 5.05
        y_img = y_cnn - 4.90
        y_sub = y_img - 2.50
        t_top = y_sub - 1.75
        row_h = 5.05

        headers = [
            ("(a) $G$", "(single pass)"),
            ("(b) Train-BN", "(saved)"),
            ("(c) Train-BN", "(recal.)"),
            ("(d) Replay$_{\\mathrm{bn}}$", "(whole buffer)"),
        ]
        for x, (h1, h2) in zip(cxs, headers):
            ax.text(x, y_title1, h1, ha="center", va="top", fontsize=fs_head, fontweight="bold", color=ink)
            ax.text(x, y_title2, h2, ha="center", va="top", fontsize=fs_subhead, color=sub)

        # Top-left domain legend card
        leg_w, leg_h = 12.3, 4.15
        leg_x0 = rail_x - leg_w
        leg_y0 = y_title2 - 1.30
        _fig2_rbox(ax, leg_x0, leg_y0, leg_w, leg_h, fc="#F8FAFC", ec="#CBD5E1", lw=0.45, r=0.58, zorder=2)
        kx = leg_x0 + 0.85
        ky1, ky2 = leg_y0 + 3.00, leg_y0 + 1.12
        ax.add_patch(Rectangle((kx, ky1 - 0.70), 1.40, 1.40, fc=whole_c, ec=ink, lw=0.38, zorder=4))
        ax.text(kx + 1.98, ky1, "whole", ha="left", va="center", fontsize=5.20, color=ink)
        ax.add_patch(Rectangle((kx, ky2 - 0.70), 1.40, 1.40, fc=crop_c, ec=crop_ec, lw=0.38, hatch="////", zorder=4))
        ax.text(kx + 1.98, ky2, "9 crops", ha="left", va="center", fontsize=5.20, color=ink)

        # Left margin labels with explicit two-line vertical spacing (avoids STIX hat collision)
        ax.text(rail_x, y_buf + 0.95, "Eval BN", ha="right", va="center", fontsize=5.55, color=ink)
        ax.text(rail_x, y_buf - 1.45, "$\\hat{\\mu},\\hat{\\sigma}$", ha="right", va="center", fontsize=5.55, color=ink)
        ax.text(rail_x, y_cnn + 0.85, "Student", ha="right", va="center", fontsize=5.6, color=ink)
        ax.text(rail_x, y_cnn - 1.05, "$\\theta, h$", ha="right", va="center", fontsize=5.6, color=ink)
        ax.text(rail_x, y_img, "Passes", ha="right", va="center", fontsize=5.7, color=ink)

        subs = [
            "1 whole pass",
            "1 whole + 9 crops",
            "recal. on whole",
            "1 whole + 9 crops",
        ]

        wb, wt, ch = 13.6, 9.6, 2.85
        for i, cx in enumerate(cxs):
            frozen = i == 2
            ec = frozen_edge if frozen else "#334155"
            fc_cnn = frozen_fill if frozen else "#EEF2F6"
            ls_cnn: str | tuple = (0, (2.3, 1.4)) if frozen else "-"

            y_bot = y_cnn - ch / 2.0
            y_top = y_cnn + ch / 2.0
            trap = Polygon(
                [
                    (cx - wb / 2.0, y_bot),
                    (cx + wb / 2.0, y_bot),
                    (cx + wt / 2.0, y_top),
                    (cx - wt / 2.0, y_top),
                ],
                closed=True,
                facecolor=fc_cnn,
                edgecolor=ec,
                linewidth=0.68,
                linestyle=ls_cnn,
                zorder=3,
            )
            ax.add_patch(trap)
            ax.text(
                cx,
                y_cnn - 0.05,
                "frozen $\\theta$" if frozen else "MNv3-L $\\theta$",
                ha="center",
                va="center",
                fontsize=5.2,
                color=grey if frozen else ink,
                zorder=4,
            )

            s = 2.32
            y_in_start = y_img + s / 2.0 + 0.18
            y_in_end = y_bot - 0.12
            if i in (0, 2):
                _fig2_whole_icon(ax, cx, y_img, whole_c, s)
                _fig2_arrow(ax, cx, y_in_start, cx, y_in_end, color=whole_c, lw=0.72, scale=4.8)
            else:
                xw = cx - 2.8
                _fig2_whole_icon(ax, xw, y_img, whole_c, s)
                xc_mid = _fig2_crops_icon(ax, cx + 0.45, y_img, crop_c, crop_ec)
                _fig2_arrow(ax, xw, y_in_start, cx - 1.7, y_in_end, color=whole_c, lw=0.68, scale=4.6)
                _fig2_arrow(ax, xc_mid, y_in_start, cx + 1.7, y_in_end, color=crop_ec, lw=0.68, scale=4.6)

            y_buf_bot = y_buf - 1.0 - 0.15
            if i == 0:
                _fig2_arrow(ax, cx, y_top + 0.12, cx, y_buf_bot, color=whole_c, lw=0.72, scale=4.6)
            elif i == 1:
                _fig2_arrow(ax, cx - 1.8, y_top + 0.12, cx - 3.6, y_buf_bot, color=whole_c, lw=0.68, scale=4.4)
                _fig2_arrow(ax, cx + 1.8, y_top + 0.12, cx + 1.8, y_buf_bot, color=crop_ec, lw=0.68, scale=4.4)
            elif i == 2:
                _fig2_arrow(ax, cx, y_top + 0.12, cx, y_buf_bot, color=whole_c, lw=0.78, scale=4.8)
            else:
                _fig2_arrow(ax, cx - 2.1, y_top + 0.12, cx - 2.1, y_buf_bot, color=whole_c, lw=0.72, scale=4.6)
                x_blk = cx + 1.55
                y_mid_blk = 0.5 * (y_top + y_buf_bot) + 0.18
                ax.plot(
                    [x_blk, x_blk],
                    [y_top + 0.14, y_mid_blk],
                    color=crop_ec,
                    lw=0.65,
                    ls=(0, (1.6, 1.0)),
                    zorder=3,
                )
                d_x = 0.56
                ax.plot(
                    [x_blk - d_x, x_blk + d_x],
                    [y_mid_blk - d_x, y_mid_blk + d_x],
                    color="#C0392B",
                    lw=0.85,
                    zorder=5,
                )
                ax.plot(
                    [x_blk - d_x, x_blk + d_x],
                    [y_mid_blk + d_x, y_mid_blk - d_x],
                    color="#C0392B",
                    lw=0.85,
                    zorder=5,
                )
                ax.text(
                    x_blk + 0.85,
                    y_mid_blk - 0.04,
                    "no save",
                    ha="left",
                    va="center",
                    fontsize=4.7,
                    color=crop_ec,
                )

            ax.text(
                cx,
                y_sub,
                subs[i],
                ha="center",
                va="center",
                fontsize=5.45,
                color=whole_c if i == 2 else ink,
            )

        bh = 1.85
        _fig2_bn_pill(ax, cxs[0], y_buf, 12.2, bh, 1.0, whole_c=whole_c, crop_c=crop_c, crop_ec=crop_ec)
        _fig2_bn_pill(ax, cxs[1], y_buf, 12.2, bh, 0.11, whole_c=whole_c, crop_c=crop_c, crop_ec=crop_ec)
        _fig2_bn_pill(
            ax, cxs[2], y_buf, 12.2, bh, 1.0, whole_c=whole_c, crop_c=crop_c, crop_ec=crop_ec, outline=ink, lw=0.95
        )
        _fig2_bn_pill(ax, cxs[3], y_buf, 12.2, bh, 1.0, whole_c=whole_c, crop_c=crop_c, crop_ec=crop_ec)

        w_xa, w_xb = cxs[1] + wb / 2.0 - 0.5, cxs[2] - wb / 2.0 + 0.5
        _fig2_arrow(ax, w_xa, y_cnn, w_xb, y_cnn, color=grey, lw=0.72, ls=(0, (2.6, 1.6)), scale=5.0, zorder=6)
        ax.text(
            0.5 * (w_xa + w_xb),
            y_cnn + 0.82,
            "copy $\\theta$",
            ha="center",
            va="bottom",
            fontsize=5.15,
            color=grey,
            zorder=6,
        )

        x_border_bc = x0 + 2 * cw
        for k, d in enumerate(rows):
            y1 = t_top - k * row_h
            y0 = y1 - row_h
            ym = 0.5 * (y0 + y1)
            ax.text(rail_x, ym, d["label"], ha="right", va="center", fontsize=fs_head, fontweight="bold", color=ink)

            vals = [d["G"], d["saved"], d["recal"], d["replay_bn"]]
            for j, v in enumerate(vals):
                x = x0 + j * cw
                fill = "white" if j == 0 else (red_c if v < d["G"] else lblue)
                ax.add_patch(Rectangle((x, y0), cw, row_h, fc=fill, ec=cell_edge, lw=0.55, zorder=1))
                dx = -1.95 if j == 1 else (1.95 if j == 2 else 0.0)
                ax.text(
                    x + cw / 2.0 + dx,
                    ym,
                    f"{v:.2f}%",
                    ha="center",
                    va="center",
                    fontsize=fs_num,
                    color=ink,
                    zorder=2,
                )

            diff_str = fmt_signed(d["recal_diff"], 2)
            ci_str = f"[{fmt_signed(d['recal_lo'], 2)}, {fmt_signed(d['recal_hi'], 2)}]"
            pw, ph = 10.6, 4.15
            is_sup = d["recal_supported"]
            pill = FancyBboxPatch(
                (x_border_bc - pw / 2.0, ym - ph / 2.0),
                pw,
                ph,
                boxstyle="round,pad=0,rounding_size=0.75",
                fc="white",
                ec=whole_c if is_sup else cell_edge,
                lw=0.7 if is_sup else 0.5,
                zorder=4,
            )
            ax.add_patch(pill)
            ax.text(
                x_border_bc,
                ym - 1.02,
                ci_str,
                ha="center",
                va="center",
                fontsize=4.15,
                color=whole_c if is_sup else sub,
                zorder=5,
            )
            ax.text(
                x_border_bc,
                ym + 0.86,
                f"$\\rightarrow\\!${diff_str}",
                ha="center",
                va="center",
                fontsize=4.95,
                fontweight="bold" if is_sup else "normal",
                color=whole_c if is_sup else sub,
                zorder=5,
            )

        yb = t_top - 2 * row_h
        ax.text(
            x0 + 2 * cw,
            yb - 0.95,
            "Test MR (%, 5 seeds; red/blue: below/above $G$; pill: paired recal. shift, pp, 95% CI)",
            ha="center",
            va="top",
            fontsize=5.30,
            color=sub,
        )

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
# FIGURE 4: Native vs. Swapped Regional Recipes (Single-column 3.375 in, cell grid)
# ==============================================================================
SWAP_CMAP = mcolors.LinearSegmentedColormap.from_list(
    "swap_gray_blue", ["#F4F4F2", "#E3E7EB", "#B7C6D3", "#7F9AB1", "#4F6F8C"]
)
SWAP_MUTED = "#6B7280"


def _arm_recall_means(jobs: list, group: str, ds: str) -> dict[str, float]:
    """Mean test macro recall (%) per arm, read at each job's selected state."""
    out: dict[str, list[float]] = {}
    for j in jobs:
        if j["group"] == group and j["dataset"] == ds:
            out.setdefault(j["arm"], []).append(
                float(j["test_states"][j["selection_source"]]["macro_recall_pct"])
            )
    return {arm: float(np.mean(v)) for arm, v in out.items()}


def render_fig4_recipe_swap(data: dict) -> None:
    """Cell grid grouped by shared local temperature.

    Each panel holds one temperature and two dataset columns (one native recipe,
    one swapped). Cells give the mean paired difference; differences from G also
    give the arm's absolute macro recall. Shading encodes the difference on one
    scale for both panels. Cells without a supported inference (unresolved native
    contrasts, descriptive swapped contrasts) get a dashed inner border, matching
    the unresolved encoding of Figures 3 and 5.
    """
    swap_rows = data["swap_rows"]
    effects = data["effects"]
    s2 = data["s2"]
    s2_contrasts = data["s2_contrasts"]
    macros = data["macros"]
    fdr = float(macros["FdrLevel"])

    rows = [  # (swap_rows key, effects suffix, label, arm vs G or None, Stage 2 arms)
        ("R-G", "Net", "$R-G$", "RegKL", None),
        ("V-G", "Mismatch", "$V-G$", "VFixed", None),
        ("D-G", "Borrow", "$D-G$", "Donor", None),
        ("R-D", "Local", "$R-D$", None, ("RegKL", "Donor")),
    ]
    pref = {"cub": "Cub", "aircraft": "Air"}
    name = {"cub": "CUB", "aircraft": "Aircraft"}
    lam_key = {"native": "NativeLambda", "swap": "SwapLambda"}
    tau = {
        (ds, "native"): float(data["decomp_ca"][ds]["tau"]["mean"]) for ds in pref
    } | {(ds, "swap"): float(swap_rows[ds, "swap_tau"]) for ds in pref}
    g_abs = {
        ds: _arm_recall_means(s2["stage1_reference_jobs"], "Stage1", ds)["G_modern"]
        for ds in pref
    }

    # Panels pair the two columns that share a local temperature.
    panels = [
        (("cub", "native"), ("aircraft", "swap")),
        (("cub", "swap"), ("aircraft", "native")),
    ]
    for cols in panels:
        if len({f"{tau[c]:.2f}" for c in cols}) != 1:
            raise ValueError(f"Recipe-swap panel columns do not share a temperature: {cols}")

    cells: dict[tuple[str, str, str], tuple[float, bool]] = {}
    for ds in pref:
        for recipe in ("native", "swap"):
            for key, suf, _, _, s2_arms in rows:
                mean = float(np.mean(list(swap_rows[ds, recipe][key].values())))
                if recipe == "native":
                    supported = bool(effects[pref[ds] + suf][3])
                else:
                    entry = s2_contrasts.get(("W2", ds, *s2_arms, "paired")) if s2_arms else None
                    q = None if entry is None else entry.get("q_bh")
                    supported = q is not None and float(q) <= fdr
                cells[ds, recipe, key] = (mean, supported)

    vmax = float(np.ceil(max(abs(m) for m, _ in cells.values()) * 2.0) / 2.0)
    norm = mcolors.Normalize(vmin=-vmax, vmax=vmax)

    row_h, gap_r = 0.18, 0.22  # inches per row; gap before R-D in row units
    n_units = len(rows) + gap_r
    grid_h = row_h * n_units
    x_label, panel_w, panel_gap, bottom = 0.32, 1.30, 0.06, 0.02
    head = {"lam": 0.025, "name": 0.135, "rule": 0.255, "tau": 0.27}  # inches above the grid
    fig_w, fig_h = 3.375, bottom + grid_h + head["tau"] + 0.11
    fig = plt.figure(figsize=(fig_w, fig_h))
    y_of = [0.0, 1.0, 2.0, 3.0 + gap_r]

    def above(inches: float) -> float:
        return -inches / row_h

    for k, cols in enumerate(panels):
        x0 = x_label + k * (panel_w + panel_gap)
        ax = fig.add_axes((x0 / fig_w, bottom / fig_h, panel_w / fig_w, grid_h / fig_h))
        ax.set_xlim(0, 2)
        ax.set_ylim(n_units, 0)
        ax.axis("off")
        for j, (ds, recipe) in enumerate(cols):
            native = recipe == "native"
            for i, (key, _, label, arm, _) in enumerate(rows):
                mean, supported = cells[ds, recipe, key]
                y = y_of[i]
                shade = norm(mean)
                ax.add_patch(Rectangle((j, y), 1, 1, fc=SWAP_CMAP(shade), ec="white", lw=1.2))
                if not supported:
                    ax.add_patch(Rectangle(
                        (j + 0.035, y + 0.10), 0.93, 0.80, fill=False,
                        ec=SWAP_MUTED, lw=0.5, ls=DASH_PATTERN,
                    ))
                dark = shade > 0.72
                fg = "white" if dark else INK
                sub = "white" if dark else SWAP_MUTED
                if arm is None:
                    ax.text(j + 0.5, y + 0.53, fmt_signed(mean), ha="center", va="center",
                            fontsize=7.0, color=fg)
                else:
                    ax.text(j + 0.50, y + 0.53, fmt_signed(mean), ha="right", va="center",
                            fontsize=7.0, color=fg)
                    ax.text(j + 0.57, y + 0.55, f"{g_abs[ds] + mean:.2f}", ha="left",
                            va="center", fontsize=6.0, color=sub)
                if k == 0 and j == 0:
                    ax.text(-0.06, y + 0.5, label, ha="right", va="center", fontsize=7.0)
            if native:
                ax.add_patch(Rectangle((j + 0.012, 0.02), 0.976, n_units - 0.04,
                                       fill=False, ec=FRAME, lw=0.8, zorder=5))
            lam = float(macros[pref[ds] + lam_key[recipe]])
            ax.text(j + 0.5, above(head["lam"]),
                    f"{'native' if native else 'swapped'}, $\\lambda$ = {lam:.2f}",
                    ha="center", va="bottom", fontsize=6.0, color=SWAP_MUTED)
            ax.text(j + 0.5, above(head["name"]), name[ds], ha="center", va="bottom",
                    fontsize=7.0, color=INK if native else SWAP_MUTED)
        ax.text(1.0, above(head["tau"]), f"$\\tau \\approx$ {tau[cols[0]]:.2f}",
                ha="center", va="bottom", fontsize=7.0, color=INK)
        ax.plot([0.04, 1.96], [above(head["rule"])] * 2, color=FRAME, lw=0.5, clip_on=False)

    cb_x = x_label + 2 * panel_w + panel_gap + 0.09
    cax = fig.add_axes((cb_x / fig_w, (bottom + 0.06) / fig_h, 0.055 / fig_w, (grid_h - 0.12) / fig_h))
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=SWAP_CMAP), cax=cax)
    cb.outline.set_visible(False)
    ticks = [-int(vmax), 0, int(vmax)]
    cb.set_ticks(ticks)
    cb.set_ticklabels([fmt_signed(t, 0) if t else "0" for t in ticks])
    cb.ax.tick_params(labelsize=6.0, length=1.8, width=0.4, pad=1.2)
    cax.text(0.5, 1.06, "pp", transform=cax.transAxes, ha="center", va="bottom", fontsize=6.0)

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
