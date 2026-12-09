"""Fixed-temperature targets and the CUB/Aircraft W2 queue."""
import itertools
import json
import math
from pathlib import Path
import shutil
import sys

import numpy as np
import pytest
from scipy.special import softmax

from analysis.ravd_replay import FORBIDDEN_RUN_DIRS, e4_mech_jobs, w2_tau_swap_jobs as jobs
from experiments.ravd import perms, single_flip, single_targets, single_training, students, train
from experiments.ravd.data.dataset import file_sha256
from tests.ravd.test_e4_mech import _make_dataset
from tests.ravd.test_replay_version_c import BNStudent
from tools.gpu_pool import load_pool_jobs


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    root = tmp_path_factory.mktemp("w2_sources")
    return {ds: _make_dataset(root, ds, n_train=100) for ds in ("cub", "aircraft")}


def _read_npz(path):
    with np.load(path, allow_pickle=False) as table:
        return dict(table)


@pytest.mark.parametrize("ds,tau", [("cub", 2.85), ("aircraft", 0.75)])
def test_fixed_tau_probabilities_and_donors(sources, tmp_path, monkeypatch, ds, tau):
    manifest = Path(sources[ds]["manifest_path"])
    teacher = Path(sources[ds]["formal_head_path"]).parent
    monkeypatch.setattr(single_targets, "local_temperatures", lambda *a: pytest.fail("unexpected temperature fit"))
    single_targets.crop_targets(manifest, teacher, tmp_path / "crop.npz", fixed_tau=tau)
    single_targets.crop_donor_targets(manifest, teacher, tmp_path / "donor.npz", fixed_tau=tau)
    crop, donor = (_read_npz(tmp_path / name) for name in ("crop.npz", "donor.npz"))
    logits = _read_npz(teacher / "formal_view_logits.npz")["logits"]
    oof = _read_npz(teacher / "oof_view_logits.npz")
    local = softmax(logits[:, 1:] / (4 * tau), axis=-1)
    overview = softmax(logits[:, 0] / (4 * oof["tau_per_image"][:, None]), axis=-1)
    donors = single_targets.select_donors(crop["image_ids"], crop["labels"], oof["folds"])
    np.testing.assert_array_equal(crop["region_targets"], local.astype("f4"))
    np.testing.assert_array_equal(crop["ensemble_targets"], (0.5 * (overview + local.mean(1))).astype("f4"))
    np.testing.assert_array_equal(donor["donor_rows"], donors)
    np.testing.assert_array_equal(donor["donor_ids"], crop["image_ids"][donors])
    np.testing.assert_array_equal(donor["region_targets"], crop["region_targets"][donors])
    for kind, table in (("crop", crop), ("crop_donor", donor)):
        meta = json.loads(str(table["metadata"]))
        assert (meta["kind"], meta["T"], meta["fixed_tau"]) == (kind, 4.0, tau)
        assert meta["temperature_selection"] == {"selected": "fixed_override", "fixed_tau": tau}
        assert meta["manifest_sha256"] == file_sha256(manifest)
        assert meta["teacher_report_sha256"] == file_sha256(teacher / "teacher_report.json")
        assert table["tau"].dtype == np.float64
        np.testing.assert_array_equal(table["tau"], np.full(len(donors), tau))


@pytest.mark.parametrize("value", [0, -1, math.nan, math.inf, True, "0.75", np.float64(0.75)])
def test_invalid_fixed_tau(sources, tmp_path, value):
    ds = sources["cub"]
    for writer in (single_targets.crop_targets, single_targets.crop_donor_targets):
        with pytest.raises(ValueError, match="fixed_tau"):
            writer(Path(ds["manifest_path"]), Path(ds["formal_head_path"]).parent, tmp_path / "bad.npz",
                   fixed_tau=value)
    assert not (tmp_path / "bad.npz").exists()


@pytest.mark.parametrize("kind,source_key", [("crop", "region_targets_path"), ("crop_donor", "donor_region_targets_path")])
def test_default_targets_and_fixed_tau_cli(sources, tmp_path, monkeypatch, kind, source_key):
    ds = sources["cub"]
    manifest, teacher = Path(ds["manifest_path"]), Path(ds["formal_head_path"]).parent
    writer = single_targets.crop_targets if kind == "crop" else single_targets.crop_donor_targets
    natural, out = _read_npz(ds[source_key]), tmp_path / "explicit_none.npz"
    writer(manifest, teacher, out, fixed_tau=None)
    actual = _read_npz(out)
    assert list(actual) == list(natural)
    for key in natural:
        assert actual[key].dtype == natural[key].dtype
        assert actual[key].shape == natural[key].shape
        assert actual[key].tobytes() == natural[key].tobytes()
    oof = _read_npz(teacher / "oof_view_logits.npz")
    tau, selection = single_targets.local_temperatures(oof["logits"][:, 1:], natural["labels"],
                                                      oof["folds"], oof["tau_per_image"])
    meta = json.loads(str(actual["metadata"]))
    assert "fixed_tau" not in meta and meta["temperature_selection"] == selection
    np.testing.assert_array_equal(actual["tau"], tau if kind == "crop" else tau[actual["donor_rows"]])

    cli_out = tmp_path / "override.npz"
    monkeypatch.setattr(sys, "argv", ["single_targets", kind, "--manifest", str(manifest),
                                      "--teacher-dir", str(teacher), "--out", str(cli_out), "--fixed-tau", "2"])
    single_targets.main()
    assert json.loads(str(_read_npz(cli_out)["metadata"]))["fixed_tau"] == 2.0


@pytest.mark.parametrize("field", ["image_ids", "folds"])
def test_fixed_tau_checks_oof_alignment(sources, tmp_path, field):
    ds = sources["cub"]
    teacher = Path(ds["formal_head_path"]).parent
    shutil.copy(teacher / "train_views.json", tmp_path)
    name = "oof_view_logits.npz"
    oof = _read_npz(teacher / name)
    oof[field] = np.roll(oof[field], 1)
    np.savez(tmp_path / name, **oof)
    report = json.loads((teacher / "teacher_report.json").read_text())
    report["artifact_sha256"][name] = file_sha256(tmp_path / name)
    (tmp_path / "teacher_report.json").write_text(json.dumps(report))
    for writer in (single_targets.crop_targets, single_targets.crop_donor_targets):
        with pytest.raises(ValueError, match="OOF rows"):
            writer(Path(ds["manifest_path"]), tmp_path, tmp_path / "out.npz", fixed_tau=2.85)


@pytest.fixture(scope="module")
def prepared(tmp_path_factory, sources):
    root = tmp_path_factory.mktemp("w2_queue")
    spec = root / "spec.json"
    spec.write_text(json.dumps(sources))
    common = ["--spec", str(spec), "--targets-dir", str(root / "targets")]
    cal = ["--cal-dir", str(root / "cal")]
    queue = ["--out", str(root / "configs"), "--runs-dir", str(root / "runs")]
    assert jobs.main(["targets", *common]) == 0
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(students, "build_student", BNStudent)
        assert jobs.main(["calibrate", *common, *cal, "--device", "cpu", "--workers", "0"]) == 0
    assert jobs.main(["generate", *common, *cal, *queue]) == 0
    return root


def test_pipeline_configs_calibrations_and_pool(sources, prepared):
    out = prepared / "configs"
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["schema"] == "ravd_w2_tau_swap_v1"
    rows = manifest["jobs"]
    queue = out / "queue.json"
    assert json.loads(queue.read_text()) == {"schema": "ravd_job_queue_v1", "queue_name": "w2_tau_swap", "jobs": rows}
    arms = ("region_uniform", "region_uniform_vfixed", "region_uniform_donor")
    seeds = (101, 211, 307, 401, 503)
    temperatures = {"cub": 2.85, "aircraft": 0.75}
    assert len(rows) == 30
    assert {(r["dataset"], r["arm"], r["seed"]) for r in rows} == set(itertools.product(temperatures, arms, seeds))
    assert {p.name for p in out.iterdir()} == {"manifest.json", "queue.json", *(r["config"] for r in rows)}
    pool = load_pool_jobs([queue], [], [])
    assert len(pool) == 30 and {j["source_queue"] for j in pool} == {"w2_tau_swap"}
    assert {j["run_name"] for j in pool} == {r["run_name"] for r in rows}
    recipe = {
        "student_backbone": "mobilenet_v3_large", "input_resolution": 352, "trainable_stages": 0,
        "recipe": "modern_ft", "batch_size": 12, "epochs": 60, "drop_last": True,
        "lr_head": 1e-3, "lr_encoder": 1e-4, "weight_decay": 1e-4,
        "lr_scheduler": {"name": "cosine", "T_max": 60, "eta_min": 1e-6},
        "val_bn_recal": True, "selection_source": "recal", "bn_mode": {"overview": "train", "crops": "eval"},
        "method_params": {"kd_weight": 0.25, "scale_multiplier": 0.25},
    }
    for row in rows:
        ds, arm, seed = row["dataset"], row["arm"], row["seed"]
        tau = temperatures[ds]
        tag = str(tau).replace(".", "p")
        name = f"w2_tauswap_{ds}_t{tag}_dinov2_mnv3l_{arm}_s{seed}"
        assert row == {"run_name": name, "config": name + ".json", "dataset": ds,
                       "arm": arm, "seed": seed, "fixed_tau": tau}
        cfg = train.validate_config(out / row["config"])
        assert (cfg["run_name"], cfg["dataset"], cfg["method"], cfg["seed"]) == (name, ds, arm, seed)
        assert {k: cfg[k] for k in recipe} == recipe
        assert single_flip.student_options(cfg) == {"trainable_stages": 0, "freeze_bn": False}
        crop = prepared / "targets" / f"{ds}_crop_tau{tag}.npz"
        assert cfg["region_targets_path"] == str(crop)
        scale = jobs.calibration_file(prepared / "cal", ds)
        assert cfg["gradient_scale_path"] == str(scale)
        report = json.loads(scale.read_text())
        assert (report["seed"], report["method"], report["kd_weight"]) == (17, "region_uniform", 0.25)
        assert report["target_sha256"] == file_sha256(crop) != file_sha256(sources[ds]["region_targets_path"])
        assert report["scale_inputs"] == single_training._scale_inputs(cfg)
        assert math.isfinite(report["ratio"]) and cfg["coef_a"] == 0.25 * report["ratio"] > 0
        single_training.check_calibrations(cfg)
        if arm == "region_uniform_donor":
            assert cfg["control_targets_path"] == str(prepared / "targets" / f"{ds}_crop_donor_tau{tag}.npz")
        else:
            assert "control_targets_path" not in cfg
        if seed == seeds[0]:
            data = single_training.SingleImageTrainingData(cfg)
            expected = _read_npz(crop)["region_targets"]
            if arm == "region_uniform_vfixed":
                indices = perms.cycle_table(data.image_ids, perms.SALT_VFIXED)
                expected = expected[np.arange(len(data))[:, None], indices]
            elif arm == "region_uniform_donor":
                expected = _read_npz(cfg["control_targets_path"])["region_targets"]
            np.testing.assert_array_equal(data.targets.numpy(), expected)


def test_prepare_all_reuses_verified_outputs(prepared, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("a matching target or calibration was recomputed")

    monkeypatch.setattr(single_targets, "crop_targets", unexpected)
    monkeypatch.setattr(single_targets, "crop_donor_targets", unexpected)
    monkeypatch.setattr(single_training, "calibrate", unexpected)
    assert jobs.main(["prepare-all", "--spec", str(prepared / "spec.json"), "--targets-dir", str(prepared / "targets"),
                      "--cal-dir", str(prepared / "cal"), "--out", str(prepared / "configs"),
                      "--runs-dir", str(prepared / "runs")]) == 0


@pytest.mark.parametrize("kind", ["crop", "crop_donor"])
@pytest.mark.parametrize("field", ["fixed_tau", "manifest_sha256", "teacher_report_sha256"])
def test_refuses_stale_targets(sources, prepared, tmp_path, kind, field):
    directory = shutil.copytree(prepared / "targets", tmp_path / "targets")
    table = jobs.target_file(directory, "cub", kind)
    arrays = _read_npz(table)
    meta = json.loads(str(arrays["metadata"]))
    meta[field] = 0.75 if field == "fixed_tau" else "stale"
    np.savez(table, **{**arrays, "metadata": json.dumps(meta)})
    digest = file_sha256(table)
    with pytest.raises(ValueError, match=field):
        jobs.run_targets(sources, directory)
    with pytest.raises(ValueError, match=field):
        jobs.generate(sources, directory, prepared / "cal", tmp_path / "out", runs_dir=tmp_path / "runs")
    assert file_sha256(table) == digest and not (tmp_path / "out").exists()


@pytest.mark.parametrize("field,value", [("target_sha256", "natural"), ("scale_inputs", {"pretrained_state_path": "stale"}),
                                          ("ratio", 0), ("ratio", math.nan), ("ratio", math.inf), ("seed", 101)])
def test_refuses_stale_calibrations(sources, prepared, tmp_path, field, value):
    directory = shutil.copytree(prepared / "cal", tmp_path / "cal")
    path = jobs.calibration_file(directory, "cub")
    report = json.loads(path.read_text())
    if field == "target_sha256":
        value = file_sha256(sources["cub"]["region_targets_path"])
    elif field == "scale_inputs":
        value = {**report[field], **value}
    report[field] = value
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match=field):
        jobs.run_calibrations(sources, prepared / "targets", directory, device="cpu", workers=0)
    with pytest.raises(ValueError, match=field):
        jobs.generate(sources, prepared / "targets", directory, tmp_path / "out", runs_dir=tmp_path / "runs")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("forbidden", sorted(FORBIDDEN_RUN_DIRS))
@pytest.mark.parametrize("field", ["targets-dir", "cal-dir", "out", "runs-dir"])
def test_refuses_frozen_output_directories(tmp_path, field, forbidden):
    frozen = tmp_path / forbidden
    frozen.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(frozen, target_is_directory=True)
    options = []
    for key in ("targets-dir", "cal-dir", "out", "runs-dir"):
        options.extend(["--" + key, str((alias / "w2") if key == field else (tmp_path / key))])
    with pytest.raises(ValueError, match="refusing"):
        jobs.main(["prepare-all", "--chern-defaults", *options])
    assert set(tmp_path.iterdir()) == {frozen, alias} and not list(frozen.iterdir())


def test_chern_input_paths():
    paths = jobs.load_dataset_paths(chern_defaults=True)
    keys = {"manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
            "image_root", "pretrained_state_path"}
    assert paths == {ds: {k: p[k] for k in keys} for ds, p in e4_mech_jobs.CHERN_DEFAULTS.items()}
