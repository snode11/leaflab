"""Select a CUB development configuration and materialize dependent training queues."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
from fractions import Fraction
import glob
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np

from . import jobs, stats, train


_SPEC_FIELDS = {"schema", "stage", "output_dir", "manifest_path", "seeds", "order", "candidates"}
_QUEUE_SETTINGS = {"gpus", "per_gpu", "gpu_hour_budget", "num_workers"}
_PREDICTIONS = "val_predictions_selected.npz"
_RESULT_SCHEMA = "ravd_selection_result_v1"
_LS_T2_ORDER = ("ls_kd1", "ls_kd3", "ls_kd9", "ls_kd18", "ls_t2_kd9")
_TOKEN = re.compile(r"\$\{selected:([^{}]+):([^:{}]+)\}")
_RULE = (
    "Rank eligible configurations by the mean CUB validation macro recall over seeds 17, 29, 43. "
    "Ties for best follow order. Choose the first eligible configuration before best whose "
    "best-minus-candidate mean difference is strictly below its paired image-sampling SE, "
    "otherwise choose best. Differences and SEs are proportions. The SE uses within-class "
    "sample variances of seed-averaged image differences, with zero variance for singletons. "
    "Top-1, NLL (nats) and per-seed flips (A = best, B = candidate) are descriptive."
)


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _json(raw):
    return json.loads(raw, object_pairs_hook=_unique_keys)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _training_values(value):
    """Normalize equal JSON numbers for comparing experiments across candidate names."""
    if isinstance(value, dict):
        return {k: _training_values(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_training_values(v) for v in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _name(value, field):
    if (not isinstance(value, str) or not value.strip() or value in (".", "..")
            or Path(value).name != value or "\0" in value):
        raise ValueError(f"{field} must be a single nonempty path component")


def _validate_spec(spec):
    jobs._fields(spec, _SPEC_FIELDS, "selection spec")
    if spec["schema"] != "ravd_selection_v1":
        raise ValueError("expected schema ravd_selection_v1")
    _name(spec["stage"], "stage")
    for key in ("output_dir", "manifest_path"):
        if not isinstance(spec[key], str) or not spec[key].strip():
            raise ValueError(f"{key} must be a nonempty path")
    seeds = spec["seeds"]
    if (not isinstance(seeds, list) or any(type(s) is not int for s in seeds)
            or sorted(seeds) != [17, 29, 43]):
        raise ValueError("seeds must contain 17, 29 and 43 exactly once")
    order, candidates = spec["order"], spec["candidates"]
    if spec["stage"] == "ls_t2":
        if order != list(_LS_T2_ORDER):
            raise ValueError(f"ls_t2 order must be {list(_LS_T2_ORDER)}")
    elif not isinstance(order, list) or not 1 <= len(order) <= 4:
        raise ValueError("order must list one to four candidates")
    if (any(not isinstance(c, str) or not c.strip() for c in order)
            or len(set(order)) != len(order) or not isinstance(candidates, dict)
            or set(order) != set(candidates)):
        raise ValueError("order must list each candidate exactly once")
    names = set()
    for candidate in order:
        runs = candidates[candidate]
        if not isinstance(runs, dict) or set(runs) != {str(s) for s in seeds}:
            raise ValueError(f"{candidate}: run keys must match seeds")
        for name in runs.values():
            _name(name, "run_name")
            if name in names:
                raise ValueError(f"duplicate run_name {name!r}")
            names.add(name)


def _validation_split(manifest):
    if (not isinstance(manifest, dict) or manifest.get("schema") != "ravd_split_manifest_v1"
            or manifest.get("dataset") != "cub"):
        raise ValueError("selection requires a CUB ravd_split_manifest_v1")
    rows = [row for row in manifest["records"] if row["split"] == "val"]
    ids = [row["image_id"] for row in rows]
    labels = [row["label"] for row in rows]
    num_classes = len(manifest["class_names"])
    if not rows or any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("the validation split must contain distinct image_ids")
    if any(type(y) is not int or not 0 <= y < num_classes for y in labels):
        raise ValueError("validation labels must be integer indices in class_names")
    return np.asarray(ids), np.asarray(labels), num_classes


def _predictions(raw, name, image_ids, labels, num_classes):
    with np.load(BytesIO(raw), allow_pickle=False) as arrays:
        if not {"image_ids", "labels", "fused_probs"}.issubset(arrays.files):
            raise ValueError(f"{name}: missing prediction arrays in {_PREDICTIONS}")
        if not np.array_equal(arrays["image_ids"], image_ids):
            raise ValueError(f"{name}: image_ids differ from the validation manifest order")
        saved_labels = arrays["labels"]
        if saved_labels.dtype.kind not in "iu" or not np.array_equal(saved_labels, labels):
            raise ValueError(f"{name}: labels differ from the validation manifest")
        probs = arrays["fused_probs"]
        if probs.shape != (len(labels), num_classes):
            raise ValueError(f"{name}: fused_probs shape differs from the validation manifest")
        nll = stats.nll(labels, probs)
        pred = probs.argmax(axis=1)
    return pred, {"macro_recall": stats.macro_recall(labels, pred, num_classes),
                  "top1": stats.accuracy(labels, pred), "nll": nll}


@dataclass
class _Run:
    name: str
    config: dict | None
    pred: np.ndarray | None
    metrics: dict | None
    hashes: dict
    reasons: list[str]


def _load_run(directory, seed, image_ids, labels, num_classes):
    name = directory.name
    reasons = []
    if not os.path.lexists(directory):
        archived = sorted(p.name for p in directory.parent.glob(f"{glob.escape(name)}.failed*"))
        if archived:
            return _Run(name, None, None, None, {"run_record_sha256": None, "predictions_sha256": None},
                        [f"failed (archived as {', '.join(archived)})"])

    def read(filename):
        try:
            return (directory / filename).read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            reasons.append(f"missing {filename}")
            return None

    record_raw = read("run_record.json")
    config_raw = read("config.json")
    pred_raw = read(_PREDICTIONS)
    config = None
    if config_raw is not None:
        config = train.validate_config(_json(config_raw))
        if config["seed"] != seed or config["run_name"] != name:
            raise ValueError(f"{name}: seed or run_name differs from the selection spec")
        if config["dataset"] != "cub":
            raise ValueError(f"{name}: dataset differs from the CUB validation manifest")
    if record_raw is not None:
        record = _json(record_raw)
        if not isinstance(record, dict):
            raise ValueError(f"{name}: run_record.json must contain an object")
        status = record.get("status")
        if status in ("nan", "failed"):
            reasons.append(f"status={status}")
        elif status != "completed":
            raise ValueError(f"{name}: unexpected run_record status {status!r}")
        if config is not None and record.get("config_sha256") != train.config_sha256(config):
            raise ValueError(f"{name}: run_record config_sha256 differs from config.json")
    pred = metrics = None
    if pred_raw is not None:
        pred, metrics = _predictions(pred_raw, name, image_ids, labels, num_classes)
    hashes = {"run_record_sha256": hashlib.sha256(record_raw).hexdigest() if record_raw is not None else None,
              "predictions_sha256": hashlib.sha256(pred_raw).hexdigest() if pred_raw is not None else None}
    return _Run(name, config, pred, metrics, hashes, reasons)


@dataclass
class LoadedRuns:
    labels: np.ndarray
    num_classes: int
    manifest_sha256: str
    candidates: dict[str, dict[int, _Run]]
    ineligible: dict[str, dict[str, list[str]]]


def load_runs(spec, *, base_dir=".") -> LoadedRuns:
    """Load a spec path, or a parsed spec with paths relative to base_dir."""
    if isinstance(spec, (str, os.PathLike)):
        path = Path(spec)
        spec, base_dir = _json(path.read_bytes()), path.parent
    _validate_spec(spec)
    manifest_raw = (Path(base_dir) / spec["manifest_path"]).read_bytes()
    image_ids, labels, num_classes = _validation_split(_json(manifest_raw))
    output = Path(base_dir) / spec["output_dir"]
    candidates, ineligible, identities = {}, {}, {}
    for candidate in spec["order"]:
        runs = {}
        reference = None
        for seed in spec["seeds"]:
            name = spec["candidates"][candidate][str(seed)]
            run = _load_run(output / name, seed, image_ids, labels, num_classes)
            runs[seed] = run
            if run.reasons:
                ineligible.setdefault(candidate, {})[name] = run.reasons
            if run.config is not None:
                shared = {k: v for k, v in run.config.items() if k not in ("seed", "run_name")}
                if reference is not None and _canonical(shared) != _canonical(reference):
                    raise ValueError(f"{candidate}/{name}: training configs differ across seeds")
                reference = shared
        if reference is not None:
            identity = train.config_sha256(_training_values(reference))
            if identity in identities:
                raise ValueError(f"{candidate} and {identities[identity]} have identical training configs")
            identities[identity] = candidate
        candidates[candidate] = runs
    if len(ineligible) == len(candidates):
        raise ValueError(f"no eligible configurations: {json.dumps(ineligible, ensure_ascii=False)}")
    return LoadedRuns(labels, num_classes, hashlib.sha256(manifest_raw).hexdigest(), candidates, ineligible)


def _macro_fraction(strata, image_totals, n_seeds):
    """Exact macro mean from integer seed totals so ties and differences survive centering."""
    rates = (Fraction(int(image_totals[rows].sum()), len(rows)) for rows in strata)
    return sum(rates) / (len(strata) * n_seeds)


def seed_mean_diff_se(y, preds_a: list, preds_b: list, num_classes) -> stats.RecallDiffSE:
    """A-minus-B macro recall and image-sampling SE, with seed positions paired."""
    n_seeds = len(preds_a)
    if not n_seeds or len(preds_b) != n_seeds:
        raise ValueError("paired predictions must have the same nonzero seed count")
    if n_seeds == 1:
        return stats.macro_recall_diff_se(y, preds_a[0], preds_b[0], num_classes)
    num_classes = stats._integer(num_classes, "num_classes", 1)
    y = stats._labels(y, "y", num_classes)
    totals = np.zeros(len(y), dtype=np.int64)
    for a, b in zip(preds_a, preds_b):
        totals += stats._labels(a, "pred_a", num_classes, len(y)) == y
        totals -= stats._labels(b, "pred_b", num_classes, len(y)) == y
    strata = stats._strata(y)
    delta = _macro_fraction(strata, totals, n_seeds)
    variance = Fraction()
    singletons = []
    for rows in strata:
        n = len(rows)
        if n == 1:
            singletons.append(int(y[rows[0]]))
        else:
            d = totals[rows]
            # Sample variance of seed totals divided by stratum size, before scaling to means.
            variance += Fraction(n * int(d @ d) - int(d.sum()) ** 2, n * n * (n - 1))
    variance /= (n_seeds * len(strata)) ** 2
    # Convert an exact equality via the same rational value on both sides of the strict cutoff.
    se = float(abs(delta)) if variance == delta ** 2 else math.sqrt(variance)
    return stats.RecallDiffSE(float(delta), se, singletons)


def _check_existing(path, value):
    if _canonical(_json(path.read_bytes())) != _canonical(value):
        raise ValueError(f"existing output has different content: {path}")


@contextmanager
def _output_lock(directory):
    """Serialize publishers sharing a POSIX output directory without a separate lock file."""
    directory.mkdir(parents=True, exist_ok=True)
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _publish(directory, files, *, queue=None):
    """Validate the whole batch and publish complete files, with the queue visible last."""
    with _output_lock(directory):
        missing = []
        for name, value in files.items():
            try:
                _check_existing(directory / name, value)
            except FileNotFoundError:
                missing.append(name)
        if not missing:
            if queue is not None:
                jobs.load_queue(directory / queue)
            return
        with TemporaryDirectory(dir=directory) as temp:
            staging = Path(temp)
            for name, value in files.items():
                content = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                (staging / name).write_text(content, encoding="utf-8")
            if queue is not None:
                jobs.load_queue(staging / queue)
            for name in missing:
                try:
                    os.link(staging / name, directory / name)
                except FileExistsError:
                    _check_existing(directory / name, files[name])


def select(spec_path) -> dict:
    """Return the reproducible report and publish it under output_dir/_selection."""
    path = Path(spec_path)
    raw = path.read_bytes()
    spec = _json(raw)
    loaded = load_runs(spec, base_dir=path.parent)
    y = loaded.labels
    strata = stats._strata(y)
    metrics, means, provenance = {}, {}, {}
    for candidate, runs in loaded.candidates.items():
        for seed, run in runs.items():
            provenance[run.name] = {"candidate": candidate, "seed": seed, **run.hashes}
        if candidate in loaded.ineligible:
            continue
        hits = np.count_nonzero(np.stack([r.pred for r in runs.values()]) == y, axis=0)
        means[candidate] = _macro_fraction(strata, hits, len(runs))
        per_seed = {str(s): {"run_name": r.name, **r.metrics} for s, r in runs.items()}
        mean = {k: math.fsum(r.metrics[k] for r in runs.values()) / len(runs) for k in ("top1", "nll")}
        metrics[candidate] = {"per_seed": per_seed, "mean": {"macro_recall": float(means[candidate]), **mean}}

    order = list(means)
    best = max(order, key=means.__getitem__)
    best_runs = loaded.candidates[best]
    best_preds = [r.pred for r in best_runs.values()]
    comparisons, ses = {}, {}
    for candidate in order[:order.index(best)]:
        runs = loaded.candidates[candidate]
        diff = seed_mean_diff_se(y, best_preds, [r.pred for r in runs.values()], loaded.num_classes)
        ses[candidate] = diff[1]
        flips = {str(s): stats.paired_flips(y, best_runs[s].pred, r.pred)._asdict() for s, r in runs.items()}
        comparisons[candidate] = {"delta": diff[0], "se": diff[1],
                                  "singleton_classes": list(diff.singleton_classes), "paired_flips": flips}
    # A common origin preserves mean differences, including an exact tie with the SE.
    centered = {c: float(mean - means[best]) for c, mean in means.items()}
    chosen = stats.simpler_config_choice(centered, ses, order)
    config = next(iter(loaded.candidates[chosen].values())).config
    result = {
        "schema": _RESULT_SCHEMA, "stage": spec["stage"], "spec_sha256": hashlib.sha256(raw).hexdigest(),
        "manifest_sha256": loaded.manifest_sha256, "seeds": spec["seeds"], "order": spec["order"],
        "runs": provenance, "candidates": metrics, "ineligible": loaded.ineligible, "best": best,
        "comparisons": comparisons, "chosen": chosen,
        "chosen_config": {k: v for k, v in config.items() if k not in ("seed", "run_name", "output_dir")},
        "rule": _RULE,
    }
    _publish(path.parent / spec["output_dir"] / "_selection", {f"{spec['stage']}.json": result})
    return result


def _substitute(value, selected):
    if isinstance(value, dict):
        return {k: _substitute(v, selected) for k, v in value.items()}
    if isinstance(value, list):
        return [_substitute(v, selected) for v in value]
    if isinstance(value, str) and (match := _TOKEN.fullmatch(value)):
        stage, field = match.groups()
        if stage not in selected:
            raise ValueError(f"unknown selection stage {stage!r}")
        if field not in selected[stage]:
            raise ValueError(f"unknown chosen_config field {field!r} for stage {stage!r}")
        return selected[stage][field]
    return value


def materialize(template_paths, selection_results, out_dir, queue_name, queue_settings) -> Path:
    """Resolve templates using a sequence of select() results or result JSON paths."""
    _name(queue_name, "queue_name")
    jobs._fields(queue_settings, _QUEUE_SETTINGS, "queue_settings")
    selected = {}
    for result in selection_results:
        if isinstance(result, (str, os.PathLike)):
            result = _json(Path(result).read_bytes())
        if not isinstance(result, dict) or not isinstance(result.get("chosen_config"), dict):
            raise ValueError("selection result must be an object with chosen_config")
        if "schema" in result and result["schema"] != _RESULT_SCHEMA:
            raise ValueError(f"expected selection result schema {_RESULT_SCHEMA}")
        stage = result.get("stage")
        _name(stage, "stage")
        if stage in selected:
            raise ValueError(f"duplicate selection stage {stage!r}")
        selected[stage] = result["chosen_config"]

    files = {}
    queue_file = f"{queue_name}.json"
    for path in template_paths:
        config = _substitute(_json(Path(path).read_bytes()), selected)
        if "${selected:" in _canonical(config):
            raise ValueError(f"unresolved ${{selected: reference in {path}")
        train.validate_config(config)
        name = config["run_name"]
        _name(name, "run_name")
        filename = f"{name}.json"
        if filename in files or filename == queue_file:
            raise ValueError(f"duplicate output filename {filename!r}")
        files[filename] = config
    entries = [{"config": name} for name in files]
    files[queue_file] = {"schema": "ravd_job_queue_v1", "queue_name": queue_name, **queue_settings,
                         "jobs": entries}
    output = Path(out_dir)
    _publish(output, files, queue=queue_file)
    return output / queue_file


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("select").add_argument("--spec", type=Path, required=True)
    build = actions.add_parser("materialize")
    build.add_argument("--templates", type=Path, nargs="+", required=True)
    build.add_argument("--selection", type=Path, nargs="+", required=True)
    build.add_argument("--out", type=Path, required=True)
    build.add_argument("--queue-name", required=True)
    build.add_argument("--gpus", type=int, nargs="+", required=True)
    build.add_argument("--per-gpu", type=int, required=True)
    build.add_argument("--gpu-hour-budget", type=float, required=True)
    build.add_argument("--num-workers", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "select":
            print(json.dumps(select(args.spec), ensure_ascii=False, allow_nan=False))
        else:
            settings = {key: getattr(args, key) for key in sorted(_QUEUE_SETTINGS)}
            print(materialize(args.templates, args.selection, args.out, args.queue_name, settings))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
