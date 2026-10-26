"""Independent joint-workspace contracts: retained metadata only, no model/I/O service."""
import builtins
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[3]
AUDIT = "outputs/leaf_recognition/shared_error_audit_20261014/"
LABELS = ("early_blight", "late_blight", "leaf_mold")
PIN = "63240fed6bec368d80a6a69453a91a86e82cd6f527b16418e6ecee6369fa3f9e"


@pytest.fixture(autouse=True)
def metadata_only(monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "torch", "torchvision", "transformers", "open_clip", "PIL", "numpy",
            "openai", "anthropic", "huggingface_hub",
        }, f"Unexpected model/image/provider import: {name}"
        return original(name, *args, **kwargs)

    def no_connection(*args, **kwargs):
        raise AssertionError("Acceptance metadata checks must not connect")

    monkeypatch.setattr(builtins, "__import__", guarded)
    monkeypatch.setattr(socket.socket, "connect", no_connection)
    monkeypatch.setattr(socket, "create_connection", no_connection)


@pytest.fixture
def canonical():
    raw = (ROOT / AUDIT / "coverage.csv").read_bytes()
    assert len(raw) == 47558 and hashlib.sha256(raw).hexdigest() == PIN
    rows = sorted(csv.DictReader(io.StringIO(raw.decode(), newline="")), key=lambda row: row["image_id"])
    assert len(rows) == len({row["image_id"] for row in rows}) == 138
    return rows


@pytest.fixture
def details():
    from leaflab.studies.contact_details import ContactDetailsService
    return ContactDetailsService(ROOT).handle("GET", "/api/contact-details", {}, None)[1]


def test_projection_is_lossless_for_every_canonical_record(canonical, details):
    audit = details["tomato"]["audit"]
    assert audit is not None, "New record projection is unavailable; aggregate is not a substitute"
    assert audit["schema"] == "leaflab_tomato_records_v1"
    assert audit["status"] == "complete" and audit["population"] == "exposed_development"
    assert audit["images"] == 138 and audit["canonical_labels"] == list(LABELS)
    assert audit["source"] == {"path": AUDIT + "coverage.csv", "bytes": 47558, "sha256": PIN}
    assert len(audit["records"]) == 138
    for index, (saved, projected) in enumerate(zip(canonical, audit["records"]), 1):
        expected_predictions = {key: saved[key] for key in ("qwen17", "qwen29", "qwen43")}
        expected_predictions.update(compact=saved["compact_prediction"], dino=None)
        assert projected["id"] == saved["image_id"]
        assert projected["alias"] == f"T{index:03}"
        assert projected["reference"] == saved["disease"]
        assert projected["source"] == {"plantvillage": "PlantVillage", "plantseg": "PlantSeg"}[saved["source"]]
        assert projected["predictions"] == expected_predictions
        assert projected["qwen_role"] == saved["qwen_role"]
        assert projected["compact_status"] == "different_input_condition"
        assert projected["dino_status"] == "missing_record"
        for key in ("original_sha256", "prepared_sha256"):
            assert projected[key] == saved[key]
        assert type(projected["shared_error"]) is bool
        assert projected["shared_error"] is (saved["shared_error"] == "True")
        assert projected["overlap"] == {key: saved[key] == "True" for key in (
            "compact_fit_image", "compact_fit_group", "reference_bank_image")}
        assert all(type(flag) is bool for flag in projected["overlap"].values())
        assert not set(projected).intersection({"url", "image_url", "path", "filename", "probabilities", "views"})


@pytest.mark.parametrize("field,value,expected", [
    (None, None, (138, 119, 14, 2, 3)),
    ("reference", "early_blight", (14, 10, 4, 0, 0)),
    ("reference", "late_blight", (101, 94, 5, 0, 2)),
    ("reference", "leaf_mold", (23, 15, 5, 2, 1)),
    ("source", "PlantVillage", (119, 107, 11, 0, 1)),
    ("source", "PlantSeg", (19, 12, 3, 2, 2)),
])
def test_every_outcome_scope_is_derived_from_reference_not_marginals(details, field, value, expected):
    rows = [row for row in details["tomato"]["audit"]["records"] if field is None or row[field] == value]
    actual = Counter()
    for row in rows:
        compact = row["predictions"]["compact"] == row["reference"]
        qwen = row["predictions"]["qwen43"] == row["reference"]
        outcome = {(True, True): "both-correct", (True, False): "compact-only",
                   (False, True): "qwen-only", (False, False): "both-wrong"}[(compact, qwen)]
        assert row["outcome"] == outcome
        actual[outcome] += 1
    assert (len(rows), *(actual[key] for key in ("both-correct", "compact-only", "qwen-only", "both-wrong"))) == expected


def test_confusion_seed_and_shared_error_authority_are_independently_reconciled(canonical, details):
    verification = json.loads((ROOT / AUDIT / "verification.json").read_bytes())
    records = details["tomato"]["audit"]["records"]
    for key, column in (("17", "qwen17"), ("29", "qwen29"), ("43", "qwen43"), ("compact", "compact_prediction")):
        expected = [[sum(row["disease"] == truth and row[column] == prediction for row in canonical)
                     for prediction in LABELS] for truth in LABELS]
        model = "compact" if key == "compact" else "qwen" + key
        actual = [[sum(row["reference"] == truth and row["predictions"][model] == prediction for row in records)
                   for prediction in LABELS] for truth in LABELS]
        assert actual == expected == verification["model_counts"][key]["confusion_truth_rows_prediction_columns"]
    shared = [row for row in records if all(row["predictions"][key] != row["reference"] for key in ("qwen17", "qwen29", "qwen43"))]
    assert len(shared) == sum(row["shared_error"] for row in records) == 16
    assert sum(row["predictions"]["compact"] == row["reference"] for row in shared) == 13
    assert details["tomato"]["dino"]["available"] == 0
    assert details["tomato"]["dino"]["correct"] is None
    assert details["tomato"]["dino"]["accuracy"] is None
    assert [(row["id"], row["images"], row["qwen43_correct"], row["compact_correct"])
            for row in details["tomato"]["sources"]] == [("PlantVillage", 119, 107, 118), ("PlantSeg", 19, 14, 15)]


def test_unavailable_record_source_preserves_aggregate_and_never_zero_fills(monkeypatch):
    import leaflab.studies.contact_details as module
    original = module.read_bytes

    def unavailable(path, *args, **kwargs):
        if path.name == "coverage.csv":
            raise OSError("Synthetic missing source")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(module, "read_bytes", unavailable)
    tomato = module.ContactDetailsService(ROOT).read()["tomato"]
    assert tomato["audit"] is None and tomato["sources"] == []
    assert tomato["images"] == 138
    assert sum(row["compact_correct"] for row in tomato["classes"]) == 133
    assert sum(row["qwen43_correct"] for row in tomato["classes"]) == 121


@pytest.mark.parametrize("catalog,fmt,expected", [
    (False, "json", "9704ed402a527a91bd0f3d3610bcffeef7ac90b69e9e9071143d95fd4fa4bfec"),
    (False, "csv", "3e11f0dc26c99e536e96ff97ee2af0d5244a4dbc270f3f0a53162174a64bde6f"),
    (True, "json", "bd04fc1800341afe544d8a5f6953a71518064398bb965ef4e358a89c75811b24"),
    (True, "csv", "2a1e347afd4831338ab4171004ee0b1969c869819c7c1ec2e8c74481c5c183bd"),
])
def test_existing_complete_export_bytes_remain_identical(catalog, fmt, expected):
    from leaflab.studies.catalog import ResearchCatalogService
    from leaflab.studies.completed import CompletedStudiesService
    service = ResearchCatalogService(ROOT) if catalog else CompletedStudiesService(ROOT)
    path = "/api/research-catalog/export" if catalog else "/api/completed-studies/export"
    status, raw, _, _ = service.handle("GET", path, {"format": fmt}, None)
    assert status == 200 and hashlib.sha256(raw).hexdigest() == expected
    if not catalog and fmt == "json":
        study = json.loads(raw)["register"]["studies"][0]
        assert study["id"] == "tomato_case" and study["runs"][3]["seed"] is None
