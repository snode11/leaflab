"""Fake original runtime and generated JPEGs; no ML imports or model access."""
import io
import sys
from contextlib import nullcontext
from types import SimpleNamespace

from PIL import Image
import pytest

from experiments.leaf_second_opinion import qwen_native as qwen
from experiments.leaf_second_opinion.contracts import CollectionError, historical_profile


class FakeOOM(RuntimeError):
    pass


@pytest.fixture
def fake(tmp_path, monkeypatch):
    events = []
    cuda = SimpleNamespace(OutOfMemoryError=FakeOOM,
        synchronize=lambda *_: events.append("sync"), empty_cache=lambda: events.append("empty"),
        memory_allocated=lambda *_: 0, memory_reserved=lambda *_: 0)
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=cuda))
    monkeypatch.setattr(qwen, "check_native_preflight", lambda *a, **k: events.append("preflight"))
    monkeypatch.setattr(qwen, "_check_memory", lambda *_: events.append("memory"))
    class Runtime:
        device = "cuda:0"
        trainable_names = ()
        model = object()
        processor = object()
        def generate(self, image):
            events.append(("generate", image.size))
            return " early_blight\n"
    runtime = Runtime()
    def factory(path, **kwargs):
        events.append(("load", path, kwargs))
        return runtime
    adapter = qwen.QwenCudaAdapter(tmp_path.resolve(), profile=historical_profile(),
                                  runtime_factory=factory)
    return adapter, runtime, events


def jpeg():
    stream = io.BytesIO()
    Image.new("RGB", (448, 448)).save(stream, format="JPEG")
    return stream.getvalue()


def test_thin_runtime_exact_output_and_cleanup(fake):
    adapter, runtime, events = fake
    assert events[0] == "preflight"
    load = next(event for event in events if type(event) is tuple and event[0] == "load")
    assert load[2] == {"trainable": False, "seed": 20260921}
    assert load[1].name == qwen.REVISION
    assert adapter.predict(jpeg()) == {"raw_text": " early_blight\n"}
    assert ("generate", (448, 448)) in events
    adapter.close()
    adapter.close()
    assert events.count("empty") == 1
    assert runtime.model is None and runtime.processor is None
    with pytest.raises(CollectionError):
        adapter.predict(jpeg())


@pytest.mark.parametrize("error", [ValueError("private"), CollectionError("private"), FakeOOM("private")])
def test_integrity_resource_errors_never_terminal(fake, error):
    adapter, runtime, _ = fake
    def fail(_):
        raise error
    runtime.generate = fail
    with pytest.raises(CollectionError) as caught:
        adapter.predict(jpeg())
    assert "private" not in str(caught.value)
    adapter.close()


def test_ordinary_runtime_failure_remains_terminal(fake):
    adapter, runtime, _ = fake
    def fail(_):
        raise RuntimeError("private")
    runtime.generate = fail
    with pytest.raises(RuntimeError) as caught:
        adapter.predict(jpeg())
    assert not isinstance(caught.value, CollectionError)
    assert "private" not in str(caught.value)
    adapter.close()


@pytest.mark.parametrize("raw", [None, 9, "\ud800", "x"*32769])
def test_malformed_decode_is_integrity(fake, raw):
    adapter, runtime, _ = fake
    runtime.generate = lambda _: raw
    with pytest.raises(CollectionError):
        adapter.predict(jpeg())
    adapter.close()


def test_invalid_input_before_generation(fake):
    adapter, _, events = fake
    with pytest.raises(CollectionError):
        adapter.predict(b"not a jpeg")
    assert not any(type(event) is tuple and event[0] == "generate" for event in events)
    adapter.close()


def test_preflight_refusal_no_runtime(tmp_path, monkeypatch):
    def stop(*a, **k):
        raise CollectionError("device refused")
    monkeypatch.setattr(qwen, "check_native_preflight", stop)
    def forbidden(*a, **k):
        pytest.fail("model load after preflight refusal")
    with pytest.raises(CollectionError):
        qwen.QwenCudaAdapter(tmp_path.resolve(), profile=historical_profile(), runtime_factory=forbidden)


def test_cleanup_failure_never_becomes_success(fake):
    adapter, _, events = fake
    def fail():
        events.append("cleanup_failure")
        raise RuntimeError("private cleanup")
    adapter.torch.cuda.empty_cache = fail
    for _ in range(2):
        with pytest.raises(CollectionError, match="cleanup"):
            adapter.close()
    assert events.count("cleanup_failure") == 1


@pytest.mark.parametrize("model,purpose,count", [("compact", "production", 1),
    ("qwen", "cold", 2), ("qwen", "production", 581)])
def test_factory_rejects_wrong_session_before_load(admitted, monkeypatch, model, purpose, count):
    from experiments.leaf_second_opinion.contracts import AttemptKey, SessionSpec
    keys = tuple(AttemptKey(purpose, model, str(i), 0, "original") for i in range(count))
    def forbidden(*a, **k):
        pytest.fail("factory admitted wrong session")
    monkeypatch.setattr(qwen, "QwenCudaAdapter", forbidden)
    with pytest.raises(CollectionError):
        qwen.qwen_factory(SessionSpec(purpose, model, None, keys), legacy_root=None,
                          profile=historical_profile())


class FakeTensor:
    def __init__(self, shape, *, count=144, grid=None):
        self.shape, self.count, self.grid = shape, count, grid
    def __eq__(self, other):
        return self
    def sum(self):
        return self
    def item(self):
        return self.count
    def __getitem__(self, key):
        return self
    def tolist(self):
        return self.grid
    def to(self, device):
        assert device == "cuda:0"
        return self


def original_runtime(monkeypatch, *, length=12, count=144, grid=(1, 24, 24)):
    from experiments.leaf_reference.qwen_runtime import QwenRuntime
    events = {}
    class Processor:
        image_token_id = 99
        def apply_chat_template(self, messages, **kwargs):
            events["messages"], events["template"] = messages, kwargs
            return "unchanged-template"
        def __call__(self, **kwargs):
            events["processor"] = kwargs
            assert kwargs["images"][0].size == (384, 384)
            return {"input_ids": FakeTensor((1, length), count=count),
                    "image_grid_thw": FakeTensor((1, 3), grid=list(grid))}
        def batch_decode(self, result, **kwargs):
            assert result == "sliced-output"
            events["decode"] = kwargs
            return [" early_blight\n"]
    class Output:
        def __getitem__(self, key):
            events["slice"] = key
            return "sliced-output"
    class Model:
        def eval(self):
            events["eval"] = True
        def generate(self, **kwargs):
            events["generate"] = kwargs
            return Output()
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(inference_mode=nullcontext))
    return QwenRuntime(Model(), Processor(), device="cuda:0"), events


def test_original_messages_encode_generate_exact(monkeypatch):
    from experiments.leaf_reference.qwen_runtime import SYSTEM, USER, PROMPT_SHA256, parse_label
    from experiments.leaf_second_opinion.contracts import PROMPT
    runtime, events = original_runtime(monkeypatch)
    raw = runtime.generate(Image.new("RGB", (448, 448)))
    assert PROMPT_SHA256 == PROMPT
    assert events["messages"] == [{"role": "system", "content": SYSTEM},
        {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": USER}]}]
    assert events["template"] == {"tokenize": False, "add_generation_prompt": True}
    assert {k: v for k, v in events["processor"].items() if k != "images"} == {
        "text": ["unchanged-template"], "return_tensors": "pt", "padding": False,
        "truncation": False, "do_resize": False, "return_offsets_mapping": False}
    assert {k: v for k, v in events["generate"].items() if k not in ("input_ids", "image_grid_thw")} == {
        "max_new_tokens": 32, "do_sample": False, "num_beams": 1, "use_cache": True}
    assert events["slice"] == (slice(None), slice(12, None))
    assert events["decode"] == {"skip_special_tokens": True, "clean_up_tokenization_spaces": False}
    assert raw == " early_blight\n" and parse_label(raw) is None
    assert parse_label("early_blight") == "early_blight"


@pytest.mark.parametrize("kwargs", [{"length": 2017}, {"count": 143}, {"grid": (1, 25, 24)}])
def test_original_recipe_refusal_before_generation(monkeypatch, kwargs):
    runtime, events = original_runtime(monkeypatch, **kwargs)
    with pytest.raises(ValueError):
        runtime.generate(Image.new("RGB", (448, 448)))
    assert "generate" not in events


def test_original_local_loader_kwargs_no_download(tmp_path, monkeypatch):
    from experiments.leaf_reference import qwen_runtime as original
    calls = []
    monkeypatch.setattr(original, "validate_snapshot", lambda _: calls.append("metadata"))
    class Parameter:
        requires_grad = True
        def requires_grad_(self, enabled):
            self.requires_grad = enabled
    parameter = Parameter()
    model = SimpleNamespace(config=SimpleNamespace(_commit_hash=None),
        parameters=lambda: [parameter], named_parameters=lambda: [("weight", parameter)],
        eval=lambda: calls.append("eval"))
    class ModelLoader:
        @staticmethod
        def from_pretrained(path, **kwargs):
            calls.append(("model", path, kwargs))
            return model
    class ProcessorLoader:
        @staticmethod
        def from_pretrained(path, **kwargs):
            calls.append(("processor", path, kwargs))
            return SimpleNamespace(tokenizer=SimpleNamespace(is_fast=True))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(bfloat16="fake-bfloat16",
        manual_seed=lambda seed: calls.append(("seed", seed)),
        cuda=SimpleNamespace(is_available=lambda: True, is_bf16_supported=lambda: True)))
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(AutoProcessor=ProcessorLoader,
        Qwen3VLForConditionalGeneration=ModelLoader))
    runtime = original.QwenRuntime.from_local(tmp_path, trainable=False, seed=20260921)
    assert calls == ["metadata", ("processor", str(tmp_path), {"local_files_only": True, "use_fast": True}),
        ("seed", 20260921), ("model", str(tmp_path), {"local_files_only": True,
         "dtype": "fake-bfloat16", "device_map": {"": "cuda:0"}, "attn_implementation": "sdpa"}), "eval"]
    assert runtime.trainable_names == () and parameter.requires_grad is False
