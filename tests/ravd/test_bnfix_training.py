from copy import deepcopy
import multiprocessing as mp
from pathlib import Path
import random
import sys

import numpy as np
import pytest
import torch
from torch import nn
import torch.nn.functional as F

from analysis.ravd_replay import bnfix_checks as checks, bnfix_smoke as smoke, jobs_c
from analysis.ravd_replay.bn_diagnostic import read
from experiments.ravd import bn_recal, evaluate, single_flip, single_region, single_training, train
from experiments.ravd.data.dataset import RAVDDataset, epoch_order, file_sha256, make_loader
from experiments.ravd.objectives import build_objective
from tests.ravd.test_replay_version_c import _base, BNStudent
from tests.ravd.test_single_diag_training import _config, _tables


@pytest.fixture
def cfg(tmp_path):
    base = jobs_c._apply_modern_recipe(_base(tmp_path, 25))
    _tables(tmp_path, base)
    cfg = _config(tmp_path, base, "crop_replay")
    evaluate.write_json(Path(cfg["gradient_scale_path"]), {
        "method": "crop_replay", "ratio": 1., "kd_weight": .25, "seed": 17,
        "target_sha256": file_sha256(cfg["region_targets_path"]), "scale_inputs": single_training._scale_inputs(cfg)})
    return cfg


class Student(BNStudent):
    def forward(self, views):
        if self.training:
            # Stochastic training makes changes to any global RNG visible in the next update.
            views = F.dropout(views, .1) * (1 + .01 * (random.random() + np.random.random()))
        return super().forward(views)


def run(cfg, root, epochs=2, **options):
    return train.run_training(cfg, run_root=root, stop_after=epochs, device="cpu", num_workers=0,
                              student_factory=Student, **options)


def nested_equal(a, b):
    if torch.is_tensor(a):
        checks.check_states({"tensor": a}, {"tensor": b})
    elif isinstance(a, dict):
        assert a.keys() == b.keys()
        for key in a:
            nested_equal(a[key], b[key])
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            nested_equal(x, y)
    else:
        assert a == b


def test_default_matches_explicit_e4_reference(cfg, tmp_path):
    train.apply_determinism("cpu")
    data = single_flip.training_data(cfg, single_training.SingleImageTrainingData(cfg))
    val = make_loader(RAVDDataset(cfg, "val"), 12, num_workers=0)
    random.seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    torch.manual_seed(cfg["seed"])
    model = Student(3, freeze_bn=False)
    optimizer = train._optimizer(model, cfg)
    cosine = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=60, eta_min=1e-6)
    base = build_objective("A", {"kd_weight": .25}, 0, 0)

    def objective(m, batch, epoch):
        overview = m(batch["views"])
        m.encoder[-1].eval()
        logits = m(batch["crop_views"].flatten(0, 1).unsqueeze(1))["s_over"].reshape(-1, 9, 3)
        m.encoder[-1].train()
        local = single_region._target_kl("crop_replay", logits, batch["region_targets"], batch)
        glob, components = base(overview, batch, epoch)
        return glob + cfg["coef_a"] * local, {**components, "local": local.item()}

    losses = []
    for epoch in (1, 2):
        data.epoch = epoch
        loader = make_loader(data, 12, order=epoch_order(len(data), cfg["seed"], epoch), drop_last=True, num_workers=0)
        losses.append(train._train_epoch(model, optimizer, objective, loader, "cpu", epoch)["loss_components"])
        evaluate.evaluate_model(model, val, "cpu")
        cosine.step()
    run(cfg, tmp_path)
    path = tmp_path / "smoke_2" / cfg["run_name"]
    assert [h["loss_components"] for h in read(path / "history.json")] == losses
    checks.check_states(model.state_dict(), checks.load_state(path / "last.pt")[1])


@pytest.mark.parametrize("source", ["raw", "recal"])
def test_recalibration_preserves_every_epoch_and_selects_requested_state(cfg, tmp_path, monkeypatch, source):
    # Exercise DataLoader's global base_seed path as well as arbitrary RNG use in the extra pass.
    real_loader = bn_recal.make_loader

    def loader(*args, **kwargs):
        result = real_loader(*args, **kwargs)
        result.generator = None
        return result

    monkeypatch.setattr(bn_recal, "make_loader", loader)
    real_eval = train.evaluate_model
    epochs = {"raw": 0, "recal": 0}

    def score(model, *args):
        mode = "recal" if not next(model.parameters()).requires_grad else "raw"
        if mode == "recal":
            random.random()
            np.random.random()
            torch.rand(3)
        arrays, metrics = real_eval(model, *args)
        epochs[mode] += 1
        metrics["macro_recall"] = float((mode == "raw") == (epochs[mode] == 1))
        return arrays, metrics

    monkeypatch.setattr(train, "evaluate_model", score)
    original = tmp_path / "original"
    new = tmp_path / "new"
    saved = {}
    for root, overrides in ((original, {}), (new, {"val_bn_recal": True, "selection_source": source})):
        epochs.update(raw=0, recal=0)
        path = root / "smoke_2" / cfg["run_name"]
        saved[root] = []

        def capture(_):
            saved[root].append(torch.load(path / "last.pt", weights_only=True))

        result = run({**cfg, **overrides}, root, epoch_callback=capture)
        assert result["status"] == "smoke_completed"
    for a, b in zip(saved[original], saved[new]):
        for field in ("model_state_dict", "optimizer_state_dict", "scheduler_state_dict", "rng_state"):
            nested_equal(a[field], b[field])
        left, right = a["history"][-1], b["history"][-1]
        assert left["val_metrics"] == right["val_metrics_raw"] and left["loss_components"] == right["loss_components"]
    epoch, selected = checks.load_state(path / "selected.pt")
    assert epoch == (1 if source == "raw" else 2)
    model = Student(3, freeze_bn=False)
    model.load_state_dict(saved[original][epoch-1]["model_state_dict"], strict=True)
    for mode in ("raw", "recal"):
        if mode == "recal":
            bn_recal.recalibrate_overviews(model, cfg, "cpu", 0)
        if mode == source:
            checks.check_states(selected, model.state_dict())
        pred, _ = real_eval(model, real_loader(RAVDDataset(cfg, "val"), 12, num_workers=0), "cpu")
        for suffix in ([f"_{mode}", ""] if mode == source else [f"_{mode}"]):
            with np.load(path / f"val_predictions_selected{suffix}.npz") as stored:
                checks.check_arrays(stored, pred)
    assert checks.load_state(path / "last.pt")[0] == 2


def _in_process_segment(config, root, end, device, workers):
    smoke._segment_worker(read(config), root, end, device, workers)


@pytest.mark.parametrize(("crop_mode", "source"), [("frozen", "recal"), ("batch_stats", "raw")])
def test_epoch_boundary_migration_matches_uninterrupted_training(cfg, tmp_path, monkeypatch, crop_mode, source):
    cfg = {**cfg, "val_bn_recal": True, "crop_bn_mode": crop_mode, "selection_source": source}
    single_training.check_calibrations(cfg)
    run(cfg, tmp_path)
    full = tmp_path / "smoke_2" / cfg["run_name"]
    root = tmp_path / "segments"
    monkeypatch.setattr(smoke.students, "build_student", Student)
    result = smoke._segmented_pair(full, root, "cpu", 0, launch=_in_process_segment)
    assert result["through_epoch"] == [1, 2]
    last = torch.load(root / cfg["run_name"] / "last.pt", weights_only=True)
    assert last["scheduler_state_dict"]["T_max"] == 60


def test_crop_batch_statistics_buffers_and_gradients():
    torch.manual_seed(101)
    model = BNStudent(3, freeze_bn=False).train()
    frozen = deepcopy(model)
    bn = model.encoder[-1]
    outputs, states = [], []
    bn.register_forward_hook(lambda m, x, y: outputs.append((x[0].detach(), y.detach())))
    model.register_forward_hook(lambda m, x, y: states.append({k: v.clone() for k, v in bn.named_buffers()}))
    data = {"views": torch.randn(3, 1, 3, 8, 8), "crop_views": 9 + torch.randn(3, 9, 3, 8, 8),
            "region_targets": torch.randn(3, 9, 3).softmax(-1)}
    _, loss = single_region.replay_loss(model, data, crop_bn_mode="batch_stats")
    loss.backward()
    x, result = outputs[1]
    expected = (x - x.mean((0, 2, 3), keepdim=True)) / (x.var((0, 2, 3), unbiased=False, keepdim=True) + bn.eps).sqrt()
    torch.testing.assert_close(result, expected)
    assert states[0]["num_batches_tracked"].item() == 1
    checks.check_states(*states)
    frozen_out = []
    frozen.encoder[-1].register_forward_hook(lambda m, x, y: frozen_out.append(y))
    single_region.replay_loss(frozen, data)
    assert not torch.equal(result, frozen_out[1])
    assert all(p.grad is not None and p.grad.abs().sum() > 0 for p in (model.encoder[0].weight, bn.weight))
    assert bn.training and bn.track_running_stats

    def fail(m, x):
        if len(x[0]) == 27:
            raise RuntimeError("crop forward")
    model.register_forward_pre_hook(fail)
    with pytest.raises(RuntimeError, match="crop forward"):
        single_region.replay_loss(model, data, crop_bn_mode="batch_stats")
    assert bn.training and bn.track_running_stats


def test_crop_mode_validation_and_calibration_identity(cfg):
    new = {**cfg, "crop_bn_mode": "batch_stats"}
    single_training.check_calibrations(train.validate_config(new))
    assert single_training._scale_inputs(new) == single_training._scale_inputs(cfg)
    for updates in ({"crop_bn_mode": "other"}, {"method": "region_uniform", "crop_bn_mode": "batch_stats"},
                    {"val_bn_recal": 1}, {"selection_source": "inverted"},
                    {"val_bn_recal": False, "selection_source": "recal"}):
        with pytest.raises(ValueError, match="crop_bn_mode|val_bn_recal|selection_source"):
            train.validate_config({**cfg, **updates})
    with pytest.raises(ValueError, match="unsupported crop_bn_mode"):
        single_region.replay_loss(BNStudent(3, freeze_bn=False).train(), {}, crop_bn_mode="typo")
    with pytest.raises(ValueError, match="freeze_crop_bn"):
        single_region.replay_loss(BNStudent(3, freeze_bn=False).train(), {}, freeze_crop_bn=True,
                                  crop_bn_mode="batch_stats")
    with pytest.raises(ValueError, match="model.training"):
        single_region.replay_loss(BNStudent(3, freeze_bn=False).eval(), {}, crop_bn_mode="batch_stats")


def test_recalibrate_overviews_respects_config_resolution(cfg, monkeypatch):
    seen = []

    def fake_dev(c, split):
        seen.append((c["input_resolution"], split))
        raise RuntimeError("stop")

    monkeypatch.setattr(bn_recal, "development_images", fake_dev)
    with pytest.raises(RuntimeError, match="stop"):
        bn_recal.recalibrate_overviews(BNStudent(3, freeze_bn=False), {**cfg, "input_resolution": 256}, "cpu", 0)
    assert seen == [(256, "train")]


def test_through_epoch_rejects_backwards_resume(cfg, tmp_path):
    cfg = {**cfg, "val_bn_recal": True, "selection_source": "recal"}
    train.run_training(cfg, run_root=tmp_path, through_epoch=2, device="cpu", num_workers=0, student_factory=Student)
    with pytest.raises(ValueError, match="precedes saved epoch"):
        train.run_training(cfg, run_root=tmp_path, through_epoch=1, device="cpu", num_workers=0, student_factory=Student)


TIMING_FIELDS = ("train_seconds", "val_seconds", "wall_seconds")


def _run_eval_pair(cfg, tmp_path):
    if sys.platform == "darwin":
        # Preload imports in a clean interpreter, never fork the training process.
        # Each iterator still starts two fresh workers and serializes its dataset.
        mp.set_forkserver_preload(["torch", "experiments.ravd.data.dataset"])
        mp.set_start_method("forkserver", force=True)
    for eval_workers in (0, 2):
        root = tmp_path / f"eval{eval_workers}"
        train.run_training(cfg, run_root=root, through_epoch=2, device="cpu", num_workers=0,
                           student_factory=Student, eval_num_workers=eval_workers)


@pytest.mark.parametrize("source", ["raw", "recal"])
def test_eval_workers_do_not_change_training_or_predictions(cfg, tmp_path, source):
    # Validation and BN recalibration may run with a different loader width than training.
    cfg = {**cfg, "val_bn_recal": True, "selection_source": source}
    if sys.platform == "darwin":
        # Confine the multiprocessing settings and forkserver lifetime to this case.
        pair = mp.get_context("spawn").Process(target=_run_eval_pair, args=(cfg, tmp_path))
        pair.start()
        pair.join()
        assert pair.exitcode == 0
    else:
        _run_eval_pair(cfg, tmp_path)
    a, b = (tmp_path / f"eval{width}" / cfg["run_name"] for width in (0, 2))
    left, right = (torch.load(p / "last.pt", weights_only=True) for p in (a, b))
    for field in ("model_state_dict", "optimizer_state_dict", "scheduler_state_dict", "rng_state",
                  "val_generator_state"):
        nested_equal(left[field], right[field])
    strip = lambda history: [{k: v for k, v in h.items() if k not in TIMING_FIELDS} for h in history]
    assert strip(read(a / "history.json")) == strip(read(b / "history.json"))
    for name in ("val_predictions_selected.npz", "val_predictions_selected_raw.npz",
                 "val_predictions_selected_recal.npz"):
        with np.load(a / name) as x, np.load(b / name) as y:
            checks.check_arrays(x, y)
    checks.check_states(checks.load_state(a / "selected.pt")[1], checks.load_state(b / "selected.pt")[1])
