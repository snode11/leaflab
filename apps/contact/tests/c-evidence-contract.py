"""Member C's immutable CONTACT evidence baseline, not frontend acceptance.

Run explicitly with pytest; the c- prefix distinguishes independent checks.
Only existing small service records are read. No HTTP server or predictor runs.
"""
import builtins
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import socket

import pytest


ROOT = Path(__file__).resolve().parents[3]
REGISTER = "docs/finishing/2026-10-20/evidence-register.json"
CATALOG = "catalog/research-studies.json"
STUDIES = ("tomato_case", "flowers_fixed", "flowers_adaptive")


@pytest.fixture(autouse=True)
def metadata_only(monkeypatch):
    original_import = builtins.__import__

    def admitted_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "torch", "torchvision", "transformers", "open_clip", "numpy", "PIL",
            "openai", "anthropic", "huggingface_hub",
        }, f"Evidence browsing must not import a model/provider runtime: {name}"
        return original_import(name, *args, **kwargs)

    def forbidden_connection(*args, **kwargs):
        raise AssertionError("This evidence baseline must not open any connection")

    monkeypatch.setattr(builtins, "__import__", admitted_import)
    monkeypatch.setattr(socket.socket, "connect", forbidden_connection)
    monkeypatch.setattr(socket, "create_connection", forbidden_connection)


@pytest.fixture
def service():
    from leaflab.studies.completed import CompletedStudiesService

    return CompletedStudiesService(ROOT)


def test_original_register_origin_and_source_receipt_remain_exact(service):
    before = (ROOT / REGISTER).read_bytes()
    envelope = service.read()
    assert envelope["status"] == "complete"
    assert envelope["evidence_kind"] == "retained"
    assert envelope["live_inference"] is False
    assert envelope["pooled_leaderboard"] is False
    assert envelope["register"] == json.loads(before)
    assert envelope["source"] == {
        "path": REGISTER, "bytes": len(before),
        "sha256": hashlib.sha256(before).hexdigest(),
    }
    assert [s["id"] for s in envelope["register"]["studies"]] == list(STUDIES)
    assert (ROOT / REGISTER).read_bytes() == before


def test_tomato_pairing_means_and_source_population_are_not_interchanged(service):
    tomato = service.read()["register"]["studies"][0]
    assert tomato["population"]["images"] == 138
    assert tomato["population"]["source_support"] == {"PlantVillage": 119, "PlantSeg": 19}
    assert [(r["seed"], r["metrics"]["correct"]) for r in tomato["runs"]] == [
        (17, 116), (29, 116), (43, 121), (None, 133),
    ]
    assert tomato["paired_compact_vs_qwen43"] == {
        "both_correct": 119, "both_wrong": 3,
        "compact_only_correct": 14, "qwen43_only_correct": 2,
    }
    assert sum(tomato["paired_compact_vs_qwen43"].values()) == 138
    assert math.isclose(tomato["runs"][2]["metrics"]["macro_recall"], .7947030727917512, abs_tol=1e-15)
    assert math.isclose(tomato["runs"][3]["metrics"]["macro_recall"], .9499210790644281, abs_tol=1e-15)


@pytest.mark.parametrize("population,n,confidence", [
    ("canonical", 6149, .9875), ("exact_sensitivity", 6145, .95),
    ("candidate_sensitivity", 6111, .95),
])
def test_fixed_population_and_interval_roles_travel_together(service, population, n, confidence):
    fixed = service.read()["register"]["studies"][1]
    selected = fixed["populations"][population]
    assert selected["images"] == n
    assert set(selected["arms"]) == {"A", "B", "C", "D"}
    for contrast in selected["contrasts"].values():
        assert contrast["macro_interval"]["confidence"] == confidence
        assert contrast["accuracy_interval"]["confidence"] == .95
    assert selected["contrasts"]["C-D"]["macro_interval"]["bounds"][0] < 0


def test_fixed_harms_are_retained_separately_from_net_and_macro_units(service):
    canonical = service.read()["register"]["studies"][1]["populations"]["canonical"]
    increment = canonical["contrasts"]["C-B"]
    assert increment["seed_photo_totals"] == {
        "corrections": 341, "regressions": 258, "net_correct": 83,
    }
    assert math.isclose(increment["mean_macro_difference"], .00475621429477809, abs_tol=1e-15)
    assert math.isclose(increment["mean_accuracy_difference"], 83 / (3 * 6149), abs_tol=1e-15)
    assert canonical["contrasts"]["C-D"]["macro_interval"]["bounds"] == [
        -.0006920594050758145, .004194140543081934,
    ]


def test_completed_adaptive_negative_gates_and_all_nine_brackets_survive(service):
    adaptive = service.read()["register"]["studies"][2]
    assert len(adaptive["runs"]) == 12
    assert len(adaptive["continuations"]) == 3
    assert adaptive["arms"]["N"]["condition"] == "nested"
    gates = adaptive["gates"]
    assert gates["all_hurdles_passed"] is False
    assert [(s["qualifying"], s["episodes"]) for s in gates["measurement"]["stages"]] == [
        (1, 756), (0, 1020), (0, 1020),
    ]
    assert gates["selection"]["contrasts"]["additive"]["passed"] is True
    assert gates["selection"]["contrasts"]["cubic"]["passed"] is False
    assert gates["selection"]["passed"] is False
    assert all(not c["passed"] for c in gates["fixed_recognition"].values())
    assert all(not c["passed"] for c in gates["cost_recognition"].values())
    matches = [m for run in adaptive["continuations"] for m in run["matched"].values()]
    assert len(matches) == 9
    assert all(m["random_cost"] <= m["budget"] < m["next_cost"] for m in matches)


def test_bridge_is_separate_new_and_reused_work_with_distinct_interval_family(service):
    envelope = service.read()
    assert len(envelope["register"]["studies"]) == 3
    bridge = envelope["supplements"]["flowers_adaptive_bridge"]
    assert bridge["status"] == "complete"
    assert (bridge["new_fits"], bridge["reused_endpoints"], bridge["sample_count"]) == (6, 12, 1020)
    assert len(bridge["contrasts"]) == 9
    assert [c["role"] for c in bridge["contrasts"]].count("primary") == 2
    assert bridge["contrasts"][0]["macro_recall_delta_pp"]["primary975"] == [
        -2.941176470588235, -1.0784313725490193,
    ]
    extra = bridge["contrasts"][8]["macro_recall_delta_pp"]
    assert math.isclose(extra["point"], .065359477124183, abs_tol=1e-15)
    assert extra["nominal95"][0] < 0 < extra["nominal95"][1]


@pytest.mark.parametrize("selection", ["all", *STUDIES])
def test_full_export_keeps_every_seed_population_and_only_its_admitted_supplement(service, selection):
    status, raw, mime, _ = service.handle("GET", "/api/completed-studies/export", {
        "study": selection, "format": "json",
    }, None)
    assert status == 200 and mime == "application/json"
    exported = json.loads(raw)
    expected = json.loads((ROOT / REGISTER).read_bytes())["studies"]
    if selection != "all":
        expected = [s for s in expected if s["id"] == selection]
    assert exported["register"]["studies"] == expected
    assert bool(exported["supplements"]) is (selection in {"all", "flowers_adaptive"})
    csv_raw = service.handle("GET", "/api/completed-studies/export", {
        "study": selection, "format": "csv",
    }, None)[1]
    rows = list(csv.DictReader(io.StringIO(csv_raw.decode())))
    assert {r["study_id"] for r in rows if r["study_id"]} == {s["id"] for s in expected}
    assert all(r["row_type"] == "provenance" for r in rows if not r["study_id"])
    if selection in {"all", "flowers_fixed"}:
        assert any("exact_sensitivity" in r["field_path"] for r in rows)
        assert any("candidate_sensitivity" in r["field_path"] for r in rows)
    if selection in {"all", "flowers_adaptive"}:
        assert any(r["confidence"] == "0.975" and r["unit"] == "percentage_points" for r in rows)


def test_optional_bridge_unavailable_does_not_erase_original_adaptive_record():
    from leaflab.studies.completed import CompletedStudiesService

    class UnavailableBridge:
        def read(self):
            return {"status": "unavailable", "reason": "Generated missing-supplement condition"}

    envelope = CompletedStudiesService(ROOT, bridge=UnavailableBridge()).read()
    assert envelope["supplements"]["flowers_adaptive_bridge"]["status"] == "unavailable"
    assert envelope["register"] == json.loads((ROOT / REGISTER).read_bytes())
    assert envelope["register"]["studies"][2]["gates"]["all_hurdles_passed"] is False


@pytest.mark.parametrize("fmt", ["json", "csv"])
def test_catalog_export_retains_all_38_stages_including_text_only_and_failed_records(fmt):
    from leaflab.studies.catalog import ResearchCatalogService

    service = ResearchCatalogService(ROOT)
    source = json.loads((ROOT / CATALOG).read_bytes())
    envelope = service.read()
    assert envelope["studies"] == source["studies"]
    assert len(envelope["studies"]) == 38
    assert envelope["pooled_leaderboard"] is False
    assert Counter(s["status"] for s in envelope["studies"]) == {
        "completed_descriptive": 11, "completed_negative": 16, "completed_mixed": 4,
        "completed_positive": 4, "failed_attempt": 2, "resolved": 1,
    }
    raw = service.handle("GET", "/api/research-catalog/export", {"format": fmt}, None)[1]
    if fmt == "json":
        assert json.loads(raw)["studies"] == source["studies"]
    else:
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        assert {r["study_id"] for r in rows} == {s["id"] for s in source["studies"]}


@pytest.mark.parametrize("query", [
    {"study": "flowers_fixed", "format": "json", "population": "canonical"},
    {"study": "flowers_fixed", "format": "json", "contrast": "c-b"},
    {"study": "../private", "format": "json"},
    {"study": "flowers_fixed", "format": "html"},
])
def test_display_selectors_and_arbitrary_paths_do_not_narrow_or_retarget_export(service, query):
    from leaflab.studies.completed import CompletedStudiesError

    with pytest.raises(CompletedStudiesError) as caught:
        service.handle("GET", "/api/completed-studies/export", query, None)
    assert caught.value.status == 400
