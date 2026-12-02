from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from experiments.ravd import configs, train


def published_config_digest(paths):
    """Include each job's exact JSON bytes and canonical config SHA256 in filename order."""
    digest = hashlib.sha256()
    for path in sorted(paths):
        raw = path.read_bytes()
        digest.update(raw)
        digest.update(train.config_sha256(json.loads(raw)).encode())
    return digest.hexdigest()


def make_paths(root):
    """A path inventory whose training inputs need not exist on the generating machine."""
    datasets = {}
    for name in ("cub", "aircraft"):
        folder = root / "training inputs" / name
        datasets[name] = {
            "manifest_path": str(folder / "manifest.json"),
            "teacher_global_cache": str(folder / "global.npz"),
            "teacher_view_cache": str(folder / "views.npz"),
            "formal_head_path": str(folder / "head.npz"),
            "weights_dir": str(folder / "weights"),
            "pretrained_state_path": {"mobilenet_v3_small": str(folder / "mobile.pt"),
                                      "resnet18": str(folder / "resnet.pt"),
                                      "mobilenet_v3_large": str(folder / "large.pt"),
                                      "efficientnet_b0": str(folder / "b0.pt")},
            "image_root": str(folder / "images"),
            "teacher_report_path": str(root / f"{name}_teacher_report.json"),
        }
    file = root / "paths.json"
    file.write_text(json.dumps({"schema": "ravd_paths_v1", "datasets": datasets}), encoding="utf-8")
    return file


@pytest.mark.parametrize("dataset,backbone,short,stages", [
    ("cub", "mobilenet_v3_small", "mnv3s", None),
    ("aircraft", "resnet18", "rn18", ["layer4"]),
])
def test_frozen_common_fields_and_selected_input_paths(tmp_path, dataset, backbone, short, stages):
    file = make_paths(tmp_path)
    paths = configs.load_paths(file)
    assert paths == json.loads(file.read_bytes())
    entry = paths["datasets"][dataset]
    base = configs.base_config(paths, dataset, backbone, 29, "B_a0.5", tmp_path / "runs")
    actual = configs.method_config(base, "B", {}, 0.5)
    assert train.validate_config(actual) == {
        "dataset": dataset, "student_backbone": backbone, "trainable_stages": stages,
        "run_name": f"{dataset}_{short}_B_a0.5_s29", "seed": 29, "output_dir": str(tmp_path / "runs"),
        "method": "B", "method_params": {}, "coef_a": 0.5, "coef_b": 0,
        "epochs": 20, "batch_size": 12, "drop_last": False, "lr_head": 1e-3,
        "lr_encoder": 1e-4, "weight_decay": 1e-4, "selection_metric": "macro_recall",
        "pretrained_state_path": entry["pretrained_state_path"][backbone], "weight_table_path": None,
        **{k: entry[k] for k in ("manifest_path", "teacher_global_cache", "teacher_view_cache",
                                 "formal_head_path", "image_root")},
    }
    assert list(tmp_path.iterdir()) == [file]


def test_ten_view_config_sha256(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    paths = configs.load_paths(make_paths(Path(".")))
    base = configs.base_config(paths, "cub", "mobilenet_v3_small", 29, "B_a0.5", "runs")
    cfg = configs.method_config(base, "B", {}, 0.5)
    assert "view_target_logits_path" not in cfg
    assert train.config_sha256(cfg) == "e71aa8e01ab2312a634cf537a493f75ddc7f9ff8df471f7e925f7b6b85a4694d"
    explicit = configs.base_config(paths, "cub", "mobilenet_v3_small", 29, "B_a0.5", "runs",
                                   view_target_logits_path="teacher/oof.npz")
    oof = configs.method_config(explicit, "B", {}, .5)
    assert oof == {**cfg, "view_target_logits_path": "teacher/oof.npz"}
    assert train.config_sha256(oof) != train.config_sha256(cfg)


@pytest.mark.parametrize("backbone", ["mobilenet_v3_small", "resnet18"])
def test_ten_view_geometry_cannot_be_overridden(tmp_path, backbone):
    paths = configs.load_paths(make_paths(tmp_path))
    with pytest.raises(ValueError, match="input_resolution"):
        configs.base_config(paths, "cub", backbone, 17, "A", tmp_path, input_resolution=224)


@pytest.mark.parametrize("backbone,short,resolution,stages", [
    ("mobilenet_v3_large", "mnv3l", 352, 12),
    ("efficientnet_b0", "effb0", 256, 6),
])
def test_single_view_defaults_overrides_and_methods(tmp_path, backbone, short, resolution, stages):
    paths = configs.load_paths(make_paths(tmp_path))
    for method in ("A", "L"):
        base = configs.base_config(paths, "cub", backbone, 17, method, tmp_path)
        cfg = train.validate_config(configs.method_config(base, method, {}, 0))
        assert (cfg["input_resolution"], cfg["trainable_stages"]) == (resolution, stages)
        assert (cfg["run_name"], cfg["method"], cfg["coef_a"]) == (f"cub_{short}_{method}_s17", method, 0)
        assert cfg["pretrained_state_path"] == paths["datasets"]["cub"]["pretrained_state_path"][backbone]
        with pytest.raises(ValueError, match="coef_a"):
            configs.method_config(base, method, {}, 0.25)
    base = configs.base_config(paths, "cub", backbone, 29, "overrides", tmp_path,
                               input_resolution=224, trainable_stages=1)
    cfg = configs.method_config(base, "A", {}, 0)
    assert (cfg["input_resolution"], cfg["trainable_stages"]) == (224, 1)
    with pytest.raises(ValueError, match="single-view method"):
        configs.method_config(base, "B", {}, 0)


def test_paths_retain_spelling_and_allow_one_configured_backbone(tmp_path):
    file = make_paths(tmp_path)
    raw = json.loads(file.read_bytes())
    cub = raw["datasets"]["cub"]
    cub.update(manifest_path="./inputs/../manifest", weights_dir="./weights//tables",
               teacher_report_path=None, pretrained_state_path={"resnet18": "relative/resnet.pt"})
    file.write_text(json.dumps(raw))
    paths = configs.load_paths(file)
    base = configs.base_config(paths, "cub", "resnet18", 43, "W.test-1", "./out/dir")
    for method in ("weighted", "C_w"):
        config = configs.method_config(base, method, {}, 1, Path("ws_js_match_g1.npz"))
        assert config["weight_table_path"] == "./weights//tables/ws_js_match_g1.npz"
        assert config["manifest_path"] == "./inputs/../manifest"
        assert config["pretrained_state_path"] == "relative/resnet.pt"
        assert config["output_dir"] == "./out/dir"
    with pytest.raises(ValueError, match="pretrained_state_path"):
        configs.base_config(paths, "cub", "mobilenet_v3_small", 17, "A", tmp_path)
    with pytest.raises(ValueError, match="dataset"):
        configs.base_config(paths, "missing", "resnet18", 17, "A", tmp_path)


def test_path_schema_checks_every_fixed_field_even_for_unused_datasets(tmp_path):
    file = make_paths(tmp_path)
    raw = json.loads(file.read_bytes())
    for dataset in (None, "aircraft"):
        original = raw if dataset is None else raw["datasets"][dataset]
        for key in [*original, "unexpected"]:
            bad = deepcopy(raw)
            obj = bad if dataset is None else bad["datasets"][dataset]
            if key in obj:
                del obj[key]
            else:
                obj[key] = "unused"
            file.write_text(json.dumps(bad))
            with pytest.raises(ValueError, match=key):
                configs.load_paths(file)
    file.write_text(json.dumps({**raw, "schema": "other"}))
    with pytest.raises(ValueError, match="ravd_paths_v1"):
        configs.load_paths(file)
    file.write_text(json.dumps(raw).replace('"image_root":', '"image_root": "first", "image_root":', 1))
    with pytest.raises(ValueError, match="duplicate.*image_root"):
        configs.load_paths(file)


@pytest.mark.parametrize("key,value", [
    ("manifest_path", None), ("image_root", "  "), ("teacher_view_cache", "x\0y"),
    ("teacher_report_path", False), ("pretrained_state_path", "weights.pt"),
    ("pretrained_state_path", {}), ("pretrained_state_path", {"resnet50": "r.pt"}),
    ("pretrained_state_path", {"resnet18": None}),
])
def test_path_types(tmp_path, key, value):
    file = make_paths(tmp_path)
    raw = json.loads(file.read_bytes())
    raw["datasets"]["cub"][key] = value
    file.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match=key):
        configs.load_paths(file)


def test_explicit_overrides_and_independent_method_configs(tmp_path):
    paths = configs.load_paths(make_paths(tmp_path))
    base = configs.base_config(paths, "cub", "resnet18", 17, "smoke-1", tmp_path,
                               epochs=1, batch_size=2, coef_b=0.25, drop_last=True,
                               manifest_path="./smoke/manifest.json")
    original = deepcopy(base)
    params = {"kd_weight": 3}
    config = configs.method_config(base, "ls", params, 1)
    assert (config["epochs"], config["batch_size"], config["coef_b"], config["drop_last"]) == (1, 2, 0.25, True)
    assert config["manifest_path"] == "./smoke/manifest.json"
    config["trainable_stages"].append("layer3")
    config["method_params"]["kd_weight"] = 18
    assert base == original and params == {"kd_weight": 3}
    with pytest.raises(ValueError, match="batch_siz"):
        configs.base_config(paths, "cub", "resnet18", 17, "B", tmp_path, batch_siz=2)
    for name in ("", "a/b", "A B", "中"):
        with pytest.raises(ValueError, match="run_name"):
            configs.base_config(paths, "cub", "resnet18", 17, name, tmp_path)


@pytest.mark.parametrize("method,params,a,table,error", [
    ("weighted", {}, 1, None, "weight_table_path"), ("A", {}, 0, "unused.npz", "weight_table_path"),
    ("weighted", {}, 1, "/outside.npz", "filename"), ("weighted", {}, 1, "../w.npz", "filename"),
    ("dkd", {"beta": 4}, 1, None, "method_params"), ("B", {}, "${selected:B_a:coef_a}", None, "coef_a"),
])
def test_method_config_rejects_invalid_training_inputs(tmp_path, method, params, a, table, error):
    base = configs.base_config(configs.load_paths(make_paths(tmp_path)), "cub", "resnet18", 17, "B", tmp_path)
    with pytest.raises(ValueError, match=error):
        configs.method_config(base, method, params, a, table)
