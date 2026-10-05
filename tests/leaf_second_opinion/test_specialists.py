"""Fake loaders and generated images/tensors; no native model state."""
from dataclasses import replace
import importlib
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest

from experiments.leaf_second_opinion.contracts import CollectionError, LABELS, sha


def module():
    name = "experiments.leaf_second_opinion.specialists"
    assert importlib.util.find_spec(name) is not None, "specialist implementation missing"
    return importlib.import_module(name)


@pytest.fixture
def setup(tmp_path, admitted, monkeypatch):
    return lambda: _setup(tmp_path, admitted, monkeypatch)


def _setup(tmp_path, admitted, monkeypatch):
    api = module()
    import torch
    calls = []

    class FakeModel:
        def to(self, **kwargs):
            assert kwargs == dict(device="cpu", dtype=torch.float32)
            return self

        def eval(self):
            calls.append("eval")
            return self

        def __call__(self, value):
            assert torch.is_inference_mode_enabled() and torch.get_num_threads() == 2
            assert value.dtype == torch.float32 and value.device.type == "cpu"
            calls.append(tuple(value.shape))
            if value.ndim == 5:
                return {"fusion_probs": torch.tensor([[.2, .6, .2]])}
            return torch.tensor([[0., 1., 0.]])

    states, pins = [], []
    for original in admitted.fold_states:
        model, fold = original.model, original.fold
        folder = tmp_path/model/f"fold-{fold}"
        folder.mkdir(parents=True)
        name = "selected.pt" if model == "compact" else "adapted.pt"
        raw = f"generated {model} {fold}".encode()
        (folder/name).write_bytes(raw)
        common = dict(fold=fold, labels=list(LABELS), arm="cross_source" if model == "compact" else "B",
            fit_image_ids=list(original.fit_ids), held_image_ids=list(original.held_ids), synthetic=False)
        if model == "compact":
            receipt = dict(common, complete=True, model_seed=original.seed, code_sha256s=dict(original.producer_sha256s),
                selected_checkpoint_sha256=sha(raw), outputs={name: sha(raw)})
        else:
            common.pop("synthetic")
            common["engineering"] = False
            held = b'{"generated":true}\n'
            (folder/"held_predictions.jsonl").write_bytes(held)
            receipt = dict(common, complete=True, actual_seed=original.seed, base_seed=20260926,
                producer_sha256=dict(original.producer_sha256s), adapted_bytes=len(raw),
                outputs={name:sha(raw), "held_predictions.jsonl":sha(held)})
        receipt_raw = json.dumps(receipt).encode()
        (folder/"receipt.json").write_bytes(receipt_raw)
        states.append(replace(original, checkpoint_sha256=sha(raw), receipt_sha256=sha(receipt_raw)))
        pins.append(dict(output=f"{model}/fold-{fold}/{name}", size=len(raw), sha256=sha(raw)))
    original = b'{"source_root":"/old/source","weights_path":"/old/base"}'
    (tmp_path/"dino/original_admission.json").write_bytes(original)
    (tmp_path/"dino/local_admission.json").write_bytes(original)
    admitted = replace(admitted, synthetic=False, fold_states=tuple(states))
    assets = dict(repository_root=str(tmp_path), asset_root=str(tmp_path), metadata_admission=admitted,
        plan=dict(archives=[dict(members=pins)], original_admission_sha256=sha(original)))
    monkeypatch.setattr(api, "admit_specialist_assets", lambda *args: assets)
    from experiments.leaf_reference import cross_source_train

    def compact_loader(path, *, device):
        calls.append(("load_compact", str(path), device))
        receipt = json.loads(path.with_name("receipt.json").read_bytes())
        return FakeModel(), dict(receipt, checkpoint_sha256=sha(path.read_bytes()))

    monkeypatch.setattr(cross_source_train, "load_cross_source", compact_loader)
    from experiments.leaf_adaptation import protocol
    from experiments.leaf_adaptation_rental import relocation
    monkeypatch.setattr(protocol, "validate_prediction_rows", lambda rows, authority, *, fold: calls.append(("held", fold, rows)))
    monkeypatch.setattr(relocation, "restore_relocated", lambda *args, **kwargs: (calls.append(("restore", args, kwargs)) or FakeModel()))

    def deserialize(stream, *, map_location, weights_only):
        assert weights_only is True and map_location == "cpu"
        raw = stream.read()
        fold = int(raw.decode().split()[-1])
        receipt = json.loads((tmp_path/f"dino/fold-{fold}/receipt.json").read_bytes())
        calls.append(("deserialize", raw))
        return dict(metadata={k:v for k,v in receipt.items() if k not in ("complete", "outputs", "adapted_bytes")},
                    authority={"generated":True}, state_dict={})

    monkeypatch.setattr(torch, "load", deserialize)
    return api, assets, calls, compact_loader, FakeModel


def generated_jpeg():
    from PIL import Image
    stream = io.BytesIO()
    Image.new("RGB", (448, 448), (13, 81, 142)).save(stream, format="JPEG")
    return stream.getvalue()


@pytest.mark.parametrize("model,fold", [(m,f) for m in ("compact","dino") for f in range(3)])
def test_exact_fold_loader_original_preprocessing_and_closed_output(setup, model, fold):
    api, assets, calls, _, _ = setup()
    import torch
    old_threads = torch.get_num_threads()
    adapter = api.load_specialist(model, fold, assets)
    try:
        result = adapter.predict(generated_jpeg())
        assert set(result) == {"probabilities", "predicted_label"}
        assert result["predicted_label"] == "late_blight"
        assert sum(result["probabilities"]) == pytest.approx(1)
        assert ((1,10,3,224,224) if model == "compact" else (1,3,280,280)) in calls
        if model == "dino":
            labels = [c[0] for c in calls if isinstance(c, tuple)]
            assert labels.index("deserialize") < labels.index("held") < labels.index("restore")
            restored = next(c for c in calls if isinstance(c, tuple) and c[0] == "restore")
            assert restored[1][0] == Path(assets["asset_root"], "dino/original_admission.json").read_bytes()
            assert restored[2] == {"original_admission_sha256":sha(restored[1][0])}
    finally:
        adapter.close(); adapter.close()
    assert torch.get_num_threads() == old_threads
    with pytest.raises(CollectionError):
        adapter.predict(generated_jpeg())


@pytest.mark.parametrize("field,value", [("fold",None), ("arm","frozen"), ("model_seed",0),
    ("labels",list(reversed(LABELS))), ("fit_image_ids",[]), ("held_image_ids",[]), ("code_sha256s",{}),
    ("checkpoint_sha256","0"*64), ("synthetic",True)])
def test_compact_loaded_identity_must_match_independent_fold(setup, monkeypatch, field, value):
    api, assets, calls, loader, _ = setup()
    from experiments.leaf_reference import cross_source_train
    def wrong(path, *, device):
        model, metadata = loader(path, device=device)
        metadata[field] = value
        return model, metadata
    monkeypatch.setattr(cross_source_train, "load_cross_source", wrong)
    with pytest.raises(CollectionError):
        api.load_specialist("compact", 0, assets)
    assert not any(isinstance(c, tuple) and c[0] == 1 for c in calls)


@pytest.mark.parametrize("target", ["adapted.pt", "receipt.json", "held_predictions.jsonl"])
def test_dino_tamper_fails_before_deserialization_or_restore(setup, target):
    api, assets, calls, _, _ = setup()
    path = Path(assets["asset_root"], "dino/fold-0", target)
    raw = path.read_bytes()
    path.write_bytes(b"X"+raw[1:])
    with pytest.raises(CollectionError):
        api.load_specialist("dino", 0, assets)
    assert not any(isinstance(c,tuple) and c[0] in ("deserialize", "restore") for c in calls)


@pytest.mark.parametrize("device,model,fold", [("cuda","compact",0),("mps","dino",0),("cpu","final",0),
    ("cpu","compact",None),("cpu","compact",True),("cpu","dino",3)])
def test_closed_cpu_six_pair_interface_before_loading(setup, device, model, fold):
    api, assets, calls, _, _ = setup()
    with pytest.raises(CollectionError):
        api.load_specialist(model, fold, assets, device=device)
    assert calls == []


@pytest.mark.parametrize("scores", [[[.2,.2,.2]], [[float("nan"),.5,.5]], [[-.1,.6,.5]], [[1.,0.]], [[.5,.5,0.],[.5,.5,0.]]])
def test_malformed_fusion_is_integrity_error_not_terminal_prediction(setup, monkeypatch, scores):
    api, assets, _, _, model_class = setup()
    import torch
    monkeypatch.setattr(model_class, "__call__", lambda *_: {"fusion_probs":torch.tensor(scores)})
    adapter = api.load_specialist("compact",0,assets)
    try:
        with pytest.raises(CollectionError):
            adapter.predict(generated_jpeg())
    finally:
        adapter.close()


def test_import_is_lazy_and_native_stays_blocked():
    module()
    source = "import sys; import experiments.leaf_second_opinion.specialists; assert 'torch' not in sys.modules; assert 'PIL' not in sys.modules"
    subprocess.run([sys.executable,"-B","-c",source],check=True)
    from experiments.leaf_second_opinion.native import collect_native
    with pytest.raises(Exception):
        collect_native()


def test_failed_close_remains_failed_without_retrying_cleanup(setup):
    api, assets, _, _, _ = setup()
    adapter = api.load_specialist("compact",0,assets)
    original = adapter.context
    original.__exit__(None,None,None)
    calls = []
    class BrokenContext:
        def __exit__(self,*args):
            calls.append("exit")
            raise RuntimeError("cleanup failed")
    adapter.context = BrokenContext()
    with pytest.raises(CollectionError):
        adapter.close()
    with pytest.raises(CollectionError):
        adapter.close()
    assert calls == ["exit"]
