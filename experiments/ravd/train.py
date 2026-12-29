"""Run one deterministic RAVD student job from an explicit JSON configuration."""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import random
from time import perf_counter

import numpy as np
import torch

from . import bn_recal, single_flip, single_rrc, single_training, students, teacher
from .data.dataset import (RAVDDataset, epoch_order, file_sha256, global_teacher_source, make_loader,
                           order_sha256, student_input_resolution)
from .evaluate import atomic_output, evaluate_model, write_json, write_predictions
from .objectives import FERKD_COUNTS, build_objective, validate_method


_INPUT_FILES = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
                "weight_table_path", "pretrained_state_path")
_FIELDS = set(_INPUT_FILES) | set("""
    run_name dataset student_backbone trainable_stages seed method method_params coef_a coef_b
    epochs batch_size drop_last lr_head lr_encoder weight_decay selection_metric image_root output_dir
""".split())
_HEADS = ("overview_head", "detail_features", "detail_values", "detail_scores")
WALL_CLOCK_LIMIT = "wall_clock_limit_seconds"


def _epoch_training_seconds(entry: dict) -> float:
    """Training plus validation seconds of one history entry (validation is absent after a NaN batch)."""
    return entry["train_seconds"] + (entry["val_seconds"] or 0.0)


def training_wall_seconds(run_record: dict, history: list) -> float:
    """Wall-clock budget measured on a finished run: summed training plus validation seconds of every epoch.

    Pass the run_record.json and history.json contents of the main-method run with the same dataset,
    student and seed; the result is the value for ``wall_clock_limit_seconds`` of the comparison run.
    """
    if not isinstance(run_record, dict) or run_record.get("status") != "completed":
        raise ValueError("the reference run must have status completed")
    if not isinstance(history, list) or not history:
        raise ValueError("the reference history must be a nonempty list")
    if [entry.get("epoch") for entry in history] != list(range(1, len(history) + 1)):
        raise ValueError("the reference history must list consecutive epochs from 1")
    stopped = run_record.get("stopped_epoch")
    if stopped is not None and stopped != len(history):
        raise ValueError("the reference history does not match the run_record stopped_epoch")
    total = 0.0
    for entry in history:
        for key in ("train_seconds", "val_seconds"):
            value = entry.get(key)
            if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                raise ValueError(f"epoch {entry['epoch']} {key} must be a finite nonnegative number")
        total += _epoch_training_seconds(entry)
    if total <= 0:
        raise ValueError("the reference run has no positive training wall-clock time")
    return total


def _json_sha256(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def config_sha256(config: dict) -> str:
    return _json_sha256({k: v for k, v in config.items() if k != "output_dir"})


def validate_config(config: dict | str | Path) -> dict:
    """Read a JSON path or validate an in-memory JSON object with the same schema."""
    if isinstance(config, (str, os.PathLike)):
        config = json.loads(Path(config).read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    optional = {"input_resolution", "view_target_logits_path", "weight_table_nc_path", WALL_CLOCK_LIMIT, "recipe",
                "lr_scheduler", "bn_mode", "crop_bn_mode", "val_bn_recal", "selection_source", "development_only",
                "global_teacher_source", "audit_arm", "local_audit_arm", "swint_class_mean_arm", "cars_calibrated_arm",
                "replay_class_mean_arm", *single_training.TARGET_FILES}
    missing, unknown = _FIELDS - config.keys(), config.keys() - _FIELDS - optional
    if missing or unknown:
        raise ValueError(f"config fields: missing {sorted(missing)}, unknown {sorted(unknown)}")
    if "development_only" in config and type(config["development_only"]) is not bool:
        raise ValueError("development_only must be Boolean")
    if config["dataset"] == "cars" and config.get("development_only") is not True:
        raise ValueError("Stanford Cars training requires development_only=True")
    teacher_source = global_teacher_source(config)
    if teacher_source != "center_crop":
        if "online_rrc" in config["method_params"]:
            raise ValueError("global_teacher_source='full_frame' cannot be combined with online_rrc")
        if config["method_params"].get("global_target", "formal_raw") != "formal_raw":
            raise ValueError("global_teacher_source='full_frame' requires uncalibrated formal_raw global targets")
    resolution = student_input_resolution(config)
    method = config["method"]
    if ("cars_calibrated_arm" in config or str(config["run_name"]).startswith("cars_calibrated_")
            or (config["dataset"] == "cars" and isinstance(config["method_params"], dict)
                and config["method_params"].get("global_target") == "formal_cal")):
        from .cars_calibrated.controls import validate
        validate(config)
    if "swint_class_mean_arm" in config and method != "region_uniform_class_mean":
        raise ValueError("swint_class_mean_arm requires region_uniform_class_mean")
    if "replay_class_mean_arm" in config or str(config["run_name"]).startswith("replay_class_mean_"):
        from .replay_class_mean.controls import validate
        validate(config)
    if method in single_training.METHODS:
        if resolution is None:
            raise ValueError("regional and augmentation methods require a single-view student")
        single_training.validate_settings(config)
    else:
        if resolution is not None and method not in ("L", "A"):
            raise ValueError("single-view method is incompatible with this objective")
        if any(key in config for key in single_training.TARGET_FILES):
            raise ValueError("regional target and scale paths require a regional method")
        validate_method(method, config["method_params"])
        if resolution is None and config["method_params"].get("global_target", "formal_raw") != "formal_raw":
            raise ValueError("calibrated global targets require a single-view student")
    if "view_target_logits_path" in config and config["method"] not in ("B", "weighted"):
        raise ValueError("view_target_logits_path is only valid for B and weighted")
    if (config["method"] == "dravd") != ("weight_table_nc_path" in config):
        raise ValueError("weight_table_nc_path must be supplied exactly for dravd")
    for key in ("view_target_logits_path", "weight_table_nc_path"):
        if key not in config:
            continue
        path = config[key]
        if not isinstance(path, str) or not path.strip() or "\0" in path:
            raise ValueError(f"{key} must be a nonempty path string without NUL")
    weighted = config["method"] in ("weighted", "C_w", "dravd")
    if weighted != (config["weight_table_path"] is not None):
        raise ValueError("weight_table_path must be supplied exactly for weighted, C_w and dravd")
    for key in (*_INPUT_FILES, "image_root", "output_dir", "dataset", "run_name"):
        if key == "weight_table_path" and not weighted:
            continue
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f"{key} must be a nonempty string")
    name = config["run_name"]
    if Path(name).name != name or name in (".", ".."):
        raise ValueError("run_name must be a single directory name")
    backbone, stages = config["student_backbone"], config["trainable_stages"]
    if backbone == "mobilenet_v3_small":
        if stages is not None:
            raise ValueError("MobileNet trainable_stages must be null")
    elif backbone == "resnet18":
        if not isinstance(stages, list) or any(s not in ("layer1", "layer2", "layer3", "layer4")
                                               for s in stages):
            raise ValueError("ResNet trainable_stages must be a list of residual stage names")
    elif resolution is not None:
        students.validate_single_view_stages(backbone, stages)
    else:
        raise ValueError(f"unsupported student_backbone {backbone!r}")
    if config["selection_metric"] not in ("accuracy", "macro_recall"):
        raise ValueError("selection_metric must be accuracy or macro_recall")
    recal = config.get("val_bn_recal", False)
    if type(recal) is not bool or (recal and resolution is None):
        raise ValueError("val_bn_recal must be Boolean and requires a single-view student when enabled")
    source = config.get("selection_source", "raw")
    if source not in ("raw", "recal") or (source == "recal" and not recal):
        raise ValueError("selection_source must be raw, or recal when val_bn_recal is enabled")
    crop_mode = config.get("crop_bn_mode", "frozen")
    if crop_mode not in ("frozen", "batch_stats", "train_update"):
        raise ValueError(f"unsupported crop_bn_mode {crop_mode!r}")
    if crop_mode != "frozen" and not single_training.uses_replay_loss(config):
        raise ValueError(f"crop_bn_mode={crop_mode!r} requires a replay_loss method")
    if crop_mode == "train_update" and config.get("recipe") != single_flip.MODERN:
        raise ValueError("crop_bn_mode='train_update' requires the modern_ft recipe with unfrozen BN")
    if type(config["drop_last"]) is not bool:
        raise ValueError("drop_last must be Boolean")
    if type(config["seed"]) is not int or not 0 <= config["seed"] < 2**64:
        raise ValueError("seed must be an unsigned 64-bit integer")
    for key in ("batch_size", "epochs"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    for key in ("coef_a", "coef_b", "lr_head", "lr_encoder", "weight_decay"):
        if type(config[key]) not in (float, int) or not math.isfinite(config[key]):
            raise ValueError(f"{key} must be a finite number")
    if min(config[k] for k in ("lr_head", "lr_encoder", "weight_decay")) < 0:
        raise ValueError("AdamW learning rates and weight decay must be nonnegative")
    if WALL_CLOCK_LIMIT in config:
        limit = config[WALL_CLOCK_LIMIT]
        if type(limit) not in (float, int) or not math.isfinite(limit) or limit <= 0:
            raise ValueError(f"{WALL_CLOCK_LIMIT} must be a finite positive number of seconds")
    if "audit_arm" in config:
        from .target_audit.controls import validate
        validate(config)
    if "local_audit_arm" in config or config["run_name"].startswith("local_audit_"):
        from .local_audit.controls import validate
        validate(config)
    single_flip.validate_recipe(config, resolution)
    return config


def apply_determinism(device=None) -> None:
    cuda = torch.cuda.is_available() if device is None else torch.device(device).type == "cuda"
    if cuda and os.environ.get("CUBLAS_WORKSPACE_CONFIG") != ":4096:8":
        raise RuntimeError("CUDA requires CUBLAS_WORKSPACE_CONFIG=:4096:8")
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_num_threads(2)


def _state_sha256(model):
    digest = hashlib.sha256()
    for _, tensor in sorted(model.state_dict().items()):
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def _optimizer(model, config):
    heads = ("overview_head",) if config["student_backbone"] in students.SINGLE_VIEW_BLOCKS else _HEADS
    head = [p for name in heads for p in getattr(model, name).parameters() if p.requires_grad]
    encoder = [p for p in model.encoder.parameters() if p.requires_grad]
    return torch.optim.AdamW([{"params": head, "lr": config["lr_head"]},
                              {"params": encoder, "lr": config["lr_encoder"]}],
                             weight_decay=config["weight_decay"])


def _rng_state(device):
    name, keys, position, has_gauss, cached = np.random.get_state()
    return {"torch": torch.get_rng_state(), "python": random.getstate(),
            "numpy": (name, keys.tolist(), position, has_gauss, cached),
            "cuda": torch.cuda.get_rng_state(device) if device.type == "cuda" else None}


def _provenance(config, device):
    root = Path(__file__).resolve().parent
    code = {p.relative_to(root).as_posix(): file_sha256(p) for p in sorted(root.rglob("*.py"))}
    paths = {k: config[k] for k in _INPUT_FILES}
    paths.update({k: config[k] for k in ("view_target_logits_path", "weight_table_nc_path",
                                         *single_training.TARGET_FILES) if k in config})
    online = config["method_params"].get("online_rrc")
    for key in ("teacher_global_cache", "teacher_view_cache"):
        if online is None:
            paths[key + "_sidecar"] = Path(config[key]).with_suffix(".json")
        else:
            del paths[key]
    if online is not None:
        paths["teacher_weights_path"] = online["teacher_weights_path"]
    inputs = {k: file_sha256(path) if path is not None else None for k, path in paths.items()}
    gpu = torch.cuda.get_device_properties(device) if device.type == "cuda" else None
    uuid = getattr(gpu, "uuid", None)
    if gpu is not None and uuid is None:
        # Older PyTorch does not expose the UUID; launchers pin one card by UUID in CUDA_VISIBLE_DEVICES.
        visible = os.environ.get("CUDA_VISIBLE_DEVICES", "")
        uuid = visible if visible.startswith("GPU-") and "," not in visible else None
    return {"config_sha256": config_sha256(config), "code_sha256": _json_sha256(code),
            "code_files_sha256": code, "input_sha256": inputs, "device": str(device),
            "torch_version": str(torch.__version__), "cuda_version": torch.version.cuda,
            "cudnn_version": torch.backends.cudnn.version(), "gpu_name": getattr(gpu, "name", None),
            "gpu_uuid": str(uuid) if uuid is not None else None}


def _train_epoch(model, optimizer, objective, loader, device, epoch):
    model.train()
    sums, counts = defaultdict(float), defaultdict(int)
    samples = steps = 0
    failure = {}
    for batch in loader:
        batch = {k: v.to(device) if isinstance(v, torch.Tensor) else v for k, v in batch.items()}
        optimizer.zero_grad(set_to_none=True)
        loss, components = objective(model, batch, epoch)
        values = {"total": loss.detach().item(), **components}
        invalid = [name for name, value in values.items() if not math.isfinite(value)]
        if invalid:
            failure = {"failed_batch": steps + 1, "nonfinite": invalid}
            break
        loss.backward()
        optimizer.step()
        size = len(batch["y"])
        for key, value in values.items():
            if key in FERKD_COUNTS:
                counts[key] += int(value)
            else:
                sums[key] += size * value
        samples += size
        steps += 1
    entry = {"epoch": epoch, "steps": steps, "samples": samples,
             "loss_components": {key: value / samples for key, value in sums.items()}, **failure}
    if counts:
        entry["ferkd_counts"] = dict(counts)
    return entry


def _save_checkpoint(path, state):
    with atomic_output(path) as stream:
        torch.save(state, stream)


def _recalibrated_validation(model, config, val_data, num_workers, device, *,
                             recal_data=None, recal_order=None):
    python_state, numpy_state = random.getstate(), np.random.get_state()
    try:
        # Include iterator construction and evaluation. Each extra loader also has its own generator.
        devices = list(range(torch.cuda.device_count())) if torch.cuda.is_initialized() else []
        with torch.random.fork_rng(devices=devices):
            replica = deepcopy(model)
            bn_recal.recalibrate_overviews(replica, config, device, num_workers,
                                           dataset=recal_data, order=recal_order)
            loader = make_loader(val_data, config["batch_size"], num_workers=num_workers)
            predictions, metrics = evaluate_model(replica, loader, device)
            return replica, predictions, metrics
    finally:
        random.setstate(python_state)
        np.random.set_state(numpy_state)


def _run(config, directory, student_factory, num_workers, device, teacher_factory, stop_after=None,
         through_epoch=None, epoch_callback=None, eval_num_workers=None):
    started = perf_counter()
    apply_determinism(device)
    record = _provenance(config, device)
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)
    single_method = config["method"] in single_training.METHODS
    online = "online_rrc" in config["method_params"]
    modern = config.get("recipe") == single_flip.MODERN
    if online:
        train_data = single_rrc.OnlineCropData(config)
    elif single_method:
        train_data = single_training.SingleImageTrainingData(config)
    else:
        train_data = RAVDDataset(config, "train")
    train_data = single_flip.training_data(config, train_data)
    val_data = RAVDDataset(config, "val")
    if config["drop_last"] and len(train_data) < config["batch_size"]:
        raise ValueError("drop_last would discard the entire training split")
    # Validation and BN recalibration read fixed images, so their loader width does not change results.
    eval_workers = num_workers if eval_num_workers is None else eval_num_workers
    val_loader = make_loader(val_data, config["batch_size"], num_workers=eval_workers)
    seed = config["seed"]
    random.seed(seed)
    np.random.seed(seed % 2**32)
    torch.manual_seed(seed)
    model = student_factory(num_classes=train_data.num_classes, backbone=config["student_backbone"],
                            pretrained_state=config["pretrained_state_path"],
                            **single_flip.student_options(config)).float()
    record["initial_state_sha256"] = _state_sha256(model)
    model.to(device)
    if config.get("local_audit_arm") == "Rt080":
        from .local_audit.diagnostics import initial_losses
        record["initial_region"] = initial_losses(config, model, train_data, device, num_workers)
    optimizer = _optimizer(model, config)
    scheduler = None
    if modern:
        schedule = config.get("lr_scheduler", single_flip.modern_scheduler(config))
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=schedule["T_max"], eta_min=schedule["eta_min"])
    if single_method:
        objective = single_training.training_objective(config)
    else:
        logits_objective = build_objective(config["method"], config["method_params"], config["coef_a"], config["coef_b"])

        online_teacher = None
        if online:
            online_teacher = single_rrc.OnlineTeacher(config, train_data.num_classes, teacher_factory).to(device)

        def objective(student, batch, epoch):
            if online_teacher is not None:
                batch["t_glob"] = online_teacher(batch["teacher_view"])
            return logits_objective(student(batch["views"]), batch, epoch)

    history = []
    best = -math.inf
    selected_epoch = None
    status = "completed"
    limit = config.get(WALL_CLOCK_LIMIT)
    used_seconds = 0.0
    stopped_by_limit = False
    recal = config.get("val_bn_recal", False)
    select_recal = recal and config.get("selection_source", "raw") == "recal"
    metric_key = "val_metrics_raw" if recal and not select_recal else "val_metrics"
    recal_data = recal_order = None
    if recal:
        recal_data = bn_recal.development_images(config, "train")
        recal_order = epoch_order(len(recal_data), bn_recal.ORDER_SEED, 1)
    last_path = directory / "last.pt"
    previous_seconds, previous_peak = 0., 0
    if through_epoch is not None and last_path.exists():
        record_path = directory / "run_record.json"
        if record_path.is_file():
            previous = json.loads(record_path.read_bytes())
            previous_seconds, previous_peak = previous["total_seconds"], previous["peak_memory_bytes"]
        saved = torch.load(last_path, map_location="cpu", weights_only=True)
        history = saved["history"]
        if saved.get("epoch") != len(history) or not history:
            raise ValueError("checkpoint epoch does not match saved history")
        if through_epoch < len(history):
            raise ValueError(f"through_epoch={through_epoch} precedes saved epoch {len(history)}")
        if "val_generator_state" not in saved:
            raise ValueError("segmented resume requires val_generator_state in last.pt")
        model.load_state_dict(saved["model_state_dict"], strict=True)
        optimizer.load_state_dict(saved["optimizer_state_dict"])
        scheduler.load_state_dict(saved["scheduler_state_dict"])
        winner = max(history, key=lambda h: h[metric_key][config["selection_metric"]])
        selected_epoch, best = winner["epoch"], winner[metric_key][config["selection_metric"]]
        val_loader.generator.set_state(saved["val_generator_state"])
        rng = saved["rng_state"]
        random.setstate(rng["python"])
        np.random.set_state(rng["numpy"])
        torch.set_rng_state(rng["torch"])
        if device.type == "cuda":
            torch.cuda.set_rng_state(rng["cuda"], device)
        del saved
    end_epoch = through_epoch or stop_after or config["epochs"]
    for epoch in range(len(history) + 1, end_epoch + 1):
        epoch_start = perf_counter()
        if config["method"] in single_training.AUGMENTATIONS or "recipe" in config:
            train_data.epoch = epoch
        order = epoch_order(len(train_data), seed, epoch)
        loader = make_loader(train_data, config["batch_size"], order=order, drop_last=config["drop_last"],
                             num_workers=num_workers)
        train_start = perf_counter()
        entry = _train_epoch(model, optimizer, objective, loader, device, epoch)
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        train_seconds = perf_counter() - train_start
        entry.update(order_sha256=order_sha256(order), val_metrics=None,
                     train_seconds=train_seconds, val_seconds=None)
        if recal:
            entry["val_metrics_raw"] = None
        if scheduler is not None:
            entry["lr_head"], entry["lr_encoder"] = scheduler.get_last_lr()
        if "nonfinite" not in entry:
            val_start = perf_counter()
            try:
                predictions, metrics = evaluate_model(model, val_loader, device)
                if recal:
                    entry["val_metrics_raw"] = metrics
                    replica, recal_predictions, metrics = _recalibrated_validation(
                        model, config, val_data, eval_workers, device,
                        recal_data=recal_data, recal_order=recal_order)
                entry["val_metrics"] = metrics
            except FloatingPointError:
                entry["nonfinite"] = ["val_fused_probs_or_nll"]
            entry["val_seconds"] = perf_counter() - val_start
        entry["wall_seconds"] = perf_counter() - epoch_start
        history.append(entry)
        used_seconds += _epoch_training_seconds(entry)
        if "nonfinite" in entry:
            status = "nan"
            write_json(directory / "history.json", history)
            break
        checkpoint = {"model_state_dict": model.state_dict(), "epoch": epoch}
        score = entry[metric_key][config["selection_metric"]]
        if score > best:
            best, selected_epoch = score, epoch
            selected = {"model_state_dict": replica.state_dict(), "epoch": epoch} if select_recal else checkpoint
            _save_checkpoint(directory / "selected.pt", selected)
            write_predictions(directory / "val_predictions_selected.npz", recal_predictions if select_recal else predictions)
            if recal:
                write_predictions(directory / "val_predictions_selected_raw.npz", predictions)
                write_predictions(directory / "val_predictions_selected_recal.npz", recal_predictions)
            del selected
        if recal:
            del replica, recal_predictions
        if scheduler is not None:
            scheduler.step()
            checkpoint["scheduler_state_dict"] = scheduler.state_dict()
        if through_epoch is not None:
            checkpoint["val_generator_state"] = val_loader.generator.get_state()
        _save_checkpoint(last_path, {**checkpoint, "optimizer_state_dict": optimizer.state_dict(),
                                    "rng_state": _rng_state(device), "history": history})
        write_json(directory / "history.json", history)
        if epoch_callback is not None:
            epoch_callback(entry)
        if limit is not None and used_seconds >= limit:
            stopped_by_limit = epoch < config["epochs"]
            break
    peak = torch.cuda.max_memory_allocated(device) if device.type == "cuda" else 0
    if limit is not None:
        record.update({WALL_CLOCK_LIMIT: limit, "wall_clock_used_seconds": used_seconds,
                       "stopped_epoch": len(history), "stopped_by_wall_clock": stopped_by_limit})
    if stop_after is not None:
        record["stopped_epoch"] = len(history)
        if status == "completed":
            status = "smoke_completed"
    if through_epoch is not None and len(history) < config["epochs"] and status == "completed":
        status = "in_progress"
    record.update(status=status, selected_epoch=selected_epoch, peak_memory_bytes=max(peak, previous_peak),
                  total_seconds=perf_counter() - started + previous_seconds)
    write_json(directory / "run_record.json", record)
    return record


def run_training(config, *, num_workers: int = 4, device="cuda:0",
                 student_factory=students.build_student, teacher_factory=teacher.load_dinov2_vitb14,
                 run_root=None, stop_after=None, through_epoch=None, epoch_callback=None,
                 eval_num_workers=None) -> dict:
    """Run a job under its run-name lock. teacher_factory(hub_dir, weights_path) builds the online CLS encoder.

    eval_num_workers sets the DataLoader workers for validation and BN recalibration (default: num_workers).
    """
    config = validate_config(config)
    digest = config_sha256(config)
    root = Path(run_root or config["output_dir"])
    if through_epoch is not None and (stop_after is not None or type(through_epoch) is not int
                                     or not 1 <= through_epoch <= config["epochs"]
                                     or config.get("recipe") != single_flip.MODERN
                                     or config["method"] not in single_flip.MODERN_METHODS
                                     or "online_rrc" in config["method_params"]):
        raise ValueError("through_epoch requires an E4 non-online modern_ft training epoch")
    if stop_after is not None:
        if type(stop_after) is not int or not 1 <= stop_after <= config["epochs"]:
            raise ValueError("stop_after must be an epoch within the configured schedule")
        root = root / f"smoke_{stop_after}"
    directory = root / config["run_name"]
    directory.mkdir(parents=True, exist_ok=True)
    record_path = directory / "run_record.json"
    with (directory / "config.json").open("a+", encoding="utf-8") as claim:
        fcntl.flock(claim, fcntl.LOCK_EX)
        if record_path.exists():
            record = json.loads(record_path.read_text(encoding="utf-8"))
            if record["config_sha256"] != digest:
                raise ValueError("run_name already has a different config_sha256")
            if record["status"] in ("completed", "nan", "smoke_completed"):
                return record
        claim.seek(0)
        previous = claim.read()
        if previous:
            if config_sha256(json.loads(previous)) != digest:
                raise ValueError("run_name already has a different config_sha256")
        else:
            json.dump(config, claim, ensure_ascii=False, indent=2, allow_nan=False)
            claim.write("\n")
            claim.flush()
        return _run(config, directory, student_factory, num_workers, torch.device(device), teacher_factory,
                    stop_after, through_epoch, epoch_callback, eval_num_workers)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--num-workers", type=int, default=4)
    parser.add_argument("--device", default="cuda:0")
    args = parser.parse_args(argv)
    record = run_training(args.config, num_workers=args.num_workers, device=args.device)
    print(json.dumps(record, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
