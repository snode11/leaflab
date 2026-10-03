"""Bounded headless screen and prediction. No downloads or remote lifecycle actions.

Real fits require an explicitly admitted source manifest and actual annotations.
Synthetic fixtures require an explicit flag and produce synthetic checkpoints.
One selected checkpoint plus rolling resumable state; no per-epoch model archive.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image

from .data import LABELS, SOURCES, load_manifest, safe_image_path, validate_annotation
from .models import build_model
from .regions import oriented_rgb
from .transforms import MODES, prepare_inputs, transform_config


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_bytes(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()


def _atomic(path, writer):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("output must not be a symlink")
    fd, name = tempfile.mkstemp(prefix=".leaf-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            writer(stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _load_inputs(manifest_path, annotations_path, synthetic=False):
    if type(synthetic) is not bool:
        raise ValueError("synthetic must be explicit boolean")
    if synthetic:
        manifest = json.loads(Path(manifest_path).read_text())
        if manifest.get("synthetic") is not True or manifest.get("schema_version") != 1:
            raise ValueError("synthetic mode requires a synthetic fixture manifest")
    else:
        manifest = load_manifest(manifest_path)
    items = manifest.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("nonempty manifest required")
    marks = json.loads(Path(annotations_path).read_text())
    if not synthetic:
        admission = manifest.get("admission", {})
        hashes = ("parent_manifest_sha256", "decisions_sha256", "annotations_sha256")
        if (not isinstance(admission, dict)
                or admission.get("status") != "human_adjudicated_leaf_derivative"
                or admission.get("role") not in ("source", "validation", "external", "all")
                or admission.get("full_candidate_decisions") is not True
                or type(admission.get("training_authorized")) is not bool
                or not isinstance(admission.get("reviewer_id"), str)
                or not admission["reviewer_id"].strip()
                or any(type(admission.get(k)) is not str or len(admission[k]) != 64
                       or any(c not in "0123456789abcdef" for c in admission[k]) for k in hashes)
                or marks.get("parent_manifest_sha256") != admission.get("parent_manifest_sha256")
                or marks.get("parent_annotations_sha256") != admission.get("annotations_sha256")):
            raise ValueError("A admission provenance and rebound annotation identities required")
    if (marks.get("schema_version") != 1 or marks.get("manifest_sha256") != _sha(manifest_path)
            or not isinstance(marks.get("annotator_id"), str) or not marks["annotator_id"].strip()
            or not isinstance(marks.get("annotations"), list)):
        raise ValueError("annotation manifest binding/schema mismatch")
    index = {}
    for entry in marks["annotations"]:
        if (not isinstance(entry, dict) or not isinstance(entry.get("image_id"), str)
                or entry["image_id"] in index or entry.get("annotator_id") != marks["annotator_id"]):
            raise ValueError("duplicate or mismatched annotation identity")
        index[entry["image_id"]] = entry
    seen, records = set(), []
    for item in items:
        image_id = item.get("image_id")
        if (not isinstance(image_id, str) or not image_id or image_id in seen
                or item.get("label_id") not in LABELS or item.get("eligibility") != "leaf"
                or not isinstance(item.get("group_id"), str) or not item["group_id"]):
            raise ValueError("unique, explicitly admitted leaf records required")
        seen.add(image_id)
        path = safe_image_path(item, manifest["image_root"])
        if _sha(path) != item.get("image_sha256"):
            raise ValueError("image content hash mismatch")
        annotation = index.get(image_id)
        with Image.open(path) as image:
            size = oriented_rgb(image).size
        if annotation is not None:
            annotation = validate_annotation(annotation, item, size)
        usable = (annotation is not None and annotation["organ_target"] == "leaf"
                  and annotation["reference_status"] == "usable")
        records.append(dict(item=item, annotation=annotation, path=path, usable=usable))
    if set(index) - seen:
        raise ValueError("annotation IDs outside manifest")
    return manifest, records


def load_training_inputs(manifest_path, annotations_path, *, synthetic=False):
    """Data-only preflight for Main's launcher; no torch/model/device construction.

    Requires both source train and validation roles, disjoint observed groups and
    three-class usable support in each. Unavailable rows remain in availability.
    """
    manifest, records = _load_inputs(manifest_path, annotations_path, synthetic)
    for record in records:
        item = record["item"]
        if item["dataset_id"] not in SOURCES or item["split"] not in ("train", "validation"):
            raise ValueError("training screen admits only source train/validation records")
    groups = {split: {r["item"]["group_id"] for r in records if r["item"]["split"] == split}
              for split in ("train", "validation")}
    if groups["train"] & groups["validation"]:
        raise ValueError("observed groups overlap train and validation")
    if not synthetic:
        hashes = {split: {r["item"]["image_sha256"] for r in records if r["item"]["split"] == split}
                  for split in groups}
        if hashes["train"] & hashes["validation"]:
            raise ValueError("exact image SHA overlaps train and validation")
    selected = {split: [r for r in records if r["item"]["split"] == split and r["usable"]]
                for split in groups}
    for split, values in selected.items():
        if {r["item"]["label_id"] for r in values} != set(LABELS):
            raise ValueError(f"usable three-class support required for {split}")
    availability = Counter(f"{r['item']['split']}:{r['item']['dataset_id']}:{r['item']['label_id']}:"
                           f"{'usable' if r['usable'] else 'unavailable'}" for r in records)
    return dict(manifest=manifest, records=records, train=selected["train"],
                validation=selected["validation"], availability=dict(availability))


def load_prediction_inputs(manifest_path, annotations_path, *, synthetic=False):
    """Public data-only prediction preflight; returns (manifest, records)."""
    return _load_inputs(manifest_path, annotations_path, synthetic)


def _code_hashes():
    root = Path(__file__).parent
    return {name: _sha(root / name) for name in ("data.py", "regions.py", "transforms.py", "models.py", "train.py")}


def _inputs(records, mode, size, device):
    import numpy as np
    import torch
    arrays = []
    for record in records:
        mark = record["annotation"]
        with Image.open(record["path"]) as image:
            arrays.append(prepare_inputs(image, mark["concern_box"], mark["reference_box"], mode, size))
    return torch.from_numpy(np.stack(arrays)).to(device)


def _batch(records, mode, size, device):
    import torch
    return (_inputs(records, mode, size, device),
            torch.tensor([LABELS.index(r["item"]["label_id"]) for r in records], device=device))


def _chunks(indices, batch_size):
    chunks = [indices[i:i + batch_size] for i in range(0, len(indices), batch_size)]
    # Retain all examples; avoid singleton BatchNorm batches at tiny test size.
    if len(chunks) > 1 and len(chunks[-1]) == 1:
        chunks[-2].extend(chunks.pop())
    return chunks


def _validation(model, records, mode, size, device, batch_size):
    import torch
    truth, guesses = [], []
    model.eval()
    with torch.inference_mode():
        for indices in _chunks(list(range(len(records))), batch_size):
            inputs, target = _batch([records[i] for i in indices], mode, size, device)
            logits = model(inputs)
            if not torch.isfinite(logits).all():
                raise ValueError("nonfinite validation output")
            truth.extend(target.cpu().tolist())
            guesses.extend(logits.argmax(1).cpu().tolist())
    scores = []
    for label in range(3):
        tp = sum(a == label and b == label for a, b in zip(truth, guesses))
        fp = sum(a != label and b == label for a, b in zip(truth, guesses))
        fn = sum(a == label and b != label for a, b in zip(truth, guesses))
        scores.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0)
    return sum(scores) / 3


def _device(value):
    import torch
    if value != "cpu" and value != "cuda" and not value.startswith("cuda:"):
        raise ValueError("device must be cpu or an explicit CUDA device")
    if value.startswith("cuda") and not torch.cuda.is_available():
        raise ValueError("requested CUDA is unavailable; no automatic fallback")
    return torch.device(value)


def _initialize_encoder(model, path):
    import torch
    value = torch.load(path, map_location="cpu", weights_only=True)
    state = value.get("state_dict", value)
    # Accept the canonical torchvision MobileNetV3-Small state mapping; ignore
    # only its ImageNet classifier. Dataset/adapted checkpoints are not implied.
    if not isinstance(state, dict) or not any(k.startswith("features.") for k in state):
        raise ValueError("local encoder weights require torchvision features.* state")
    model.encoder.load_state_dict({k.removeprefix("features."): v for k, v in state.items()
                                   if k.startswith("features.")}, strict=True)


def validate_fit_config(*, mode, epochs, batch_size, learning_rate, image_size, seed, threads=1):
    """Shared bounded configuration validation; no ML imports or file writes."""
    if (mode not in MODES or type(epochs) is not int or not 1 <= epochs <= 50
            or type(batch_size) is not int or not 2 <= batch_size <= 64
            or type(image_size) is not int or not 32 <= image_size <= 512
            or type(seed) is not int or seed < 0 or type(threads) is not int or not 1 <= threads <= 16
            or type(learning_rate) not in (int, float) or not math.isfinite(learning_rate)
            or not 0 < learning_rate <= .1):
        raise ValueError("bounded training configuration is invalid")


def fit(manifest_path, annotations_path, output_dir, mode, *, epochs=1, batch_size=8,
        learning_rate=.001, image_size=224, seed=20260921, device="cpu", resume=False,
        synthetic=False, encoder_weights=None, from_scratch=False, threads=1):
    validate_fit_config(mode=mode, epochs=epochs, batch_size=batch_size,
                        learning_rate=learning_rate, image_size=image_size, seed=seed, threads=threads)
    data = load_training_inputs(manifest_path, annotations_path, synthetic=synthetic)
    if encoder_weights is None and not synthetic and not from_scratch:
        raise ValueError("local encoder weights required, or explicitly choose --from-scratch")
    init_hash = _sha(encoder_weights) if encoder_weights is not None else None
    config = dict(mode=mode, epochs=epochs, batch_size=batch_size, learning_rate=learning_rate,
                  image_size=image_size, seed=seed, device=device, threads=threads,
                  initialization="local_encoder" if init_hash else "random", encoder_sha256=init_hash)
    binding = dict(manifest_sha256=_sha(manifest_path), annotations_sha256=_sha(annotations_path),
                   code_sha256s=_code_hashes(), config=config, transform_config=transform_config(), synthetic=synthetic)
    import torch
    out = Path(output_dir)
    if out.is_symlink():
        raise ValueError("output directory cannot be a symlink")
    last_path, selected_path = out / "last.pt", out / "selected.pt"
    state = None
    if last_path.exists():
        if not resume:
            raise ValueError("existing training state requires --resume")
        state = torch.load(last_path, map_location="cpu", weights_only=True)
        if state["binding"] != binding:
            raise ValueError("resume input identity changed")
        # last.pt is the transaction authority; selected.pt/history are exports.
        # Only the exact preceding export (or initially absent export) can be
        # repaired after interruption. Unknown modified artifacts are refused.
        current = _sha(selected_path) if selected_path.exists() else None
        payload = state["selected_payload"]
        if hashlib.sha256(payload).hexdigest() != state["selected_sha256"]:
            raise ValueError("selected snapshot identity changed")
        if current != state["selected_sha256"]:
            if current != state["previous_selected_sha256"]:
                raise ValueError("selected-checkpoint identity changed")
            _atomic(selected_path, lambda stream: stream.write(payload))
        history_payload = _json_bytes(dict(state["summary"], history=state["history"]))
        if not (out / "history.json").exists() or (out / "history.json").read_bytes() != history_payload:
            _atomic(out / "history.json", lambda stream: stream.write(history_payload))
        if state["epochs_done"] >= epochs:
            return state["summary"]
    elif out.exists() and any(out.iterdir()):
        raise ValueError("output exists without a resumable checkpoint")
    old_threads = torch.get_num_threads()
    torch.set_num_threads(threads)
    try:
        torch.manual_seed(seed)
        model = build_model(mode)
        if encoder_weights is not None:
            _initialize_encoder(model, encoder_weights)
        target_device = _device(device)
        model.to(target_device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)
        generator = torch.Generator().manual_seed(seed)
        history, best, start = [], -1.0, 0
        selected_payload = state["selected_payload"] if state else None
        if state is not None:
            model.load_state_dict(state["model_state"], strict=True)
            optimizer.load_state_dict(state["optimizer_state"])
            torch.set_rng_state(state["torch_rng_state"])
            generator.set_state(state["shuffle_state"])
            if target_device.type == "cuda":
                torch.cuda.set_rng_state_all(state["cuda_rng_state"])
            history, best, start = state["history"], state["best_metric"], state["epochs_done"]
        out.mkdir(parents=True, exist_ok=True)
        for epoch in range(start, epochs):
            model.train()
            order = torch.randperm(len(data["train"]), generator=generator).tolist()
            total_loss = 0.0
            for indices in _chunks(order, batch_size):
                inputs, labels = _batch([data["train"][i] for i in indices], mode, image_size, target_device)
                optimizer.zero_grad(set_to_none=True)
                loss = torch.nn.functional.cross_entropy(model(inputs), labels)
                if not torch.isfinite(loss):
                    raise ValueError("nonfinite training loss")
                loss.backward()
                optimizer.step()
                total_loss += float(loss.detach()) * len(indices)
            metric = _validation(model, data["validation"], mode, image_size, target_device, batch_size)
            history.append(dict(epoch=epoch + 1, loss=total_loss / len(data["train"]), validation_macro_f1=metric))
            model_state = {k: v.detach().cpu() for k, v in model.state_dict().items()}
            common = dict(schema_version=1, labels=list(LABELS), mode=mode, image_size=image_size,
                          transform_config=transform_config(), binding=binding, synthetic=synthetic,
                          model_state=model_state, torch_version=str(torch.__version__))
            if metric > best:  # earliest epoch wins ties
                best = metric
                selected = dict(common, selected_epoch=epoch + 1, validation_macro_f1=metric)
                buffer = io.BytesIO()
                torch.save(selected, buffer)
                selected_payload = buffer.getvalue()
            summary = dict(schema_version=1, synthetic=synthetic, epochs_done=epoch + 1,
                           best_validation_macro_f1=best, availability=data["availability"], config=config)
            state = dict(common, optimizer_state=optimizer.state_dict(), epochs_done=epoch + 1,
                         best_metric=best, history=history, summary=summary,
                         torch_rng_state=torch.get_rng_state(), shuffle_state=generator.get_state(),
                         cuda_rng_state=torch.cuda.get_rng_state_all() if target_device.type == "cuda" else [],
                         selected_sha256=hashlib.sha256(selected_payload).hexdigest(),
                         selected_payload=selected_payload,
                         previous_selected_sha256=_sha(selected_path) if selected_path.exists() else None)
            _atomic(last_path, lambda stream: torch.save(state, stream))
            if not selected_path.exists() or _sha(selected_path) != state["selected_sha256"]:
                _atomic(selected_path, lambda stream: stream.write(selected_payload))
            _atomic(out / "history.json", lambda stream: stream.write(_json_bytes(dict(summary, history=history))))
        return summary
    finally:
        torch.set_num_threads(old_threads)


def predict(checkpoint, manifest_path, annotations_path, output_path, *, device="cpu", synthetic=False):
    manifest, records = load_prediction_inputs(manifest_path, annotations_path, synthetic=synthetic)
    binding = dict(schema_version=1, checkpoint_sha256=_sha(checkpoint),
                   manifest_sha256=_sha(manifest_path), annotations_sha256=_sha(annotations_path),
                   code_sha256s=_code_hashes(), synthetic=synthetic, device=device)
    output = Path(output_path)
    sidecar = output.with_suffix(output.suffix + ".binding.json")
    existing = {}
    if output.is_symlink() or sidecar.is_symlink():
        raise ValueError("prediction paths cannot be symlinks")
    if sidecar.exists():
        if json.loads(sidecar.read_text()) != binding:
            raise ValueError("prediction resume binding changed")
    elif output.exists():
        raise ValueError("prediction output has no binding")
    if output.exists():
        raw = output.read_bytes()
        if raw and not raw.endswith(b"\n"):
            raise ValueError("incomplete prediction tail; preserve for explicit recovery")
        for line in raw.splitlines():
            row = json.loads(line)
            if row["image_id"] in existing:
                raise ValueError("duplicate prediction ID")
            existing[row["image_id"]] = row
    ids = [r["item"]["image_id"] for r in records]
    if set(existing) - set(ids):
        raise ValueError("unexpected prediction IDs")
    import torch
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if (saved.get("schema_version") != 1 or saved.get("labels") != list(LABELS)
            or saved.get("transform_config") != transform_config() or saved.get("synthetic") is not synthetic):
        raise ValueError("checkpoint label/transform/synthetic contract mismatch")
    if existing:
        from .evaluate import evaluate
        evaluate([r["item"] for r in records], list(existing.values()))
        by_id = {r["item"]["image_id"]: r["item"] for r in records}
        for row in existing.values():
            if (row.get("mode") != saved["mode"] or row.get("synthetic") is not synthetic
                    or type(row.get("schema_version")) is not int or row["schema_version"] != 1
                    or any(row.get(key) != by_id[row["image_id"]][key]
                           for key in ("dataset_id", "group_id", "image_sha256"))):
                raise ValueError("retained prediction identity changed")
    if len(existing) == len(ids):
        return [existing[key] for key in ids]
    model = build_model(saved["mode"])
    model.load_state_dict(saved["model_state"], strict=True)
    target_device = _device(device)
    model.to(target_device).eval()
    output.parent.mkdir(parents=True, exist_ok=True)
    if not sidecar.exists():
        _atomic(sidecar, lambda stream: stream.write(_json_bytes(binding)))
    for record in records:
        item = record["item"]
        if item["image_id"] in existing:
            continue
        row = {key: item[key] for key in ("image_id", "dataset_id", "group_id", "image_sha256")}
        row.update(schema_version=1, mode=saved["mode"], predicted_label=None, status="unavailable", synthetic=synthetic)
        if record["usable"]:
            inputs = _inputs([record], saved["mode"], saved["image_size"], target_device)
            with torch.inference_mode():
                logits = model(inputs)
            if not torch.isfinite(logits).all():
                row["status"] = "error"
                row["error_category"] = "nonfinite_output"
            else:
                row.update(status="valid", predicted_label=LABELS[int(logits.argmax(1))])
        with output.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        existing[item["image_id"]] = row
    return [existing[key] for key in ids]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0].startswith("--") and argv[0] not in ("--help", "-h"):
        argv.insert(0, "fit")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("fit", "predict"):
        p = sub.add_parser(name)
        p.add_argument("--manifest", type=Path, required=True)
        p.add_argument("--annotations", type=Path, required=True)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--device", default="cpu")
        p.add_argument("--synthetic", action="store_true")
        if name == "predict":
            p.add_argument("--checkpoint", type=Path, required=True)
        else:
            p.add_argument("--mode", choices=MODES, required=True)
            p.add_argument("--epochs", type=int, default=1)
            p.add_argument("--batch-size", type=int, default=8)
            p.add_argument("--learning-rate", type=float, default=.001)
            p.add_argument("--size", "--image-size", dest="image_size", type=int, default=224)
            p.add_argument("--seed", type=int, default=20260921)
            p.add_argument("--threads", type=int, default=1)
            p.add_argument("--resume", action="store_true")
            p.add_argument("--encoder-weights", type=Path)
            p.add_argument("--from-scratch", action="store_true")
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    manifest, annotations, output = (args.pop(k) for k in ("manifest", "annotations", "output"))
    try:
        if command == "fit":
            result = fit(manifest, annotations, output, **args)
        else:
            rows = predict(args.pop("checkpoint"), manifest, annotations, output, **args)
            result = dict(count=len(rows), statuses=dict(Counter(r["status"] for r in rows)))
        print(json.dumps(result, sort_keys=True, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"validation: {exc}\n")


if __name__ == "__main__":
    main()
