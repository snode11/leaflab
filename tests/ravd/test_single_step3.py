from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.special import softmax
import torch
from torch import nn
import torch.nn.functional as F

from experiments.ravd import (baselines, single_region, single_step3 as step3, single_targets,
                              single_training as training, students, teacher, train)
from experiments.ravd.data.dataset import epoch_order, file_sha256, make_loader, order_sha256
from experiments.ravd.objectives import build_objective
from experiments.ravd.single_comparisons import EDGE_PAIRS, edge_geometry
from experiments.ravd.single_ranking import REPLAY_RANK
from tests.ravd.test_single_ranking import SpatialStudent, _batch, _teacher_inputs


T = 4.0


def _full_batch(sizes):
    batch = _batch(sizes)
    n = len(sizes)
    rng = torch.Generator().manual_seed(41)
    batch.update(ferkd_plan=torch.arange(n * 9).reshape(n, 9) % 3,
                 teacher_crop_cls=torch.randn(n, 9, 6, dtype=torch.float64, generator=rng),
                 teacher_cam=torch.rand(n, 7, 7, dtype=torch.float64, generator=rng),
                 explain_class=(torch.arange(n) + 2) % 3,
                 gate_weights=torch.rand(n, 9, dtype=torch.float64, generator=rng),
                 region_tau=torch.rand(n, dtype=torch.float64, generator=rng) + 0.5)
    return batch


def _kl(q, logits, temperature):
    return float((q * (np.log(np.where(q > 0, q, 1)) - np.log(softmax(logits / temperature)))).sum())


# ---------------------------------------------------------------------------- loss values


def test_ferkd_replay_bands_kept_denominator_and_crop_calls():
    model = SpatialStudent(3).double()
    batch = _full_batch([(11, 7), (8, 12), (5, 5)])
    batch["ferkd_plan"][2] = 0
    calls = []
    with model.encoder.register_forward_pre_hook(lambda _, args: calls.append(args[0])):
        out, loss = step3.ferkd_replay_loss(model, batch)
    assert len(calls) == 2 and torch.equal(calls[0], batch["views"][:, 0])
    assert torch.equal(calls[1], batch["crop_views"].flatten(0, 1))
    torch.testing.assert_close(out["s_over"], model(batch["views"])["s_over"], rtol=0, atol=0)
    with torch.no_grad():
        crops = [[model(batch["crop_views"][i, j][None, None])["s_over"][0].numpy() for j in range(9)]
                 for i in range(3)]
    expected = []
    for i in range(3):
        y, total, kept = int(batch["y"][i]), 0.0, 0
        smooth = np.full(3, 0.2 / 2)
        smooth[y] = 0.8
        for j in range(9):
            band = int(batch["ferkd_plan"][i, j])
            if band == 2:
                total += T * T * _kl(batch["region_targets"][i, j].numpy(), crops[i][j], T)
            elif band == 1:
                total += _kl(smooth, crops[i][j], 1.0)
            kept += band != 0
        expected.append(total / max(kept, 1))
    assert loss.item() == pytest.approx(np.mean(expected), rel=1e-12)


def test_ferkd_prob_view_preserves_ten_view_baseline():
    rng = torch.Generator().manual_seed(3)
    t, s_over, s_det = (torch.randn(*shape, dtype=torch.float64, generator=rng)
                        for shape in ((4, 10, 5), (4, 5), (4, 9, 5)))
    y = torch.arange(4) % 5
    plan = baselines.ferkd_plan(baselines.ferkd_scores(t, y, "true"), apply_to="local")
    for calib_T in (None, 1):
        expected = baselines.ferkd_prob_view(F.softmax(t / T, -1), torch.cat((s_over[:, None], s_det), 1),
                                             y, plan, 0.2, T, "kept", calib_T=calib_T)
        actual = baselines.ferkd_view(t, s_over, s_det, y, plan, 0.2, denominator="kept", calib_T=calib_T)
        assert torch.equal(actual, expected)


def test_roi_projection_cosine_seeded_and_steps_in_backward():
    pooled = torch.randn(2, 9, 4, dtype=torch.float64, requires_grad=True)
    target = torch.randn(2, 9, 6, dtype=torch.float64)
    state = torch.get_rng_state()
    projection = step3.RoiProjection(17)
    projected = projection(pooled, 6)
    assert torch.equal(torch.get_rng_state(), state)
    torch.manual_seed(17)
    reference = nn.Linear(4, 6).double()
    torch.testing.assert_close(projection.module.weight, reference.weight, rtol=0, atol=0)
    loss = step3.roi_alignment_loss(projected, target)
    p, t = reference(pooled).detach().numpy(), target.numpy()
    cos = (p * t).sum(-1) / np.linalg.norm(p, axis=-1) / np.linalg.norm(t, axis=-1)
    assert loss.item() == pytest.approx(float(np.mean(1 - cos)), rel=1e-12)

    trained = step3.RoiProjection(17, lr=0.1, weight_decay=0.0)
    before = None
    for _ in range(2):
        value = step3.roi_alignment_loss(trained(pooled.detach(), 6), target)
        if before is None:
            before = trained.module.weight.detach().clone()
        value.backward()
    assert not torch.equal(before, trained.module.weight) and trained.module.weight.grad is None


def _explicit_cam(head, features, cls):
    g = features.mean((-2, -1)).detach().requires_grad_()
    grad, = torch.autograd.grad(head(g)[cls], g)
    return (grad[:, None, None] / features.shape[-1] / features.shape[-2] * features).sum(0).clamp_min(0)


def test_student_gradcam_area_pooling_and_cosine():
    torch.manual_seed(5)
    head = nn.Sequential(nn.Linear(4, 7), nn.SiLU(), nn.Linear(7, 3)).double()
    features = torch.randn(2, 4, 3, 3, dtype=torch.float64, requires_grad=True)
    logits = head(features.mean((-2, -1)))
    classes = torch.tensor([2, 0])
    cam = step3.student_gradcam(logits, features, classes)
    for i in range(2):
        torch.testing.assert_close(cam[i], _explicit_cam(head, features[i].detach(), int(classes[i])),
                                   rtol=1e-12, atol=1e-14)
    teacher_cam = torch.rand(2, 5, 5, dtype=torch.float64)
    fine = teacher_cam.repeat_interleave(3, -2).repeat_interleave(3, -1)
    pooled = fine.unflatten(-2, (3, 5)).unflatten(-1, (3, 5)).mean((-3, -1))
    torch.testing.assert_close(step3.pool_to_grid(teacher_cam, 3, 3), pooled, rtol=1e-12, atol=1e-14)
    loss = step3.explanation_loss(cam, teacher_cam)
    expected = (1 - F.cosine_similarity(cam.flatten(1), pooled.flatten(1))).mean()
    torch.testing.assert_close(loss, expected, rtol=1e-12, atol=1e-14)
    grad, = torch.autograd.grad(loss, features)
    assert grad.count_nonzero() > 0


def test_regional_rld_masks_and_terms():
    rng = torch.Generator().manual_seed(9)
    logits = torch.randn(2, 9, 5, dtype=torch.float64, generator=rng)
    teacher = torch.randn(2, 9, 5, dtype=torch.float64, generator=rng) * 3
    y = torch.tensor([1, 3])
    teacher[0, 0, 1] = teacher[0, 0].min() - 1       # every class is masked: no correlation term
    teacher[1, 1, 3] = teacher[1, 1].max() + 1       # correct teacher: only the true class is masked
    total = 0.0
    for i in range(2):
        for j in range(9):
            t, s, c = teacher[i, j].numpy() / T, logits[i, j].numpy() / T, int(y[i])
            pt, ps = softmax(t), softmax(s)
            bt, bs = np.array([pt.max(), 1 - pt.max()]), np.array([ps[c], 1 - ps[c]])
            confidence = float((bt * np.log(bt / bs)).sum())
            keep = [k for k in range(5) if t[k] < t[c]]
            correlation = 0.0
            if keep:
                qt, qs = softmax(t[keep]), softmax(s[keep])
                correlation = float((qt * np.log(qt / qs)).sum())
            if (i, j) == (1, 1):
                assert keep == [0, 1, 2, 4]
            total += T * T * (confidence + 4 * correlation)
    actual = step3.regional_rld(logits, teacher, y)
    assert actual.item() == pytest.approx(total / 18, rel=1e-11)


def test_entropy_gate_formula_and_gated_and_budget_terms():
    probs = softmax(np.random.default_rng(1).normal(size=(3, 9, 4)) * 2, axis=-1)
    labels = np.array([0, 3, 1])
    gates = single_targets.entropy_gate(probs, labels)
    h = -(probs * np.log(probs)).sum(-1)
    true = probs[np.arange(3)[:, None], np.arange(9), labels[:, None]]
    np.testing.assert_allclose(gates, (1 - h / np.log(4)) * np.minimum(1, np.exp(h) * true), rtol=1e-13)
    assert (gates >= 0).all() and (gates <= 1).all()

    model = SpatialStudent(3).double()
    batch = _full_batch([(11, 7), (7, 11)])
    out, gated = step3.auxiliary_loss(model, batch, step3.ENTROPY_GATE)
    logits = model.overview_head(single_region.pool_regions(model.encoder(batch["views"][:, 0]), batch["region_boxes"]))
    kl = torch.stack([torch.stack([torch.tensor(_kl(batch["region_targets"][i, j].numpy(),
                                                     logits[i, j].detach().numpy(), T), dtype=torch.float64) for j in range(9)])
                      for i in range(2)])
    expected = T * T * (batch["gate_weights"] * kl).sum(1).mean() / 9
    assert gated.item() == pytest.approx(expected.item(), rel=1e-12)
    _, budget = step3.auxiliary_loss(model, batch, step3.BUDGET_UNIFORM)
    _, uniform = single_region.auxiliary_loss(model, batch, "region_uniform")
    assert torch.equal(budget, uniform)


def test_region_ret_and_deletion_ce_explicit():
    torch.manual_seed(11)
    head = nn.Sequential(nn.Linear(3, 5), nn.SiLU(), nn.Linear(5, 3)).double()
    sizes = [(11, 7), (2, 8), (1, 1)]
    batch = _full_batch(sizes)
    features = batch["views"][:, 0, :, :3].clone().requires_grad_()
    overview = head(features.mean((-2, -1)))
    ret = step3.region_ret(head, features, overview, batch)
    regions = head(single_region.pool_regions(features, batch["region_boxes"])).detach().numpy()
    teacher = torch.cat((batch["teacher_overview_logits"][:, None], batch["teacher_region_logits"]), 1).numpy()
    expected = np.mean([sum(_kl(softmax((teacher[i, j + 1] - teacher[i, 0]) / T),
                                regions[i, j] - overview[i].detach().numpy(), T) for j in range(9))
                        for i in range(3)]) * T * T / 9
    assert ret.item() == pytest.approx(expected, rel=1e-12)

    actual = step3.deletion_ce(head, features, batch["region_boxes"], batch["y"])
    reference = []
    for i, (width, height) in enumerate(sizes):
        h, w = features.shape[-2:]
        fine = features[i].repeat_interleave(height, -2).repeat_interleave(width, -1)
        from experiments.ravd import views
        masks = torch.zeros((9, height * h, width * w), dtype=torch.bool)
        for r, (left, top, right, bottom) in enumerate(views.grid_boxes(width, height)[1:]):
            masks[r, top * h:bottom * h, left * w:right * w] = True
        g = fine.mean((-2, -1))
        terms = []
        for j, k in EDGE_PAIRS:
            a, b = masks[j] & ~masks[k], masks[k] & ~masks[j]
            if not a.any() or not b.any():
                continue
            deleted = [head(torch.where(strip, g[:, None, None], fine).mean((-2, -1))) for strip in (a, b)]
            contrast = head(g) - (deleted[0] + deleted[1]) / 2
            terms.append(F.cross_entropy(contrast[None], batch["y"][i:i + 1]))
        reference.append(torch.stack(terms).mean() if terms else features[i].sum() * 0)
    expected = torch.stack(reference).mean()
    torch.testing.assert_close(actual, expected, rtol=1e-12, atol=1e-13)
    torch.testing.assert_close(torch.autograd.grad(actual, features)[0], torch.autograd.grad(expected, features)[0],
                               rtol=1e-10, atol=1e-13)


# ------------------------------------------------- deployment path, backbone calls, zero coefficients


def _step3_objective(method, coef):
    state = step3.RoiProjection(17) if method == step3.ROI_ALIGN else None
    return training._step3_objective(method, 0.25, coef, state)


CASES = ([(m, None) for m in sorted(step3.MAIN_METHODS)]
         + [(c, m) for c in sorted(step3.CONFUSER_CONTROLS) for m in ("region_rank", "edge_rank", *REPLAY_RANK)]
         + [(c, m) for c in sorted(step3.TERM_CONTROLS) for m in step3.CONTROL_MAINS])


def _assert_zero_coefficients(method, main=None, *, edge_mask=False):
    model = SpatialStudent(3).double()
    batch = _full_batch([(11, 7), (7, 11)])
    if edge_mask:
        batch["edge_mask"] = batch["valid_edges"].clone()
    deployed = model(batch["views"])["s_over"]
    base, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)({"s_over": deployed, "pooled": deployed}, batch, 1)
    seen, logits = [], []
    objective = (_step3_objective(method, 0.) if main is None
                 else training._control_objective(method, main, 0.25, 0., 0.))
    with model.encoder.register_forward_pre_hook(lambda _, args: seen.append(args[0])), \
         model.overview_head.register_forward_hook(lambda _, args, out: logits.append(out)):
        actual, parts = objective(model, batch, 1)
    expected = [batch["views"][:, 0]]
    if method == step3.FERKD_REPLAY:
        expected.append(batch["crop_views"].flatten(0, 1))
    elif main in REPLAY_RANK:
        expected.extend(batch["crop_views"].unbind(1))
    assert len(seen) == len(expected) and all(torch.equal(a, b) for a, b in zip(seen, expected))
    assert torch.equal(logits[0], deployed) and torch.equal(actual, base) and parts["G"] == base.item()


@pytest.mark.parametrize("method,main", CASES)
def test_zero_coefficients_match_single_image_path_with_one_overview_encoding(method, main):
    _assert_zero_coefficients(method, main)


def test_active_terms_add_to_g_with_their_coefficient():
    model = SpatialStudent(3).double()
    batch = _full_batch([(11, 7), (7, 11)])
    for method in sorted(step3.MAIN_METHODS - {step3.ROI_ALIGN}):
        total, parts = _step3_objective(method, 0.3)(model, batch, 1)
        out, aux = training.auxiliary_loss(model, batch, method)
        glob, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)(out, batch, 1)
        torch.testing.assert_close(total, glob + 0.3 * aux, rtol=1e-13, atol=1e-14)
        assert parts[method] == aux.item()
    total, parts = training._control_objective("control_deletion_ce", "replay_edge_rank", 0.25, 0.3, 0.7)(model, batch, 1)
    _, replay = single_region.auxiliary_loss(model, batch, "crop_replay")
    out, features = model.forward_with_features(batch["views"])
    aux = step3.deletion_ce(model.overview_head, features, batch["region_boxes"], batch["y"])
    glob, _ = build_objective("A", {"kd_weight": 0.25}, 0, 0)(out, batch, 1)
    torch.testing.assert_close(total, glob + 0.3 * replay + 0.7 * aux, rtol=1e-13, atol=1e-14)


# ------------------------------------------------------------------- teacher tables


def _inputs(root):
    g, raw = _teacher_inputs(root)
    shutil.copy(g["formal_head_path"], root / "formal_head.npz")
    with np.load(root / "oof_view_logits.npz") as oof:
        arrays = dict(oof)
    # Informative local OOF logits so that each leave-one-fold-out temperature fit is interior.
    labels = np.array([r["label"] for r in json.loads(Path(g["manifest_path"]).read_bytes())["records"]
                       if r["split"] == "train"])
    noise = np.random.default_rng(12).normal(size=arrays["logits"][:, 1:].shape)
    arrays["logits"][:, 1:] = noise + 1.5 * np.eye(3)[labels][:, None]
    np.savez(root / "oof_view_logits.npz", **arrays)
    report_path = root / "teacher_report.json"
    report = json.loads(report_path.read_bytes())
    report["formal_raw_temperature"] = 0.8
    report["encoder_sha256"] = file_sha256(g["pretrained_state_path"])
    for name in ("formal_head.npz", "train_views.npz", "oof_view_logits.npz"):
        report["artifact_sha256"][name] = file_sha256(root / name)
    report_path.write_text(json.dumps(report))
    _refresh(root / "crop.npz", root)
    return g, raw


def _refresh(path, root):
    with np.load(path) as table:
        arrays = dict(table)
    metadata = json.loads(str(arrays["metadata"]))
    metadata["teacher_report_sha256"] = file_sha256(root / "teacher_report.json")
    arrays["metadata"] = json.dumps(metadata)
    np.savez(path, **arrays)


def test_confuser_tables_formal_and_sampled_exclude_the_label(tmp_path):
    g, raw = _inputs(tmp_path)
    manifest = Path(g["manifest_path"])
    paths = {source: tmp_path / f"edges_{source}.npz" for source in single_targets.CONFUSER_SOURCES}
    for source, path in paths.items():
        single_targets.edge_targets(manifest, tmp_path, path, source)
    tables = {source: dict(np.load(path)) for source, path in paths.items()}
    assert "confuser_source" not in json.loads(str(tables["oof"]["metadata"]))
    labels = tables["oof"]["labels"]
    formal = raw[:, 0].copy()
    formal[np.arange(len(labels)), labels] = -np.inf
    np.testing.assert_array_equal(tables["formal"]["confusers"], formal.argmax(-1))
    nominated = tables["oof"]["confusers"]
    sampled = tables["oof_frequency"]["confusers"]
    assert (sampled != labels).all() and (tables["formal"]["confusers"] != labels).all()
    for i, c in enumerate(sampled):
        assert np.delete(nominated, i).tolist().count(c) > 0
    for source in ("formal", "oof_frequency"):
        table = tables[source]
        assert json.loads(str(table["metadata"]))["confuser_source"] == source
        np.testing.assert_array_equal(table["valid_edges"], tables["oof"]["valid_edges"])
        expected = []
        for i, (y, c) in enumerate(zip(labels, table["confusers"])):
            m = raw[i, 1:, y] - raw[i, 1:, c]
            expected.append([0.5 * (1 + np.sign(m[j] - m[k])) for j, k in EDGE_PAIRS])
        np.testing.assert_array_equal(table["edge_targets"], expected)
    single_targets.edge_targets(manifest, tmp_path, tmp_path / "again.npz", "oof_frequency")
    np.testing.assert_array_equal(np.load(tmp_path / "again.npz")["confusers"], sampled)
    ids = tables["oof"]["image_ids"].tolist()
    order = np.random.default_rng(0).permutation(len(ids))
    shuffled = single_targets.sampled_confusers([ids[i] for i in order], labels[order], nominated[order], 3)
    np.testing.assert_array_equal(shuffled, sampled[order])
    many = single_targets.sampled_confusers([f"x{i}" for i in range(600)], np.zeros(600, int),
                                            np.repeat([0, 1, 2, 2], 150), 3)
    assert set(many) == {1, 2} and abs((many == 2).mean() - 2 / 3) < 0.07
    with pytest.raises(ValueError, match="no other image"):
        single_targets.sampled_confusers(["a", "b"], [0, 0], [1, 0], 3)


def test_gate_table_uses_lofo_local_temperature(tmp_path):
    g, _ = _inputs(tmp_path)
    single_targets.gate_targets(Path(g["manifest_path"]), tmp_path, tmp_path / "gate.npz")
    with np.load(tmp_path / "oof_view_logits.npz") as oof:
        local, folds = oof["logits"][:, 1:].astype(np.float64), oof["folds"]
    with np.load(tmp_path / "gate.npz") as table:
        gates, labels = table["gate_weights"], table["labels"]
        meta = json.loads(str(table["metadata"]))
    tau = single_targets.lofo_local_temperatures(local, labels, folds)
    expected = single_targets.entropy_gate(softmax(local / tau[:, None, None], axis=-1), labels)
    np.testing.assert_allclose(gates, expected, rtol=1e-6)
    assert meta["kind"] == "gate" and meta["lambda_mean"] == float(gates.astype(np.float64).mean())
    _, info = single_targets.local_temperatures(local, labels, folds, np.ones(len(labels)))
    assert info["local_by_fold"] == meta["local_by_fold"]


class _Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.norm1 = nn.LayerNorm(4)
        self.mix = nn.Linear(4, 4)

    def forward(self, x):
        h = self.norm1(x)
        return x + torch.tanh(self.mix(h)).mean(1, keepdim=True) + 0.1 * h


class _FakeViT(nn.Module):
    def __init__(self):
        super().__init__()
        self.patch = nn.Conv2d(3, 4, 14, 14)
        self.cls = nn.Parameter(torch.randn(1, 1, 4))
        self.blocks = nn.ModuleList([_Block(), _Block()])
        self.norm = nn.LayerNorm(4)

    def tokens(self, x):
        patches = self.patch(x).flatten(2).transpose(1, 2)
        return torch.cat((self.cls.expand(len(x), -1, -1), patches), 1)

    def forward_features(self, x):
        x = self.tokens(x)
        for block in self.blocks:
            x = block(x)
        x = self.norm(x)
        return {"x_norm_clstoken": x[:, 0], "x_norm_patchtokens": x[:, 1:]}


def test_teacher_gradcam_table_matches_explicit_gradient(tmp_path, monkeypatch):
    g, raw = _inputs(tmp_path)
    torch.manual_seed(2)
    encoder = _FakeViT().eval()
    rows = [r for r in json.loads(Path(g["manifest_path"]).read_bytes())["records"] if r["split"] == "train"]
    dataset = single_targets._OverviewDataset(rows, Path(g["image_root"]))
    pixels = torch.stack([dataset[i][0] for i in range(len(rows))])
    with torch.no_grad():
        cls = encoder.forward_features(pixels)["x_norm_clstoken"].numpy()
    arrays, meta = teacher.load_cache(g["teacher_view_cache"])
    arrays["features"][:, 0] = cls
    teacher.save_cache(g["teacher_view_cache"], arrays, meta)
    report_path = tmp_path / "teacher_report.json"
    report = json.loads(report_path.read_bytes())
    report["artifact_sha256"]["train_views.npz"] = file_sha256(g["teacher_view_cache"])
    report_path.write_text(json.dumps(report))
    monkeypatch.setattr(teacher, "load_dinov2_vitb14", lambda hub, weights: encoder)
    args = SimpleNamespace(manifest=Path(g["manifest_path"]), teacher_dir=tmp_path, out=tmp_path / "cam.npz",
                           image_root=Path(g["image_root"]), hub_dir=tmp_path, weights=Path(g["pretrained_state_path"]),
                           batch_size=5, num_workers=0, device="cpu")
    single_targets.gradcam_targets(args)
    with np.load(args.out) as table:
        cams, classes = table["cams"], table["classes"]
        meta = json.loads(str(table["metadata"]))
    np.testing.assert_array_equal(classes, raw[:, 0].argmax(-1))
    assert cams.shape == (len(rows), 32, 32) and meta["kind"] == "gradcam"
    with np.load(tmp_path / "formal_head.npz") as head:
        weight, bias = (torch.from_numpy(head[k]) for k in ("W", "b"))
    for i in (0, 7):
        x = encoder.blocks[0](encoder.tokens(pixels[i:i + 1])).detach()
        h = encoder.blocks[1].norm1(x).detach().requires_grad_()
        out = encoder.norm(x + torch.tanh(encoder.blocks[1].mix(h)).mean(1, keepdim=True) + 0.1 * h)
        score = (out[:, 0].double() @ weight.T + bias)[0, classes[i]]
        grad, = torch.autograd.grad(score, h)
        cam = (grad[0, 1:].mean(0) * h[0, 1:]).sum(-1).clamp_min(0).reshape(32, 32)
        np.testing.assert_allclose(cams[i], cam.detach().numpy(), rtol=1e-4, atol=1e-9)
    table = dict(np.load(args.out))
    cfg = {**g, "method": step3.EXPLAIN_KD, "method_params": {"kd_weight": 0.5, "scale_multiplier": 1.0},
           "region_targets_path": str(args.out)}
    batch = next(iter(make_loader(training.SingleImageTrainingData(cfg), 2, num_workers=0)))
    torch.testing.assert_close(batch["teacher_cam"], torch.from_numpy(table["cams"][:2]))
    report["encoder_sha256"] = "0" * 64
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="checkpoint"):
        single_targets.gradcam_targets(SimpleNamespace(**{**vars(args), "out": tmp_path / "other.npz"}))


# -------------------------------------------------- calibrations, configurations and training runs


def _gradcam_table(root, g):
    rows = [r for r in json.loads(Path(g["manifest_path"]).read_bytes())["records"] if r["split"] == "train"]
    metadata = {"kind": "gradcam", "manifest_sha256": file_sha256(g["manifest_path"]),
                "teacher_report_sha256": file_sha256(root / "teacher_report.json")}
    rng = np.random.default_rng(4)
    # Explain the first class whose GradCAM is nonzero for the seed-17 student on each overview.
    data = training.SingleImageTrainingData({**g, "method": "region_uniform", "region_targets_path": str(root / "crop.npz")})
    torch.manual_seed(17)
    model = SpatialStudent(3).float()
    views = torch.stack([data[i]["views"] for i in range(len(rows))])
    classes = []
    for i in range(len(rows)):
        out, features = model.forward_with_features(views[i:i + 1])
        nonzero = [c for c in range(3)
                   if step3.student_gradcam(out["s_over"], features, torch.tensor([c])).count_nonzero() > 0]
        classes.append(nonzero[0] if nonzero else 0)
    path = root / "cam.npz"
    np.savez(path, image_ids=[r["image_id"] for r in rows], labels=[r["label"] for r in rows],
             classes=classes, cams=rng.random((len(rows), 32, 32)).astype("f4"),
             metadata=json.dumps(metadata))
    return str(path)


@pytest.fixture(scope="module")
def prepared(tmp_path_factory):
    root = tmp_path_factory.mktemp("step3")
    patch = pytest.MonkeyPatch()
    patch.setattr(students, "build_student", SpatialStudent)
    g, raw = _inputs(root)
    manifest = Path(g["manifest_path"])
    for source in single_targets.CONFUSER_SOURCES:
        single_targets.edge_targets(manifest, root, root / f"edges_{source}.npz", source)
    single_targets.gate_targets(manifest, root, root / "gate.npz")
    targets = {"crop_replay": str(root / "crop.npz"), "region_uniform": str(root / "crop.npz"),
               "region_rld": str(root / "crop.npz"), "region_rank": str(root / "edges_oof.npz"),
               "edge_rank": str(root / "edges_oof.npz"), "roi_align": g["teacher_view_cache"],
               "explain_kd": _gradcam_table(root, g)}
    reports = {}
    for method, path in targets.items():
        out = root / f"{method}.json"
        training.calibrate(g, method, path, out, "cpu", 0)
        reports[method] = json.loads(out.read_bytes())
    ferkd_reports = {}
    for score_type in ("max", "true"):
        out = root / f"ferkd_replay_{score_type}.json"
        training.calibrate(g, "ferkd_replay", targets["crop_replay"], out, "cpu", 0, score_type=score_type)
        ferkd_reports[score_type] = json.loads(out.read_bytes())
    for method in (step3.ENTROPY_GATE, "control_region_ret"):
        with pytest.raises(ValueError, match="reuses"):
            training.calibrate(g, method, targets["crop_replay"], root / "invalid.json", "cpu", 0)
    yield SimpleNamespace(root=root, g=g, raw=raw, targets=targets, reports=reports, ferkd_reports=ferkd_reports)
    patch.undo()


def _main_config(p, method, x=0.25):
    g, reports, targets = p.g, p.reports, p.targets
    primary = "crop_replay" if method in REPLAY_RANK else step3.SCALE_SOURCE.get(method, method)
    cfg = {**g, "run_name": method, "method": method, "coef_a": reports[primary]["ratio"] * x,
           "method_params": {"kd_weight": 0.5, "scale_multiplier": x},
           "region_targets_path": targets[primary], "gradient_scale_path": str(p.root / f"{primary}.json")}
    if method in REPLAY_RANK:
        rank = REPLAY_RANK[method]
        cfg.update(coef_b=reports[rank]["ratio"], edge_targets_path=targets[rank],
                   rank_gradient_scale_path=str(p.root / f"{rank}.json"))
        cfg["method_params"]["rank_scale_multiplier"] = 1.0
    if method in step3.GATED:
        cfg["gate_targets_path"] = str(p.root / "gate.npz")
        if method == step3.BUDGET_UNIFORM:
            cfg["coef_a"] *= training.gate_mean(cfg["gate_targets_path"])
    return cfg


def _control_config(p, control, main):
    cfg = _main_config(p, main)
    cfg.update(run_name=f"{control}_{main}", method=control, method_params={"main": main, **cfg["method_params"]})
    if control in step3.CONFUSER_CONTROLS:
        cfg["control_targets_path"] = str(p.root / f"edges_{step3.CONFUSER_CONTROLS[control]}.npz")
    return cfg


def _run(cfg):
    record = train.run_training(cfg, device="cpu", num_workers=0, student_factory=SpatialStudent)
    history = json.loads((Path(cfg["output_dir"]) / cfg["run_name"] / "history.json").read_bytes())
    assert record["status"] == "completed"
    return record, history[0]


def test_calibrations_share_g_batches_and_initialization(prepared):
    reports = prepared.reports
    baseline = reports["crop_replay"]
    for method, report in reports.items():
        assert report["seed"] == 17 and report["ratio"] > 0 and report["method"] == method
        assert (report["image_ids"], report["initial_state_sha256"], report["global_norms"]) == (
            baseline["image_ids"], baseline["initial_state_sha256"], baseline["global_norms"])
        assert report["target_sha256"] == file_sha256(prepared.targets[method])


def _ferkd_config(p, score_type, multiplier):
    return {**p.g, "method": "ferkd_replay", "coef_a": p.ferkd_reports[score_type]["ratio"] * multiplier,
            "gradient_scale_path": str(p.root / f"ferkd_replay_{score_type}.json"),
            "region_targets_path": p.targets["crop_replay"],
            "method_params": {"kd_weight": 0.5, "scale_multiplier": multiplier, "score_type": score_type}}


@pytest.mark.parametrize("method", sorted(step3.MAIN_METHODS) + ["ferkd_replay_max"])
def test_step3_methods_train_with_checked_coefficients(prepared, method):
    score_type = "max" if method.endswith("_max") else "true"
    method = method.removesuffix("_max")
    cfg = (_ferkd_config(prepared, score_type, 0.25 if score_type == "max" else 1.0)
           if method == step3.FERKD_REPLAY else _main_config(prepared, method, 1.0))
    cfg["run_name"] = f"{method}_{score_type}"
    with pytest.raises(ValueError, match="calibration"):
        training.training_objective({**cfg, "coef_a": np.nextafter(cfg["coef_a"], np.inf)})
    if method == step3.FERKD_REPLAY:
        for field in ("seed", "initial_state_sha256", "image_ids", "global_norms", "scale_inputs", "target_sha256"):
            assert prepared.ferkd_reports[score_type][field] == prepared.reports["crop_replay"][field]
        other_rule = "true" if score_type == "max" else "max"
        for wrong_scale in ("crop_replay", f"ferkd_replay_{other_rule}"):
            path = prepared.root / f"{wrong_scale}.json"
            matching_coef = json.loads(path.read_bytes())["ratio"] * cfg["method_params"]["scale_multiplier"]
            with pytest.raises(ValueError, match="calibration"):
                training.training_objective({**cfg, "gradient_scale_path": str(path), "coef_a": matching_coef})
        with pytest.raises(ValueError, match="multiplier"):
            train.validate_config({**cfg, "method_params": {**cfg["method_params"], "scale_multiplier": 0.5}})
        data = training.SingleImageTrainingData(cfg)
        scores = baselines.ferkd_scores(torch.from_numpy(prepared.raw[:, 1:]).float().double(),
                                        torch.as_tensor([r["label"] for _, r in data.rows]), score_type, 0.8)
        torch.testing.assert_close(data.extra_targets["ferkd_plan"],
                                   baselines.ferkd_plan(scores, 0.15, 0.30, 0.95, apply_to="all"))
    if method in step3.GATED:
        with pytest.raises(ValueError, match="gate_targets_path"):
            train.validate_config({k: v for k, v in cfg.items() if k != "gate_targets_path"})
    record, entry = _run(cfg)
    assert record["initial_state_sha256"] == prepared.reports["crop_replay"]["initial_state_sha256"]
    parts = entry["loss_components"]
    assert parts["total"] == pytest.approx(parts["G"] + cfg["coef_a"] * parts[method], rel=2e-7)
    if method == step3.FERKD_REPLAY:
        assert sum(entry["ferkd_counts"].values()) == 16 * 9


def test_roi_alignment_requires_the_teacher_view_cache(prepared):
    cfg = _main_config(prepared, step3.ROI_ALIGN)
    with pytest.raises(ValueError, match="view cache"):
        training.SingleImageTrainingData({**cfg, "region_targets_path": prepared.targets["crop_replay"]})
    batch = next(iter(make_loader(training.SingleImageTrainingData(cfg), 3, num_workers=0)))
    arrays, _ = teacher.load_cache(prepared.g["teacher_view_cache"])
    torch.testing.assert_close(batch["teacher_crop_cls"], torch.from_numpy(arrays["features"][:3, 1:]).float())


CONTROL_CASES = ([(c, m) for c in sorted(step3.CONFUSER_CONTROLS) for m in ("region_rank", "edge_rank", *REPLAY_RANK)]
                 + [(c, m) for c in sorted(step3.TERM_CONTROLS) for m in step3.CONTROL_MAINS])


def _assert_control_inherits_main(main_cfg, cfg, main, term):
    for key in ("coef_a", "coef_b") if main in REPLAY_RANK else ("coef_a",):
        with pytest.raises(ValueError, match="calibration"):
            training.training_objective({**cfg, key: np.nextafter(cfg[key], np.inf)})
    main_record, main_entry = _run(main_cfg)
    record, entry = _run(cfg)
    assert entry["order_sha256"] == main_entry["order_sha256"]
    assert record["initial_state_sha256"] == main_record["initial_state_sha256"]
    parts = entry["loss_components"]
    if main in REPLAY_RANK:
        expected = parts["G"] + cfg["coef_a"] * parts["replay"] + cfg["coef_b"] * parts[term]
    else:
        expected = parts["G"] + cfg["coef_a"] * parts[term]
    assert parts["total"] == pytest.approx(expected, rel=2e-7)


@pytest.mark.parametrize("control,main", CONTROL_CASES)
def test_controls_inherit_main_coefficients_and_order(prepared, control, main):
    main_cfg = {**_main_config(prepared, main), "run_name": f"main_{main}"}
    cfg = _control_config(prepared, control, main)
    main_data, data = training.SingleImageTrainingData(main_cfg), training.SingleImageTrainingData(cfg)
    assert data.image_ids == main_data.image_ids and data.method == main
    if control in step3.CONFUSER_CONTROLS:
        with np.load(cfg["control_targets_path"]) as table:
            torch.testing.assert_close(data.extra_targets["confusers"], torch.from_numpy(table["confusers"]))
        with pytest.raises(ValueError, match="confuser source"):
            training.SingleImageTrainingData({**cfg, "control_targets_path": main_cfg.get(
                "edge_targets_path", main_cfg["region_targets_path"])})
    _assert_control_inherits_main(main_cfg, cfg, main, "ranking" if control in step3.CONFUSER_CONTROLS else control)


def test_control_and_step3_configuration_errors(prepared):
    cfg = _control_config(prepared, "control_formal_confuser", "edge_rank")
    with pytest.raises(ValueError, match="ranking main"):
        train.validate_config(_control_config(prepared, "control_formal_confuser", "region_rank")
                              | {"method_params": {"main": "region_uniform", "kd_weight": 0.5, "scale_multiplier": 0.25}})
    with pytest.raises(ValueError, match="main method"):
        train.validate_config({**cfg, "method_params": {**cfg["method_params"], "main": "crop_replay"}})
    with pytest.raises(ValueError, match="control_targets_path"):
        train.validate_config({k: v for k, v in cfg.items() if k != "control_targets_path"})
    with pytest.raises(ValueError, match="control_targets_path"):
        train.validate_config({**_control_config(prepared, "control_region_ret", "edge_rank"),
                               "control_targets_path": cfg["control_targets_path"]})
    main = _main_config(prepared, step3.REGION_RLD)
    with pytest.raises(ValueError, match="relative"):
        train.validate_config({**main, "coef_b": 0.1})
    with pytest.raises(ValueError, match="edge_targets_path"):
        train.validate_config({**main, "edge_targets_path": prepared.targets["edge_rank"]})
    assert train.validate_config(_main_config(prepared, "replay_edge_rank"))


@pytest.mark.parametrize("backbone,stages", [("mobilenet_v3_large", 12), ("efficientnet_b0", 6)])
def test_torchvision_students_run_every_step3_term_with_one_overview_encoding(backbone, stages):
    pytest.importorskip("torchvision")
    torch.manual_seed(0)
    model = students.SingleViewStudent(3, backbone, trainable_stages=stages).train()
    batch = {k: v.float() if v.is_floating_point() else v for k, v in _full_batch([(11, 7), (7, 11)]).items()}
    rng = torch.Generator().manual_seed(1)
    batch["views"] = torch.randn(2, 1, 3, 64, 64, generator=rng)
    batch["crop_views"] = torch.randn(2, 9, 3, 64, 64, generator=rng)
    batch["teacher_crop_cls"] = torch.randn(2, 9, 6, generator=rng)
    cases = [(m, None) for m in sorted(step3.MAIN_METHODS)] + [(c, "edge_rank") for c in sorted(step3.TERM_CONTROLS)]
    for method, main in cases:
        calls = []
        objective = (_step3_objective(method, 0.5) if main is None
                     else training._control_objective(method, main, 0.25, 0.5, 0.))
        with model.encoder.features.register_forward_pre_hook(lambda _, args: calls.append(args[0])):
            loss, _ = objective(model, batch, 1)
        assert torch.isfinite(loss) and torch.equal(calls[0], batch["views"][:, 0])
        assert len(calls) == (2 if method == step3.FERKD_REPLAY else 1)
        grads = torch.autograd.grad(loss, [p for p in model.encoder.parameters() if p.requires_grad])
        assert all(torch.isfinite(g).all() for g in grads)
    with torch.no_grad():
        deployed = model(batch["views"])["s_over"]
        out, _ = model.forward_with_features(batch["views"])
    torch.testing.assert_close(out["s_over"], deployed)
