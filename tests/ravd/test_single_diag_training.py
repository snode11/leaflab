from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
from scipy.special import softmax
import torch
import torch.nn.functional as F

from experiments.ravd import losses, single_diag as diag, single_flip, single_training as training
from experiments.ravd import students, teacher, train, views
from experiments.ravd.data.dataset import RAVDDataset, file_sha256, make_loader
from experiments.ravd.objectives import build_objective
from tests.ravd._support import make_job
from tests.ravd.test_single_mechanism import mech
from tests.ravd.test_single_ranking import SpatialStudent
from tests.ravd.test_single_v4 import config as ret_config


def _tables(root, cfg, *, mirrored=False):
    manifest = Path(cfg["manifest_path"])
    rows = [r for r in json.loads(manifest.read_text())["records"] if r["split"] == "train"]
    ids, folds = [r["image_id"] for r in rows], np.array([r["fold"] for r in rows])
    digest = file_sha256(manifest)
    features, meta = teacher.load_cache(cfg["teacher_global_cache"], ids)
    if meta["split_manifest_sha256"] != digest:
        meta["split_manifest_sha256"] = digest
        cfg["teacher_global_cache"] = str(root / "train_global.npz")
        teacher.save_cache(cfg["teacher_global_cache"], features, meta)
    rng = np.random.default_rng(17)
    W, b, tau = rng.normal(size=(5, 3, 4)), rng.normal(size=(5, 3)), np.array([0.5, 1.3, 2.5, 0.7, 3.0])
    raw = []
    for row in rows:
        path = Path(cfg["image_root"]) / row["path"]
        with Image.open(path) as img:
            pixels = np.asarray(img)
        if mirrored:
            pixels = pixels[:, ::-1].copy()
            Image.fromarray(pixels).save(path)
        h, w = pixels.shape[:2]
        raw.append([pixels[t:b, l:r].mean((0, 1)) / 12 for l, t, r, b in views.grid_boxes(w, h)])
    raw = np.asarray(raw)
    np.savez(root / "oof_heads.npz", W=W, b=b, tau=tau)
    np.savez(root / "oof_view_logits.npz", image_ids=ids, folds=folds, tau_per_image=tau[folds], logits=-raw)
    np.savez(root / "formal_view_logits.npz", image_ids=ids, logits=raw)
    report = root / "teacher_report.json"
    report.write_text(json.dumps({"split_manifest_sha256": digest, "artifact_sha256": {
        n: file_sha256(root / n) for n in ("oof_heads.npz", "oof_view_logits.npz", "formal_view_logits.npz")}}))
    # Deliberately distinct local and global temperatures.
    q = softmax(raw[:, 1:] / (4 * 1.75), axis=-1).astype("f4")
    meta = {"kind": "crop", "T": 4, "manifest_sha256": digest, "teacher_report_sha256": file_sha256(report)}
    np.savez(root / "crop.npz", image_ids=ids, labels=[r["label"] for r in rows], region_targets=q,
             tau=np.full(len(rows), 1.75), metadata=json.dumps(meta))
    return folds, tau, W, b, features["features"], raw, q


def _config(root, cfg, method, **params):
    if method == "A":
        return {**cfg, "method": method, "method_params": {"kd_weight": 0.25, **params}}
    key = diag.replay_variant(params) if method == "crop_replay" else method
    scale = root / (key + ".json")
    ratio = json.loads(scale.read_text())["ratio"] if scale.exists() else 1.0
    return {**cfg, "method": method, "method_params": {"kd_weight": 0.25, "scale_multiplier": 0.25, **params},
            "coef_a": ratio * 0.25, "gradient_scale_path": str(scale), "region_targets_path": str(root / "crop.npz")}


@pytest.fixture
def setup(tmp_path):
    g = make_job(tmp_path, n_train=16, n_val=3, n_test=0)
    g.update(method="A", method_params={"kd_weight": 0.25}, student_backbone="mobilenet_v3_large",
             trainable_stages=12, input_resolution=24, coef_a=0, coef_b=0, epochs=20)
    path = Path(g["manifest_path"])
    path.write_text(json.dumps({**json.loads(path.read_text()), "scope": "development", "test_sealed": True}))
    return g, _tables(tmp_path, g)


def _data(cfg):
    cfg = train.validate_config(cfg)
    data = RAVDDataset(cfg, "train") if cfg["method"] == "A" else training.SingleImageTrainingData(cfg)
    return single_flip.training_data(cfg, data)


def _equal_sample(a, b):
    assert set(a) == set(b)
    for key, value in a.items():
        if torch.is_tensor(value):
            assert value.dtype == b[key].dtype and torch.equal(value, b[key]), key
        else:
            assert value == b[key], key


@pytest.mark.parametrize("target", ["formal_cal", "oof_cal"])
def test_global_target_uses_global_features_and_fold_temperature(tmp_path, setup, target):
    g, (folds, tau, W, b, features, _, _) = setup
    cfg = _config(tmp_path, g, "A", global_target=target)
    formal = RAVDDataset(g, "train")
    original = formal.t_glob.clone()
    data = single_flip.training_data(train.validate_config(cfg), formal)
    assert torch.equal(formal.t_glob, original)
    if target == "formal_cal":
        raw = formal.t_glob.numpy()
    else:
        raw = np.stack([teacher.head_logits(x, W[k], b[k]) for x, k in zip(features, folds)])
    expected = torch.tensor((raw / tau[folds, None]).astype("f4"))
    assert torch.equal(data.t_glob, expected)
    for i in range(len(data)):
        _equal_sample(data[i], {**formal[i], "t_glob": expected[i]})
    batch = next(iter(make_loader(data, 4, num_workers=0)))
    student = SpatialStudent(3)(batch["views"])
    result, _ = build_objective("A", cfg["method_params"], 0, 0)(student, batch, 1)
    kl = 16 * F.kl_div((losses.fused_log_probs(student["s_over"], student["pooled"]) / 4).log_softmax(-1),
                       (expected[:4] / 4).softmax(-1), reduction="batchmean")
    torch.testing.assert_close(result, 0.75 * losses.hard_loss(student["s_over"], student["pooled"], batch["y"]) + 0.25 * kl)

    regional = _data(_config(tmp_path, g, "region_uniform", global_target=target))
    raw_regional = _data(_config(tmp_path, g, "region_uniform"))
    for i in range(len(data)):
        _equal_sample(regional[i], {**raw_regional[i], "t_glob": expected[i]})


def test_mismatched_temperatures_rejected_even_with_updated_teacher_digest(tmp_path, setup):
    g, _ = setup
    path = tmp_path / "oof_heads.npz"
    with np.load(path) as f:
        arrays = dict(f)
    arrays["tau"][2] = np.nextafter(arrays["tau"][2], np.inf)
    np.savez(path, **arrays)
    report = tmp_path / "teacher_report.json"
    meta = json.loads(report.read_text())
    meta["artifact_sha256"][path.name] = file_sha256(path)
    report.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="tau_per_image"):
        _data(_config(tmp_path, g, "A", global_target="formal_cal"))


@pytest.mark.parametrize("width,height,size", [(13, 21, 8), (1, 3, 8), (24, 24, 24)])
def test_deployment_grid_rounds_outward_and_equal_size_is_bitwise_native(width, height, size):
    pixels = torch.rand((3, height, width), generator=torch.Generator().manual_seed(3))
    boxes = views.grid_boxes(width, height)
    overview = views.direct_view(pixels, boxes[0], size)
    got = diag.deploy_grid(overview, boxes[1:], width, height)
    expected = []
    for l, t, r, b in boxes[1:]:
        crop = overview[:, math.floor(t * size / height):math.ceil(b * size / height),
                        math.floor(l * size / width):math.ceil(r * size / width)]
        expected.append(F.interpolate(crop[None], (size, size), mode="bilinear",
                                      align_corners=False, antialias=True)[0])
    assert torch.equal(got, views.normalize(torch.stack(expected)))
    native = views.normalize(torch.stack([views.direct_view(pixels, box, size) for box in boxes[1:]]))
    if width == height == size:
        assert torch.equal(got, native)
    elif width > size:
        assert not torch.equal(got, native)


def test_replay_calibration_targets_objective_and_defaults(tmp_path, setup, monkeypatch):
    g, (folds, tau, _, _, _, raw, q) = setup
    g["input_resolution"] = 8
    monkeypatch.setattr(students, "build_student", SpatialStudent)
    shared = None
    reports = {}
    for variant, options in {"crop_replay": {}, **diag.REPLAY_VARIANTS}.items():
        path = tmp_path / (variant + ".json")
        training.calibrate(g, "crop_replay", tmp_path / "crop.npz", path, "cpu", 0, **options)
        reports[variant] = report = json.loads(path.read_text())
        assert len(report["image_ids"]) == 8 and report["seed"] == 17
        identity = report["image_ids"], report["initial_state_sha256"]
        assert shared is None or shared == identity
        shared = identity
        cfg = _config(tmp_path, g, "crop_replay", **options)
        batch = next(iter(make_loader(_data(cfg), 3, num_workers=0)))
        base = next(iter(make_loader(_data(_config(tmp_path, g, "crop_replay")), 3, num_workers=0)))
        model = SpatialStudent(3)
        out = model(batch["views"])
        logits = model(batch["crop_views"].flatten(0, 1)[:, None])["s_over"].reshape(3, 9, 3)
        if variant.endswith("hard"):
            assert "region_targets" not in batch
            aux = F.cross_entropy(logits.flatten(0, 1), batch["y"].repeat_interleave(9))
        else:
            targets = q[:3]
            if variant.endswith("overview"):
                overview = softmax(raw[:3, 0] / (4 * tau[folds[:3], None]), axis=-1)
                targets = np.repeat(overview.astype("f4")[:, None], 9, axis=1)
            assert torch.equal(batch["region_targets"], torch.tensor(targets))
            aux = 16 * losses.kl_from_probs(torch.tensor(targets), logits, 4).mean()
        if variant.endswith("deploy_grid"):
            data = _data(cfg)
            with views.load_oriented_rgb(Path(g["image_root"]) / data.rows[0][1]["path"]) as image:
                boxes = views.grid_boxes(*image.size)
                overview = views.direct_view(views.to_float_tensor(image), boxes[0], 8)
                assert torch.equal(batch["crop_views"][0], diag.deploy_grid(overview, boxes[1:], *image.size))
            assert not torch.equal(base["crop_views"], batch["crop_views"])
        else:
            assert torch.equal(batch["crop_views"], base["crop_views"])
        glob, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)(out, batch, 1)
        actual, _ = training.training_objective(cfg)(model, batch, 1)
        assert torch.equal(actual, glob + cfg["coef_a"] * aux)
        if options:
            wrong = {**cfg, "gradient_scale_path": str(tmp_path / "crop_replay.json"),
                     "coef_a": reports["crop_replay"]["ratio"] * 0.25}
            with pytest.raises(ValueError, match="differs from its calibration"):
                training.check_calibrations(wrong)
            with pytest.raises(ValueError, match="calibration"):
                training.check_calibrations({**cfg, "coef_a": math.nextafter(cfg["coef_a"], math.inf)})
            mutated = {**cfg, "method_params": {**cfg["method_params"], "scale_multiplier": 1}}
            with pytest.raises(ValueError, match="quarter"):
                train.validate_config(mutated)
        else:
            explicit = _config(tmp_path, g, "crop_replay", replay_target="region", replay_source="native")
            _equal_sample(_data(explicit)[0], _data(cfg)[0])
            assert torch.equal(training.training_objective(explicit)(model, batch, 1)[0], actual)


@pytest.mark.parametrize("method", ["region_uniform", "region_sdd"])
def test_strong_region_inputs_equal_standard_sample_of_mirrored_image(tmp_path, setup, method):
    g, _ = setup
    cfg = _config(tmp_path, g, method)
    base = _data(cfg)
    strong = _data({**cfg, "epochs": 60, "recipe": "strong"})
    _tables(tmp_path, g, mirrored=True)
    mirrored = _data(cfg)
    for i in range(len(base)):
        epoch = 1
        while not single_flip.flipped(g["seed"], epoch, base.image_ids[i]):
            epoch += 1
        strong.epoch = epoch
        # base reads its image lazily, restore original orientation for its two reads.
        path = Path(g["image_root"]) / base.rows[i][1]["path"]
        expected = mirrored[i]
        with Image.open(path) as im:
            original = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        original.save(path)
        sample, flipped = base[i], strong[i]
        _equal_sample(flipped, expected)
        _equal_sample(single_flip.mirror_sample(flipped), sample)


def test_default_global_and_native_region_samples_match_original_formula(tmp_path, setup):
    g, (_, _, _, _, _, _, q) = setup
    raw = RAVDDataset(g, "train")
    data = _data(_config(tmp_path, g, "A", global_target="formal_raw"))
    native = _data(_config(tmp_path, g, "crop_replay"))
    for i, (index, row) in enumerate(native.rows):
        _equal_sample(data[i], raw[i])
        with views.load_oriented_rgb(Path(g["image_root"]) / row["path"]) as image:
            pixels = views.to_float_tensor(image)
            boxes = views.grid_boxes(*image.size)
            crops = torch.stack([views.direct_view(pixels, box, 24) for box in boxes[1:]])
        _equal_sample(native[i], {"views": raw[i]["views"], "t_glob": raw.t_glob[i],
                                  "y": row["label"], "row_index": index, "image_id": row["image_id"],
                                  "crop_views": views.normalize(crops), "region_targets": torch.tensor(q[i])})
    for method, options in (("region_sdd", {"global_target": "formal_cal"}),
                            ("crop_replay", {"global_target": "formal_cal"}),
                            ("region_uniform", {"replay_source": "native"}),
                            ("region_uniform", {"global_target": "unknown"})):
        with pytest.raises(ValueError):
            train.validate_config(_config(tmp_path, g, method, **options))


@pytest.mark.parametrize("method", ["control_region_ret", "replay_region_ret"])
def test_step3_and_v4_keep_native_replay_and_raw_global(mech, method):
    from experiments.ravd import single_step3

    cfg = ret_config(mech, method)
    data = _data(cfg)
    batch = next(iter(make_loader(data, 4, num_workers=0)))
    formal = RAVDDataset(cfg, "train")
    assert torch.equal(batch["t_glob"], formal.t_glob[:4])
    for i, (_, row) in enumerate(data.rows[:4]):
        with views.load_oriented_rgb(Path(cfg["image_root"]) / row["path"]) as image:
            crops = [views.direct_view(views.to_float_tensor(image), box, cfg["input_resolution"])
                     for box in views.grid_boxes(*image.size)[1:]]
        assert torch.equal(batch["crop_views"][i], views.normalize(torch.stack(crops)))
    model = SpatialStudent(3)
    out, features = model.forward_with_features(batch["views"])
    logits = torch.stack([model(v[:, None])["s_over"] for v in batch["crop_views"].unbind(1)], dim=1)
    replay = 16 * losses.kl_from_probs(batch["region_targets"], logits, 4).mean()
    ret = single_step3.control_term("control_region_ret", model.overview_head, features, out["s_over"], batch)
    weight = cfg["method_params"]["kd_weight"]
    hard = losses.hard_loss(out["s_over"], out["pooled"], batch["y"])
    glob = (1 - weight) * hard + weight * losses.global_kd(formal.t_glob[:4], out["s_over"], out["pooled"])
    assert torch.equal(training.training_objective(cfg)(model, batch, 1)[0],
                       glob + cfg["coef_a"] * replay + cfg["coef_b"] * ret)
    with pytest.raises(ValueError, match="global_target"):
        train.validate_config({**cfg, "method_params": {**cfg["method_params"], "global_target": "formal_raw"}})
