from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path

import pytest
import torch
from torch import nn

from analysis.ravd_replay import FORBIDDEN_RUN_DIRS, e4_mech_jobs, w4_naive_bn_jobs as jobs
from analysis.ravd_replay.bn_diagnostic import read
from experiments.ravd import single_region, train
from tests.ravd.test_replay_version_c import BNStudent
from tests.ravd.test_single_diag_training import _config
from tools.gpu_pool import load_pool_jobs


@pytest.fixture
def batch():
    rng = torch.Generator().manual_seed(17)
    return {
        "views": torch.randn(3, 1, 3, 8, 8, generator=rng),
        "crop_views": 9 + 4 * torch.randn(3, 9, 3, 8, 8, generator=rng),
        "region_targets": torch.randn(3, 9, 3, generator=rng).softmax(-1),
    }


def test_crop_logits_loss_and_running_buffers(batch):
    torch.manual_seed(101)
    student = BNStudent(3, freeze_bn=False).train()
    buffers, logits, losses = {}, {}, {}
    for mode, increments in (("train_update", 2), ("batch_stats", 1), ("frozen", 1)):
        model = deepcopy(student)
        bn = model.encoder[-1]
        before = bn.num_batches_tracked.item()
        outputs = []
        with model.register_forward_hook(lambda m, x, out: outputs.append(out["s_over"].detach())):
            overview, loss = single_region.replay_loss(model, batch, crop_bn_mode=mode)
        assert [out.shape for out in outputs] == [(3, 3), (27, 3)]
        assert bn.num_batches_tracked.item() - before == increments
        assert bn.training and bn.track_running_stats
        (loss + overview["s_over"].mean()).backward()
        buffers[mode], logits[mode], losses[mode] = bn, outputs, loss.detach()

    for updated, batch_only in zip(logits["train_update"], logits["batch_stats"]):
        torch.testing.assert_close(updated, batch_only, rtol=0, atol=0)
    torch.testing.assert_close(losses["train_update"], losses["batch_stats"], rtol=0, atol=0)
    assert not torch.equal(logits["frozen"][1], logits["train_update"][1])

    student(batch["views"])
    student(batch["crop_views"].flatten(0, 1).unsqueeze(1))
    for field in ("running_mean", "running_var"):
        updated = getattr(buffers["train_update"], field)
        overview_only = getattr(buffers["batch_stats"], field)
        assert torch.equal(updated, getattr(student.encoder[-1], field))
        assert torch.equal(overview_only, getattr(buffers["frozen"], field))
        assert not torch.equal(updated, overview_only)


@pytest.mark.parametrize("fail", [False, True])
def test_crop_restores_individual_bn_flags(batch, fail):
    model = BNStudent(3, freeze_bn=False).train()
    tracked = model.encoder[-1].eval()
    untracked = nn.BatchNorm2d(4, track_running_stats=False).eval()
    model.encoder.append(untracked)

    def inspect_crop(module, args, output):
        if len(args[0]) == 27:
            assert tracked.training and tracked.track_running_stats
            assert untracked.training and not untracked.track_running_stats
            if fail:
                raise RuntimeError("crop forward failed")

    expected = pytest.raises(RuntimeError, match="crop forward failed") if fail else nullcontext()
    with model.register_forward_hook(inspect_crop), expected:
        single_region.replay_loss(model, batch, crop_bn_mode="train_update")
    assert not tracked.training and tracked.track_running_stats
    assert not untracked.training and not untracked.track_running_stats
    assert tracked.num_batches_tracked.item() == 1


@pytest.mark.parametrize(("freeze_bn", "freeze_crop_bn", "training", "error"), [
    (True, False, True, "freeze_bn"),
    (False, True, True, "freeze_crop_bn"),
    (False, False, False, "model.training"),
])
def test_train_update_requires_unfrozen_training_bn(freeze_bn, freeze_crop_bn, training, error):
    model = BNStudent(3, freeze_bn=freeze_bn).train(training)
    with pytest.raises(ValueError, match=error):
        single_region.replay_loss(model, {}, crop_bn_mode="train_update", freeze_crop_bn=freeze_crop_bn)


def test_config_requires_replay_and_modern_recipe(tmp_path):
    base = e4_mech_jobs.calibration_base_config("cub", e4_mech_jobs.CHERN_DEFAULTS["cub"], output_dir=str(tmp_path))
    replay = _config(tmp_path, base, "crop_replay")
    train.validate_config({**replay, "crop_bn_mode": "train_update"})
    standard = {k: v for k, v in replay.items() if k not in ("recipe", "bn_mode", "lr_scheduler")}
    for config in (base, {**replay, "method": "region_uniform"}, standard, {**standard, "recipe": "strong"}):
        train.validate_config(config)
        with pytest.raises(ValueError, match="crop_bn_mode"):
            train.validate_config({**config, "crop_bn_mode": "train_update"})


@pytest.fixture
def paths(tmp_path):
    paths = jobs.load_dataset_paths(chern_defaults=True, cal_dir=tmp_path)
    for ds, ratio in (("cub", 1.5), ("aircraft", 2.5)):
        report = {
            "method": "crop_replay", "kd_weight": 0.25, "seed": 17, "ratio": ratio,
            "image_ids": [[f"{ds}-{b}-{i}" for i in range(12)] for b in range(8)],
            "scale_inputs": {"dataset": ds, "student_backbone": "mobilenet_v3_large", "input_resolution": 352,
                             "trainable_stages": 0, "batch_size": 12, "recipe": "modern_ft"},
        }
        Path(paths[ds]["crop_replay_scale_path"]).write_text(json.dumps(report))
    return paths


def test_generator_publishes_w4_matrix_and_loadable_queue(tmp_path, paths):
    output, runs = tmp_path / "configs", tmp_path / "runs"
    manifest = read(jobs.generate(paths, output, runs_dir=runs))
    queue_path = output / "queue.json"
    queue = read(queue_path)
    assert manifest["schema"] == "ravd_w4_naive_bn_v1"
    assert queue["schema"] == "ravd_job_queue_v1" and queue["queue_name"] == "w4_naive_bn"
    scheduled = load_pool_jobs([queue_path], [], [])
    expected = {f"w4_naive_bn_{ds}_dinov2_mnv3l_crop_replay_train_update_s{seed}": (ds, seed)
                for ds in ("cub", "aircraft") for seed in (101, 211, 307, 401, 503)}
    assert len(manifest["jobs"]) == len(scheduled) == len(expected) == 10
    assert {j["run_name"] for j in manifest["jobs"]} == {j["run_name"] for j in scheduled} == expected.keys()
    assert {p.name for p in output.iterdir()} == {"manifest.json", "queue.json", *(n + ".json" for n in expected)}
    protocol = {
        "method": "crop_replay", "crop_bn_mode": "train_update", "val_bn_recal": True, "selection_source": "raw",
        "recipe": "modern_ft", "student_backbone": "mobilenet_v3_large", "input_resolution": 352,
        "trainable_stages": 0, "batch_size": 12, "epochs": 60, "drop_last": True, "selection_metric": "macro_recall",
        "lr_head": 1e-3, "lr_encoder": 1e-4, "weight_decay": 1e-4,
        "lr_scheduler": {"name": "cosine", "T_max": 60, "eta_min": 1e-6},
        "bn_mode": {"overview": "train", "crops": "eval"},
        "method_params": {"kd_weight": 0.25, "scale_multiplier": 0.25},
        "coef_b": 0, "output_dir": str(runs),
    }
    for row in manifest["jobs"]:
        name = row["run_name"]
        ds, seed = expected[name]
        assert (row["dataset"], row["seed"], row["config"]) == (ds, seed, name + ".json")
        cfg = train.validate_config(output / row["config"])
        assert (cfg["run_name"], cfg["dataset"], cfg["seed"]) == (name, ds, seed)
        assert {key: cfg[key] for key in protocol} == protocol
        assert cfg["region_targets_path"] == paths[ds]["region_targets_path"]
        assert cfg["gradient_scale_path"] == paths[ds]["crop_replay_scale_path"]
        assert cfg["coef_a"] == 0.25 * read(cfg["gradient_scale_path"])["ratio"]


def test_spec_and_chern_calibration_paths_and_recal_selection(tmp_path, paths):
    chern_cal = Path("/home/ET/chenhan/fyp-ravd/run/single-image-replay-c/calibrations")
    for ds, row in jobs.load_dataset_paths(chern_defaults=True).items():
        assert row["crop_replay_scale_path"] == str(chern_cal / f"{ds}_e4_crop_replay.json")
    spec = tmp_path / "paths.json"
    for ds, row in paths.items():
        row["crop_replay_scale_path"] = f"{ds}_e4_crop_replay.json"
        row["image_root"] = f"images/{ds}"
    spec.write_text(json.dumps(paths))
    output = tmp_path / "configs"
    assert jobs.main(["--spec", str(spec), "--out", str(output), "--runs-dir", str(tmp_path / "runs"),
                      "--selection-source", "recal"]) == 0
    for job in load_pool_jobs([output / "queue.json"], [], []):
        cfg = train.validate_config(job["config_path"])
        assert cfg["val_bn_recal"] and cfg["selection_source"] == "recal"
        assert cfg["image_root"] == str(tmp_path / "images" / cfg["dataset"])
        assert cfg["gradient_scale_path"] == str(tmp_path / paths[cfg["dataset"]]["crop_replay_scale_path"])


@pytest.mark.parametrize(("section", "key", "value"), [
    ("scale_inputs", "dataset", "cub"), ("scale_inputs", "student_backbone", "efficientnet_b0"),
    ("scale_inputs", "input_resolution", 224), ("scale_inputs", "trainable_stages", 1),
    ("scale_inputs", "trainable_stages", False),
    ("scale_inputs", "recipe", "strong"), ("scale_inputs", "batch_size", 6),
    (None, "method", "region_uniform"), (None, "ratio", 0), (None, "kd_weight", 0.5),
    (None, "replay_source", "deploy_grid"), (None, "deploy_crop_size", 176),
])
def test_invalid_calibration_prevents_publication(tmp_path, paths, section, key, value):
    path = Path(paths["aircraft"]["crop_replay_scale_path"])
    report = read(path)
    fields = report[section] if section else report
    fields[key] = value
    path.write_text(json.dumps(report))
    output = tmp_path / "configs"
    with pytest.raises(ValueError, match="calibration"):
        jobs.generate(paths, output, runs_dir=tmp_path / "runs")
    assert not output.exists()


@pytest.mark.parametrize("forbidden", sorted(FORBIDDEN_RUN_DIRS))
def test_forbidden_config_and_run_directories(tmp_path, paths, forbidden):
    protected = tmp_path / forbidden / "w4"
    safe = tmp_path / "w4"
    for output, runs in ((protected, safe), (safe, protected)):
        with pytest.raises(ValueError, match=forbidden):
            jobs.generate(paths, output, runs_dir=runs)
    assert not protected.exists() and not safe.exists()
