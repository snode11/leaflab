"""Source-only Qwen4B fitting/prediction. Recipe is proposed, not spend approval.

One answer-only CE LoRA; epoch-boundary rolling resume plus selected adapter.
No base weights are serialized. Predictions contain no evaluation truth.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path

from .qwen_runtime import (CONDITIONS, LABELS, METHOD_ID, MODEL_ID, MODEL_REVISION,
    PARSER_VERSION, PROMPT_SHA256, QwenRuntime, parse_label, validate_snapshot)


def code_hashes():
    root = Path(__file__).parent
    names = ("qwen_runtime.py", "qwen_train.py", "automatic_train.py", "automatic_data.py",
             "train.py", "data.py", "evaluate.py")
    return {n: hashlib.sha256((root / n).read_bytes()).hexdigest() for n in names}


def recipe(epochs=3, seed=20260921):
    if type(epochs) is not int or not 1 <= epochs <= 3 or type(seed) is not int or seed < 0:
        raise ValueError("one recipe requires 1..3 epochs and nonnegative integer seed")
    return dict(epochs=epochs, seed=seed, microbatch=1, accumulation=8, learning_rate=.0001,
        weight_decay=.01, clip_norm=1., lora_rank=8, lora_alpha=16, lora_dropout=0.,
        precision="bf16", quantization=None, attention="sdpa", image_size=384,
        max_length=2048, max_new_tokens=32, do_sample=False, num_beams=1,
        objective="answer_and_eos_ce", selection="earliest_max_pooled_source_validation_macro_f1")


def _preflight(manifest_path, snapshot, synthetic):
    from .automatic_train import load_automatic_inputs
    from .train import _sha
    snapshot_sha = validate_snapshot(snapshot)
    _, records = load_automatic_inputs(manifest_path, purpose="train", synthetic=synthetic)
    if not synthetic and [sum(r["item"]["split"] == s for r in records)
                          for s in ("train", "validation")] != [580, 138]:
        raise ValueError("source screen requires exactly 580 train and 138 validation")
    identity = dict(schema_version=1, method_id=METHOD_ID, synthetic=synthetic,
        manifest_sha256=_sha(manifest_path), model_id=MODEL_ID, model_revision=MODEL_REVISION,
        snapshot_sha256=snapshot_sha, code_sha256s=code_hashes(), prompt_sha256=PROMPT_SHA256,
        parser_version=PARSER_VERSION, labels=list(LABELS))
    return records, identity


def _image(record):
    from PIL import Image
    raw = record["path"].read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["item"]["image_sha256"]:
        raise ValueError("image changed after preflight")
    with Image.open(io.BytesIO(raw)) as source:
        # Preserve EXIF orientation for the runtime's common preprocessing.
        from PIL import ImageOps
        return ImageOps.exif_transpose(source).convert("RGB")


def _row(record, raw, condition, synthetic):
    if type(raw) is not str:
        raise ValueError("runtime output is not text")
    label = parse_label(raw)
    return dict(schema_version=1, method_id=METHOD_ID, condition=condition, synthetic=synthetic,
        **{k: record["item"][k] for k in ("image_id", "dataset_id", "group_id", "image_sha256", "split")},
        raw_text=raw, parser_version=PARSER_VERSION, predicted_label=label,
        status="valid" if label is not None else "invalid")


def _validation(runtime, records, synthetic):
    from .evaluate import _measure, evaluate
    rows = [_row(r, runtime.generate(_image(r)), "qwen_lora", synthetic) for r in records]
    items = [r["item"] for r in records]
    evaluate(items, rows)
    report, _ = _measure(items, {r["image_id"]: r for r in rows})
    return report["macro_f1"]


def _safe_output(out):
    if out.resolve() != out.absolute() or out.is_symlink():
        raise ValueError("output must not contain symlinks")
    if out.exists() and any(p.is_symlink() for p in out.iterdir()):
        raise ValueError("output members must not be symlinks")


def fit_qwen(manifest_path, output_dir, *, snapshot, epochs=3, seed=20260921,
             resume=False, synthetic=False, runtime_factory=None):
    config = recipe(epochs, seed)
    records, binding = _preflight(manifest_path, snapshot, synthetic)
    binding = dict(binding, condition="qwen_lora", recipe=config)
    from .automatic_train import _restore_exports
    from .train import _atomic, _sha
    import torch
    out = Path(output_dir).absolute(); _safe_output(out)
    state = None
    if (out / "last.pt").exists():
        if not resume:
            raise ValueError("existing training requires explicit resume")
        state = torch.load(out / "last.pt", map_location="cpu", weights_only=True)
        if state.get("binding") != binding:
            raise ValueError("training resume identity mismatch")
        _restore_exports(out, state)
        if state["epochs_done"] >= epochs:
            return state["summary"]
    elif out.exists() and any(out.iterdir()):
        raise ValueError("nonempty output has no resumable state")
    factory = runtime_factory or QwenRuntime.from_local
    runtime = factory(Path(snapshot), trainable=True, seed=seed)
    parameters = dict(runtime.model.named_parameters())
    runtime.adapter_state()  # Assert only the declared parameters can train.
    optimizer = torch.optim.AdamW([parameters[n] for n in runtime.trainable_names],
        lr=config["learning_rate"], weight_decay=config["weight_decay"])
    shuffle = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    start, history, best, selected_payload = 0, [], -1., None
    if state:
        runtime.load_adapter_state(state["weights"])
        optimizer.load_state_dict(state["optimizer_state"])
        torch.set_rng_state(state["torch_rng_state"])
        shuffle.set_state(state["shuffle_state"])
        if runtime.device.startswith("cuda"):
            torch.cuda.set_rng_state_all(state["cuda_rng_state"])
        start, history, best = state["epochs_done"], state["history"], state["best_metric"]
        selected_payload = state["selected_payload"]
    train = [r for r in records if r["item"]["split"] == "train"]
    validation = [r for r in records if r["item"]["split"] == "validation"]
    out.mkdir(parents=True, exist_ok=True)
    for epoch in range(start, epochs):
        runtime.model.train()
        order = torch.randperm(len(train), generator=shuffle).tolist()
        total = 0.
        for offset in range(0, len(order), config["accumulation"]):
            group = order[offset:offset + config["accumulation"]]
            optimizer.zero_grad(set_to_none=True)
            for index in group:
                record = train[index]
                loss = runtime.loss(_image(record), record["item"]["label_id"])
                if loss.ndim != 0 or not torch.isfinite(loss):
                    raise ValueError("nonfinite/non-scalar answer loss")
                (loss / len(group)).backward()  # Normalize final partial group, too.
                total += float(loss.detach())
            torch.nn.utils.clip_grad_norm_([parameters[n] for n in runtime.trainable_names],
                                           config["clip_norm"], error_if_nonfinite=True)
            optimizer.step()
        metric = _validation(runtime, validation, synthetic)
        history.append(dict(epoch=epoch + 1, loss=total / len(train), validation_macro_f1=metric))
        weights = runtime.adapter_state()
        if metric > best:
            best = metric
            buffer = io.BytesIO()
            torch.save(dict(binding=binding, weights=weights, selected_epoch=epoch + 1,
                            validation_macro_f1=metric), buffer)
            selected_payload = buffer.getvalue()
        summary = dict(method_id=METHOD_ID, condition="qwen_lora", synthetic=synthetic,
                       epochs_done=epoch + 1, best_validation_macro_f1=best, recipe=config)
        state = dict(binding=binding, weights=weights, optimizer_state=optimizer.state_dict(),
            epochs_done=epoch + 1, history=history, best_metric=best, summary=summary,
            torch_rng_state=torch.get_rng_state(), shuffle_state=shuffle.get_state(),
            cuda_rng_state=torch.cuda.get_rng_state_all() if runtime.device.startswith("cuda") else [],
            selected_payload=selected_payload, selected_sha256=hashlib.sha256(selected_payload).hexdigest(),
            previous_selected_sha256=_sha(out / "selected.pt") if (out / "selected.pt").exists() else None)
        _atomic(out / "last.pt", lambda stream: torch.save(state, stream))
        _restore_exports(out, state)
    return summary


def predict_qwen(manifest_path, output, *, snapshot, condition, checkpoint=None,
                 synthetic=False, runtime_factory=None):
    if condition not in CONDITIONS or (condition == "qwen_lora") != (checkpoint is not None):
        raise ValueError("LoRA requires selected checkpoint; pretrained forbids it")
    records, identity = _preflight(manifest_path, snapshot, synthetic)
    records = [r for r in records if r["item"]["split"] == "validation"]
    from .train import _atomic, _json_bytes, _sha
    saved = None
    if checkpoint is not None:
        import torch
        checkpoint = Path(checkpoint)
        if checkpoint.resolve() != checkpoint.absolute():
            raise ValueError("adapter must be a real local file")
        saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
        previous = saved.get("binding", {})
        if (any(previous.get(k) != v for k, v in identity.items())
                or previous.get("condition") != "qwen_lora"
                or previous.get("recipe") != recipe(previous.get("recipe", {}).get("epochs"),
                                                     previous.get("recipe", {}).get("seed"))):
            raise ValueError("selected adapter binding mismatch")
    binding = dict(identity, condition=condition,
                   adapter_sha256=_sha(checkpoint) if checkpoint is not None else None)
    output = Path(output).absolute()
    side = output.with_suffix(output.suffix + ".binding.json")
    _safe_output(output.parent)
    if output.is_symlink() or side.is_symlink():
        raise ValueError("prediction output must be real")
    rows = []
    if output.exists() or side.exists():
        if not side.is_file() or not output.is_file():
            raise ValueError("incomplete prediction identity")
        existing = json.loads(side.read_text())
        if {k: v for k, v in existing.items() if k != "output_sha256"} != binding:
            raise ValueError("prediction resume identity mismatch")
        raw = output.read_bytes()
        if "output_sha256" in existing and existing["output_sha256"] != hashlib.sha256(raw).hexdigest():
            raise ValueError("completed prediction bytes changed")
        rows = [json.loads(line) for line in raw.splitlines()]
        if len(rows) > len(records):
            raise ValueError("prediction count exceeds population")
        for row, record in zip(rows, records):
            if row != _row(record, row.get("raw_text"), condition, synthetic):
                raise ValueError("prediction prefix identity/parser mismatch")
        if "output_sha256" in existing:
            if len(rows) != len(records):
                raise ValueError("completed prediction population mismatch")
            return dict(count=len(rows), **existing)
        if len(rows) == len(records):
            # Crash after the last durable row but before the completion sidecar.
            completed = dict(binding, output_sha256=hashlib.sha256(raw).hexdigest())
            _atomic(side, lambda stream: stream.write(_json_bytes(completed)))
            return dict(count=len(rows), **completed)
    factory = runtime_factory or QwenRuntime.from_local
    runtime = factory(Path(snapshot), trainable=condition == "qwen_lora",
                      seed=saved["binding"]["recipe"]["seed"] if saved else 20260921)
    if saved:
        runtime.load_adapter_state(saved["weights"])
    output.parent.mkdir(parents=True, exist_ok=True)
    if not side.exists():
        _atomic(output, lambda stream: stream.write(b""))
        _atomic(side, lambda stream: stream.write(_json_bytes(binding)))
    for record in records[len(rows):]:
        rows.append(_row(record, runtime.generate(_image(record)), condition, synthetic))
        payload = b"".join((json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode() for r in rows)
        _atomic(output, lambda stream: stream.write(payload))
    completed = dict(binding, output_sha256=_sha(output))
    _atomic(side, lambda stream: stream.write(_json_bytes(completed)))
    return dict(count=len(rows), **completed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("fit", "predict"):
        p = commands.add_parser(name)
        p.add_argument("--manifest", type=Path, required=True)
        p.add_argument("--snapshot", type=Path, required=True)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--synthetic", action="store_true")
        if name == "fit":
            p.add_argument("--epochs", type=int, default=3)
            p.add_argument("--seed", type=int, default=20260921)
            p.add_argument("--resume", action="store_true")
        else:
            p.add_argument("--condition", choices=CONDITIONS, required=True)
            p.add_argument("--checkpoint", type=Path)
    args = vars(parser.parse_args(argv)); command = args.pop("command")
    manifest, output = args.pop("manifest"), args.pop("output")
    result = (fit_qwen if command == "fit" else predict_qwen)(manifest, output, **args)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
