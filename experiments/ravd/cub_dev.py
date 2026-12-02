"""Generate CUB development queues, selection specs and dependent training templates.

step1 and step3 write cub_step1.json and cub_step3.json for jobs.load_queue.
Pass the step2_templates output glob *.template.json to selection materialize,
and each select_<stage>.json to selection select.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import math
import os
from pathlib import Path

from . import configs, jobs, selection, weight_tables


# RAVD_CONFIG_V0.md §1.
_DATASET = "cub"
_BACKBONE = "mobilenet_v3_small"
_SEEDS = (17, 29, 43)
# RAVD_CONFIG_V0.md §3. L and A have no per-view loss.
_NO_VIEW_COEF = 0
_A_GRID = (0.25, 0.5, 1, 2)
_SELECTED_A = "${selected:B_a:coef_a}"
# RAVD_CONFIG_V0.md §4. For js_match the filename's gamma identifies the TC target CV.
_SCORING_TABLES = (("bw_tc", 1), ("bw_tc", 0.5), ("bw_tc", 2), ("js_match", 1))
# RAVD_CONFIG_V0.md §6. Each grid is in the frozen selection order.
_DKD_FIXED = {"alpha": 1, "target_mode": "image_label", "warmup_epochs": 1}
_DKD_BETAS = (1, 2, 4, 8)
_LS_WEIGHTS = (1, 3, 9, 18)
_SDD_MODES = ("label", "prediction")
_FERKD_PAIRS = (("true", 0.1), ("max", 0.1), ("true", 0.2), ("max", 0.2))
_FERKD_FIXED = {"lower": 0.15, "calib_upper": 0.30, "upper": 0.95,
                "apply_to": "local", "denominator": "kept"}


@dataclass(frozen=True)
class _Candidate:
    label: str
    method: str
    coef_a: float | None = None
    params: dict = field(default_factory=dict)
    weight_table: str | None = None

    def config(self, paths, seed, output_dir, *, template):
        base = configs.base_config(paths, _DATASET, _BACKBONE, seed, self.label, output_dir)
        # Validate the template's fixed fields with a legal grid value before inserting the token.
        coef_a = _A_GRID[0] if template else self.coef_a
        config = configs.method_config(base, self.method, self.params, coef_a, self.weight_table)
        if template:
            config["coef_a"] = _SELECTED_A
        return config


def _weighted(kind, gamma, coef_a=None):
    filename = weight_tables.table_filename(kind, gamma)
    return _Candidate(Path(filename).stem, "weighted", coef_a, weight_table=filename)


def _step1():
    return {
        None: [_Candidate(method, method, _NO_VIEW_COEF) for method in ("L", "A")],
        "B_a": [_Candidate(f"B_a{a:g}", "B", a) for a in _A_GRID],
    }


def _step2(score_T):
    groups = {
        "B_w": [_weighted(kind, gamma) for kind, gamma in _SCORING_TABLES],
        "dkd": [_Candidate(f"dkd_beta{beta}", "dkd", params={**_DKD_FIXED, "beta": beta})
                for beta in _DKD_BETAS],
        "ls": [_Candidate(f"ls_kd{w}", "ls", params={"kd_weight": w}) for w in _LS_WEIGHTS],
        "sdd": [_Candidate(f"sdd_{mode}", "sdd", params={"weight_mode": mode})
                for mode in _SDD_MODES],
    }
    if score_T is not None:
        groups["ferkd"] = [
            _Candidate(f"ferkd_{score}_e{epsilon:g}", "ferkd",
                       params={**_FERKD_FIXED, "score_type": score, "epsilon": epsilon, "score_T": score_T})
            for score, epsilon in _FERKD_PAIRS
        ]
    return groups


def _ferkd_temperature(override, report_path):
    if override is None:
        if report_path is None:
            raise ValueError("teacher_report_path is null")
        report = selection._json((jobs.REPO_ROOT / report_path).read_bytes())
        if not isinstance(report, dict) or "formal_raw_temperature" not in report:
            raise ValueError(f"{report_path} is missing formal_raw_temperature")
        value = report["formal_raw_temperature"]
    else:
        value = float(override)
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise ValueError("score_T must be a finite positive number")
    return float(value)


def _step3(result_path, train_wraw):
    result = selection._json(result_path.read_bytes())
    if not isinstance(result, dict) or result.get("stage") != "B_w":
        raise ValueError("expected a selection result for stage B_w")
    if "schema" in result and result["schema"] != "ravd_selection_result_v1":
        raise ValueError("expected schema ravd_selection_result_v1")
    chosen = result.get("chosen_config")
    if not isinstance(chosen, dict) or "coef_a" not in chosen:
        raise ValueError("B_w chosen_config must contain coef_a")
    for key, expected in (("method", "weighted"), ("dataset", _DATASET), ("student_backbone", _BACKBONE)):
        if key in chosen and chosen[key] != expected:
            raise ValueError(f"B_w chosen_config.{key} must be {expected}")
    path = chosen.get("weight_table_path")
    if not isinstance(path, str) or "\0" in path:
        raise ValueError("B_w chosen_config must contain a weight_table_path filename")
    for kind, gamma in _SCORING_TABLES:
        if os.path.basename(path) == weight_tables.table_filename(kind, gamma):
            family = "tc" if kind == "bw_tc" else "js_match"
            break
    else:
        raise ValueError(f"weight_table_path does not name a frozen B_w scoring table: {path!r}")
    if train_wraw and family != "tc":
        raise ValueError("Wraw tables exist only for the tc scoring family. B_w selected js_match.")
    a = chosen["coef_a"]
    controls = [_Candidate("Vfixed", "Vfixed", a), _weighted(f"wm_{family}", gamma, a),
                _weighted(f"ws_{family}", gamma, a)]
    if train_wraw:
        controls.append(_weighted("wraw", gamma, a))
    controls.append(_Candidate("Vmean", "Vmean", a))
    return {None: controls}


def _spec_path(path, directory):
    """Train reads relative paths from the repository, select reads them from the spec."""
    if os.path.isabs(path):
        return path
    return os.path.join(os.path.relpath(jobs.REPO_ROOT, directory.resolve()), path)


def _write(args, paths, groups):
    template = args.action == "step2_templates"
    output_dir = args.output_dir
    if output_dir is None:
        runs = args.out / "runs"
        output_dir = str(runs) if runs.is_absolute() else os.path.relpath(runs, jobs.REPO_ROOT)
    files, entries = {}, []
    for stage, candidates in groups.items():
        run_names = {}
        for candidate in candidates:
            by_seed = {}
            for seed in _SEEDS:
                config = candidate.config(paths, seed, output_dir, template=template)
                name = config["run_name"]
                filename = f"{name}.template.json" if template else f"{name}.json"
                files[filename] = config
                entries.append({"config": filename})
                by_seed[str(seed)] = name
            run_names[candidate.label] = by_seed
        if stage is not None:
            spec = {
                "schema": "ravd_selection_v1", "stage": stage, "seeds": list(_SEEDS),
                "manifest_path": _spec_path(paths["datasets"][_DATASET]["manifest_path"], args.out),
                "output_dir": _spec_path(output_dir, args.out),
                "order": list(run_names), "candidates": run_names,
            }
            selection._validate_spec(spec)
            files[f"select_{stage}.json"] = spec

    queue_file = None
    if not template:
        name = f"cub_{args.action}"
        queue_file = f"{name}.json"
        files[queue_file] = {
            "schema": "ravd_job_queue_v1", "queue_name": name, "gpus": args.gpus,
            "per_gpu": args.per_gpu, "gpu_hour_budget": args.gpu_hour_budget,
            "num_workers": args.num_workers, "jobs": entries,
        }
    selection._publish(args.out, files, queue=queue_file)
    count = len(entries)
    detail = ""
    if template:
        scoring = len(groups["B_w"]) * len(_SEEDS)
        detail = f" ({scoring} RAVD, {count - scoring} baselines)"
    print(f"{args.action}: {count} jobs{detail}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    first = actions.add_parser("step1", help="generate the L, A and B queue")
    templates = actions.add_parser("step2_templates", help="generate RAVD and baseline templates")
    controls = actions.add_parser("step3", help="generate controls using the selected B_w")
    for command in (first, templates, controls):
        command.add_argument("--paths", type=Path, required=True, help="ravd_paths_v1 JSON")
        command.add_argument("--out", type=Path, required=True, help="directory for generated JSON")
        command.add_argument("--output-dir", help="training run directory (default: OUT/runs)")
    for command in (first, controls):
        command.add_argument("--gpus", type=int, nargs="+", required=True)
        command.add_argument("--per-gpu", type=int, required=True)
        command.add_argument("--gpu-hour-budget", type=float, required=True)
        command.add_argument("--num-workers", type=int, required=True)
    templates.add_argument("--ferkd-score-T", metavar="T", help="override the formal head temperature")
    controls.add_argument("--selection", type=Path, required=True, help="B_w selection result JSON")
    decision = controls.add_mutually_exclusive_group(required=True)
    decision.add_argument("--train-wraw", action="store_true", dest="train_wraw")
    decision.add_argument("--no-wraw", action="store_false", dest="train_wraw")
    args = parser.parse_args(argv)
    try:
        paths = configs.load_paths(args.paths)
        if _DATASET not in paths["datasets"]:
            raise ValueError("cub is missing from the paths file")
        if args.action == "step1":
            groups = _step1()
        elif args.action == "step3":
            groups = _step3(args.selection, args.train_wraw)
        else:
            try:
                report_path = paths["datasets"][_DATASET]["teacher_report_path"]
                score_T = _ferkd_temperature(args.ferkd_score_T, report_path)
            except (ValueError, OSError, OverflowError) as exc:
                _write(args, paths, _step2(None))
                raise ValueError("FerKD templates require the pending v0 score_T. Supply --ferkd-score-T "
                                 f"or formal_raw_temperature in teacher_report_path. {exc}") from exc
            groups = _step2(score_T)
        _write(args, paths, groups)
        return 0
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
