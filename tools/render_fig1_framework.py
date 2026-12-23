"""Render Figure 1 (fig_framework.pdf), one column wide (243 pt).

Top row: image region behind the teacher target. Bottom row: student region it supervises.
Coordinates are PDF points from the top left. Every photo is drawn resized to a square, as the student
sees it. Regions follow views.grid_boxes: half the width and height, with origins at 0, 1/4 and 1/2.

The photos are CUB-200-2011 training images of class 191 (Red-headed Woodpecker), named by image ID.
Image 11235 is in fold 1. Its donor under single_targets.select_donors is 11248 (fold 3), and its
VFixed cycle, perms.nine_cycle(11235, SALT_VFIXED), pairs site 0 with crop 8.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
ASSETS = REPO / "paper/ijcai2027/figures/assets"
OUT_PDF = REPO / "paper/ijcai2027/figures/generated_test/fig_framework.pdf"
OWN, DONOR = ASSETS / "cub_11235.jpg", ASSETS / "cub_11248.jpg"
CLASS = [ASSETS / "cub_11244.jpg", DONOR, ASSETS / "cub_11236.jpg"]     # front to back; folds 4, 3 and 3

# letter, name, which part of which image the teacher target comes from
ARMS = [
    ("G", "global only", "center crop"),
    ("M", "+ class mean", "all crops"),
    ("R", "+ aligned", "same site"),
    ("D", "+ donor", "other image"),
    ("V", "+ misplaced", "other site"),
]
ROWS = [("Teacher", "frozen"), ("Student", "one pass")]
CONTRASTS = [("G", "R", "net gain", 0), ("R", "V", "pairing advantage", 0), ("M", "R", "alignment over class mean", 1)]

SITE, OTHER = (0.0, 0.0), (0.5, 0.5)       # site 0, and the crop that V assigns to it
INK, SUB = "#1A1A1A", "#475569"
BLUE, BLUE_BAND = "#23578F", "#E6F0FA"
ORANGE, ORANGE_BAND, ORANGE_INK = "#D2690E", "#FEF3E2", "#8A4308"
SMALL, ROW_NAME, LETTER = 7.6, 8.6, 10.0   # font sizes in points
STYLE = {
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "STIX Two Text"],
    "mathtext.fontset": "stix", "pdf.fonttype": 42, "text.color": INK,
}


def load(path, px=260):
    return np.asarray(Image.open(path).convert("RGB").resize((px, px), Image.Resampling.LANCZOS))


def center_crop_box(path):
    """Center crop of views.teacher_center_crop as fractions (left, top, width, height) of the photo."""
    with Image.open(path) as im:
        w, h = min(im.size) / im.width, min(im.size) / im.height
    return (1 - w) / 2, (1 - h) / 2, w, h


def student_input(img, region):
    """Blue monochrome input: strong inside the supervised region (left, top, size), faint outside."""
    gray = (img @ np.array([0.299, 0.587, 0.114]) / 255.0)[..., None]
    faint = np.array([150, 178, 208]) + np.array([96, 71, 45]) * gray ** 0.8
    strong = np.array([18, 52, 98]) + np.array([214, 188, 153]) * gray ** 0.75
    a, b, c = (round(v * img.shape[0]) for v in region)
    faint[b:b + c, a:a + c] = strong[b:b + c, a:a + c]
    return faint.astype(np.uint8)


def image(ax, img, x, y, s):
    ax.imshow(img, extent=(x, x + s, y + s, y), interpolation="none", zorder=3)


def frame(ax, x, y, w, h, color):
    for ec, lw, z in (("white", 2.3, 6), (color, 1.2, 7)):
        ax.add_patch(Rectangle((x, y), w, h, fc="none", ec=ec, lw=lw, zorder=z))


def arrow(ax, x0, y0, x1, y1, head=True, lw=1.1):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>" if head else "-", mutation_scale=7,
                                 lw=lw, color=ORANGE, shrinkA=0, shrinkB=0, zorder=9))


def label(ax, x, y, text, **kw):
    return ax.text(x, y, text, **{"ha": "center", "va": "center", "fontsize": SMALL, "zorder": 9, **kw})


def teacher_view(ax, arm, own, donor, pool, x, y, s):
    if arm == "M":                         # crops of several same-class images
        d = 2.6
        t = s - 2 * d
        for k in (2, 1, 0):
            image(ax, pool[k], x + k * d, y + (2 - k) * d, t)
            ax.add_patch(Rectangle((x + k * d, y + (2 - k) * d), t, t, fc="none", ec=ORANGE, lw=0.8, zorder=3))
        for left, top in ((0, 0), (0.5, 0), (0, 0.5), (0.5, 0.5), (0.25, 0.25)):
            ax.add_patch(Rectangle((x + left * t, y + 2 * d + top * t), t / 2, t / 2, fc="none", ec=ORANGE, lw=0.8, zorder=6))
        return
    image(ax, donor if arm == "D" else own, x, y, s)
    left, top, w, h = {"G": center_crop_box(OWN), "V": (*OTHER, 0.5, 0.5)}.get(arm, (*SITE, 0.5, 0.5))
    frame(ax, x + left * s, y + top * s, w * s, h * s, ORANGE)


def student_view(ax, arm, own, x, y, s):
    left, top, size = (0, 0, 1) if arm == "G" else (*SITE, 0.5)
    image(ax, student_input(own, (left, top, size)), x, y, s)
    for k in (0.25, 0.5, 0.75):
        ax.plot([x + k * s] * 2, [y, y + s], color="white", lw=0.55, zorder=4)
        ax.plot([x, x + s], [y + k * s] * 2, color="white", lw=0.55, zorder=4)
    frame(ax, x + left * s, y + top * s, size * s, size * s, BLUE)


def bracket(ax, xa, xb, y, text, tick=4.2, gap=3.0):
    """Name a contrast between two columns: inside the line if the name fits, otherwise to its right."""
    fig, line = ax.figure, dict(color=INK, lw=0.8, solid_joinstyle="miter", zorder=5)
    t = label(ax, (xa + xb) / 2, y, text)
    half = t.get_window_extent(fig.canvas.get_renderer()).width * 72 / fig.dpi / 2 + gap
    if 2 * half + 12 <= xb - xa:
        mid = (xa + xb) / 2
        ax.plot([xa, xa, mid - half], [y - tick, y, y], **line)
        ax.plot([mid + half, xb, xb], [y, y, y - tick], **line)
    else:
        ax.plot([xa, xa, xb, xb], [y - tick, y, y, y - tick], **line)
        t.set(x=xb + 5, ha="left")


def draw(width=243.0, label_w=22.0, group_gap=5.0, s=37.0):
    top, pad, note_h, gap = 22.0, 3.6, 9.0, 13.0
    y_t = top + pad
    y_s = y_t + s + note_h + 2 * pad + gap
    y_b = y_s + s + pad
    height = y_b + 24.0
    fig = plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes((0, 0, 1, 1))
    cw = (width - label_w - group_gap - 1.0) / 5
    xc = {a[0]: label_w + cw * (i + 0.5) + (group_gap if i > 2 else 0) for i, a in enumerate(ARMS)}

    own, donor, pool = load(OWN), load(DONOR), [load(p) for p in CLASS]

    bands = ((top, s + note_h + 2 * pad, ORANGE_BAND, ORANGE), (y_s - pad, s + 2 * pad, BLUE_BAND, BLUE))
    for (name, note), (y, h, fc, color) in zip(ROWS, bands, strict=True):
        ax.add_patch(FancyBboxPatch((0.4, y), width - 0.8, h, boxstyle="round,pad=0,rounding_size=3", fc=fc, ec="none", zorder=0))
        label(ax, 6.6, y + h / 2, name, color=color, fontweight="bold", fontsize=ROW_NAME, rotation=90)
        label(ax, 15.4, y + h / 2, note, color=color, rotation=90)
    x = (xc["R"] + xc["D"]) / 2
    ax.plot([x, x], [3, y_b], color="#94A3B8", lw=0.6, ls=(0, (2.2, 2.2)), zorder=1)

    for arm, name, note in ARMS:
        x = xc[arm]
        label(ax, x, 5.6, f"${arm}$", fontsize=LETTER)
        label(ax, x, 15.6, name, color=SUB)
        teacher_view(ax, arm, own, donor, pool, x - s / 2, y_t, s)
        label(ax, x, y_t + s + 6.2, note, color=ORANGE_INK)
        student_view(ax, arm, own, x - s / 2, y_s, s)
        ya, yb = y_t + s + note_h + 3.8, y_s - 1.6
        xs = x if arm == "G" else x + (SITE[0] - 0.25) * s               # center of the supervised region
        if arm == "M":
            for dx in (-9, 0, 9):
                arrow(ax, xs + dx, ya, xs, ya + 5.4, head=False, lw=0.95)
            arrow(ax, xs, ya + 5.2, xs, yb)
        else:
            arrow(ax, xs + (OTHER[0] - SITE[0]) * s if arm == "V" else xs, ya, xs, yb)

    for a, b, name, row in CONTRASTS:      # brackets that meet at R keep a small gap
        bracket(ax, xc[a] + 1.5 * (a == "R"), xc[b] - 1.5 * (b == "R" and row == 0), y_b + 8.0 + 11.0 * row, name)
    ax.set(xlim=(0, width), ylim=(height, 0), aspect="auto")
    ax.set_axis_off()
    return fig


def main():
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context(STYLE):
        fig = draw()
        fig.savefig(OUT_PDF, metadata={"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"})
        plt.close(fig)
    print(f"Wrote {OUT_PDF}")


if __name__ == "__main__":
    main()
