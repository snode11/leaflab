"""Generated image-route contracts only; no model, real image or network use."""
import copy
import hashlib
import importlib
import importlib.util

import pytest


def module():
    assert importlib.util.find_spec("leaflab.app.field_guide_assets"), "Missing bounded Field Guide catalogue service"
    return importlib.import_module("leaflab.app.field_guide_assets")


def generated(root):
    from leaflab.demo.assets import FLOWER_NAMES, TOMATO_NAMES
    raw = b"\xff\xd8\xffgenerated-only-not-a-scientific-image\xff\xd9"
    (root / "example.jpg").write_bytes(raw)
    image = dict(path="example.jpg", sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), mime="image/jpeg")
    tasks = []
    for task, names in (("tomato", TOMATO_NAMES), ("flowers", FLOWER_NAMES)):
        tasks.append(dict(task_id=task, display_name=task.title(), class_names=list(names),
            examples=[dict(id=task+"-example", title="Generated contract example", image_id="query",
                sha256=image["sha256"], bytes=len(raw), mime="image/jpeg", width=32, height=32,
                reference=dict(class_id=0, label="class_0" if task=="flowers" else "early_blight",
                    display_name=names[0], tier="dataset_reference", source="Generated fixture"),
                credit="Generated only", rights="Fixture", source_url=None)],
            references=[dict(id=task+"-reference", image_id="reference", class_id=0,
                display_name=names[0], split="train", credit="Generated only", rights="Fixture")],
            scope="Generated contract data", study_path="/"+task))
    return dict(schema="leaflab_field_guide_catalog_v1", default_task_id="tomato", tasks=tasks,
        source_pins={}, limitations=["Generated only"], _images={"query":image,"reference":image}), raw


def service(tmp_path):
    value, raw = generated(tmp_path)
    return module().FieldGuideAssetsService(tmp_path, operator_catalogue=value), value, raw


def test_catalogue_keeps_two_class_maps_and_never_exposes_private_paths(tmp_path):
    svc, source, _ = service(tmp_path)
    before = copy.deepcopy(source)
    status, data, mime, _ = svc.handle("GET", "/api/demo/field-guide/catalog", {}, None)
    assert status == 200 and mime == "application/json"
    assert data["default_task_id"] == "tomato"
    assert [(t["task_id"],len(t["class_names"])) for t in data["tasks"]] == [("tomato",3),("flowers",102)]
    assert "_images" not in data and "example.jpg" not in str(data)
    assert data["tasks"][0]["examples"][0]["image_url"] == "/api/demo/field-guide/images/query"
    assert source == before


def test_only_registered_image_bytes_can_be_read_and_rechecked(tmp_path):
    svc, _, raw = service(tmp_path)
    status, data, mime, _ = svc.handle("GET", "/api/demo/field-guide/images/query", {}, None)
    assert (status,data,mime) == (200,raw,"image/jpeg")
    (tmp_path / "example.jpg").write_bytes(raw.replace(b"only",b"fake"))
    with pytest.raises(module().FieldGuideAssetError):
        svc.handle("GET", "/api/demo/field-guide/images/query", {}, None)


@pytest.mark.parametrize("method,path,query,body", [
    ("POST","/api/demo/field-guide/catalog",{},{}),
    ("GET","/api/demo/field-guide/catalog",{"path":"example.jpg"},None),
    ("GET","/api/demo/field-guide/catalog",{},{}),
    ("GET","/api/demo/field-guide/images/unregistered",{},None),
    ("GET","/api/demo/field-guide/images/../example.jpg",{},None),
])
def test_unsupported_routes_and_parameters_are_refused(tmp_path,method,path,query,body):
    svc, _, _ = service(tmp_path)
    with pytest.raises(module().FieldGuideAssetError):
        svc.handle(method,path,query,body)


def test_registered_symlink_or_escaping_file_is_not_admitted(tmp_path):
    svc, _, _ = service(tmp_path)
    (tmp_path / "linked.jpg").symlink_to(tmp_path / "example.jpg")
    value, _ = generated(tmp_path)
    for name in ("linked.jpg","../example.jpg"):
        value["_images"]["query"]["path"] = name
        with pytest.raises(module().FieldGuideAssetError):
            module().FieldGuideAssetsService(tmp_path,operator_catalogue=value).handle(
                "GET","/api/demo/field-guide/images/query",{},None)


def test_reference_membership_and_class_identity_are_not_invented(tmp_path):
    value, _ = generated(tmp_path)
    for problem in ("split","class"):
        wrong = copy.deepcopy(value)
        reference = wrong["tasks"][1]["references"][0]
        reference["split" if problem=="split" else "class_id"] = "test" if problem=="split" else 102
        with pytest.raises(module().FieldGuideAssetError):
            module().FieldGuideAssetsService(tmp_path,operator_catalogue=wrong).handle(
                "GET","/api/demo/field-guide/catalog",{},None)


def test_catalogue_http_keeps_authentication_and_read_only_asset_boundary(tmp_path):
    from test_app_server import running, request, login
    value, raw = generated(tmp_path)
    with running(tmp_path / "app") as (server, _):
        server.field_guide_assets_service = module().FieldGuideAssetsService(tmp_path,operator_catalogue=value)
        assert request(server,"/api/demo/field-guide/catalog")[0] == 401
        cookie = login(server)
        assert request(server,"/api/demo/field-guide/catalog",cookie=cookie)[0] == 200
        status, headers, body = request(server,"/api/demo/field-guide/images/query",cookie=cookie)
        assert (status,body) == (200,raw) and headers["Content-Type"] == "image/jpeg"
        assert request(server,"/api/demo/field-guide/catalog?path=other",cookie=cookie)[0] == 400
        assert request(server,"/api/demo/field-guide/catalog","POST",{},cookie=cookie)[0] == 405


def test_flower_example_history_comes_from_exact_saved_record_not_a_display_label():
    function = getattr(module(),"selected_flower_outcomes",None)
    assert callable(function), "Missing exact saved-outcome join"
    rows = [dict(image_id=i, seed=17, reference_class=c,
        reference_match=dict(baseline=a,candidate=b)) for i,c,a,b in
        ((74,76,False,True),(254,72,False,True),(4,76,True,False))]
    result = function(rows)
    assert result[4] == dict(contrast="B-A",seed=17,baseline_correct=True,candidate_correct=False)
    rows[0]["reference_class"] = 0
    with pytest.raises(module().FieldGuideAssetError):
        function(rows)
