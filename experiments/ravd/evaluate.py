"""Fused student predictions and checkpoint evaluation under the RAVD test lock."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from fractions import Fraction
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import torch

from . import students
from .data.dataset import RAVDDataset, _ImageRows, file_sha256, make_loader


@contextmanager
def atomic_output(path: Path):
    """Publish a complete artifact by replacing its destination on the same filesystem."""
    temp = NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with temp as stream:
            yield stream
        Path(temp.name).replace(path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def write_json(path, value):
    with atomic_output(path) as stream:
        stream.write((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))


def write_predictions(path, predictions):
    with atomic_output(path) as stream:
        np.savez(stream, **predictions)


@torch.inference_mode()
def evaluate_model(model, loader, device) -> tuple[dict, dict]:
    """Return ordered prediction arrays and photograph-level metrics."""
    model.eval()
    ids, labels, over, pooled, probabilities = [], [], [], [], []
    for batch in loader:
        out = model(batch["views"].to(device))
        s_over = out["s_over"].cpu()
        detail = out["pooled"].cpu()
        probs = students.fused_probs(out).cpu()
        y = batch["y"]
        if not s_over.isfinite().all() or not detail.isfinite().all():
            raise FloatingPointError("non-finite validation logits")
        if not probs.isfinite().all() or (probs.gather(1, y[:, None]) < 0).any():
            raise FloatingPointError("non-finite fused probability or NLL")
        ids.extend(batch["image_ids"])
        labels.append(y.numpy())
        over.append(s_over.numpy())
        pooled.append(detail.numpy())
        probabilities.append(probs.numpy())
    if not labels:
        raise ValueError("evaluation requires at least one photograph")
    predictions = {"image_ids": np.asarray(ids), "labels": np.concatenate(labels),
                   "s_over": np.concatenate(over), "pooled": np.concatenate(pooled),
                   "fused_probs": np.concatenate(probabilities)}
    truth = predictions["labels"]
    fused = predictions["fused_probs"]
    correct = fused.argmax(axis=1) == truth
    support = np.bincount(truth, minlength=predictions["s_over"].shape[1])
    hits = np.bincount(truth[correct], minlength=len(support))
    recalls = [Fraction(int(h), int(n)) for h, n in zip(hits, support) if n]
    true_probs = fused[np.arange(len(truth)), truth].astype(np.float64)
    zero = true_probs == 0
    if zero.any():
        # Keep the stored float32 predictions intact. Only underflowed rows need log-space fusion.
        def true_log_probs(key):
            logits = torch.from_numpy(predictions[key][zero]).double()
            return logits.log_softmax(-1).numpy()[np.arange(len(logits)), truth[zero]]

        logs = np.log(true_probs, out=np.empty_like(true_probs), where=~zero)
        logs[zero] = np.logaddexp(true_log_probs("s_over"), true_log_probs("pooled")) - np.log(2.0)
        if not np.isfinite(logs).all():
            raise FloatingPointError("non-finite fused NLL")
    else:
        logs = np.log(true_probs)
    metrics = {"macro_recall": float(sum(recalls) / len(recalls)),
               "accuracy": float(correct.mean()), "nll": float(-logs.mean())}
    return predictions, metrics


def _read_frozen_checkpoint(config, checkpoint, entries):
    from .train import config_sha256

    path = Path(checkpoint)
    config_digest = config_sha256(config)
    allowed = {entry["checkpoint_sha256"] for entry in entries
               if entry["run_name"] == config["run_name"] and entry["config_sha256"] == config_digest
               and entry["checkpoint_name"] == path.name}
    if not allowed:
        raise ValueError("run_name, config_sha256 and checkpoint_name are not listed together in test_checkpoints")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest not in allowed:
        raise ValueError("checkpoint SHA256 does not match test_checkpoints")
    return BytesIO(raw), digest


def _require_stop_rule_proceeds(frozen_config_path, unlock_path, work, preregistration):
    """Admit a v3 test only through the step-3 analysis gate: the complete preregistered matrix, the
    unlock that embeds its preregistration, and a validation stop rule that proceeds."""
    if work is None or preregistration is None:
        raise ValueError("v3 test evaluation needs --work and --preregistration to apply the validation stop rule")
    from analysis.ravd_step3.matrix import Matrix
    from analysis.ravd_step3.predictions import Inputs

    try:
        Inputs(Matrix(work, preregistration), "test", frozen=frozen_config_path, unlock=unlock_path)
    except PermissionError:
        raise
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        raise ValueError(f"validation stop rule could not be evaluated: {error}") from error


def _v4_test_images(config, checkpoint, frozen, unlock, digest, work, preregistration, test_manifest, test_image_root):
    from zipfile import BadZipFile
    from analysis.ravd_v4.matrix import Matrix
    from analysis.ravd_v4.predictions import open_test
    from .freeze_v4 import CHECKPOINT, require_selected_checkpoint
    from .train import validate_config

    if work is None or preregistration is None:
        raise ValueError("v4 test evaluation requires --work and --preregistration")
    if Path(checkpoint).name != CHECKPOINT:
        raise ValueError(f"v4 test evaluation accepts only {CHECKPOINT}")
    config = validate_config(config)
    dataset = config["dataset"]
    try:
        inputs, _ = open_test(Matrix(work, preregistration), frozen, unlock,
                              {dataset: test_manifest} if test_manifest else {},
                              {dataset: test_image_root} if test_image_root else {})
    except (BadZipFile, IndexError) as exc:
        raise ValueError(f"invalid v4 validation evidence: {exc}") from exc
    if inputs.frozen_digest != digest:
        raise ValueError("v4 frozen config SHA256 changed during test authorization")
    run = inputs.matrix.runs[config["run_name"]]
    require_selected_checkpoint(Path(checkpoint), run)
    source, checkpoint_digest = _read_frozen_checkpoint(config, checkpoint, inputs.entries)
    manifest, rows, _, _ = inputs.catalog(run)
    data = _ImageRows(manifest, inputs.image_root(run), enumerate(rows), input_resolution=config["input_resolution"])
    return config, data, source, {"frozen_config_sha256": digest, "checkpoint_sha256": checkpoint_digest}


def _analysis_test_images(config, checkpoint, frozen_config_path, frozen, digest,
                          preregistration, test_manifest, test_image_root):
    from . import freeze, freeze_analysis
    from .train import validate_config

    path = Path(checkpoint)
    if path.name != freeze_analysis.CHECKPOINT:
        raise ValueError(f"analysis_v1 test evaluation accepts only {freeze_analysis.CHECKPOINT}")
    if path.is_symlink():
        raise ValueError("analysis_v1 test checkpoint must not be a symlink")
    if preregistration is not None:
        reg, reg_digest = freeze_analysis.load_preregistration(preregistration)
        if (reg_digest != frozen["preregistration"]["sha256"]
                or reg != frozen["preregistration"]["record"]):
            raise ValueError("analysis_v1 preregistration does not match the frozen config")
    report = freeze_analysis.verify_frozen(frozen_config_path, expected_sha256=digest)
    if not report["ok"]:
        raise ValueError(f"frozen code SHA256 mismatch: {report['code_mismatch']}")
    config = validate_config(config)
    source, checkpoint_digest = _read_frozen_checkpoint(config, path, frozen["test_checkpoints"])
    reg = frozen["preregistration"]["record"]
    dataset = reg["datasets"].get(config["dataset"])
    if dataset is None:
        raise ValueError(f"dataset {config['dataset']!r} is missing from analysis_v1 preregistration")
    manifest_path = Path(test_manifest) if test_manifest is not None else Path(config["manifest_path"])
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != dataset["manifest_sha256"]:
        raise ValueError("manifest SHA256 does not match the frozen analysis_v1 dataset")
    manifest = json.loads(raw.decode("utf-8"))
    if manifest["schema"] != "ravd_split_manifest_v1" or manifest["dataset"] != config["dataset"]:
        raise ValueError("manifest schema or dataset does not match the job")
    rows = [(i, row) for i, row in enumerate(manifest["records"]) if row["split"] == "test"]
    if freeze.test_ids_sha256(row["image_id"] for _, row in rows) != dataset["test_ids_sha256"]:
        raise ValueError("test_ids_sha256 does not match the frozen analysis_v1 dataset")
    image_root = test_image_root if test_image_root is not None else config["image_root"]
    data = _ImageRows(manifest, image_root, rows, input_resolution=config.get("input_resolution"))
    return config, data, source, {
        "frozen_config_sha256": digest,
        "preregistration_sha256": frozen["preregistration"]["sha256"],
        "checkpoint_sha256": checkpoint_digest,
    }


def _load_test_images(config, checkpoint, frozen_config_path, unlock_path, work=None, preregistration=None,
                      test_manifest=None, test_image_root=None):
    from . import freeze
    from .train import validate_config

    if frozen_config_path is None or unlock_path is None:
        raise PermissionError("test evaluation requires a frozen config and an unlock file")
    try:
        token = Path(unlock_path).read_text(encoding="ascii").strip().lower()
        digest = file_sha256(frozen_config_path)
        if digest != token:
            raise ValueError("test unlock SHA256 does not match the frozen config")
        frozen, loaded_digest = freeze.load_frozen(frozen_config_path)
        if loaded_digest != digest:
            raise ValueError("frozen config SHA256 changed during test authorization")
        if frozen["label"] == "analysis_v1":
            return _analysis_test_images(config, checkpoint, frozen_config_path, frozen, digest,
                                         preregistration, test_manifest, test_image_root)
        if frozen["label"] == "v4":
            return _v4_test_images(config, checkpoint, frozen_config_path, unlock_path, digest, work,
                                   preregistration, test_manifest, test_image_root)
        if frozen["label"] not in ("v2", "v3"):
            raise ValueError("test evaluation requires label v2 or v3")
        if frozen["label"] == "v3":
            if Path(checkpoint).name != freeze._V3_TEST_CHECKPOINT:
                raise ValueError(f"v3 test evaluation accepts only {freeze._V3_TEST_CHECKPOINT}")
            _require_stop_rule_proceeds(frozen_config_path, unlock_path, work, preregistration)
        config = validate_config(config)
        source, checkpoint_digest = _read_frozen_checkpoint(config, checkpoint, frozen["test_checkpoints"])
        dataset = frozen["datasets"].get(config["dataset"])
        if dataset is None:
            raise ValueError(f"dataset {config['dataset']!r} is missing from the frozen config")
        raw = Path(config["manifest_path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != dataset["manifest_sha256"]:
            raise ValueError("manifest SHA256 does not match the frozen dataset")
        report = freeze.verify_frozen(frozen_config_path, expected_sha256=digest)
        if not report["ok"]:
            raise ValueError(f"frozen code SHA256 mismatch: {report['code_mismatch']}")

        manifest = json.loads(raw.decode("utf-8"))
        if manifest["schema"] != "ravd_split_manifest_v1" or manifest["dataset"] != config["dataset"]:
            raise ValueError("manifest schema or dataset does not match the job")
        rows = [(i, row) for i, row in enumerate(manifest["records"]) if row["split"] == "test"]
        if freeze.test_ids_sha256(row["image_id"] for _, row in rows) != dataset["test_ids_sha256"]:
            raise ValueError("test_ids_sha256 does not match the frozen dataset")
        data = _ImageRows(manifest, config["image_root"], rows, input_resolution=config.get("input_resolution"))
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        raise PermissionError(f"test evaluation denied: {error}") from error
    return config, data, source, {"frozen_config_sha256": digest, "checkpoint_sha256": checkpoint_digest}


def evaluate_checkpoint(config, checkpoint, split, frozen_config_path=None, unlock_path=None,
                        device="cuda:0", *, num_workers=4, student_factory=students.build_student,
                        work=None, preregistration=None, test_manifest=None, test_image_root=None) -> dict:
    """Write <split>_{predictions,metrics}_<checkpoint stem> in the run directory and return metrics.

    v3 and v4 require the matrix work directory and preregistration for their validation gates.
    """
    from .train import apply_determinism, validate_config

    if split == "test":
        config, data, source, lock_metrics = _load_test_images(config, checkpoint, frozen_config_path, unlock_path,
                                                               work, preregistration, test_manifest, test_image_root)
    else:
        config = validate_config(config)
        if split != "val":
            raise ValueError("checkpoint evaluation accepts only val or test")
        data = RAVDDataset(config, "val")
        source, lock_metrics = None, {}

    apply_determinism(device)
    checkpoint = Path(checkpoint)
    saved = torch.load(checkpoint if source is None else source, map_location="cpu", weights_only=True)
    del source
    model = student_factory(num_classes=data.num_classes, backbone=config["student_backbone"],
                            pretrained_state=None, trainable_stages=config["trainable_stages"])
    model.load_state_dict(saved["model_state_dict"], strict=True)
    model.to(device=device, dtype=torch.float32)
    loader = make_loader(data, config["batch_size"], num_workers=num_workers)
    predictions, metrics = evaluate_model(model, loader, device)
    metrics.update(lock_metrics)
    directory = Path(config["output_dir"]) / config["run_name"]
    directory.mkdir(parents=True, exist_ok=True)
    write_predictions(directory / f"{split}_predictions_{checkpoint.stem}.npz", predictions)
    write_json(directory / f"{split}_metrics_{checkpoint.stem}.json", metrics)
    return metrics


def main(argv=None):
    """Evaluate one checkpoint. Test requires a frozen v2, v3, v4 or analysis_v1 config and its unlock file."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split", choices=("val", "test"), required=True)
    parser.add_argument("--frozen-config", type=Path)
    parser.add_argument("--unlock", type=Path)
    parser.add_argument("--work", type=Path, help="v3/v4 matrix work directory or run root")
    parser.add_argument("--preregistration", type=Path, help="v3/v4 canonical preregistration JSON")
    parser.add_argument("--test-manifest", type=Path, help="v4 frozen full manifest for this job's dataset")
    parser.add_argument("--test-image-root", type=Path, help="v4 image root when test images are staged separately")
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--num-workers", type=int, default=4)
    args = parser.parse_args(argv)
    if torch.device(args.device).type == "cuda":
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    try:
        metrics = evaluate_checkpoint(args.config, args.checkpoint, args.split, args.frozen_config, args.unlock,
                                      args.device, num_workers=args.num_workers, work=args.work,
                                      preregistration=args.preregistration, test_manifest=args.test_manifest,
                                      test_image_root=args.test_image_root)
    except (PermissionError, ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(metrics, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
