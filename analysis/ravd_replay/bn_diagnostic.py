"""Selected-checkpoint validation and train-overview BN recalibration for E4."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import torch
from torch.nn.modules.batchnorm import _BatchNorm

from experiments.ravd import evaluate, single_flip, students, train
from experiments.ravd.data.dataset import _ImageRows, _read_manifest, epoch_order, make_loader
from . import DATASETS, SEEDS, STUDENT
from .jobs_c import E4_ARMS, MODERN_EPOCHS

BATCH = 12
ORDER_SEED = 17
SOURCE_COMMIT = "95980a881310fbe9af92dff49aceced9401f2b1b"
FIELDS = ("image_ids", "labels", "s_over", "pooled", "fused_probs")


def matrix():
    return {f"diag_R4_{ds}_dinov2_{STUDENT}_{arm}_s{seed}": (ds, arm, seed)
            for ds in DATASETS for arm in E4_ARMS for seed in SEEDS}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compare_arrays(reference, predictions):
    if set(reference) != set(FIELDS) or set(predictions) != set(FIELDS):
        raise ValueError("validation prediction field names differ")
    result = {}
    for name in FIELDS:
        left, right = reference[name], predictions[name]
        same = (left.shape == right.shape and left.dtype == right.dtype
                and left.tobytes(order="C") == right.tobytes(order="C"))
        field = {"equal": same, "shape": list(left.shape), "dtype": str(left.dtype)}
        if not same:
            field.update(reproduced_shape=list(right.shape), reproduced_dtype=str(right.dtype))
            if left.shape == right.shape and left.dtype == right.dtype:
                field["unequal_values"] = int(np.count_nonzero(left != right))
                if left.dtype.kind == "f":
                    field["max_abs_difference"] = float(np.max(np.abs(left - right)))
        result[name] = field
    return result


def development_images(config, split):
    if split not in ("train", "val"):
        raise ValueError("BN diagnostics accept train and val only")
    manifest = _read_manifest(config)
    if manifest.get("scope") != "development" or manifest.get("test_sealed") is not True:
        raise ValueError("expected a sealed development manifest")
    if {r["split"] for r in manifest["records"]} != {"train", "val"}:
        raise ValueError("expected only training and validation records")
    rows = ((i, r) for i, r in enumerate(manifest["records"]) if r["split"] == split)
    return _ImageRows(manifest, config["image_root"], rows, input_resolution=config["input_resolution"])


def checked_batches(loader, work):
    for batch in loader:
        if (work / "STOP.json").exists():
            raise RuntimeError("another run stopped the diagnostic")
        yield batch


@torch.no_grad()
def recalibrate(model, batches, expected_ids, device):
    model.requires_grad_(False).eval()
    layers = [m for m in model.modules() if isinstance(m, _BatchNorm)]
    if not layers or not all(m.track_running_stats for m in layers):
        raise ValueError("expected tracked BatchNorm layers")
    for layer in layers:
        layer.reset_running_stats()
        layer.momentum = None
        layer.train()
    if any(m.training for m in model.modules() if not isinstance(m, _BatchNorm)):
        raise ValueError("a non-BatchNorm module is in train mode")
    ids = []
    sizes = []
    for batch in batches:
        ids.extend(batch["image_ids"])
        sizes.append(len(batch["image_ids"]))
        model(batch["views"].to(device))
    used = len(expected_ids) // BATCH * BATCH
    if ids != expected_ids[:used] or not sizes or any(n != BATCH for n in sizes):
        raise ValueError("training coverage, batch size or sample order differs")
    if any(int(m.num_batches_tracked) != len(sizes) or
           not (torch.isfinite(m.running_mean).all() and torch.isfinite(m.running_var).all()) for m in layers):
        raise ValueError("invalid BN running statistics or update count")
    model.eval()
    return {"images": len(ids), "batches": len(sizes), "last_batch_size": sizes[-1],
            "bn_layers": len(layers), "updates_per_layer": len(sizes), "order_seed": ORDER_SEED,
            "order_epoch": 1, "drop_last": True, "available_images": len(expected_ids),
            "dropped_images": len(expected_ids) - used, "dropped_image_ids": expected_ids[used:],
            "all_included_ids_checked": True}


def load_state(path):
    state = torch.load(path, map_location="cpu", weights_only=True)
    return state["epoch"], state["model_state_dict"]


def run(stage, name, source, work, device, workers, release):
    dataset, arm, seed = matrix()[name]
    directory = source / name
    dest = work / "runs" / name
    dest.mkdir(parents=True, exist_ok=True)
    cfg = read(directory / "config.json")
    record = read(directory / "run_record.json")
    if (cfg["run_name"], cfg["dataset"], cfg["seed"], cfg["recipe"], cfg["batch_size"],
        cfg["bn_mode"], record["status"]) != (
            name, dataset, seed, single_flip.MODERN, BATCH, single_flip.MODERN_BN, "completed"):
        raise ValueError(f"unexpected E4 config or record for {name}")
    train.apply_determinism(device)
    val = development_images(cfg, "val")
    model = students.build_student(val.num_classes, cfg["student_backbone"],
                                   **single_flip.student_options(cfg)).float()
    selected_epoch, state = load_state(directory / "selected.pt")
    if selected_epoch != record["selected_epoch"] or not 1 <= selected_epoch <= MODERN_EPOCHS:
        raise ValueError("selected checkpoint epoch differs from E4 record")
    model.load_state_dict(state, strict=True)
    model.to(device)
    if stage == "reproduce":
        last_epoch, final = load_state(directory / "last.pt")
        if last_epoch != MODERN_EPOCHS or last_epoch != read(directory / "history.json")[-1]["epoch"]:
            raise ValueError("final checkpoint is not the last E4 epoch")
        if (state.keys() != final.keys() or any(state[k].shape != final[k].shape or
            state[k].dtype != final[k].dtype for k in state)):
            raise ValueError("final checkpoint has an inconsistent model state")
        if selected_epoch == last_epoch and any(not torch.equal(state[k], final[k]) for k in state):
            raise ValueError("selected and final weights differ for the same epoch")
        del final
        evaluate.write_json(dest / "config.json", cfg)
        result = {"run": name, "dataset": dataset, "arm": arm, "seed": seed, "selected_epoch": selected_epoch,
                  "final_epoch": last_epoch, "source_release": SOURCE_COMMIT, "diagnostic_release": release}
    else:
        result = read(dest / "metrics.json")
        if not (work / "reproduction_passed.json").is_file() or not result["reproduced"]:
            raise RuntimeError("the 40-run reproduction gate is closed")
        training = development_images(cfg, "train")
        order = epoch_order(len(training), ORDER_SEED, 1)
        loader = make_loader(training, BATCH, order=order, drop_last=True, num_workers=workers)
        result["calibration"] = recalibrate(model, checked_batches(loader, work),
                                             [training.image_ids[i] for i in order], device)
    del state
    val_loader = make_loader(val, BATCH, num_workers=workers)
    pred, metrics = evaluate.evaluate_model(model, checked_batches(val_loader, work), device)
    if not all(math.isfinite(value) for value in metrics.values()):
        raise ValueError("nonfinite validation metric")
    if stage == "reproduce":
        with np.load(directory / "val_predictions_selected.npz", allow_pickle=False) as reference:
            result["array_comparison"] = compare_arrays(reference, pred)
        result["reproduced"] = all(field["equal"] for field in result["array_comparison"].values())
        result["original"] = metrics
        result["validation_images"] = len(val)
        evaluate.write_json(dest / "metrics.json", result)
        if not result["reproduced"]:
            raise ValueError(f"selected validation arrays differ for {name}: {result['array_comparison']}")
        evaluate.write_predictions(dest / "val_predictions_original.npz", pred)
    else:
        result["recalibrated"] = metrics
        evaluate.write_predictions(dest / "val_predictions_recalibrated.npz", pred)
        evaluate.write_json(dest / "metrics.json", result)
    print(json.dumps({"run": name, "stage": stage, "validation": metrics}, allow_nan=False), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("reproduce", "recalibrate"))
    p.add_argument("name", choices=matrix())
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("device")
    p.add_argument("release")
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    run(args.stage, args.name, args.source, args.work, torch.device(args.device), args.workers, args.release)


if __name__ == "__main__":
    main()
