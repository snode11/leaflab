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

    with mpl.rc_context({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelsize": 8, "axes.titlesize": 8,
                         "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
                         "axes.linewidth": 0.6, "text.usetex": False, "pdf.fonttype": 42,
                         "pdf.use14corefonts": False, "savefig.bbox": None}):
        yield Figure(figsize=(3.3, height), facecolor="white")


def save(fig, dest, sources):
    metadata = {"Title": data.CAPTION, "Subject": "\n".join(f"Source: {p.as_posix()}" for p in sources),
                "CreationDate": None, "ModDate": None}
    fig.savefig(dest, format="pdf", metadata=metadata)


def cost_plot(points, sources, dest):
    styles = {data.SMALL: ("#0072B2", "o", "MobileNetV3-Small B"),
              data.LARGE: ("#D55E00", "s", "MobileNetV3-Large"),
              data.EFFB0: ("#00745A", "^", "EfficientNet-B0")}
    with canvas(2.85) as fig:
        ax = fig.subplots()
        fig.subplots_adjust(left=0.18, bottom=0.20, right=0.97, top=0.74)
        ax.set(xlabel="MACs per image (millions)", ylabel="CUB val. macro recall (%, 5 seeds)")
        ax.grid(axis="y", color="0.88", linewidth=0.5)
        ax.set_axisbelow(True)
        ax.margins(x=0.14, y=0.18)
        for key, (macs, mr) in points.items():
            color, marker, name = styles[key]
            label = f"{name} ({key[1]} × {key[2]})"
            ax.plot(macs, mr, marker, color=color, markersize=5, label=label)
            ax.annotate(f"{mr:.2f}", (macs, mr), xytext=(0, 6), textcoords="offset points", ha="center")
        fig.legend(loc="upper left", bbox_to_anchor=(0.12, 1), frameon=False, handletextpad=0.25)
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

    color = "#0072B2"
    with canvas(1.35 + 0.43 * max(map(len, panels.values()))) as fig:
        axes = fig.subplots(2, 1, sharex=True)
        fig.subplots_adjust(left=0.415, bottom=0.115, right=0.87, top=0.956, hspace=0.19)
        for ax, (dataset, rows) in zip(axes, panels.items(), strict=True):
            heading = blended_transform_factory(fig.transFigure, ax.transAxes)
            n = len(report["groups"]["main"][f"{dataset}_dinov2_mnv3l"]["seed_ids"])
            ax.text(0.015, 1.025, f"{step3.SETTING_NAMES[dataset]} · MobileNetV3-Large ($n={n}$)", transform=heading)
            ax.text(0.939, 1.025, "Pos./$n$", ha="center", transform=heading)
            ax.axvline(0, color="0.45", linewidth=0.65, linestyle="--")
            for y, c in enumerate(rows):
                paired = c["per_seed"]["macro_recall_pp"]
                offsets = [y - 0.22 + (i - (len(paired) - 1) / 2) * 0.085 for i in range(len(paired))]
                ax.scatter(paired, offsets, s=7, facecolor="white", edgecolor="0.30", linewidth=0.6, zorder=3)
                lo, hi = c["interval_pp"]
                ax.hlines(y + 0.13, lo, hi, linewidth=1.35, color=color)
                ax.plot(c["point_estimate_pp"], y + 0.13, "D", markersize=3.4, color="black", zorder=4)
                ax.text(0.939, y, c["positive_over_n"], ha="center", va="center",
                        transform=blended_transform_factory(fig.transFigure, ax.transData))
            ax.set_yticks(range(len(rows)), [step3.method_name(c["method"]) for c in rows])
            ax.set_ylim(len(rows) - 0.45, -0.65)
            ax.tick_params(axis="y", length=0, pad=3)
            ax.spines["left"].set_visible(False)
            ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        axes[-1].set_xlabel("Macro recall − crop replay (pp)")
        handles = [Line2D([], [], linestyle="none", marker="o", markersize=3, markerfacecolor="white",
                          markeredgecolor="0.30", markeredgewidth=0.6),
                   Line2D([], [], linestyle="none", marker="D", markersize=3.4, color="black"),
                   Line2D([], [], linewidth=1.35, color=color)]
        fig.legend(handles, ["Seed", "Mean", "95% bootstrap CI"], loc="lower center", ncol=3,
                   frameon=False, columnspacing=1.0, handlelength=1.1, handletextpad=0.35)
        save(fig, dest, step3.sources(report, used))


