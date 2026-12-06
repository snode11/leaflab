"""Resolve the preregistered runs and audit their terminal training evidence."""
from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
import re


MAIN_ROLES = ("main", "comparator", "strongest_aircraft")
CONTROL_ROLES = ("fixed_mismatch", "cross_image_donor")
FAMILIES = ("primary_family", "secondary_family", "reported")


def _registration(path):
    from experiments.ravd import freeze_v4

    reg, digest = freeze_v4.load_preregistration(path)
    freeze_v4.require_current_code(reg)
    return reg, digest


def _locations(work, prereg_dir, reg, expected):
    from analysis.ravd_step3.matrix import read_json

    roots = {work}
    for root in reg.get("run_roots", ()):
        roots.update((work / root, prereg_dir / root))
    groups = {"step4_main", "step4_mechanism"}
    folders = {parent / group for root in roots for parent in (root, root / "runs") for group in groups}
    folders.update(root for root in roots if root.name in groups)
    index = work / "step4_job_configs.json"
    if index.is_file():
        for paths in read_json(index).values():
            for path in paths:
                path = work / path
                if path.is_file():
                    cfg = read_json(path)
                    if cfg["run_name"] in expected and Path(cfg["output_dir"]).name in groups:
                        folders.add(work / cfg["output_dir"])
    found, queued = defaultdict(list), defaultdict(list)
    for folder in sorted({p.resolve() for p in folders if p.is_dir()}):
        for path in sorted(folder.iterdir()):
            archive = re.fullmatch(r"(.+)\.(?:crash|failed|interrupted)\d+", path.name)
            if archive and archive[1] in expected:
                continue
            if path.is_dir() and (path.name in expected or (path / "config.json").is_file()):
                found[path.name].append(path)
        for state in sorted((folder / "_queue").glob("*/jobs.json")):
            for item in read_json(state)["jobs"]:
                queued[item["run_name"]].append((state, item, folder))
    return found, queued


def _inspect(directory, job, code_digest):
    from analysis.ravd_step3.matrix import Run, read_json
    from experiments.ravd import train

    cfg = read_json(directory / "config.json")
    if not isinstance(cfg, dict) or not isinstance(cfg.get("output_dir"), str) or not cfg["output_dir"].strip():
        raise ValueError("config.json must be a training config with an output_dir")
    digest = train.config_sha256(cfg)
    if digest != job["config_sha256"]:
        expected = job["train_config"]
        changed = sorted(k for k in (cfg.keys() | expected.keys()) - {"output_dir"} if cfg.get(k) != expected.get(k))
        raise ValueError(f"config differs from preregistration: {changed}")
    record = read_json(directory / "run_record.json")
    if record["config_sha256"] != digest or record["code_sha256"] != code_digest:
        raise ValueError("run_record config or code differs from the preregistered job")
    if record["status"] != "completed":
        raise ValueError(f"training status {record['status']!r}")
    history = read_json(directory / "history.json")
    if not isinstance(history, list) or not all(isinstance(row, dict) for row in history):
        raise ValueError("expected a list of epoch records")
    seconds = train.training_wall_seconds(record, history)
    if len(history) != cfg["epochs"]:
        raise ValueError("history length differs from the registered training schedule")
    scores = [row["val_metrics"][cfg["selection_metric"]] for row in history]
    if not all(math.isfinite(score) for score in scores):
        raise ValueError("nonfinite validation history")
    if type(record["selected_epoch"]) is not int or record["selected_epoch"] != scores.index(max(scores)) + 1:
        raise ValueError("selected_epoch differs from the earliest validation maximum")
    for artifact in ("selected.pt", "val_predictions_selected.npz"):
        path = directory / artifact
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"missing or empty {path}")
        if path.is_symlink():
            raise ValueError(f"selected artifact must belong to its run: {path}")
    return Run(directory, {**cfg, "output_dir": str(directory.parent)}, record, seconds)


class Matrix:
    def __init__(self, work, preregistration):
        self.work = Path(work).resolve()
        self.path = Path(preregistration).resolve()
        self.reg, self.digest = _registration(self.path)
        self.seeds = self.reg["seeds"]
        self.series_names = {}
        self.groups = {}
        self.runs, self.issues = {}, {}
        expected = self._index()
        self._collect(expected)

    def _index(self):
        from experiments.ravd.freeze_v4 import registered_series

        names = {m["config"]["method"]: m["name"] for m in self.reg["methods"].values()}
        for group, dataset, student, method, series in registered_series():
            self.series_names[dataset, student, names[method]] = series
            self.groups.update(dict.fromkeys(series.values(), group))
        return {j["train_config"]["run_name"]: j for j in self.reg["jobs"]}

    def _collect(self, expected):
        found, queued = _locations(self.work, self.path.parent, self.reg, expected)
        for name in sorted((found.keys() | queued.keys()) - expected.keys()):
            self.issues[name] = {"status": "unregistered", "reason": "job outside preregistration",
                                 "directories": list(map(str, found[name]))}
        for name, job in expected.items():
            paths, states = found[name], queued[name]
            group = "step4_" + self.groups[name]
            try:
                if len(states) > 1 or any(folder.name != group for _, _, folder in states):
                    raise ValueError("duplicate queue entry or wrong queue group")
                if states:
                    state, item, _ = states[0]
                    if item["status"] != "completed":
                        status = "failed" if item["status"] in ("nan", "failed") else "unfinished"
                        self.issues[name] = {"status": status, "reason": f"queue status {item['status']}",
                                             "queue": str(state), "directories": list(map(str, paths))}
                        continue
                    if item["config_sha256"] != job["config_sha256"]:
                        raise ValueError(f"queue config differs from registration: {state}")
                if not paths:
                    raise FileNotFoundError("run directory missing")
                if len(paths) != 1 or paths[0].parent.name != group:
                    raise ValueError(f"expected one run directory in {group}")
                self.runs[name] = _inspect(paths[0], job, self.reg["code"]["sha256"])
            except (OSError, ValueError, TypeError, KeyError) as exc:
                status = "missing" if isinstance(exc, FileNotFoundError) else "failed"
                self.issues[name] = {"status": status, "reason": str(exc), "directories": list(map(str, paths))}

    def inventory(self):
        from analysis.ravd_step3.matrix import Matrix as TrainingMatrix

        result = TrainingMatrix.inventory(self)
        result["groups"] = {
            group: {"expected": sum(g == group for g in self.groups.values()),
                    "completed": sum(self.groups[n] == group for n in self.runs)}
            for group in ("main", "mechanism")}
        return result

    def require_complete(self):
        if self.issues:
            raise ValueError(f"incomplete v4 matrix ({len(self.issues)} issues), see collect.json")

    def series(self, dataset, *, student, method):
        names = self.series_names[dataset, student, method]
        return {seed: self.runs[name] for seed, name in names.items()}
