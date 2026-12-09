"""Rebuild IJCAI tables and figures. --check compares bytes without publishing.

Use ``--analysis-test`` to rebuild or verify only the official ``analysis_v1`` test-set
tables under ``paper/ijcai2027/tables/generated_test`` (pure standard-library path).

Exit 0 for a matching check or a complete build, 1 for drift/errors, and 2 for a
build that published its available products and recorded blocked items.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

# The return bundles and frozen analysis tree must stay byte-for-byte read-only.
sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools import paper_analysis_tables as analysis_tables


def _load_validation_modules():
    from tools import paper_step3 as step3
    from tools import paper_tables_data as data
    from tools import paper_tables_figures as figures
    return step3, data, figures


PRODUCTS = Path("outputs/ravd/paper_products")
TABLES = Path("paper/ijcai2027/tables/generated")
FIGURES = Path("paper/ijcai2027/figures/generated")
STEP3_TABLES = ("tab_step3_val_main.tex", "tab_step3_val_mechanism.tex", "tab_step3_val_other.tex")
STEP3_FIGURE = FIGURES / "fig_step3_diffs.pdf"
# Keep the retired filenames managed so publishing removes them and --check detects them.
RETIRED_TABLES = {f"tab_step3_{name}.tex" for name in ("main", "mechanism", "weak_teacher", "strong", "wall_clock")}
OWNED = {
    TABLES: {"tab_replication.tex", "tab_efficiency.tex", *STEP3_TABLES, *RETIRED_TABLES},
    FIGURES: {"fig_cost_accuracy.pdf", STEP3_FIGURE.name},
    PRODUCTS: {"build_status.json", "step3_val_stats.json"},
}


def build(root, stage):
    step3, data, figures = _load_validation_modules()
    for directory in OWNED:
        (stage / directory).mkdir(parents=True)
    stats_path = stage / step3.STATS_PATH
    report = step3.compute(root)
    stats_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    # Render the serialized numbers, so the tables and plot always use the published JSON.
    report = data.read_json(stats_path)
    main, mechanism, other = STEP3_TABLES
    for name, body in ((main, step3.main_table(report)),
                       (mechanism, step3.detail_table(report, ("mechanism",), "step3-val-mechanism")),
                       (other, step3.detail_table(report, step3.OTHER_GROUPS, "step3-val-other"))):
        (stage / TABLES / name).write_text(body, encoding="utf-8")
    figures.step3_plot(report, stage / STEP3_FIGURE)
    omitted = []
    status = {
        "split": "val",
        "step3": {
            "analysis": report["analysis"], "input": "selected validation predictions",
            "sources": report["sources"], "checks": report["checks"], "bootstrap": report["bootstrap"],
            "products": [str(step3.STATS_PATH), *(str(TABLES / t) for t in STEP3_TABLES), str(STEP3_FIGURE)],
        },
        "omitted": omitted,
    }

    def optional(path):
        if (root / path).is_file():
            return data.read_json(root / path), [path]
        omitted.append(f"Missing {path}.")
        return {}, []

    replication, sources = optional(data.REPLICATION)
    table = data.replication_table(replication, sources)
    (stage / TABLES / "tab_replication.tex").write_text(table, encoding="utf-8")
    benchmark, sources = optional(data.BENCHMARK)
    models = data.benchmark_models(benchmark) if sources else {}
    table = data.efficiency_table(models, sources)
    (stage / TABLES / "tab_efficiency.tex").write_text(table, encoding="utf-8")
    points, paths = data.cost_points(root, models, omitted)
    if points:
        figures.cost_plot(points, [*sources, *paths], stage / FIGURES / "fig_cost_accuracy.pdf")
    else:
        omitted.append("fig_cost_accuracy.pdf: no complete five-seed cost/recall point.")
    if (root / analysis_tables.ANALYSIS_REPORT).is_file() and (root / analysis_tables.DECOMPOSITION).is_file():
        test_products = analysis_tables.build_all(root, stage)
        status["analysis_v1_test"] = {
            "split": "test",
            "source": str(analysis_tables.ANALYSIS_REPORT),
            "products": [str(p) for p in test_products],
        }
    (stage / PRODUCTS / "build_status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for note in omitted:
        print(note, file=sys.stderr)
    return status


def publish(root, stage, check):
    """Compare every managed file, including files that should now be absent."""
    changes = []
    for directory, names in OWNED.items():
        dest = root / directory
        if check and dest.is_dir():
            changes.extend(f"unexpected {p.relative_to(root)}" for p in sorted(dest.iterdir())
                           if p.name not in names and not p.name.startswith("."))
        for name in sorted(names):
            rel = directory / name
            src, dst = stage / rel, root / rel
            if not src.exists() and not dst.exists():
                continue
            if src.is_file() and dst.is_file() and src.read_bytes() == dst.read_bytes():
                continue
            if check:
                kind = "missing" if not dst.exists() else "stale" if not src.exists() else "changed"
                changes.append(f"{kind} {rel}")
            elif not src.exists():
                dst.unlink()
            else:
                dest.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=dest, delete=False) as stream:
                    temp = Path(stream.name)
                try:
                    shutil.copyfile(src, temp)
                    os.replace(temp, dst)
                finally:
                    temp.unlink(missing_ok=True)
    if (stage / analysis_tables.TEST_TABLES_DIR).is_dir():
        changes.extend(analysis_tables.publish(root, stage, check=check))
    return changes


def main(argv=None, *, root=REPO):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="regenerate privately and compare all product bytes")
    cli.add_argument("--analysis-test", action="store_true",
                     help="build or check only the official analysis_v1 test-set tables")
    args = cli.parse_args(argv)
    if args.analysis_test:
        return analysis_tables.main(["--check"] if args.check else [], root=root)
    with TemporaryDirectory(prefix="paper-products-") as scratch:
        stage = Path(scratch)
        fonts = {"MPLCONFIGDIR": str(stage / "mpl-config"), "MPL_IGNORE_SYSTEM_FONTS": "1"}
        previous = {key: os.environ.get(key) for key in fonts}
        os.environ.update(fonts)
        try:
            status = build(root, stage)
            changes = publish(root, stage, args.check)
        except (OSError, KeyError, ValueError, TypeError) as exc:
            print(f"paper_tables: {exc}", file=sys.stderr)
            return 1
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
    if args.check:
        print("\n".join(changes) if changes else "All generated files match byte for byte.")
        return int(bool(changes))
    print(f"Published paper products. Status: {PRODUCTS}/build_status.json")
    return 2 if status["omitted"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
