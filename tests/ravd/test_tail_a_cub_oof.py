"""CUB OOF regional distributions, shared calibration and GPU pool queue."""
import json
import math
import os
import shutil
import sys
from io import BytesIO
from itertools import product
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from scipy.special import softmax

from analysis.ravd_replay import FORBIDDEN_RUN_DIRS, e4_mech_jobs, tail_a_cub_oof_jobs as jobs
from experiments.ravd import perms, single_flip, single_targets, single_training, students, train
from experiments.ravd.data.dataset import RAVDDataset, file_sha256
from tests.ravd.test_e4_mech import _make_dataset
from tests.ravd.test_replay_version_c import BNStudent
from tools.gpu_pool import load_pool_jobs

ARMS = ("region_uniform", "region_uniform_vfixed", "region_uniform_donor")
SEEDS = (101, 211, 307, 401, 503)


def _npz(path):
    with np.load(path, allow_pickle=False) as table:
        return dict(table)


@pytest.fixture(scope="module")
def cub(tmp_path_factory):
    return _make_dataset(tmp_path_factory.mktemp("tail_a_sources"), "cub", n_train=100)


@pytest.mark.parametrize("fixed_tau", [None, 1.75])
def test_oof_probabilities_and_donor_rows(cub, tmp_path, fixed_tau):
    manifest = Path(cub["manifest_path"])
    teacher = Path(cub["formal_head_path"]).parent
    for name in ("train_views.json", "teacher_report.json", "oof_view_logits.npz"):
        shutil.copy(teacher / name, tmp_path / name)
    single_targets.crop_targets(manifest, tmp_path, tmp_path / "crop.npz", logit_source="oof", fixed_tau=fixed_tau)
    single_targets.crop_donor_targets(manifest, tmp_path, tmp_path / "donor.npz", logit_source="oof", fixed_tau=fixed_tau)
    crop, donor = (_npz(tmp_path / name) for name in ("crop.npz", "donor.npz"))
    oof = _npz(teacher / "oof_view_logits.npz")
    labels = np.array([row["label"] for row in json.loads(manifest.read_bytes())["records"] if row["split"] == "train"])
    logits, global_tau = oof["logits"], oof["tau_per_image"]
    if fixed_tau is None:
        tau, comparison = single_targets.local_temperatures(logits[:, 1:], labels, oof["folds"], global_tau)
    else:
        tau = np.full(len(labels), fixed_tau)
        comparison = {"selected": "fixed_override", "fixed_tau": fixed_tau}
    local = softmax(logits[:, 1:] / (4 * tau[:, None, None]), axis=-1)
    overview = softmax(logits[:, 0] / (4 * global_tau[:, None]), axis=-1)
    formal = _npz(teacher / "formal_view_logits.npz")["logits"]
    formal_local = softmax(formal[:, 1:] / (4 * tau[:, None, None]), axis=-1).astype("f4")
    donors = single_targets.select_donors(oof["image_ids"], labels, oof["folds"])
    np.testing.assert_array_equal(crop["region_targets"], local.astype("f4"))
    np.testing.assert_array_equal(crop["ensemble_targets"], (0.5 * (overview + local.mean(1))).astype("f4"))
    np.testing.assert_array_equal(crop["tau"], tau)
    np.testing.assert_array_equal(donor["donor_rows"], donors)
    np.testing.assert_array_equal(donor["donor_ids"], oof["image_ids"][donors])
    np.testing.assert_array_equal(donor["tau"], tau[donors])
    np.testing.assert_array_equal(donor["region_targets"], crop["region_targets"][donors])
    assert not np.array_equal(crop["region_targets"], formal_local)
    assert not np.array_equal(donor["region_targets"], formal_local[donors])
    for kind, table in (("crop", crop), ("crop_donor", donor)):
        np.testing.assert_array_equal(table["image_ids"], oof["image_ids"])
        np.testing.assert_array_equal(table["labels"], labels)
        meta = json.loads(str(table["metadata"]))
        assert (meta["kind"], meta["T"], meta["logit_source"]) == (kind, 4.0, "oof")
        assert meta["temperature_selection"] == comparison
        assert meta["manifest_sha256"] == file_sha256(manifest)
        assert meta["teacher_report_sha256"] == file_sha256(teacher / "teacher_report.json")


def _formal_reference_bytes(manifest, teacher, kind):
    """Serialize the formal table contract, including NPZ member order and metadata."""
    rows = [r for r in json.loads(manifest.read_bytes())["records"] if r["split"] == "train"]
    ids = np.array([r["image_id"] for r in rows])
    labels = np.array([r["label"] for r in rows])
    oof = _npz(teacher / "oof_view_logits.npz")
    tau, selection = single_targets.local_temperatures(oof["logits"][:, 1:], labels, oof["folds"], oof["tau_per_image"])
    logits = _npz(teacher / "formal_view_logits.npz")["logits"]
    local = softmax(logits[:, 1:] / (4 * tau[:, None, None]), axis=-1)
    arrays = {"image_ids": ids, "labels": labels}
    meta = {"kind": kind, "temperature_selection": selection, "T": 4.0}
    if kind == "crop":
        overview = softmax(logits[:, 0] / (4 * oof["tau_per_image"][:, None]), axis=-1)
        arrays.update(tau=tau, region_targets=local.astype("f4"),
                      ensemble_targets=(0.5 * (overview + local.mean(axis=1))).astype("f4"))
        meta["ensemble"] = "0.5 calibrated overview + 0.5 mean calibrated local"
    else:
        donors = single_targets.select_donors(ids, labels, oof["folds"])
        arrays.update(tau=tau[donors], region_targets=local[donors].astype("f4"),
                      donor_ids=ids[donors], donor_rows=donors)
        meta.update(label_source="cross_image_donor", donor_salt="ravd-single-cross-image-donor-v1",
                    donor_rule="same label, other training fold, smallest SHA-256 of salt|receiver|candidate",
                    n_train=len(ids), donor_match_failures=0)
    meta.update(teacher_report_sha256=file_sha256(teacher / "teacher_report.json"), manifest_sha256=file_sha256(manifest))
    stream = BytesIO()
    np.savez(stream, **arrays, metadata=json.dumps(meta))
    return stream.getvalue()


@pytest.mark.parametrize("kind,path_key", [("crop", "region_targets_path"), ("crop_donor", "donor_region_targets_path")])
def test_formal_default_bytes_and_source_option(cub, tmp_path, monkeypatch, kind, path_key):
    manifest, teacher = Path(cub["manifest_path"]), Path(cub["formal_head_path"]).parent
    writer = single_targets.crop_targets if kind == "crop" else single_targets.crop_donor_targets
    default = Path(cub[path_key])
    explicit = tmp_path / "formal.npz"
    writer(manifest, teacher, explicit, logit_source="formal")
    assert explicit.read_bytes() == default.read_bytes() == _formal_reference_bytes(manifest, teacher, kind)
    assert "logit_source" not in json.loads(str(_npz(default)["metadata"]))
    with pytest.raises(ValueError, match="logit_source"):
        writer(manifest, teacher, tmp_path / "bad.npz", logit_source="unknown")
    cli = tmp_path / "cli.npz"
    args = ["single_targets", kind, "--manifest", str(manifest), "--teacher-dir", str(teacher)]
    monkeypatch.setattr(sys, "argv", [*args, "--out", str(cli)])
    single_targets.main()
    assert cli.read_bytes() == default.read_bytes()
    oof = tmp_path / "oof.npz"
    monkeypatch.setattr(sys, "argv", [*args, "--out", str(oof), "--logit-source", "oof"])
    single_targets.main()
    assert json.loads(str(_npz(oof)["metadata"]))["logit_source"] == "oof"
    assert not np.array_equal(_npz(oof)["region_targets"], _npz(default)["region_targets"])


@pytest.mark.parametrize("shape,dtype,bad_view", [
    ((99, 10, 3), "f4", None), ((100, 9, 3), "f4", None), ((100, 10, 4), "f4", None),
    ((100, 10, 3), "i4", None), ((100, 10, 3), "f4", 0), ((100, 10, 3), "f4", 9),
], ids=["row-count", "view-count", "class-count", "integer", "nonfinite-overview", "nonfinite-region"])
def test_rejects_invalid_oof_logits(cub, tmp_path, shape, dtype, bad_view):
    teacher = Path(cub["formal_head_path"]).parent
    name = "oof_view_logits.npz"
    oof = _npz(teacher / name)
    oof["logits"] = np.zeros(shape, dtype=dtype)
    if bad_view is not None:
        oof["logits"][0, bad_view, 0] = np.nan if bad_view == 0 else np.inf
    np.savez(tmp_path / name, **oof)
    shutil.copy(teacher / "train_views.json", tmp_path)
    report = json.loads((teacher / "teacher_report.json").read_bytes())
    report["artifact_sha256"][name] = file_sha256(tmp_path / name)
    (tmp_path / "teacher_report.json").write_text(json.dumps(report))
    for writer in (single_targets.crop_targets, single_targets.crop_donor_targets):
        with pytest.raises(ValueError, match="OOF logits"):
            writer(Path(cub["manifest_path"]), tmp_path, tmp_path / "invalid.npz", logit_source="oof")
    assert not (tmp_path / "invalid.npz").exists()


@pytest.fixture(scope="module")
def prepared(cub, tmp_path_factory):
    root = tmp_path_factory.mktemp("tail_a_queue")
    spec = root / "spec.json"
    spec.write_text(json.dumps({"cub": cub}))
    with patch.object(students, "build_student", BNStudent), patch.object(
        single_training, "calibrate", wraps=single_training.calibrate
    ) as calibrate:
        assert jobs.main(["prepare-all", "--spec", str(spec), "--targets-dir", str(root / "targets"),
                          "--cal-dir", str(root / "cal"), "--out", str(root / "configs"),
                          "--runs-dir", str(root / "runs"), "--device", "cpu", "--workers", "0"]) == 0
        calibrate.assert_called_once()
    return root


def test_queue_and_shared_calibration(cub, prepared):
    out = prepared / "configs"
    manifest = json.loads((out / "manifest.json").read_bytes())
    rows = manifest["jobs"]
    assert manifest["schema"] == "ravd_tail_a_cub_oof_v1"
    assert len(rows) == 15 and {(r["arm"], r["seed"]) for r in rows} == set(product(ARMS, SEEDS))
    assert {p.name for p in out.iterdir()} == {"manifest.json", "queue.json", *(r["config"] for r in rows)}
    queue = out / "queue.json"
    assert json.loads(queue.read_bytes()) == {"schema": "ravd_job_queue_v1", "queue_name": "tail_a_cub_oof", "jobs": rows}
    pool = load_pool_jobs([queue], [], [])
    assert len(pool) == 15 and {j["source_queue"] for j in pool} == {"tail_a_cub_oof"}
    assert {j["run_name"] for j in pool} == {r["run_name"] for r in rows}
    crop = prepared / "targets" / "cub_crop_oof.npz"
    scale, = (prepared / "cal").glob("*.json")
    report = json.loads(scale.read_bytes())
    assert (report["seed"], report["method"], report["kd_weight"]) == (17, "region_uniform", 0.25)
    assert report["target_sha256"] == file_sha256(crop) != file_sha256(cub["region_targets_path"])
    assert math.isfinite(report["ratio"]) and report["ratio"] > 0
    recipe = {
        "recipe": "modern_ft", "student_backbone": "mobilenet_v3_large", "input_resolution": 352,
        "trainable_stages": 0, "batch_size": 12, "epochs": 60, "drop_last": True,
        "lr_head": 1e-3, "lr_encoder": 1e-4, "weight_decay": 1e-4,
        "lr_scheduler": {"name": "cosine", "T_max": 60, "eta_min": 1e-6},
        "bn_mode": {"overview": "train", "crops": "eval"}, "val_bn_recal": True, "selection_source": "recal",
        "method_params": {"kd_weight": 0.25, "scale_multiplier": 0.25},
    }
    for row in rows:
        arm, seed = row["arm"], row["seed"]
        name = f"tail_a_cub_oof_dinov2_mnv3l_{arm}_s{seed}"
        assert row == {"run_name": name, "config": name + ".json", "dataset": "cub",
                       "arm": arm, "seed": seed, "logit_source": "oof"}
        cfg = train.validate_config(out / row["config"])
        assert (cfg["run_name"], cfg["dataset"], cfg["method"], cfg["seed"]) == (name, "cub", arm, seed)
        assert {k: cfg[k] for k in recipe} == recipe
        assert single_flip.student_options(cfg) == {"trainable_stages": 0, "freeze_bn": False}
        assert (cfg["region_targets_path"], cfg["gradient_scale_path"]) == (str(crop), str(scale))
        assert cfg["coef_a"] == 0.25 * report["ratio"] and cfg["coef_b"] == 0
        assert cfg["output_dir"] == str(prepared / "runs")
        if arm == "region_uniform_donor":
            assert cfg["control_targets_path"] == str(prepared / "targets" / "cub_crop_donor_oof.npz")
        else:
            assert "control_targets_path" not in cfg
        assert report["scale_inputs"] == single_training._scale_inputs(cfg)
        single_training.check_calibrations(cfg)


@pytest.mark.parametrize("arm", ARMS)
def test_training_loader_preserves_oof_regions_and_formal_global(prepared, arm):
    cfg = train.validate_config(prepared / "configs" / f"tail_a_cub_oof_dinov2_mnv3l_{arm}_s101.json")
    data = single_training.SingleImageTrainingData(cfg)
    regions = _npz(cfg["region_targets_path"])["region_targets"]
    if arm == "region_uniform_vfixed":
        regions = regions[np.arange(len(data))[:, None], perms.cycle_table(data.image_ids, perms.SALT_VFIXED)]
    elif arm == "region_uniform_donor":
        donor = _npz(cfg["control_targets_path"])
        regions = regions[donor["donor_rows"]]
        np.testing.assert_array_equal(donor["region_targets"], regions)
    np.testing.assert_array_equal(data.targets.numpy(), regions)
    np.testing.assert_array_equal(data.t_glob.numpy(), RAVDDataset(cfg, "train").t_glob.numpy())


def test_reuses_matching_artifacts_and_standalone_commands(prepared, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("a matching target or calibration was recomputed")

    monkeypatch.setattr(single_targets, "crop_targets", unexpected)
    monkeypatch.setattr(single_targets, "crop_donor_targets", unexpected)
    monkeypatch.setattr(single_training, "calibrate", unexpected)
    args = ["--spec", str(prepared / "spec.json"), "--targets-dir", str(prepared / "targets")]
    assert jobs.main(["targets", *args]) == 0
    args += ["--cal-dir", str(prepared / "cal")]
    assert jobs.main(["calibrate", *args]) == 0
    assert jobs.main(["generate", *args, "--out", str(prepared / "configs"), "--runs-dir", str(prepared / "runs")]) == 0


@pytest.mark.parametrize("kind", ["crop", "crop_donor"])
@pytest.mark.parametrize("field,value", [("logit_source", "formal"), ("manifest_sha256", "other"),
                                         ("teacher_report_sha256", "other"), ("fixed_tau", 2)])
def test_rejects_mismatched_target(cub, prepared, tmp_path, kind, field, value):
    directory = shutil.copytree(prepared / "targets", tmp_path / "targets")
    path = directory / f"cub_{kind}_oof.npz"
    arrays = _npz(path)
    meta = json.loads(str(arrays["metadata"]))
    np.savez(path, **{**arrays, "metadata": json.dumps({**meta, field: value})})
    digest = file_sha256(path)
    message = field if field != "fixed_tau" else "fitted OOF temperature"
    with pytest.raises(ValueError, match=message):
        jobs.generate(cub, directory, prepared / "cal", tmp_path / "out", runs_dir=tmp_path / "runs")
    if kind == "crop_donor":
        (directory / "cub_crop_oof.npz").unlink()
    with pytest.raises(ValueError, match=message):
        jobs.run_targets(cub, directory)
    if kind == "crop_donor":
        assert not (directory / "cub_crop_oof.npz").exists()
    assert file_sha256(path) == digest and not (tmp_path / "out").exists()


@pytest.mark.parametrize("field,value", [("ratio", 0), ("ratio", math.inf), ("seed", 101),
                                         ("target_sha256", "formal"), ("scale_inputs", {})])
def test_rejects_mismatched_calibration(cub, prepared, tmp_path, field, value):
    directory = shutil.copytree(prepared / "cal", tmp_path / "cal")
    path, = directory.glob("*.json")
    report = json.loads(path.read_bytes())
    report[field] = file_sha256(cub["region_targets_path"]) if field == "target_sha256" else value
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match=field):
        jobs.run_calibration(cub, prepared / "targets", directory, device="cpu", workers=0)
    with pytest.raises(ValueError, match=field):
        jobs.generate(cub, prepared / "targets", directory, tmp_path / "out", runs_dir=tmp_path / "runs")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("forbidden", sorted(FORBIDDEN_RUN_DIRS))
@pytest.mark.parametrize("option", ["targets-dir", "cal-dir", "out", "runs-dir"])
def test_rejects_frozen_directories_before_writing(tmp_path, forbidden, option):
    frozen, alias = tmp_path / forbidden, tmp_path / "alias"
    frozen.mkdir()
    alias.symlink_to(frozen, target_is_directory=True)
    args = ["prepare-all", "--chern-defaults"]
    for name in ("targets-dir", "cal-dir", "out", "runs-dir"):
        args.extend(["--" + name, str((alias / "tail_a") if name == option else tmp_path / name)])
    with pytest.raises(ValueError, match="refusing"):
        jobs.main(args)
    assert set(tmp_path.iterdir()) == {frozen, alias} and not list(frozen.iterdir())


def test_flat_and_nested_specs_and_chern_defaults(cub, tmp_path):
    keys = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
            "image_root", "pretrained_state_path")
    relative = {key: os.path.relpath(cub[key], tmp_path) for key in keys}
    spec = tmp_path / "spec.json"
    for value in (relative, {"cub": relative}):
        spec.write_text(json.dumps(value))
        assert jobs.load_dataset_paths(spec_path=spec) == {key: str(Path(cub[key]).resolve()) for key in keys}
    assert jobs.load_dataset_paths(chern_defaults=True) == {key: e4_mech_jobs.CHERN_DEFAULTS["cub"][key] for key in keys}
