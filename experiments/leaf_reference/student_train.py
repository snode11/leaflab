"""One evidence-gated whole-image student; source-only, offline, no tuning grid.

The student is an ordinary classifier, not a reconstruction-authoritative model.
Reuse the frozen blindfold architecture/transform and epoch-resume machinery.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import random
import re

from .automatic_train import load_automatic_inputs, _restore_exports
from .blindfold import ENCODER_SHA256, build_blindfold_model, method_config, validate_output
from .blindfold_train import _images, _validation, code_hashes as blindfold_code_hashes
from .data import LABELS
from .train import _atomic, _chunks, _device, _json_bytes, _sha

METHOD_ID = "blindfold_student_v1"
CONDITION = "blindfold_student"
ARTIFACTS = ("selected.pt", "history.json", "teacher_scores.json", "predictions.jsonl",
             "predictions.jsonl.binding.json")
FIXED_RECIPE = dict(seed=20260921, epochs=10, batch_size=16, image_size=224,
    learning_rate=.001, weight_decay=.0001, threads=2, precision="fp32",
    temperature=2., ce_weight=.5, kl_weight=.5, architecture="whole_ce",
    teacher_condition="blindfold_combined", class_order=list(LABELS),
    selection="earliest_max_pooled_source_validation_macro_f1")


def student_recipe(*, epochs=10, batch_size=16, device="cpu", synthetic=False):
    if (type(synthetic) is not bool or type(epochs) is not int or not 1 <= epochs <= 10
            or type(batch_size) is not int or not 1 <= batch_size <= 16
            or (not synthetic and (epochs != 10 or batch_size != 16))
            or type(device) is not str or re.fullmatch(r"cpu|cuda:\d+", device) is None):
        raise ValueError("student recipe is frozen; only synthetic epoch/batch reductions permitted")
    return dict(FIXED_RECIPE, epochs=epochs, batch_size=batch_size, device=device)


def code_hashes():
    root = Path(__file__).parent
    return {**blindfold_code_hashes(), "student_train.py": _sha(root / "student_train.py")}


def _authenticated_gate(gate, *, manifest_path, prediction_manifest_path, teacher_checkpoint, synthetic):
    from .student_evaluate import load_student_gate
    return load_student_gate(gate, manifest_path=manifest_path,
        prediction_manifest_path=prediction_manifest_path, teacher_checkpoint=teacher_checkpoint, synthetic=synthetic)


def distillation_loss(logits, labels, teacher_scores):
    import torch
    from torch.nn import functional as F
    if (logits.ndim != 2 or logits.shape[1] != 3 or logits.shape[0] < 1
            or not logits.is_floating_point() or not torch.isfinite(logits).all()
            or labels.shape != (logits.shape[0],) or labels.dtype != torch.long
            or labels.device != logits.device or (labels < 0).any() or (labels >= 3).any()
            or teacher_scores.shape != logits.shape or teacher_scores.device != logits.device
            or not teacher_scores.is_floating_point() or not torch.isfinite(teacher_scores).all()
            or (teacher_scores < 0).any() or (teacher_scores > 1).any()
            or not torch.allclose(teacher_scores.sum(1), torch.ones_like(logits[:, 0]), atol=1e-6, rtol=0)):
        raise ValueError("finite logits, supported labels and normalized teacher scores required")
    return .5 * F.cross_entropy(logits, labels) + 2 * F.kl_div(
        F.log_softmax(logits / 2, dim=1), teacher_scores.detach(), reduction="batchmean")


def training_flip(image_id, epoch, *, seed=20260921):
    """Exact frozen prepare_image RNG; tested against its actual pixel output."""
    payload = json.dumps([seed, image_id, epoch], separators=(",", ":"), ensure_ascii=True).encode()
    return random.Random(int.from_bytes(hashlib.sha256(payload).digest(), "big")).random() < .5


def _identity(manifest, prediction_manifest, gate, teacher, config, synthetic):
    return dict(schema_version=1, method_id=METHOD_ID, condition=CONDITION, synthetic=synthetic,
        gate_sha256=_sha(gate), teacher_sha256=_sha(teacher), source_manifest_sha256=_sha(manifest),
        validation_manifest_sha256=_sha(prediction_manifest), recipe=config, code_sha256s=code_hashes())


def _real_path(path):
    path = Path(path).absolute()
    if path.resolve() != path or path.is_symlink():
        raise ValueError("student output must not contain symlinks")
    return path


def _receipt(out, identity, status):
    value = dict(identity, status=status, artifacts={n: _sha(out / n) for n in ARTIFACTS}
                 if status == "complete" else {})
    _atomic(out / "receipt.json", lambda stream: stream.write(_json_bytes(value)))
    return value


def _completed(out, identity, eligible):
    path = out / "receipt.json"
    if not path.exists():
        return None
    value = json.loads(path.read_bytes())
    status = "complete" if eligible else "skipped"
    expected = set(ARTIFACTS) if eligible else set()
    if (set(value) != set(identity) | {"status", "artifacts"}
            or any(value.get(k) != v for k, v in identity.items()) or value["status"] != status
            or type(value["artifacts"]) is not dict or set(value["artifacts"]) != expected):
        raise ValueError("completed student receipt identity mismatch")
    for name, digest in value["artifacts"].items():
        member = _real_path(out / name)
        if not member.is_file() or _sha(member) != digest:
            raise ValueError("completed student artifact changed; no repair")
    return value


def _inputs(manifest, prediction_manifest, synthetic):
    _, records = load_automatic_inputs(manifest, purpose="train", synthetic=synthetic)
    _, validation = load_automatic_inputs(prediction_manifest, purpose="predict", synthetic=synthetic)
    expected = [r["item"] for r in records if r["item"]["split"] == "validation"]
    if [r["item"] for r in validation] != expected:
        raise ValueError("prediction manifest must exactly match ordered source validation")
    train = [r for r in records if r["item"]["split"] == "train"]
    if not synthetic and (len(train), len(validation)) != (580, 138):
        raise ValueError("student requires complete 580/138 source population")
    return train, validation


def _cache_rows(document, binding, records):
    import torch
    rows = document.get("rows")
    if (set(document) != {"binding", "rows", "rows_sha256"} or document["binding"] != binding
            or type(rows) is not list or len(rows) != 2 * len(records)
            or document["rows_sha256"] != hashlib.sha256(_json_bytes(rows)).hexdigest()):
        raise ValueError("incomplete or changed teacher cache")
    scores = {}
    for row, (record, flip) in zip(rows, [(r, f) for r in records for f in (False, True)]):
        expected = {k: record["item"][k] for k in ("image_id", "dataset_id", "group_id", "image_sha256", "split")}
        if (type(row) is not dict or set(row) != set(expected) | {"flipped", "scores"}
                or any(row[k] != v for k, v in expected.items()) or row["split"] != "train"
                or type(row["flipped"]) is not bool or row["flipped"] != flip
                or type(row["scores"]) is not list or len(row["scores"]) != 3):
            raise ValueError("teacher cache identity/flip mismatch")
        tensor = torch.tensor([row["scores"]], dtype=torch.float32)
        distillation_loss(torch.zeros(1, 3), torch.tensor([0]), tensor)  # Shared score-domain validation.
        scores[(row["image_id"], flip)] = row["scores"]
    return scores


def _teacher_cache(out, binding, records, teacher_path, device, batch_size):
    import torch
    path = out / "teacher_scores.json"
    if path.exists():
        document = json.loads(path.read_bytes())
        return _cache_rows(document, binding, records)
    teacher = build_blindfold_model("blindfold_combined")
    saved = torch.load(teacher_path, map_location="cpu", weights_only=True)
    teacher.load_state_dict(saved["model_state"], strict=True)
    teacher.to(device=device, dtype=torch.float32).eval()
    for parameter in teacher.parameters():
        parameter.requires_grad_(False)
    lookup = {}
    with torch.inference_mode():
        for indices in _chunks(list(range(len(records))), batch_size):
            batch = [records[i] for i in indices]
            normal = _images(batch, seed=20260921, epoch=0, training=False, device=device)
            for flip in (False, True):
                result = teacher(normal.flip(-1) if flip else normal)
                validate_output(result, condition="blindfold_combined", batch_size=len(batch))
                probabilities = (-result["class_errors"] / .05 / 2).softmax(1).cpu().tolist()
                for record, values in zip(batch, probabilities):
                    lookup[(record["item"]["image_id"], flip)] = values
    rows = [dict({k: r["item"][k] for k in ("image_id", "dataset_id", "group_id", "image_sha256", "split")},
                 flipped=f, scores=lookup[(r["item"]["image_id"], f)]) for r in records for f in (False, True)]
    document = dict(binding=binding, rows=rows, rows_sha256=hashlib.sha256(_json_bytes(rows)).hexdigest())
    scores = _cache_rows(document, binding, records)
    _atomic(path, lambda stream: stream.write(_json_bytes(document)))
    return scores


def _fit(out, binding, train, validation, scores, encoder_weights, device):
    import torch
    config = binding["recipe"]
    state = None
    if (out / "last.pt").exists():
        state = torch.load(out / "last.pt", map_location="cpu", weights_only=True)
        if state.get("binding") != binding:
            raise ValueError("student checkpoint/cache/recipe identity changed")
        _restore_exports(out, state)
        if state["epochs_done"] >= config["epochs"]:
            return None
    torch.manual_seed(config["seed"])
    model = build_blindfold_model("whole_ce", encoder_weights=encoder_weights).to(device=device, dtype=torch.float32)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config["learning_rate"], weight_decay=config["weight_decay"])
    shuffle = torch.Generator().manual_seed(config["seed"])
    start, history, best, selected_payload = 0, [], -1., None
    if state:
        model.load_state_dict(state["model_state"], strict=True)
        optimizer.load_state_dict(state["optimizer_state"])
        torch.set_rng_state(state["torch_rng_state"]); shuffle.set_state(state["shuffle_state"])
        if device.type == "cuda": torch.cuda.set_rng_state_all(state["cuda_rng_state"])
        start, history, best, selected_payload = (state["epochs_done"], state["history"],
                                                 state["best_metric"], state["selected_payload"])
    for epoch in range(start, config["epochs"]):
        model.train(); total = 0.
        for indices in _chunks(torch.randperm(len(train), generator=shuffle).tolist(), config["batch_size"]):
            batch = [train[i] for i in indices]
            rgb = _images(batch, seed=config["seed"], epoch=epoch, training=True, device=device)
            target = torch.tensor([LABELS.index(r["item"]["label_id"]) for r in batch], device=device)
            soft = torch.tensor([scores[(r["item"]["image_id"], training_flip(r["item"]["image_id"],
                epoch, seed=config["seed"]))] for r in batch], dtype=torch.float32, device=device)
            optimizer.zero_grad(set_to_none=True)
            result = model(rgb); validate_output(result, condition="whole_ce", batch_size=len(batch))
            loss = distillation_loss(result["logits"], target, soft)
            if not torch.isfinite(loss): raise ValueError("nonfinite distillation loss")
            loss.backward(); optimizer.step(); total += float(loss.detach()) * len(batch)
        metric = _validation(model, validation, dict(config, condition="whole_ce"), device)
        history.append(dict(epoch=epoch + 1, loss=total / len(train), validation_macro_f1=metric))
        weights = {n: p.detach().cpu().clone() for n, p in model.state_dict().items()}
        if metric > best:
            best = metric; buffer = io.BytesIO()
            torch.save(dict(binding=binding, model_state=weights, selected_epoch=epoch + 1,
                            validation_macro_f1=metric), buffer)
            selected_payload = buffer.getvalue()
        summary = dict(method_id=METHOD_ID, condition=CONDITION, synthetic=binding["synthetic"],
                       epochs_done=epoch + 1, best_validation_macro_f1=best, recipe=config)
        state = dict(binding=binding, model_state=weights, optimizer_state=optimizer.state_dict(),
            epochs_done=epoch + 1, history=history, best_metric=best, summary=summary,
            torch_rng_state=torch.get_rng_state(), shuffle_state=shuffle.get_state(),
            cuda_rng_state=torch.cuda.get_rng_state_all() if device.type == "cuda" else [],
            selected_payload=selected_payload, selected_sha256=hashlib.sha256(selected_payload).hexdigest(),
            previous_selected_sha256=_sha(out / "selected.pt") if (out / "selected.pt").exists() else None)
        _atomic(out / "last.pt", lambda stream: torch.save(state, stream))
        _restore_exports(out, state)
    return model


def _row(item, probabilities, synthetic):
    import torch
    identity = dict({k: item[k] for k in ("image_id", "dataset_id", "group_id", "image_sha256", "split")},
                    schema_version=1, method_id=METHOD_ID, condition=CONDITION, synthetic=synthetic)
    if probabilities is None:
        return dict(identity, status="error", predicted_label=None, probabilities=None, reason="invalid_model_output")
    tensor = torch.tensor(probabilities, dtype=torch.float32)
    if (tensor.shape != (3,) or not torch.isfinite(tensor).all() or (tensor < 0).any()
            or (tensor > 1).any() or abs(float(tensor.sum()) - 1) > 1e-6):
        raise ValueError("invalid student probabilities")
    return dict(identity, status="valid", predicted_label=LABELS[int(tensor.argmax())], probabilities=probabilities)


def _predict(out, identity, records, model, device):
    import torch
    path, side = out / "predictions.jsonl", out / "predictions.jsonl.binding.json"
    binding = dict(schema_version=1, method_id=METHOD_ID, condition=CONDITION, synthetic=identity["synthetic"],
        source_manifest_sha256=identity["source_manifest_sha256"], manifest_sha256=identity["validation_manifest_sha256"],
        checkpoint_sha256=_sha(out / "selected.pt"), gate_sha256=identity["gate_sha256"],
        teacher_sha256=identity["teacher_sha256"], recipe=identity["recipe"], code_sha256s=identity["code_sha256s"])
    rows = []
    if path.exists() or side.exists():
        if not path.exists() or not side.exists(): raise ValueError("incomplete student prediction binding")
        previous = json.loads(side.read_bytes()); digest = previous.pop("output_sha256", None)
        raw = path.read_bytes()
        if previous != binding or (digest is not None and digest != hashlib.sha256(raw).hexdigest()):
            raise ValueError("student prediction resume changed")
        rows = [json.loads(line) for line in raw.splitlines()]
        if len(rows) > len(records) or (digest is not None and len(rows) != len(records)):
            raise ValueError("student prediction population mismatch")
        for row, record in zip(rows, records):
            if row != _row(record["item"], row.get("probabilities"), identity["synthetic"]):
                raise ValueError("student prediction row changed")
        if digest is not None: return
    if len(rows) < len(records):
        if model is None: model = build_blindfold_model("whole_ce").to(device=device, dtype=torch.float32)
        saved = torch.load(out / "selected.pt", map_location="cpu", weights_only=True)
        model.load_state_dict(saved["model_state"], strict=True); model.eval()
        if not side.exists():
            _atomic(path, lambda stream: stream.write(b""))
            _atomic(side, lambda stream: stream.write(_json_bytes(binding)))
        with torch.inference_mode():
            for record in records[len(rows):]:
                rgb = _images([record], seed=20260921, epoch=0, training=False, device=device)
                try:
                    result = model(rgb)
                    validate_output(result, condition="whole_ce", batch_size=1)
                    probabilities = result["logits"].softmax(1)[0].cpu().tolist()
                    row = _row(record["item"], probabilities, identity["synthetic"])
                except ValueError:
                    # Retain completed invalid outputs, not raw exceptions. OOM propagates.
                    row = _row(record["item"], None, identity["synthetic"])
                rows.append(row)
                payload = b"".join((json.dumps(r, sort_keys=True, allow_nan=False) + "\n").encode() for r in rows)
                _atomic(path, lambda stream: stream.write(payload))
    _atomic(side, lambda stream: stream.write(_json_bytes(dict(binding, output_sha256=_sha(path)))))


def run_student(*, manifest, prediction_manifest, gate, teacher, encoder_weights, output,
                device="cpu", resume=False, synthetic=False, epochs=10, batch_size=16):
    config = student_recipe(epochs=epochs, batch_size=batch_size, device=device, synthetic=synthetic)
    decision = _authenticated_gate(gate, manifest_path=manifest, prediction_manifest_path=prediction_manifest,
                                   teacher_checkpoint=teacher, synthetic=synthetic)
    if type(decision.get("eligible")) is not bool:
        raise ValueError("authenticated gate must declare eligibility")
    initializer = None
    if decision["eligible"]:
        initializer = _sha(encoder_weights) if encoder_weights is not None else None
        if initializer != ENCODER_SHA256 and not (synthetic and initializer is None):
            raise ValueError("student requires fresh pinned local ImageNet initialization")
    identity = _identity(manifest, prediction_manifest, gate, teacher, config, synthetic)
    out = _real_path(output)
    if out.exists() and any(p.is_symlink() for p in out.iterdir()):
        raise ValueError("student outputs cannot be symlinks")
    completed = _completed(out, identity, decision["eligible"])
    if completed is not None:
        if decision["eligible"] and json.loads((out / "teacher_scores.json").read_bytes())["binding"]["encoder_sha256"] != initializer:
            raise ValueError("completed student initializer differs")
        return completed
    if out.exists() and any(out.iterdir()) and not resume:
        raise ValueError("partial student output requires explicit resume")
    if not decision["eligible"]:
        if out.exists() and any(out.iterdir()): raise ValueError("negative gate conflicts with partial student")
        out.mkdir(parents=True, exist_ok=True)
        return _receipt(out, identity, "skipped")
    train, validation = _inputs(manifest, prediction_manifest, synthetic)
    binding = dict(identity, encoder_sha256=initializer, transform_config=method_config())
    import torch
    target = _device(device); previous_threads = torch.get_num_threads()
    torch.set_num_threads(config["threads"])
    try:
        out.mkdir(parents=True, exist_ok=True)
        scores = _teacher_cache(out, binding, train, teacher, target, config["batch_size"])
        fit_binding = dict(binding, cache_sha256=_sha(out / "teacher_scores.json"))
        model = _fit(out, fit_binding, train, validation, scores, encoder_weights, target)
        _predict(out, identity, validation, model, target)
        return _receipt(out, identity, "complete")
    finally:
        torch.set_num_threads(previous_threads)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("run")
    for name in ("manifest", "prediction-manifest", "gate", "teacher", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--encoder-weights", type=Path)
    p.add_argument("--device", default="cpu")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--synthetic", action="store_true")
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=16)
    args = vars(parser.parse_args(argv)); args.pop("command")
    print(json.dumps(run_student(**args), sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
