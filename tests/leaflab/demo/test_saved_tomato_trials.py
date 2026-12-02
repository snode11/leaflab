"""Saved native readbacks only; no producer, image decoder or model execution."""
import builtins
import copy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SOURCE = "outputs/experiment_studio/20261024/native-session.raw.json"
SHA = "74ca295c9b66714158f8980154912c7056666e286bfca349bb593f83e3a393eb"
PATH = "/api/tomato-review/saved-trials"


def api():
    name = "leaflab.app.saved_trials"
    assert importlib.util.find_spec(name), "The source-pinned saved-trial reader is missing"
    return importlib.import_module(name)


def test_saved_reader_keeps_all_six_native_results_and_every_actual_capture(monkeypatch):
    original_import = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"torch", "torchvision", "transformers", "numpy", "PIL"}
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    value = api().read_saved_trials(ROOT)
    raw = json.loads((ROOT / SOURCE).read_bytes())
    assert value["schema"] == "leaflab_saved_tomato_trials_v1"
    assert value["status"] == "complete" and value["origin"] == "saved"
    assert value["projection"] is False and value["live_inference"] is False
    assert value["class_order"] == ["early_blight", "late_blight", "leaf_mold"]
    assert value["source"] == dict(path=SOURCE, bytes=5971429, sha256=SHA)
    assert [case["id"] for case in value["cases"]] == ["E01", "E02"]
    attempts = [a for case in value["cases"] for a in case["attempts"]]
    assert len(attempts) == len({a["command"] for a in attempts}) == 6
    assert {a["command"]: a["result"] for a in attempts} == {a["command"]: a["result"] for a in raw["attempts"]}
    assert all(len(a["result"]["demo_result"]["views"]) == 10 for a in attempts)
    e01, e02 = value["cases"]
    assert e01["alias"] == "T007" and e01["reference"] == "late_blight"
    assert e01["defaultComparison"] == e02["defaultComparison"] == "crop"
    assert e01["attempts"][1]["region"] == [86, 72, 488, 409]
    assert len(e01["attempts"][1]["result"]["input"]["data_base64"]) == 229848
    assert [a["role"] for a in e02["attempts"]] == ["original", "earlier-crop", "crop", "identity-control"]
    assert e02["attempts"][2]["region"] == [180, 180, 440, 400]
    for case in value["cases"]:
        assert case["original"]["image_url"] == f"/api/tomato-review/historical/{case['alias']}.jpg"
        assert all(a.get("baselineCommand") == case["baselineCommand"] for a in case["attempts"][1:])


def test_existing_authenticated_review_service_exposes_the_one_get_route():
    from leaflab.app.tomato_review import TomatoReviewService
    status, value, mime, headers = TomatoReviewService(ROOT).handle("GET", PATH, {}, None)
    assert status == 200 and mime == "application/json" and headers == {}
    assert len(value["cases"]) == 2


@pytest.mark.parametrize("method,query,body,status", [
    ("POST", {}, None, 405), ("GET", {"source": SOURCE}, None, 400),
    ("GET", {"case": "E01"}, None, 400), ("GET", {}, {}, 400),
])
def test_saved_route_is_read_only_without_client_selected_sources(method, query, body, status):
    from leaflab.app.tomato_review import TomatoReviewService, TomatoReviewError
    with pytest.raises(TomatoReviewError) as caught:
        TomatoReviewService(ROOT).handle(method, PATH, query, body)
    assert caught.value.status == status


@pytest.mark.parametrize("symlink", [False, True])
def test_wrong_or_symlink_source_is_unavailable_without_fallback(tmp_path, symlink):
    module = api()
    path = tmp_path / SOURCE
    path.parent.mkdir(parents=True)
    if symlink:
        other = tmp_path / "generated.json"
        other.write_bytes(b"{}")
        path.symlink_to(other)
    else:
        path.write_bytes(b"{}")
    from leaflab.app.tomato_review import TomatoReviewError
    with pytest.raises(TomatoReviewError) as caught:
        module.read_saved_trials(tmp_path)
    assert caught.value.status == 503


@pytest.mark.parametrize("mutation", [
    lambda v: v["sources"][0].update(caseId="E99"),
    lambda v: v["attempts"].pop(),
    lambda v: v["attempts"][1].update(command=v["attempts"][0]["command"]),
    lambda v: v["attempts"][2].update(baselineCommand=v["attempts"][4]["command"]),
    lambda v: v["attempts"][2].update(region=[180, 180, 441, 400]),
    lambda v: v["attempts"][0]["result"]["demo_result"]["views"].pop(),
    lambda v: v["attempts"][0]["result"]["demo_result"]["model"].update(checkpoint_sha256="0" * 64),
    lambda v: v["attempts"][0]["result"]["demo_result"]["prediction"].update(probabilities=[float("nan"), 0, 1]),
])
def test_projection_binding_rejects_missing_corrupt_or_unsupported_native_evidence(mutation):
    module = api()
    raw = json.loads((ROOT / SOURCE).read_bytes())
    assert len(module._project(raw)["cases"]) == 2
    broken = copy.deepcopy(raw)
    mutation(broken)
    from leaflab.app.tomato_review import TomatoReviewError
    with pytest.raises(TomatoReviewError):
        module._project(broken)
