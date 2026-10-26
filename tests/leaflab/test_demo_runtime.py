"""Generated-only demo contracts; never load retained images, weights or Torch."""
import base64
import builtins
import copy
from contextlib import contextmanager
import hashlib
import importlib
import json
import math
from pathlib import Path
import struct
from types import SimpleNamespace
import zlib

import pytest


REQUEST = "a" * 32
INPUT_SHA = "b" * 64


def runtime():
    return importlib.import_module("leaflab.demo.runtime")


def png(width=224, height=224):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress((b"\0" + b"\0" * (width * 3)) * height)) + chunk(b"IEND", b""))


def generated_root(tmp_path, monkeypatch):
    m = runtime()
    tasks = {}
    for task in ("tomato", "flowers"):
        files = {}
        roles = ("checkpoint", "initializer", "model_source", "binding", "recipe") if task == "flowers" else (
            "checkpoint", "receipt", "selection", "source_manifest", "backend_source", "incumbent_source")
        for role in roles:
            raw = (task + ":" + role).encode()
            if role in ("binding", "recipe"):
                raw = json.dumps({"generated_fixture": role}).encode()
            path = tmp_path / "assets" / task / role
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            files[role] = dict(path=str(path.relative_to(tmp_path)), bytes=len(raw),
                               sha256=hashlib.sha256(raw).hexdigest(), weight=role in ("checkpoint", "initializer"))
        tasks[task] = dict(files=files)
        monkeypatch.setitem(m.assets.CHECKPOINTS, task, files["checkpoint"]["sha256"])
        source_role = "model_source" if task == "flowers" else "source_manifest"
        monkeypatch.setitem(m.assets.SOURCE_SHA, task, files[source_role]["sha256"])
    flags = {"encoder.frozen": False, "head.weight": True}
    flag_sha = m.assets.canonical_sha(flags)
    monkeypatch.setattr(m.assets, "FLOWER_FLAGS_SHA", flag_sha)
    document = dict(schema="leaflab_demo_assets_v1", tasks=tasks,
                    flower_parameter_flags=flags, flower_names=list(m.assets.FLOWER_NAMES))
    raw = json.dumps(document, sort_keys=True).encode()
    path = tmp_path / m.assets.MANIFEST_PATH
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    monkeypatch.setattr(m.assets, "MANIFEST_SHA256", hashlib.sha256(raw).hexdigest())
    return m, document


def result(task="flowers"):
    m = runtime()
    count = 102 if task == "flowers" else 3
    overview, detail = [0.] * count, [0.] * count
    overview[:2] = [.2, .8]; detail[:2] = [.4, .6]
    probabilities = [(x + y) * .5 for x, y in zip(overview, detail)]
    views = []
    if task == "flowers":
        for i, box in enumerate(m.view_bounds(100, 80)):
            views.append(dict(id=f"{REQUEST}:{i}", index=i, kind="overview" if i == 0 else "detail",
                bounds=box, width=224, height=224, mime="image/png", data_base64=base64.b64encode(png()).decode(),
                origin="live_preprocessing", rgb_sha256=hashlib.sha256(b"\0" * (224 * 224 * 3)).hexdigest()))
    return dict(schema="leaflab_demo_prediction_v1", origin="live_inference", request_id=REQUEST,
        task_id=task, input=dict(sha256=INPUT_SHA, width=100, height=80),
        prediction=dict(class_id=1, label="class_1" if task == "flowers" else "late_blight",
                        display_name=m.assets.FLOWER_NAMES[1] if task == "flowers" else "Late blight",
                        probabilities=probabilities),
        branches=dict(overview_probabilities=overview if task == "flowers" else None,
                      detail_probabilities=detail if task == "flowers" else None,
                      overview_logits=[math.log(x) if x else -1000. for x in overview] if task == "flowers" else None,
                      detail_logits=[math.log(x) if x else -1000. for x in detail] if task == "flowers" else None,
                      unavailable_reason=None if task == "flowers" else "Original backend exposes final scores only."),
        views=views, model=m.assets.model_identity(task),
        runtime=dict(python="3.11.15", torch="2.11.0", device="cpu", dtype="float32", threads=2),
        timing=dict(total_seconds=.1, scope="generated test fixture only"),
        execution=dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0),
        uncertainty=dict(status="not_calibrated", score_semantics="uncalibrated_closed_set"),
        limitations=["Closed-set scores, not calibrated confidence."])


def test_import_and_readiness_never_import_ml(tmp_path, monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in ("torch", "torchvision", "PIL", "numpy", "experiments"):
            raise AssertionError("ML imported during readiness: " + name)
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    data = runtime().demo_readiness(tmp_path)
    assert data["schema"] == "leaflab_demo_readiness_v1" and data["default_task_id"] == "tomato"
    assert [r["class_count"] for r in data["tasks"]] == [3, 102]
    assert all(not r["ready"] and r["status"] == "unavailable" for r in data["tasks"])


def test_readiness_only_stats_weights_but_checks_small_source(tmp_path, monkeypatch):
    m, manifest = generated_root(tmp_path, monkeypatch)
    # Same-size weight corruption is not an inference pass/admission.
    file = tmp_path / manifest["tasks"]["flowers"]["files"]["checkpoint"]["path"]
    file.write_bytes(b"x" * file.stat().st_size)
    assert all(t["ready"] and t["status"] == "available_unverified" for t in m.demo_readiness(tmp_path)["tasks"])
    with pytest.raises(m.DemoError):
        m.assets.admit(tmp_path, "flowers", verify_weights=True)
    source = tmp_path / manifest["tasks"]["flowers"]["files"]["model_source"]["path"]
    source.write_bytes(b"x" * source.stat().st_size)
    assert m.demo_readiness(tmp_path)["tasks"][1]["ready"] is False


@pytest.mark.parametrize("kind", ["missing", "symlink", "escape", "manifest_hash"])
def test_asset_gate_refuses_missing_unsafe_or_changed_files(tmp_path, monkeypatch, kind):
    m, document = generated_root(tmp_path, monkeypatch)
    path = tmp_path / document["tasks"]["flowers"]["files"]["checkpoint"]["path"]
    if kind == "missing": path.unlink()
    elif kind == "symlink":
        path.unlink(); path.symlink_to(tmp_path / document["tasks"]["tomato"]["files"]["checkpoint"]["path"])
    elif kind == "escape":
        document["tasks"]["flowers"]["files"]["checkpoint"]["path"] = "../outside"
    else: document["extra"] = "changed"
    if kind in ("escape", "manifest_hash"):
        raw = json.dumps(document, sort_keys=True).encode()
        (tmp_path / m.assets.MANIFEST_PATH).write_bytes(raw)
        if kind == "escape": monkeypatch.setattr(m.assets, "MANIFEST_SHA256", hashlib.sha256(raw).hexdigest())
    with pytest.raises(m.DemoError): m.assets.admit(tmp_path, "flowers", verify_weights=True)


@pytest.mark.parametrize("task", ["tomato", "flowers"])
def test_valid_result_contract(task):
    runtime().validate_demo_result(result(task), task, REQUEST, INPUT_SHA)


@pytest.mark.parametrize("change", ["task", "request", "origin", "input", "checkpoint", "source", "flags",
    "class_map", "class_count", "nan", "negative", "argmax", "fusion", "geometry", "view_count", "view_order",
    "view_encoding", "view_origin", "view_id", "teacher", "controller", "no_student", "cuda", "threads", "truth"])
def test_malformed_child_result_never_publishes(change):
    m, value = runtime(), result()
    if change in ("task", "request", "origin"):
        value[{"task":"task_id", "request":"request_id", "origin":"origin"}[change]] = "other"
    elif change == "input": value["input"]["sha256"] = "c" * 64
    elif change in ("checkpoint", "source", "flags", "class_map"):
        field = dict(checkpoint="checkpoint_sha256", source="source_sha256", flags="parameter_flags_sha256", class_map="class_map_sha256")[change]
        value["model"][field] = "0" * 64
    elif change == "class_count": value["prediction"]["probabilities"].pop()
    elif change == "nan": value["prediction"]["probabilities"][0] = float("nan")
    elif change == "negative": value["prediction"]["probabilities"][0] = -.1
    elif change == "argmax": value["prediction"]["class_id"] = 0
    elif change == "fusion": value["branches"]["overview_probabilities"][:2] = [.9, .1]
    elif change == "geometry": value["views"][1]["bounds"][2] = 101
    elif change == "view_count": value["views"].pop()
    elif change == "view_order": value["views"][1]["index"] = 2
    elif change == "view_encoding": value["views"][1]["data_base64"] = "not base64"
    elif change == "view_origin": value["views"][1]["origin"] = "saved_study_prediction"
    elif change == "view_id": value["views"][1]["id"] = "foreign:1"
    elif change in ("teacher", "controller", "no_student"):
        value["execution"][dict(teacher="teacher_forward_calls",controller="controller_calls",no_student="student_forward_calls")[change]] = 0 if change == "no_student" else 1
    elif change == "cuda": value["runtime"]["device"] = "cuda"
    elif change == "threads": value["runtime"]["threads"] = 1
    else: value["reference_label"] = 1
    with pytest.raises(m.DemoError): m.validate_demo_result(value, "flowers", REQUEST, INPUT_SHA)


@pytest.mark.parametrize("task,raw,request_id", [("unknown",b"x",REQUEST),("flowers",b"",REQUEST),
    ("flowers",b"x"*(8*1024**2+1),REQUEST),("flowers",b"x","invalid")],
    ids=["task", "empty", "encoded_limit", "request"])
def test_invalid_calls_refuse_before_dependencies(tmp_path, task, raw, request_id):
    m = runtime()
    with pytest.raises(m.DemoError): m.predict_demo(tmp_path, task, raw, request_id)


class FakeTensor:
    def __init__(self, values=None, shape=(10, 3, 224, 224)):
        self.values, self.shape, self.dtype = values, shape, "float32"
        self.device = SimpleNamespace(type="cpu")
    def __getitem__(self, index):
        if self.values is not None: return FakeTensor(self.values[index], (102,))
        return FakeTensor(shape=self.shape[1:] if isinstance(index, int) else self.shape)
    def tolist(self): return self.values
    def softmax(self, dim):
        return FakeTensor([runtime()._softmax(row) for row in self.values], self.shape)
    def unsqueeze(self, index): return FakeTensor(shape=(1,) + self.shape)
    def new_tensor(self, values): return FakeTensor()
    def __add__(self, other): return self
    def __sub__(self, other): return self
    def __mul__(self, other): return self
    def __truediv__(self, other): return self
    def clamp(self, *args): return self
    def round(self): return self
    def to(self, *args, **kwargs): return self
    def detach(self): return self
    def cpu(self): return self
    def contiguous(self): return self
    def permute(self, *args): return self
    def numpy(self): return SimpleNamespace(tobytes=lambda: b"generated tensor only")


class FakeParameter(FakeTensor):
    def __init__(self, flag, count):
        super().__init__(shape=(1,)); self.requires_grad, self.count = flag, count
    def numel(self): return self.count


class FakeModel:
    def __init__(self, events):
        self.events = events
        self.items = {"encoder.frozen": FakeParameter(False, 160720), "head.weight": FakeParameter(True, 953474)}
        self.hooks = []
    def named_parameters(self): return self.items.items()
    def parameters(self): return self.items.values()
    def state_dict(self): return self.items
    def load_state_dict(self, state, strict):
        assert strict is True; self.events.append("strict_load")
    def eval(self): self.events.append("eval"); return self
    def to(self, **kwargs):
        assert kwargs == dict(device="cpu", dtype="float32"); return self
    def register_forward_hook(self, hook):
        self.hooks.append(hook)
        return SimpleNamespace(remove=lambda: self.hooks.remove(hook))
    def __call__(self, tensor):
        self.events.append("forward")
        for hook in self.hooks: hook(self, (tensor,), None)
        count = 102
        over = [math.log(.2), math.log(.8)] + [-1000.] * (count - 2)
        detail = [math.log(.4), math.log(.6)] + [-1000.] * (count - 2)
        return dict(overview_logits=FakeTensor([over], (1, count)),
                    detail_logits=FakeTensor([detail], (1, count)),
                    probabilities=FakeTensor([[.3, .7] + [0.] * (count - 2)], (1, count)))


class FakeImage:
    width = 100; height = 80; size = (100, 80); format = "PNG"; n_frames = 1
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def load(self): pass
    def convert(self, mode): return self
    def close(self): pass
    def tobytes(self): return b"\0" * (224 * 224 * 3)
    def save(self, stream, format): stream.write(png())


def fake_dependencies(tmp_path, monkeypatch, *, bad_flags=False):
    m, document = generated_root(tmp_path, monkeypatch)
    events = []
    model = FakeModel(events)
    if bad_flags: model.items["head.weight"].requires_grad = False
    torch = SimpleNamespace(float32="float32", uint8="uint8", __version__="2.11.0", threads=7)
    torch.get_num_threads = lambda: torch.threads
    def set_threads(count): torch.threads = count; events.append("threads:" + str(count))
    torch.set_num_threads = set_threads
    torch.get_default_dtype = lambda: torch.float32
    torch.determinism = False
    torch.are_deterministic_algorithms_enabled = lambda: torch.determinism
    def set_determinism(value): torch.determinism = value
    torch.use_deterministic_algorithms = set_determinism
    torch.isfinite = lambda value: SimpleNamespace(all=lambda: True)
    @contextmanager
    def inference():
        events.append("inference_enter"); yield; events.append("inference_exit")
    torch.inference_mode = inference
    def load(stream, **kwargs):
        assert kwargs == dict(map_location="cpu", weights_only=True)
        assert stream.read() == b"flowers:checkpoint"
        return dict(task_id="leaflab_flowers102_view_transfer_v1", condition="view_matched", seed=17, epoch=20,
                    binding={"generated_fixture":"binding"}, recipe={"generated_fixture":"recipe"}, model_state={"generated":True})
    torch.load = load
    def build(path, *, condition, seed):
        assert condition == "compact" and seed == 17
        events.append("build"); return model
    def normalized(raw, *, condition):
        assert raw == b"generated input" and condition == "compact"
        events.append("preprocess"); return FakeTensor()
    source = SimpleNamespace(build_model=build, normalized_views=normalized)
    monkeypatch.setattr(m, "_torch", lambda: torch)
    monkeypatch.setattr(m, "_decode", lambda raw, task: FakeImage())
    monkeypatch.setattr(m, "_load_flower_source", lambda raw, path: source)
    monkeypatch.setattr(m, "_image_modules", lambda: (SimpleNamespace(fromarray=lambda array: FakeImage()), None))
    monkeypatch.setattr(m.platform, "python_version", lambda: "3.11.15")
    return m, document, events, model, torch


def test_flowers_uses_same_forward_views_logits_flags_and_restores_threads(tmp_path, monkeypatch):
    m, document, events, model, torch = fake_dependencies(tmp_path, monkeypatch)
    value = m.predict_demo(tmp_path, "flowers", b"generated input", REQUEST)
    assert events.count("forward") == 1 and events.index("eval") < events.index("forward")
    assert events.index("inference_enter") < events.index("forward") < events.index("inference_exit")
    assert torch.threads == 7 and model.items["head.weight"].requires_grad is True
    assert len(value["views"]) == 10
    assert value["branches"]["overview_logits"][:2] == [math.log(.2), math.log(.8)]
    assert value["prediction"]["class_id"] == 1
    assert value["execution"] == dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0)
    m.validate_demo_result(value, "flowers", REQUEST, hashlib.sha256(b"generated input").hexdigest())


def test_changed_constructor_flags_refuse_before_forward(tmp_path, monkeypatch):
    m, document, events, model, torch = fake_dependencies(tmp_path, monkeypatch, bad_flags=True)
    with pytest.raises(m.DemoError): m.predict_demo(tmp_path, "flowers", b"generated input", REQUEST)
    assert "forward" not in events and torch.threads == 7


def test_tomato_reuses_accepted_backend_without_fabricated_views(tmp_path, monkeypatch):
    m, document, events, model, torch = fake_dependencies(tmp_path, monkeypatch)
    files = document["tasks"]["tomato"]["files"]
    identity = dict(checkpoint_sha256=m.assets.CHECKPOINTS["tomato"],
        checkpoint_receipt_sha256=files["receipt"]["sha256"], selection_sha256=files["selection"]["sha256"],
        source_manifest_sha256=m.assets.SOURCE_SHA["tomato"], arm="cross_source", primary_seed=20260926,
        preprocess_identity=m.assets.TOMATO_RECIPE, device="cpu", dtype="float32")
    class Backend:
        def __init__(self): self.identity, self.model = identity, model
        def predict_bytes(self, raw):
            model(FakeTensor());return dict(labels=list(m.assets.TOMATO_LABELS), probabilities=[.1,.8,.1], predicted_label="late_blight")
    @contextmanager
    def backend(root): yield Backend()
    monkeypatch.setattr(m, "_tomato_backend", backend)
    value = m.predict_demo(tmp_path, "tomato", b"generated input", REQUEST)
    assert value["views"] == [] and value["branches"]["overview_probabilities"] is None
    assert value["branches"]["unavailable_reason"] and value["model"]["id"].startswith("tomato_compact")
    assert events.count("forward") == 1 and not model.hooks and torch.threads == 7


@pytest.mark.parametrize("fault", ["corrupt", "large", "animation", "format"])
def test_decode_refuses_before_model_load(monkeypatch, fault):
    m = runtime()
    image = FakeImage()
    if fault == "large": image.width, image.height = 10000, 10000
    if fault == "animation": image.n_frames = 2
    if fault == "format": image.format = "GIF"
    def open_image(stream):
        if fault == "corrupt": raise OSError("generated corrupt image")
        return image
    monkeypatch.setattr(m, "_image_modules", lambda: (SimpleNamespace(open=open_image), SimpleNamespace(exif_transpose=lambda value:value)))
    with pytest.raises(m.DemoError): m._decode(b"generated only", "flowers")


@pytest.mark.parametrize("field", ["student_forward_calls", "teacher_forward_calls", "controller_calls"])
def test_execution_counts_cannot_be_boolean_decorations(field):
    value = result()
    value["execution"][field] = field == "student_forward_calls"
    with pytest.raises(runtime().DemoError): runtime().validate_demo_result(value, "flowers", REQUEST, INPUT_SHA)


def test_legacy_tomato_does_not_require_optional_logit_fields():
    value = result("tomato")
    del value["branches"]["overview_logits"], value["branches"]["detail_logits"]
    runtime().validate_demo_result(value, "tomato", REQUEST, INPUT_SHA)


def test_child_cannot_smuggle_case_truth_in_model_metadata():
    value = result(); value["model"]["reference_label"] = 1
    with pytest.raises(runtime().DemoError): runtime().validate_demo_result(value, "flowers", REQUEST, INPUT_SHA)


@pytest.mark.parametrize("field", ["task_id", "condition", "seed", "epoch", "binding", "recipe", "optimizer_state"])
def test_checkpoint_metadata_mismatch_never_forwards(tmp_path, monkeypatch, field):
    m, document, events, model, torch = fake_dependencies(tmp_path, monkeypatch)
    original = torch.load
    def changed(stream, **kwargs):
        state = original(stream, **kwargs); state[field] = "wrong"; return state
    torch.load = changed
    with pytest.raises(m.DemoError): m.predict_demo(tmp_path, "flowers", b"generated input", REQUEST)
    assert "forward" not in events and torch.threads == 7


def test_same_size_modified_weights_refuse_before_decoder_or_torch(tmp_path, monkeypatch):
    m, document = generated_root(tmp_path, monkeypatch)
    file = tmp_path / document["tasks"]["flowers"]["files"]["checkpoint"]["path"]
    file.write_bytes(b"x" * file.stat().st_size)
    monkeypatch.setattr(m, "_decode", lambda *a: pytest.fail("decoder reached after weight corruption"))
    monkeypatch.setattr(m, "_torch", lambda: pytest.fail("Torch reached after weight corruption"))
    with pytest.raises(m.DemoError): m.predict_demo(tmp_path, "flowers", b"generated input", REQUEST)
