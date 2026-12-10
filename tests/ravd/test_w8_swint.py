"""Swin-T feature layout, native crop replay and development-only job generation."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import shlex
import shutil

import pytest
import torch
from torch import nn
from torchvision import models
from torchvision.models.swin_transformer import SwinTransformer

from analysis.ravd_replay import w8_swint_jobs as jobs
from experiments.ravd import configs, single_flip, single_region, single_training, students, train, views
from experiments.ravd.data.dataset import file_sha256, RAVDDataset
from experiments.ravd.jobs import load_queue
from tests.ravd.test_configs import make_paths
from tests.ravd.test_e4_mech import _make_dataset
from tools.gpu_pool import load_pool_jobs


@pytest.fixture(scope="module", autouse=True)
def cpu_rng():
    threads = torch.get_num_threads()
    torch.set_num_threads(2)
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(17)
        yield
    torch.set_num_threads(threads)


def test_native_forward_and_area_pool_backward():
    native = models.swin_t(weights=None).eval()
    model = students.build_student(5, "swin_t", native.state_dict(), trainable_stages=0, freeze_bn=False).eval()
    assert len(model.encoder.features) == students.SINGLE_VIEW_BLOCKS["swin_t"] == 8
    assert isinstance(model.encoder.head, nn.Identity) and model.overview_head[0].in_features == 768
    assert all(p.requires_grad for p in model.encoder.parameters())
    native.head = nn.Identity()
    pixels = torch.randn(2, 1, 3, 224, 224)
    out, features = model.forward_with_features(pixels)
    with torch.no_grad():
        expected = model.overview_head(native(pixels[:, 0]))
        assert torch.allclose(out["s_over"], model(pixels)["s_over"])
        assert torch.allclose(out["s_over"], expected)
        assert torch.equal(features, native.permute(native.norm(native.features(pixels[:, 0]))))
    assert features.shape == (2, 768, 7, 7)
    boxes = torch.tensor(views.grid_boxes(224, 224)[1:]).expand(2, -1, -1) / 224
    pooled = single_region.area_pool(features, boxes)
    assert pooled.shape == (2, 9, 768)
    model.overview_head(pooled).square().mean().backward()
    for param in (model.encoder.features[0][0].weight, model.encoder.norm.weight, model.overview_head[0].weight):
        assert param.grad is not None and torch.isfinite(param.grad).all() and param.grad.count_nonzero()

    # Training-mode comparisons use the same stochastic-depth masks.
    model.train()
    with torch.no_grad(), torch.random.fork_rng(devices=[]):
        rng = torch.get_rng_state()
        logits = model(pixels)["s_over"]
        torch.set_rng_state(rng)
        assert torch.allclose(model.forward_with_features(pixels)[0]["s_over"], logits)


def test_native_replay_backpropagates_from_all_nine_crops_without_bn():
    model = students.build_student(5, "swin_t", trainable_stages=0, freeze_bn=False).train()
    assert [m for m in model.modules() if isinstance(m, nn.modules.batchnorm._BatchNorm)] == []
    crops = torch.randn(1, 9, 3, 224, 224, requires_grad=True)
    batch = {"views": torch.randn(1, 1, 3, 224, 224), "crop_views": crops,
             "region_targets": torch.randn(1, 9, 5).softmax(-1)}
    overview, loss = single_region.replay_loss(model, batch, crop_bn_mode="frozen")
    assert overview["s_over"].shape == (1, 5) and torch.isfinite(loss)
    loss.backward()
    assert torch.isfinite(crops.grad).all() and (crops.grad.flatten(2).abs().sum(2) > 0).all()
    for p in (model.encoder.features[0][0].weight, model.overview_head[-1].weight):
        assert torch.isfinite(p.grad).all() and p.grad.count_nonzero()
    assert model.encoder.norm.training


def test_path_inventory_and_official_checkpoint(tmp_path):
    path = make_paths(tmp_path)
    raw = json.loads(path.read_text())
    checkpoint = Path(models.Swin_T_Weights.IMAGENET1K_V1.url).name
    raw["datasets"]["cub"]["pretrained_state_path"] = {"swin_t": checkpoint}
    path.write_text(json.dumps(raw))
    base = configs.base_config(configs.load_paths(path), "cub", "swin_t", 101, "G", tmp_path)
    cfg = configs.method_config(base, "A", {"kd_weight": 0.25}, 0)
    assert (cfg["pretrained_state_path"], cfg["input_resolution"], cfg["trainable_stages"]) == (checkpoint, 224, 0)
    for entry in jobs.load_dataset_paths(chern_defaults=True).values():
        assert Path(entry["pretrained_state_path"]).name == checkpoint


def _fixture_swin(*, weights):
    assert weights is None
    return SwinTransformer(patch_size=[16, 16], embed_dim=4, depths=[1, 1, 1, 1],
                           num_heads=[1, 1, 2, 4], window_size=[2, 2])


def _use_fixture_checkpoint(patch, state):
    patch.setattr(models, "swin_t", _fixture_swin)
    patch.setattr(jobs, "IMAGENET1K_SHA256", file_sha256(state))


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    root = tmp_path_factory.mktemp("w8 inputs")
    spec = root / "paths.json"
    paths = {ds: _make_dataset(root, ds, n_train=96) for ds in ("cub", "aircraft")}
    manifests = {Path(row["manifest_path"]): file_sha256(row["manifest_path"]) for row in paths.values()}

    # The CPU integration fixture uses a smaller torchvision Swin and its matching checkpoint.
    state = root / "fixture.pth"
    torch.save(_fixture_swin(weights=None).state_dict(), state)
    for ds_paths in paths.values():
        ds_paths["pretrained_state_path"] = state.name
    spec.write_text(json.dumps(paths))
    cal_dir, output = root / "cal", root / "configs"
    common = ["--spec", str(spec), "--cal-dir", str(cal_dir)]
    with pytest.MonkeyPatch.context() as patch:
        _use_fixture_checkpoint(patch, state)
        assert jobs.main(["calibrate", *common, "--device", "cpu", "--workers", "0"]) == 0
        assert jobs.main(["generate", *common, "--out", str(output), "--runs-dir", str(root / "runs")]) == 0
    yield root, jobs.load_dataset_paths(spec_path=spec)
    assert all(file_sha256(path) == expected for path, expected in manifests.items())


@pytest.fixture
def prepared(generated, monkeypatch):
    root, paths = generated
    _use_fixture_checkpoint(monkeypatch, root / "fixture.pth")
    return root, paths


def test_calibration_commands(prepared, capsys):
    root, _ = prepared
    common = ["--spec", str(root / "paths.json"), "--cal-dir", str(root / "cal"), "--device", "cpu", "--workers", "0"]
    assert jobs.main(["calibration-commands", *common]) == 0
    commands = [shlex.split(line) for line in capsys.readouterr().out.splitlines()]
    assert len(commands) == 4
    assert {(c[c.index("--dataset") + 1], c[c.index("--method") + 1]) for c in commands} == set(
        product(("cub", "aircraft"), ("region_uniform", "crop_replay")))
    for c in commands:
        assert c[1:4] == ["-m", "analysis.ravd_replay.w8_swint_jobs", "calibrate"]
        assert jobs.main(c[3:]) == 0


def test_full_matrix_queues_and_paired_calibrations(prepared):
    root, paths = prepared
    output, cal = root / "configs", root / "cal"
    rows = json.loads((output / "manifest.json").read_text())["jobs"]
    arms = ("G_modern", "region_uniform", "region_uniform_vfixed", "region_uniform_donor", "crop_replay")
    assert len(rows) == 50
    assert {(r["dataset"], r["arm"], r["seed"]) for r in rows} == set(product(
        ("cub", "aircraft"), arms, (101, 211, 307, 401, 503)))
    queues = [output / f"{kind}.queue.json" for kind in ("single", "replay")]
    assert [len(load_queue(q).jobs) for q in queues] == [40, 10]
    pool = load_pool_jobs(queues, [], [])
    assert Counter((j["source_queue"], j["kind"]) for j in pool) == {
        ("w8_swint_single", "single_full"): 40, ("w8_swint_replay", "replay_full"): 10}
    assert {j["run_name"] for j in pool} == {r["run_name"] for r in rows}
    assert len(list(cal.glob("*.json"))) == 4
    for ds in ("cub", "aircraft"):
        reports = [json.loads(jobs.calibration_file(cal, ds, m).read_text()) for m in ("region_uniform", "crop_replay")]
        for key in ("initial_state_sha256", "image_ids", "scale_inputs", "target_sha256"):
            assert reports[0][key] == reports[1][key]
        for report in reports:
            assert report["seed"] == 17 and list(map(len, report["image_ids"])) == [12] * 8
            assert report["target_sha256"] == file_sha256(paths[ds]["region_targets_path"])
    expected = {"student_backbone": "swin_t", "input_resolution": 224, "trainable_stages": 0,
                "epochs": 60, "recipe": "modern_ft", "selection_metric": "macro_recall", "selection_source": "raw",
                "val_bn_recal": False, "batch_size": 12, "drop_last": True, "development_only": True,
                "lr_head": 1e-3, "lr_encoder": 1e-4, "weight_decay": 1e-4, "coef_b": 0,
                "lr_scheduler": {"name": "cosine", "T_max": 60, "eta_min": 1e-6}}
    for row in rows:
        ds, arm = row["dataset"], row["arm"]
        cfg = train.validate_config(output / row["config"])
        assert {k: cfg[k] for k in expected} == expected
        assert single_flip.student_options(cfg) == {"trainable_stages": 0, "freeze_bn": False}
        assert (cfg["dataset"], cfg["run_name"], cfg["seed"]) == (ds, row["run_name"], row["seed"])
        assert cfg["method"] == row["method"] == ("A" if arm == "G_modern" else arm)
        if arm == "G_modern":
            assert cfg["method_params"] == {"kd_weight": 0.25} and cfg["coef_a"] == 0
            assert "gradient_scale_path" not in cfg and "region_targets_path" not in cfg
            continue
        method = "crop_replay" if arm == "crop_replay" else "region_uniform"
        scale = jobs.calibration_file(cal, ds, method)
        assert cfg["method_params"] == {"kd_weight": 0.25, "scale_multiplier": 0.25}
        assert cfg["gradient_scale_path"] == str(scale) and cfg["coef_a"] == 0.25 * json.loads(scale.read_text())["ratio"]
        assert cfg["region_targets_path"] == paths[ds]["region_targets_path"]
        assert cfg.get("control_targets_path") == (paths[ds]["donor_region_targets_path"] if arm.endswith("_donor") else None)
        if arm == "crop_replay":
            assert cfg["crop_bn_mode"] == "frozen"
        single_training.check_calibrations(cfg)


def test_smoke_runs_a_full_first_epoch_of_both_arms(prepared):
    root, paths = prepared
    out = root / "smoke"
    assert jobs.main(["smoke", "--spec", str(root / "paths.json"), "--cal-dir", str(root / "cal"),
                      "--out", str(out), "--device", "cpu", "--workers", "0"]) == 0
    report = json.loads((out / "smoke_aircraft_s101.json").read_text())
    assert report["passed"] and set(report["arms"]) == {"G_modern", "crop_replay"}
    for arm, result in report["arms"].items():
        assert result["pretrained_sha256"] == file_sha256(paths["aircraft"]["pretrained_state_path"])
        epoch = result["epoch"]
        assert (epoch["epoch"], epoch["steps"], epoch["samples"]) == (1, 8, 96)
        assert epoch["wall_seconds"] > 0 and "macro_recall" in epoch["val_metrics"]
        assert "val_metrics_raw" not in epoch
        assert result["peak_cuda_memory_bytes"] is None
        sizes = [12, 108] if arm == "crop_replay" else [12]
        assert result["training_forwards"] == [{"shape": [n, 1, 3, 224, 224], "count": 8} for n in sizes]


def test_experiment_rejects_a_non_imagenet_checkpoint(generated, tmp_path):
    root, paths = generated
    with pytest.raises(ValueError, match="Swin_T_Weights.IMAGENET1K_V1"):
        jobs.generate(paths, root / "cal", tmp_path / "configs", runs_dir=tmp_path / "runs")
    assert not (tmp_path / "configs").exists()


@pytest.mark.parametrize("fault", ["scope", "test_sealed", "mixed_records"])
def test_rejects_unsealed_or_mixed_manifests_before_reading_inputs(prepared, tmp_path, fault):
    root, paths = prepared
    manifest = json.loads(Path(paths["cub"]["manifest_path"]).read_text())
    if fault == "mixed_records":
        manifest["records"].append({"split": "test"})
    else:
        manifest[fault] = "full" if fault == "scope" else 1
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    ds_paths = {**paths["cub"], "manifest_path": str(path), "pretrained_state_path": "absent.pth"}
    with pytest.raises(ValueError, match="development manifest|training and validation"):
        jobs.generate({**paths, "cub": ds_paths}, root / "cal", tmp_path / "configs", runs_dir=tmp_path / "runs")
    assert not (tmp_path / "configs").exists()
    for arm, loader in (("G_modern", lambda cfg: RAVDDataset(cfg, "train")),
                        ("crop_replay", single_training.SingleImageTrainingData)):
        cfg = train.validate_config(root / "configs" / f"w8_cub_dinov2_swint_{arm}_s101.json")
        with pytest.raises(ValueError, match="development manifest|training and validation"):
            loader({**cfg, **ds_paths})


@pytest.mark.parametrize("field,value", [
    ("initial_state_sha256", "a" * 64), ("target_sha256", "b" * 64), ("seed", 101),
    ("ratio", 0), ("global_norms", [0] * 8), ("replay_source", "deploy_grid"),
])
def test_stale_or_incompatible_replay_scale_cannot_publish(prepared, tmp_path, field, value):
    root, paths = prepared
    cal = tmp_path / "cal"
    shutil.copytree(root / "cal", cal)
    path = jobs.calibration_file(cal, "cub", "crop_replay")
    report = json.loads(path.read_text())
    path.write_text(json.dumps({**report, field: value}))
    with pytest.raises(ValueError):
        jobs.generate(paths, cal, tmp_path / "out", runs_dir=tmp_path / "runs")
    assert not (tmp_path / "out").exists()
