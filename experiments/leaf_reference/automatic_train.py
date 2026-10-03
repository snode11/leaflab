"""Region-free source fitting and single-image prediction; offline, no downloads."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path

from PIL import Image

from .automatic import CONDITIONS, METHOD_ID, automatic_config, classification_loss, prepare_views
from .data import LABELS, SOURCES, safe_image_path
from .models import build_model
from .train import _atomic, _chunks, _device, _initialize_encoder, _json_bytes, _sha, validate_fit_config


def code_hashes():
    root = Path(__file__).parent
    names = ("automatic.py", "automatic_train.py", "automatic_data.py", "data.py", "models.py",
             "regions.py", "transforms.py", "train.py", "evaluate.py")
    return {name: _sha(root / name) for name in names if (root / name).exists()}


def load_automatic_inputs(manifest_path, *, purpose="train", synthetic=False):
    """Authenticate bytes before output/device construction; never read regions."""
    if type(synthetic) is not bool or purpose not in ("train", "predict"):
        raise ValueError("invalid automatic input role")
    if synthetic:
        manifest = json.loads(Path(manifest_path).read_text())
        if manifest.get("synthetic") is not True:
            raise ValueError("synthetic fixture marker required")
    else:
        from .automatic_data import load_whole_image_manifest
        manifest = load_whole_image_manifest(manifest_path, purpose=purpose)
    if (manifest.get("workflow") != "automatic_leaf_whole_image_v1"
            or manifest.get("input_kind") != "whole_image" or manifest.get("schema_version") != 1
            or not isinstance(manifest.get("items"), list) or not manifest["items"]):
        raise ValueError("wrong automatic manifest contract")
    records, seen = [], set()
    for item in manifest["items"]:
        key = item.get("image_id")
        if (type(key) is not str or not key or key in seen or item.get("eligibility") != "leaf"
                or item.get("label_id") not in LABELS or type(item.get("group_id")) is not str
                or not item["group_id"]):
            raise ValueError("invalid automatic record identity")
        seen.add(key)
        path = safe_image_path(item, manifest["image_root"])
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item.get("image_sha256"):
            raise ValueError("image SHA mismatch")
        with Image.open(io.BytesIO(raw)) as image:
            image.load()
        records.append(dict(item=item, path=path))
    if purpose == "train":
        for record in records:
            item = record["item"]
            if item["dataset_id"] not in SOURCES or item["split"] not in ("train", "validation"):
                raise ValueError("automatic fitting requires source train/validation only")
        for key in ("group_id", "image_sha256"):
            sets = [{r["item"][key] for r in records if r["item"]["split"] == split}
                    for split in ("train", "validation")]
            if sets[0] & sets[1]:
                raise ValueError("cross-split group/SHA leakage")
        for split in ("train", "validation"):
            if {r["item"]["label_id"] for r in records if r["item"]["split"] == split} != set(LABELS):
                raise ValueError("three-class source support required")
    return manifest, records


def _view_batch(records, size, seed, epoch, training, device):
    import numpy as np
    import torch
    views = []
    for record in records:
        raw = record["path"].read_bytes()
        if hashlib.sha256(raw).hexdigest() != record["item"]["image_sha256"]:
            raise ValueError("image changed after preflight")
        with Image.open(io.BytesIO(raw)) as image:
            views.append(prepare_views(image, size=size, seed=seed, image_id=record["item"]["image_id"],
                                       epoch=epoch, training=training))
    return torch.from_numpy(np.stack(views)).to(device)


def _score(model, records, config, device):
    import torch
    from .evaluate import evaluate
    model.eval()
    rows = []
    with torch.inference_mode():
        for indices in _chunks(list(range(len(records))), config["batch_size"]):
            batch = [records[i] for i in indices]
            logits = model(_view_batch(batch, config["image_size"], config["seed"], 0, False, device)[:, 0])
            if not torch.isfinite(logits).all():
                raise ValueError("nonfinite validation logits")
            rows.extend(dict(image_id=r["item"]["image_id"], status="valid", predicted_label=LABELS[k])
                        for r, k in zip(batch, logits.argmax(1).cpu().tolist()))
    # Pool only for shared checkpoint selection; reports retain source separation.
    from .evaluate import _measure
    report, _ = _measure([r["item"] for r in records], {r["image_id"]: r for r in rows})
    evaluate([r["item"] for r in records], rows)
    return report["macro_f1"]


def _restore_exports(out, state):
    payload = state["selected_payload"]
    if hashlib.sha256(payload).hexdigest() != state["selected_sha256"]:
        raise ValueError("selected payload corrupt")
    selected = out / "selected.pt"
    current = _sha(selected) if selected.exists() else None
    if current != state["selected_sha256"]:
        if current != state["previous_selected_sha256"]:
            raise ValueError("selected export conflict")
        _atomic(selected, lambda f: f.write(payload))
    history = _json_bytes(dict(state["summary"], history=state["history"]))
    path = out / "history.json"
    if not path.exists() or path.read_bytes() != history:
        _atomic(path, lambda f: f.write(history))


def fit_automatic(manifest_path, output_dir, *, condition, encoder_weights, epochs=10, batch_size=16,
                  image_size=224, learning_rate=.001, threads=1, seed=20260921, device="cpu",
                  resume=False, synthetic=False):
    if condition not in CONDITIONS:
        raise ValueError("unknown automatic condition")
    validate_fit_config(mode="raw_crop", epochs=epochs, batch_size=batch_size,
                        learning_rate=learning_rate, image_size=image_size, seed=seed, threads=threads)
    _, records = load_automatic_inputs(manifest_path, purpose="train", synthetic=synthetic)
    if encoder_weights is None and not synthetic:
        raise ValueError("real automatic training requires local encoder weights")
    config = dict(condition=condition, epochs=epochs, batch_size=batch_size, image_size=image_size,
                  learning_rate=learning_rate, weight_decay=.0001, threads=threads, seed=seed, device=device)
    binding = dict(method_id=METHOD_ID, manifest_sha256=_sha(manifest_path), code_sha256s=code_hashes(),
                   encoder_sha256=_sha(encoder_weights) if encoder_weights else None, config=config,
                   transform_config=automatic_config(), synthetic=synthetic)
    import torch
    out = Path(output_dir)
    if out.is_symlink():
        raise ValueError("output directory must not be symlink")
    state = None
    if (out / "last.pt").exists():
        if not resume:
            raise ValueError("existing fit requires resume")
        state = torch.load(out / "last.pt", map_location="cpu", weights_only=True)
        if state.get("binding") != binding:
            raise ValueError("automatic resume binding changed")
        _restore_exports(out, state)
        if state["epochs_done"] >= epochs:
            return state["summary"]
    elif out.exists() and any(out.iterdir()):
        raise ValueError("nonempty output has no resumable state")
    previous_threads = torch.get_num_threads()
    torch.set_num_threads(threads)
    try:
        torch.manual_seed(seed)
        model = build_model("raw_crop")
        if encoder_weights is not None:
            _initialize_encoder(model, encoder_weights)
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
                views = _view_batch(batch, image_size, seed, epoch, True, target)
                labels = torch.tensor([LABELS.index(r["item"]["label_id"]) for r in batch], device=target)
                inputs = views[:, 0] if condition == "whole_ce" else torch.cat((views[:, 0], views[:, 1]), 0)
                optimizer.zero_grad(set_to_none=True)
                logits = model(inputs)
                global_logits = logits[:len(batch)]
                local_logits = None if condition == "whole_ce" else logits[len(batch):]
                loss = classification_loss(global_logits, labels, logits_local=local_logits, condition=condition)
                if not torch.isfinite(loss):
                    raise ValueError("nonfinite training loss")
                loss.backward()
                optimizer.step()
                total += float(loss.detach()) * len(batch)
            metric = _score(model, validation, config, target)
            history.append(dict(epoch=epoch + 1, loss=total / len(train), validation_macro_f1=metric))
            common = dict(schema_version=1, method_id=METHOD_ID, condition=condition, labels=list(LABELS),
                          image_size=image_size, synthetic=synthetic, binding=binding,
                          transform_config=automatic_config(), torch_version=str(torch.__version__),
                          model_state={k: v.detach().cpu() for k, v in model.state_dict().items()})
            if metric > best:
                best = metric
                buffer = io.BytesIO()
                torch.save(dict(common, selected_epoch=epoch + 1, validation_macro_f1=metric), buffer)
                selected_payload = buffer.getvalue()
            summary = dict(method_id=METHOD_ID, condition=condition, synthetic=synthetic, epochs_done=epoch + 1,
                           best_validation_macro_f1=best, config=config)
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
        torch.set_num_threads(previous_threads)


def _validate_checkpoint(saved, synthetic):
    if (saved.get("schema_version") != 1 or saved.get("method_id") != METHOD_ID
            or saved.get("condition") not in CONDITIONS or saved.get("labels") != list(LABELS)
            or saved.get("transform_config") != automatic_config() or saved.get("synthetic") is not synthetic
            or saved.get("binding", {}).get("code_sha256s") != code_hashes()):
        raise ValueError("automatic checkpoint identity changed")


def _validate_rows(rows, records, saved, synthetic):
    from .evaluate import evaluate
    evaluate([r["item"] for r in records], rows)
    index = {r["item"]["image_id"]: r["item"] for r in records}
    for row in rows:
        if (row.get("method_id") != METHOD_ID or row.get("condition") != saved["condition"]
                or row.get("synthetic") is not synthetic or row.get("schema_version") != 1
                or any(row.get(k) != index[row["image_id"]][k] for k in ("dataset_id", "group_id", "image_sha256"))):
            raise ValueError("prediction identity mismatch")
        p = row.get("probabilities")
        if row["status"] == "valid":
            if (type(p) is not list or len(p) != 3 or any(type(v) not in (int, float)
                    or not math.isfinite(v) or not 0 <= v <= 1 for v in p)
                    or abs(sum(p) - 1) > 1e-5 or LABELS[max(range(3), key=p.__getitem__)] != row["predicted_label"]):
                raise ValueError("invalid retained probability vector")
        elif p is not None:
            raise ValueError("failed prediction must not contain probabilities")


def predict_automatic(checkpoint, manifest_path, output_path, *, device="cpu", synthetic=False):
    _, records = load_automatic_inputs(manifest_path, purpose="predict", synthetic=synthetic)
    import torch
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    _validate_checkpoint(saved, synthetic)
    binding = dict(schema_version=1, method_id=METHOD_ID, condition=saved["condition"],
                   checkpoint_sha256=_sha(checkpoint), manifest_sha256=_sha(manifest_path),
                   code_sha256s=code_hashes(), synthetic=synthetic, device=device)
    output = Path(output_path)
    sidecar = output.with_suffix(output.suffix + ".binding.json")
    if output.is_symlink() or sidecar.is_symlink():
        raise ValueError("prediction paths must not be symlinks")
    completed_hash = None
    if sidecar.exists():
        retained_binding = json.loads(sidecar.read_text())
        completed_hash = retained_binding.pop("output_sha256", None)
        if retained_binding != binding:
            raise ValueError("prediction binding changed")
        if completed_hash is not None and (not output.exists() or _sha(output) != completed_hash):
            raise ValueError("completed prediction bytes changed")
    elif output.exists():
        raise ValueError("prediction output missing binding")
    rows = []
    if output.exists():
        raw = output.read_bytes()
        if raw and not raw.endswith(b"\n"):
            raise ValueError("incomplete prediction tail")
        rows = [json.loads(line) for line in raw.splitlines()]
    _validate_rows(rows, records, saved, synthetic)
    existing = {r["image_id"]: r for r in rows}
    if completed_hash is not None and len(existing) != len(records):
        raise ValueError("completed prediction population incomplete")
    if len(existing) == len(records):
        if completed_hash is None:
            _atomic(sidecar, lambda f: f.write(_json_bytes(dict(binding, output_sha256=_sha(output)))))
        return [existing[r["item"]["image_id"]] for r in records]
    model = build_model("raw_crop")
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
        row = {k: item[k] for k in ("image_id", "dataset_id", "group_id", "image_sha256")}
        row.update(schema_version=1, method_id=METHOD_ID, condition=saved["condition"], synthetic=synthetic,
                   status="error", predicted_label=None, probabilities=None)
        inputs = _view_batch([record], saved["image_size"], 0, 0, False, target)[:, 0]
        with torch.inference_mode():
            logits = model(inputs)
        if logits.shape != (1, 3):
            raise ValueError("invalid model output shape")
        if torch.isfinite(logits).all():
            p = logits.softmax(1)[0].cpu().tolist()
            row.update(status="valid", predicted_label=LABELS[max(range(3), key=p.__getitem__)], probabilities=p)
        else:
            row["error_category"] = "nonfinite_output"
        with output.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        existing[item["image_id"]] = row
    _atomic(sidecar, lambda f: f.write(_json_bytes(dict(binding, output_sha256=_sha(output)))))
    return [existing[r["item"]["image_id"]] for r in records]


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
            p.add_argument("--image-size", type=int, default=224)
            p.add_argument("--learning-rate", type=float, default=.001)
            p.add_argument("--seed", type=int, default=20260921)
            p.add_argument("--threads", type=int, default=1)
            p.add_argument("--resume", action="store_true")
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    manifest, output = args.pop("manifest"), args.pop("output")
    try:
        result = (fit_automatic(manifest, output, **args) if command == "fit" else
                  predict_automatic(args.pop("checkpoint"), manifest, output, **args))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"validation: {exc}\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
