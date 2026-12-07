"""Byte-exact checks of paired training trajectories and selected validation predictions."""
from __future__ import annotations

import json

import numpy as np
import torch

from experiments.ravd import bn_recal, evaluate, single_flip, students, train
from experiments.ravd.data.dataset import file_sha256, make_loader
from .bn_diagnostic import compare_arrays, load_state, read


def tensor_bytes(tensor):
    return tensor.detach().contiguous().reshape(-1).view(torch.uint8)


def check_states(left, right, label="model state"):
    """Compare checkpoint trees, including scalar optimizer settings and RNG tuples."""
    if type(left) is not type(right):
        raise ValueError(f"{label} type differs")
    if torch.is_tensor(left):
        if left.dtype != right.dtype or left.shape != right.shape or not torch.equal(tensor_bytes(left), tensor_bytes(right)):
            raise ValueError(f"{label} differs")
    elif isinstance(left, dict):
        if left.keys() != right.keys():
            raise ValueError(f"{label} differs in keys")
        for key in left:
            check_states(left[key], right[key], f"{label}.{key}")
    elif isinstance(left, (list, tuple)):
        if len(left) != len(right):
            raise ValueError(f"{label} length differs")
        for i, (a, b) in enumerate(zip(left, right)):
            check_states(a, b, f"{label}[{i}]")
    else:
        check_numbers(left, right, label)


def check_numbers(left, right, label):
    # JSON's round-trippable float representation also distinguishes the sign of zero.
    if json.dumps(left, sort_keys=True, allow_nan=False) != json.dumps(right, sort_keys=True, allow_nan=False):
        raise ValueError(f"{label} differs")


def check_history(history, epochs):
    if [row["epoch"] for row in history] != list(range(1, epochs + 1)):
        raise ValueError(f"expected epochs 1 through {epochs}")
    for row in history:
        losses = row["loss_components"]
        if "nonfinite" in row or not losses or not np.isfinite(list(losses.values())).all():
            raise ValueError(f"nonfinite or missing loss at epoch {row['epoch']}")
        for key in ("val_metrics", "val_metrics_raw"):
            if key not in row:
                if key == "val_metrics":
                    raise ValueError(f"missing {key} at epoch {row['epoch']}")
                continue
            metrics = row[key]
            if not isinstance(metrics, dict) or not metrics or not np.isfinite(list(metrics.values())).all():
                raise ValueError(f"nonfinite or missing {key} at epoch {row['epoch']}")


def _check_history_fields(left, right, epochs, fields, label):
    for history in (left, right):
        check_history(history, epochs)
    for a, b in zip(left, right):
        for field in fields:
            check_numbers(a[field], b[field], f"{label} epoch {a['epoch']} {field}")


def compare_archived_e4(originals, epochs=2):
    fields = ("loss_components", "val_metrics")
    for arm, (archive, rerun) in originals.items():
        old, new = (read(d / "history.json")[:epochs] for d in (archive, rerun))
        _check_history_fields(old, new, epochs, fields, arm)
    return {"epochs": epochs, "arms": sorted(originals), "history_fields": fields}


def compare_segmented(uninterrupted, segmented, epochs=2):
    dirs = (uninterrupted, segmented)
    fields = ("loss_components", "val_metrics", "val_metrics_raw")
    left, right = (read(d / "history.json") for d in dirs)
    _check_history_fields(left, right, epochs, fields, "segmented")
    a, b = (torch.load(d / "last.pt", map_location="cpu", weights_only=True) for d in dirs)
    if a["epoch"] != epochs or b["epoch"] != epochs:
        raise ValueError(f"expected two epoch-{epochs} final checkpoints")
    states = ("model_state_dict", "optimizer_state_dict", "scheduler_state_dict", "rng_state")
    for field in states:
        check_states(a[field], b[field], f"last.pt.{field}")
    try:
        (a_epoch, a_state), (b_epoch, b_state) = (load_state(d / "selected.pt") for d in dirs)
    except Exception as error:
        raise ValueError(f"selected.pt cannot be loaded: {error}") from error
    if a_epoch != b_epoch:
        raise ValueError("selected.pt epoch differs")
    check_states(a_state, b_state, "selected.pt")
    return {"epochs": epochs, "last_fields": states, "selected_epoch": a_epoch, "history_fields": fields}


def compare_trajectory(original, rerun, epochs, original_last):
    old, new = (read(d / "history.json") for d in (original, rerun))
    for history in (old, new):
        check_history(history, epochs)
    for a, b in zip(old, new):
        check_numbers(a["loss_components"], b["loss_components"], f"epoch {a['epoch']} loss_components")
        check_numbers(a["val_metrics"], b["val_metrics_raw"], f"epoch {a['epoch']} val_metrics_raw")
    old_epoch, old_state = load_state(original_last)
    new_epoch, new_state = load_state(rerun / "last.pt")
    if new_epoch != epochs or old_epoch != epochs:
        raise ValueError(f"expected two epoch-{epochs} final checkpoints")
    check_states(old_state, new_state)
    return {"epochs": epochs, "state_tensors": len(old_state)}


def check_arrays(reference, reproduced):
    fields = compare_arrays(reference, reproduced)
    differences = [k for k, v in fields.items() if not v["equal"]]
    if differences:
        raise ValueError(f"validation array bytes differ: {differences}")
    return fields


def load_selected(directory, config, num_classes):
    epoch, state = load_state(directory / "selected.pt")
    if read(directory / "run_record.json")["selected_epoch"] != epoch:
        raise ValueError("selected checkpoint epoch differs from run record")
    model = students.build_student(num_classes, config["student_backbone"], **single_flip.student_options(config))
    model.load_state_dict(state, strict=True)
    return epoch, model


def reproduce_selected(directory, config, device, workers):
    train.apply_determinism(device)
    data = bn_recal.development_images(config, "val")
    epoch, model = load_selected(directory, config, data.num_classes)
    loader = make_loader(data, config["batch_size"], num_workers=workers)
    arrays, metrics = evaluate.evaluate_model(model.float().to(device), loader, device)
    with np.load(directory / "val_predictions_selected.npz", allow_pickle=False) as saved:
        check_arrays(saved, arrays)
    return arrays, {"epoch": epoch, "metrics": metrics, "checkpoint_sha256": file_sha256(directory / "selected.pt")}


def save_reproduction(directory, config, device, workers):
    arrays, proof = reproduce_selected(directory, config, device, workers)
    path = directory / "val_predictions_reproduced.npz"
    evaluate.write_predictions(path, arrays)
    evaluate.write_json(directory / "reproduction.json", {**proof, "predictions_sha256": file_sha256(path)})
