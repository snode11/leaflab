from __future__ import annotations

import hashlib
import importlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock
from zipfile import ZIP_STORED, ZipFile

import numpy as np
from PIL import Image
import pytest
from scipy.special import logsumexp, softmax
import torch

from experiments.ravd import teacher, views, weights


def test_separable_linear_head_converges_in_float64():
    features = np.array([[3, 0], [2, 1], [0, 3], [1, 4], [-3, -2], [-2, -3]], dtype=np.float32)
    labels = np.repeat(np.arange(3), 2)
    W, b, info = teacher.fit_linear_head(features, labels, 3, 0.01)
    assert W.shape == (3, 2) and b.shape == (3,)
    assert W.dtype == b.dtype == np.float64
    logits = teacher.head_logits(features, W, b)
    assert logits.dtype == np.float64
    np.testing.assert_array_equal(logits.argmax(1), labels)
    expected = (logsumexp(logits, axis=1) - logits[np.arange(6), labels]).mean() + 0.005 * (W**2).sum()
    assert info["objective"] == pytest.approx(expected, abs=1e-14)
    assert info["nit"] > 0 and info["nfev"] >= info["nit"] and info["message"]


def test_optimizer_recipe_and_analytic_gradient(monkeypatch):
    rng = np.random.default_rng(18)
    features = rng.normal(size=(9, 4))
    labels = np.array([2, 1, 0, 1, 2, 1, 1, 0, 2])
    lam = 0.37
    scipy_minimize = teacher.minimize
    errors = []

    def reference(params):
        W, b = params[:12].reshape(3, 4), params[12:]
        logits = features @ W.T + b
        nll = logsumexp(logits, axis=1) - logits[np.arange(9), labels]
        return nll.mean() + lam * (W**2).sum() / 2

    def inspect_fit(fun, start, **kwargs):
        assert start.dtype == np.float64
        np.testing.assert_array_equal(start, np.zeros(15))
        assert kwargs["method"] == "L-BFGS-B" and kwargs["jac"] is True
        assert kwargs.get("bounds") is None
        assert kwargs["options"] == {"maxiter": 2000, "maxfun": 10000, "ftol": 1e-12,
                                     "gtol": 1e-7, "maxls": 50}
        p = rng.normal(size=15)
        loss, grad = fun(p)
        assert loss == pytest.approx(reference(p), abs=1e-14)
        step = 1e-6
        numerical = np.array([(reference(p + delta) - reference(p - delta)) / (2 * step)
                              for delta in step * np.eye(15)])
        errors.append(np.linalg.norm(numerical - grad) / np.linalg.norm(numerical))
        return scipy_minimize(fun, start, **kwargs)

    monkeypatch.setattr(teacher, "minimize", inspect_fit)
    teacher.fit_linear_head(features, labels, 3, lam)
    assert len(errors) == 1 and errors[0] < 1e-6


def test_abnormal_optimizer_failure_is_reported_without_retry(monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        return SimpleNamespace(success=False, status=2, message="fixture abnormal termination")

    monkeypatch.setattr(teacher, "minimize", fail)
    with pytest.raises(RuntimeError, match="fixture abnormal termination"):
        teacher.fit_linear_head([[1], [-1]], [0, 1], 2, 0.01)
    assert len(calls) == 1


def test_limit_stop_gets_one_logged_continuation_from_last_point(monkeypatch):
    starts = []
    last_point = np.array([0.5, -0.5, 0.25, -0.25])

    def limited_then_converged(fun, x0, **kwargs):
        starts.append(np.array(x0))
        if len(starts) == 1:
            return SimpleNamespace(success=False, status=1, message="fixture iteration limit", x=last_point)
        return SimpleNamespace(success=True, status=0, message="converged", x=last_point,
                               nit=3, nfev=4, fun=0.1)

    monkeypatch.setattr(teacher, "minimize", limited_then_converged)
    _, _, info = teacher.fit_linear_head([[1], [-1]], [0, 1], 2, 0.01)
    assert len(starts) == 2
    np.testing.assert_array_equal(starts[0], 0.0)
    np.testing.assert_array_equal(starts[1], last_point)
    assert info["continued"] is True and info["first_attempt_message"] == "fixture iteration limit"


def test_second_limit_stop_is_an_error(monkeypatch):
    calls = []

    def always_limited(fun, x0, **kwargs):
        calls.append(1)
        return SimpleNamespace(success=False, status=1, message="fixture iteration limit", x=np.zeros(4))

    monkeypatch.setattr(teacher, "minimize", always_limited)
    with pytest.raises(RuntimeError, match="fixture iteration limit"):
        teacher.fit_linear_head([[1], [-1]], [0, 1], 2, 0.01)
    assert len(calls) == 2


def test_large_lambda_shrinks_weights_and_preserves_bias_priors():
    labels = np.repeat([0, 1, 2], [6, 3, 1])
    prior = np.array([0.6, 0.3, 0.1])
    features = np.eye(3)[labels] - prior
    W, b, _ = teacher.fit_linear_head(features, labels, 3, 1e5)
    assert np.linalg.norm(W) < 1e-5
    np.testing.assert_allclose(softmax(b), prior, rtol=0, atol=1e-5)


def test_lambda_selection_orders_by_correct_then_nll_then_larger_lambda(monkeypatch):
    train = np.arange(24).reshape(6, 4)
    labels = np.array([1, 0, 1, 0, 1, 0])
    val = np.eye(4)
    truth = np.array([0, 0, 0, 1])
    grid = (0.1, 1.0, 0.001, 0.01)
    probabilities = {
        0.1: [0.7, 0.7, 0.4, 0.65], 1.0: [0.6, 0.6, 0.05, 0.6],
        0.001: [0.99, 0.99, 0.49, 0.49], 0.01: [0.7, 0.7, 0.4, 0.65],
    }
    fitted = {}

    def fit(x, y, num_classes, lam):
        assert num_classes == 2 and lam not in fitted
        np.testing.assert_array_equal(x, train)
        np.testing.assert_array_equal(y, labels)
        p = np.asarray(probabilities[lam])
        p0 = np.where(truth == 0, p, 1 - p)
        W = np.stack((np.log(p0), np.log1p(-p0)))
        fitted[lam] = W
        return W, np.zeros(2), {}

    monkeypatch.setattr(teacher, "fit_linear_head", fit)
    selected, (W, b), table = teacher.select_lambda(train, labels, val, truth, 2, grid)
    assert tuple(fitted) == tuple(row["lambda"] for row in table) == grid
    assert selected == 0.1 and W is fitted[selected]
    np.testing.assert_array_equal(b, [0, 0])
    for row in table:
        p = np.array(probabilities[row["lambda"]])
        hits = p > 0.5
        assert row["correct"] == hits.sum() and row["accuracy"] == hits.mean()
        assert row["macro_recall"] == (hits[:3].mean() + hits[3]) / 2
        assert row["nll"] == pytest.approx(-np.log(p).mean(), abs=1e-14)
    assert table[2]["nll"] < table[0]["nll"] < table[1]["nll"]
    assert table[3]["nll"] == table[0]["nll"]


def test_real_default_grid_has_exact_tie_and_ignores_unsupported_validation_class():
    assert teacher.LAMBDA_GRID == (1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0)
    features = np.zeros((3, 1))
    selected, (W, b), table = teacher.select_lambda(features, [0, 1, 2], features, [0, 0, 1], 3)
    assert selected == 1.0 and len(table) == 7
    np.testing.assert_array_equal(W, np.zeros((3, 1)))
    np.testing.assert_array_equal(b, np.zeros(3))
    for row in table:
        assert row["correct"] == 2 and row["accuracy"] == 2 / 3 and row["macro_recall"] == 0.5
        assert row["nll"] == pytest.approx(np.log(3), abs=1e-15)


def test_cross_fitting_uses_exact_training_and_calibration_rows(monkeypatch):
    features, labels, folds = [], [], []
    for k, matching in enumerate([6, 7, 8, 9, 6]):
        for label, sign in enumerate([-1, 1]):
            features.extend([[sign]] * 10)
            labels.extend([label] * matching + [1 - label] * (10 - matching))
            folds.extend([k] * 10)
    features = np.column_stack((np.ravel(features), np.arange(len(labels)) / 1000))
    order = np.random.default_rng(52).permutation(len(folds))
    features, labels, folds = (np.asarray(v)[order] for v in (features, labels, folds))
    real_fit, real_temperature = teacher.fit_linear_head, weights.fit_temperature
    fits, calibrations = [], []

    def fit(x, y, num_classes, lam):
        fits.append((x.copy(), y.copy(), num_classes, lam))
        return real_fit(x, y, num_classes, lam)

    def temperature(logits, y):
        calibrations.append((logits.copy(), y.copy()))
        return real_temperature(logits, y)

    monkeypatch.setattr(teacher, "fit_linear_head", fit)
    monkeypatch.setattr(weights, "fit_temperature", temperature)
    heads = teacher.cross_fit_heads(features, labels, folds, 2, 0.05)
    assert len(heads) == len(fits) == len(calibrations) == 5
    teacher.assert_cross_fit_disjoint(heads, folds)
    for k, head in enumerate(heads):
        held_out = folds == k
        assert head["fold"] == k
        np.testing.assert_array_equal(head["train_indices"], np.flatnonzero(~held_out))
        np.testing.assert_array_equal(fits[k][0], features[~held_out])
        np.testing.assert_array_equal(fits[k][1], labels[~held_out])
        assert fits[k][2:] == (2, 0.05)
        np.testing.assert_array_equal(calibrations[k][0], features[held_out] @ head["W"].T + head["b"])
        np.testing.assert_array_equal(calibrations[k][1], labels[held_out])
        assert np.isfinite(head["tau"]) and head["tau"] > 0
    taus = [h["tau"] for h in heads]
    assert max(taus) > min(taus)
    assert teacher.formal_raw_temperature(heads) == pytest.approx(sum(taus) / 5, rel=1e-15)


def test_cross_fit_propagates_unusable_fold_temperature():
    features = np.tile([[-1.0], [1.0]], (5, 1))
    labels = np.tile([0, 1], 5)
    folds = np.repeat(np.arange(5), 2)
    with pytest.raises(RuntimeError, match="temperature fit failed or hit a bound"):
        teacher.cross_fit_heads(features, labels, folds, 2, 100.0)


def _distinct_heads(folds):
    return [{"fold": k, "train_indices": np.flatnonzero(folds != k), "tau": k + 0.5,
             "W": np.array([[k + 1, -1], [2, k - 1]]), "b": np.array([3 * k, -k])}
            for k in range(5)]


@pytest.mark.parametrize("damage", ["leak", "missing_row", "duplicate_row", "duplicate_fold", "missing_fold"])
def test_cross_fit_assertion_rejects_incorrect_membership(damage):
    folds = np.tile(np.arange(5), 2)
    heads = _distinct_heads(folds)
    if damage == "leak":
        heads[0]["train_indices"][0] = 0
    elif damage == "missing_row":
        heads[0]["train_indices"] = heads[0]["train_indices"][1:]
    elif damage == "duplicate_row":
        heads[0]["train_indices"][0] = heads[0]["train_indices"][1]
    elif damage == "duplicate_fold":
        heads[0]["fold"] = 1
    else:
        heads.pop()
    with pytest.raises(AssertionError):
        teacher.assert_cross_fit_disjoint(heads, folds)


def test_oof_scores_each_view_with_the_named_fold_even_if_heads_are_reordered():
    folds = np.array([3, 0, 2, 4, 1, 1, 4, 2, 0, 3])
    heads = _distinct_heads(folds)
    features = np.arange(200, dtype=np.float32).reshape(10, 10, 2)
    logits, tau = teacher.out_of_fold_view_logits(features, folds, heads[::-1])
    assert logits.shape == (10, 10, 2) and tau.shape == (10,)
    assert logits.dtype == tau.dtype == np.float64
    for i, k in enumerate(folds):
        x, y = features[i].T
        expected = np.column_stack(((k + 1) * x - y + 3 * k, 2 * x + (k - 1) * y - k))
        np.testing.assert_array_equal(logits[i], expected)
    np.testing.assert_array_equal(tau, folds + 0.5)


def test_fold_accuracy_gap_is_signed_and_indexed_by_fold():
    features, labels = np.array([[-1], [1], [-2], [2]]), np.array([0, 1, 0, 1])
    formal_W, b = np.zeros((2, 1)), np.zeros(2)
    heads = [{"fold": k, "W": np.array([[-s], [s]]), "b": b}
             for k, s in enumerate([1, -1, 0, 1, -1])]
    gaps = teacher.fold_accuracy_gap(heads[::-1], formal_W, b, features, labels)
    np.testing.assert_array_equal(gaps, [0.5, -0.5, 0, 0.5, -0.5])


class StubEncoder(torch.nn.Module):
    def forward_features(self, x):
        assert not self.training and torch.is_inference_mode_enabled()
        return {"x_norm_clstoken": x.mean(dim=(-2, -1)), "other_token": x[:, :, 0, 0] * 0}


def test_extraction_preserves_cls_values_batch_order_and_dtype():
    encoder = StubEncoder().train()
    x = torch.arange(72, dtype=torch.float64).reshape(3, 3, 4, 2).requires_grad_()
    features = teacher.extract_cls_features(encoder, iter((x[:2], x[2:])), "cpu")
    assert features.dtype == np.float32 and features.shape == (3, 3)
    np.testing.assert_array_equal(features, x.detach().numpy().mean(axis=(2, 3)))
    assert x.grad is None and not encoder.training
    with pytest.raises(TypeError, match="input tensor"):
        teacher.extract_cls_features(encoder, [(x, torch.tensor([0, 1, 0]))], "cpu")
    with pytest.raises(ValueError, match="empty"):
        teacher.extract_cls_features(encoder, iter(()), "cpu")


def test_torchvision_cls_uses_first_encoded_token_and_bypasses_heads():
    x = torch.arange(24, dtype=torch.float32).reshape(2, 3, 2, 2)
    patches = x.flatten(2).transpose(1, 2)
    encoded = 100 + torch.arange(30, dtype=torch.float32).reshape(2, 5, 3)
    model = torch.nn.Module()
    model._process_input = Mock(return_value=patches)
    model.class_token = torch.nn.Parameter(torch.tensor([[[4., 7., -2.]]]))
    model.encoder = Mock(return_value=encoded)
    model.heads = Mock(side_effect=AssertionError("classification head called"))

    result = teacher.TorchvisionViTCLS(model).forward_features(x)

    model._process_input.assert_called_once_with(x)
    model.encoder.assert_called_once()
    tokens, = model.encoder.call_args.args
    assert torch.equal(tokens[:, :1], model.class_token.expand(2, -1, -1))
    assert torch.equal(tokens[:, 1:], patches)
    assert result.keys() == {"x_norm_clstoken"}
    assert torch.equal(result["x_norm_clstoken"], encoded[:, 0])
    model.heads.assert_not_called()


def test_tv_loader_uses_local_cpu_state_dict_and_checks_image_size(tmp_path, monkeypatch):
    path = tmp_path / "vit_b_16-c867db91.pth"
    state = {"weight": torch.tensor([[4., 3.]]), "bias": torch.tensor([2.])}
    torch.save(state, path)
    model = torch.nn.Linear(2, 1)
    model.image_size = 224
    build = Mock(return_value=model)
    read = Mock(wraps=torch.load)
    restore = Mock(wraps=model.load_state_dict)
    monkeypatch.setitem(sys.modules, "torchvision", SimpleNamespace(models=SimpleNamespace(vit_b_16=build)))
    monkeypatch.setattr(torch, "load", read)
    monkeypatch.setattr(model, "load_state_dict", restore)

    encoder = teacher.load_tv_vit_b16(path)
    assert isinstance(encoder, teacher.TorchvisionViTCLS) and encoder.model is model
    build.assert_called_once_with(weights=None)
    read.assert_called_once_with(path, map_location="cpu")
    restore.assert_called_once()
    assert restore.call_args.kwargs == {"strict": True}
    assert all(torch.equal(model.state_dict()[name], tensor) for name, tensor in state.items())

    model.image_size = 384
    with pytest.raises(AssertionError, match="224"):
        teacher.load_tv_vit_b16(path)


def test_only_tv_loader_requires_torchvision(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "torchvision", None)
    offline_teacher = importlib.reload(teacher)
    with pytest.raises(ImportError, match="tv_vit_b16 requires torchvision"):
        offline_teacher.load_tv_vit_b16(tmp_path / "weights.pth")


def test_encoder_sees_distinct_center_crop_and_aligned_overview(tmp_path):
    path = tmp_path / "border.png"
    image = Image.new("RGB", (448, 112), "black")
    image.paste("red", (0, 0, 112, 112))
    image.paste("red", (336, 0, 448, 112))
    image.save(path)
    oriented = views.load_oriented_rgb(path)
    center = views.normalize(views.teacher_center_crop(views.to_float_tensor(oriented)))
    aligned = views.teacher_views(oriented)
    cls = teacher.extract_cls_features(StubEncoder(), (center[None], aligned), "cpu")
    assert cls.shape == (11, 3)
    expected = torch.zeros(2, 3, 448, 448)
    expected[1, 0, :, :112] = expected[1, 0, :, -112:] = 1
    np.testing.assert_array_equal(cls[:2], views.normalize(expected).mean(dim=(-2, -1)).numpy())
    assert cls[0, 0] < 0 < cls[1, 0]


@pytest.fixture
def cache_data():
    features = np.arange(60, dtype=np.float32).reshape(2, 10, 3)
    W = np.arange(6, dtype=np.float64).reshape(2, 3)
    arrays = {"features": features, "logits": teacher.head_logits(features, W, np.zeros(2))}
    sizes = [[11, 17], [16, 9]]
    meta = {"dataset": "synthetic", "split": "train", "image_ids": ["z", "a"], "labels": [1, 0],
            "oriented_sizes": sizes, "view_boxes": [[list(b) for b in views.grid_boxes(*s)] for s in sizes],
            "class_order_sha256": hashlib.sha256(b"cat,dog").hexdigest(),
            "encoder_sha256": hashlib.sha256(b"synthetic encoder").hexdigest(),
            "head_sha256": hashlib.sha256(W.tobytes() + np.zeros(2).tobytes()).hexdigest(),
            "split_manifest_sha256": hashlib.sha256(b"train:z=1,a=0").hexdigest(),
            "code_sha256": {Path(m.__file__).name: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                            for m in (teacher, views)}}
    return arrays, meta


@pytest.mark.parametrize("split", ["train", "val"])
def test_cache_roundtrip_includes_provenance_and_uncompressed_arrays(tmp_path, cache_data, split):
    path = tmp_path / "cache" / "teacher.npz"
    arrays, meta = cache_data
    meta.update(split=split, labels=np.asarray(meta["labels"], dtype=np.int64))
    teacher.save_cache(path, arrays, meta)
    saved, restored = teacher.load_cache(path, expected_image_ids=["z", "a"])
    assert restored == {**meta, "labels": [1, 0], "preprocessing_id": views.PREPROCESSING_ID}
    assert saved.keys() == arrays.keys()
    manifest = json.loads(path.with_suffix(".json").read_text())
    assert manifest["npz_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest["meta"] == restored
    for name, array in arrays.items():
        assert manifest["arrays"][name] == {"shape": list(array.shape), "dtype": str(array.dtype)}
        assert saved[name].dtype == array.dtype
        np.testing.assert_array_equal(saved[name], array)
    with ZipFile(path) as archive:
        assert all(member.compress_type == ZIP_STORED for member in archive.infolist())
    assert set(path.parent.iterdir()) == {path, path.with_suffix(".json")}


def test_cache_accepts_only_registered_preprocessing_strings(tmp_path, cache_data):
    path = tmp_path / "features.npz"
    arrays, meta = cache_data
    recipe = views.preprocessing_id(224)
    teacher.save_cache(path, arrays, {**meta, "preprocessing_id": recipe})
    _, restored = teacher.load_cache(path)
    assert restored["preprocessing_id"] == recipe
    for invalid in (views.preprocessing_id(384), np.asarray([recipe])):
        with pytest.raises(ValueError, match="preprocessing_id"):
            teacher.save_cache(path, arrays, {**meta, "preprocessing_id": invalid})


def test_cache_rejects_wrong_image_order_and_one_byte_corruption(tmp_path, cache_data):
    path = tmp_path / "scores.npz"
    teacher.save_cache(path, *cache_data)
    with pytest.raises(ValueError, match="image_ids"):
        teacher.load_cache(path, expected_image_ids=["a", "z"])
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 1
    path.write_bytes(raw)
    with pytest.raises(ValueError, match="SHA256"):
        teacher.load_cache(path)


@pytest.mark.parametrize("field", ["shape", "dtype", "names"])
def test_cache_checks_manifest_against_npz(tmp_path, cache_data, field):
    path = tmp_path / "cache.npz"
    teacher.save_cache(path, *cache_data)
    sidecar = path.with_suffix(".json")
    manifest = json.loads(sidecar.read_text())
    if field == "names":
        del manifest["arrays"]["logits"]
    else:
        manifest["arrays"]["features"][field] = [20, 3] if field == "shape" else "float64"
    sidecar.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match=field):
        teacher.load_cache(path)


@pytest.mark.parametrize("split", ["test", "other", None])
def test_split_lock_precedes_all_cache_writes(tmp_path, cache_data, split):
    arrays, _ = cache_data
    with pytest.raises(ValueError, match="split"):
        teacher.save_cache(tmp_path / "cache.npz", arrays, {"split": split})
    assert list(tmp_path.iterdir()) == []


def test_cache_requires_provenance_and_rejects_object_arrays(tmp_path, cache_data):
    path = tmp_path / "cache.npz"
    arrays, meta = cache_data
    with pytest.raises(ValueError, match="encoder_sha256"):
        teacher.save_cache(path, arrays, {k: v for k, v in meta.items() if k != "encoder_sha256"})
    with pytest.raises(ValueError, match="preprocessing_id"):
        teacher.save_cache(path, arrays, {**meta, "preprocessing_id": "different recipe"})
    with pytest.raises(ValueError, match="object"):
        teacher.save_cache(path, {"objects": np.array([object()])}, meta)
    assert list(tmp_path.iterdir()) == []


def test_failed_replacement_preserves_prior_cache(tmp_path, cache_data, monkeypatch):
    path = tmp_path / "cache.npz"
    arrays, meta = cache_data
    teacher.save_cache(path, arrays, meta)
    original = {p: p.read_bytes() for p in tmp_path.iterdir()}
    replace = Path.replace

    def fail_npz(self, target):
        if target == path:
            raise OSError("fixture failed to publish NPZ")
        return replace(self, target)

    monkeypatch.setattr(Path, "replace", fail_npz)
    with pytest.raises(OSError, match="publish NPZ"):
        teacher.save_cache(path, {"features": arrays["features"] + 1}, {**meta, "split": "val"})
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == original
    saved, restored = teacher.load_cache(path)
    assert restored["split"] == "train"
    np.testing.assert_array_equal(saved["features"], arrays["features"])


def test_concurrent_cache_writers_publish_matching_metadata(tmp_path, cache_data):
    path = tmp_path / "cache.npz"
    _, meta = cache_data
    start = Barrier(2)

    def write_and_read(value):
        start.wait()
        teacher.save_cache(path, {"data": np.full((2, 1), value)}, {**meta, "value": value})
        arrays, restored = teacher.load_cache(path)
        np.testing.assert_array_equal(arrays["data"], np.full((2, 1), restored["value"]))

    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(write_and_read, (1, 2)))
