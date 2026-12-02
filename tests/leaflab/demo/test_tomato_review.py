"""Read-only presentation of retained Tomato evidence; no native inference."""
import builtins
import csv
import hashlib
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile

import pytest

ROOT = Path(__file__).resolve().parents[3]


def api():
    name = "leaflab.app.tomato_review"
    assert importlib.util.find_spec(name), "The saved Tomato review adapter is missing"
    return importlib.import_module(name)


def test_saved_diagnostic_and_historical_photos_are_separate_and_exact(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in {"torch", "torchvision", "transformers", "numpy", "PIL"}
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    data = api().TomatoReviewService(ROOT).read()
    assert data["schema"] == "leaflab_tomato_review_v1"
    assert data["status"] == "complete" and data["live_inference"] is False
    assert data["origin"] == "saved"
    assert data["historical"]["population"] == 138
    photos = data["historical"]["photos"]
    assert len(photos) == 10 and len({x["image_id"] for x in photos}) == 10
    e01 = next(x for x in photos if x["case_id"] == "E01")
    assert e01["alias"] == "T007"
    assert e01["reference"] == "late_blight" and e01["compact"] == "early_blight"
    assert e01["probabilities"][0] == 0.9821587800979614
    diagnostic = data["public_diagnostic"]
    assert diagnostic["summary"]["photos"] == 10
    assert diagnostic["summary"]["groups"] == 7
    assert diagnostic["summary"]["by_class"]["late_blight"] == dict(n=7, correct=4)
    assert diagnostic["reference_tiers"][0]["by_class"]["late_blight"] == dict(n=6, correct=4)
    assert diagnostic["class_order"] == ["early_blight", "late_blight", "leaf_mold"]
    rows = [json.loads(line) for line in (ROOT / api().PUBLIC / "run-direct/predictions.jsonl").read_text().splitlines()]
    assert [c["id"] for c in diagnostic["cases"]] == [r["id"] for r in rows]
    for case, row in zip(diagnostic["cases"], rows):
        assert case["probabilities"] == row["probabilities"]
        assert case["reference"] == row["label"]
        assert case["predicted_label"] == row["predicted_label"]
        assert case["sha256"] == row["input_sha256"]
        assert case["correct"] == row["correct"]
    assert "not representative" in " ".join(diagnostic["limitations"])
    assert str(ROOT) not in json.dumps(data)


def test_all_retained_photo_bytes_have_exact_hashes_without_extraction():
    service = api().TomatoReviewService(ROOT)
    data = service.read()
    for item in data["historical"]["photos"] + data["public_diagnostic"]["cases"]:
        status, raw, mime, _ = service.handle("GET", item["image_url"], {}, None)
        assert status == 200 and mime == "image/jpeg"
        assert len(raw) == item["bytes"]
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]


@pytest.mark.parametrize("path", [
    "outputs/tomato_unseen/20261024/cohort.json",
    "outputs/tomato_unseen/20261024/run-direct/predictions.jsonl",
    "outputs/leaf_recognition/compact_case_assessment_20261015/selection.json",
])
def test_modified_source_is_refused_without_a_fallback(tmp_path, path):
    module = api()
    for relative in module.SOURCE_PINS:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())
    file = tmp_path / path
    file.write_bytes(file.read_bytes() + b"changed")
    with pytest.raises(module.TomatoReviewError) as error:
        module.TomatoReviewService(tmp_path).read()
    assert error.value.status == 503


@pytest.mark.parametrize("method,path,query,body,status", [
    ("POST", "/api/tomato-review", {}, {}, 405),
    ("GET", "/api/tomato-review", {"path": "/private"}, None, 400),
    ("GET", "/api/tomato-review", {}, {}, 400),
    ("GET", "/api/tomato-review/historical/T002.jpg", {}, None, 404),
    ("GET", "/api/tomato-review/historical/../T007.jpg", {}, None, 404),
    ("GET", "/api/tomato-review/public/unknown/image", {}, None, 404),
    ("GET", "/api/tomato-review/export", {"format": "html"}, None, 400),
])
def test_read_only_allowlisted_routes(method, path, query, body, status):
    module = api()
    with pytest.raises(module.TomatoReviewError) as error:
        module.TomatoReviewService(ROOT).handle(method, path, query, body)
    assert error.value.status == status


def test_exports_are_the_original_saved_scores_not_a_new_prediction():
    service = api().TomatoReviewService(ROOT)
    status, raw, mime, _ = service.handle("GET", "/api/tomato-review/export", {"format": "csv"}, None)
    assert status == 200 and mime.startswith("text/csv")
    assert raw == (ROOT / api().PUBLIC / "run-direct/scores.csv").read_bytes()
    status, value, _, _ = service.handle("GET", "/api/tomato-review/export", {"format": "json"}, None)
    assert status == 200 and value["live_inference"] is False
    assert len(value["public_diagnostic"]["cases"]) == 10


def test_tomato_review_http_auth_and_no_job_submission(tmp_path):
    from test_app_server import running, request, login
    with running(tmp_path) as (server, _):
        server.tomato_review_service = api().TomatoReviewService(ROOT)
        assert request(server, "/api/tomato-review")[0] == 401
        cookie = login(server)
        assert request(server, "/api/tomato-review", cookie=cookie)[0] == 200
        assert request(server, "/api/tomato-review", "POST", {}, cookie=cookie)[0] == 405
        assert request(server, "/api/tomato-review/historical/T007.jpg", cookie=cookie)[0] == 200
        assert request(server, "/api/tomato-review", cookie=cookie, host="evil.example")[0] == 403


@pytest.fixture
def historical_sidecar_fixture(tmp_path, monkeypatch):
    """Generated metadata/bytes only; never open the canonical image archive."""
    module = api()
    payload = b"\xff\xd8\xffgenerated-test-jpeg"
    digest = hashlib.sha256(payload).hexdigest()
    cases = [dict(image_id=f"generated-{n:03}", case=f"E{n:02}", label="late_blight",
                  compact=dict(prediction="early_blight", probabilities=[1, 0, 0]),
                  qwen_predictions={"43": "late_blight"}, source="plantseg",
                  original=dict(archive=Path(module.HIST_ARCHIVE).name,
                                member=f"assets/generated/{n:03}.jpg", bytes=len(payload), sha256=digest))
             for n in range(1, 11)]
    coverage = io.StringIO()
    writer = csv.DictWriter(coverage, fieldnames=["image_id", "original_sha256", "disease", "compact_prediction", "qwen43"])
    writer.writeheader()
    for n in range(1, 139):
        writer.writerow(dict(image_id=f"generated-{n:03}", original_sha256=digest,
                             disease="late_blight", compact_prediction="early_blight", qwen43="late_blight"))
    generated = {module.HISTORY: json.dumps(dict(cases=cases)).encode(), module.COVERAGE: coverage.getvalue().encode()}
    pins = dict(module.SOURCE_PINS)
    for relative, raw in generated.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        pins[relative] = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(module, "SOURCE_PINS", pins)
    return module, module.TomatoReviewService(tmp_path), payload, cases


def generated_historical_archive(root, module, payload, cases):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for case in cases:
            info = tarfile.TarInfo(case["original"]["member"])
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
    path = root / module.HIST_ARCHIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buffer.getvalue())


def test_historical_sidecar_prefers_all_ten_exact_files_without_archive(historical_sidecar_fixture, tmp_path):
    module, service, payload, _ = historical_sidecar_fixture
    for n in range(1, 11):
        alias = f"T{n:03}"
        path = tmp_path / "outputs/team_demo/historical" / (alias + ".jpg")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        status, raw, mime, _ = service.handle("GET", f"/api/tomato-review/historical/{alias}.jpg", {}, None)
        assert (status, raw, mime) == (200, payload, "image/jpeg")
    assert not (tmp_path / module.HIST_ARCHIVE).exists()


def test_historical_sidecar_absent_uses_original_archive(historical_sidecar_fixture, tmp_path):
    module, service, payload, cases = historical_sidecar_fixture
    generated_historical_archive(tmp_path, module, payload, cases)
    assert service.handle("GET", "/api/tomato-review/historical/T007.jpg", {}, None)[1] == payload


@pytest.mark.parametrize("kind", ["corrupt", "wrong-size", "symlink", "dangling", "directory", "fifo"])
def test_historical_sidecar_present_invalid_refuses_archive_fallback(historical_sidecar_fixture, tmp_path, kind):
    module, service, payload, cases = historical_sidecar_fixture
    generated_historical_archive(tmp_path, module, payload, cases)
    path = tmp_path / "outputs/team_demo/historical/T007.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "corrupt":
        path.write_bytes(payload[:-1] + b"X")
    elif kind == "wrong-size":
        path.write_bytes(payload + b"X")
    elif kind in ("symlink", "dangling"):
        target = tmp_path / "linked.jpg"
        if kind == "symlink":
            target.write_bytes(payload)
        path.symlink_to(target)
    elif kind == "directory":
        path.mkdir()
    else:
        os.mkfifo(path)
    with pytest.raises(module.TomatoReviewError) as caught:
        service.handle("GET", "/api/tomato-review/historical/T007.jpg", {}, None)
    assert caught.value.status == 503


def test_historical_sidecar_never_bypasses_pinned_metadata(historical_sidecar_fixture, tmp_path):
    module, service, payload, _ = historical_sidecar_fixture
    path = tmp_path / "outputs/team_demo/historical/T007.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    (tmp_path / module.HISTORY).write_bytes(b"{}")
    with pytest.raises(module.TomatoReviewError):
        service.handle("GET", "/api/tomato-review/historical/T007.jpg", {}, None)
