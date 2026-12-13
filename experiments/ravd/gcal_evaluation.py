"""Evaluate frozen Gc students and join the two authorized Stage 1 controls."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

import torch

from analysis.ravd_replay.analysis_test import _load_authorized_test_prediction
from . import evaluate, freeze, single_stats, students, train
from .data.dataset import _ImageRows, file_sha256, make_loader
from .gcal_plan import ARMS, PLAN, analyze, check, read
from .gcal_development import controls, save, variant

FROZEN = "experiments/ravd/gcal/frozen.json"


def authorize(commit, work, stage1):
    """Require an exact checkout of the pushed freeze and its local checkpoint receipts."""
    repo = Path(__file__).resolve().parents[2]

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    check(git("rev-parse", "HEAD").decode().strip() == commit, "freeze checkout mismatch")
    check(git("rev-parse", "origin/gcal-followup").decode().strip() == commit, "unconfirmed freeze branch")
    check(not git("diff", "HEAD", "--", "experiments/ravd", "analysis/ravd_replay", "tools/gpu_pool.py"),
          "modified evaluation sources")
    raw = git("show", f"{commit}:{FROZEN}")
    check(raw == (repo / FROZEN).read_bytes() == (work / "frozen.json").read_bytes(), "freeze mismatch")
    frozen = json.loads(raw)
    check(frozen["plan"] == PLAN, "analysis plan mismatch")
    check(git("log", "-1", "--format=%H", "--", FROZEN).decode().strip() == commit, "not freeze commit")
    check(file_sha256(stage1) == frozen["precheck"]["stage1"], "Stage 1 identity")
    source = read(stage1)
    configs = controls(source)
    expected = {(d, s) for d in PLAN["datasets"] for s in PLAN["seeds"]}
    check(frozen["seeds"] == PLAN["seeds"] and len(frozen["pairs"]) == len(expected)
          and {(r["dataset"], r["seed"]) for r in frozen["pairs"]} == expected, "pair coverage")
    for row in frozen["pairs"]:
        d, s = row["dataset"], row["seed"]
        cfg = variant(configs[d, "G", s])
        check(row["native_names"] == {a: configs[d, a, s]["run_name"] for a in ("G", "R")}
              and cfg["run_name"] == row["run_name"] and train.config_sha256(cfg) == row["config_sha256"],
              "mismatched reference")
    return frozen, source, configs


def infer(args, frozen, source, configs):
    cfg = train.validate_config(args.config)
    name = cfg["run_name"]
    row, = [p for p in frozen["pairs"] if p["run_name"] == name]
    d = row["dataset"]
    original = configs[d, "G", row["seed"]]
    check(cfg == variant(original), "training config mismatch")
    directory = args.work / "runs" / name
    check(read(directory / "config.json") == cfg, "checkpoint config")
    check(file_sha256(cfg["formal_head_path"]) == read(directory / "run_record.json")["input_sha256"]["formal_head_path"],
          "teacher head provenance")
    checkpoint = directory / "selected.pt"
    raw, _ = evaluate._read_frozen_checkpoint(cfg, checkpoint, frozen["pairs"])
    state = torch.load(raw, map_location="cpu", weights_only=True)
    check(state["epoch"] == row["epoch"], "selected epoch mismatch")
    dest = args.work / "inference" / name
    dest.mkdir(parents=True, exist_ok=False)
    device = torch.device("cuda:0")
    check(torch.cuda.get_device_name(device) == "NVIDIA L40", "L40 required")
    train.apply_determinism(device)
    spec = source["preregistration"]["record"]["datasets"][d]
    check(file_sha256(args.manifest) == spec["manifest_sha256"], "official manifest mismatch")
    manifest = read(args.manifest)
    check(manifest["schema"] == "ravd_split_manifest_v1" and manifest["dataset"] == d, "dataset")
    rows = [(i, r) for i, r in enumerate(manifest["records"]) if r["split"] == "test"]
    check(freeze.test_ids_sha256(r["image_id"] for _, r in rows) == spec["test_ids_sha256"], "official ID order")
    data = _ImageRows(manifest, args.images, rows, input_resolution=cfg["input_resolution"])
    model = students.build_student(num_classes=data.num_classes, backbone=cfg["student_backbone"],
                                   pretrained_state=None, trainable_stages=cfg["trainable_stages"])
    model.load_state_dict(state["model_state_dict"], strict=True)
    model.to(device=device, dtype=torch.float32)
    predictions, metrics = evaluate.evaluate_model(model, make_loader(data, cfg["batch_size"],
                                                                      num_workers=args.workers), device)
    file = dest / "test_predictions_selected.npz"
    evaluate.write_predictions(file, predictions)
    evaluate.write_json(dest / "run_record.json", {
        "status": "completed", "commit": args.commit, "selected_epoch": state["epoch"],
        "config_sha256": train.config_sha256(cfg), "prediction_sha256": file_sha256(file),
        "gpu_name": torch.cuda.get_device_name(device), "metrics": metrics,
    })


def predictions(args, frozen, source, configs):
    directories = read(args.run_dirs)
    checkpoints = {x["run_name"]: x["checkpoint_sha256"] for x in source["test_checkpoints"]}
    reg = source["preregistration"]
    runs = {d: {a: {} for a in ARMS} for d in PLAN["datasets"]}
    for row in frozen["pairs"]:
        d, s, name = row["dataset"], row["seed"], row["run_name"]
        root = args.work / "inference" / name
        record = read(root / "run_record.json")
        file = root / "test_predictions_selected.npz"
        check(record["status"] == "completed" and record["commit"] == args.commit
              and record["gpu_name"] == PLAN["hardware"]["gpu"] and record["selected_epoch"] == row["epoch"]
              and record["config_sha256"] == row["config_sha256"]
              and record["prediction_sha256"] == file_sha256(file), name)
        runs[d]["Gc"][s] = single_stats.load_predictions(file)
        for a in ("G", "R"):
            old = configs[d, a, s]["run_name"]
            runs[d][a][s], _ = _load_authorized_test_prediction(
                Path(directories[old]), run_name=old, dataset=d, frozen_digest=frozen["precheck"]["stage1"],
                prereg_digest=reg["sha256"], expected_ckpt_sha256=checkpoints[old],
                expected_test_ids_sha256=reg["record"]["datasets"][d]["test_ids_sha256"])
    return runs


def summarize(args, frozen, source, configs):
    result = analyze(predictions(args, frozen, source, configs), frozen)
    jobs = {"training": len(frozen["pairs"]), "inference": sum(len(v["selected_epochs"])
            for v in result["datasets"].values()), "retries": 0, "failed": 0, "nan": 0}
    save(args.work / "results.json", {"freeze_commit": args.commit, "jobs": jobs, **result})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
    authorized = authorize(args.commit, args.work, args.stage1)
    (infer if args.action == "infer" else summarize)(args, *authorized)


if __name__ == "__main__":
    main()
