"""Report manifest-aligned selected-checkpoint predictions from a ravd_report_v1 spec.

Input paths are relative to the spec. Method metrics are proportions and NLL in
nats. A minus B contrasts are macro recall in percentage points. The rows of
bootstrap.npz's distributions matrix follow its pairs array, primary family first.
Test reports with a primary family use the ordered v2 family. An empty primary
family produces descriptive secondary comparisons.
"""
from __future__ import annotations

import argparse
import hashlib
from html import escape
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

import numpy as np

from . import evaluate, freeze, selection, stats, train
from .data.dataset import file_sha256


_FIELDS = {"schema", "split", "dataset", "manifest_path", "runs", "primary_family",
           "clusters", "n_boot", "rng_seed", "alpha", "tost_margin"}
_METRICS = ("macro_recall", "top1", "nll")


def _source(path, role):
    raw = path.read_bytes()
    return raw, {"role": role, "path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}


def _run_directories(runs, base):
    directories = {}
    for method, entries in freeze._object(runs, "runs").items():
        freeze._text(method, "method")
        seeds = {}
        for key, path in freeze._object(entries, f"runs[{method!r}]").items():
            if not key.isascii() or not key.isdecimal():
                raise ValueError(f"{method}: invalid nonnegative seed ID {key!r}")
            seed = int(key)
            if seed in seeds:
                raise ValueError(f"{method}: duplicate numeric seed ID {key!r}")
            seeds[seed] = (base / freeze._text(path, f"runs[{method!r}][{key!r}]")).resolve()
        if not seeds:
            raise ValueError(f"{method}: runs must contain at least one seed")
        directories[method] = dict(sorted(seeds.items()))
    return directories


def _parse_spec(raw, base):
    spec = freeze._object(selection._json(raw), "report spec")
    fields = _FIELDS.copy()
    if "secondary" in spec:
        fields.add("secondary")
    if spec.get("split") == "test":
        fields.update(("frozen_config_path", "unlock_path"))
    freeze._object(spec, "report spec", fields)
    if spec["schema"] != "ravd_report_v1" or spec["split"] not in ("val", "test"):
        raise ValueError("expected schema ravd_report_v1 and split val or test")
    for key in ("dataset", "manifest_path", "frozen_config_path", "unlock_path"):
        if key in spec:
            freeze._text(spec[key], key)
    if spec["clusters"] not in (None, "manifest_dup_group"):
        raise ValueError("clusters must be null or manifest_dup_group")
    for key, minimum in (("n_boot", 1), ("rng_seed", 0)):
        if type(spec[key]) is not int or spec[key] < minimum:
            raise ValueError(f"{key} must be an integer >= {minimum}")
    for key in ("alpha", "tost_margin"):
        value = spec[key]
        if type(value) not in (int, float) or not 0 < value <= sys.float_info.max:
            raise ValueError(f"{key} must be a positive finite number representable as a float")
    if spec["alpha"] >= 0.5:
        raise ValueError("TOST requires 0 < alpha < 0.5")

    directories = _run_directories(spec["runs"], base)
    seen = set()
    for field in ("primary_family", "secondary"):
        pairs = []
        for entry in freeze._array(spec.get(field, []), field):
            if (not isinstance(entry, list) or len(entry) != 2
                    or any(not isinstance(m, str) or m not in directories for m in entry)):
                raise ValueError(f"{field}: expected an ordered pair of known methods, got {entry!r}")
            a, b = entry
            if a == b or (a, b) in seen:
                raise ValueError(f"{field}: self or duplicate comparison {entry!r}")
            seen.add((a, b))
            pairs.append((a, b))
        spec[field] = pairs
    if not seen:
        raise ValueError("primary_family and secondary must specify at least one comparison")
    return spec, directories


def _unlock(spec, base, provenance):
    """Admit the v2 record, statistics, code snapshot and registered primary family."""
    path = (base / spec["frozen_config_path"]).resolve()
    try:
        raw, unlock_source = _source((base / spec["unlock_path"]).resolve(), "unlock")
        token = raw.decode("ascii").strip().lower()
        digest = file_sha256(path)
        if token != digest:
            raise ValueError("test unlock SHA256 does not match the frozen config")
        frozen, loaded = freeze.load_frozen(path)
        if loaded != digest:
            raise ValueError("frozen config SHA256 changed during test authorization")
        if frozen["label"] != "v2":
            raise ValueError("test reporting requires label v2")
        verification = freeze.verify_frozen(path, expected_sha256=digest)
        if not verification["ok"]:
            raise ValueError(f"frozen code SHA256 mismatch: {verification['code_mismatch']}")
        if spec["dataset"] not in frozen["datasets"]:
            raise ValueError("dataset missing from the frozen config")
        for key in ("n_boot", "rng_seed", "alpha", "tost_margin"):
            frozen_key = "tost_margin_pp" if key == "tost_margin" else key
            if spec[key] != frozen["statistics"][frozen_key]:
                raise ValueError(f"{key} differs from the frozen statistics")
        family = [(p["a"], p["b"]) for p in frozen["primary_family"]]
        if spec["primary_family"] and spec["primary_family"] != family:
            raise ValueError("primary_family differs from the ordered frozen family")
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise PermissionError(f"test reporting denied: {exc}") from exc
    provenance.extend((unlock_source, {"role": "frozen_config", "path": str(path), "sha256": digest}))
    code_root = Path(freeze.__file__).resolve().parent
    provenance.extend({"role": "frozen_code", "path": str(code_root / name), "sha256": sha}
                      for name, sha in frozen["code"]["files"].items())
    return frozen


def _read_split(spec, base, provenance, frozen):
    raw, source = _source((base / spec["manifest_path"]).resolve(), "manifest")
    registered = frozen["datasets"][spec["dataset"]] if frozen is not None else None
    if registered is not None and source["sha256"] != registered["manifest_sha256"]:
        raise PermissionError("manifest SHA256 does not match the frozen dataset")
    manifest = freeze._object(selection._json(raw), "manifest")
    if manifest.get("schema") != "ravd_split_manifest_v1" or manifest.get("dataset") != spec["dataset"]:
        raise ValueError("manifest schema or dataset differs from the report spec")
    num_classes = len(freeze._array(manifest.get("class_names"), "class_names"))
    rows = [row for row in freeze._array(manifest.get("records"), "records") if row["split"] == spec["split"]]
    ids = [row["image_id"] for row in rows]
    if not ids or any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("requested manifest split must contain distinct string image_ids")
    if registered is not None and freeze.test_ids_sha256(ids) != registered["test_ids_sha256"]:
        raise PermissionError("test_ids_sha256 does not match the frozen dataset")
    labels = [row["label"] for row in rows]
    if any(type(y) is not int or not 0 <= y < num_classes for y in labels):
        raise ValueError("manifest labels must be integer indices in class_names")
    clusters = None
    if spec["clusters"] == "manifest_dup_group":
        if any("dup_group" not in row for row in rows):
            raise ValueError("manifest_dup_group requires a dup_group field for every selected photograph")
        clusters = [row["dup_group"] for row in rows]
    provenance.append(source)
    return np.asarray(ids), np.asarray(labels), num_classes, clusters, source["sha256"]


def _completed_records(directories):
    records = []
    failures = []
    for method, runs in directories.items():
        for seed, directory in runs.items():
            path = directory / "run_record.json"
            try:
                raw, source = _source(path, "run_record")
            except FileNotFoundError:
                failures.append((path, "missing run_record.json"))
                continue
            record = freeze._object(selection._json(raw), str(path))
            status = record.get("status")
            if status != "completed":
                failures.append((path, f"{method}[{seed}] status={status!r}"))
            records.append((method, seed, directory, record, source))
    if failures:
        message = "\n".join(f"{path}: {reason}" for path, reason in failures)
        if all(reason == "missing run_record.json" for _, reason in failures):
            raise FileNotFoundError(message)
        raise ValueError(f"runs must be completed:\n{message}")
    return records


def _read_predictions(path, image_ids, labels, num_classes):
    raw, source = _source(path, "predictions")
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        missing = {"image_ids", "labels", "fused_probs"} - set(arrays.files)
        if missing:
            raise ValueError(f"{path}: missing prediction arrays {sorted(missing)}")
        if not np.array_equal(arrays["image_ids"], image_ids):
            raise ValueError(f"{path}: image_ids differ from the manifest split in identity or order")
        saved = arrays["labels"]
        if saved.dtype.kind not in "iu" or not np.array_equal(saved, labels):
            raise ValueError(f"{path}: labels differ from the manifest split")
        probs = arrays["fused_probs"]
    if probs.shape != (len(labels), num_classes):
        raise ValueError(f"{path}: fused_probs shape differs from the manifest split and class catalog")
    try:
        nll = stats.nll(labels, probs)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    pred = probs.argmax(axis=1)
    metrics = {"macro_recall": stats.macro_recall(labels, pred, num_classes),
               "top1": stats.accuracy(labels, pred), "nll": nll}
    return pred, metrics, source


def _load_runs(directories, spec, image_ids, labels, num_classes, provenance, frozen):
    methods = {name: {"per_seed": {}} for name in directories}
    preds = {name: {} for name in directories}
    allowed = None
    if frozen is not None:
        allowed = {(row["run_name"], row["config_sha256"]) for row in frozen["test_checkpoints"]
                   if row["checkpoint_name"] == "selected.pt"}
    for method, seed, directory, record, record_source in _completed_records(directories):
        raw, config_source = _source(directory / "config.json", "config")
        config = freeze._object(selection._json(raw), config_source["path"])
        digest = train.config_sha256(config)
        config_seed = config.get("seed", seed)
        if type(config_seed) is not int or config_seed != seed or config.get("dataset", spec["dataset"]) != spec["dataset"]:
            raise ValueError(f"{directory}: config.json seed or dataset differs from the spec")
        if "config_sha256" in record and record["config_sha256"] != digest:
            raise ValueError(f"{directory}: run_record config_sha256 differs from config.json")
        if allowed is not None and (config.get("run_name"), digest) not in allowed:
            raise PermissionError(f"{directory}: run and config_sha256 missing from frozen selected checkpoints")
        path = directory / f"{spec['split']}_predictions_selected.npz"
        pred, metrics, pred_source = _read_predictions(path, image_ids, labels, num_classes)
        preds[method][seed] = pred
        methods[method]["per_seed"][str(seed)] = metrics
        provenance.extend({**src, "method": method, "seed": seed, "config_sha256": digest,
                           "status": record["status"]} for src in (config_source, record_source, pred_source))
    for method in methods.values():
        method["mean"] = {k: float(np.mean([m[k] for m in method["per_seed"].values()])) for k in _METRICS}
    return methods, preds


def _comparisons(spec, labels, preds, num_classes, clusters, frozen):
    primary = spec["primary_family"]
    pairs = primary + spec["secondary"]
    boot = stats.paired_bootstrap(labels, preds, pairs, num_classes, spec["n_boot"], spec["rng_seed"],
                                  clusters=clusters, resample_seeds=True)
    bounds = {}
    if primary:
        tests = stats.holm({pair: boot[pair]["p_value"] for pair in primary}, alpha=spec["alpha"])
        bounds = stats.holm_lower_bounds(boot, tests)
    rows = []
    for index, (a, b) in enumerate(pairs):
        pair = boot[a, b]
        seeds = pair["seed_ids"]
        flips = {str(s): stats.paired_flips(labels, preds[a][s], preds[b][s])._asdict() for s in seeds}
        row = {"a": a, "b": b, "bootstrap_row": index, "point_estimate": pair["point_estimate"],
               "interval_95": pair["interval_95"], "seed_ids": seeds, "per_seed_diffs": pair["per_seed_diffs"].tolist(),
               "paired_flips": flips}
        if (a, b) in bounds:
            bound = bounds[a, b]
            tost = stats.tost(pair["distribution"], margin=spec["tost_margin"], alpha=spec["alpha"])
            row.update(p_value=pair["p_value"], holm=bound, tost=tost, classification=None)
            if len(seeds) == 5:
                decision = stats.classify(pair, pair["per_seed_diffs"], bound, tost)
                if frozen is not None and (
                    decision["mean_threshold"] != frozen["statistics"]["mean_threshold_pp"]
                    or decision["required_positive"] != frozen["statistics"]["required_positive"]
                ):
                    raise ValueError("classification thresholds differ from the frozen statistics")
                row["classification"] = decision
            else:
                row["classification_skip_reason"] = f"需要 5 个配对种子，当前有 {len(seeds)} 个"
        rows.append(row)
    draws = {"pairs": np.asarray(pairs), "distributions": np.stack([boot[p]["distribution"] for p in pairs])}
    settings = {k: spec[k] for k in ("n_boot", "rng_seed", "alpha", "tost_margin", "clusters")}
    settings.update({k: boot[pairs[0]][k] for k in ("resample_seeds", "resampling_unit")})
    return rows[:len(primary)], rows[len(primary):], draws, settings


def _cell(value):
    text = escape(str(value), quote=False).replace("\\", "\\\\").replace("|", "\\|")
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


def _tables(report):
    spec_path = report["spec_path"]
    path_label = _cell(spec_path).replace("[", "\\[").replace("]", "\\]")
    source = f"来源 [report.json](report.json) · 规格 [{path_label}]({quote(spec_path)})"
    lines = [f"# {_cell(report['dataset'])} · {report['split']}", ""]

    def table(title, headers, rows):
        lines.extend((f"## {title}", "", "| " + " | ".join(headers) + " |",
                      "|" + "|".join("---" for _ in headers) + "|"))
        lines.extend("| " + " | ".join(map(_cell, row)) + " |" for row in rows)
        lines.extend(("", source, ""))

    def interval(limits):
        return f"[{limits[0]:.2f}, {limits[1]:.2f}]"

    method_rows = []
    for name, method in report["methods"].items():
        for seed, m in [*method["per_seed"].items(), ("均值", method["mean"])]:
            method_rows.append((name, seed, f"{m['macro_recall'] * 100:.2f}", f"{m['top1'] * 100:.2f}",
                                f"{m['nll']:.4f}"))
    table("方法汇总表", ("方法", "种子", "Macro recall (%)", "Top-1 (%)", "NLL (nats)"), method_rows)

    primary, secondary = report["primary_family"], report["secondary"]
    confidence = (1 - 2 * report["statistics"]["alpha"]) * 100
    rows = []
    for r in primary:
        bound, tost = r["holm"], r["tost"]
        label = ("、".join(r["classification"]["labels"]) if r["classification"] is not None
                 else "跳过分类，" + r["classification_skip_reason"])
        rows.append((r["a"], r["b"], f"{r['point_estimate']:.2f}", interval(r["interval_95"]),
                     f"{r['p_value']:.4f}", f"{bound['adjusted_p']:.4f}", "是" if bound["reject"] else "否",
                     f"{bound['lower']:.2f}", interval(tost["interval"]), "是" if tost["equivalent"] else "否", label))
    table("主家族表", ("A", "B", "A − B (pp)", "未校正 95% 区间 (pp)", "p", "Holm 调整 p", "Holm 拒绝",
                      "step-down 下界 (pp)", f"TOST {confidence:g}% 区间 (pp)", "等效", "标签"), rows)
    if secondary:
        table("次要比较表", ("A", "B", "A − B (pp)", "未校正 95% 区间 (pp)"),
              ((r["a"], r["b"], f"{r['point_estimate']:.2f}", interval(r["interval_95"])) for r in secondary))

    differences = []
    for r in primary + secondary:
        for seed, diff in zip(r["seed_ids"], r["per_seed_diffs"], strict=True):
            flips = r["paired_flips"][str(seed)]
            differences.append((r["a"], r["b"], seed, f"{diff:.2f}", flips["a_only"], flips["b_only"],
                                flips["both_correct"], flips["both_wrong"]))
    table("逐种子差表", ("A", "B", "种子", "A − B (pp)", "仅 A 正确", "仅 B 正确", "均正确", "均错误"), differences)
    columns = ("role", "path", "sha256", "method", "seed", "config_sha256", "status")
    table("溯源表", ("文件类型", "路径", "SHA256", "方法", "种子", "config_sha256", "run_record.status"),
          ([src.get(k, "—") for k in columns] for src in report["provenance"]))
    return "\n".join(lines)


def generate_report(spec_path, out_dir):
    """Compute the report and publish report.json, tables.md and bootstrap.npz."""
    path = Path(spec_path).resolve()
    raw, source = _source(path, "spec")
    spec, directories = _parse_spec(raw, path.parent)
    provenance = [source]
    frozen = _unlock(spec, path.parent, provenance) if spec["split"] == "test" else None
    ids, y, num_classes, clusters, manifest_sha = _read_split(spec, path.parent, provenance, frozen)
    methods, preds = _load_runs(directories, spec, ids, y, num_classes, provenance, frozen)
    primary, secondary, draws, settings = _comparisons(spec, y, preds, num_classes, clusters, frozen)
    result = {"schema": "ravd_report_result_v1", "spec_path": str(path), "spec_sha256": source["sha256"],
              "manifest_sha256": manifest_sha, "dataset": spec["dataset"], "split": spec["split"],
              "statistics": settings, "methods": methods, "primary_family": primary, "secondary": secondary,
              "bootstrap_file": "bootstrap.npz", "provenance": provenance}
    directory = Path(out_dir).resolve()
    outputs = ("bootstrap.npz", "tables.md", "report.json")
    inputs = {Path(src["path"]).resolve() for src in provenance}
    if any((directory / name).resolve() in inputs for name in outputs):
        raise ValueError("report output would overwrite a source file")
    with selection._output_lock(directory), TemporaryDirectory(dir=directory) as temp:
        staging = Path(temp)
        for name in outputs:
            if (directory / name).is_dir():
                raise IsADirectoryError(directory / name)
        evaluate.write_predictions(staging / "bootstrap.npz", draws)
        result["bootstrap_sha256"] = file_sha256(staging / "bootstrap.npz")
        with evaluate.atomic_output(staging / "tables.md") as stream:
            stream.write(_tables(result).encode("utf-8"))
        result["tables_sha256"] = file_sha256(staging / "tables.md")
        evaluate.write_json(staging / "report.json", result)
        for name in outputs:
            (staging / name).replace(directory / name)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    generate_report(args.spec, args.out)


if __name__ == "__main__":
    main()
