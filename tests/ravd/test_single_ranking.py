from __future__ import annotations

import json
from pathlib import Path
from statistics import median

import numpy as np
from PIL import Image
import pytest
import torch
from torch import nn
import torch.nn.functional as F

from experiments.ravd import single_ranking, single_region, single_targets, single_training as training, students, teacher, train, views
from experiments.ravd.data.dataset import epoch_order, file_sha256, make_loader
from experiments.ravd.objectives import build_objective
from experiments.ravd.single_comparisons import EDGE_PAIRS, edge_geometry
from experiments.ravd.single_ranking import REPLAY_RANK, deletion_responses, ranking_loss
from tests.ravd._support import make_job


def _boxes(sizes):
    return torch.stack([torch.tensor(views.grid_boxes(w, h)[1:], dtype=torch.float64) /
                        torch.tensor([w, h, w, h]) for w, h in sizes])


class SpatialStudent(nn.Module):
    def __init__(self, num_classes, backbone=None, pretrained_state=None, *, trainable_stages=None):
        super().__init__()
        self.encoder = nn.Conv2d(3, 4, 1)
        self.overview_head = nn.Sequential(nn.Linear(4, 7), nn.SiLU(), nn.Linear(7, num_classes))

    def forward(self, views):
        logits = self.overview_head(self.encoder(views[:, 0]).mean((-2, -1)))
        return {"s_over": logits, "pooled": logits}

    def forward_with_features(self, views):
        features = self.encoder(views[:, 0])
        logits = self.overview_head(features.mean((-2, -1)))
        return {"s_over": logits, "pooled": logits}, features


def _batch(sizes):
    n = len(sizes)
    rng = torch.Generator().manual_seed(29)
    boxes = _boxes(sizes)
    y = torch.arange(n) % 3
    return {"views": torch.randn(n, 1, 3, 5, 5, dtype=torch.float64, generator=rng),
            "y": y, "confusers": (y + 1) % 3, "region_boxes": boxes,
            "valid_edges": edge_geometry(boxes)[-1],
            "edge_targets": (torch.arange(n*12).reshape(n, 12) % 3).double() * 0.5,
            "t_glob": torch.randn(n, 3, dtype=torch.float64, generator=rng),
            "crop_views": torch.randn(n, 9, 3, 5, 5, dtype=torch.float64, generator=rng),
            "region_targets": torch.randn(n, 9, 3, dtype=torch.float64, generator=rng).softmax(-1),
            "teacher_region_logits": torch.randn(n, 9, 3, dtype=torch.float64, generator=rng),
            "teacher_overview_logits": torch.randn(n, 3, dtype=torch.float64, generator=rng)}


def _explicit_scores(head, features, size, y, c):
    width, height = size
    h, w = features.shape[-2:]
    fine = features.repeat_interleave(height, -2).repeat_interleave(width, -1)
    boxes = views.grid_boxes(width, height)[1:]

    def margin(v):
        z = head(v)
        return z[y] - z[c]

    masks = torch.zeros((9, height*h, width*w), dtype=torch.bool)
    for i, (left, top, right, bottom) in enumerate(boxes):
        masks[i, top*h:bottom*h, left*w:right*w] = True
    g = fine.mean((-2, -1))
    scores = {"region_rank": [], "edge_rank": []}
    for j, k in EDGE_PAIRS:
        a, b = masks[j] & ~masks[k], masks[k] & ~masks[j]
        if not a.any() or not b.any():
            continue
        direct = margin(fine[:, masks[j]].mean(1)) - margin(fine[:, masks[k]].mean(1))
        scores["region_rank"].append(direct * (masks[j].sum() + masks[k].sum()) / (a.sum() + b.sum()))
        responses = []
        for strip in (a, b):
            replaced = torch.where(strip, g[:, None, None], fine)
            responses.append((margin(g) - margin(replaced.mean((-2, -1)))) / strip.double().mean())
        scores["edge_rank"].append(responses[0] - responses[1])
    return scores


def test_affine_ordering_positive_factor_complement_and_uniform_deletion():
    batch = _batch([(12, 8), (8, 12)])
    features = batch["views"][:, 0, :, :3]
    head = nn.Linear(3, 3).double()
    y, c, boxes = batch["y"], batch["confusers"], batch["region_boxes"]
    j, k, a, b, _ = edge_geometry(boxes)
    strips = torch.cat((a, b), 1)
    da, db = deletion_responses(head, features, strips, y, c).chunk(2, dim=1)
    logits = head(single_region.pool_regions(features, boxes))
    m = logits[torch.arange(2), :, y] - logits[torch.arange(2), :, c]
    # Each half-image crop has twice its exclusive strip's area.
    torch.testing.assert_close(da - db, 2 * (m[:, j] - m[:, k]), atol=2e-14, rtol=1e-13)
    assert torch.count_nonzero(da - db) == da.numel()
    sb, sa = deletion_responses(head, features, torch.cat((b, a), 1), y, c).chunk(2, dim=1)
    torch.testing.assert_close(sb - sa, -(da - db), rtol=0, atol=0)
    targets = batch["edge_targets"]
    torch.testing.assert_close(F.binary_cross_entropy_with_logits(da-db, targets, reduction="none"),
                               F.binary_cross_entropy_with_logits(sb-sa, 1-targets, reduction="none"))
    uniform = torch.tensor([0.25, -1., 2.], dtype=features.dtype)[None, :, None, None].expand_as(features)
    assert deletion_responses(head, uniform, strips, y, c).count_nonzero() == 0


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_constant_nonlinear_deletion_is_exact_and_retains_spatial_gradient(dtype):
    rng = torch.Generator().manual_seed(17)
    features = torch.randn(3, 20, 1, 1, generator=rng, dtype=dtype).expand(-1, -1, 11, 11).clone().requires_grad_()
    head = nn.Sequential(nn.Linear(20, 128), nn.SiLU(), nn.Linear(128, 3)).to(dtype)
    _, _, a, b, _ = edge_geometry(_boxes([(11, 7), (15, 13), (24, 24)]).to(dtype))
    y = torch.arange(3)
    strips = torch.cat((a, b), dim=1)
    # Before the head the deletion is exact: every deleted pooled vector equals g bit for bit.
    pooled = single_ranking.deleted_features(features, strips)
    assert all(torch.equal(pooled[:, k], pooled[:, 0]) for k in range(1, pooled.shape[1]))
    response = deletion_responses(head, features, strips, y, (y + 1) % 3)
    # After the classification head only rounding error is guaranteed: BLAS does not promise that
    # identical rows in one batch of the Linear GEMM are rounded bit-identically.
    tol = 1e-12 if dtype == torch.float64 else 1e-5
    torch.testing.assert_close(response, torch.zeros_like(response), rtol=0, atol=tol)
    assert torch.autograd.grad(response[:, 0].sum(), features)[0].count_nonzero() > 0


@pytest.mark.parametrize("method", ["region_rank", "edge_rank"])
def test_fractional_readouts_valid_edge_reduction_and_gradients(method):
    sizes = [(11, 7), (2, 8), (1, 1)]
    batch = _batch(sizes)
    features = batch["views"][:, 0, :, :3].clone().requires_grad_()
    head = nn.Sequential(nn.Linear(3, 5), nn.SiLU(), nn.Linear(5, 3)).double()
    batch["edge_targets"].requires_grad_()
    actual = ranking_loss(method, head, features, head(features.mean((-2, -1))), batch)
    assert batch["valid_edges"].sum(1).tolist() == [12, 6, 0]
    reference = []
    for i, size in enumerate(sizes):
        scores = _explicit_scores(head, features[i], size, batch["y"][i], batch["confusers"][i])[method]
        target = batch["edge_targets"][i, batch["valid_edges"][i]].detach()
        reference.append(F.binary_cross_entropy_with_logits(torch.stack(scores), target) if scores
                         else features[i].sum() * 0)
    expected = torch.stack(reference).mean()
    torch.testing.assert_close(actual, expected, rtol=1e-12, atol=1e-13)
    grad, fixed = torch.autograd.grad(actual, (features, batch["edge_targets"]), allow_unused=True)
    torch.testing.assert_close(grad, torch.autograd.grad(expected, features)[0], rtol=1e-11, atol=1e-13)
    assert fixed is None and grad[-1].count_nonzero() == 0


@pytest.mark.parametrize("method", ["region_rank", "edge_rank"])
def test_all_invalid_only_global_loss_and_gradient(method):
    model = SpatialStudent(3).double()
    batch = _batch([(1, 1), (1, 1)])
    actual, parts = training._regional_objective(method, 0.5, 7., 0)(model, batch, 1)
    expected, _ = build_objective("A", {"kd_weight": 0.5}, 0, 0)(model(batch["views"]), batch, 1)
    assert parts["ranking"] == 0. and torch.equal(actual, expected)
    for a, b in zip(torch.autograd.grad(actual, model.parameters()), torch.autograd.grad(expected, model.parameters())):
        torch.testing.assert_close(a, b, atol=0, rtol=0)


@pytest.mark.parametrize("method", sorted(training.SINGLE_METHODS | REPLAY_RANK.keys()))
def test_training_forwards_and_zero_coefficient_deployment(method):
    model = SpatialStudent(3).double()
    batch = _batch([(11, 7), (7, 11)])
    deployed = model(batch["views"])["s_over"]
    base, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)({"s_over": deployed, "pooled": deployed}, batch, 1)
    seen, logits = [], []
    with model.encoder.register_forward_pre_hook(lambda _, args: seen.append(args[0])), \
         model.overview_head.register_forward_hook(lambda _, args, out: logits.append(out)):
        actual, parts = training._regional_objective(method, 0.25, 0., 0.)(model, batch, 1)
    expected_inputs = [batch["views"][:, 0]]
    if method in REPLAY_RANK:
        expected_inputs.extend(batch["crop_views"].unbind(1))
        _, replay = single_region.auxiliary_loss(model, batch, "crop_replay")
        assert parts["replay"] == pytest.approx(replay.item(), rel=1e-13)
    assert len(seen) == len(expected_inputs) and all(torch.equal(a, b) for a, b in zip(seen, expected_inputs))
    assert torch.equal(logits[0], deployed) and torch.equal(actual, base) and parts["G"] == base.item()


@pytest.mark.parametrize("method", list(REPLAY_RANK))
def test_active_combo_keeps_whole_image_ranking_and_independent_crop_kl(method):
    model = SpatialStudent(3).double()
    for sizes in ([(11, 7), (2, 8)], [(1, 1), (1, 1)]):
        batch = _batch(sizes)
        calls = []
        with model.encoder.register_forward_pre_hook(lambda _, args: calls.append(args[0])):
            total, parts = training._regional_objective(method, 0.5, 0.3, 0.7)(model, batch, 1)
        assert len(calls) == 10 and torch.equal(calls[0], batch["views"][:, 0])
        assert all(torch.equal(v, batch["crop_views"][:, i]) for i, v in enumerate(calls[1:]))
        out, rank = training.auxiliary_loss(model, batch, REPLAY_RANK[method])
        _, replay = single_region.auxiliary_loss(model, batch, "crop_replay")
        glob, _ = build_objective("A", {"kd_weight": 0.5}, 0, 0)(out, batch, 1)
        assert parts["ranking"] == rank.item() and parts["G"] == glob.item()
        torch.testing.assert_close(total, glob + 0.3 * replay + 0.7 * rank, rtol=1e-13, atol=1e-14)
        if not batch["valid_edges"].any():
            assert rank.item() == 0 and replay.item() > 0


def _teacher_inputs(root):
    g = make_job(root, n_train=16, n_val=3, n_test=0)
    g.update(student_backbone="mobilenet_v3_large", trainable_stages=12, input_resolution=8,
             method="A", method_params={"kd_weight": 0.5}, epochs=1, coef_a=0, coef_b=0)
    manifest = Path(g["manifest_path"])
    data = json.loads(manifest.read_bytes())
    data.update(scope="development", test_sealed=True)
    rows = [r for r in data["records"] if r["split"] == "train"]
    small = Path(g["image_root"]) / rows[0]["path"]
    Image.new("RGB", (1, 1)).save(small)
    rows[0]["file_sha256"] = file_sha256(small)
    manifest.write_text(json.dumps(data))
    ids, labels = [r["image_id"] for r in rows], np.array([r["label"] for r in rows])
    sizes = [(1, 1)] + [(24, 24)] * (len(rows)-1)
    for field, name in (("teacher_global_cache", "train_global"), ("teacher_view_cache", "train_views")):
        arrays, meta = teacher.load_cache(g[field], ids)
        aligned = name == "train_views"
        if aligned:
            arrays["features"][:, 2] = arrays["features"][:, 1]
        meta.update(split_manifest_sha256=file_sha256(manifest), oriented_sizes=sizes,
                    view_boxes=[views.grid_boxes(*size) if aligned else [(0, 0, *size)] for size in sizes])
        g[field] = str(root / (name + ".npz"))
        teacher.save_cache(g[field], arrays, meta)
    with np.load(g["formal_head_path"]) as head:
        raw = teacher.head_logits(arrays["features"], head["W"], head["b"])
    oof = -raw.copy()
    oof[:, 0] = 2.
    oof[np.arange(len(rows)), 0, labels] = np.where(np.arange(len(rows)) % 2 == 0, 9., -9.)
    tau = np.linspace(0.5, 2., len(rows))
    np.savez(root / "oof_view_logits.npz", image_ids=ids, folds=[r["fold"] for r in rows],
             logits=oof, tau_per_image=tau)
    np.savez(root / "formal_view_logits.npz", image_ids=ids, logits=raw)
    report = {"split_manifest_sha256": file_sha256(manifest), "artifact_sha256": {
        name: file_sha256(root / name) for name in ("train_views.json", "formal_view_logits.npz", "oof_view_logits.npz")}}
    report_path = root / "teacher_report.json"
    report_path.write_text(json.dumps(report))
    metadata = {"kind": "crop", "T": 4, "manifest_sha256": file_sha256(manifest),
                "teacher_report_sha256": file_sha256(report_path)}
    scaled = torch.from_numpy(raw[:, 1:] / (4*tau[:, None, None])).softmax(-1).float().numpy()
    np.savez(root / "crop.npz", metadata=json.dumps(metadata), image_ids=ids, labels=labels, tau=tau, region_targets=scaled)
    return g, raw


def test_edge_table_teacher_sources_ties_and_provenance(tmp_path):
    g, raw = _teacher_inputs(tmp_path)
    path, manifest = tmp_path / "edges.npz", Path(g["manifest_path"])
    single_targets.edge_targets(manifest, tmp_path, path)
    with np.load(path) as edges:
        labels, confusers = edges["labels"], edges["confusers"]
        np.testing.assert_array_equal(confusers, np.where(labels == 0, 1, 0))
        expected = []
        for i, (y, c) in enumerate(zip(labels, confusers)):
            m = raw[i, 1:, y] - raw[i, 1:, c]
            expected.append([0.5 * (1 + np.sign(m[j] - m[k])) for j, k in EDGE_PAIRS])
        np.testing.assert_array_equal(edges["edge_targets"], expected)
        assert np.all(edges["edge_targets"][:, 0] == 0.5)
        assert not edges["valid_edges"][0].any() and edges["valid_edges"][1:].all()
    cfg = {**g, "method": "region_rank", "region_targets_path": str(path)}
    assert not training.SingleImageTrainingData(cfg)[0]["valid_edges"].any()
    report = tmp_path / "teacher_report.json"
    report.write_text(report.read_text() + "\n")
    with pytest.raises(ValueError, match="provenance"):
        training.SingleImageTrainingData(cfg)
    with (tmp_path / "formal_view_logits.npz").open("ab") as stream:
        stream.write(b"other teacher")
    with pytest.raises(ValueError, match="digest"):
        single_targets.edge_targets(manifest, tmp_path, tmp_path / "bad.npz")
    manifest.write_text(manifest.read_text() + "\n")
    with pytest.raises(ValueError, match="manifest"):
        single_targets.edge_targets(manifest, tmp_path, tmp_path / "bad.npz")


@pytest.mark.parametrize("artifact,field", [("oof_view_logits.npz", "folds"), ("formal_view_logits.npz", "image_ids"),
                                           ("train_views.json", "labels"), ("train_views.json", "view_boxes")])
def test_edge_target_rows_must_match_even_with_valid_artifact_digest(tmp_path, artifact, field):
    g, _ = _teacher_inputs(tmp_path)
    path = tmp_path / artifact
    if path.suffix == ".json":
        sidecar = json.loads(path.read_bytes())
        sidecar["meta"][field].reverse()
        path.write_text(json.dumps(sidecar))
    else:
        with np.load(path) as archive:
            arrays = dict(archive)
        arrays[field] = np.roll(arrays[field], 1, axis=0)
        np.savez(path, **arrays)
    report_path = tmp_path / "teacher_report.json"
    report = json.loads(report_path.read_bytes())
    report["artifact_sha256"][artifact] = file_sha256(path)
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="rows|boxes"):
        single_targets.edge_targets(Path(g["manifest_path"]), tmp_path, tmp_path / "invalid.npz")


def test_single_method_calibrations_and_all_training_entry_points(tmp_path, monkeypatch):
    g, raw = _teacher_inputs(tmp_path)
    single_targets.edge_targets(Path(g["manifest_path"]), tmp_path, tmp_path / "edges.npz")
    monkeypatch.setattr(students, "build_student", SpatialStudent)
    reports = {}
    def targets(m):
        return str(tmp_path / ("edges.npz" if m in ("edge_rank", "region_rank", "strip_rank") else "crop.npz"))

    def scales(m):
        return str(tmp_path / (m + ".json"))

    for method in [*sorted(training.SINGLE_METHODS), "crop_replay"]:
        training.calibrate(g, method, targets(method), Path(scales(method)), "cpu", 0)
        reports[method] = report = json.loads(Path(scales(method)).read_bytes())
        assert report["ratio"] == median(report["global_norms"]) / median(report["auxiliary_norms"]) > 0
        assert report["seed"] == 17 and len(report["global_norms"]) == len(report["auxiliary_norms"]) == 8
    baseline = reports["crop_replay"]
    rows = [r for r in json.loads(Path(g["manifest_path"]).read_bytes())["records"] if r["split"] == "train"]
    ordered = [rows[i]["image_id"] for i in epoch_order(len(rows), 17, 1)]
    assert baseline["image_ids"] == [ordered[i:i+2] for i in range(0, len(rows), 2)]
    for method in [*sorted(training.SINGLE_METHODS), *REPLAY_RANK]:
        primary = "crop_replay" if method in REPLAY_RANK else method
        report = reports[primary]
        assert (report["image_ids"], report["initial_state_sha256"], report["global_norms"]) == (
            baseline["image_ids"], baseline["initial_state_sha256"], baseline["global_norms"])
        cfg = {**g, "run_name": method, "method": method, "coef_a": 0.25 * report["ratio"],
               "method_params": {"kd_weight": 0.5, "scale_multiplier": 0.25},
               "region_targets_path": targets(primary), "gradient_scale_path": scales(primary)}
        if method in REPLAY_RANK:
            rank = REPLAY_RANK[method]
            cfg.update(coef_b=reports[rank]["ratio"], edge_targets_path=targets(rank), rank_gradient_scale_path=scales(rank))
            cfg["method_params"]["rank_scale_multiplier"] = 1.0
            for key in ("coef_a", "coef_b"):
                with pytest.raises(ValueError, match="calibration"):
                    training.training_objective({**cfg, key: np.nextafter(cfg[key], np.inf)})
        dataset = training.SingleImageTrainingData(cfg)
        batch = next(iter(make_loader(dataset, 2, num_workers=0)))
        assert batch["region_boxes"].shape == (2, 9, 4)
        if method in training.COMPARISON_METHODS:
            torch.testing.assert_close(batch["teacher_region_logits"], torch.from_numpy(raw[:2, 1:]).float())
            torch.testing.assert_close(batch["teacher_overview_logits"], torch.from_numpy(raw[:2, 0]).float())
        if method == "region_dkd":
            with np.load(targets(method)) as archive:
                np.testing.assert_array_equal(batch["region_tau"], archive["tau"][:2])
        result = train.run_training(cfg, device="cpu", num_workers=0, student_factory=SpatialStudent)
        assert result["status"] == "completed" and result["initial_state_sha256"] == baseline["initial_state_sha256"]
        parts = json.loads((Path(cfg["output_dir"]) / method / "history.json").read_bytes())[0]["loss_components"]
        if method in REPLAY_RANK:
            assert {"replay", "ranking", "G"} <= parts.keys()
            total = parts["G"] + cfg["coef_a"] * parts["replay"] + cfg["coef_b"] * parts["ranking"]
            for key in ("edge_targets_path", "rank_gradient_scale_path"):
                assert result["input_sha256"][key] == file_sha256(cfg[key])
        else:
            term = "ranking" if method in ("region_rank", "edge_rank") else method
            total = parts["G"] + cfg["coef_a"] * parts[term]
        assert parts["total"] == pytest.approx(total, rel=2e-7)
    with pytest.raises(ValueError, match="reuse"):
        training.calibrate(g, "replay_edge_rank", targets("edge_rank"), tmp_path / "invalid", "cpu", 0)
