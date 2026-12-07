"""Single-column forest plots of the reported validation contrasts."""
from __future__ import annotations

from io import BytesIO

from tools.paper_tables_figures import canvas

# Okabe-Ito blue and vermilion, with distinct symbols for monochrome printing.
DATASET_STYLES = (
    ("cub", "CUB", "#0072B2", "o", -0.16),
    ("aircraft", "Aircraft", "#D55E00", "D", 0.16),
)


def pair(contrasts, group, comparison, teacher="dinov2"):
    return {ds: contrasts[f"{group}/{ds}/{teacher}/{comparison}"] for ds, *_ in DATASET_STYLES}


def forest(panels, title, sources):
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator
    from matplotlib.transforms import blended_transform_factory

    nrows = sum(len(rows) for _, rows in panels)
    height = 1.05 + 0.33 * nrows + 0.32 * len(panels)
    with canvas(height) as fig:
        ax = fig.subplots()
        fig.subplots_adjust(left=0.49, right=0.97, top=1 - 0.12 / height, bottom=0.94 / height)
        ax.spines[["left", "top", "right"]].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#DFE4E8", linewidth=0.5, linestyle=":")
        ax.axvline(0, color="#58616A", linewidth=0.85, linestyle="--")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.set_xlabel("Macro recall difference (pp)")
        ax.tick_params(axis="y", length=0, pad=5)
        labels, positions = [], []
        y = 0
        heading_coords = blended_transform_factory(fig.transFigure, ax.transData)
        for heading, rows in panels:
            ax.text(0.02, y, heading, transform=heading_coords,
                    va="center", weight="bold", fontsize=8.1, color="#202B34")
            for label, points in rows:
                y += 1
                positions.append(y)
                labels.append(label)
                for dataset, _, color, marker, offset in DATASET_STYLES:
                    estimate = points[dataset]
                    lo, hi = estimate["interval_pp"]
                    ax.hlines(y + offset, lo, hi, color=color, linewidth=1.35)
                    ax.plot([lo, hi], [y + offset] * 2, "|", color=color, markersize=3.6)
                    ax.plot(estimate["mean_pp"], y + offset, marker, color=color, markersize=4,
                            markeredgecolor="white", markeredgewidth=0.4)
            y += 1.15
        ax.set_yticks(positions, labels)
        ax.set_ylim(positions[-1] + 0.60, -0.45)
        ax.margins(x=0.08)
        handles = [Line2D([], [], marker=m, color=c, linewidth=1.35, markersize=4, label=name)
                   for _, name, c, m, _ in DATASET_STYLES]
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.015),
                   ncol=2, frameon=False, title="Mean and 95% paired bootstrap interval",
                   title_fontsize=7.2, handlelength=1.8, columnspacing=1.5)
        metadata = {
            "Title": title,
            "Creator": "tools/paper_exploration.py (generated, do not edit by hand)",
            "Subject": "\n".join(f"Source: {p.as_posix()}" for p in sources),
            "CreationDate": None,
            "ModDate": None,
        }
        stream = BytesIO()
        fig.savefig(stream, format="pdf", metadata=metadata)
        return stream.getvalue()


def decomposition(diag, version_a, sources):
    panels = [
        ("D2   Replay controls", [
            ("Replay − uniform KL", pair(diag, "D2", "crop_replay-region_uniform")),
            ("Replay − deploy grid", pair(diag, "D2", "crop_replay-crop_replay_deploy_grid")),
            ("Replay − overview", pair(diag, "D2", "crop_replay-crop_replay_overview")),
            ("Hard replay − G", pair(diag, "D2", "crop_replay_hard-G")),
            ("Replay − G", pair(diag, "D2", "crop_replay-G")),
        ]),
        ("E1   Position mismatch", [
            ("Replay − mismatch", pair(version_a, "E1", "crop_replay-crop_replay_vfixed")),
            ("Mismatch − G", pair(version_a, "E1", "crop_replay_vfixed-G")),
        ]),
        ("E2   Teacher × target", [
            ("(Hard − soft), ViT − DINOv2", pair(version_a, "E2", "H", "vitb16-dinov2")),
        ]),
    ]
    return forest(panels, "Replay and target correspondence on validation data", sources)


def mechanisms(diag, version_c, sources):
    groups = {key.split("/", 1)[0] for key in version_c}
    panels = []
    if "E3" in groups:
        panels.append(("E3   Deployment-grid scale", [
            ("352 px − 176 px", pair(version_c, "E3", "crop_replay_deploy_grid-crop_replay_deploy_176")),
            ("176 px − uniform KL", pair(version_c, "E3", "crop_replay_deploy_176-region_uniform")),
            ("352 px − uniform KL", pair(version_c, "E3", "crop_replay_deploy_grid-region_uniform")),
        ]))
    if "E4" in groups:
        panels.extend([
            ("E4   Replay minus uniform KL", [
                ("Standard recipe (D2)", pair(diag, "D2", "crop_replay-region_uniform")),
                ("Modern fine-tuning", pair(version_c, "E4", "crop_replay-region_uniform")),
            ]),
            ("E4   Replay minus whole-image KD", [
                ("Standard recipe (D2)", pair(diag, "D2", "crop_replay-G")),
                ("Modern fine-tuning", pair(version_c, "E4", "crop_replay-G_modern")),
                ("Modern with RRC control", pair(version_c, "E4", "crop_replay-G_modern_rrc")),
            ]),
        ])
    if not panels:
        raise ValueError("missing E3 and E4 contrasts for mechanism figure")
    return forest(panels, "Grid scale and fine-tuning recipes on validation data", sources)
