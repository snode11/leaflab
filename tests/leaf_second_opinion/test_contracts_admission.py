import dataclasses
import json

import pytest

from experiments.leaf_second_opinion.admission import admit_metadata, expected_keys
from experiments.leaf_second_opinion.contracts import (
    AttemptKey, CollectionError, Limits, canonical_bytes, decode_json, historical_profile,
)


def test_fixed_production_grid(admitted):
    keys = expected_keys(admitted, purpose="production")
    assert len(keys) == len(set(keys)) == 6380
    assert sum(k.model == "qwen" for k in keys) == 580
    assert all(k.view == "original" for k in keys if k.model == "qwen")
    assert len(expected_keys(admitted, purpose="cold")) == 9
    assert len({i.group_id for i in admitted.source_items}) == 452
    assert tuple(sum(i.fold == f for i in admitted.source_items) for f in range(3)) == (197, 193, 190)
    with pytest.raises(dataclasses.FrozenInstanceError):
        admitted.synthetic = False


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "source", "split", "labels", "group"])
def test_authority_changes_refused(metadata, mutation):
    source = json.loads(metadata["source"].read_text())
    if mutation == "missing":
        source["items"].pop(0)
    elif mutation == "duplicate":
        source["items"][1] = source["items"][0]
    elif mutation == "source":
        source["items"][0]["dataset_id"] = "rachin"
    elif mutation == "split":
        source["items"][0]["split"] = "test"
    elif mutation == "labels":
        source["labels"].reverse()
    else:
        source["items"][197]["group_id"] = source["items"][0]["group_id"]
    metadata["source"].write_text(json.dumps(source))
    with pytest.raises(CollectionError):
        admit_metadata(metadata["source"], metadata["compact_receipts"],
                       metadata["dino_receipts"], historical_profile(), synthetic=True)


@pytest.mark.parametrize("field,value", [("fold", None), ("seed", True), ("complete", False),
                                       ("checkpoint_sha256", "wrong")])
def test_fold_receipt_changes_refused(metadata, field, value):
    path = metadata["compact_receipts"][0]
    receipt = json.loads(path.read_text())
    receipt[field] = value
    path.write_text(json.dumps(receipt))
    with pytest.raises(CollectionError):
        admit_metadata(metadata["source"], metadata["compact_receipts"],
                       metadata["dino_receipts"], historical_profile(), synthetic=True)


def test_fabricated_real_is_not_self_authenticating(metadata):
    for path in (metadata["source"], *metadata["compact_receipts"], *metadata["dino_receipts"]):
        value = json.loads(path.read_text())
        value["synthetic"] = False
        path.write_text(json.dumps(value))
    with pytest.raises(CollectionError, match="external"):
        admit_metadata(metadata["source"], metadata["compact_receipts"],
                       metadata["dino_receipts"], historical_profile(), synthetic=False)


def test_profile_drift_refused(metadata):
    profile = historical_profile()
    profile["precision"] = "float16"
    with pytest.raises(CollectionError):
        admit_metadata(metadata["source"], metadata["compact_receipts"],
                       metadata["dino_receipts"], profile, synthetic=True)


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b'\xff'])
def test_json_fail_closed(raw):
    with pytest.raises(CollectionError):
        decode_json(raw)


def test_exact_keys_and_limits():
    with pytest.raises(CollectionError):
        AttemptKey("production", "qwen", "generated", True, "original")
    with pytest.raises(CollectionError):
        AttemptKey("production", "qwen", "generated", 0, "darker")
    with pytest.raises(CollectionError):
        Limits(attempts=6390)
    assert canonical_bytes({"z": 1, "a": 2}) == b'{"a":2,"z":1}\n'


def test_real_admission_requires_independent_prepared_anchor(metadata, monkeypatch):
    import experiments.leaf_second_opinion.admission as module
    # Only replace outer file pins to reach the separately required anchor gate.
    import hashlib
    for path in (metadata["source"], *metadata["compact_receipts"], *metadata["dino_receipts"]):
        value = json.loads(path.read_text())
        value["synthetic"] = False
        path.write_text(json.dumps(value))
    monkeypatch.setattr(module, "REAL_SOURCE", hashlib.sha256(metadata["source"].read_bytes()).hexdigest())
    monkeypatch.setattr(module, "REAL_RECEIPTS", tuple(hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (*metadata["compact_receipts"], *metadata["dino_receipts"])))
    with pytest.raises(CollectionError, match="prepared"):
        admit_metadata(metadata["source"], metadata["compact_receipts"],
                       metadata["dino_receipts"], historical_profile(), synthetic=False)


def test_real_schema_dino_producer_mapping(metadata, monkeypatch, tmp_path):
    import experiments.leaf_second_opinion.admission as module
    from experiments.leaf_second_opinion.contracts import sha
    source = json.loads(metadata["source"].read_text())
    source["synthetic"] = False
    metadata["source"].write_text(json.dumps(source))
    states = []
    for model in ("compact", "dino"):
        for fold, path in enumerate(metadata[model+"_receipts"]):
            value = json.loads(path.read_text())
            states.append(value["checkpoint_sha256"])
            value["arm"] = "cross_source" if model == "compact" else "B"
            value["synthetic"] = False
            if model == "compact":
                value["model_seed"] = value["seed"]
                value["selected_checkpoint_sha256"] = value["checkpoint_sha256"]
                value["code_sha256s"] = value["producer_sha256s"]
            else:
                value["base_seed"] = 20260926
                value["actual_seed"] = value["seed"]
                value["outputs"] = {"adapted.pt": value["checkpoint_sha256"]}
                value["producer_sha256"] = value["producer_sha256s"]
            path.write_text(json.dumps(value))
    authority = dict(records=[dict(i, fold=int(i["image_id"].split("-")[1])) for i in metadata["items"]])
    prepared = tmp_path/"prepared.json"
    prepared.write_text(json.dumps({"authority": authority}))
    monkeypatch.setattr(module, "REAL_SOURCE", sha(metadata["source"].read_bytes()))
    monkeypatch.setattr(module, "REAL_RECEIPTS", tuple(sha(p.read_bytes())
        for p in (*metadata["compact_receipts"], *metadata["dino_receipts"])))
    monkeypatch.setattr(module, "REAL_CHECKPOINTS", tuple(states))
    monkeypatch.setattr(module, "REAL_PREPARED", sha(prepared.read_bytes()))
    monkeypatch.setattr(module, "REAL_AUTHORITY", sha(canonical_bytes(authority).rstrip(b"\n")))
    admission = admit_metadata(metadata["source"], metadata["compact_receipts"],
        metadata["dino_receipts"], historical_profile(), synthetic=False, prepared=prepared)
    assert len(admission.source_items) == 580
    assert admission.synthetic is False
