"""Locate registered runs and verify their terminal training records."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re

from experiments.ravd import configs, freeze, single_step3_jobs as jobs, train


def read_json(path):
    return json.loads(Path(path).read_bytes())


@dataclass
class Run:
    directory: Path
    config: dict
    record: dict
    seconds: float

    @property
    def name(self):
        return self.config["run_name"]


def _locations(work, registration, prereg_dir, names):
    # The generator permits the config directory and the run root to have different parents.
    roots = {work, work / "runs", *(prereg_dir / p for p in registration["run_roots"]),
             *(work / p for p in registration["run_roots"])}
    parents = set(roots)
    groups = {f"step3_{group}" for group in (*jobs.MATRIX_GROUPS, jobs.WALL)}
    for root in roots:
        for group in groups:
            parents.update((root / group, root / "runs" / group))
    found = defaultdict(set)
    queued = defaultdict(list)
    configs_index = work / "step3_job_configs.json"
    if configs_index.is_file():
        for config_path in read_json(configs_index):
            config_path = work / config_path
            if config_path.is_file():
                cfg = read_json(config_path)
                if cfg.get("run_name") in names:
                    parents.add(work / cfg["output_dir"])
    # A registered run root can be an ancestor of the generator's custom "runs" directory.
    search = {*(prereg_dir / p for p in registration["run_roots"]), *(work / p for p in registration["run_roots"]),
              work / "runs"}
    for root in {p.resolve() for p in search if p.is_dir()}:
        for folder, children, files in os.walk(root):
            parent = Path(folder)
            if parent.name in groups:
                parents.add(parent)
                children.clear()
            elif "config.json" in files:
                children.clear()
            else:
                if names.keys() & set(children):
                    parents.add(parent)
                children[:] = [n for n in children if n not in names and n != "_queue"]
    for parent in {p.resolve() for p in parents}:
        if parent.is_dir():
            if parent.name in groups:
                for state in (parent / "_queue").glob("*/jobs.json"):
                    for item in read_json(state)["jobs"]:
                        queued[item["run_name"]].append((str(state), item))
            for path in parent.iterdir():
                archived = re.fullmatch(r"(.+)\.(?:crash|failed|interrupted)\d+", path.name)
                if archived and archived.group(1) in names:
                    continue
                in_group = parent.name in groups and (path / "config.json").is_file()
                if (path.name in names or in_group) and path.is_dir():
                    found[path.name].add(path.resolve())
    return found, queued


def _inspect(directory, job, registration):
    cfg = train.validate_config(directory / "config.json")
    expected = job["train_config"]
    is_wall = freeze._is_wall_clock(expected)
    actual = {k: v for k, v in cfg.items() if k != "output_dir"}
    if is_wall:
        if train.WALL_CLOCK_LIMIT not in actual:
            raise ValueError("wall-clock job has no measured time limit")
        actual.pop(train.WALL_CLOCK_LIMIT)
    if train.config_sha256(actual) != job["config_sha256"]:
        keys = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
        raise ValueError(f"config differs from preregistration {keys}")
    record = read_json(directory / "run_record.json")
    if record["status"] != "completed":
        raise ValueError(f"training status {record['status']!r}")
    if record["config_sha256"] != train.config_sha256(cfg):
        raise ValueError("run_record config differs from config.json")
    if record["code_sha256"] != registration["code"]["sha256"]:
        raise ValueError("run_record code differs from preregistration")
    history = read_json(directory / "history.json")
    if not isinstance(history, list) or not all(isinstance(entry, dict) for entry in history):
        raise ValueError("history must contain epoch records")
    seconds = train.training_wall_seconds(record, history)
    scores = [e["val_metrics"][cfg["selection_metric"]] for e in history]
    if not all(math.isfinite(score) for score in scores):
        raise ValueError("nonfinite validation history")
    if record["selected_epoch"] != max(range(len(scores)), key=scores.__getitem__) + 1:
        raise ValueError("selected_epoch differs from the earliest validation maximum")
    if is_wall:
        limit = cfg[train.WALL_CLOCK_LIMIT]
        before = sum(e["train_seconds"] + e["val_seconds"] for e in history[:-1])
        if (record[train.WALL_CLOCK_LIMIT] != limit or record["wall_clock_used_seconds"] != seconds
                or record["stopped_epoch"] != len(history) or before >= limit
                or record["stopped_by_wall_clock"] != (len(history) < cfg["epochs"])
                or (len(history) < cfg["epochs"] and seconds < limit) or len(history) > cfg["epochs"]):
            raise ValueError("history differs from wall-clock stopping rule")
    elif len(history) != cfg["epochs"]:
        raise ValueError("history is shorter or longer than the registered training schedule")
    for name in ("selected.pt", "last.pt", "val_predictions_selected.npz"):
        path = directory / name
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(f"missing or empty {path}")
    # The output directory is a storage location, excluded by train.config_sha256.
    return Run(directory, {**cfg, "output_dir": str(directory.parent)}, record, seconds)


class Matrix:
    def __init__(self, work, preregistration):
        self.work = Path(work).resolve()
        self.path = Path(preregistration).resolve()
        check = freeze.verify_preregistration(self.path)
        self.reg, self.digest = freeze.load_preregistration(self.path)
        if not check["ok"] or self.digest != check["digest"]:
            raise ValueError(f"preregistration verification failed: {check['code_mismatch']}")
        self.seeds = self.reg["seeds"]
        self.runs = {}
        self.issues = {}
        self._collect()

    def _collect(self):
        expected = {j["train_config"]["run_name"]: j for j in self.reg["jobs"]}
        found, queued = _locations(self.work, self.reg, self.path.parent, expected)
        for name in sorted((found.keys() | queued.keys()) - expected.keys()):
            self.issues[name] = {"status": "unregistered", "reason": "job in matrix group outside preregistration",
                                 "directories": sorted(map(str, found[name]))}
        for name, job in expected.items():
            paths = found[name]
            try:
                state = queued.get(name, [])
                if len(state) > 1:
                    raise ValueError("registered job claimed by multiple queues")
                if state and state[0][1]["status"] != "completed":
                    path, item = state[0]
                    status = "failed" if item["status"] in ("nan", "failed") else "unfinished"
                    self.issues[name] = {"status": status, "reason": f"queue status {item['status']}",
                                         "queue": path, "directories": sorted(map(str, paths))}
                    continue
                if not paths:
                    raise FileNotFoundError("run directory missing")
                if len(paths) != 1:
                    raise ValueError(f"multiple run directories: {sorted(map(str, paths))}")
                run = _inspect(next(iter(paths)), job, self.reg)
                if state and state[0][1]["config_sha256"] != train.config_sha256(run.config):
                    raise ValueError(f"queue config differs from trained config: {state[0][0]}")
                self.runs[name] = run
            except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
                status = "missing" if isinstance(exc, FileNotFoundError) else "failed"
                self.issues[name] = {"status": status, "reason": str(exc),
                                     "directories": sorted(map(str, paths))}
        configs = [job["train_config"] for job in expected.values()]
        for name, run in list(self.runs.items()):
            if train.WALL_CLOCK_LIMIT not in run.config:
                continue
            ref = freeze._wall_clock_reference(configs, run.config, self.role_method("main"))["run_name"]
            if ref not in self.runs or run.config[train.WALL_CLOCK_LIMIT] != self.runs[ref].seconds:
                del self.runs[name]
                self.issues[name] = {"status": "failed", "reason": f"wall-clock limit differs from {ref}",
                                     "directories": [str(run.directory)]}

    def inventory(self):
        return {"complete": not self.issues, "expected": len(self.reg["jobs"]), "completed": len(self.runs),
                "missing": [n for n, v in self.issues.items() if v["status"] == "missing"],
                "failed": [n for n, v in self.issues.items() if v["status"] == "failed"],
                "unregistered": [n for n, v in self.issues.items() if v["status"] == "unregistered"],
                "unfinished": [n for n, v in self.issues.items() if v["status"] == "unfinished"],
                "issues": self.issues, "runs": {n: {"directory": str(r.directory),
                    "selected_epoch": r.record["selected_epoch"], "training_wall_seconds": r.seconds}
                    for n, r in self.runs.items()}}

    def require_complete(self):
        if self.issues:
            raise ValueError(f"incomplete matrix ({len(self.issues)} jobs), run collect for the list")

    def role_name(self, role):
        return self.reg["methods"][role]["name"]

    def role_method(self, role):
        return self.reg["methods"][role]["config"]["method"]

    def series(self, dataset, *, role=None, method=None, teacher=jobs.STRONG_TEACHER, student=jobs.MAIN_STUDENT):
        """Resolve one standard-recipe series by frozen role or training method."""
        if (role is None) == (method is None):
            raise ValueError("select exactly one role or method")
        expected_method = self.role_method(role) if role else method
        prefix = f"{dataset}_{teacher}_{student}_"
        result = {}
        for run in self.runs.values():
            cfg = run.config
            if (cfg["dataset"] != dataset or cfg["method"] != expected_method
                    or cfg["student_backbone"] != jobs.STUDENTS[student]
                    or cfg["input_resolution"] != configs._SINGLE_VIEW_DEFAULTS[jobs.STUDENTS[student]]["input_resolution"]
                    or cfg.get("recipe") == "strong" or cfg["epochs"] != self.reg["time_limit"]["epochs"]
                    or not run.name.startswith(prefix)):
                continue
            seed = cfg["seed"]
            suffix = f"_s{seed}"
            if not run.name.endswith(suffix):
                raise ValueError(f"{run.name}: seed differs from the registered name")
            if role in ("main", "comparator") and run.name != prefix + self.role_name(role) + suffix:
                continue
            if seed in result:
                raise ValueError(f"ambiguous {prefix}{expected_method} seed {seed}")
            result[seed] = run
        if set(result) != set(self.seeds):
            raise ValueError(f"{prefix}{expected_method} needs registered seeds {self.seeds}, found {sorted(result)}")
        return {s: result[s] for s in self.seeds}
