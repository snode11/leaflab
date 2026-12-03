"""Plan RAVD confirmation and replication jobs from the selected CUB development runs."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import configs, cub_dev, selection, train


_STAGES = ("B_a", "B_w", "D_ravd", "B_oof", "dkd", "ls", "sdd", "ferkd", "final", "ferkd_c1", "ls_t2")
_MOBILE = "mobilenet_v3_small"
_CONFIRM_SEEDS = (61, 83)
_FIVE_SEEDS = (*cub_dev._SEEDS, *_CONFIRM_SEEDS)
_RUN_FIELDS = {"seed", "run_name", "output_dir"}
_SV_RATES = (1e-4, 5e-5, 2e-4, 4e-4)
_STATISTICS = {"n_boot": 10000, "rng_seed": 20261210, "alpha": 0.05,
               "tost_margin_pp": 0.5, "mean_threshold_pp": 0.5, "required_positive": 4}


def _check_fields(left, right, fields, context):
    different = sorted(k for k in fields if k not in left or k not in right
                       or selection._canonical(left[k]) != selection._canonical(right[k]))
    if different:
        raise ValueError(f"{context}: different fields {', '.join(different)}")


def transfer(source, paths, dataset, backbone, seed, label, output_dir):
    """Apply a fitted CUB method to a target dataset, student and teacher inventory."""
    source = train.validate_config(source)
    base = configs.base_config(paths, dataset, backbone, seed, label, output_dir)
    _check_fields(source, base, configs._TRAIN_DEFAULTS, f"{label}: frozen training settings")
    if "view_target_logits_path" in source:
        base["view_target_logits_path"] = configs.oof_view_logits_path(base["formal_head_path"])
    params = source["method_params"]
    if source["method"] == "ferkd":
        report = paths["datasets"][dataset]["teacher_report_path"]
        params = {**params, "score_T": cub_dev._ferkd_temperature(None, report)}
    table = source["weight_table_path"]
    table_nc = source.get("weight_table_nc_path")
    return configs.method_config(base, source["method"], params, source["coef_a"],
                                 Path(table).name if table is not None else None,
                                 Path(table_nc).name if table_nc is not None else None)


def _source(runs, label):
    reference = None
    for seed in cub_dev._SEEDS:
        name = f"cub_mnv3s_{label}_s{seed}"
        config = train.validate_config(selection._json((runs / name / "config.json").read_bytes()))
        if config["run_name"] != name or config["seed"] != seed:
            raise ValueError(f"{name}: source run_name or seed differs from its directory")
        if reference is None:
            reference = config
        else:
            fields = (reference.keys() | config.keys()) - {"run_name", "seed"}
            _check_fields(reference, config, fields, f"{name}: source configs differ across seeds")
    return reference


def _development(runs):
    chosen, selected = {}, {}
    for stage in _STAGES:
        result = selection._json((runs / "_selection" / f"{stage}.json").read_bytes())
        if not isinstance(result, dict) or result.get("stage", stage) != stage:
            raise ValueError(f"expected a selection result for stage {stage}")
        if result.get("schema", selection._RESULT_SCHEMA) != selection._RESULT_SCHEMA:
            raise ValueError(f"{stage}: expected schema {selection._RESULT_SCHEMA}")
        label = result.get("chosen")
        if not isinstance(label, str) or not configs._NAME.fullmatch(label):
            raise ValueError(f"{stage}: invalid chosen label {label!r}")
        if stage == "final" and label not in (chosen["B_w"], chosen["D_ravd"]):
            raise ValueError("final must select the chosen B_w or D_ravd")
        chosen[stage] = label
        if label not in selected:
            selected[label] = _source(runs, label)
        if "chosen_config" in result:
            snapshot = result["chosen_config"]
            if not isinstance(snapshot, dict):
                raise ValueError(f"{stage}: chosen_config must be an object")
            fields = (snapshot.keys() | selected[label].keys()) - _RUN_FIELDS
            _check_fields(snapshot, selected[label], fields,
                          f"{stage}/{label}: chosen_config and source")

    kind, gamma = cub_dev._bw_table(selected[chosen["B_w"]])
    family = "tc" if kind == "bw_tc" else "js_match"
    raw = "wraw_match" if family == "tc" else "wraw_js_match"
    controls = [cub_dev._weighted(k, gamma).label for k in (f"wm_{family}", f"ws_{family}", raw)]
    labels = ["L", "A", chosen["B_a"], chosen["B_w"], chosen["D_ravd"], chosen["B_oof"], "B_oof_w",
              chosen["dkd"], chosen["ls_t2"], chosen["sdd"], chosen["ferkd_c1"], "Vfixed", *controls]
    d = selected[chosen["D_ravd"]]
    if d["method"] != "dravd":
        raise ValueError("D_ravd must select a dravd configuration")
    if d["method_params"]["beta_nc"] == 2 and any(
        (runs / f"cub_mnv3s_dravd_same_s{seed}").exists() for seed in cub_dev._SEEDS
    ):
        labels.append("dravd_same")
    if len(labels) != len(set(labels)):
        raise ValueError("duplicate first-layer label in CUB development choices")
    sources = {label: selected[label] if label in selected else _source(runs, label) for label in labels}
    return chosen, sources


def _single_view(paths, out, output_dir, queued):
    specs, templates = {}, {}
    for backbone in ("mobilenet_v3_large", "efficientnet_b0"):
        stage = f"sv_{configs._BACKBONES[backbone]}"
        candidates = {}
        for rate in _SV_RATES:
            label = f"sv_lr{rate:.0e}"
            by_seed = {}
            for seed in cub_dev._SEEDS:
                base = configs.base_config(paths, "cub", backbone, seed, label, output_dir, lr_encoder=rate)
                config = configs.method_config(base, "A", {}, 0)
                queued.append(config)
                by_seed[str(seed)] = config["run_name"]
            candidates[label] = by_seed
        manifest = paths["datasets"]["cub"]["manifest_path"]
        specs[f"select_{stage}.json"] = cub_dev._selection_spec(stage, candidates, manifest, output_dir, out)
        for seed in _CONFIRM_SEEDS:
            base = configs.base_config(paths, "cub", backbone, seed, "sv_selected", output_dir)
            template = configs.method_config(base, "A", {}, 0)
            template["lr_encoder"] = f"${{selected:{stage}:lr_encoder}}"
            templates[f"{template['run_name']}.template.json"] = template
    return specs, templates


def _plan(args):
    paths, paths_t2 = configs.load_paths(args.paths), configs.load_paths(args.paths_t2)
    chosen, sources = _development(args.cub_dev_runs)
    for label, source in sources.items():
        replay = transfer(source, paths, "cub", _MOBILE, 17, label, args.output_dir)
        _check_fields(source, replay, (source.keys() | replay.keys()) - _RUN_FIELDS,
                      f"{label}: CUB transfer self-check")

    t2_labels = ("A", chosen["B_a"], chosen["final"], chosen["ferkd_c1"])
    groups = (
        (paths, "cub", "resnet18", sources, _FIVE_SEEDS, ""),
        (paths, "cub", _MOBILE, sources, _CONFIRM_SEEDS, ""),
        (paths, "aircraft", _MOBILE, sources, _FIVE_SEEDS, ""),
        (paths_t2, "cub", _MOBILE, t2_labels, _FIVE_SEEDS, "t2_"),
        (paths_t2, "aircraft", _MOBILE, t2_labels, _FIVE_SEEDS, "t2_"),
    )
    queued = []
    for inventory, dataset, backbone, labels, seeds, prefix in groups:
        for label in labels:
            for seed in seeds:
                queued.append(transfer(sources[label], inventory, dataset, backbone, seed,
                                       prefix + label, args.output_dir))
    specs, templates = _single_view(paths, args.out, args.output_dir, queued)
    files = {f"{cfg['run_name']}.json": cfg for cfg in queued}
    job_files = list(files)
    files.update(specs)
    files["freeze_v1_spec.json"] = {
        "label": "v1",
        "manifests": {d: cub_dev._spec_path(paths["datasets"][d]["manifest_path"], args.out)
                      for d in ("cub", "aircraft")},
        "job_configs": job_files,
        "selection_rules": {
            "cub_dev_chosen": chosen, "first_layer_labels": list(sources), "rule": selection._RULE,
            "baseline_selection": "Replication uses ferkd_c1 and ls_t2, post hoc corrections "
                                  "registered after reviewing the CUB development results.",
        },
        "primary_family": [], "statistics": _STATISTICS, "test_checkpoints": [],
    }
    queue_file = "rep_main.json"
    files[queue_file] = {
        "schema": "ravd_job_queue_v1", "queue_name": "rep_main",
        **{k: getattr(args, k) for k in sorted(selection._QUEUE_SETTINGS)},
        "jobs": [{"config": name} for name in job_files],
    }
    selection._publish(args.out / "sv2", templates)
    selection._publish(args.out, files, queue=queue_file)
    print(f"{args.out / queue_file} ({len(job_files)} jobs)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    plan = parser.add_subparsers(required=True).add_parser("plan")
    plan.add_argument("--paths", type=Path, required=True, help="DINOv2 ravd_paths_v1 JSON")
    plan.add_argument("--paths-t2", type=Path, required=True, help="ViT-B/16 ravd_paths_v1 JSON")
    plan.add_argument("--cub-dev-runs", type=Path, required=True)
    plan.add_argument("--out", type=Path, required=True, help="directory for plan files")
    plan.add_argument("--output-dir", required=True, help="output_dir for training runs")
    plan.add_argument("--gpus", type=int, nargs="+", required=True)
    plan.add_argument("--per-gpu", type=int, required=True)
    plan.add_argument("--gpu-hour-budget", type=float, required=True)
    plan.add_argument("--num-workers", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        _plan(args)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
