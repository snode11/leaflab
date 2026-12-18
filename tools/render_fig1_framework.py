"""Render Figure 1 (fig_framework.pdf) in sleek IJCAI publication vector style."""
from __future__ import annotations

from pathlib import Path
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from PIL import Image, ImageEnhance
import numpy as np

REPO = Path(__file__).resolve().parents[1]
ASSETS = REPO / "paper/ijcai2027/figures/assets"
OUT_PDF = REPO / "paper/ijcai2027/figures/generated_test/fig_framework.pdf"

INK = "#0F172A"
SUB = "#334155"
MUTED = "#526177"
BORDER = "#CBD5E1"
PANEL_BG = "#F8FAFC"
HEADER_BG = "#EEF2F6"

BLUE = "#1D5FA7"
BLUE_BG = "#EFF6FF"
BLUE_BD = "#93C5FD"

RED = "#C0392B"
RED_BG = "#FEF2F2"
RED_BD = "#FCA5A5"

TEAL = "#0F766E"
TEAL_BG = "#F0FDFA"
TEAL_BD = "#5EEAD4"

INDIGO = "#4338CA"
INDIGO_BG = "#EEF2FF"
INDIGO_BD = "#A5B4FC"

STYLE = {
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "STIX Two Text", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 8.0,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "text.color": INK,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
}


def rbox(ax, x, y, w, h, *, fc="white", ec=BORDER, lw=0.75, r=3.2, ls="-", alpha=1.0, zorder=1):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls,
        alpha=alpha, zorder=zorder, clip_on=False,
    )
    ax.add_patch(patch)
    return patch


def arrow(ax, x0, y0, x1, y1, *, color=SUB, lw=0.85, rad=0.0, scale=7.0, ls="-", style="-|>", zorder=6):
    patch = FancyArrowPatch(
        (x0, y0), (x1, y1),
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle=style,
        mutation_scale=scale,
        linewidth=lw,
        linestyle=ls,
        color=color,
        shrinkA=0, shrinkB=0,
        zorder=zorder,
        clip_on=False,
    )
    ax.add_patch(patch)
    return patch


def load_square_image(path: Path, size: int = 360, brighten: float = 1.04) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
    im = im.resize((size, size), Image.Resampling.LANCZOS)
    if brighten != 1.0:
        im = ImageEnhance.Brightness(im).enhance(brighten)
    return np.asarray(im)


def load_portrait_image(path: Path, height: int = 360, aspect: float = 0.75,
                        brighten: float = 1.04) -> np.ndarray:
    """Central portrait crop (width/height = aspect), so the receiver has a longer side."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    cw = min(w, round(h * aspect))
    im = im.crop(((w - cw) // 2, 0, (w - cw) // 2 + cw, h))
    im = im.resize((round(height * aspect), height), Image.Resampling.LANCZOS)
    if brighten != 1.0:
        im = ImageEnhance.Brightness(im).enhance(brighten)
    return np.asarray(im)


def draw_image_in_box(ax, img: np.ndarray, x: float, y: float, size: float, *, ec="#475569", lw=0.7, zorder=3):
    ax.imshow(img, extent=(x, x + size, y + size, y), interpolation="lanczos", zorder=zorder)
    ax.add_patch(Rectangle((x, y), size, size, facecolor="none", edgecolor=ec, linewidth=lw, zorder=zorder + 2))


def draw_panel_shell(ax, x, y, w, h, title):
    rbox(ax, x, y, w, h, fc=PANEL_BG, ec=BORDER, lw=0.85, r=4.2, zorder=0)
    rbox(ax, x + 0.4, y + 0.4, w - 0.8, 15.0, fc=HEADER_BG, ec="none", r=3.8, zorder=1)
    ax.add_patch(Rectangle((x + 0.4, y + 10.0), w - 0.8, 5.4, facecolor=HEADER_BG, edgecolor="none", zorder=1))
    ax.plot([x + 0.5, x + w - 0.5], [y + 15.5, y + 15.5], color=BORDER, lw=0.75, zorder=2)
    ax.text(x + 5.8, y + 8.2, title, fontsize=8.7, fontweight="bold", color=INK, va="center", ha="left", zorder=3)


def draw_panel_a(ax, bird_own: np.ndarray, height_pt: float):
    px, py, pw, ph = 1.5, 2.0, 168.5, height_pt - 4.0
    draw_panel_shell(ax, px, py, pw, ph, "(a) Fixed Teacher–Student Budget")

    ix, iy, isz = 7.5, 22.5, 39.0
    # Receiver at its own aspect ratio inside the isz x isz slot (views.grid_boxes and
    # views.teacher_center_crop define the geometry drawn here).
    rows, cols = bird_own.shape[:2]
    ih = isz
    iw = isz * cols / rows
    ox = ix + (isz - iw) / 2
    ax.imshow(bird_own, extent=(ox, ox + iw, iy + ih, iy), interpolation="lanczos", zorder=3)
    ax.add_patch(Rectangle((ox, iy), iw, ih, facecolor="none", edgecolor="#475569", linewidth=0.75, zorder=5))
    for frac in (0.25, 0.50, 0.75):
        ax.plot([ox + iw * frac, ox + iw * frac], [iy, iy + ih], color="white", lw=0.45, alpha=0.65, zorder=4)
        ax.plot([ox, ox + iw], [iy + ih * frac, iy + ih * frac], color="white", lw=0.45, alpha=0.65, zorder=4)
    # One grid crop R_j: half the width and height, top-left origin (1/4, 0).
    ax.add_patch(Rectangle((ox + 0.25 * iw, iy), 0.50 * iw, 0.50 * ih,
                           facecolor="none", edgecolor="#60A5FA", linewidth=1.2, zorder=6))
    # Global teacher view: the short side spans the crop; the ends of the long side are dropped.
    side = min(iw, ih)
    ax.add_patch(Rectangle((ox + (iw - side) / 2, iy + (ih - side) / 2), side, side,
                           facecolor="none", edgecolor="#FDE047", linewidth=0.9, linestyle="--", zorder=6))
    ax.text(ix + isz / 2, iy + isz + 5.8, r"Receiver image $x$", fontsize=7.0, color=SUB, ha="center", va="center")
    ax.text(39.0, iy + isz + 14.1, r"9 crops $R_j$", fontsize=8.7, color=MUTED, ha="right", va="center")
    ax.text(40.0, iy + isz + 14.1, "(½ × ½)", fontsize=6.5, color=MUTED, ha="left", va="center")

    tx0, tx1, ty0, ty1 = 56.0, 91.5, 22.0, 66.5
    trap_t = Polygon(
        [(tx0, ty0), (tx1, ty0 + 5.0), (tx1, ty1 - 5.0), (tx0, ty1)],
        closed=True, facecolor="#E0ECFF", edgecolor="#6495ED", linewidth=0.8, zorder=3,
    )
    ax.add_patch(trap_t)
    ax.text((tx0 + tx1) / 2, (ty0 + ty1) / 2 - 7.5, "Frozen", fontsize=6.9, fontweight="bold",
            color=BLUE, ha="center", va="center", zorder=4)
    ax.text((tx0 + tx1) / 2, (ty0 + ty1) / 2 + 0.2, "Teacher", fontsize=7.2, fontweight="bold",
            color=INK, ha="center", va="center", zorder=4)
    ax.text((tx0 + tx1) / 2, (ty0 + ty1) / 2 + 8.0, "DINOv2-B", fontsize=6.4,
            color=SUB, ha="center", va="center", zorder=4)

    arrow(ax, ox + iw + 1.0, iy + 12.0, tx0 - 1.0, iy + 12.0, color=BLUE, lw=0.85, scale=6.0)
    arrow(ax, ox + iw + 1.0, iy + 27.5, tx0 - 1.0, iy + 27.5, color="#64748B", lw=0.8, scale=6.0)

    qx, qy, qw, qh = 99.5, 21.0, 66.0, 21.5
    rbox(ax, qx, qy, qw, qh, fc=BLUE_BG, ec=BLUE_BD, lw=0.8, r=2.6, zorder=3)
    ax.text(qx + qw / 2, qy + 6.5, r"9 crops (OOF $\tau$)", fontsize=6.6, fontweight="bold",
            color=BLUE, ha="center", va="center", zorder=4)
    ax.text(qx + qw / 2, qy + 15.0, r"$q_j = s_T(t_j/\tau)$", fontsize=8.7, color=INK, ha="center", va="center", zorder=4)
    arrow(ax, tx1 + 1.0, qy + qh / 2, qx - 1.0, qy + qh / 2, color=BLUE, lw=0.85, scale=6.0)

    gx, gy, gw, gh = 99.5, 46.5, 66.0, 20.5
    rbox(ax, gx, gy, gw, gh, fc="white", ec="#94A3B8", lw=0.75, r=2.6, zorder=3)
    ax.text(gx + gw / 2, gy + 6.2, "Center crop", fontsize=6.6, color=SUB, ha="center", va="center", zorder=4)
    ax.text(gx + gw / 2, gy + 14.2, r"global $s_T(t^g)$", fontsize=8.7, color=INK, ha="center", va="center", zorder=4)
    arrow(ax, tx1 + 1.0, gy + gh / 2, gx - 1.0, gy + gh / 2, color="#64748B", lw=0.8, scale=6.0)

    ax.plot([px + 7.0, gx + gw - 16.0], [80.5, 80.5], color="#E2E8F0", lw=0.7, ls="--", zorder=1)

    sx0, sx1, sy0, sy1 = 8.5, 47.5, 88.5, 126.5
    arrow(ax, ix + isz / 2, iy + isz + 19.0, (sx0 + sx1) / 2, sy0 - 1.2, color=INK, lw=0.85, scale=6.2)
    trap_s = Polygon(
        [(sx0, sy0), (sx1, sy0 + 4.5), (sx1, sy1 - 4.5), (sx0, sy1)],
        closed=True, facecolor="#F1F5F9", edgecolor="#64748B", linewidth=0.85, zorder=3,
    )
    ax.add_patch(trap_s)
    ax.text((sx0 + sx1) / 2 - 0.8, (sy0 + sy1) / 2 - 7.4, "Student", fontsize=7.3, fontweight="bold",
            color=INK, ha="center", va="center", zorder=4)
    ax.text((sx0 + sx1) / 2 - 0.8, (sy0 + sy1) / 2 + 0.4, r"$1\times$ whole", fontsize=6.6,
            color=SUB, ha="center", va="center", zorder=4)
    ax.text((sx0 + sx1) / 2 - 0.8, (sy0 + sy1) / 2 + 7.6, "image pass", fontsize=6.6,
            color=SUB, ha="center", va="center", zorder=4)
    ax.text((sx0 + sx1) / 2, sy1 + 7.0, "MNv3-L / Swin-T", fontsize=6.5, color=MUTED, ha="center", va="center")

    fx, fy, fsz = 55.0, 96.0, 24.0
    rbox(ax, fx, fy, fsz, fsz, fc="white", ec="#64748B", lw=0.7, r=1.5, zorder=3)
    for k in range(1, 4):
        ax.plot([fx + fsz * k / 4, fx + fsz * k / 4], [fy, fy + fsz], color="#CBD5E1", lw=0.5, zorder=4)
        ax.plot([fx, fx + fsz], [fy + fsz * k / 4, fy + fsz * k / 4], color="#CBD5E1", lw=0.5, zorder=4)
    ax.add_patch(Rectangle((fx + fsz * 0.25, fy), fsz * 0.5, fsz * 0.5,
                           facecolor="#DBEAFE", edgecolor=BLUE, linewidth=0.8, zorder=5))
    ax.text(fx + fsz / 2, fy - 5.2, r"Map $F_p$", fontsize=8.7, color=SUB, ha="center", va="center")
    ax.text(fx + fsz / 2, fy + fsz + 5.8, r"head $h$", fontsize=6.6, color=MUTED, ha="center", va="center")
    arrow(ax, sx1 + 1.0, (sy0 + sy1) / 2, fx - 1.2, fy + fsz / 2, color=SUB, lw=0.85, scale=6.0)

    lgx, lgy, lgw, lgh = 89.5, 83.5, 76.0, 23.5
    rbox(ax, lgx, lgy, lgw, lgh, fc="white", ec="#94A3B8", lw=0.75, r=2.6, zorder=3)
    ax.text(lgx + lgw / 2, lgy + 7.0, r"Global $z$ (inference)", fontsize=6.8, fontweight="bold",
            color=INK, ha="center", va="center", zorder=4)
    ax.text(lgx + lgw / 2, lgy + 16.2, r"$L_G(z, y, t^g)$ [all arms]", fontsize=8.75,
            color=SUB, ha="center", va="center", zorder=4)
    arrow(ax, fx + fsz + 1.0, fy + 6.0, lgx - 1.0, lgy + lgh / 2, color=SUB, lw=0.8, scale=5.8)
    link_x = gx + gw - 9.5
    arrow(ax, link_x, gy + gh + 0.6, link_x, lgy - 0.6, color="#64748B", lw=0.75, ls="--", scale=5.6)

    lrx, lry, lrw, lrh = 89.5, 109.5, 76.0, 32.5
    rbox(ax, lrx, lry, lrw, lrh, fc="#FFFBEB", ec="#D97706", lw=0.85, r=2.6, zorder=3)
    ax.text(lrx + lrw / 2, lry + 5.5, r"9 pooled sites $z_j$", fontsize=8.75, fontweight="bold",
            color=INK, ha="center", va="center", zorder=4)
    ax.text(lrx + lrw / 2, lry + 20.5, r"$+\lambda\dfrac{T^2}{9}\sum_j \mathrm{KL}(r_j\Vert s_T(z_j))$",
            fontsize=8.7, color=INK, ha="center", va="center", zorder=4)
    arrow(ax, fx + fsz + 1.0, fy + 18.0, lrx - 1.0, lry + lrh / 2, color=BLUE, lw=0.85, scale=5.8)

    ax.text(px + pw / 2, height_pt - 9.0,
            r"Grid, $w_{jp}$, $L_G$ and $\lambda$ fixed; only $r_j$ varies.",
            fontsize=8.75, color=SUB, style="italic", ha="center", va="center")


def _draw_3x3_overlay(ax, x, y, size, *, focus_rc=(0, 1), focus_color=BLUE, dim_other=0.24):
    cell = size / 3.0
    for r in range(3):
        for c in range(3):
            cx, cy = x + c * cell, y + r * cell
            if (r, c) != focus_rc:
                ax.add_patch(Rectangle((cx, cy), cell, cell, facecolor="white",
                                       edgecolor="none", alpha=dim_other, zorder=4))
            ax.add_patch(Rectangle((cx, cy), cell, cell, facecolor="none",
                                   edgecolor="white", linewidth=0.55, alpha=0.88, zorder=5))
    fr, fc = focus_rc
    ax.add_patch(Rectangle((x + fc * cell, y + fr * cell), cell, cell,
                           facecolor="none", edgecolor=focus_color, linewidth=1.6, zorder=6))


def _draw_crop_overlay(ax, x, y, size, *, focus, focus_color, dim_other=0.24):
    """3x3 site lines over the image, with one true grid crop R_j highlighted.

    focus = (left, top) of the crop as fractions of the side; every R_j spans 1/2 x 1/2
    (views.grid_boxes: origins 0, 1/4, 1/2, extent 1/2). Outside the crop is dimmed.
    """
    fx, fy = x + focus[0] * size, y + focus[1] * size
    half = size / 2.0
    for rx, ry, rw, rh in (
        (x, y, size, fy - y),                              # above
        (x, fy + half, size, y + size - fy - half),        # below
        (x, fy, fx - x, half),                             # left
        (fx + half, fy, x + size - fx - half, half),       # right
    ):
        if rw > 0 and rh > 0:
            ax.add_patch(Rectangle((rx, ry), rw, rh, facecolor="white", edgecolor="none",
                                   alpha=dim_other, zorder=4))
    cell = size / 3.0
    for k in (1, 2):
        ax.plot([x + k * cell] * 2, [y, y + size], color="white", lw=0.55, alpha=0.88, zorder=5)
        ax.plot([x, x + size], [y + k * cell] * 2, color="white", lw=0.55, alpha=0.88, zorder=5)
    ax.add_patch(Rectangle((x, y), size, size, facecolor="none", edgecolor="white", linewidth=0.55,
                           alpha=0.88, zorder=5))
    ax.add_patch(Rectangle((fx, fy), half, half, facecolor="none", edgecolor=focus_color,
                           linewidth=1.6, zorder=6))


def draw_panel_b(ax, bird_own: np.ndarray, bird_donor: np.ndarray, height_pt: float):
    px, py, pw, ph = 175.0, 2.0, 210.0, height_pt - 4.0
    draw_panel_shell(ax, px, py, pw, ph, r"(b) Controlled Regional Target Substitutions ($r_j$)")

    arrow(ax, 166.2, 31.8, 179.0, 31.8, color=BLUE, lw=0.95, scale=6.5, zorder=8)
    arrow(ax, 179.0, 124.0, 166.2, 124.0, color="#D97706", lw=1.0, scale=6.5, zorder=8)
    ax.text(172.5, 117.5, r"$r_j$", fontsize=8.7, fontweight="bold", color="#92400E", ha="center", va="center")

    cards = [
        ("RegKL", r"$R$", r"$r_j = q_j$", BLUE, BLUE_BG, BLUE_BD, "Own image", "Aligned site",
         r"Img $\checkmark$  Pos $\checkmark$"),
        ("VFixed", r"$V$", r"$r_j = q_{\pi(j)}$", RED, RED_BG, RED_BD, "Own image", r"Deranged $\pi$",
         r"Img $\checkmark$  Pos $\times$"),
        ("Donor", r"$D$", r"$r_j = q^{\mathrm{don}}_j$", TEAL, TEAL_BG, TEAL_BD, r"Donor $x$′", "Aligned site",
         r"Img $\times$  Pos $\checkmark$"),
        ("ClassMean", r"$M$", r"$r_j = \bar{q}_{y,-k}$", INDIGO, INDIGO_BG, INDIGO_BD, "Class pool", "All 9 equal",
         r"Img $\times$  Pos $\times$"),
    ]

    cw, ch = 47.5, 87.0
    cy = 20.5
    xs = [px + 5.0 + i * (cw + 3.3) for i in range(4)]

    for i, (name, sym, formula, col, bg, bd, line1, line2, badge_txt) in enumerate(cards):
        cx = xs[i]
        rbox(ax, cx, cy, cw, ch, fc="white", ec=bd, lw=0.85, r=3.0, zorder=2)
        rbox(ax, cx + 0.4, cy + 0.4, cw - 0.8, 13.5, fc=bg, ec="none", r=2.6, zorder=3)
        ax.add_patch(Rectangle((cx + 0.4, cy + 9.0), cw - 0.8, 5.0, facecolor=bg, edgecolor="none", zorder=3))
        header_fs = 6.65 if name == "ClassMean" else 7.05
        ax.text(cx + cw / 2, cy + 7.2, f"{name} ({sym})", fontsize=header_fs, fontweight="bold",
                color=col, ha="center", va="center", zorder=4)
        ax.text(cx + cw / 2, cy + 21.2, formula, fontsize=8.7, color=INK, ha="center", va="center", zorder=4)

        isz = 28.0
        ix, iy = cx + (cw - isz) / 2, cy + 27.0
        cell = isz / 3.0

        if i == 0:
            draw_image_in_box(ax, bird_own, ix, iy, isz, ec=col, lw=0.8, zorder=3)
            _draw_3x3_overlay(ax, ix, iy, isz, focus_rc=(0, 1), focus_color=col, dim_other=0.25)
        elif i == 1:
            draw_image_in_box(ax, bird_own, ix, iy, isz, ec=col, lw=0.8, zorder=3)
            # Target site j: crop at (1/4, 0); its deranged source R_pi(j): crop at (1/2, 1/2).
            _draw_crop_overlay(ax, ix, iy, isz, focus=(0.25, 0.0), focus_color=col, dim_other=0.28)
            ax.add_patch(Rectangle((ix + isz / 2, iy + isz / 2), isz / 2, isz / 2,
                                   facecolor="none", edgecolor="#FDE047", linewidth=1.1, linestyle="--", zorder=6))
            arrow(ax, ix + 2.5 * cell, iy + 2.35 * cell, ix + 1.55 * cell, iy + 0.62 * cell,
                  color="white", lw=1.4, rad=-0.28, scale=6.0, zorder=7)
            arrow(ax, ix + 2.5 * cell, iy + 2.35 * cell, ix + 1.55 * cell, iy + 0.62 * cell,
                  color=col, lw=0.9, rad=-0.28, scale=5.6, zorder=8)
            arrow(ax, ix + 1.28 * cell, iy + 0.62 * cell, ix + 0.48 * cell, iy + 2.38 * cell,
                  color="white", lw=1.3, rad=0.25, scale=5.5, zorder=7)
            arrow(ax, ix + 1.28 * cell, iy + 0.62 * cell, ix + 0.48 * cell, iy + 2.38 * cell,
                  color=col, lw=0.8, rad=0.25, scale=5.2, zorder=8)
        elif i == 2:
            draw_image_in_box(ax, bird_donor, ix, iy, isz, ec=col, lw=0.8, zorder=3)
            _draw_3x3_overlay(ax, ix, iy, isz, focus_rc=(0, 1), focus_color=col, dim_other=0.20)
        else:
            rbox(ax, ix, iy, isz, isz, fc=INDIGO_BG, ec=col, lw=0.8, r=1.2, zorder=3)
            for r in range(3):
                for c in range(3):
                    cx0, cy0 = ix + c * cell, iy + r * cell
                    is_focus = (r, c) == (0, 1)
                    ax.add_patch(Rectangle(
                        (cx0 + 0.7, cy0 + 0.7), cell - 1.4, cell - 1.4,
                        facecolor=col if is_focus else "#C7D2FE",
                        edgecolor="white", linewidth=0.5, zorder=4,
                    ))
                    ax.text(cx0 + cell / 2, cy0 + cell / 2, r"$m$",
                            fontsize=6.6, fontweight="bold" if is_focus else "normal",
                            color="white" if is_focus else col, ha="center", va="center", zorder=5)

        ax.text(cx + cw / 2, cy + 60.5, line1, fontsize=6.8, fontweight="bold",
                color=INK, ha="center", va="center", zorder=4)
        ax.text(cx + cw / 2, cy + 68.0, line2, fontsize=6.55,
                color=SUB, ha="center", va="center", zorder=4)

        rbox(ax, cx + 2.6, cy + 73.0, cw - 5.2, 10.8, fc=bg, ec="none", r=2.0, zorder=3)
        ax.text(cx + cw / 2, cy + 78.5, badge_txt, fontsize=6.1, fontweight="bold",
                color=col, ha="center", va="center", zorder=4)

    dx, dy, dw, dh = px + 5.0, 110.0, pw - 10.0, 44.0
    rbox(ax, dx, dy, dw, dh, fc="white", ec=BORDER, lw=0.75, r=2.8, zorder=2)
    ax.text(dx + 5.5, dy + 7.2, "Paired Decompositions (shared seeds & test examples):",
            fontsize=6.8, fontweight="bold", color=SUB, ha="left", va="center", zorder=3)

    ax.text(dx + 5.5, dy + 17.8, "Ref.:", fontsize=6.8, fontweight="bold", color=BLUE, ha="left", va="center", zorder=3)
    ax.text(dx + 28.5, dy + 16.5, r"$M(R)\!-\!M(V)$", fontsize=6.9, color=BLUE, ha="left", va="center", zorder=3)
    ax.text(dx + 30.0, dy + 23.4, "(pairing adv.)", fontsize=6.1, color=MUTED, ha="left", va="center", zorder=3)
    ax.text(dx + 83.5, dy + 17.5, "=", fontsize=7.1, color=INK, ha="center", va="center", zorder=3)
    ax.text(dx + 90.5, dy + 16.5, r"$[M(R)\!-\!M(G)]$", fontsize=6.9, color=INK, ha="left", va="center", zorder=3)
    ax.text(dx + 98.5, dy + 23.4, "(net gain)", fontsize=6.1, color=MUTED, ha="left", va="center", zorder=3)
    ax.text(dx + 144.5, dy + 17.5, r"$-$", fontsize=7.1, color=INK, ha="center", va="center", zorder=3)
    ax.text(dx + 150.0, dy + 16.5, r"$[M(V)\!-\!M(G)]$", fontsize=6.9, color=RED, ha="left", va="center", zorder=3)
    ax.text(dx + 154.0, dy + 23.4, "(mismatch)", fontsize=6.1, color=RED, ha="left", va="center", zorder=3)

    ax.text(dx + 5.5, dy + 32.5, "Img.:", fontsize=6.8, fontweight="bold", color=TEAL, ha="left", va="center", zorder=3)
    ax.text(dx + 28.5, dy + 31.2, r"$M(R)\!-\!M(G)$", fontsize=6.9, color=INK, ha="left", va="center", zorder=3)
    ax.text(dx + 35.0, dy + 38.1, "(net gain)", fontsize=6.1, color=MUTED, ha="left", va="center", zorder=3)
    ax.text(dx + 83.5, dy + 32.2, "=", fontsize=7.1, color=INK, ha="center", va="center", zorder=3)
    ax.text(dx + 90.5, dy + 31.2, r"$[M(R)\!-\!M(D)]$", fontsize=6.9, color=BLUE, ha="left", va="center", zorder=3)
    ax.text(dx + 95.5, dy + 38.1, "(subst. cost)", fontsize=6.1, color=BLUE, ha="left", va="center", zorder=3)
    ax.text(dx + 144.5, dy + 32.2, "+", fontsize=7.1, color=INK, ha="center", va="center", zorder=3)
    ax.text(dx + 150.0, dy + 31.2, r"$[M(D)\!-\!M(G)]$", fontsize=6.9, color=TEAL, ha="left", va="center", zorder=3)
    ax.text(dx + 154.0, dy + 38.1, "(borrowed)", fontsize=6.1, color=TEAL, ha="left", va="center", zorder=3)


def draw_panel_c(ax, height_pt: float):
    px, py, pw, ph = 390.0, 2.0, 112.5, height_pt - 4.0
    draw_panel_shell(ax, px, py, pw, ph, "(c) Inside ClassMean")

    arrow(ax, 381.0, 68.0, 392.5, 68.0, color=INDIGO, lw=0.9, scale=6.2, zorder=8)
    ax.text(px + pw / 2, 23.5, r"Fix true-class mass $r[y]=m[y]$",
            fontsize=6.9, style="italic", color=SUB, ha="center", va="center")

    nt_colors = ["#0EA5E9", "#F97316", "#10B981", "#EAB308", "#EC4899"]
    true_mass = 0.44
    tail_orig = [0.24, 0.14, 0.09, 0.05, 0.04]
    perm_idx = [2, 0, 4, 1, 3]
    tail_perm = [tail_orig[k] for k in perm_idx]
    colors_perm = [nt_colors[k] for k in perm_idx]
    tail_flat = [sum(tail_orig) / len(tail_orig)] * 5

    rows = [
        ("ClassMean", r"$r[c]=m[c]$", tail_orig, nt_colors, 30.0),
        ("Perm", r"$r[\sigma_y(c)]=m[c]$", tail_perm, colors_perm, 72.0),
        ("Flat", r"$r[c]=\frac{1-m[y]}{C-1}$", tail_flat, ["#94A3B8"] * 5, 114.0),
    ]

    chart_x0 = px + 6.5
    chart_w = 78.5
    bar_w = 8.8
    gap = 2.6
    max_h = 18.0

    true_bar_cx = chart_x0 + 4.8 + bar_w / 2
    ax.plot([true_bar_cx, true_bar_cx], [42.0, 149.0], color=INDIGO, lw=0.65, ls=":", alpha=0.55, zorder=1)

    for title, eq, tail, cols, ry in rows:
        rbox(ax, chart_x0, ry, chart_w, 39.0, fc="white", ec=BORDER, lw=0.7, r=2.4, zorder=2)
        ax.text(chart_x0 + 3.8, ry + 6.8, title, fontsize=6.85, fontweight="bold",
                color=INDIGO if title == "ClassMean" else INK, ha="left", va="center", zorder=4)
        ax.text(chart_x0 + chart_w - 3.2, ry + (8.8 if title == "Flat" else 6.8), eq,
                fontsize=6.75 if title == "ClassMean" else 8.7, color=SUB, ha="right", va="center", zorder=4)

        base_y = ry + 32.2
        ax.plot([chart_x0 + 3.2, chart_x0 + chart_w - 3.2], [base_y, base_y], color="#94A3B8", lw=0.65, zorder=3)

        th = (true_mass / 0.46) * max_h
        bx0 = chart_x0 + 4.8
        ax.add_patch(Rectangle((bx0, base_y - th), bar_w, th, facecolor=INDIGO, edgecolor="none", zorder=4))
        ax.text(bx0 + bar_w / 2, base_y + 3.4, r"$y$", fontsize=6.1, fontweight="bold",
                color=INDIGO, ha="center", va="center", zorder=4)

        sep_x = bx0 + bar_w + 2.8
        ax.plot([sep_x, sep_x], [base_y - max_h + 1.5, base_y + 1.0], color="#CBD5E1", lw=0.6, ls="--", zorder=3)

        for k, (val, bc) in enumerate(zip(tail, cols, strict=True)):
            bh = (val / 0.46) * max_h
            bx = sep_x + 2.6 + k * (bar_w - 0.6 + gap - 0.7)
            ax.add_patch(Rectangle((bx, base_y - bh), bar_w - 0.8, bh, facecolor=bc, edgecolor="none", alpha=0.92, zorder=4))
        ax.text(sep_x + 25.0, base_y + 3.4, r"non-target $c \neq y$", fontsize=6.1, color=MUTED, ha="center", va="center", zorder=4)

    rx = chart_x0 + chart_w + 3.2
    arrow(ax, rx + 3.0, 51.0, rx + 3.0, 87.0, color=TEAL, lw=0.9, style="<|-|>", scale=5.6, zorder=5)
    ax.text(rx + 6.5, 69.0, "Identity", fontsize=6.7, fontweight="bold", color=TEAL, ha="left", va="center", rotation=90)
    ax.text(rx + 13.8, 69.0, "(names)", fontsize=6.1, color=MUTED, ha="left", va="center", rotation=90)

    arrow(ax, rx + 3.0, 93.0, rx + 3.0, 129.0, color=RED, lw=0.9, style="<|-|>", scale=5.6, zorder=5)
    ax.text(rx + 6.5, 111.0, "Shape", fontsize=6.7, fontweight="bold", color=RED, ha="left", va="center", rotation=90)
    ax.text(rx + 13.8, 111.0, "(tail)", fontsize=6.1, color=MUTED, ha="left", va="center", rotation=90)


def build_figure() -> plt.Figure:
    width_in = 7.00
    height_pt = 159.0
    height_in = height_pt / 72.0

    bird_own = load_square_image(ASSETS / "bird_example.jpg", size=360)
    bird_receiver = load_portrait_image(ASSETS / "bird_example.jpg", height=360)
    bird_donor = load_square_image(ASSETS / "bird_donor.jpg", size=360, brighten=1.06)

    fig = plt.figure(figsize=(width_in, height_in))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 504.0), ylim=(height_pt, 0))
    ax.set_axis_off()

    draw_panel_a(ax, bird_receiver, height_pt)
    draw_panel_b(ax, bird_own, bird_donor, height_pt)
    draw_panel_c(ax, height_pt)
    return fig


def main():
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context(STYLE):
        fig = build_figure()
        fig.savefig(
            OUT_PDF,
            format="pdf",
            metadata={"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"},
        )
        plt.close(fig)
    print(f"Wrote {OUT_PDF}")


if __name__ == "__main__":
    main()
