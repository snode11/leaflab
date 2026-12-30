"""Export anonymous validation summaries from the archived teacher reports.

Use --check for a read-only, exact comparison, or --out DIR for a separate
extract. Missing measurements are null. Conflicts retain the first source
(the teacher report for validation metrics) and give a nonzero exit status.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAVD = ROOT / "outputs/ravd"
INPUTS = ROOT / "paper/ijcai2027/evidence/inputs"
CACHE = Path("returns/20261203_教师缓存_GPU")
ACCEPTANCE = Path("returns/20261203_DINOv2重跑/验收结果.json")
DIAGNOSTICS = Path("returns/20261203_确认与复现/diagnostics")
TEACHERS = {"dinov2": "teacher", "vitb16": "teacher_tv_vit_b16"}
DATASETS = {"cub": "cub", "aircraft": "air"}
METRICS = ("correct", "accuracy", "macro_recall", "nll")


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


def differences(left, right, key):
    """Compare JSON leaves exactly, including list indices and missing keys."""
    if isinstance(left, dict) and isinstance(right, dict):
        for name in sorted(left.keys() | right.keys()):
            yield from differences(left.get(name, "缺失"), right.get(name, "缺失"), f"{key}.{name}")
    elif isinstance(left, list) and isinstance(right, list):
        for i in range(max(len(left), len(right))):
            yield from differences(left[i] if i < len(left) else "缺失",
                                   right[i] if i < len(right) else "缺失", f"{key}[{i}]")
    elif left != right or isinstance(left, bool) != isinstance(right, bool):
        yield key, left, right


class Audit:
    """Collect only named numeric fields. Keep source locations outside the export."""

    def __init__(self, filename):
        self.filename = filename
        self.data = {}
        self.sources = {}
        self.missing = {}
        self.conflicts = []

    @property
    def errors(self):
        return [f"{key} 未确认 {reason}" for key, reason in self.missing.items()] + self.conflicts

    def observe(self, key, value, source, *, diagnostic_views=False):
        if key in ("teacher.lambda_grid", "val_view_macro_recall"):
            valid = isinstance(value, list) and value and all(map(numeric, value))
        else:
            valid = numeric(value)
        if not valid:
            self.missing[key] = f"({source})"
            return
        if key in self.sources:
            original, location = self.sources[key]
            for field, a, b in differences(original, value, key):
                if diagnostic_views and key == "val_view_macro_recall" and numeric(a) and numeric(b):
                    if abs(a - b) <= 8 * np.finfo(np.float64).eps:
                        continue
                self.conflicts.append(f"{field} 来源不一致 {location} = {a} / {source} = {b}")
        else:
            self.sources[key] = value, source

    def require(self, key):
        node = self.data
        *parts, name = key.split(".")
        for part in parts:
            node = node.setdefault(part, {})
        if key not in self.sources:
            self.missing.setdefault(key, "(无可用来源)")
        node[name] = self.sources.get(key, (None, None))[0]

    def check(self, path):
        if not path.is_file():
            self.missing[self.filename] = "(缺少对照文件)"
            return
        target = json.loads(path.read_bytes())
        for field, a, b in differences(self.data, target, ""):
            key = field.lstrip(".")
            source = self.sources.get(key.split("[")[0])
            if a is None or a == "缺失":
                self.missing[key] = f"{self.missing.get(key, '(无可用来源)')} / 目标 = {b}"
            else:
                location = source[1] if source else "提取值"
                self.conflicts.append(f"{key} 目标不一致 {location} = {a} / 目标 = {b}")


def run(extract, description, argv=None, *, root=RAVD, inputs=INPUTS):
    parser = argparse.ArgumentParser(description=description)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="compare with evidence/inputs without writing")
    mode.add_argument("--out", type=Path, help="separate output directory")
    args = parser.parse_args(argv)
    try:
        audits = extract(root)
        if args.check:
            for audit in audits:
                audit.check(inputs / audit.filename)
        else:
            out = args.out.resolve()
            if any(out.is_relative_to(p.resolve()) for p in (root, inputs, RAVD, INPUTS)):
                parser.error("--out must be outside the raw archive and evidence/inputs")
            out.mkdir(parents=True, exist_ok=True)
            for audit in audits:
                path = out / audit.filename
                if path.is_symlink() or (path.exists() and path.stat().st_nlink > 1):
                    parser.error("refusing to write through a link")
                path.write_text(json.dumps(audit.data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        for audit in audits:
            for error in audit.errors:
                print(f"{audit.filename}: {error}")
            if not audit.errors:
                print(audit.filename, "核对一致" if args.check else "已导出")
        return int(any(a.errors for a in audits))
    except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError) as exc:
        print(f"未确认: {exc}")
        return 1


def snapshots(root, teacher, dataset):
    """Independent receipts for the selected head and its validation scores."""
    section = "datasets" if teacher == "dinov2" else "second_teacher_datasets"
    paths = [CACHE / "env.json"]
    if teacher == "dinov2":
        paths.append(CACHE / "logs/dinov2-snapshot.json")
    for path in paths:
        if (root / path).is_file():
            record = json.loads((root / path).read_bytes())[section][dataset]["teacher"]
            yield f"{path}.{section}.{dataset}.teacher", record
    if (root / ACCEPTANCE).is_file():
        name = "dinov2" if teacher == "dinov2" else "tv_vit_b16"
        entry = json.loads((root / ACCEPTANCE).read_bytes())["datasets"][f"{name}/{dataset}"]
        yield f"{ACCEPTANCE}.datasets.{name}/{dataset}", {
            "lambda": entry["selected_lambda"], "tau": entry["tau"], "folds": entry["folds"],
            "val_global": {"correct": entry["val_correct"], "accuracy": entry["val_accuracy"]},
            "formal_raw_temperature": entry["formal_raw_temperature"],
        }


def best_row(report):
    """Apply the correct-count, NLL and L2 tie breaks in ravd.teacher.select_lambda."""
    return max(report["lambda_table"], key=lambda row: (row["correct"], -row["nll"], row["lambda"]))


def summary(root, teacher, dataset):
    alias = "vit" if teacher == "vitb16" else teacher
    audit = Audit(f"teacher_{alias}_{DATASETS[dataset]}.json")
    folder = CACHE / TEACHERS[teacher] / dataset
    path = folder / "teacher_report.json"
    temp, views = "formal_raw_temperature", "val_view_macro_recall"
    if (root / path).is_file():
        report = json.loads((root / path).read_bytes())
        for name in METRICS:
            audit.observe(f"val_global.{name}", report.get("val_global", {}).get(name), path)
        audit.observe(views, report.get(views), path)
        audit.observe(temp, report.get(temp), path)
        if report.get("lambda_table"):
            row = best_row(report)
            for name in METRICS:
                audit.observe(f"val_global.{name}", row.get(name), f"{path}.lambda_table[best]")
        if report.get("N_val") and "correct" in report.get("val_global", {}):
            accuracy = report["val_global"]["correct"] / report["N_val"]
            audit.observe("val_global.accuracy", accuracy, f"{path}.val_global.correct/N_val")
        if report.get("tau"):
            audit.observe(temp, float(np.mean(report["tau"])), f"mean({path}.tau)")
        for source, record in snapshots(root, teacher, dataset):
            for name in METRICS:
                if name in record["val_global"]:
                    audit.observe(f"val_global.{name}", record["val_global"][name], source)
            audit.observe(temp, record[temp], source)
            audit.observe(temp, float(np.mean(record["tau"])), f"mean({source}.tau)")
        heads = folder / "oof_heads.npz"
        if (root / heads).is_file():
            with np.load(root / heads, allow_pickle=False) as data:
                audit.observe(temp, float(data["tau"].mean()), f"mean({heads}.tau)")
        diagnostic = DIAGNOSTICS / alias / f"{dataset}.json"
        if (root / diagnostic).is_file():
            scores = json.loads((root / diagnostic).read_bytes())["caches_and_scores"]
            source = f"{diagnostic}.caches_and_scores"
            audit.observe(views, scores.get(views), source, diagnostic_views=True)
            audit.observe(temp, scores.get(temp), source)
            if scores.get("tau"):
                audit.observe(temp, float(np.mean(scores["tau"])), f"mean({diagnostic}.caches_and_scores.tau)")
    for name in METRICS:
        audit.require(f"val_global.{name}")
    audit.require(views)
    audit.require(temp)
    return audit


def extract(root=RAVD):
    return [summary(root, teacher, ds) for teacher in TEACHERS for ds in DATASETS]


def main(argv=None, **paths):
    return run(extract, __doc__, argv, **paths)


if __name__ == "__main__":
    raise SystemExit(main())
