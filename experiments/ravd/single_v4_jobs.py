"""Prepare inputs and materialize the v4 replay + region RET confirmation jobs."""
from __future__ import annotations

import argparse
from itertools import product
import json
import os
from pathlib import Path
import re
import shlex
import sys

from . import freeze, selection, single_step3_jobs as jobs3, single_training, single_v4 as v4, train
from .single_dev_jobs import read


def _template(jobs, key, method):
    """The common training fields of the five frozen v3 jobs in this setting."""
    dataset, _, student = key
    prefix = f"{'_'.join(key)}_{method}_x25"
    template = None
    for seed in jobs3.SEEDS:
        name = f"{prefix}_s{seed}"
        cfg = jobs.get(name)
        if (cfg is None or cfg["seed"] != seed or cfg["method"] != method or cfg["dataset"] != dataset
                or cfg["student_backbone"] != jobs3.STUDENTS[student] or cfg["input_resolution"] != v4.RESOLUTIONS[student]
                or cfg["epochs"] != jobs3.STANDARD_EPOCHS or "recipe" in cfg
                or cfg["method_params"].get("scale_multiplier") != v4.MULTIPLIER):
            raise ValueError(f"expected a frozen standard v3 job for {name}")
        fields = {k: v for k, v in cfg.items() if k not in ("seed", "run_name")}
        if template is not None and freeze.canonical_bytes(fields) != freeze.canonical_bytes(template):
            raise ValueError(f"{name} differs across frozen v3 seeds")
        template = fields
    return template


class Setting:
    def __init__(self, entry, base, jobs):
        self.key = (entry["dataset"], entry["teacher"], entry["student"])
        self.tag = "_".join(self.key)
        self.targets, self.scales, self.g_path = (base / entry[k] for k in ("targets", "scales", "g_config"))
        self.donor = self.targets / "ret_donor.npz"
        _, main_methods = v4.GROUP_LAYOUT["main"]
        self.templates = {m: _template(jobs, self.key, m) for m in main_methods if m != v4.MAIN}
        # The RET control is frozen for MobileNet; EfficientNet has the matching replay + ranking row.
        source = v4.RET_CONTROL if self.key[2] == "mnv3l" else v4.REPLAY_RANK
        ret = _template(jobs, self.key, source)
        params = ret["method_params"]
        if params.get("main", v4.REPLAY_RANK) != v4.REPLAY_RANK or params["rank_scale_multiplier"] != v4.MULTIPLIER:
            raise ValueError(f"{self.tag} requires the frozen replay + region ranking coefficients at x25")
        self.templates[v4.MAIN] = {**ret, "method": v4.MAIN, "method_params": {**params, "main": v4.REPLAY_RANK}}
        for method, cfg in self.templates.items():
            scale = "crop_replay" if method == v4.MAIN else method
            paths = {"region_targets_path": self.target("crop"), "gradient_scale_path": self.scale(scale)}
            if method == v4.MAIN:
                paths.update(edge_targets_path=self.target("edges"), rank_gradient_scale_path=self.scale("region_rank"))
            for field, path in paths.items():
                if Path(cfg[field]).resolve() != path.resolve():
                    raise ValueError(f"{self.tag} {method}: frozen {field} differs from the step3 setting")

    def target(self, kind):
        return self.donor if kind == "ret_donor" else self.targets / jobs3.TARGET_FILES[kind]

    def scale(self, method):
        return self.scales / f"{method}.json"

    def inputs(self):
        cfg = self.templates[v4.MAIN]
        targets = ("crop", "edges", "ret_donor") if self.key[2] == "mnv3l" else ("crop", "edges")
        for kind in targets:
            out = self.target(kind)
            yield out, [sys.executable, "-m", "experiments.ravd.single_targets", kind,
                        "--manifest", cfg["manifest_path"], "--teacher-dir", str(Path(cfg["formal_head_path"]).parent),
                        "--out", str(out)]
        for method in ("crop_replay", "region_rank", "region_sdd"):
            out = self.scale(method)
            yield out, [sys.executable, "-m", "experiments.ravd.single_training", "--base", str(self.g_path),
                        "--method", method, "--targets", str(self.target(jobs3.SCALE_TARGET[method])), "--out", str(out)]


class Spec:
    def __init__(self, path, preregistration=None, work=None):
        path = Path(path).resolve()
        spec = read(path)
        base = path.parent
        record_path = Path(preregistration).resolve() if preregistration else base / spec["preregistration"]
        record = freeze.validate_preregistration(read(record_path))
        jobs = {j["train_config"]["run_name"]: j["train_config"] for j in record["jobs"]}
        self.work = Path(work).resolve() if work else base / spec["work"] / "step4"
        self.runs = base / spec["runs"]
        self.run_roots = {self.runs.resolve(), *((record_path.parent / p).resolve() for p in record["run_roots"])}
        self.settings = {}
        for entry in spec["settings"]:
            key = (entry["dataset"], entry["teacher"], entry["student"])
            if key in v4.SETTINGS:
                if key in self.settings:
                    raise ValueError(f"duplicate step3 setting {key}")
                self.settings[key] = Setting(entry, base, jobs)
        if set(self.settings) != set(v4.SETTINGS):
            raise ValueError(f"missing v4 settings: {sorted(set(v4.SETTINGS) - self.settings.keys())}")


def missing(spec):
    report = {}
    listed = set()
    for key in v4.SETTINGS:
        setting = spec.settings[key]
        entries = []
        for path, command in setting.inputs():
            if path not in listed and not path.is_file():
                prefix = "" if path.parent.is_dir() else shlex.join(["mkdir", "-p", str(path.parent)]) + " && "
                entries.append({"file": str(path), "command": prefix + shlex.join(command)})
                listed.add(path)
        if entries:
            report[setting.tag] = entries
    return report


def _check_result_seed(path, root, require_seed):
    identified = False
    for directory in path.parents:
        # The scan root may group many runs; its suffix only identifies files directly inside it.
        name = directory.name if directory != root or directory == path.parent else ""
        match = re.search(r"(?:^|_)s(\d+)$", name)
        named = int(match[1]) if match else None
        cfg = directory / "config.json"
        config = read(cfg) if cfg.is_file() else None
        seed = config.get("seed") if isinstance(config, dict) else None
        if named in v4.SEEDS or seed in v4.SEEDS:
            raise ValueError(f"v4 seed already has results: {path}")
        identified = identified or type(seed) is int or named is not None
        if directory == root:
            break
    if require_seed and not identified:
        raise ValueError(f"cannot identify the seed of existing results: {path}")


def _raise_walk_error(error):
    raise error


def check_run_roots(roots):
    """Identify partial runs from their config or their seeded run directory, including nested outputs."""
    for root in sorted(roots):
        if not root.exists() or any(parent in roots for parent in root.parents):
            continue
        for folder, _, files in os.walk(root, onerror=_raise_walk_error):
            result = next((f for f in files if f == "history.json" or f.startswith("test_metrics")
                           or ("predictions" in f and f.endswith(".npz"))), None)
            # Other test-prefixed files can also be shared teacher inputs outside a seeded run.
            candidate = result or next((f for f in files if f.startswith("test_")), None)
            if candidate is not None:
                _check_result_seed(Path(folder) / candidate, root, require_seed=result is not None)


def write_jobs(spec, *, queues=False):
    check_run_roots(spec.run_roots)
    absent = missing(spec)
    if absent:
        raise ValueError("missing v4 inputs (run prepare):\n" +
                         "\n".join(item["file"] for items in absent.values() for item in items))
    for setting in spec.settings.values():
        for template in setting.templates.values():
            single_training.check_calibrations(template)

    artifacts, manifest, queue_files = {}, {}, {}
    for group, (settings, methods) in v4.GROUP_LAYOUT.items():
        members = []
        output_dir = str(spec.runs / f"step4_{group}")
        for key, method, seed in product(settings, methods, v4.SEEDS):
            setting = spec.settings[key]
            template = setting.templates[v4.MAIN if method in v4.METHODS else method]
            name = f"{setting.tag}_{method}_x25_s{seed}"
            cfg = {**template, "method": method, "run_name": name, "seed": seed, "output_dir": output_dir}
            if method == v4.DONOR:
                cfg["control_targets_path"] = str(setting.donor)
            artifacts[name + ".json"] = train.validate_config(cfg)
            members.append(cfg)
        manifest[group] = [str(spec.work / (cfg["run_name"] + ".json")) for cfg in members]
        if queues:
            for old_name, queue in jobs3.queues(group, members).items():
                name = "step4_" + old_name.removeprefix("step3_")
                queue_files[name + ".queue.json"] = {**queue, "queue_name": name}
    artifacts["step4_job_configs.json"] = manifest
    selection._publish(spec.work, {**artifacts, **queue_files})
    return {group: len(paths) for group, paths in manifest.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "configs", "matrix"))
    parser.add_argument("spec", type=Path, help="v3 step3 spec")
    parser.add_argument("preregistration", type=Path, nargs="?", help="v3 record (default: spec.preregistration)")
    parser.add_argument("--work", type=Path, help="config and queue directory (default: <spec.work>/step4)")
    args = parser.parse_args(argv)
    try:
        spec = Spec(args.spec, args.preregistration, args.work)
        if args.command == "prepare":
            report = missing(spec)
            print(json.dumps({"missing": report}, indent=2, ensure_ascii=False))
            return int(bool(report))
        print(json.dumps(write_jobs(spec, queues=args.command == "matrix")))
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
