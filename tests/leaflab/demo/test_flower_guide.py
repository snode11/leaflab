"""Generated-only paired Flowers contracts; never open scientific model/image assets."""
import builtins
import copy
import hashlib
import importlib
import importlib.util
import inspect
import json

import pytest

from test_demo_runtime import (FakeModel, FakeTensor, INPUT_SHA, REQUEST,
                               fake_dependencies, generated_root, result, runtime)


def guide():
    assert importlib.util.find_spec("leaflab.demo.flower_guide"), "Paired Flowers runtime is missing"
    return importlib.import_module("leaflab.demo.flower_guide")


def add_a_reference(m, document, root, monkeypatch):
    raw = b"flowers:generated-ordinary-A17"
    path = root / "assets/flowers/reference_A17"
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(m.assets, "FLOWER_A17_SHA256", digest)
    monkeypatch.setattr(m.assets, "FLOWER_A17_BYTES", len(raw))
    document["reference_A17"] = dict(arm="A", condition="ordinary", seed=17,
        selected_epoch=15, path=str(path.relative_to(root)), bytes=len(raw), sha256=digest)
    save_manifest(m, document, root, monkeypatch)
    return path


def save_manifest(m, document, root, monkeypatch):
    raw = json.dumps(document, sort_keys=True).encode()
    (root / m.assets.MANIFEST_PATH).write_bytes(raw)
    monkeypatch.setattr(m.assets, "MANIFEST_SHA256", hashlib.sha256(raw).hexdigest())


def generated_pair(raw=b"generated input", request_id=REQUEST):
    """Fixture only: not a real prediction or timing receipt."""
    m = runtime()
    value = result()
    value["request_id"] = request_id
    value["input"]["sha256"] = hashlib.sha256(raw).hexdigest()
    for index, view in enumerate(value["views"]):
        view["id"] = f"{request_id}:{index}"
    a = copy.deepcopy(value)
    a["model"] = m.assets.model_identity("flowers", flower_arm="A")
    return dict(schema="leaflab_flower_guide_v1", origin="live_inference",
        request_id=request_id, task_id="flowers", input=copy.deepcopy(value["input"]),
        models=dict(A=a, B=value),
        execution=dict(student_forward_calls=2, teacher_forward_calls=0, controller_calls=0),
        timing=dict(total_seconds=.3, a_seconds=.1, b_seconds=.1,
                    scope="Generated fixture; not measured native inference"))


def test_original_b_identity_is_default_and_a_is_exact_explicit_arm():
    m = runtime()
    assert "flower_arm" in inspect.signature(m.assets.model_identity).parameters
    b = m.assets.model_identity("flowers")
    assert b == m.assets.model_identity("flowers", flower_arm="B")
    assert (b["id"], b["training_condition"], b["seed"], b["selected_epoch"]) == (
        "flowers_fixed:view_matched:17", "view_matched", 17, 20)
    a = m.assets.model_identity("flowers", flower_arm="A")
    assert (a["id"], a["training_condition"], a["seed"], a["selected_epoch"]) == (
        "flowers_fixed:ordinary:17", "ordinary", 17, 15)
    assert a["checkpoint_sha256"] == "4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e"
    assert m.assets.FLOWER_A17_BYTES == 4_583_051
    assert all(a[k] == b[k] for k in ("source_sha256", "preprocessing_id", "class_map_sha256",
                                      "parameter_flags_sha256", "architecture"))
    for task, arm in (("flowers", "C"), ("tomato", "A")):
        with pytest.raises(m.DemoError): m.assets.model_identity(task, flower_arm=arm)


def test_readiness_is_metadata_only_and_requires_both_pinned_arms(tmp_path, monkeypatch):
    g = guide()
    m, document = generated_root(tmp_path, monkeypatch)
    assert g.flower_guide_readiness(tmp_path)["ready"] is False
    path = add_a_reference(m, document, tmp_path, monkeypatch)
    original_import = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"torch", "torchvision", "numpy", "PIL", "experiments"}
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    original_read = m.assets.read_file
    def metadata_only(path_to_read, limit):
        assert path_to_read.name not in {"checkpoint", "initializer", "reference_A17"}
        return original_read(path_to_read, limit)
    monkeypatch.setattr(m.assets, "read_file", metadata_only)
    value = g.flower_guide_readiness(tmp_path)
    assert set(value) == {"schema", "ready", "reason", "models"}
    assert value["schema"] == "leaflab_flower_guide_readiness_v1" and value["ready"] is True
    assert "not run" in value["reason"]
    assert value["models"] == {arm: m.assets.model_identity("flowers", flower_arm=arm) for arm in ("A", "B")}
    path.unlink()
    assert g.flower_guide_readiness(tmp_path)["ready"] is False
    assert m.demo_readiness(tmp_path)["tasks"][1]["ready"] is True, "missing A must not disable existing B"


@pytest.mark.parametrize("fault", ["condition", "epoch", "seed", "arm", "sha", "bytes", "extra", "escape", "symlink", "corrupt"])
def test_a_admission_refuses_changed_identity_paths_or_weights_before_decode(tmp_path, monkeypatch, fault):
    guide()
    m, document = generated_root(tmp_path, monkeypatch)
    path = add_a_reference(m, document, tmp_path, monkeypatch)
    reference = document["reference_A17"]
    if fault in {"condition", "seed", "arm"}: reference[fault] = "wrong"
    elif fault == "epoch": reference["selected_epoch"] = 20
    elif fault == "sha": reference["sha256"] = "0" * 64
    elif fault == "bytes": reference["bytes"] += 1
    elif fault == "extra": reference["truth"] = 1
    elif fault == "escape": reference["path"] = "../foreign.pt"
    elif fault == "symlink":
        path.unlink(); path.symlink_to(tmp_path / document["tasks"]["flowers"]["files"]["checkpoint"]["path"])
    elif fault == "corrupt": path.write_bytes(b"x" * path.stat().st_size)
    save_manifest(m, document, tmp_path, monkeypatch)
    monkeypatch.setattr(m, "_decode", lambda *a: pytest.fail("decode reached after invalid A admission"))
    monkeypatch.setattr(m, "_torch", lambda: pytest.fail("Torch reached after invalid A admission"))
    with pytest.raises(m.DemoError): m.predict_demo(tmp_path, "flowers", b"generated input", REQUEST, flower_arm="A")


def test_two_original_sequential_forwards_bind_each_arm_not_a_copied_answer(tmp_path, monkeypatch):
    g = guide()
    m, document, events, _, torch = fake_dependencies(tmp_path, monkeypatch)
    path = add_a_reference(m, document, tmp_path, monkeypatch)
    class ArmModel(FakeModel):
        def load_state_dict(self, state, strict):
            self.arm = state["arm"]
            super().load_state_dict(state, strict)
        def __call__(self, tensor):
            value = super().__call__(tensor)
            events.append("forward:" + self.arm)
            if self.arm == "A":
                value["overview_logits"].values[0][:2] = list(reversed(value["overview_logits"].values[0][:2]))
                value["detail_logits"].values[0][:2] = list(reversed(value["detail_logits"].values[0][:2]))
                value["probabilities"] = FakeTensor([[.7, .3] + [0.] * 100], (1, 102))
            return value
    original_loader = m._load_flower_source
    def source(raw, location):
        module = original_loader(raw, location)
        def build(initializer, *, condition, seed):
            assert condition == "compact" and seed == 17
            assert initializer == tmp_path / document["tasks"]["flowers"]["files"]["initializer"]["path"]
            events.append("build")
            return ArmModel(events)
        module.build_model = build
        return module
    monkeypatch.setattr(m, "_load_flower_source", source)
    def load(stream, **kwargs):
        assert kwargs == dict(map_location="cpu", weights_only=True)
        content = stream.read()
        assert content in (path.read_bytes(), b"flowers:checkpoint")
        arm = "A" if content == path.read_bytes() else "B"
        events.append("load:" + arm)
        return dict(task_id="leaflab_flowers102_view_transfer_v1", condition="ordinary" if arm == "A" else "view_matched",
                    seed=17, epoch=15 if arm == "A" else 20, binding={"generated_fixture": "binding"},
                    recipe={"generated_fixture": "recipe"}, model_state={"arm": arm})
    torch.load = load
    value = g.predict_flower_guide(tmp_path, b"generated input", REQUEST)
    assert events.count("forward") == 2 and events.count("preprocess") == 2
    assert events.index("forward:A") < events.index("load:B") < events.index("forward:B")
    assert torch.threads == 7 and torch.determinism is False
    assert value["models"]["A"]["prediction"]["class_id"] == 0
    assert value["models"]["B"]["prediction"]["class_id"] == 1
    assert value["models"]["A"]["input"] == value["models"]["B"]["input"] == value["input"]
    assert value["models"]["A"]["views"] == value["models"]["B"]["views"]
    assert value["execution"] == dict(student_forward_calls=2, teacher_forward_calls=0, controller_calls=0)
    assert value["timing"]["total_seconds"] >= value["timing"]["a_seconds"] + value["timing"]["b_seconds"]
    g.validate_flower_guide(value, REQUEST, hashlib.sha256(b"generated input").hexdigest())
    with pytest.raises(m.DemoError): m.validate_demo_result(value["models"]["A"], "flowers", REQUEST, value["input"]["sha256"])


@pytest.mark.parametrize("fault", ["swapped", "same_arm", "input", "geometry", "request", "origin", "view", "extra", "teacher", "controller", "student", "bool_count", "timing", "negative", "scope", "underreported", "checkpoint", "epoch", "nan", "fusion"])
def test_paired_parent_contract_refuses_altered_or_misbound_results(fault):
    g = guide()
    value = generated_pair()
    digest = value["input"]["sha256"]
    g.validate_flower_guide(value, REQUEST, digest)
    if fault == "swapped": value["models"]["A"], value["models"]["B"] = value["models"]["B"], value["models"]["A"]
    elif fault == "same_arm": value["models"]["A"] = copy.deepcopy(value["models"]["B"])
    elif fault == "input": value["models"]["B"]["input"]["sha256"] = INPUT_SHA
    elif fault == "geometry": value["input"]["width"] += 1
    elif fault == "request": value["models"]["A"]["request_id"] = "f" * 32
    elif fault == "origin": value["origin"] = "saved_study_prediction"
    elif fault == "view": value["models"]["B"]["views"][0]["rgb_sha256"] = "1" * 64
    elif fault == "extra": value["reference_label"] = "rose"
    elif fault in {"teacher", "controller", "student"}: value["execution"][{"teacher": "teacher_forward_calls", "controller": "controller_calls", "student": "student_forward_calls"}[fault]] = 1
    elif fault == "bool_count": value["execution"]["teacher_forward_calls"] = False
    elif fault == "timing": value["timing"]["total_seconds"] = float("nan")
    elif fault == "negative": value["timing"]["a_seconds"] = -1
    elif fault == "scope": value["timing"]["scope"] = ""
    elif fault == "underreported": value["timing"]["total_seconds"] = .01
    elif fault == "checkpoint": value["models"]["A"]["model"]["checkpoint_sha256"] = "0" * 64
    elif fault == "epoch": value["models"]["A"]["model"]["selected_epoch"] = 20
    elif fault == "nan": value["models"]["A"]["prediction"]["probabilities"][0] = float("nan")
    elif fault == "fusion": value["models"]["B"]["prediction"]["probabilities"][:2] = [.4, .6]
    with pytest.raises(runtime().DemoError): g.validate_flower_guide(value, REQUEST, digest)


@pytest.mark.parametrize("raw,request_id", [(b"", REQUEST), (b"x", "invalid"), ("bytes required", REQUEST)])
def test_invalid_pair_input_refuses_before_any_dependency(tmp_path, monkeypatch, raw, request_id):
    g = guide()
    monkeypatch.setattr(runtime(), "predict_demo", lambda *a, **k: pytest.fail("single predictor reached"))
    with pytest.raises(runtime().DemoError): g.predict_flower_guide(tmp_path, raw, request_id)
