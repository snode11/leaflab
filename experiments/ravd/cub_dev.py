"""Generate CUB development queues, selection specs and dependent training templates.

step1 and step3 write cub_step1.json and cub_step3.json for jobs.load_queue.
Pass the step2_templates output glob *.template.json to selection materialize,
and each select_<stage>.json to selection select.
amend_baselines generates the post hoc FerKD and LS comparisons defined after inspecting
the CUB development results. Its selection specs use the CUB development run directory.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field, replace
import math
import os
from pathlib import Path

from . import configs, jobs, objectives, selection, weight_tables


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
_DRAVD_TC = weight_tables.table_filename("bw_tc", 1)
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
    view_target_logits_path: str | None = None
    weight_table_nc: str | None = None
    source_config: dict = field(default_factory=dict)

    def config(self, paths, seed, output_dir, *, template):
        base = configs.base_config(paths, _DATASET, _BACKBONE, seed, self.label, output_dir)
        # Controls inherit the selected training settings and inputs across all three seeds.
        base.update({k: v for k, v in self.source_config.items()
                     if k in base and k not in ("seed", "run_name", "output_dir", "weights_dir")})
        table_dir = os.path.dirname(self.source_config.get("weight_table_path", ""))
        if table_dir:
            base["weights_dir"] = table_dir
        if self.view_target_logits_path is not None:
            base["view_target_logits_path"] = self.view_target_logits_path
        # Validate the template's fixed fields with a legal grid value before inserting the token.
        coef_a = _A_GRID[0] if template else self.coef_a
        config = configs.method_config(base, self.method, self.params, coef_a,
                                       self.weight_table, self.weight_table_nc)
        if template:
            config["coef_a"] = _SELECTED_A
        return config


_LS_T2_KD9 = _Candidate("ls_t2_kd9", "ls", params={"kd_weight": 9, "T": 2})


def _weighted(kind, gamma, coef_a=None):
    filename = weight_tables.table_filename(kind, gamma)
    return _Candidate(Path(filename).stem, "weighted", coef_a, weight_table=filename)


def _step1():
    return {
        None: [_Candidate(method, method, _NO_VIEW_COEF) for method in ("L", "A")],
        "B_a": [_Candidate(f"B_a{a:g}", "B", a) for a in _A_GRID],
    }


def _ls_candidates():
    return [_Candidate(f"ls_kd{w}", "ls", params={"kd_weight": w}) for w in _LS_WEIGHTS]


def _ferkd_candidates(score_T, *, unit_calibration=False, coef_a=None):
    suffix = "_c1" if unit_calibration else ""
    calibration = {"calib_T": 1} if unit_calibration else {}
    return [
        _Candidate(f"ferkd_{score}_e{epsilon:g}{suffix}", "ferkd", coef_a,
                   {**_FERKD_FIXED, "score_type": score, "epsilon": epsilon, "score_T": score_T, **calibration})
        for score, epsilon in _FERKD_PAIRS
    ]


def _step2(score_T, oof_path):
    groups = {
        "B_w": [_weighted(kind, gamma) for kind, gamma in _SCORING_TABLES],
        "dkd": [_Candidate(f"dkd_beta{beta}", "dkd", params={**_DKD_FIXED, "beta": beta})
                for beta in _DKD_BETAS],
        "ls": _ls_candidates(),
        "sdd": [_Candidate(f"sdd_{mode}", "sdd", params={"weight_mode": mode})
                for mode in _SDD_MODES],
        "B_oof": [_Candidate("B_oof", "B", view_target_logits_path=oof_path)],
    }
    if score_T is not None:
        groups["ferkd"] = _ferkd_candidates(score_T)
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


def _selection_result(result_path, stage, method):
    result = selection._json(result_path.read_bytes())
    if not isinstance(result, dict) or result.get("stage") != stage:
        raise ValueError(f"expected a selection result for stage {stage}")
    if "schema" in result and result["schema"] != "ravd_selection_result_v1":
        raise ValueError("expected schema ravd_selection_result_v1")
    chosen = result.get("chosen_config")
    if not isinstance(chosen, dict) or "coef_a" not in chosen:
        raise ValueError(f"{stage} chosen_config must contain coef_a")
    for key, expected in (("method", method), ("dataset", _DATASET), ("student_backbone", _BACKBONE)):
        if key in chosen and chosen[key] != expected:
            raise ValueError(f"{stage} chosen_config.{key} must be {expected}")
    return result


def _bw_table(chosen):
    path = chosen.get("weight_table_path")
    if not isinstance(path, str) or "\0" in path:
        raise ValueError("B_w chosen_config must contain a weight_table_path filename")
    for kind, gamma in _SCORING_TABLES:
        if os.path.basename(path) == weight_tables.table_filename(kind, gamma):
            return kind, gamma
    raise ValueError(f"weight_table_path does not name a frozen B_w scoring table: {path!r}")


def _step3(result_path):
    chosen = _selection_result(result_path, "B_w", "weighted")["chosen_config"]
    kind, gamma = _bw_table(chosen)
    family = "tc" if kind == "bw_tc" else "js_match"
    a = chosen["coef_a"]
    raw_kind = "wraw_match" if family == "tc" else "wraw_js_match"
    controls = [_Candidate("Vfixed", "Vfixed", a), _weighted(f"wm_{family}", gamma, a),
                _weighted(f"ws_{family}", gamma, a), _weighted(raw_kind, gamma, a),
                _Candidate("Vmean", "Vmean", a)]
    return {None: controls}


def _dravd_grid(coef_a):
    return [_Candidate(f"dravd_js{gamma:g}_b{beta}", "dravd", coef_a, {"beta_nc": beta},
                       weight_table=_DRAVD_TC, weight_table_nc=weight_tables.table_filename("js_match", gamma))
            for beta in (1, 2) for gamma in (1, 0.5)]


def _cub_run_names(paths, label, output_dir):
    return {str(seed): configs.base_config(paths, _DATASET, _BACKBONE, seed, label, output_dir)["run_name"]
            for seed in _SEEDS}


def _amend_baselines(args, paths):
    result = _selection_result(args.selection_dir / "B_a.json", "B_a", "B")
    a = result["chosen_config"]["coef_a"]
    score_T = _ferkd_temperature(None, paths["datasets"][_DATASET]["teacher_report_path"])
    groups = {
        "ferkd_c1": _ferkd_candidates(score_T, unit_calibration=True, coef_a=a),
        "ls_t2": [replace(_LS_T2_KD9, coef_a=a)],
    }
    prior_ls = {c.label: _cub_run_names(paths, c.label, args.output_dir) for c in _ls_candidates()}
    return groups, {"ls_t2": prior_ls}


def _chosen_runs(result, label, paths, out):
    """Use the selected run identities, or the CUB generator names for a compact choice."""
    if "candidates" not in result:
        return _cub_run_names(paths, label, out)
    try:
        per_seed = result["candidates"][label]["per_seed"]
        return {seed: entry["run_name"] for seed, entry in per_seed.items()}
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"{result['stage']}: missing per_seed run names for {label}") from exc


def _amend_step3(args, paths):
    bw_result = _selection_result(args.bw_selection, "B_w", "weighted")
    d_result = _selection_result(args.dravd_selection, "D_ravd", "dravd")
    bw_config, d_config = bw_result["chosen_config"], d_result["chosen_config"]
    kind, gamma = _bw_table(bw_config)
    bw = _weighted(kind, gamma, bw_config["coef_a"])
    if bw_result.get("chosen", bw.label) != bw.label:
        raise ValueError("B_w chosen label differs from the selected weight table")
    grid = {c.label: c for c in _dravd_grid(d_config["coef_a"])}
    label = d_result.get("chosen")
    if not isinstance(label, str) or label not in grid:
        raise ValueError("D_ravd chosen label must belong to the frozen grid")
    d = grid[label]
    params = d_config.get("method_params")
    objectives.validate_method("dravd", params)
    if params != d.params:
        raise ValueError("D_ravd chosen label and beta_nc disagree")
    for key, filename in (("weight_table_path", d.weight_table), ("weight_table_nc_path", d.weight_table_nc)):
        if key in d_config and (not isinstance(d_config[key], str) or os.path.basename(d_config[key]) != filename):
            raise ValueError(f"D_ravd chosen label and {key} disagree")

    head = bw_config.get("formal_head_path", paths["datasets"][_DATASET]["formal_head_path"])
    controls = [replace(bw, label="B_oof_w", view_target_logits_path=configs.oof_view_logits_path(head),
                        source_config=bw_config)]
    if d.params["beta_nc"] == 2:
        controls.append(replace(d, label="dravd_same", params=params, weight_table_nc=d.weight_table,
                                source_config=d_config))
    final_runs = {bw.label: _chosen_runs(bw_result, bw.label, paths, args.out),
                  d.label: _chosen_runs(d_result, d.label, paths, args.out)}
    return {None: controls}, final_runs


def _spec_path(path, directory):
    """Train reads relative paths from the repository, select reads them from the spec."""
    if os.path.isabs(path):
        return path
    return os.path.join(os.path.relpath(jobs.REPO_ROOT, directory.resolve()), path)


def _selection_spec(stage, run_names, manifest, output_dir, directory):
    spec = {
        "schema": "ravd_selection_v1", "stage": stage, "seeds": list(_SEEDS),
        "manifest_path": _spec_path(manifest, directory), "output_dir": _spec_path(output_dir, directory),
        "order": list(run_names), "candidates": run_names,
    }
    selection._validate_spec(spec)
    return spec


def _write(args, paths, groups, *, existing_runs=None):
    template = args.action == "step2_templates"
    output_dir = args.output_dir
    if output_dir is None:
        runs = args.out / "runs"
        output_dir = str(runs) if runs.is_absolute() else os.path.relpath(runs, jobs.REPO_ROOT)
    manifest = paths["datasets"][_DATASET]["manifest_path"]
    files, entries = {}, []
    stage_runs = {stage: dict(names) for stage, names in (existing_runs or {}).items()}
    for stage, candidates in groups.items():
        run_names = stage_runs.setdefault(stage, {})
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
    for stage, run_names in stage_runs.items():
        if stage is not None:
            files[f"select_{stage}.json"] = _selection_spec(stage, run_names, manifest, output_dir, args.out)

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
    amend2 = actions.add_parser("amend_step2", help="generate the D-RAVD queue using the selected B_a")
    amend3 = actions.add_parser("amend_step3", help="generate control jobs and the final selection spec")
    baselines = actions.add_parser("amend_baselines", help="generate the post hoc CUB FerKD and LS comparisons")
    for command in (first, templates, controls, amend2, amend3, baselines):
        command.add_argument("--paths", type=Path, required=True, help="ravd_paths_v1 JSON")
        command.add_argument("--out", type=Path, required=True, help="directory for generated JSON")
        command.add_argument("--output-dir", required=command is baselines,
                             help="CUB development run directory" if command is baselines
                             else "training run directory (default: OUT/runs)")
    for command in (first, controls, amend2, amend3, baselines):
        command.add_argument("--gpus", type=int, nargs="+", required=True)
        command.add_argument("--per-gpu", type=int, required=True)
        command.add_argument("--gpu-hour-budget", type=float, required=True)
        command.add_argument("--num-workers", type=int, required=True)
    templates.add_argument("--ferkd-score-T", metavar="T", help="override the formal head temperature")
    controls.add_argument("--selection", type=Path, required=True, help="B_w selection result JSON")
    amend2.add_argument("--selection", type=Path, required=True, help="B_a selection result JSON")
    amend3.add_argument("--bw-selection", type=Path, required=True, help="B_w selection result JSON")
    amend3.add_argument("--dravd-selection", type=Path, required=True, help="D_ravd selection result JSON")
    baselines.add_argument("--selection-dir", type=Path, required=True, help="CUB development _selection directory")
    args = parser.parse_args(argv)
    try:
        paths = configs.load_paths(args.paths)
        if _DATASET not in paths["datasets"]:
            raise ValueError("cub is missing from the paths file")
        existing_runs = None
        if args.action == "step1":
            groups = _step1()
        elif args.action == "step3":
            groups = _step3(args.selection)
        elif args.action == "amend_step2":
            result = _selection_result(args.selection, "B_a", "B")
            groups = {"D_ravd": _dravd_grid(result["chosen_config"]["coef_a"])}
        elif args.action == "amend_step3":
            groups, final_runs = _amend_step3(args, paths)
            existing_runs = {"final": final_runs}
        elif args.action == "amend_baselines":
            groups, existing_runs = _amend_baselines(args, paths)
        else:
            dataset = paths["datasets"][_DATASET]
            oof_path = configs.oof_view_logits_path(dataset["formal_head_path"])
            try:
                score_T = _ferkd_temperature(args.ferkd_score_T, dataset["teacher_report_path"])
            except (ValueError, OSError, OverflowError) as exc:
                _write(args, paths, _step2(None, oof_path))
                raise ValueError("FerKD templates require the pending v0 score_T. Supply --ferkd-score-T "
                                 f"or formal_raw_temperature in teacher_report_path. {exc}") from exc
            groups = _step2(score_T, oof_path)
        _write(args, paths, groups, existing_runs=existing_runs)
        return 0
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
