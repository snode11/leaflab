"""Single-column vector figures. The PDF Subject contains the exact source paths."""
from __future__ import annotations

from contextlib import contextmanager

from tools import paper_step3 as step3
from tools import paper_tables_data as data


@contextmanager
def canvas(height):
    # Defer matplotlib imports until the driver has installed a temporary cache.
    import matplotlib as mpl
    from matplotlib.figure import Figure

    with mpl.rc_context({
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#475569",
        "axes.labelcolor": "#1E293B",
        "axes.labelsize": 8,
        "axes.titlesize": 8.5,
        "xtick.color": "#334155",
        "ytick.color": "#1E293B",
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.8,
        "legend.fontsize": 7.2,
        "axes.linewidth": 0.65,
        "text.color": "#1E293B",
        "text.usetex": False,
        "pdf.fonttype": 42,
        "pdf.use14corefonts": False,
        "savefig.bbox": None,
    }):
        yield Figure(figsize=(3.3, height), facecolor="white")


def save(fig, dest, sources):
    metadata = {"Title": data.CAPTION, "Subject": "\n".join(f"Source: {p.as_posix()}" for p in sources),
                "CreationDate": None, "ModDate": None}
    fig.savefig(dest, format="pdf", metadata=metadata)


def cost_plot(points, sources, dest):
    # Okabe-Ito colorblind-safe palette with redundant marker shapes.
    styles = {
        data.SMALL: ("#0072B2", "o", "MobileNetV3-Small B"),
        data.LARGE: ("#D55E00", "s", "MobileNetV3-Large"),
        data.EFFB0: ("#009E73", "^", "EfficientNet-B0"),
    }
    with canvas(2.25) as fig:
        ax = fig.subplots()
        fig.subplots_adjust(left=0.185, bottom=0.195, right=0.965, top=0.935)
        ax.set(xlabel="MACs per image (millions)", ylabel="CUB val. macro recall (%, 5 seeds)")
        ax.grid(axis="both", color="#E2E8F0", linewidth=0.55, linestyle="--")
        ax.set_axisbelow(True)
        ax.margins(x=0.18, y=0.25)
        for key, (macs, mr) in points.items():
            color, marker, name = styles[key]
            label = f"{name} ({key[1]}×{key[2]})"
            ax.plot(macs, mr, marker, color=color, markersize=6.2,
                    markeredgecolor="white", markeredgewidth=0.75, label=label, zorder=4)
            ax.annotate(
                f"{mr:.2f}%",
                (macs, mr),
                xytext=(0, 7.5),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.6,
                fontweight="bold",
                color="#0F172A",
            )
        legend = ax.legend(
            loc="lower left",
            frameon=True,
            facecolor="white",
            edgecolor="#CBD5E1",
            framealpha=0.95,
            borderpad=0.45,
            labelspacing=0.35,
            handletextpad=0.35,
            handlelength=1.1,
        )
        legend.get_frame().set_linewidth(0.55)
        save(fig, dest, sources)


def step3_plot(report, dest):
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator
    from matplotlib.transforms import blended_transform_factory

    panels, used = {}, []
    for dataset in ("cub", "aircraft"):
        setting = f"{dataset}_dinov2_mnv3l"
        rows = []
        # RET is the additional mechanism contrast paired to exactly the same main C*.
        for group in ("main", "mechanism"):
            block = report["groups"][group][setting]
            for c in block["contrasts"]:
                if c["comparator"] == report["comparator"]:
                    rows.append(c)
                    used.extend(block["methods"][m] for m in (c["method"], c["comparator"]))
        panels[dataset] = rows

    ci_color = "#0072B2"
    focal_methods = {report["main_method"], step3.RET}
    panel_tags = ("(a)", "(b)")
    with canvas(1.38 + 0.43 * max(map(len, panels.values()))) as fig:
        axes = fig.subplots(2, 1, sharex=True)
        fig.subplots_adjust(left=0.43, bottom=0.125, right=0.865, top=0.952, hspace=0.21)
        for tag, ax, (dataset, rows) in zip(panel_tags, axes, panels.items(), strict=True):
            heading = blended_transform_factory(fig.transFigure, ax.transAxes)
            n = len(report["groups"]["main"][f"{dataset}_dinov2_mnv3l"]["seed_ids"])
            ax.text(
                0.015, 1.032,
                f"{tag} {step3.SETTING_NAMES[dataset]} · MobileNetV3-Large ($n={n}$)",
                transform=heading,
                fontsize=8.0,
                fontweight="bold",
                color="#0F172A",
            )
            ax.text(
                0.935, 1.032, "Pos./$n$",
                ha="center",
                transform=heading,
                fontsize=7.5,
                fontweight="bold",
                color="#475569",
            )
            ax.xaxis.grid(True, color="#E2E8F0", linewidth=0.5, linestyle=":", zorder=0)
            ax.set_axisbelow(True)
            ax.axvline(0, color="#64748B", linewidth=0.8, linestyle="--", zorder=1)
            first_focal = next((idx for idx, c in enumerate(rows) if c["method"] in focal_methods), None)
            if first_focal is not None and first_focal > 0:
                ax.axhline(first_focal - 0.5, color="#CBD5E1", linewidth=0.65, linestyle="-", zorder=1)
            for y, c in enumerate(rows):
                is_focal = c["method"] in focal_methods
                if is_focal:
                    ax.axhspan(y - 0.5, y + 0.5, facecolor="#EFF6FF", edgecolor="none", zorder=0)
                elif y % 2 == 1:
                    ax.axhspan(y - 0.5, y + 0.5, facecolor="#F8FAFC", edgecolor="none", zorder=0)
                paired = c["per_seed"]["macro_recall_pp"]
                # Gentle horizontal strip with slight stagger keeps individual seeds legible without row crowding.
                offsets = [y - 0.19 + (i - (len(paired) - 1) / 2) * 0.045 for i in range(len(paired))]
                ax.scatter(
                    paired, offsets,
                    s=10,
                    facecolor="white",
                    edgecolor="#475569",
                    linewidth=0.65,
                    zorder=3,
                )
                lo, hi = c["interval_pp"]
                ax.hlines(y + 0.13, lo, hi, linewidth=1.7, color=ci_color, capstyle="round", zorder=3)
                ax.plot(
                    c["point_estimate_pp"], y + 0.13,
                    "D",
                    markersize=3.8,
                    markerfacecolor="#0F172A",
                    markeredgecolor="white",
                    markeredgewidth=0.45,
                    zorder=4,
                )
                all_pos = c["positive_seeds"] == c["n_seeds"]
                ax.text(
                    0.935, y, c["positive_over_n"],
                    ha="center", va="center",
                    fontsize=7.4,
                    fontweight="bold" if all_pos else "normal",
                    color="#0F172A" if all_pos else "#475569",
                    transform=blended_transform_factory(fig.transFigure, ax.transData),
                )
            ax.set_yticks(range(len(rows)), [step3.method_name(c["method"]) for c in rows])
            for tick_label, c in zip(ax.get_yticklabels(), rows, strict=True):
                if c["method"] in focal_methods:
                    tick_label.set_fontweight("bold")
                    tick_label.set_color("#0F172A")
            ax.set_ylim(len(rows) - 0.45, -0.58)
            ax.tick_params(axis="y", length=0, pad=4)
            ax.spines["left"].set_visible(False)
            ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        axes[-1].set_xlabel("Macro recall − crop replay (pp)", labelpad=4)
        handles = [
            Line2D([], [], linestyle="none", marker="o", markersize=3.4,
                   markerfacecolor="white", markeredgecolor="#475569", markeredgewidth=0.65),
            Line2D([], [], linestyle="none", marker="D", markersize=3.8,
                   markerfacecolor="#0F172A", markeredgecolor="white", markeredgewidth=0.45),
            Line2D([], [], linewidth=1.7, color=ci_color, solid_capstyle="round"),
        ]
        fig.legend(
            handles, ["Seed", "Mean", "95% bootstrap CI"],
            loc="lower center",
            bbox_to_anchor=(0.5, 0.008),
            ncol=3,
            frameon=False,
            columnspacing=1.1,
            handlelength=1.2,
            handletextpad=0.35,
        )
        save(fig, dest, step3.sources(report, used))


