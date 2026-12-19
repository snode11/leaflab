"""Evaluate verified nine-site checkpoints and combine authorized archived predictions."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path

import numpy as np
import torch

from . import evaluate, single_stats, students, train
from .data.dataset import _ImageRows, file_sha256, make_loader
from .gcal_development import save
from .gcal_plan import check, read
from .nine_development import FROZEN, WORK, git, native_name
from .nine_plan import DATASETS, PLAN, SEEDS, analyze


def authorize(commit):
    check(commit == git("rev-parse", "HEAD") == git("rev-parse", "@{upstream}")
          and commit == git("log", "-1", "--format=%H", "--", str(FROZEN))
          and not git("diff", "HEAD"), "unconfirmed freeze")
    frozen = read(FROZEN)
    check(frozen == read(WORK / "frozen.json") and frozen["plan"] == PLAN
          and read(WORK / "verified.json")["commit"] == commit, "verification gate")
    anchors = [r for r in frozen["runs"] if r["arm"] == "repeat"]
    check(len(anchors) == 3 and {r["dataset"] for r in anchors} == set(DATASETS)
          and all(r["identical_epochs"] == 60 for r in anchors), "reproduction gate")
    return [r for r in frozen["runs"] if r["arm"] != "repeat" and r["status"] == "completed"]


def reference_name(d, a, s):
    if a == "R":
        return native_name(d, s)
    if a == "Gcal":
        return f"gcal_val_recal_{d}_dinov2_mnv3l_G_modern_cal_s{s}"
    prefix = "w8_cars" if d == "cars" else ("w3_reg_baselines_" if a == "M" else "e4_mech_val_recal_") + d
    method = {"G": "G_modern", "D": "region_uniform_donor", "M": "region_uniform_class_mean"}[a]
    return f"{prefix}_dinov2_mnv3l_{method}_s{s}"


def official_rows(spec, dataset):
    manifest = read(spec["manifest"])
    check(manifest["dataset"] == dataset, "manifest dataset")
    rows = [(i, r) for i, r in enumerate(manifest["records"]) if r["split"] == "test"]
    ref = single_stats.load_predictions(spec["reference"])
    check(Path(spec["reference"]).parent.name == native_name(dataset, 101)
          and [r["image_id"] for _, r in rows] == ref.image_ids.tolist()
          and [r["label"] for _, r in rows] == ref.labels.tolist()
          and len(manifest["class_names"]) == ref.probs.shape[1], "official image order or labels")
    return _ImageRows(manifest, spec["images"], rows, input_resolution=352)


def infer(commit, rows, names, *, work=WORK):
    check(len(set(names)) == len(names) and set(names) <= {r["run_name"] for r in rows}, "unlisted job")
    uuid = os.environ["CUDA_VISIBLE_DEVICES"]
    check(uuid.startswith("GPU-") and torch.cuda.device_count() == 1
          and torch.cuda.get_device_name(0) == "NVIDIA L40", "device")
    device = torch.device("cuda:0")
    train.apply_determinism(device)
    sources = read(work / "official.json")
    datasets = {}
    for name in names:
        row, = [r for r in rows if r["run_name"] == name]
        d = row["dataset"]
        folder = work / "runs" / name
        cfg = train.validate_config(folder / "config.json")
        rec = read(folder / "run_record.json")
        check(cfg["run_name"] == name and cfg["seed"] == row["seed"] and cfg["dataset"] == d
              and cfg == read(work / "configs" / (name + ".json"))
              and rec["config_sha256"] == train.config_sha256(cfg) and rec["selected_epoch"] == row["epoch"]
              and rec["input_sha256"]["formal_head_path"] == file_sha256(cfg["formal_head_path"]), name)
        path = folder / "selected.pt"
        check(git("hash-object", str(path)) == row["checkpoint_blob"], "frozen checkpoint")
        state = torch.load(path, weights_only=True, map_location="cpu")
        check(state["epoch"] == row["epoch"], "selection")
        if d not in datasets:
            datasets[d] = official_rows(sources[d], d)
        data = datasets[d]
        student = students.build_student(num_classes=data.num_classes, backbone=cfg["student_backbone"],
                                         pretrained_state=None, trainable_stages=cfg["trainable_stages"])
        student.load_state_dict(state["model_state_dict"], strict=True)
        student.to(device=device, dtype=torch.float32)
        dest = work / "inference" / name
        dest.mkdir(parents=True, exist_ok=False)
        started = datetime.now(timezone.utc).isoformat()
        output, metrics = evaluate.evaluate_model(student, make_loader(data, cfg["batch_size"], num_workers=4), device)
        file = dest / "test_predictions_selected.npz"
        evaluate.write_predictions(file, output)
        save(dest / "run_record.json", dict(commit=commit, epoch=state["epoch"], name=name, gpu_uuid=uuid,
                                            start=started, end=datetime.now(timezone.utc).isoformat(),
                                            metrics=metrics, prediction_blob=git("hash-object", str(file))))
        print(name, "completed", flush=True)


def collect(commit, rows):
    sources = read(WORK / "references.json")
    runs, epochs = {}, {}
    for d in DATASETS:
        runs[d], epochs[d] = {}, {}
        for a in ["G", "R", "M", "D"] + (["Gcal"] if d != "cars" else []):
            runs[d][a], epochs[d][a] = {}, {}
            for s in SEEDS:
                name = reference_name(d, a, s)
                src = sources[name]
                path = Path(src["file"])
                check(path.parent.name == name and src["view"] == "recal" and 1 <= src["epoch"] <= 60, name)
                pred = single_stats.load_predictions(path)
                data = single_stats.align({a: {s: pred}}, n_seeds=1)
                check(abs(float(data.metrics[a][s].macro_recall * 100) - src["mr_pct"]) < 1e-10,
                      f"{name} archived MR")
                runs[d][a][s], epochs[d][a][s] = pred, src["epoch"]
    for row in rows:
        d, s, a, name = (row[k] for k in ("dataset", "seed", "arm", "run_name"))
        path = WORK / "inference" / name / "test_predictions_selected.npz"
        rec = read(path.parent / "run_record.json")
        check(rec["commit"] == commit and rec["name"] == name and rec["epoch"] == row["epoch"]
              and rec["prediction_blob"] == git("hash-object", str(path)), name)
        pred = single_stats.load_predictions(path)
        check(float(single_stats.align({a: {s: pred}}, n_seeds=1).metrics[a][s].macro_recall)
              == rec["metrics"]["macro_recall"], name)
        runs[d].setdefault(a, {})[s] = pred
        epochs[d].setdefault(a, {})[s] = row["epoch"]
    for d, arms in runs.items():
        ref = arms["R"][101]
        for by_seed in arms.values():
            for pred in by_seed.values():
                check(np.array_equal(pred.image_ids, ref.image_ids) and np.array_equal(pred.labels, ref.labels)
                      and pred.probs.shape == ref.probs.shape, f"{d} alignment")
    return runs, epochs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    parser.add_argument("action", choices=["infer", "analyze"])
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    rows = authorize(args.commit)
    if args.action == "infer":
        infer(args.commit, rows, args.names)
    else:
        results = analyze(*collect(args.commit, rows))
        save(WORK / "results.json", dict(freeze_commit=args.commit, plan=PLAN, **results))


if __name__ == "__main__":
    main()
