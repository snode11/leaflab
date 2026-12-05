"""Manifest-bound predictions, validation stopping rule and sealed test evaluation."""
from __future__ import annotations

import fcntl
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from experiments.ravd import evaluate, freeze, single_stats, students, train, weight_tables
from experiments.ravd.data.dataset import _ImageRows, file_sha256, make_loader
from .matrix import read_json


class Inputs:
    def __init__(self, matrix, split, *, frozen=None, unlock=None, test_manifests=None, test_image_roots=None):
        if split not in ("val", "test"):
            raise ValueError("split must be val or test")
        self.matrix, self.split = matrix, split
        self.sources = {}
        self._catalogs = {}
        self._class_names = {}
        self.test_manifests = test_manifests or {}
        self._image_roots = test_image_roots or {}
        self._checked_images = set()
        self.frozen_digest = None
        self.entries = []
        if split == "test":
            self._authorize(frozen, unlock)
        matrix.require_complete()
        if split == "test" and stop_rule(Inputs(matrix, "val"))["decision"] == "stop":
            raise PermissionError("validation stop rule triggered; test remains sealed")

    def _authorize(self, frozen, unlock):
        if not frozen or not unlock:
            raise PermissionError("test requires --frozen and --unlock for the v3 preregistration")
        try:
            prereg = freeze.verify_preregistration(self.matrix.path)
            if not prereg["ok"] or prereg["digest"] != self.matrix.digest:
                raise ValueError("preregistration or code changed")
            token = Path(unlock).read_text(encoding="ascii").strip().lower()
            record, digest = freeze.load_frozen(frozen)
            if (record["schema"] != "ravd_single_frozen_config_v1" or record["label"] != "v3"
                    or record["preregistration"]["sha256"] != self.matrix.digest or token != digest):
                raise ValueError("v3 record, preregistration and TEST_UNLOCK must match")
            check = freeze.verify_frozen(frozen, expected_sha256=digest)
            if not check["ok"]:
                raise ValueError(f"frozen code differs: {check['code_mismatch']}")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise PermissionError(f"test authorization denied: {exc}") from exc
        self.frozen_digest = digest
        self.entries = record["test_checkpoints"]
        self.sources["authorization"] = [str(Path(p).resolve()) for p in (self.matrix.path, frozen, unlock)]

    def catalog(self, run):
        cfg = run.config
        dataset = cfg["dataset"]
        path = Path(self.test_manifests.get(dataset, cfg["manifest_path"])
                    if self.split == "test" else cfg["manifest_path"])
        pin = (self.matrix.reg["datasets"][dataset]["manifest_sha256"] if self.split == "test"
               else run.record["input_sha256"]["manifest_path"])
        train_manifest = Path(cfg["manifest_path"])
        train_pin = run.record["input_sha256"]["manifest_path"]
        key = (dataset, path, pin, train_manifest, train_pin)
        if key not in self._catalogs:
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != pin:
                raise ValueError(f"{path}: manifest differs from the {'freeze' if self.split == 'test' else 'run'}")
            manifest = json.loads(raw)
            if manifest["schema"] != "ravd_split_manifest_v1" or manifest["dataset"] != dataset:
                raise ValueError(f"{path}: wrong manifest schema or dataset")
            if self._class_names.setdefault(dataset, manifest["class_names"]) != manifest["class_names"]:
                raise ValueError(f"{path}: class columns differ between runs on {dataset}")
            rows, ids, labels = weight_tables.split_arrays(manifest, self.split)
            train_ids = {r["image_id"] for r in manifest["records"] if r["split"] == "train"}
            if train_ids.intersection(ids):
                raise ValueError(f"{path}: evaluation contains training IDs")
            if self.split == "test":
                if freeze.test_ids_sha256(ids) != self.matrix.reg["datasets"][dataset]["test_ids_sha256"]:
                    raise PermissionError(f"{dataset}: ordered test IDs differ from freeze")
                dev_raw = raw if path == train_manifest else train_manifest.read_bytes()
                if hashlib.sha256(dev_raw).hexdigest() != train_pin:
                    raise ValueError(f"{train_manifest}: training manifest differs from trained run")
                dev = json.loads(dev_raw)
                used = {r["image_id"] for r in dev["records"] if r["split"] in ("train", "val")}
                if (dev["dataset"] != dataset or dev["class_names"] != manifest["class_names"]
                        or used.intersection(ids)):
                    raise ValueError(f"{path}: test class order or held-out IDs conflict with development")
            self._catalogs[key] = (manifest, rows, ids, labels)
            self.sources.setdefault("manifests", {})[str(path.resolve())] = dataset
        return self._catalogs[key]

    def image_root(self, run):
        root = Path(run.config["image_root"])
        if self.split != "test":
            return root.resolve()
        dataset = run.config["dataset"]
        root = Path(self._image_roots.get(dataset, root)).resolve()
        key = (dataset, root)
        if key not in self._checked_images:
            for row in self.catalog(run)[1]:
                path = (root / row["path"]).resolve()
                if root not in path.parents or not path.is_file():
                    raise ValueError(f"{path}: missing test image under {root}")
                if row.get("file_sha256") and file_sha256(path) != row["file_sha256"]:
                    raise ValueError(f"{path}: image differs from the frozen manifest")
            self._checked_images.add(key)
        self.sources.setdefault("test_image_roots", {})[dataset] = str(root)
        return root

    def _allowed_digests(self, run):
        allowed = {e["checkpoint_sha256"] for e in self.entries
                   if e["run_name"] == run.name and e["checkpoint_name"] == "selected.pt"
                   and e["config_sha256"] == train.config_sha256(run.config)}
        if not allowed:
            raise PermissionError(f"{run.name}/selected.pt is not registered for test")
        return allowed

    def model(self, run, num_classes, device):
        path = run.directory / "selected.pt"
        source, digest = path, None
        if self.split == "test":
            self._allowed_digests(run)
            source, digest = evaluate._read_frozen_checkpoint(run.config, path, self.entries)
        saved = torch.load(source, map_location="cpu", weights_only=True)
        if saved["epoch"] != run.record["selected_epoch"]:
            raise ValueError(f"{path}: wrong selected epoch")
        model = students.build_student(num_classes=num_classes, backbone=run.config["student_backbone"],
                                      pretrained_state=None, trainable_stages=run.config["trainable_stages"])
        model.load_state_dict(saved["model_state_dict"], strict=True)
        self.sources.setdefault("checkpoints", {})[run.name] = str(path)
        return model.to(device=device, dtype=torch.float32).eval(), digest

    def prediction(self, run):
        path = run.directory / f"{self.split}_predictions_selected.npz"
        if path.is_symlink():
            raise ValueError(f"prediction file must belong to its split and run: {path}")
        receipt = {}
        if self.split == "test":
            allowed = self._allowed_digests(run)
            receipt_path = run.directory / "test_metrics_selected.json"
            receipt = read_json(receipt_path)
            if (receipt.get("frozen_config_sha256") != self.frozen_digest
                    or receipt.get("checkpoint_sha256") not in allowed
                    or file_sha256(run.directory / "selected.pt") != receipt["checkpoint_sha256"]):
                raise PermissionError(f"{receipt_path}: prediction receipt differs from the test authorization")
            self.sources.setdefault("test_metrics", {})[run.name] = str(receipt_path)
        manifest, _, ids, labels = self.catalog(run)
        with path.open("rb") as stream:
            if "predictions_sha256" in receipt:
                if hashlib.file_digest(stream, "sha256").hexdigest() != receipt["predictions_sha256"]:
                    raise ValueError(f"{path}: predictions differ from their evaluation receipt")
                stream.seek(0)
            pred = single_stats.load_predictions(stream)
        if (not np.array_equal(pred.image_ids, ids) or not np.array_equal(pred.labels, labels)
                or pred.probs.shape != (len(ids), len(manifest["class_names"]))):
            raise ValueError(f"{path}: IDs, labels, or class columns differ from the {self.split} manifest")
        if self.split == "test" and "predictions_sha256" not in receipt:
            # The native evaluator records metrics alongside its checkpoint and freeze identity.
            scores = single_stats.align({"selected": {run.config["seed"]: pred}}, 1).metrics["selected"][run.config["seed"]]
            true_p = pred.probs[np.arange(len(ids)), labels].astype(np.float64)
            if ((true_p <= 0).any() or receipt.get("macro_recall") != float(scores.macro_recall)
                    or receipt.get("accuracy") != scores.top1 or receipt.get("nll") != float(-np.log(true_p).mean())):
                raise ValueError(f"{path}: metrics differ from the native evaluation receipt")
        self.sources.setdefault("predictions", {})[run.name] = str(path)
        return pred

    def series(self, dataset, **selector):
        runs = self.matrix.series(dataset, **selector)
        self.sources.setdefault("series", []).append(
            {"dataset": dataset, **selector, "runs": {s: r.name for s, r in runs.items()}})
        return {seed: self.prediction(run) for seed, run in runs.items()}


def stop_rule(inputs):
    if inputs.split != "val":
        raise ValueError("the stop rule requires validation predictions")
    matrix = inputs.matrix
    rows = {}
    for pair in matrix.reg["primary_family"]:
        dataset = pair["dataset"]
        aligned = single_stats.align({role: inputs.series(dataset, role=role) for role in ("main", "comparator")},
                                     len(matrix.seeds))
        delta = [100 * (aligned.metrics["main"][s].macro_recall - aligned.metrics["comparator"][s].macro_recall)
                 for s in aligned.seeds]
        mean = sum(delta) / len(delta)
        rows[dataset] = {"method": pair["a"], "comparator": pair["b"], "seed_ids": list(aligned.seeds),
                         "per_seed_pp": list(map(float, delta)), "mean_pp": float(mean),
                         "mean_pp_exact": str(mean), "stop": mean <= 0}
    return {"datasets": rows, "decision": "stop" if any(r["stop"] for r in rows.values()) else "proceed"}


def generate_test(inputs, device, workers, run_names=None):
    if inputs.split != "test":
        raise PermissionError("generating test predictions requires test authorization")
    permitted = {e["run_name"] for e in inputs.entries if e["checkpoint_name"] == "selected.pt"}
    names = set(run_names) if run_names else permitted
    if not names or names - permitted:
        raise PermissionError(f"no authorized selected checkpoint for requested runs: {sorted(names - permitted)}")
    for name in sorted(names):
        run = inputs.matrix.runs[name]
        inputs._allowed_digests(run)
        inputs.catalog(run)
    train.apply_determinism(device)
    outputs = {}
    for name in sorted(names):
        run = inputs.matrix.runs[name]
        manifest, rows, _, _ = inputs.catalog(run)
        prediction = run.directory / "test_predictions_selected.npz"
        receipt = run.directory / "test_metrics_selected.json"
        with (run.directory / "config.json").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if prediction.is_file() and receipt.is_file():
                inputs.prediction(run)
            else:
                model, digest = inputs.model(run, len(manifest["class_names"]), device)
                data = _ImageRows(manifest, inputs.image_root(run), enumerate(rows),
                                  input_resolution=run.config["input_resolution"])
                loader = make_loader(data, run.config["batch_size"], num_workers=workers)
                preds, metrics = evaluate.evaluate_model(model, loader, device)
                evaluate.write_predictions(prediction, preds)
                evaluate.write_json(receipt, {**metrics, "checkpoint_sha256": digest,
                    "frozen_config_sha256": inputs.frozen_digest, "predictions_sha256": file_sha256(prediction)})
            outputs[name] = str(prediction)
    return {"predictions": outputs}
