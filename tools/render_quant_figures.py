"""Render RAVD Figures 2-4 at their typeset widths in the IJCAI reference-paper style.

Shared visual grammar:
  - Main figures use a 3.375 in column or a 7.0 in text block.
  - Times serif typography: ticks and cell text 7.0 pt, titles and headers 7.5 pt, regular weight
    except the Fig. 4 temperature headers and own-recipe dataset names.
  - Axis-based panels use four-sided 0.6 pt closed frames, light horizontal y-gridlines and a thin
    solid y = 0 line; pastel fills with darker same-hue 0.6 pt edges; diagonal hatching for a
    secondary factor.
  - Fig. 3 is an axis-free equation chain, (R-V) + (V-G) = R-G = (R-D) + (D-G) with M-G set apart:
    each tile gives the mean paired difference and its 95% interval; supported contrasts use the
    Table 1 shading (gainblue/lossred tint scaled by |effect|), unresolved ones are white with a
    dashed border and gray text.
  - Fig. 4 is an absolute-recall grid grouped by shared local temperature (rows R, V, D): each
    cell gives macro recall and the gain over G, filled with the same Table 1 tint scale (one
    colorbar); a dashed inner border marks unresolved or descriptive cells, a solid frame and a
    bold dataset name mark each dataset's own recipe, and the Aircraft-minus-CUB difference in
    D-G at that temperature is printed under each panel.
  - Fig. 5 support encoding: solid fill + solid border for supported contrasts; 35% fill opacity +
    dashed border for unresolved contrasts.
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


# Contrast-type palette for Figure 5 (explicitly documented in Fig. 5 legend)
PRIOR_COLORS: dict[str, tuple[str, str]] = {
    "Identity": ("#9DC3E6", "#3E6FA8"),
    "Shape": ("#F2A7A0", "#B5524A"),
}

INK = "#1A1A1A"
UNRES_HEX = "#5C646E"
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
    by_losses = gt.table1_by_losses(effects, gt.by_adjust(s2))
    s2_contrasts, s2_arms = gt._index_s2(s2)
    pn_text = PAPER_NUMBERS.read_text(encoding="utf-8")
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^}]+)\}", pn_text))
    return {
        "s1": s1,
        "s2": s2,
        "prior": prior,
        "decomp_ca": decomp_ca,
        "effects": effects,
        "by_losses": by_losses,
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
    grey = "#536170"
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

    col_w, fig_h = 3.375, 1.325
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

        fs_head = 7.0
        fs_subhead = 6.1
        fs_num = 6.80

        y_title1 = h_units - 0.35
        y_title2 = h_units - 3.45
        y_buf = h_units - 8.05
        y_cnn = y_buf - 5.75
        y_img = y_cnn - 5.15
        y_sub = y_img - 2.85
        t_top = y_sub - 2.05
        row_h = 6.0

        headers = [
            ("(a) $G$", "(single pass)"),
            ("(b) Train-BN", "(saved)"),
            ("(c) Train-BN", "(recal.)"),
            (("(d) Replay", "bn"), "(whole buffer)"),
        ]
        renderer = fig.canvas.get_renderer()
        to_data = ax.transData.inverted()
        pt = 100.0 / (col_w * 72.0)  # data units per point (axes span the full figure)
        for x, (h1, h2) in zip(cxs, headers):
            if isinstance(h1, tuple):
                # Mathtext would shrink the subscript to 70% of the title size (4.9 pt), so the
                # subscript is set as separate text at the 6.1 pt minimum and the title keeps fs_head.
                main, script = h1
                t_main = ax.text(0, y_title1, main, ha="left", va="top", fontsize=fs_head,
                                 fontweight="bold", color=ink)
                (bx0, _), (bx1, _) = to_data.transform(t_main.get_window_extent(renderer).get_points())
                probe = ax.text(0, 0, main, ha="left", va="baseline", fontsize=fs_head, fontweight="bold")
                ascent = to_data.transform(probe.get_window_extent(renderer).get_points())[1][1]
                probe.remove()
                t_sub = ax.text(0, y_title1 - ascent - 0.22 * fs_head * pt, script, ha="left",
                                va="baseline", fontsize=fs_subhead, fontweight="bold", color=ink)
                (sx0, _), (sx1, _) = to_data.transform(t_sub.get_window_extent(renderer).get_points())
                gap = 0.15 * pt
                left = x - (bx1 - bx0 + gap + sx1 - sx0) / 2.0
                t_main.set_x(left)
                t_sub.set_x(left + bx1 - bx0 + gap)
            else:
                ax.text(x, y_title1, h1, ha="center", va="top", fontsize=fs_head, fontweight="bold",
                        color=ink)
            ax.text(x, y_title2, h2, ha="center", va="top", fontsize=fs_subhead, color=sub)

        # Top-left domain legend card
        leg_w, leg_h = 12.3, 5.6
        leg_x0 = rail_x - leg_w
        leg_y0 = y_title2 - 2.40
        _fig2_rbox(ax, leg_x0, leg_y0, leg_w, leg_h, fc="#F8FAFC", ec="#CBD5E1", lw=0.45, r=0.58, zorder=2)
        kx = leg_x0 + 0.85
        ky1, ky2 = leg_y0 + 4.10, leg_y0 + 1.55
        ax.add_patch(Rectangle((kx, ky1 - 0.70), 1.40, 1.40, fc=whole_c, ec=ink, lw=0.38, zorder=4))
        ax.text(kx + 1.98, ky1, "whole", ha="left", va="center", fontsize=6.1, color=ink)
        ax.add_patch(Rectangle((kx, ky2 - 0.70), 1.40, 1.40, fc=crop_c, ec=crop_ec, lw=0.38, hatch="////", zorder=4))
        ax.text(kx + 1.98, ky2, "9 crops", ha="left", va="center", fontsize=6.1, color=ink)

        # Left margin labels with explicit two-line vertical spacing (avoids STIX hat collision)
        ax.text(rail_x, y_buf + 0.95, "Eval BN", ha="right", va="center", fontsize=6.1, color=ink)
        ax.text(rail_x, y_buf - 1.45, "$\\hat{\\mu},\\hat{\\sigma}$", ha="right", va="center", fontsize=6.1, color=ink)
        ax.text(rail_x, y_cnn + 0.85, "Student", ha="right", va="center", fontsize=6.1, color=ink)
        ax.text(rail_x, y_cnn - 1.48, "$\\theta, h$", ha="right", va="center", fontsize=6.1, color=ink)
        ax.text(rail_x, y_img, "Passes", ha="right", va="center", fontsize=6.1, color=ink)

        subs = [
            "1 whole pass",
            "1 whole + 9 crops",
            "recal. on whole",
            "1 whole + 9 crops",
        ]

        wb, wt, ch = 15.0, 11.8, 3.45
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
                fontsize=6.1,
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
                x_blk = cx + 1.15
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
                    x_blk + 1.05,
                    y_mid_blk - 0.04,
                    "no save",
                    ha="left",
                    va="center",
                    fontsize=6.1,
                    color="#92400E",
                )

            ax.text(
                cx,
                y_sub,
                subs[i],
                ha="center",
                va="center",
                fontsize=6.1,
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
            fontsize=6.1,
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
                dx = -3.6 if j == 1 else (3.6 if j == 2 else 0.0)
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
            pw, ph = 15.9, 5.45
            is_sup = d["recal_supported"]
            pill = FancyBboxPatch(
                (x_border_bc - pw / 2.0, ym - ph / 2.0),
                pw,
                ph,
                boxstyle="round,pad=0,rounding_size=0.75",
                fc="white",
                ec=whole_c if is_sup else UNRES_HEX,
                lw=0.7 if is_sup else 0.5,
                zorder=4,
            )
            ax.add_patch(pill)
            ax.text(
                x_border_bc,
                ym - 1.25,
                ci_str,
                ha="center",
                va="center",
                fontsize=6.1,
                color=whole_c if is_sup else UNRES_HEX,
                zorder=5,
            )
            ax.text(
                x_border_bc,
                ym + 1.15,
                f"$\\rightarrow\\!${diff_str}",
                ha="center",
                va="center",
                fontsize=6.1,
                fontweight="bold" if is_sup else "normal",
                color=whole_c if is_sup else UNRES_HEX,
                zorder=5,
            )

        yb = t_top - 2 * row_h
        ax.text(
            x0 + 2 * cw,
            yb - 0.95,
            "Test MR (%, 5 seeds; red/blue: below/above $G$; pill: paired recal. shift, pp, 95% CI)",
            ha="center",
            va="top",
            fontsize=6.1,
            color=sub,
        )

        save_pdf(fig, "fig_replay_bn.pdf")


# ==============================================================================
# FIGURE 3: Equation chain of paired contrasts (Double-column 7.0 in, 1:1 scale)
# ==============================================================================
# Table 1 chip shading (main.tex: gainblue, lossred, unres; paper_analysis_tables._chip)
GAIN_RGB = (29, 95, 167)
LOSS_RGB = (192, 57, 43)
LABEL_MUTED = "#303B49"
CHIP_SATURATION_PP = 2.5
CHIP_TINT = (14, 50)


def chip_fill(mean_pp: float) -> tuple[float, float, float]:
    """Fill of a supported contrast: the Table 1 tint of gainblue/lossred over white."""
    lo, hi = CHIP_TINT
    t = (lo + (hi - lo) * min(abs(mean_pp), CHIP_SATURATION_PP) / CHIP_SATURATION_PP) / 100.0
    rgb = GAIN_RGB if mean_pp > 0 else LOSS_RGB
    return tuple(1.0 - t + t * c / 255.0 for c in rgb)


def _fmt_interval_bound(v: float) -> str:
    if 1e-12 <= abs(v) < 0.005:
        return f"{v:.3f}"
    return f"{v:.2f}"


def fmt_interval(lo: float, hi: float) -> str:
    return f"[{_fmt_interval_bound(lo)}, {_fmt_interval_bound(hi)}]".replace("-", "\u2212")


def render_fig3_mechanism_ci(data: dict) -> None:
    """Tiles laid out as (R-V) + (V-G) = R-G = (R-D) + (D-G), with M-G set apart.

    Each tile gives the 5-seed mean paired difference and its 95% interval. Supported
    contrasts are filled with the Table 1 tint; unresolved ones are white with a dashed
    border and gray text; a dash marks a configuration that was not run.
    """
    effects = data["effects"]
    by_losses = data["by_losses"]
    rows = [  # (effect-key prefix, student, dataset)
        ("Cub", "MNv3-L", "CUB"),
        ("Air", "MNv3-L", "Aircraft"),
        ("Cars", "MNv3-L", "Cars"),
        ("SwinCub", "Swin-T", "CUB"),
        ("SwinAir", "Swin-T", "Aircraft"),
    ]
    cols = [  # (effect-key suffix, symbol, name)
        ("Pair", "$R - V$", "pairing advantage"),
        ("Mismatch", "$V - G$", "mismatch effect"),
        ("Net", "$R - G$", "net gain"),
        ("Local", "$R - D$", "substitution cost"),
        ("Borrow", "$D - G$", "donor effect"),
        ("Prior", "$M - G$", "class-mean effect"),
    ]
    ops = ["+", "=", "=", "+"]

    W, H = 7.0, 1.16
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")

    x0, tw, op_w, gap_prior = 0.62, 0.92, 0.15, 0.17
    rh, top = 0.154, 0.925
    xs: list[float] = []
    x = x0
    for j in range(len(cols)):
        if j == 5:
            x += gap_prior
        xs.append(x)
        x += tw + (op_w if j < len(ops) else 0.0)
    x_end = xs[-1] + tw

    def y_mid(i: int) -> float:
        return top - (i + 0.5) * rh

    for j, (suf, sym, name) in enumerate(cols):
        cx = xs[j] + tw / 2
        ax.text(cx, top + 0.165, sym, ha="center", va="center", fontsize=7.5, color=INK)
        ax.text(cx, top + 0.06, name, ha="center", va="center", fontsize=6.5, color=LABEL_MUTED)
        if j < len(ops):
            for i in range(len(rows)):
                ax.text(xs[j] + tw + op_w / 2, y_mid(i), ops[j], ha="center", va="center",
                        fontsize=7.5, color=LABEL_MUTED)
        for i, (pref, _, _) in enumerate(rows):
            yb = top - (i + 1) * rh
            key = pref + suf
            if key not in effects:  # Swin-T was not trained with class averages
                ax.text(cx, yb + rh / 2, "\u2013", ha="center", va="center", fontsize=7.0,
                        color=LABEL_MUTED)
                continue
            m, lo, hi, sup = effects[key][:4]
            ax.add_patch(FancyBboxPatch(
                (xs[j] + 0.01, yb + 0.015), tw - 0.02, rh - 0.030,
                boxstyle="round,pad=0,rounding_size=0.03",
                fc=chip_fill(float(m)) if sup else "white",
                ec="none" if sup else UNRES_HEX, lw=0.5,
                ls="-" if sup else DASH_PATTERN,
            ))
            c = INK if sup else UNRES_HEX
            ax.text(xs[j] + 0.32, yb + rh / 2, fmt_signed(float(m)), ha="right", va="center",
                    fontsize=7.0, color=c)
            if key in by_losses:
                ax.text(xs[j] + 0.323, yb + rh / 2, "\u00b0", ha="left", va="center",
                        fontsize=7.0, color=c)
            ax.text(xs[j] + 0.375, yb + rh / 2, fmt_interval(float(lo), float(hi)), ha="left",
                    va="center", fontsize=6.1, color=c)

    # Frame the net-gain column shared by both decompositions
    ax.add_patch(Rectangle((xs[2] - 0.005, top - len(rows) * rh + 0.004), tw + 0.01,
                           len(rows) * rh - 0.008, fc="none", ec=FRAME, lw=0.6))

    for i, (_, _, ds) in enumerate(rows):
        ax.text(0.17, y_mid(i), ds, ha="left", va="center", fontsize=7.0, color=INK)
    for st, idx in (("MNv3-L", (0, 1, 2)), ("Swin-T", (3, 4))):
        ax.text(0.07, 0.5 * (y_mid(idx[0]) + y_mid(idx[-1])), st, ha="center", va="center",
                fontsize=6.5, rotation=90, color=INK)
    ax.plot([0.02, x_end], [top - 3 * rh] * 2, color="#BDBDBD", lw=0.4, zorder=0)

    ax.text(0.5 * (xs[0] + xs[2] + tw), 0.005, "(a) Reference decomposition", ha="center",
            va="bottom", fontsize=7.5, color=INK)
    ax.text(0.5 * (xs[2] + xs[5] + tw), 0.005, "(b) Target substitutions", ha="center",
            va="bottom", fontsize=7.5, color=INK)

    save_pdf(fig, "fig_mechanism_ci.pdf")


# ==============================================================================
# FIGURE 4: Native vs. Swapped Regional Recipes (Single-column 3.375 in, cell grid)
# ==============================================================================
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
    """Absolute recall grid grouped by shared local temperature.

    Each panel holds one temperature and two dataset columns: the dataset whose own recipe
    uses that temperature (framed, bold name) and the other dataset with the swapped recipe.
    Rows are the arms R, V and D; each cell gives the arm's absolute macro recall and, below
    it, the mean paired difference from G. Fill encodes that difference with the Table 1
    gainblue/lossred tint on one scale for both panels; a dashed inner border marks cells
    without a supported inference (unresolved native contrasts, descriptive swapped ones).
    Under each panel: the Aircraft-minus-CUB difference in D-G at that temperature.
    """
    swap_rows = data["swap_rows"]
    effects = data["effects"]
    s2 = data["s2"]
    macros = data["macros"]

    arms = [  # (swap_rows key, effects suffix, label)
        ("R-G", "Net", "RegKL"),
        ("V-G", "Mismatch", "VFixed"),
        ("D-G", "Borrow", "Donor"),
    ]
    pref = {"cub": "Cub", "aircraft": "Air"}
    name = {"cub": "CUB", "aircraft": "Aircraft"}
    tau = {
        (ds, "native"): float(data["decomp_ca"][ds]["tau"]["mean"]) for ds in pref
    } | {(ds, "swap"): float(swap_rows[ds, "swap_tau"]) for ds in pref}
    g_abs = {
        ds: _arm_recall_means(s2["stage1_reference_jobs"], "Stage1", ds)["G_modern"]
        for ds in pref
    }
    panels = [  # columns that share a local temperature, with the donor-gap macro prefix
        ((("cub", "native"), ("aircraft", "swap")), "CommonLowTauInteraction"),
        ((("cub", "swap"), ("aircraft", "native")), "CommonHighTauInteraction"),
    ]
    for cols, _ in panels:
        if len({f"{tau[c]:.2f}" for c in cols}) != 1:
            raise ValueError(f"Recipe-swap panel columns do not share a temperature: {cols}")

    def cell(ds: str, recipe: str, key: str, suf: str) -> tuple[float, bool]:
        mean = float(np.mean(list(swap_rows[ds, recipe][key].values())))
        supported = recipe == "native" and bool(effects[pref[ds] + suf][3])
        return mean, supported

    # Layout in inches (single column, 1:1 scale)
    fig_w = 3.375
    x_label, panel_w, panel_gap = 0.40, 1.26, 0.085
    cell_h, bottom_note, head = 0.245, 0.135, 0.34
    grid_h = cell_h * len(arms)
    fig_h = bottom_note + grid_h + head + 0.01
    fig = plt.figure(figsize=(fig_w, fig_h))

    def above(inches: float) -> float:  # data y for a height above the grid top
        return -inches / cell_h

    for k, (cols, gap_key) in enumerate(panels):
        x0 = x_label + k * (panel_w + panel_gap)
        ax = fig.add_axes((x0 / fig_w, bottom_note / fig_h, panel_w / fig_w, grid_h / fig_h))
        ax.set_xlim(0, 2)
        ax.set_ylim(len(arms), 0)
        ax.axis("off")
        for j, (ds, recipe) in enumerate(cols):
            own = recipe == "native"
            for i, (key, suf, label) in enumerate(arms):
                mean, supported = cell(ds, recipe, key, suf)
                ax.add_patch(Rectangle((j, i), 1, 1, fc=chip_fill(mean), ec="white", lw=1.5))
                if not supported:
                    ax.add_patch(Rectangle((j + 0.05, i + 0.09), 0.90, 0.82, fill=False,
                                           ec=UNRES_HEX, lw=0.5, ls=DASH_PATTERN))
                ax.text(j + 0.5, i + 0.36, f"{g_abs[ds] + mean:.2f}", ha="center", va="center",
                        fontsize=7.5, color=INK)
                ax.text(j + 0.5, i + 0.71, fmt_signed(mean), ha="center", va="center",
                        fontsize=6.1, color=LABEL_MUTED)
                if k == 0 and j == 0:
                    ax.text(-0.06, i + 0.5, label, ha="right", va="center", fontsize=7.0,
                            color=INK)
            if own:
                ax.add_patch(Rectangle((j + 0.02, 0.02), 0.96, len(arms) - 0.04, fill=False,
                                       ec=FRAME, lw=0.9, zorder=5))
            ax.text(j + 0.5, above(0.13), name[ds], ha="center", va="bottom", fontsize=7.0,
                    weight="bold" if own else "normal", color=INK if own else LABEL_MUTED)
            ax.text(j + 0.5, above(0.04),
                    f"{'own' if own else 'swapped'} · $G$ {g_abs[ds]:.2f}",
                    ha="center", va="baseline", fontsize=6.1, color=LABEL_MUTED, style="italic")
        ax.text(1.0, above(0.235), f"$\\tau \\approx$ {tau[cols[0]]:.2f}", ha="center",
                va="bottom", fontsize=7.5, weight="bold", color=INK)
        gap = macros[gap_key].replace("-", "−")
        n_pos = macros[gap_key + "Pos"]
        ax.text(1.0, len(arms) + 0.12,
                f"Aircraft − CUB: {gap} pp ({n_pos}/{macros['NumSeeds']})",
                ha="center", va="top", fontsize=6.1, color=INK)

    # Colorbar on the same Table 1 tint scale
    vmax = CHIP_SATURATION_PP
    grid = np.linspace(-vmax, vmax, 257)
    cmap = mcolors.ListedColormap([chip_fill(v if v else 1e-9) for v in grid])
    norm = mcolors.Normalize(vmin=-vmax, vmax=vmax)
    cb_x = x_label + 2 * panel_w + panel_gap + 0.065
    cax = fig.add_axes((cb_x / fig_w, (bottom_note + 0.04) / fig_h, 0.055 / fig_w,
                        (grid_h - 0.08) / fig_h))
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
    cb.outline.set_visible(False)
    cb.set_ticks([-2, -1, 0, 1, 2])
    cb.set_ticklabels(["−2", "−1", "0", "+1", "+2"])
    cb.ax.tick_params(labelsize=6.1, length=1.8, width=0.4, pad=1.2)
    cb.set_label("gain over $G$ (pp)", fontsize=6.1, labelpad=1.0)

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


if __name__ == "__main__":
    main()
