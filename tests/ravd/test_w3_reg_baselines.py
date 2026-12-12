"""W3 loss, cross-fold target, calibration and queue contracts."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest
from scipy.special import entr, softmax
import torch
import torch.nn.functional as F

from analysis.ravd_replay import FORBIDDEN_RUN_DIRS, e4_mech_jobs as e4, w3_reg_baselines_jobs as w3
from experiments.ravd import losses, objectives, single_flip, single_targets, single_training, students, train
from experiments.ravd.data.dataset import file_sha256
from tests.ravd.test_e4_mech import _make_dataset
from tests.ravd.test_replay_version_c import BNStudent
from tools.gpu_pool import load_pool_jobs


def test_smoothed_hard_loss_and_global_kd():
    rng = torch.Generator().manual_seed(17)
    over, pooled, teacher = (torch.randn(3, 4, dtype=torch.float64, generator=rng) for _ in range(3))
    over.requires_grad_()
    pooled.requires_grad_()
    y = torch.tensor([2, 0, 1])
    out, batch = {"s_over": over, "pooled": pooled}, {"y": y, "t_glob": teacher}
    targets = 0.9 * F.one_hot(y, 4).to(over) + 0.1 / 4
    hard = -0.5 * (targets * (over.log_softmax(-1) + pooled.log_softmax(-1))).sum(-1).mean()
    fused = 0.5 * (over.softmax(-1) + pooled.softmax(-1))
    kd = 16 * F.kl_div((fused.log() / 4).log_softmax(-1), (teacher / 4).softmax(-1), reduction="batchmean")
    expected = 0.75 * hard + 0.25 * kd
    total, terms = objectives.build_objective("A", {"kd_weight": 0.25, "label_smoothing": 0.1}, 0, 0)(out, batch, 1)
    torch.testing.assert_close(losses.hard_loss(over, pooled, y, label_smoothing=0.1), hard)
    torch.testing.assert_close(total, expected)
    torch.testing.assert_close(torch.autograd.grad(total, (over, pooled)), torch.autograd.grad(expected, (over, pooled)))
    assert terms == pytest.approx({"H": hard.item(), "K": kd.item()}, rel=1e-12)

    plain = 0.5 * (F.cross_entropy(over, y) + F.cross_entropy(pooled, y))
    assert torch.equal(plain, losses.hard_loss(over, pooled, y))
    assert torch.equal(plain, losses.hard_loss(over, pooled, y, label_smoothing=0.0))
    base, base_terms = objectives.build_objective("A", {"kd_weight": 0.25}, 0, 0)(out, batch, 1)
    zero, zero_terms = objectives.build_objective("A", {"kd_weight": 0.25, "label_smoothing": 0.0}, 0, 0)(out, batch, 1)
    assert torch.equal(base, zero) and base_terms == zero_terms
    assert base_terms["K"] == terms["K"]


@pytest.mark.parametrize("value", [-0.1, 1.0, float("nan"), float("inf"), True, "0.1"])
def test_invalid_label_smoothing(value):
    with pytest.raises(ValueError, match="label_smoothing"):
        objectives.build_objective("A", {"label_smoothing": value}, 0, 0)


def test_existing_g_modern_config_hash():
    job = e4.MechJob("cub", "G_modern", "A", "val_recal", 101)
    cfg = e4.config_for(job, e4.CHERN_DEFAULTS["cub"], {}, Path("."), ".")
    assert cfg["method_params"] == {"kd_weight": 0.25}
    assert train.config_sha256(cfg) == "943a10494c5e9fe0eb52a5289dd3ac2c4dde6964a8e55b04edefba55c5864fea"


def test_helper_excludes_entire_fold_and_checks_inputs():
    probs = np.random.default_rng(17).dirichlet([1, 2, 3], size=(7, 9))
    labels = np.array([1, 0, 0, 1, 0, 0, 1])
    folds = np.array([2, 0, 1, 1, 0, 2, 1])
    means, counts = single_targets.compute_crop_class_mean(probs, labels, folds)
    np.testing.assert_array_equal(counts, [2, 2, 3, 1, 2, 3, 1])
    altered = probs.copy()
    altered[[1, 4]] = [0, 0, 1]
    changed, _ = single_targets.compute_crop_class_mean(altered, labels, folds)
    np.testing.assert_array_equal(changed[[1, 4]], means[[1, 4]])
    assert not np.allclose(changed[2], means[2])
    for bad_probs, bad_labels, bad_folds in (
        (probs[:, 0], labels, folds), (probs[:, :8], labels, folds), (probs, labels[:-1], folds),
        (probs, labels, folds[:, None]), (probs, labels, np.zeros_like(folds)),
        (probs, np.arange(7), folds),
    ):
        with pytest.raises(ValueError):
            single_targets.compute_crop_class_mean(bad_probs, bad_labels, bad_folds)


@pytest.fixture(scope="module")
def prepared(tmp_path_factory):
    root = tmp_path_factory.mktemp("w3")
    paths = {ds: _make_dataset(root, ds, n_train=100) for ds in ("cub", "aircraft")}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(students, "build_student", BNStudent)
        for ds, row in paths.items():
            base = e4.calibration_base_config(ds, row, output_dir=str(root / "runs"))
            single_training.calibrate(base, "region_uniform", Path(row["region_targets_path"]),
                                      Path(row["region_uniform_scale_path"]), "cpu", 0)
    spec = root / "paths.json"
    spec.write_text(json.dumps(paths))
    assert w3.main(["prepare-all", "--spec", str(spec), "--targets-dir", str(root / "targets"),
                    "--out", str(root / "configs"), "--runs-dir", str(root / "runs")]) == 0
    return root


def _config(root, arm, ds="cub"):
    return train.validate_config(root / "configs" / f"w3_reg_baselines_{ds}_dinov2_mnv3l_{arm}_s101.json")


@pytest.mark.parametrize("ds", ["cub", "aircraft"])
def test_class_mean_table_and_flip(prepared, ds):
    cfg = _config(prepared, "region_uniform_class_mean", ds)
    rows = [r for r in json.loads(Path(cfg["manifest_path"]).read_bytes())["records"] if r["split"] == "train"]
    labels, folds = (np.array([r[key] for r in rows]) for key in ("label", "fold"))
    teacher_dir = Path(cfg["formal_head_path"]).parent
    with (np.load(cfg["control_targets_path"]) as table, np.load(cfg["region_targets_path"]) as crop,
          np.load(teacher_dir / "formal_view_logits.npz") as formal):
        meta = json.loads(str(table["metadata"]))
        assert meta == {
            "kind": "crop_class_mean", "label_source": "class_mean_cross_fold", "T": 4,
            "teacher_report_sha256": file_sha256(teacher_dir / "teacher_report.json"),
            "manifest_sha256": file_sha256(cfg["manifest_path"]), "n_train": len(rows),
            "temperature_selection": json.loads(str(crop["metadata"]))["temperature_selection"],
            "min_donor_count": int(table["donor_counts"].min()),
        }
        assert table["image_ids"].tolist() == [r["image_id"] for r in rows]
        np.testing.assert_array_equal(table["labels"], labels)
        np.testing.assert_array_equal(table["tau"], crop["tau"])
        q = softmax(formal["logits"][:, 1:] / (4 * crop["tau"][:, None, None]), axis=-1)
        stored, counts = table["region_targets"], table["donor_counts"]
        assert stored.shape == q.shape and stored.dtype == np.float32
        assert counts.shape == labels.shape and counts.dtype.kind in "iu"
        for i in range(len(rows)):
            donors = (labels == labels[i]) & (folds != folds[i])
            assert counts[i] == donors.sum()
            expected = q[donors].mean(axis=(0, 1), dtype=np.float64)
            np.testing.assert_array_equal(stored[i, 0], (expected / expected.sum()).astype(np.float32))
        np.testing.assert_array_equal(stored, np.broadcast_to(stored[:, :1], stored.shape))
        np.testing.assert_allclose(stored.sum(-1), 1, atol=1e-6)
    data = single_training.SingleImageTrainingData(cfg)
    assert torch.equal(data.targets, torch.from_numpy(stored))
    sample = data[0]
    assert torch.equal(single_flip.mirror_sample(sample)["region_targets"], sample["region_targets"])


@pytest.mark.parametrize("field", ["region_targets", "donor_counts", "label_source", "T", "manifest_sha256"])
def test_loader_rejects_tampered_control(prepared, tmp_path, field):
    cfg = _config(prepared, "region_uniform_class_mean")
    with np.load(cfg["control_targets_path"]) as table:
        arrays = dict(table)
    if field == "region_targets":
        arrays[field][0, 0] = np.roll(arrays[field][0, 0], 1)
    elif field == "donor_counts":
        arrays[field][0] += 1
    else:
        meta = json.loads(str(arrays["metadata"]))
        meta[field] = 1 if field == "T" else "incorrect"
        arrays["metadata"] = json.dumps(meta)
    path = tmp_path / "tampered.npz"
    np.savez(path, **arrays)
    with pytest.raises(ValueError):
        single_training.SingleImageTrainingData({**cfg, "control_targets_path": str(path)})
    del cfg["control_targets_path"]
    with pytest.raises(ValueError, match="control_targets_path"):
        train.validate_config(cfg)


def test_prepared_matrix_and_pool(prepared):
    directory = prepared / "configs"
    manifest = json.loads((directory / "manifest.json").read_bytes())
    queue_path = directory / "queue.json"
    queue = json.loads(queue_path.read_bytes())
    rows = manifest["jobs"]
    assert manifest["schema"] == "ravd_w3_reg_baselines_v1"
    assert (queue["schema"], queue["queue_name"]) == ("ravd_job_queue_v1", "w3_reg_baselines")
    arms = ("G_modern_ls", "region_uniform_class_mean")
    expected = {(ds, arm, seed) for ds in ("cub", "aircraft") for arm in arms for seed in (101, 211, 307, 401, 503)}
    assert len(rows) == 20 and {(r["dataset"], r["arm"], r["seed"]) for r in rows} == expected
    assert {p.name for p in directory.iterdir()} == {"manifest.json", "queue.json", *(r["config"] for r in rows)}
    jobs = load_pool_jobs([queue_path], [], [])
    assert len(jobs) == 20 and {j["run_name"] for j in jobs} == {r["run_name"] for r in rows}
    paths = json.loads((prepared / "paths.json").read_bytes())
    for row in rows:
        ds, arm, seed = row["dataset"], row["arm"], row["seed"]
        cfg = train.validate_config(directory / row["config"])
        assert row["config"] == cfg["run_name"] + ".json"
        baseline = e4._modern_base_fields(ds, paths[ds], seed=seed, run_name=row["run_name"], output_dir=str(prepared / "runs"))
        assert {key: cfg[key] for key in baseline} == baseline
        assert cfg["val_bn_recal"] is True and cfg["selection_source"] == "recal" and cfg["coef_b"] == 0
        if arm == "G_modern_ls":
            assert cfg["method"] == row["method"] == "A" and cfg["coef_a"] == 0
            assert cfg["method_params"] == {"kd_weight": 0.25, "label_smoothing": 0.1}
        else:
            assert cfg["method"] == row["method"] == arm
            assert cfg["method_params"] == {"kd_weight": 0.25, "scale_multiplier": 0.25}
            assert cfg["gradient_scale_path"] == paths[ds]["region_uniform_scale_path"]
            assert cfg["coef_a"] == 0.25 * json.loads(Path(cfg["gradient_scale_path"]).read_bytes())["ratio"]
            assert cfg["region_targets_path"] == paths[ds]["region_targets_path"]
            assert Path(cfg["control_targets_path"]) == prepared / "targets" / f"{ds}_crop_class_mean.npz"
            single_training.check_calibrations(cfg)


def test_target_commands_and_custom_smoothing(prepared, tmp_path, monkeypatch):
    cfg = _config(prepared, "region_uniform_class_mean")
    standalone = tmp_path / "class_mean.npz"
    monkeypatch.setattr(sys, "argv", ["single_targets", "crop_class_mean", "--manifest", cfg["manifest_path"],
                                      "--teacher-dir", str(Path(cfg["formal_head_path"]).parent), "--out", str(standalone)])
    single_targets.main()
    with np.load(standalone) as actual, np.load(cfg["control_targets_path"]) as expected:
        assert set(actual.files) == set(expected.files)
        for key in expected.files:
            np.testing.assert_array_equal(actual[key], expected[key])
    args = ["--spec", str(prepared / "paths.json"), "--targets-dir", str(prepared / "targets")]
    assert w3.main(["class-mean-targets", *args]) == 0
    assert w3.main(["generate", *args, "--out", str(tmp_path / "configs"), "--runs-dir", str(prepared / "runs"),
                    "--label-smoothing", "0.2"]) == 0
    assert _config(tmp_path, "G_modern_ls")["method_params"]["label_smoothing"] == 0.2
    assert _config(tmp_path, "region_uniform_class_mean") == cfg


@pytest.mark.parametrize("key", ["recipe", "trainable_stages", "target_sha256", "ratio"])
def test_calibration_mismatch_rejects_queue(prepared, tmp_path, key):
    paths = w3.load_dataset_paths(spec_path=prepared / "paths.json", targets_dir=prepared / "targets")
    report = json.loads(Path(paths["aircraft"]["region_uniform_scale_path"]).read_bytes())
    if key == "recipe":
        report["scale_inputs"][key] = "strong"
    elif key == "trainable_stages":
        report["scale_inputs"][key] = False
    else:
        report[key] = 0
    path = tmp_path / "scale.json"
    path.write_text(json.dumps(report))
    paths["aircraft"]["region_uniform_scale_path"] = str(path)
    output = tmp_path / "configs"
    with pytest.raises(ValueError, match="calibration"):
        w3.generate(paths, output, runs_dir=tmp_path / "runs")
    assert not output.exists()


@pytest.mark.parametrize("forbidden", sorted(FORBIDDEN_RUN_DIRS))
def test_frozen_directories_rejected_before_writing(prepared, tmp_path, forbidden):
    protected = tmp_path / forbidden / "w3"
    for key in ("--targets-dir", "--runs-dir", "--out"):
        options = {"--targets-dir": tmp_path / "targets", "--runs-dir": tmp_path / "runs", "--out": tmp_path / "configs"}
        options[key] = protected
        args = [value for k, v in options.items() for value in (k, str(v))]
        with pytest.raises(ValueError, match=forbidden):
            w3.main(["prepare-all", "--spec", str(prepared / "paths.json"), *args])
        assert not any(tmp_path.iterdir())


@pytest.mark.parametrize("arm", ["G_modern_ls", "region_uniform_class_mean"])
def test_cpu_training_entry_point(prepared, tmp_path, arm):
    cfg = _config(prepared, arm)
    rec = train.run_training(cfg, run_root=tmp_path, device="cpu", num_workers=0, student_factory=BNStudent, stop_after=1)
    assert (rec["status"], rec["stopped_epoch"]) == ("smoke_completed", 1)
    history = json.loads((tmp_path / "smoke_1" / cfg["run_name"] / "history.json").read_bytes())
    terms = history[0]["loss_components"]
    assert set(terms) == ({"total", "H", "K"} if arm == "G_modern_ls" else {"total", "H", "K", "local"})
    assert np.isfinite(list(terms.values())).all()
    assert terms["total"] == pytest.approx(0.75 * terms["H"] + 0.25 * terms["K"]
                                          + cfg["coef_a"] * terms.get("local", 0), rel=1e-6)


def test_class_mean_derangements():
    perm = single_targets.class_mean_permutation
    for y in range(20):
        dest = perm(20, "cub", 101, y)
        np.testing.assert_array_equal(np.sort(dest), np.arange(20))
        np.testing.assert_array_equal(np.flatnonzero(dest == np.arange(20)), [y])
        np.testing.assert_array_equal(dest, perm(20, "cub", 101, y))
        assert not np.array_equal(dest, perm(20, "cub", 211, y))
        assert not np.array_equal(dest, perm(20, "cars", 101, y))
    with pytest.raises(ValueError):
        perm(2, "cub", 101, 0)


@pytest.mark.parametrize("variant", ["perm", "flat"])
def test_class_prior_controls(prepared, tmp_path, variant):
    cfg = _config(prepared, "region_uniform_class_mean")
    base = single_training.SingleImageTrainingData(cfg).targets.numpy()
    path = tmp_path / "control.npz"
    kind = "crop_class_mean_" + variant
    seed = 101 if variant == "perm" else None
    meta = single_targets.crop_class_mean_targets(
        Path(cfg["manifest_path"]), Path(cfg["formal_head_path"]).parent, path, kind=kind, seed=seed)
    assert meta["seed"] == seed and meta["salt"] == single_targets.CLASS_MEAN_SALT
    cfg.update(method=cfg["method"] + "_" + variant, control_targets_path=str(path))
    data = single_training.SingleImageTrainingData(train.validate_config(cfg))
    with np.load(path) as table:
        arrays = dict(table)
    labels = arrays["labels"]
    q = data.targets.numpy()
    np.testing.assert_array_equal(q, arrays["region_targets"])
    np.testing.assert_array_equal(q, np.broadcast_to(q[:, :1], q.shape))
    i = np.arange(len(q))
    np.testing.assert_array_equal(q[i, :, labels], base[i, :, labels])
    np.testing.assert_allclose(q.sum(-1), 1, atol=1e-6)
    if variant == "perm":
        np.testing.assert_array_equal(np.sort(q), np.sort(base))
        np.testing.assert_allclose(entr(q.astype(float)).sum(-1), entr(base.astype(float)).sum(-1), atol=1e-6)
        for y in np.unique(labels):
            dest = single_targets.class_mean_permutation(q.shape[-1], "cub", seed, y)
            np.testing.assert_array_equal(q[labels == y][:, :, dest], base[labels == y])
        with pytest.raises(ValueError, match="seed"):
            single_training.SingleImageTrainingData({**cfg, "seed": 211})
    else:
        other = q[:, 0][np.arange(q.shape[-1]) != labels[:, None]].reshape(len(q), -1)
        assert np.all(np.ptp(other, axis=1) == 0)
    for field in ("salt", "dataset", "label_source", "kind", "seed"):
        np.savez(path, **{**arrays, "metadata": json.dumps({**meta, field: "invalid"})})
        with pytest.raises(ValueError):
            single_training.SingleImageTrainingData(cfg)
    arrays["region_targets"][0, 1] = np.roll(q[0, 1], 1)
    np.savez(path, **arrays)
    with pytest.raises(ValueError, match="class-mean targets"):
        single_training.SingleImageTrainingData(cfg)
    del cfg["control_targets_path"]
    with pytest.raises(ValueError, match="control_targets_path"):
        train.validate_config(cfg)
