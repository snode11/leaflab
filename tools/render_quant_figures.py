"""Render RAVD Figures 2-4 and the supplementary contrast chain at their typeset widths.

Shared visual grammar:
  - Main figures use a 3.375 in column or a 7.0 in text block.
  - Times serif typography: ticks and cell text 7.0 pt, titles and headers 7.5 pt, regular weight
    except for supported estimates in the crossed recipe grid.
  - Fig. 3 lists the calibrated arm recalls and splits the net gain of aligned targets,
    Rcal-Gcal = (Mcal-Gcal) + (Rcal-Mcal), for both students and datasets.
  - The supplementary chain covers the uncalibrated contrasts of Table 1,
    (R-V) + (V-G) = R-G = (R-D) + (D-G), with M-G set apart.
  - Both are axis-free: each tile gives the mean paired difference and its 95% interval; supported
    contrasts use the Table 1 shading (gainblue/lossred tint scaled by |effect|), unresolved ones
    are white with a dashed border and gray text.
  - Fig. 4 crosses regional temperature and weight for each global calibration setting.
    With a verified audit report, cells give paired differences from the matched baseline.
    Without audit data the figure covers native and joint swaps only.
"""
from __future__ import annotations

from functools import lru_cache
import re
import sys
from pathlib import Path

import matplotlib as mpl
from matplotlib import colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
import numpy as np

REPO = Path(__file__).resolve().parents[1]
EVIDENCE = REPO / "paper/ijcai2027/evidence"
OUT_DIR = REPO / "paper/ijcai2027/figures/generated_test"
PAPER_NUMBERS = REPO / "paper/ijcai2027/tables/generated_test/paper_numbers.tex"

if str(EVIDENCE) not in sys.path:
    sys.path.insert(0, str(EVIDENCE))
import generate_tables as gt  # noqa: E402


INK = "#1A1A1A"
UNRES_HEX = "#5C646E"
FRAME = "#262626"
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


@lru_cache(maxsize=1)
def audit_report() -> dict:
    """Target audit recomputed from the anonymous outcomes, once per run."""
    from reproduce_audit import verified_report
    return verified_report(EVIDENCE / "inputs")


def load_all_data() -> dict:
    s1 = gt.read_json(EVIDENCE / gt.STAGE1_REPORT)
    s2 = gt.read_json(EVIDENCE / gt.STAGE2_REPORT)
    decomp_ca = gt.read_json(EVIDENCE / gt.DECOMP_CUB_AIR)
    effects, seed_counts, by_losses = gt.table1_effects(s1, s2, gt.read_json(EVIDENCE / gt.SWINT_REPORT))
    swap_rows = gt.recipe_swap(s1, s2)
    s2_contrasts, s2_arms = gt._index_s2(s2)
    pn_text = PAPER_NUMBERS.read_text(encoding="utf-8")
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^}]+)\}", pn_text))
    return {
        "s1": s1,
        "s2": s2,
        "decomp_ca": decomp_ca,
        "effects": effects,
        "by_losses": by_losses,
        "seed_counts": seed_counts,
        "swap_rows": swap_rows,
        "s2_contrasts": s2_contrasts,
        "s2_arms": s2_arms,
        "macros": macros,
    }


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
# Shared contrast tiles for Figure 3 and the supplementary chain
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


def draw_tile(ax: plt.Axes, x: float, yb: float, w: float, h: float, effect: tuple,
              by_lost: bool, *, fs: float = 7.0, fs_ci: float = 6.1, split: float = 0.32) -> None:
    """One contrast: mean paired difference and 95% interval, shaded when supported."""
    m, lo, hi, sup = effect[:4]
    ax.add_patch(FancyBboxPatch(
        (x + 0.01, yb + 0.015), w - 0.02, h - 0.030,
        boxstyle="round,pad=0,rounding_size=0.03",
        fc=chip_fill(float(m)) if sup else "white",
        ec="none" if sup else UNRES_HEX, lw=0.5,
        ls="-" if sup else DASH_PATTERN,
    ))
    c = INK if sup else UNRES_HEX
    ax.text(x + split, yb + h / 2, fmt_signed(float(m)), ha="right", va="center", fontsize=fs, color=c)
    if by_lost:
        ax.text(x + split + 0.003, yb + h / 2, "\u00b0", ha="left", va="center", fontsize=fs, color=c)
    ax.text(x + split + 0.055, yb + h / 2, fmt_interval(float(lo), float(hi)), ha="left",
            va="center", fontsize=fs_ci, color=c)


# ==============================================================================
# FIGURE 3: Calibrated class-mean decomposition (Double-column 7.0 in, 1:1 scale)
# ==============================================================================
def calibrated_rows(alpha: float = 0.05) -> list[dict]:
    """Calibrated arm recalls and registered contrasts for both students, checked for additivity."""
    audit = audit_report()
    means = {(r["dataset"], r["name"]): r for r in audit["families"]["calibrated_mean"]}
    nine = {r["dataset"]: r for r in gt.read_json(EVIDENCE / gt.NINE_REPORT)["families"]["B"]
            if (r["left"], r["right"]) == ("Rcal", "Gcal")}
    swint = gt.read_json(EVIDENCE / gt.SWINT_REPORT)
    swin = gt.swint_class_mean(swint)
    scores = gt.swint_arm_scores(gt.read_json(EVIDENCE / gt.SWINT_PLAN),
                                 gt.read_json(EVIDENCE / gt.SWINT_OUTCOMES), swint)
    rows = []
    for ds, name in (("cub", "CUB"), ("aircraft", "Aircraft")):
        mr = audit["datasets"][ds]["absolute_mr_percent"]
        key = "Swin" + gt.DATASET_KEYS[ds]
        rows.append({"dataset": name, "student": "MNv3-L",
                     "recall": [float(np.mean(mr[a])) for a in ("Gcal", "Mc", "Rc00")],
                     "contrasts": [nine[ds], means[ds, "Mc-Gcal"], means[ds, "Rc00-Mc"]]})
        rows.append({"dataset": name, "student": "Swin-T",
                     "recall": [float(np.mean([v[1] for (d, a, _), v in scores.items() if (d, a) == (ds, arm)]))
                                for arm in ("Gc", "Mc", "Rc")],
                     "contrasts": [swin[key + suffix] for suffix in ("CalNet", "CalPrior", "CalAligned")]})
    for row in rows:
        g, m, r = row["recall"]
        for diff, contrast in zip((r - g, m - g, r - m), row["contrasts"], strict=True):
            if abs(diff - contrast["mean_pp"]) > 1e-9:
                raise ValueError(f"Calibrated recalls disagree with a contrast: {row['dataset']} {row['student']}")
        row["tiles"] = [((c["mean_pp"], *c["ci95_pp"], c["q"] <= alpha), c["q"] <= alpha < c["by"])
                        for c in row["contrasts"]]
    return rows


def render_fig3_class_mean() -> None:
    """Rcal-Gcal = (Mcal-Gcal) + (Rcal-Mcal) beside the three calibrated arm recalls."""
    rows = calibrated_rows()
    W, H = 7.0, 1.12
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    rh, top = 0.185, 0.76

    def y_mid(i: int) -> float:
        return top - (i + 0.5) * rh

    arms = [(1.33, r"$G_{\rm cal}$", "global only"), (1.99, r"$M_{\rm cal}$", "class mean"),
            (2.65, r"$R_{\rm cal}$", "aligned")]
    tw, op_w = 1.17, 0.19
    xs = [3.08 + j * (tw + op_w) for j in range(3)]
    cols = [(r"$R_{\rm cal} - G_{\rm cal}$", "net gain"),
            (r"$M_{\rm cal} - G_{\rm cal}$", "class-mean effect"),
            (r"$R_{\rm cal} - M_{\rm cal}$", "alignment over class mean")]
    for (x0, x1, title) in ((arms[0][0] - 0.31, arms[-1][0] + 0.31, "Test macro recall (%)"),
                            (xs[0], xs[-1] + tw, "Paired difference (pp) with 95% interval")):
        ax.text(0.5 * (x0 + x1), H - 0.075, title, ha="center", va="center", fontsize=7.5, color=INK)
        ax.plot([x0, x1], [H - 0.142] * 2, color="#8A929C", lw=0.4)
    for x, sym, name in arms:
        ax.text(x, top + 0.148, sym, ha="center", va="center", fontsize=8, color=INK)
        ax.text(x, top + 0.045, name, ha="center", va="center", fontsize=6.8, color=LABEL_MUTED)
    for x, (sym, name) in zip(xs, cols, strict=True):
        ax.text(x + tw / 2, top + 0.148, sym, ha="center", va="center", fontsize=8, color=INK)
        ax.text(x + tw / 2, top + 0.045, name, ha="center", va="center", fontsize=6.8, color=LABEL_MUTED)
    for i, row in enumerate(rows):
        ax.text(0.56, y_mid(i), row["student"], ha="left", va="center", fontsize=7.5, color=INK)
        for (x, _, _), value in zip(arms, row["recall"], strict=True):
            ax.text(x, y_mid(i), f"{value:.2f}", ha="center", va="center", fontsize=7.5, color=INK)
        for x, (effect, lost) in zip(xs, row["tiles"], strict=True):
            draw_tile(ax, x, top - (i + 1) * rh, tw, rh, effect, lost, fs=8.0, fs_ci=6.8, split=0.42)
        for x, op in zip(xs, ("=", "+")):
            ax.text(x + tw + op_w / 2, y_mid(i), op, ha="center", va="center", fontsize=8, color=LABEL_MUTED)
    for i in (0, 2):
        ax.text(0.03, 0.5 * (y_mid(i) + y_mid(i + 1)), rows[i]["dataset"], ha="left", va="center",
                fontsize=7.5, color=INK)
    ax.plot([0.02, xs[-1] + tw], [top - 2 * rh] * 2, color="#BDBDBD", lw=0.4, zorder=0)
    save_pdf(fig, "fig_class_mean.pdf")


# ==============================================================================
# SUPPLEMENT: Equation chain of the uncalibrated contrasts (7.0 in, 1:1 scale)
# ==============================================================================
def render_native_contrasts(data: dict) -> None:
    """Tiles laid out as (R-V) + (V-G) = R-G = (R-D) + (D-G), with M-G set apart.

    Each tile gives the 5-seed mean paired difference and its 95% interval. Supported
    contrasts are filled with the Table 1 tint; unresolved ones are white with a dashed
    border and gray text.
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
            draw_tile(ax, xs[j], yb, tw, rh, effects[pref + suf], pref + suf in by_losses)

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


def render_crossed_recipes(report):
    """Plot gains over each matched baseline for all temperature and weight combinations."""
    rows = {(r["dataset"], r["name"]): r for r in report["families"]["recipe"]}
    fig, axes = plt.subplots(2, 2, figsize=(3.375, 1.32), sharex=True, sharey=True)
    for col, ds in enumerate(("cub", "aircraft")):
        for row, (arm, ref) in enumerate((("R", "G"), ("Rc", "Gcal"))):
            ax = axes[row, col]
            for i in range(2):
                for j in range(2):
                    result = rows[ds, f"{arm}{j}{i}-{ref}"]
                    value = result["mean_pp"]
                    alpha = report["plan"]["statistics"]["alpha"]
                    supported = result["q"] <= alpha
                    ax.add_patch(Rectangle((j, i), 1, 1, fc=chip_fill(value), ec="white"))
                    ax.text(j+.5, i+.5, fmt_signed(value), va="center", ha="center",
                            fontsize=7, weight="bold" if supported else "normal")
                    if supported and result["by"] > alpha:
                        ax.annotate(r"$\circ$", (j+.5, i+.5), xytext=(10, 1), textcoords="offset points",
                                    fontsize=6, ha="left", va="bottom")
            ax.set(xlim=(0, 2), ylim=(2, 0))
            ax.set_xticks([.5, 1.5], [r"own $\tau$", r"swap $\tau$"], fontsize=7)
            ax.set_yticks([.5, 1.5], [r"own $\lambda$", r"swap $\lambda$"], fontsize=7)
            if row == 0:
                ax.set_title("CUB" if ds == "cub" else "Aircraft", pad=3)
            if col == 0:
                ax.set_ylabel("R" if row == 0 else r"$R_{\rm cal}$", rotation=0, va="center", labelpad=4)
            ax.tick_params(length=0, pad=2)
            for spine in ax.spines.values():
                spine.set_visible(False)
    fig.subplots_adjust(left=.215, right=.99, bottom=.15, top=.86, wspace=.05, hspace=.12)
    save_pdf(fig, "fig_recipe_swap.pdf")


def render_fig4_recipe_swap(data: dict) -> None:
    """Use the verified crossed design when available.

    In the joint-swap view each panel holds one temperature and two dataset columns: the dataset whose own recipe
    uses that temperature (framed, bold name) and the other dataset with the swapped recipe.
    Rows are the arms R, V and D; each cell gives the arm's absolute macro recall and, below
    it, the mean paired difference from G. Fill encodes that difference with the Table 1
    gainblue/lossred tint on one scale for both panels; a dashed inner border marks cells
    without a supported inference (unresolved native contrasts, descriptive swapped ones).
    Under each panel: the Aircraft-minus-CUB difference in D-G at that temperature.
    """
    report = EVIDENCE / "inputs/audit_report.json"
    if report.exists() or report.with_name("audit_outcomes.json").exists():
        return render_crossed_recipes(audit_report())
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
    weights = {(ds, recipe): macros[pref[ds] + suffix + "Lambda"]
               for ds in pref for recipe, suffix in (("native", "Native"), ("swap", "Swap"))}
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
                    rf"$\lambda$ {weights[ds, recipe]}",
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


def render_recipe_neighborhood() -> None:
    """Plot local temperature and weight grids around native R_cal in the Fig. 4 cell style."""
    if not gt.audit_names(EVIDENCE, local=True):
        return
    from reproduce_local_audit import verified_results
    report, native, outcomes = verified_results(EVIDENCE / "inputs")
    plan = outcomes["plan"]
    alpha = plan["statistics"]["alpha"]
    nine_b = {r["dataset"]: r for r in gt.read_json(EVIDENCE / gt.NINE_REPORT)["families"]["B"]
              if (r["left"], r["right"]) == ("Rcal", "Gcal")}
    for d, ref in nine_b.items():
        if abs(ref["mean_pp"] - native[d]["mean_pp"]) > 1e-12:
            raise ValueError(f"Native Rc00-Gcal mean disagrees with Family B for {d}")
    cells = {(r["dataset"], r["left"]): r for r in report["families"]["neighborhood"]
             if r["right"] == "Gcal"}
    panels = (
        ("tau", r"$\tau\times$", ("0.8", "0.9", "1", "10/9", "1.25")),
        ("lambda", r"$\lambda\times$", ("2/3", "0.8", "1", "1.25", "1.5")),
    )
    datasets = (("cub", "CUB"), ("aircraft", "Aircraft"))
    fig, axes = plt.subplots(2, 1, figsize=(3.375, 1.16))
    for ax, (axis, ylabel, xlabels) in zip(axes, panels, strict=True):
        grid = sorted((v, k) for k, v in dict(plan[axis + "_multipliers"], Rc00=1.0).items())
        for i, (d, _) in enumerate(datasets):
            for j, (_, arm) in enumerate(grid):
                result = nine_b[d] if arm == "Rc00" else cells[d, arm]
                value = result["mean_pp"]
                supported = result["q"] <= alpha
                ax.add_patch(Rectangle((j, i), 1, 1, fc=chip_fill(value), ec="white", lw=0.8))
                ax.text(j + 0.5, i + 0.5, fmt_signed(value), va="center", ha="center",
                        fontsize=7, weight="bold" if supported else "normal")
                if supported and result["by"] > alpha:
                    ax.annotate(r"$\circ$", (j + 0.5, i + 0.5), xytext=(10, 1),
                                textcoords="offset points", fontsize=6, ha="left", va="bottom")
        native_col, = [j for j, (_, arm) in enumerate(grid) if arm == "Rc00"]
        ax.add_patch(Rectangle((native_col + 0.025, 0.04), 0.95, len(datasets) - 0.08,
                               fill=False, ec=FRAME, lw=0.7, zorder=4))
        ax.set(xlim=(0, len(grid)), ylim=(len(datasets), 0))
        ax.set_xticks([j + 0.5 for j in range(len(grid))],
                      [rf"${lbl}\times$" for lbl in xlabels], fontsize=6.6)
        ax.set_yticks([0.5, 1.5], [name for _, name in datasets], fontsize=7)
        ax.set_ylabel(ylabel, rotation=0, va="center", ha="right", labelpad=5, fontsize=7.5)
        ax.tick_params(length=0, pad=1.8)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.subplots_adjust(left=.215, right=.99, bottom=.13, top=.98, hspace=.32)
    fig.set_size_inches(3.375, 1.16, forward=False)
    save_pdf(fig, "fig_recipe_neighborhood.pdf")


def main() -> None:
    data = load_all_data()
    with mpl.rc_context(STYLE):
        render_fig2_replay_bn(data)
        render_fig3_class_mean()
        render_native_contrasts(data)
        render_fig4_recipe_swap(data)
        render_recipe_neighborhood()


if __name__ == "__main__":
    main()
