"""Evaluate frozen full-frame students and join the two authorized Stage 1 controls."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

import torch

from analysis.ravd_replay.analysis_test import _load_authorized_test_prediction
from . import evaluate, freeze, single_stats, students, train
from .data.dataset import _ImageRows, file_sha256, make_loader
from .global_teacher_view import ARMS, PLANS, analyze, check, plan_for, read
from .global_view_development import controls, variant

FROZEN = {"aircraft": "experiments/ravd/global_view/frozen.json",
          "cub": "experiments/ravd/global_view/cub/frozen.json"}


def authorize(commit, work, stage1, dataset="aircraft"):
    """Require an exact checkout of the pushed freeze and its local checkpoint receipts."""
    plan = plan_for(dataset)
    repo = Path(__file__).resolve().parents[2]

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    check(git("rev-parse", "HEAD").decode().strip() == commit, "freeze checkout mismatch")
    check(git("rev-parse", "origin/main").decode().strip() == commit, "unconfirmed main")
    check(not git("diff", "HEAD", "--", "experiments/ravd", "analysis/ravd_replay", "tools/gpu_pool.py"),
          "modified evaluation sources")
    raw = git("show", f"{commit}:{FROZEN[dataset]}")
    check(raw == (repo / FROZEN[dataset]).read_bytes() == (work / "frozen.json").read_bytes(), "freeze mismatch")
    frozen = json.loads(raw)
    check(frozen["plan"] == plan, "analysis plan mismatch")
    receipt = read(work / "verification_inputs.json")
    check(file_sha256(work / "frozen.json") == receipt["freeze"] and file_sha256(stage1) == receipt["stage1"],
          "input records differ from the freeze")
    source = read(stage1)
    configs, seeds = controls(source, dataset)
    check(seeds == frozen["seeds"] and len(frozen["pairs"]) == len(configs), "pair count")
    check({(p["arm"], p["seed"]) for p in frozen["pairs"]} == set(configs), "pair identity")
    for row in frozen["pairs"]:
        cfg = configs[row["arm"], row["seed"]]
        check(cfg["run_name"] == row["run_name"], "mismatched reference")
    return frozen, receipt, source, configs


def infer(args, frozen, receipt, source, configs):
    cfg = train.validate_config(args.config)
    name = cfg["run_name"]
    row, = [p for p in frozen["pairs"] if p["run_name"] == name]
    original = configs[row["arm"], row["seed"]]
    check(cfg == variant(original), "training config mismatch")
    directory = args.work / "runs" / name
    check(read(directory / "config.json") == cfg, "checkpoint config")
    check(file_sha256(cfg["formal_head_path"]) == read(directory / "run_record.json")["input_sha256"]["formal_head_path"],
          "teacher head provenance")
    checkpoint = directory / "selected.pt"
    raw, _ = evaluate._read_frozen_checkpoint(cfg, checkpoint, receipt["checkpoints"])
    state = torch.load(raw, map_location="cpu", weights_only=True)
    check(state["epoch"] == row["full_frame"]["epoch"], "selected epoch mismatch")
    device = torch.device("cuda:0")
    check(torch.cuda.get_device_name(device) == "NVIDIA L40", "L40 required")
    train.apply_determinism(device)
    spec = source["preregistration"]["record"]["datasets"][args.dataset]
    check(file_sha256(args.manifest) == spec["manifest_sha256"], "official manifest mismatch")
    manifest = read(args.manifest)
    check(manifest["schema"] == "ravd_split_manifest_v1" and manifest["dataset"] == args.dataset, "dataset")
    rows = [(i, r) for i, r in enumerate(manifest["records"]) if r["split"] == "test"]
    check(freeze.test_ids_sha256(r["image_id"] for _, r in rows) == spec["test_ids_sha256"], "official ID order")
    data = _ImageRows(manifest, args.images, rows, input_resolution=cfg["input_resolution"])
    model = students.build_student(num_classes=data.num_classes, backbone=cfg["student_backbone"],
                                   pretrained_state=None, trainable_stages=cfg["trainable_stages"])
    model.load_state_dict(state["model_state_dict"], strict=True)
    model.to(device=device, dtype=torch.float32)
    dest = args.work / "inference" / name
    dest.mkdir(parents=True, exist_ok=False)
    predictions, metrics = evaluate.evaluate_model(model, make_loader(data, cfg["batch_size"],
                                                                      num_workers=args.workers), device)
    file = dest / "test_predictions_selected.npz"
    evaluate.write_predictions(file, predictions)
    evaluate.write_json(dest / "run_record.json", {
        "status": "completed", "commit": args.commit, "selected_epoch": state["epoch"],
        "config_sha256": train.config_sha256(cfg), "prediction_sha256": file_sha256(file),
        "gpu_name": torch.cuda.get_device_name(device), "metrics": metrics,
    })


def summarize(args, frozen, receipt, source, configs):
    directories = read(args.run_dirs)
    checkpoints = {x["run_name"]: x["checkpoint_sha256"] for x in source["test_checkpoints"]}
    reg = source["preregistration"]
    runs = {a: {} for a in ARMS}
    for row in frozen["pairs"]:
        arm, seed, name = row["arm"], row["seed"], row["run_name"]
        cfg = configs[arm, seed]
        record = read(args.work / "inference" / name / "run_record.json")
        file = args.work / "inference" / name / "test_predictions_selected.npz"
        check(record["status"] == "completed" and record["commit"] == args.commit and
              record["gpu_name"] == "NVIDIA L40" and record["selected_epoch"] == row["full_frame"]["epoch"]
              and record["config_sha256"] == train.config_sha256(variant(cfg))
              and record["prediction_sha256"] == file_sha256(file), name)
        runs[arm + "_prime"][seed] = single_stats.load_predictions(file)
        runs[arm][seed], _ = _load_authorized_test_prediction(
            Path(directories[name]), run_name=name, dataset=args.dataset, frozen_digest=receipt["stage1"],
            prereg_digest=reg["sha256"], expected_ckpt_sha256=checkpoints[name],
            expected_test_ids_sha256=reg["record"]["datasets"][args.dataset]["test_ids_sha256"])
    result = analyze(runs, frozen, args.dataset)
    evaluate.write_json(args.work / "results.json", {"freeze_commit": args.commit, **result})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=PLANS, default="aircraft")
    parser.add_argument("commit")
    parser.add_argument("work", type=Path)
    parser.add_argument("stage1", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    job = actions.add_parser("infer")
    for key in ("config", "manifest", "images"):
        job.add_argument(key, type=Path)
    job.add_argument("--workers", type=int, default=4)
    actions.add_parser("summarize").add_argument("run_dirs", type=Path)
    args = parser.parse_args()
    authorized = authorize(args.commit, args.work, args.stage1, args.dataset)
    (infer if args.action == "infer" else summarize)(args, *authorized)


if __name__ == "__main__":
    main()
