"""Saved-ID projection only; no model, image decode or native execution."""
import copy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]


def module():
    assert importlib.util.find_spec("leaflab.studies.teaching_cases") is not None, "Source-bound final-test case projection is missing"
    return importlib.import_module("leaflab.studies.teaching_cases")


def service():
    return module().TeachingCasesService(ROOT)


def read(query=None, path="/api/teaching-cases"):
    return service().handle("GET", path, query or {}, None)[1]


def test_all_four_source_bound_contrasts_keep_harms_and_record_grain():
    expected = {"b-a": (1182, 417), "c-a": (1215, 367), "c-b": (341, 258), "c-d": (125, 116)}
    for contrast, (corrections, regressions) in expected.items():
        value = read({"contrast": contrast})
        assert value["schema"] == "leaflab_teaching_cases_v1"
        assert value["origin"] == "saved" and value["live_inference"] is False
        assert value["population"] == dict(id="canonical", photographs=6149, seeds=[17, 29, 43], classes=102, paired_records=18447)
        assert value["counts"] == dict(corrections=corrections, regressions=regressions, net=corrections-regressions)
        assert value["total_selected"] == corrections
        assert len(value["records"]) == 25
        assert value["sources"][0]["sha256"] == "2e47c848a766c311197eac262d7afdc2e9959478452ec9b975cd0300af6825d2"


def test_regression_rows_are_exact_ids_not_invented_predictions_or_photos():
    value = read({"contrast": "b-a", "outcome": "regression", "seed": "17"})
    assert value["total_selected"] == 146
    row = value["records"][0]
    assert row["image_id"] == 4 and row["seed"] == 17
    assert row["id"] == "b-a:17:4"
    assert row["reference_match"] == dict(baseline=True, candidate=False)
    assert row["image_status"] == "not_attached"
    assert 0 <= row["reference_class"] < 102 and row["reference_name"]
    assert "prediction" not in row and "image_url" not in row


def test_pagination_and_seed_filter_do_not_change_full_paired_counts():
    first = read({"contrast": "c-b", "seed": "29"})
    second = read({"contrast": "c-b", "seed": "29", "page": "1"})
    assert first["counts"] == second["counts"] == dict(corrections=341, regressions=258, net=83)
    assert first["total_selected"] == second["total_selected"]
    assert {r["id"] for r in first["records"]}.isdisjoint(r["id"] for r in second["records"])
    assert all(row["seed"] == 29 for row in first["records"]+second["records"])
    assert first["selection"] == dict(contrast="c-b", outcome="correction", seed="29", page=0)


@pytest.mark.parametrize("query", [{"contrast":"a-b"}, {"outcome":"winner"}, {"seed":"mean"}, {"page":"-1"}, {"page":"01"}, {"class_id":"5"}, {"population":"exact"}, {"path":"/tmp/labels.json"}])
def test_unknown_or_ambiguous_selection_is_not_silently_coerced(query):
    with pytest.raises(module().TeachingCasesError) as error:
        read(query)
    assert error.value.status == 400


def test_projection_refuses_duplicate_labels_inconsistent_ids_and_counts():
    m = module()
    canonical = json.loads((ROOT/m.SOURCES[0]["path"]).read_bytes())
    labels = json.loads((ROOT/m.SOURCES[1]["path"]).read_bytes())
    for mutation in ("duplicate", "count", "membership"):
        c, l = copy.deepcopy(canonical), copy.deepcopy(labels)
        if mutation == "duplicate": l["rows"][1]["image_id"] = l["rows"][0]["image_id"]
        elif mutation == "count": c["metrics"]["contrasts"]["B-A"]["seeds"][0]["corrections"] += 1
        else: c["metrics"]["contrasts"]["B-A"]["seeds"][0]["regression_ids"][0] = c["metrics"]["contrasts"]["B-A"]["seeds"][0]["correction_ids"][0]
        with pytest.raises(ValueError): m.project_pairs(c, l)


def test_export_contains_complete_filtered_rows_not_just_the_displayed_page():
    status, raw, mime, extra = service().handle("GET", "/api/teaching-cases/export", {"contrast":"b-a","outcome":"regression","seed":"17"}, None)
    assert status == 200 and mime == "application/json"
    assert len(raw["records"]) == raw["total_selected"] == 146
    assert raw["export_scope"] == "all_matching_seed_photograph_records"
    assert "attachment" in extra["Content-Disposition"]


def test_get_only_missing_sources_and_no_body_refuse_without_fallback(tmp_path):
    m = module()
    with pytest.raises(m.TeachingCasesError) as missing:
        m.TeachingCasesService(tmp_path).handle("GET", "/api/teaching-cases", {}, None)
    assert missing.value.status == 503
    for method, path, body, code in (("POST", "/api/teaching-cases", {}, 405), ("GET", "/api/teaching-cases/unknown", None, 404), ("GET", "/api/teaching-cases", {}, 400)):
        with pytest.raises(m.TeachingCasesError) as error:
            service().handle(method, path, {}, body)
        assert error.value.status == code


def test_teaching_cases_http_auth_origin_and_read_only(tmp_path):
    from test_app_server import running, request, login
    with running(tmp_path) as (server, _):
        server.teaching_cases_service = service()
        assert request(server, "/api/teaching-cases")[0] == 401
        cookie = login(server)
        status, _, raw = request(server, "/api/teaching-cases?contrast=c-d&outcome=regression", cookie=cookie)
        assert status == 200
        assert json.loads(raw)["total_selected"] == 116
        assert request(server, "/api/teaching-cases", "POST", {}, cookie=cookie)[0] == 405
        assert request(server, "/api/teaching-cases", cookie=cookie, host="evil.example")[0] == 403
        assert server.demo_service is None
