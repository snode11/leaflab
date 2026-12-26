"""Render Figure 1 (fig_framework.pdf), one column wide (243 pt).

One column per arm. Its 3 x 3 grid shows what the teacher supplies at the nine regional sites, drawn as the crop
behind each target. Below, the parts every arm shares: the global target and one whole-image student pass.
Coordinates are PDF points from the top left. Every photo is drawn resized to a square, as the student sees it.
Crops follow views.grid_boxes: half the width and height, with origins at 0, 1/4 and 1/2.

The photos are CUB-200-2011 training images of class 191 (Red-headed Woodpecker), named by image ID.
Image 11235 is in fold 1. Its donor under single_targets.select_donors is 11248 (fold 3), and its
VFixed cycle, perms.nine_cycle(11235, SALT_VFIXED), assigns crop CYCLE[j] to site j.
The class mean averages teacher predictions, not pixels. Its tile is a symbol made of strips from three of the photos.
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
CLASS = [ASSETS / "cub_11244.jpg", DONOR, ASSETS / "cub_11236.jpg"]     # folds 4, 3 and 3
CYCLE = (8, 4, 1, 7, 5, 3, 2, 0, 6)

# letter, name, what the nine sites receive, column center, grid size
ARMS = [
    ("G", "global only", "none", 44.0, 45.0),
    ("R", "+ aligned", "nine crops", 93.5, 45.0),
    ("M", "+ class mean", "one average", 143.0, 45.0),
    ("D", "+ donor", "other image", 189.0, 32.0),
    ("V", "+ misplaced", "shuffled", 225.0, 32.0),
]
CONTROLS = "DV"
TESTS = [("G", "R", "Test 1"), ("R", "M", "Test 2")]

INK, SUB, MUTED, RULE = "#1A1A1A", "#475569", "#64748B", "#94A3B8"
BLUE, BLUE_BAND = "#23578F", "#E6F0FA"
ORANGE, ORANGE_BAND, ORANGE_INK = "#D2690E", "#FEF3E2", "#8A4308"
TINY, SMALL, ROW_NAME, LETTER = 7.0, 7.6, 8.6, 10.0   # font sizes in points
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


def student_input(img):
    """Blue monochrome version of the student's input."""
    gray = (img @ np.array([0.299, 0.587, 0.114]) / 255.0)[..., None]
    return (np.array([18, 52, 98]) + np.array([214, 188, 153]) * gray ** 0.75).astype(np.uint8)


def site_crop(img, k):
    """Crop k of the nine, in row-major order."""
    n = img.shape[0]
    left, top = k % 3 * n // 4, k // 3 * n // 4
    return img[top:top + n // 2, left:left + n // 2]


def class_tile(pool):
    """Symbol for the class mean: one vertical strip from the middle of each photo."""
    n = pool[0].shape[0]
    return np.concatenate([p[n // 8:n // 8 + n // 2, n // 4 + i * n // 6:n // 4 + (i + 1) * n // 6]
                           for i, p in enumerate(pool)], axis=1)


def image(ax, img, x, y, s):
    ax.imshow(img, extent=(x, x + s, y + s, y), interpolation="none", zorder=3)


def frame(ax, x, y, w, h, color):
    for ec, lw, z in (("white", 2.3, 6), (color, 1.2, 7)):
        ax.add_patch(Rectangle((x, y), w, h, fc="none", ec=ec, lw=lw, zorder=z))


def band(ax, x0, y0, x1, y1, color):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=3", fc=color, ec="none", zorder=0))


def arrow(ax, x0, y0, x1, y1):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=7, lw=1.1, color=ORANGE,
                                 shrinkA=0, shrinkB=0, zorder=9))


def label(ax, x, y, text, **kw):
    return ax.text(x, y, text, **{"ha": "center", "va": "center", "fontsize": SMALL, "zorder": 9, **kw})


def bracket(ax, xa, xb, y, text, tick=6.2, gap=3.0):
    """Name a comparison of two columns; the name interrupts the line and the ticks point down to the columns."""
    fig, line = ax.figure, dict(color=INK, lw=1.0, solid_joinstyle="miter", zorder=5)
    t = label(ax, (xa + xb) / 2, y, text, fontsize=ROW_NAME, fontweight="bold")
    half = t.get_window_extent(fig.canvas.get_renderer()).width * 72 / fig.dpi / 2 + gap
    mid = (xa + xb) / 2
    ax.plot([xa, xa, mid - half], [y + tick, y, y], **line)
    ax.plot([mid + half, xb, xb], [y, y, y + tick], **line)


def site_targets(ax, arm, own, donor, pool, x, y, s, gap, lw):
    """The nine regional targets of one arm; empty dashed sites receive none."""
    t = (s - 2 * gap) / 3
    for j in range(9):
        cx, cy = x + j % 3 * (t + gap), y + j // 3 * (t + gap)
        if arm == "G":
            ax.add_patch(Rectangle((cx, cy), t, t, fc="white", ec=RULE, lw=0.5, ls=(0, (2, 1.5)), zorder=3))
            continue
        tile = {"R": lambda: site_crop(own, j), "M": lambda: class_tile(pool),
                "D": lambda: site_crop(donor, j), "V": lambda: site_crop(own, CYCLE[j])}[arm]()
        image(ax, tile, cx, cy, t)
        ax.add_patch(Rectangle((cx, cy), t, t, fc="none", ec=ORANGE, lw=lw, zorder=4))


def draw(width=243.0, height=150.0):
    top, grid_h = 36.4, 45.0                      # teacher band and the tallest grid
    bottom = top + grid_h + 16.4
    shared_top, s = height - 35.4, 27.0           # row shared by all arms, and its photo size
    fig = plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, width), ylim=(height, 0), aspect="auto")
    ax.set_axis_off()
    own, donor, pool = load(OWN), load(DONOR), [load(p) for p in CLASS]
    xc = {arm: x for arm, _, _, x, _ in ARMS}

    band(ax, 0.4, top, width - 0.4, bottom, ORANGE_BAND)
    band(ax, 0.4, top + 10, 66.4, height - 0.4, ORANGE_BAND)       # the global target continues the teacher band
    y = (top + bottom) / 2
    label(ax, 6.0, y, "Teacher", color=ORANGE, fontweight="bold", fontsize=ROW_NAME, rotation=90)
    label(ax, 14.2, y, "nine sites", color=ORANGE, rotation=90)

    for a, b, name in TESTS:                      # both tests end at R
        bracket(ax, xc[a] + 6 * (a == "R"), xc[b] - 6 * (b == "R"), 5.0, name)
    x0, x1 = xc["D"] - 17, xc["V"] + 17.5
    label(ax, (x0 + x1) / 2, 5.0, "controls", color=MUTED, fontsize=8.0, style="italic")
    ax.plot([x0, x1], [11.6, 11.6], color=RULE, lw=0.6)

    for arm, name, note, x, size in ARMS:
        control = arm in CONTROLS
        color, font = (SUB, TINY) if control else (INK, SMALL)
        label(ax, x, 19.0, f"${arm}$", fontsize=LETTER - control, color=color)
        label(ax, x, 29.6, name, color=color, fontsize=font)
        site_targets(ax, arm, own, donor, pool, x - size / 2, top + 3.6 + (grid_h - size) / 2, size,
                     gap=1.0 if control else 1.3, lw=0.55 if control else 0.7)
        label(ax, x, bottom - 6.4, note, color=ORANGE_INK, fontsize=font)

    # global target and student pass, the same in every arm
    y, xg, xs = (shared_top + height - 0.4 - s) / 2, xc["G"] - s / 2, xc["M"] - s / 2
    mid = y + s / 2
    band(ax, xs - 5, shared_top, width - 0.4, height - 0.4, BLUE_BAND)
    label(ax, 14.2, mid, "global", color=ORANGE, rotation=90)
    image(ax, own, xg, y, s)
    left, up, w, h = center_crop_box(OWN)
    frame(ax, xg + left * s, y + up * s, w * s, h * s, ORANGE)
    arrow(ax, 69, mid, xs - 1.6, mid)
    label(ax, 95.5, mid - 6.4, "every arm", color=ORANGE_INK)
    image(ax, student_input(own), xs, y, s)
    for k in (0.25, 0.5, 0.75):
        ax.plot([xs + k * s] * 2, [y, y + s], color="white", lw=0.5, zorder=4)
        ax.plot([xs, xs + s], [y + k * s] * 2, color="white", lw=0.5, zorder=4)
    frame(ax, xs, y, s, s, BLUE)
    label(ax, xs + s + 8, mid - 5.2, "Student", color=BLUE, fontsize=ROW_NAME, fontweight="bold", ha="left")
    label(ax, xs + s + 8, mid + 5.6, "one pass", color=BLUE, ha="left")

    # the regional targets of any one arm supervise the same student
    y0, y1 = bottom + 1.5, bottom + 6.5
    line = dict(color=ORANGE, lw=1.1, solid_capstyle="butt", solid_joinstyle="miter", zorder=8)
    ax.plot([xc["R"], xc["R"], xc["V"], xc["V"]], [y0, y1, y1, y0], **line)
    ax.plot([xc["D"]] * 2, [y0, y1], **line)
    arrow(ax, xc["M"], y0, xc["M"], y - 1.6)
    ax.set(xlim=(0, width), ylim=(height, 0), aspect="auto")       # imshow resets the limits
    return fig


def main():
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context(STYLE):
        fig = draw()
        # Window backends round the figure to whole pixels, so the page size is set again.
        fig.set_size_inches(243.0 / 72, 150.0 / 72, forward=False)
        fig.savefig(OUT_PDF, metadata={"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"})
        plt.close(fig)
    print(f"Wrote {OUT_PDF}")


if __name__ == "__main__":
    main()
