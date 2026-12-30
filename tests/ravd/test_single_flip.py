from __future__ import annotations

import json
from pathlib import Path
import random
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
import torch

from experiments.ravd import single_flip as flip, single_targets, single_training as training, students, teacher, train, views
from experiments.ravd.data.dataset import RAVDDataset, epoch_order, file_sha256, make_loader
from experiments.ravd.single_comparisons import EDGE_PAIRS, edge_geometry
from tests.ravd._support import make_job
from tests.ravd.test_single_ranking import SpatialStudent


# Odd widths and heights, an image too small for any valid edge, and the even grid of the shared fixture.
SIZES = [(1, 1), (13, 9), (7, 11), (9, 13), (5, 3), (11, 7), (3, 5), (15, 15),
         (17, 10), (10, 17), (24, 24), (24, 24), (21, 6), (6, 21), (19, 23), (23, 19)]
METHODS = ("A", "crop_replay", "replay_region_rank")


def _odd_inputs(root):
    """Sixteen training images of the sizes above with crop and edge teacher tables."""
    g = make_job(root, n_train=len(SIZES), n_val=3, n_test=0)
    g.update(student_backbone="mobilenet_v3_large", trainable_stages=12, input_resolution=8,
             method="A", method_params={"kd_weight": 0.5}, epochs=1, coef_a=0, coef_b=0)
    manifest = Path(g["manifest_path"])
    data = json.loads(manifest.read_bytes())
    data.update(scope="development", test_sealed=True)
    rows = [r for r in data["records"] if r["split"] == "train"]
    rng = np.random.default_rng(5)
    for row, (w, h) in zip(rows, SIZES):
        path = Path(g["image_root"]) / row["path"]
        Image.fromarray(rng.integers(0, 256, (h, w, 3), dtype=np.uint8)).save(path)
        row["file_sha256"] = file_sha256(path)
    manifest.write_text(json.dumps(data))
    ids, labels = [r["image_id"] for r in rows], np.array([r["label"] for r in rows])
    for field, name in (("teacher_global_cache", "train_global"), ("teacher_view_cache", "train_views")):
        arrays, meta = teacher.load_cache(g[field], ids)
        aligned = name == "train_views"
        meta.update(split_manifest_sha256=file_sha256(manifest), oriented_sizes=SIZES,
                    view_boxes=[views.grid_boxes(*s) if aligned else [(0, 0, *s)] for s in SIZES])
        g[field] = str(root / (name + ".npz"))
        teacher.save_cache(g[field], arrays, meta)
    with np.load(g["formal_head_path"]) as head:
        raw = teacher.head_logits(arrays["features"], head["W"], head["b"])
    oof = -raw.copy()
    np.savez(root / "oof_view_logits.npz", image_ids=ids, folds=[r["fold"] for r in rows], logits=oof)
    np.savez(root / "formal_view_logits.npz", image_ids=ids, logits=raw)
    report_path = root / "teacher_report.json"
    report_path.write_text(json.dumps({"split_manifest_sha256": file_sha256(manifest), "artifact_sha256": {
        n: file_sha256(root / n) for n in ("train_views.json", "formal_view_logits.npz", "oof_view_logits.npz")}}))
    metadata = {"kind": "crop", "T": 4, "manifest_sha256": file_sha256(manifest),
                "teacher_report_sha256": file_sha256(report_path)}
    tau = np.linspace(0.5, 2., len(rows))
    scaled = torch.from_numpy(raw[:, 1:] / (4 * tau[:, None, None])).softmax(-1).float().numpy()
    np.savez(root / "crop.npz", metadata=json.dumps(metadata), image_ids=ids, labels=labels, tau=tau,
             region_targets=scaled)
    single_targets.edge_targets(manifest, root, root / "edges.npz")
    return g, raw, tau


@pytest.fixture(scope="module")
def prepared(tmp_path_factory):
    root = tmp_path_factory.mktemp("strong")
    patch = pytest.MonkeyPatch()
    patch.setattr(students, "build_student", SpatialStudent)
    g, raw, tau = _odd_inputs(root)
    ratios = {}
    for method, table in (("crop_replay", "crop.npz"), ("region_rank", "edges.npz")):
        training.calibrate(g, method, root / table, root / f"{method}.json", "cpu", 0)
        ratios[method] = json.loads((root / f"{method}.json").read_bytes())["ratio"]
    yield SimpleNamespace(root=root, g=g, raw=raw, tau=tau, ratios=ratios)
    patch.undo()


def _config(p, method, *, strong=True):
    cfg = {**p.g, "run_name": f"{method}_{'strong' if strong else 'standard'}", "method": method}
    if strong:
        cfg.update(recipe="strong", epochs=60)
    if method == "A":
        return cfg
    cfg.update(method_params={"kd_weight": 0.5, "scale_multiplier": 0.25}, coef_a=p.ratios["crop_replay"] * 0.25,
               region_targets_path=str(p.root / "crop.npz"), gradient_scale_path=str(p.root / "crop_replay.json"))
    if method == "replay_region_rank":
        cfg.update(coef_b=p.ratios["region_rank"], edge_targets_path=str(p.root / "edges.npz"),
                   rank_gradient_scale_path=str(p.root / "region_rank.json"))
        cfg["method_params"]["rank_scale_multiplier"] = 1.0
    return cfg


def _standard_data(cfg):
    """Training rows exactly as train._run builds them before the recipe wrapper."""
    single = cfg["method"] in training.METHODS
    return training.SingleImageTrainingData(cfg) if single else RAVDDataset(cfg, "train")


def _assert_same(a, b):
    assert a.keys() == b.keys()
    for key, value in a.items():
        if isinstance(value, torch.Tensor):
            assert value.dtype == b[key].dtype and torch.equal(value, b[key]), key
        else:
            assert value == b[key], key


# ------------------------------------------------------------------------- mirror tables


def test_mirror_permutations():
    assert flip.CROP_PERMUTATION == (2, 1, 0, 5, 4, 3, 8, 7, 6)
    assert sorted(flip.EDGE_PERMUTATION) == list(range(12))
    # Rightward edges reverse their endpoints; downward edges keep them.
    assert flip.EDGE_REVERSED == (True,) * 6 + (False,) * 6
    for e, (a, b) in enumerate(EDGE_PAIRS):
        old = EDGE_PAIRS[flip.EDGE_PERMUTATION[e]]
        mirrored = (flip.CROP_PERMUTATION[a], flip.CROP_PERMUTATION[b])
        assert old == (mirrored[::-1] if flip.EDGE_REVERSED[e] else mirrored)


def test_mirrored_boxes_have_the_reordered_edge_validity():
    margins = torch.tensor([0., 2., 2., -1., 3., 0., 5., -4., 1.])
    perm = list(flip.CROP_PERMUTATION)
    labels = lambda m: torch.stack([0.5 * (1 + torch.sign(m[a] - m[b])) for a, b in EDGE_PAIRS])
    targets, expected = labels(margins), labels(margins[perm])
    for width in range(1, 16):
        for height in (1, 2, 3, 4, 5, 8, 9, 13):
            tag, scale = f"width={width}, height={height}", torch.tensor([width, height] * 2)
            grid = views.grid_boxes(width, height)[1:]
            boxes = torch.tensor(grid) / scale
            mirrored = flip.mirror_sample({"views": torch.zeros(1, 3, 2, 2), "region_boxes": boxes,
                                           "valid_edges": edge_geometry(boxes[None])[-1][0], "edge_targets": targets})
            assert torch.equal(edge_geometry(mirrored["region_boxes"][None])[-1][0], mirrored["valid_edges"]), tag
            # Mirroring the coordinates, not regenerating the grid: equal to the pixel boxes of the mirrored image.
            pixel = torch.tensor([(width - r, t, width - l, b) for l, t, r, b in grid])
            torch.testing.assert_close(mirrored["region_boxes"], (pixel / scale)[perm],
                                       msg=lambda m, t=tag: f"{t}\n{m}")
            # Labels from the mirrored margins, ties included.
            assert torch.equal(mirrored["edge_targets"], expected), tag


def test_unknown_sample_fields_are_rejected():
    with pytest.raises(ValueError, match="cannot mirror"):
        flip.mirror_sample({"views": torch.zeros(1, 3, 2, 2), "teacher_region_logits": torch.zeros(9, 3)})


# ------------------------------------------------------------------ flipped samples


def test_flipped_sample_equals_recomputed_mirrored_teacher(prepared):
    cfg = _config(prepared, "replay_region_rank")
    data = _standard_data(cfg)
    rows = [r for r in json.loads(Path(cfg["manifest_path"]).read_bytes())["records"] if r["split"] == "train"]
    perm = list(flip.CROP_PERMUTATION)
    for i, (base, row) in enumerate(zip(data, rows)):
        out = flip.mirror_sample(base)
        y, c = base["y"], int(base["confusers"])
        # Region targets: the crop-table formula applied to the mirrored teacher's local logits.
        raw = prepared.raw[i, 1:][perm]
        expected = torch.from_numpy(raw / (4 * prepared.tau[i])).softmax(-1).float()
        assert torch.equal(out["region_targets"], expected)
        # Edge labels: recomputed from scratch with the mirrored teacher's local margins.
        margins = raw[:, y].astype(np.float64) - raw[:, c].astype(np.float64)
        labels = [0.5 * (1 + np.sign(margins[a] - margins[b])) for a, b in EDGE_PAIRS]
        assert torch.equal(out["edge_targets"], torch.tensor(labels, dtype=torch.float32))
        assert torch.equal(out["valid_edges"], edge_geometry(out["region_boxes"][None])[-1][0])
        # Overview and crops of the mirrored image at the mirrored boxes.
        with views.load_oriented_rgb(Path(cfg["image_root"]) / row["path"]) as image:
            mirrored_image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            w, h = image.size
        pixels = views.to_float_tensor(mirrored_image)
        boxes = (out["region_boxes"].double() * torch.tensor([w, h, w, h])).round().long().tolist()
        crops = views.normalize(torch.stack([views.direct_view(pixels, tuple(b), 8) for b in boxes]))
        torch.testing.assert_close(out["crop_views"], crops, rtol=0, atol=1e-5)
        overview = views.normalize(views.direct_view(pixels, (0, 0, w, h), 8)).unsqueeze(0)
        torch.testing.assert_close(out["views"], overview, rtol=0, atol=1e-5)
        assert torch.equal(out["views"], base["views"].flip(-1))
        assert torch.equal(out["crop_views"], base["crop_views"][perm].flip(-1))
        assert torch.equal(out["confusers"], base["confusers"]) and torch.equal(out["t_glob"], base["t_glob"])


def test_method_a_and_crop_replay_samples_mirror_their_fields(prepared):
    perm = list(flip.CROP_PERMUTATION)
    a = _standard_data(_config(prepared, "A"))[3]
    out = flip.mirror_sample(a)
    assert torch.equal(out["t_views"], torch.cat((a["t_views"][:1], a["t_views"][1:][perm])))
    assert torch.equal(out["t_glob"], a["t_glob"]) and torch.equal(out["views"], a["views"].flip(-1))
    replay = _standard_data(_config(prepared, "crop_replay"))[3]
    assert set(replay) >= {"crop_views", "region_targets"} and "region_boxes" not in replay
    out = flip.mirror_sample(replay)
    assert torch.equal(out["region_targets"], replay["region_targets"][perm])


# ----------------------------------------------------------------- recipe semantics


def test_unflipped_epochs_equal_the_standard_recipe(prepared):
    for method in METHODS:
        cfg = _config(prepared, method)
        standard, strong = _standard_data(cfg), flip.training_data(cfg, _standard_data(cfg))
        assert flip.training_data({k: v for k, v in cfg.items() if k != "recipe"}, standard) is standard
        seen = set()
        for epoch in (1, 2, 3):
            strong.epoch = epoch
            for i in range(len(standard)):
                is_flipped = flip.flipped(cfg["seed"], epoch, standard.image_ids[i])
                seen.add(is_flipped)
                if is_flipped:
                    _assert_same(strong[i], flip.mirror_sample(standard[i]))
                else:
                    _assert_same(strong[i], standard[i])
        assert seen == {True, False}


def test_never_flipped_epoch_trains_bitwise_like_the_standard_recipe(prepared, monkeypatch):
    cfg = _config(prepared, "replay_region_rank")
    std_cfg = _config(prepared, "replay_region_rank", strong=False)
    entries, states = [], []
    monkeypatch.setattr(flip, "flipped", lambda *_: False)
    for c in (std_cfg, cfg):
        c = train.validate_config(c)
        data = flip.training_data(c, _standard_data(c))
        torch.manual_seed(c["seed"])
        model = SpatialStudent(data.num_classes).float()
        optimizer = train._optimizer(model, c)
        loader = make_loader(data, c["batch_size"], order=epoch_order(len(data), c["seed"], 1), num_workers=0)
        entries.append(train._train_epoch(model, optimizer, training.training_objective(c), loader,
                                          torch.device("cpu"), 1))
        states.append(model.state_dict())
    assert entries[0] == entries[1]
    assert all(torch.equal(states[0][k], states[1][k]) for k in states[0])


@pytest.mark.parametrize("method", METHODS)
def test_allowed_methods_train_one_step(prepared, method):
    cfg = train.validate_config(_config(prepared, method))
    data = flip.training_data(cfg, _standard_data(cfg))
    data.epoch = 2
    order = epoch_order(len(data), cfg["seed"], data.epoch)
    batch = next(iter(make_loader(data, 4, order=order, num_workers=0)))
    assert any(flip.flipped(cfg["seed"], 2, i) for i in batch["image_ids"])
    torch.manual_seed(cfg["seed"])
    model = SpatialStudent(data.num_classes).float()
    optimizer = train._optimizer(model, cfg)
    if method == "A":
        objective = train.build_objective("A", cfg["method_params"], 0, 0)
        loss, _ = objective(model(batch["views"]), batch, 2)
    else:
        loss, _ = training.training_objective(cfg)(model, batch, 2)
    before = [p.detach().clone() for p in model.parameters()]
    loss.backward()
    optimizer.step()
    assert torch.isfinite(loss) and any(not torch.equal(a, b) for a, b in zip(before, model.parameters()))


def test_strong_run_sets_the_epoch_of_the_flip_stream(prepared, monkeypatch):
    calls = []
    original = flip.flipped
    monkeypatch.setattr(flip, "flipped", lambda s, e, i: calls.append(e) or original(s, e, i))
    cfg = _config(prepared, "crop_replay")
    record = train.run_training(cfg, device="cpu", num_workers=0, student_factory=SpatialStudent)
    assert record["status"] == "completed"
    assert sorted(set(calls)) == list(range(1, 61)) and len(calls) == 60 * len(SIZES)


def test_recipe_validation(prepared):
    for method in METHODS:
        train.validate_config(_config(prepared, method))
    with pytest.raises(ValueError, match="epochs = 60"):
        train.validate_config({**_config(prepared, "A"), "epochs": 20})
    with pytest.raises(ValueError, match="epochs"):
        train.validate_config({**_config(prepared, "A"), "epochs": 60.0})
    with pytest.raises(ValueError, match="recipe must be"):
        train.validate_config({**_config(prepared, "A"), "recipe": "standard"})
    with pytest.raises(ValueError, match="wall-clock"):
        train.validate_config({**_config(prepared, "A"), train.WALL_CLOCK_LIMIT: 10.0})
    others = [{**_config(prepared, "replay_region_rank"), "method": "replay_edge_rank"}]
    others += [{**_config(prepared, "crop_replay"), "method": m} for m in ("region_rank",)]
    for cfg in others:
        train.validate_config({k: v for k, v in cfg.items() if k != "recipe"})
        with pytest.raises(ValueError, match="supports only"):
            train.validate_config(cfg)
    mixup = {**_config(prepared, "A"), "method": "mixup", "method_params": {}}
    with pytest.raises(ValueError, match="supports only"):
        train.validate_config(mixup)
    ten_view = {k: v for k, v in _config(prepared, "A").items() if k != "input_resolution"}
    ten_view.update(student_backbone="mobilenet_v3_small", trainable_stages=None)
    with pytest.raises(ValueError, match="single-view student"):
        train.validate_config(ten_view)


# -------------------------------------------------------------------- determinism


def test_flip_sequence_is_deterministic_independent_and_uses_no_shared_rng():
    ids = [f"img-{i}" for i in range(4000)]
    state = (random.getstate(), np.random.get_state()[1].copy(), torch.get_rng_state())
    first = [flip.flipped(7, e, i) for e in (1, 2) for i in ids]
    assert random.getstate() == state[0] and np.array_equal(np.random.get_state()[1], state[1])
    assert torch.equal(torch.get_rng_state(), state[2])
    random.random(), np.random.random(), torch.rand(3)
    assert [flip.flipped(7, e, i) for e in (1, 2) for i in ids] == first
    assert 0.47 < np.mean(first) < 0.53
    assert first[:len(ids)] != first[len(ids):]
    assert [flip.flipped(8, 1, i) for i in ids] != first[:len(ids)]


def test_flipped_batches_do_not_depend_on_worker_count(prepared):
    cfg = _config(prepared, "replay_region_rank")
    data = flip.training_data(cfg, _standard_data(cfg))
    data.epoch = 3
    order = epoch_order(len(data), cfg["seed"], 3)
    batches = [list(make_loader(data, 3, order=order, num_workers=n)) for n in (0, 2)]
    assert len(batches[0]) == len(batches[1])
    for a, b in zip(*batches):
        _assert_same(a, b)
