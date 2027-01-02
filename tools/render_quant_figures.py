"""Render RAVD Figures 2-4 and the supplementary contrast chain at their typeset widths.

Shared visual grammar:
  - Main figures use a 3.375 in column or a 7.0 in text block.
  - Times serif typography. In Fig. 3 and the supplement, ticks and cell text are 7.0 pt and titles and headers
    7.5 pt, in regular weight except for supported estimates in the crossed recipe grid.
  - Fig. 4 follows G and two crop-replay runs from their training images to the BN buffers used at
    test and the test recall. Orange marks crops and the buffers that include them, blue marks whole
    images and buffers holding only their statistics, and bold marks recall below G.
  - Fig. 2 is a cell grid with one column per dataset and student. Its rows give the two calibrated
    tests, Rcal-Gcal and Rcal-Mcal, and Mcal-Gcal set apart. Supported cells use the Table 3 tint,
    unresolved ones are white with a dashed border, and a circle marks support lost under BY.
  - The supplementary chain covers the uncalibrated reference, donor and class-mean contrasts,
    (R-V) + (V-G) = R-G = (R-D) + (D-G), with M-G set apart.
  - The chain is axis-free: each tile gives the mean paired difference and its 95% interval; supported
    contrasts use the Table 3 shading (gainblue/lossred tint scaled by |effect|), unresolved ones
    are white with a dashed border and gray text.
  - Fig. 3 crosses regional temperature and weight for each global calibration setting.
    With a verified audit report, cells give paired differences from the matched baseline, and
    supported and unresolved cells are drawn as in Fig. 2.
    Without audit data the figure covers native and joint swaps only.
    Its lower half draws Rcal-Gcal against the local temperature and weight multipliers as lines
    with 95% interval bands. Filled markers are supported, hollow ones unresolved.
"""
from __future__ import annotations

from functools import lru_cache
import re
import sys
from pathlib import Path

import matplotlib as mpl
from matplotlib import colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle
from matplotlib.textpath import text_to_path
import numpy as np
from PIL import Image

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
# FIGURE 2: Crop-replay BN buffers (single column, 243 x 113 pt, 1:1 scale)
# ==============================================================================
PHOTO = REPO / "paper/ijcai2027/figures/assets/cub_11235.jpg"     # CUB training image 11235, also in Figure 1
WHOLE, WHOLE_TINT = "#23578F", "#DCEAF8"
CROP, CROP_EDGE, CROP_TINT = "#D46B0F", "#9F4C06", "#FFE0B8"
SLATE, RULE = "#38485A", "#ABB5BE"


def _fig2_arrow(ax: plt.Axes, points: list[tuple[float, float]], lw: float = 0.9, head: float = 3.4) -> None:
    """Arrow along a polyline whose tip lies exactly on the last point."""
    (x1, y1), (x2, y2) = points[-2:]
    length = float(np.hypot(x2 - x1, y2 - y1))
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    bx, by = x2 - ux * head, y2 - uy * head
    ax.plot(*zip(*points[:-1], (bx + ux / 2, by + uy / 2)), color=SLATE, lw=lw,
            solid_joinstyle="miter", solid_capstyle="butt")
    ax.add_patch(Polygon([(x2, y2), (bx - uy * head / 2, by + ux * head / 2),
                          (bx + uy * head / 2, by - ux * head / 2)], fc=SLATE, ec="none"))


def _fig2_photo(ax: plt.Axes, image: Image.Image, x: float, y: float, size: float, *,
                pixels: int, edge: str, lw: float, fade: float = 0.0) -> None:
    """Framed square image; fade mixes the image and its frame with white."""
    image = image.resize((pixels, pixels), Image.Resampling.LANCZOS)
    image = Image.blend(image, Image.new("RGB", image.size, "white"), fade)
    # Without interpolation the PDF stores these pixels instead of a 72 dpi resampling.
    ax.imshow(image, extent=(x, x + size, y + size, y), interpolation="none", aspect="auto")
    ax.add_patch(Rectangle((x, y), size, size, fc="none", lw=lw,
                           ec=[c + (1 - c) * fade for c in mcolors.to_rgb(edge)]))


def render_fig2_replay_bn(data: dict) -> None:
    """One row per training run: training images, BN buffers at test and recall.

    The Train-BN run forks into its saved and recalibrated buffers. Coordinates are PDF points
    from the top left.
    """
    def recall(group: str, ds: str, arm: str, view: str) -> float:
        return float(data["s2_arms"][group, ds, arm, view]["mean"]["macro_recall_pct"])

    width, height, icon, chip_w, chip_h = 243, 113, 16, 67, 11.5
    x_whole, x_crops, x_chip, x_cub, x_aircraft = 41, 61, 101, 188.5, 224.5
    y_g, y_saved, y_recal, y_replay = 28.5, 53, 74.5, 100
    y_train = (y_saved + y_recal) / 2

    fig = plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, width), ylim=(height, 0))
    ax.axis("off")
    for y, color, lw in ((1, INK, 0.9), (16, INK, 0.5), (40.8, RULE, 0.45), (86.8, RULE, 0.45), (112, INK, 0.9)):
        ax.plot([0, width], [y, y], color=color, lw=lw, solid_capstyle="butt")
    for x, header in ((x_whole + 18, "Training"), (x_chip + chip_w / 2, "BN buffers at test"),
                      (x_cub, "CUB"), (x_aircraft, "Aircraft")):
        ax.text(x, 11, header, ha="center", fontsize=7.9, fontweight="bold")
    ax.text(0, y_g + 2.7, "Global ($G$)", fontsize=8)
    ax.text(0, y_train + 2.7, "Train-BN", fontsize=8)
    # Mathtext would shrink the subscript to 5.6 pt, so it is set as separate text.
    name = ax.text(0, y_replay + 2.7, "Replay", fontsize=8)
    advance, _, _ = text_to_path.get_text_width_height_descent("Replay", name.get_fontproperties(), False)
    ax.text(advance, y_replay + 4.4, "bn", fontsize=6.6)

    photo = Image.open(PHOTO).convert("RGB")
    side = min(photo.size)
    photo = photo.resize((side, side), Image.Resampling.LANCZOS)     # the student sees the whole image as a square
    for y in (y_g, y_train, y_replay):
        _fig2_photo(ax, photo, x_whole, y - icon / 2, icon, pixels=200, edge=WHOLE, lw=1)
    cell = (icon - 2) / 3
    for y, fade in ((y_train, 0.0), (y_replay, 0.55)):
        for row in range(3):
            for col in range(3):
                # The nine crops have half the side, with corners at 0, 1/4 and 1/2.
                left, top = col * side // 4, row * side // 4
                _fig2_photo(ax, photo.crop((left, top, left + side // 2, top + side // 2)),
                            x_crops + col * (cell + 1), y - icon / 2 + row * (cell + 1), cell,
                            pixels=72, edge=CROP, lw=0.6, fade=fade)

    x_tip, x_fork = x_chip - 2, x_crops + icon + 3
    _fig2_arrow(ax, [(x_whole + icon + 3, y_g), (x_tip, y_g)])
    for y in (y_saved, y_recal):
        _fig2_arrow(ax, [(x_fork, y_train), (x_fork + 8, y_train), (x_fork + 8, y), (x_tip, y)])
    _fig2_arrow(ax, [(x_fork, y_replay), (x_tip, y_replay)])
    for y, state in ((y_g, "recalibrated: whole"), (y_saved, "saved: whole + crops"),
                     (y_recal, "recalibrated: whole"), (y_replay, "saved: whole")):
        fill, edge = (CROP_TINT, CROP_EDGE) if "crops" in state else (WHOLE_TINT, WHOLE)
        ax.add_patch(FancyBboxPatch((x_chip, y - chip_h / 2), chip_w, chip_h,
                                    boxstyle="round,pad=0,rounding_size=1.6", fc=fill, ec=edge, lw=0.7))
        ax.text(x_chip + chip_w / 2, y + 2.16, state, ha="center", fontsize=7.2, color=edge)

    for x, ds, effect in ((x_cub, "cub", "CubRecal"), (x_aircraft, "aircraft", "AirRecal")):
        base = recall("Stage1", ds, "G_modern", "recal")
        for y, value in ((y_g, base), (y_saved, recall("W4", ds, "train_update", "raw")),
                         (y_recal, recall("W4", ds, "train_update", "recal")),
                         (y_replay, recall("Stage1", ds, "Replay_bn", "raw"))):
            ax.text(x, y + 2.8, f"{value:.2f}", ha="center", fontsize=8.3,
                    fontweight="bold" if value < base else "normal")
        shift, _, _, supported = data["effects"][effect][:4]
        _fig2_arrow(ax, [(x - 9, y_saved + 5.8), (x - 9, y_recal - 5.2)], lw=0.7, head=2.8)
        ax.text(x - 5.6, y_train + 2.5, fmt_signed(float(shift)), fontsize=7.3,
                color=INK if supported else UNRES_HEX)
    # Window backends round the figure to whole pixels, so the page size is set again.
    fig.set_size_inches(width / 72, height / 72, forward=False)
    save_pdf(fig, "fig_replay_bn.pdf")


# ==============================================================================
# Contrast tiles of the supplementary chain and the Table 3 tint shared with Fig. 3
# ==============================================================================
# Table 3 chip shading (main.tex: gainblue, lossred, unres; paper_analysis_tables._chip)
GAIN_RGB = (29, 95, 167)
LOSS_RGB = (192, 57, 43)
LABEL_MUTED = "#303B49"
CHIP_SATURATION_PP = 2.5
CHIP_TINT = (14, 50)


def chip_fill(mean_pp: float) -> tuple[float, float, float]:
    """Fill of a supported contrast: the Table 3 tint of gainblue/lossred over white."""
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
              by_lost: bool) -> None:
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
    ax.text(x + 0.32, yb + h / 2, fmt_signed(float(m)), ha="right", va="center", fontsize=7.0, color=c)
    if by_lost:
        ax.text(x + 0.323, yb + h / 2, "\u00b0", ha="left", va="center", fontsize=7.0, color=c)
    ax.text(x + 0.375, yb + h / 2, fmt_interval(float(lo), float(hi)), ha="left",
            va="center", fontsize=6.1, color=c)


# ==============================================================================
# FIGURE 3: Both tests under matched calibration (single column, 243 x 112 pt, 1:1 scale)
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
    plan, outcomes, report = (gt.read_json(EVIDENCE / p) for p in (gt.CARSCAL_PLAN, gt.CARSCAL_OUTCOMES,
                                                                  gt.CARSCAL_REPORT))
    weight = gt.read_json(EVIDENCE / gt.DECOMP_CARS)["cars"]["coef_a"]
    cars, runs = gt.cars_calibrated(plan, outcomes, report, weight)
    for student, prefix in (("mnv3l", ""), ("swint", "Swin")):
        rows.append({"dataset": "Cars", "student": gt._STUDENT_NAMES[student],
                     "recall": [float(np.mean([runs[student, arm, s][1] for s in plan["seeds"]]))
                                for arm in ("Gc", "Mc", "Rc")],
                     "contrasts": [cars[f"{prefix}Cars{suffix}"] for suffix in ("CalNet", "CalPrior", "CalAligned")]})
    for row in rows:
        g, m, r = row["recall"]
        for diff, contrast in zip((r - g, m - g, r - m), row["contrasts"], strict=True):
            if abs(diff - contrast["mean_pp"]) > 1e-9:
                raise ValueError(f"Calibrated recalls disagree with a contrast: {row['dataset']} {row['student']}")
        row["tiles"] = [((c["mean_pp"], *c["ci95_pp"], c["q"] <= alpha), c["q"] <= alpha < c["by"])
                        for c in row["contrasts"]]
    return rows


def render_fig3_class_mean() -> None:
    """Grid of calibrated contrasts: both tests of the aligned targets, then the class mean over Gcal."""
    rows = calibrated_rows()
    width, height, cell_w, cell_h = 243, 112, 27.8, 18
    lefts = [56.5 + i * (cell_w + 2) + (i // 2) * 4.5 for i in range(len(rows))]
    lines = (  # (index into row["tiles"], bottom of the cells, contrast, name)
        (0, 59, r"$R_{\rm cal}-G_{\rm cal}$", "Test 1: global"),
        (2, 38.5, r"$R_{\rm cal}-M_{\rm cal}$", "Test 2: class mean"),
        (1, 5, r"$M_{\rm cal}-G_{\rm cal}$", "Class-mean effect"),
    )
    fig = plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, width), ylim=(0, height))
    ax.axis("off")
    for index, bottom, contrast, name in lines:
        ax.text(1, bottom + 13.2, contrast, ha="left", va="center", fontsize=8.2)
        ax.text(1, bottom + 4, name, ha="left", va="center", fontsize=6.6, color=SLATE)
        for row, left in zip(rows, lefts, strict=True):
            (value, _, _, supported), lost = row["tiles"][index]
            ax.add_patch(FancyBboxPatch(
                (left, bottom), cell_w, cell_h, boxstyle="round,pad=0,rounding_size=2",
                fc=chip_fill(value) if supported else "white", ec="none" if supported else UNRES_HEX,
                lw=0.5, ls="-" if supported else DASH_PATTERN))
            ax.text(left + cell_w / 2, bottom + cell_h / 2 - 0.2, fmt_signed(value) + (r"$^{\circ}$" if lost else ""),
                    ha="center", va="center", fontsize=8.2, color=INK if supported else UNRES_HEX)
    for row, left in zip(rows, lefts, strict=True):
        ax.text(left + cell_w / 2, 84.5, row["student"], ha="center", va="center", fontsize=7.2, color=SLATE)
    for i in range(0, len(rows), 2):
        right = lefts[i + 1] + cell_w
        ax.text((lefts[i] + right) / 2, 102.5, rows[i]["dataset"], ha="center", va="center",
                fontsize=9.0, fontweight="bold")
        ax.plot([lefts[i], right], [94, 94], color=RULE, lw=0.6)
    ax.plot([1, lefts[-1] + cell_w], [30.8, 30.8], color=RULE, lw=0.6, ls=(0, (3, 2)))
    # Window backends round the figure to whole pixels, so the page size is set again.
    fig.set_size_inches(width / 72, height / 72, forward=False)
    save_pdf(fig, "fig_class_mean.pdf")


# ==============================================================================
# SUPPLEMENT: Equation chain of the uncalibrated contrasts (7.0 in, 1:1 scale)
# ==============================================================================
def render_native_contrasts(data: dict) -> None:
    """Tiles laid out as (R-V) + (V-G) = R-G = (R-D) + (D-G), with M-G set apart.

    Each tile gives the 5-seed mean paired difference and its 95% interval. Supported
    contrasts are filled with the Table 3 tint; unresolved ones are white with a dashed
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
                    ax.add_patch(Rectangle((j+.02, i+.05), .96, .9, fc=chip_fill(value) if supported else "white",
                                           ec="none" if supported else UNRES_HEX, lw=0.5,
                                           ls="-" if supported else DASH_PATTERN))
                    ax.text(j+.5, i+.5, fmt_signed(value), va="center", ha="center",
                            fontsize=7, weight="bold" if supported else "normal",
                            color=INK if supported else UNRES_HEX)
                    if supported and result["by"] > alpha:
                        ax.annotate(r"$\circ$", (j+.5, i+.5), xytext=(10, 1), textcoords="offset points",
                                    fontsize=6, ha="left", va="bottom")
            ax.set(xlim=(0, 2), ylim=(2, 0))
            ax.set_xticks([.5, 1.5], [r"own $\tau$", r"swap $\tau$"], fontsize=7)
            ax.set_yticks([.5, 1.5], [r"own $\lambda$", r"swap $\lambda$"], fontsize=7)
            if row == 0:
                ax.set_title("CUB" if ds == "cub" else "Aircraft", pad=3)
            if col == 0:
                ax.set_ylabel("$R$" if row == 0 else r"$R_{\rm cal}$", rotation=0, va="center", labelpad=4)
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
    it, the mean paired difference from G. Fill encodes that difference with the Table 3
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

    # Colorbar on the same Table 3 tint scale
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
    """Plot Rcal-Gcal against the temperature and weight multipliers around the native recipe."""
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
        ("tau", r"Temperature $\tau$", ("0.8", "0.9", "1", "10/9", "1.25")),
        ("lambda", r"Weight $\lambda$", ("2/3", "0.8", "1", "1.25", "1.5")),
    )
    datasets = (("aircraft", "Aircraft", WHOLE), ("cub", "CUB", CROP))
    width, height = 243, 100
    fig, axes = plt.subplots(1, 2, figsize=(width / 72, height / 72), sharey=True)
    for ax, (axis, xlabel, ticks) in zip(axes, panels, strict=True):
        grid = sorted((v, k) for k, v in dict(plan[axis + "_multipliers"], Rc00=1.0).items())
        xs = [v for v, _ in grid]
        ax.axvline(1, color=RULE, lw=0.5, ls=(0, (3, 2)), zorder=0)
        for d, name, color in datasets:
            results = [nine_b[d] if arm == "Rc00" else cells[d, arm] for _, arm in grid]
            means = [r["mean_pp"] for r in results]
            ax.fill_between(xs, *zip(*(r["ci95_pp"] for r in results)), color=color, alpha=0.15, lw=0)
            ax.plot(xs, means, color=color, lw=1.1, label=name)
            for x, mean, r in zip(xs, means, results, strict=True):
                supported = r["q"] <= alpha
                ax.plot(x, mean, "o", ms=3.6, mec=color, mew=0.9, mfc=color if supported else "white", zorder=4)
                if supported and r["by"] > alpha:
                    ax.annotate(r"$\circ$", (x, mean), xytext=(3, 2), textcoords="offset points", fontsize=6)
        ax.axhline(0, color=INK, lw=0.7)
        ax.set_xscale("log")
        ax.minorticks_off()
        ax.set_xticks(xs, [rf"{t}$\times$" for t in ticks], fontsize=6.6)
        ax.set_xlabel(xlabel, fontsize=7.5, labelpad=1.5)
        ax.yaxis.set_major_locator(mpl.ticker.MultipleLocator(1))
        ax.yaxis.set_major_formatter(lambda v, _: fmt_signed(v, 0) if round(v) else "0")
        ax.tick_params(length=2, width=0.6, pad=1.5)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel(r"$R_{\rm cal}-G_{\rm cal}$ (pp)", fontsize=7.5, labelpad=1)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", bbox_to_anchor=(0.55, 1.0), ncol=2,
               frameon=False, fontsize=7.2, handlelength=1.4, columnspacing=1.5, borderpad=0)
    fig.subplots_adjust(left=0.115, right=0.985, bottom=0.21, top=0.9, wspace=0.1)
    fig.set_size_inches(width / 72, height / 72, forward=False)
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
