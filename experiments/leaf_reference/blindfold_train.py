"""Offline source-only blindfold fitting and auditable error-based prediction."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image

from .automatic_train import code_hashes as automatic_code_hashes, load_automatic_inputs, _restore_exports
from .blindfold import (METHOD_ID, CONDITIONS, RECONSTRUCTION_CONDITIONS, ENCODER_SHA256,
                        build_blindfold_model, prepare_image, method_config, classification_loss, validate_output)
from .data import LABELS
from .train import _atomic, _chunks, _device, _json_bytes, _sha, validate_fit_config


def code_hashes():
    root = Path(__file__).parent
    return {**automatic_code_hashes(), **{name: _sha(root / name) for name in ("blindfold.py", "blindfold_train.py")}}


def _images(records, *, seed, epoch, training, device):
    import torch
    images = []
    for record in records:
        raw = record["path"].read_bytes()
        if hashlib.sha256(raw).hexdigest() != record["item"]["image_sha256"]:
            raise ValueError("image changed after authenticated preflight")
        with Image.open(io.BytesIO(raw)) as image:
            images.append(prepare_image(image, seed=seed, image_id=record["item"]["image_id"],
                                        epoch=epoch, training=training))
    return torch.from_numpy(np.stack(images)).to(device)


def _decision_indices(output, condition):
    # Scaling/softmax and higher-precision re-reduction can change near ties.
    # Reconstruction ranks the original computed error vector, never scores.
    if condition in RECONSTRUCTION_CONDITIONS:
        return output["class_errors"].argmin(1)
    return output["logits"].softmax(1).argmax(1)


def _validation(model, records, config, device):
    import torch
    from .evaluate import _measure, evaluate
    model.eval()
    rows = []
    with torch.inference_mode():
        for indices in _chunks(list(range(len(records))), config["batch_size"]):
            batch = [records[i] for i in indices]
            output = model(_images(batch, seed=config["seed"], epoch=0, training=False, device=device))
            validate_output(output, condition=config["condition"], batch_size=len(batch))
            rows.extend(dict(image_id=r["item"]["image_id"], status="valid", predicted_label=LABELS[k])
                        for r, k in zip(batch, _decision_indices(output, config["condition"]).cpu().tolist()))
    items = [r["item"] for r in records]
    evaluate(items, rows)
    pooled, _ = _measure(items, {row["image_id"]: row for row in rows})
    return pooled["macro_f1"]


def fit_blindfold(manifest_path, output_dir, *, condition, encoder_weights, epochs=10,
                  batch_size=16, learning_rate=.001, threads=2, seed=20260921,
                  device="cpu", resume=False, synthetic=False):
    if condition not in CONDITIONS:
        raise ValueError("unknown blindfold condition")
    validate_fit_config(mode="raw_crop", epochs=epochs, batch_size=batch_size,
                        learning_rate=learning_rate, image_size=224, seed=seed, threads=threads)
    _, records = load_automatic_inputs(manifest_path, purpose="train", synthetic=synthetic)
    initializer = _sha(encoder_weights) if encoder_weights is not None else None
    if initializer != ENCODER_SHA256 and not (synthetic and initializer is None):
        raise ValueError("frozen local ImageNet initializer required; no download/random fallback")
    config = dict(condition=condition, epochs=epochs, batch_size=batch_size, learning_rate=learning_rate,
                  image_size=224, threads=threads, seed=seed, device=device, weight_decay=.0001)
    binding = dict(method_id=METHOD_ID, manifest_sha256=_sha(manifest_path), code_sha256s=code_hashes(),
                   encoder_sha256=initializer, config=config, transform_config=method_config(), synthetic=synthetic)
    import torch
    out = Path(output_dir)
    if out.is_symlink() or any((out / name).is_symlink() for name in ("last.pt", "selected.pt", "history.json")):
        raise ValueError("fit paths must not be symlinks")
    state = None
    if (out / "last.pt").exists():
        if not resume:
            raise ValueError("existing fit requires explicit resume")
        state = torch.load(out / "last.pt", map_location="cpu", weights_only=True)
        if state.get("binding") != binding:
            raise ValueError("blindfold resume identity changed")
        _restore_exports(out, state)
        if state["epochs_done"] >= epochs:
            return state["summary"]
    elif out.exists() and any(out.iterdir()):
        raise ValueError("nonempty output has no resumable state")
    old_threads = torch.get_num_threads()
    torch.set_num_threads(threads)
    try:
        torch.manual_seed(seed)
        model = build_blindfold_model(condition, encoder_weights=encoder_weights)
        target = _device(device)
        model.to(target)
        optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=.0001)
        shuffle = torch.Generator().manual_seed(seed)
        start, history, best, selected_payload = 0, [], -1., None
        if state:
            model.load_state_dict(state["model_state"], strict=True)
            optimizer.load_state_dict(state["optimizer_state"])
            torch.set_rng_state(state["torch_rng_state"])
            shuffle.set_state(state["shuffle_state"])
            if target.type == "cuda":
                torch.cuda.set_rng_state_all(state["cuda_rng_state"])
            start, history, best = state["epochs_done"], state["history"], state["best_metric"]
            selected_payload = state["selected_payload"]
        train = [r for r in records if r["item"]["split"] == "train"]
        validation = [r for r in records if r["item"]["split"] == "validation"]
        out.mkdir(parents=True, exist_ok=True)
        for epoch in range(start, epochs):
            model.train()
            total = 0.
            for indices in _chunks(torch.randperm(len(train), generator=shuffle).tolist(), batch_size):
                batch = [train[i] for i in indices]
                inputs = _images(batch, seed=seed, epoch=epoch, training=True, device=target)
                labels = torch.tensor([LABELS.index(r["item"]["label_id"]) for r in batch], device=target)
                optimizer.zero_grad(set_to_none=True)
                loss = classification_loss(model(inputs), labels, condition=condition)
                if not torch.isfinite(loss):
                    raise ValueError("nonfinite training loss")
                loss.backward()
                optimizer.step()
                total += float(loss.detach()) * len(batch)
            metric = _validation(model, validation, config, target)
            history.append(dict(epoch=epoch + 1, loss=total / len(train), validation_macro_f1=metric))
            common = dict(schema_version=1, method_id=METHOD_ID, condition=condition, labels=list(LABELS),
                          synthetic=synthetic, binding=binding, transform_config=method_config(),
                          torch_version=str(torch.__version__),
                          model_state={k: v.detach().cpu() for k, v in model.state_dict().items()})
            if metric > best:
                best = metric
                buffer = io.BytesIO()
                torch.save(dict(common, selected_epoch=epoch + 1, validation_macro_f1=metric), buffer)
                selected_payload = buffer.getvalue()
            summary = dict(schema_version=1, method_id=METHOD_ID, condition=condition, synthetic=synthetic,
                           epochs_done=epoch + 1, best_validation_macro_f1=best, config=config)
            state = dict(common, optimizer_state=optimizer.state_dict(), epochs_done=epoch + 1,
                         best_metric=best, history=history, summary=summary, torch_rng_state=torch.get_rng_state(),
                         shuffle_state=shuffle.get_state(),
                         cuda_rng_state=torch.cuda.get_rng_state_all() if target.type == "cuda" else [],
                         selected_payload=selected_payload,
                         selected_sha256=hashlib.sha256(selected_payload).hexdigest(),
                         previous_selected_sha256=_sha(out / "selected.pt") if (out / "selected.pt").exists() else None)
            _atomic(out / "last.pt", lambda f: torch.save(state, f))
            _restore_exports(out, state)
        return summary
    finally:
        torch.set_num_threads(old_threads)


def _checkpoint(saved, synthetic):
    binding = saved.get("binding", {})
    if (saved.get("schema_version") != 1 or saved.get("method_id") != METHOD_ID
            or saved.get("condition") not in CONDITIONS or saved.get("labels") != list(LABELS)
            or saved.get("synthetic") is not synthetic or saved.get("transform_config") != method_config()
            or binding.get("method_id") != METHOD_ID or binding.get("code_sha256s") != code_hashes()
            or binding.get("transform_config") != method_config() or binding.get("synthetic") is not synthetic
            or binding.get("config", {}).get("condition") != saved["condition"]):
        raise ValueError("blindfold checkpoint identity mismatch")
    if binding.get("encoder_sha256") != ENCODER_SHA256 and not (synthetic and binding.get("encoder_sha256") is None):
        raise ValueError("checkpoint initializer mismatch")


def _validate_rows(rows, records, condition, synthetic):
    import torch
    from .evaluate import evaluate
    evaluate([r["item"] for r in records], rows)
    index = {r["item"]["image_id"]: r["item"] for r in records}
    error_fields = ("class_errors", "tile_errors", "context_class_errors", "context_tile_errors")
    for row in rows:
        if (row.get("method_id") != METHOD_ID or row.get("condition") != condition
                or row.get("synthetic") is not synthetic or type(row.get("schema_version")) is not int
                or row["schema_version"] != 1 or any(row.get(k) != index[row["image_id"]][k]
                    for k in ("dataset_id", "group_id", "image_sha256", "split"))):
            raise ValueError("retained prediction identity mismatch")
        if row["status"] != "valid":
            if row.get("probabilities") is not None or any(row.get(k) is not None for k in error_fields):
                raise ValueError("error rows must retain null outputs")
            if row["status"] != "error" or row.get("reason") != "invalid_model_output":
                raise ValueError("retained error requires the bounded producer reason")
            continue
        p = row.get("probabilities")
        if (type(p) is not list or len(p) != 3 or any(type(v) not in (int, float)
                or not math.isfinite(v) or not 0 <= v <= 1 for v in p) or abs(sum(p) - 1) > 1e-5
                or (condition not in RECONSTRUCTION_CONDITIONS
                    and LABELS[max(range(3), key=p.__getitem__)] != row["predicted_label"])):
            raise ValueError("invalid retained normalized scores")
        if condition in RECONSTRUCTION_CONDITIONS:
            for prefix in ("", "context_"):
                try:
                    ce = torch.tensor(row[prefix + "class_errors"], dtype=torch.float64)[None]
                    te = torch.tensor(row[prefix + "tile_errors"], dtype=torch.float64)[None]
                except (TypeError, ValueError, KeyError) as exc:
                    raise ValueError("invalid retained reconstruction arrays") from exc
                output = dict(logits=-ce / .05, class_errors=ce, tile_errors=te)
                validate_output(output, condition=condition, batch_size=1)
                if not prefix:
                    expected = output["logits"].softmax(1)[0]
                    if (not torch.allclose(torch.tensor(p, dtype=torch.float64), expected, atol=1e-6, rtol=1e-5)
                            or row["predicted_label"] != LABELS[int(ce.argmin(1))]):
                        raise ValueError("error scores do not determine retained prediction")
        elif any(row.get(k) is not None for k in error_fields):
            raise ValueError("CE controls cannot retain reconstruction arrays")


def _result(output_path, count, condition, synthetic):
    return dict(schema_version=1, method_id=METHOD_ID, condition=condition, synthetic=synthetic,
                count=count, output_sha256=_sha(output_path))


def predict_blindfold(checkpoint, manifest_path, output_path, *, device="cpu", synthetic=False):
    _, records = load_automatic_inputs(manifest_path, purpose="predict", synthetic=synthetic)
    import torch
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    _checkpoint(saved, synthetic)
    condition = saved["condition"]
    binding = dict(schema_version=1, method_id=METHOD_ID, condition=condition, checkpoint_sha256=_sha(checkpoint),
                   manifest_sha256=_sha(manifest_path), code_sha256s=code_hashes(), synthetic=synthetic, device=device)
    output = Path(output_path)
    sidecar = output.with_suffix(output.suffix + ".binding.json")
    if output.is_symlink() or sidecar.is_symlink():
        raise ValueError("prediction paths cannot be symlinks")
    completed_hash = None
    if sidecar.exists():
        old = json.loads(sidecar.read_text())
        completed_hash = old.pop("output_sha256", None)
        if old != binding:
            raise ValueError("prediction binding changed")
        if completed_hash is not None and (not output.exists() or completed_hash != _sha(output)):
            raise ValueError("completed prediction bytes changed")
    elif output.exists():
        raise ValueError("prediction output missing binding")
    rows = []
    if output.exists():
        raw = output.read_bytes()
        if raw and not raw.endswith(b"\n"):
            raise ValueError("incomplete prediction tail; explicit recovery required")
        rows = [json.loads(line) for line in raw.splitlines()]
    _validate_rows(rows, records, condition, synthetic)
    existing = {r["image_id"]: r for r in rows}
    if completed_hash is not None and len(existing) != len(records):
        raise ValueError("completed prediction population incomplete")
    if len(existing) == len(records):
        if completed_hash is None:
            _atomic(sidecar, lambda f: f.write(_json_bytes(dict(binding, output_sha256=_sha(output)))))
        return _result(output, len(existing), condition, synthetic)
    model = build_blindfold_model(condition)
    model.load_state_dict(saved["model_state"], strict=True)
    target = _device(device)
    model.to(target).eval()
    output.parent.mkdir(parents=True, exist_ok=True)
    if not sidecar.exists():
        _atomic(sidecar, lambda f: f.write(_json_bytes(binding)))
    for record in records:
        item = record["item"]
        if item["image_id"] in existing:
            continue
        row = {k: item[k] for k in ("image_id", "dataset_id", "group_id", "image_sha256", "split")}
        row.update(schema_version=1, method_id=METHOD_ID, condition=condition, synthetic=synthetic,
                   status="error", predicted_label=None, probabilities=None, class_errors=None, tile_errors=None,
                   context_class_errors=None, context_tile_errors=None)
        inputs = _images([record], seed=0, epoch=0, training=False, device=target)
        try:
            with torch.inference_mode():
                result = model(inputs)
                validate_output(result, condition=condition, batch_size=1)
                context = model(inputs, context_shift=True) if condition in RECONSTRUCTION_CONDITIONS else None
                if context is not None:
                    validate_output(context, condition=condition, batch_size=1)
            probs = result["logits"].softmax(1)[0].cpu().tolist()
            chosen = int(_decision_indices(result, condition)[0])
            row.update(status="valid", predicted_label=LABELS[chosen], probabilities=probs)
            if context is not None:
                for field in ("class_errors", "tile_errors"):
                    row[field] = result[field][0].cpu().tolist()
                    row["context_" + field] = context[field][0].cpu().tolist()
        except ValueError:
            # Retain invalid/nonfinite completed model output; never persist raw
            # exception text. Runtime failures such as CUDA OOM still propagate.
            row["reason"] = "invalid_model_output"
        _validate_rows([row], records, condition, synthetic)
        with output.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        existing[item["image_id"]] = row
    _atomic(sidecar, lambda f: f.write(_json_bytes(dict(binding, output_sha256=_sha(output)))))
    return _result(output, len(existing), condition, synthetic)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("fit", "predict"):
        p = commands.add_parser(name)
        p.add_argument("--manifest", type=Path, required=True)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--device", default="cpu")
        p.add_argument("--synthetic", action="store_true")
        if name == "predict":
            p.add_argument("--checkpoint", type=Path, required=True)
        else:
            p.add_argument("--condition", choices=CONDITIONS, required=True)
            p.add_argument("--encoder-weights", type=Path)
            p.add_argument("--epochs", type=int, default=10)
            p.add_argument("--batch-size", type=int, default=16)
            p.add_argument("--learning-rate", type=float, default=.001)
            p.add_argument("--threads", type=int, default=2)
            p.add_argument("--seed", type=int, default=20260921)
            p.add_argument("--resume", action="store_true")
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    manifest, output = args.pop("manifest"), args.pop("output")
    try:
        result = (fit_blindfold(manifest, output, **args) if command == "fit" else
                  predict_blindfold(args.pop("checkpoint"), manifest, output, **args))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"validation: {exc}\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
