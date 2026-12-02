from __future__ import annotations

from itertools import combinations
import json
import subprocess
import sys

import numpy as np
import pytest
from scipy.special import log_softmax
from scipy.stats import spearmanr
import torch

from experiments.ravd import baselines
from experiments.ravd import diagnostics, losses, perms, views, weight_tables
from experiments.ravd.data.dataset import RAVDDataset, file_sha256
from test_weight_tables import make_teacher, replace_arrays


LEVELS = (0, .01, .05, .25, .5, .75, .95, .99, 1)


@pytest.fixture
def prepared(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    tables = tmp_path / "weights"
    weight_tables.generate_weight_tables(directory, manifest, tables, [1, 2])
    return directory, manifest, tables


def probability(logits):
    e = np.exp(logits - logits.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def assert_distribution(dist, values, edges=None):
    values = np.asarray(values).ravel()
    hist = dist["histogram"]
    actual_edges = [np.inf if x is None else x for x in hist["edges"]]
    if edges is not None:
        np.testing.assert_array_equal(actual_edges, edges)
    assert sum(hist["counts"]) == dist["n"] == values.size
    np.testing.assert_array_equal(hist["counts"], np.histogram(values, actual_edges)[0])
    assert list(dist["quantiles"]) == [format(p, "g") for p in LEVELS]
    np.testing.assert_allclose(list(dist["quantiles"].values()), np.quantile(values, LEVELS),
                               rtol=1e-12, atol=2e-15)


def test_cli_scores_cvs_and_validation(prepared, tmp_path):
    directory, manifest, tables = prepared
    out = tmp_path / "diagnostics.json"
    subprocess.run([sys.executable, "-m", "experiments.ravd.diagnostics", "--teacher-dir", directory,
                    "--manifest", manifest, "--weights-dir", tables, "--out", out], check=True)
    raw = out.read_text(encoding="utf-8")
    report = json.loads(raw)
    assert raw == json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    assert set(report) == {"caches_and_scores", "within_between", "mismatch", "ferkd", "theory"}
    assert report["mismatch"]["epochs"] == 20
    section = report["caches_and_scores"]
    assert section["image_ids_match_manifest"] == {name + ".npz": True for name in
                   ("train_global", "train_views", "oof_view_logits", "formal_view_logits")}
    assert section["cross_fit_disjoint"] is True
    teacher_report = json.loads((directory / "teacher_report.json").read_text())
    for key in ("tau", "formal_raw_temperature", "fold_accuracy_gap", "val_view_top1", "val_view_macro_recall"):
        np.testing.assert_allclose(section[key], teacher_report[key], rtol=0, atol=1e-15)
    assert section["fold_accuracy_gap_source"] == "teacher_report.json.fold_accuracy_gap"
    assert not np.array_equal(section["val_view_top1"], section["val_view_macro_recall"])
    y = np.asarray([r["label"] for r in json.loads(manifest.read_text())["records"] if r["split"] == "train"])
    probs = section["true_class_probability"]
    with np.load(directory / "oof_view_logits.npz") as oof, np.load(directory / "formal_view_logits.npz") as formal:
        for name, logits in (("formal_t1", formal["logits"]), ("oof_t1", oof["logits"]),
                             ("oof_tau", oof["logits"] / oof["tau_per_image"][:, None, None])):
            true_p = probability(logits)[np.arange(len(y)), :, y]
            assert_distribution(probs["local"][name], true_p[:, 1:], np.linspace(0, 1, 21))
            assert_distribution(probs["overview"][name], true_p[:, 0], np.linspace(0, 1, 21))
    cvs = {}
    for path in tables.glob("*.npz"):
        with np.load(path) as archive:
            w = archive["weights"]
        cvs[path.name] = w.std() / w.mean()
    assert section["weight_cv"] == cvs
    assert len(section["wraw_vs_bw_tc"]) == 2
    for ratio in section["wraw_vs_bw_tc"]:
        g = ratio["gamma"]
        raw_cv, bw_cv = cvs[f"wraw_match_g{g:g}.npz"], cvs[f"bw_tc_g{g:g}.npz"]
        assert ratio == {"gamma": g, "wraw_cv": raw_cv, "bw_tc_cv": bw_cv, "cv_ratio": raw_cv / bw_cv}


def test_within_between_distributions_and_matched_controls(prepared, tmp_path):
    _, _, tables = prepared
    section = diagnostics.run_diagnostics(*prepared, tmp_path / "report.json", epochs=1)["within_between"]
    assert set(section) == {f"{kind}_g{g}.npz" for g in (1, 2) for kind in ("bw_tc", "js_match")}
    for name, result in section.items():
        family = name.replace("bw_tc", "tc")
        with np.load(tables / name) as base, np.load(tables / ("wm_" + family)) as wm_file, \
                np.load(tables / ("ws_" + family)) as ws_file:
            w, wm, ws = base["weights"], wm_file["weights"], ws_file["weights"]
        np.testing.assert_array_equal(wm, np.repeat(w.mean(axis=1, keepdims=True), 9, axis=1))
        np.testing.assert_array_equal(diagnostics._image_cv(wm), np.zeros(len(w)))
        np.testing.assert_array_equal(np.sort(ws, axis=1), np.sort(w, axis=1))
        np.testing.assert_array_equal(diagnostics._image_cv(ws), diagnostics._image_cv(w))
        assert_distribution(result["per_image_cv"], w.std(axis=1) / w.mean(axis=1))
        assert_distribution(result["per_image_mean"], w.mean(axis=1))
        assert [p["view"] for p in result["positions"]] == list(range(1, 10))
        for p, column in zip(result["positions"], w.T):
            assert p["mean"] == column.mean() and p["std"] == column.std()
            assert_distribution(p, column)
        for control_name, control in (("Wm", wm), ("Ws", ws), ("B", np.ones(w.shape))):
            delta = w - control
            p = result["perturbations"][control_name]
            np.testing.assert_allclose([p["mean_abs"], p["rms"], p["max_abs"]],
                                       [np.abs(delta).mean(), np.sqrt(np.mean(delta**2)), np.abs(delta).max()],
                                       rtol=1e-14, atol=0)


def test_half_open_iou_and_boxes_are_read_from_cache_geometry():
    boxes = views.grid_boxes(12, 8)
    boxes[2] = (2, 1, 8, 5)
    meta = {"image_ids": ["a"], "oriented_sizes": [[12, 8]], "view_boxes": [boxes]}
    local = diagnostics._relative_boxes(meta)[0]
    np.testing.assert_array_equal(local[1], np.array([2 / 12, 1 / 8, 8 / 12, 5 / 8]))
    # Areas are 24 and 24; intersection is 4 by 3, so the union has area 36.
    assert diagnostics._box_iou(local[0], local[1]) == pytest.approx(12 / 36, rel=1e-15)
    assert diagnostics._box_iou(local[0], local[2]) == 0
    assert diagnostics._box_iou(local[0], local[0]) == 1


def reference_assignment(q, boxes, mapping):
    rows = np.arange(len(q))[:, None]
    assigned = q[rows, mapping]
    mid = (q + assigned) / 2
    kl = np.sum(q * np.log(q / assigned), axis=-1)
    js = (np.sum(q * np.log(q / mid), axis=-1) + np.sum(assigned * np.log(assigned / mid), axis=-1)) / 2
    ious = []
    counts = np.zeros((9, 9), dtype=int)
    for image_boxes, row in zip(boxes, mapping):
        for dest, source in enumerate(row):
            x0, y0, x1, y1 = image_boxes[dest]
            a0, b0, a1, b1 = image_boxes[source]
            inter = max(0, min(x1, a1) - max(x0, a0)) * max(0, min(y1, b1) - max(y0, b0))
            ious.append(inter / ((x1 - x0) * (y1 - y0) + (a1 - a0) * (b1 - b0) - inter))
            counts[dest, source] += 1
    return {"iou": np.array(ious), "kl": kl.ravel(), "js": js.ravel()}, counts


def check_mismatch_values(section, expected):
    for key, values in expected.items():
        assert_distribution(section[key], values)
    assert section["zero_iou_fraction"] == np.mean(expected["iou"] == 0)
    assert section["zero_iou_fraction"] <= 7 / 9


def test_mismatch_kl_js_ret_exposures_against_independent_numpy(prepared, tmp_path):
    directory, _, _ = prepared
    epochs = 4
    section = diagnostics.run_diagnostics(*prepared, tmp_path / "report.json", epochs=epochs)["mismatch"]
    assert (section["epochs"], section["temperature"]) == (epochs, losses.TEMPERATURE)
    assert section["salts"] == {"vfixed": perms.SALT_VFIXED, "vepoch": perms.SALT_VEPOCH, "ws": perms.SALT_WS}
    with np.load(directory / "formal_view_logits.npz") as formal:
        logits, ids = formal["logits"], formal["image_ids"]
    q = probability(logits[:, 1:] / losses.TEMPERATURE)
    meta = json.loads((directory / "train_views.json").read_text())["meta"]
    boxes = [np.array(row[1:]) / [w, h, w, h] for row, (w, h) in zip(meta["view_boxes"], meta["oriented_sizes"])]
    values, counts = reference_assignment(q, boxes, perms.cycle_table(ids, perms.SALT_VFIXED))
    fixed = section["vfixed"]
    np.testing.assert_array_equal(fixed["transition_counts"], counts)
    np.testing.assert_array_equal(counts.sum(axis=1), np.full(9, len(ids)))
    np.testing.assert_array_equal(counts.diagonal(), np.zeros(9, dtype=int))
    check_mismatch_values(fixed, values)

    ve = section["vepoch"]
    assert [r["epoch"] for r in ve["per_epoch"]] == list(range(1, epochs + 1))
    all_values, mappings = [], []
    exposures = np.zeros((9, 9), dtype=int)
    for row in ve["per_epoch"]:
        mapping = perms.cycle_table(ids, perms.SALT_VEPOCH, row["epoch"])
        values, counts = reference_assignment(q, boxes, mapping)
        np.testing.assert_array_equal(row["transition_counts"], counts)
        check_mismatch_values(row, values)
        all_values.append(values)
        mappings.append(mapping)
        exposures += counts
    np.testing.assert_array_equal(ve["exposure_counts"], exposures)
    np.testing.assert_array_equal(exposures.sum(axis=1), np.full(9, len(ids) * epochs))
    check_mismatch_values(ve, {key: np.concatenate([v[key] for v in all_values]) for key in values})
    distinct = [len({m[i, j] for m in mappings}) for i in range(len(ids)) for j in range(9)]
    assert_distribution(ve["distinct_sources_per_image_position"], distinct, np.arange(10) - .5)
    relative = probability((logits[:, 1:] - logits[:, :1]) / losses.TEMPERATURE)
    image_mean = relative.mean(axis=1, keepdims=True)
    ret = np.sum(relative * np.log(relative / image_mean), axis=-1).mean(axis=1)
    assert_distribution(section["ret"]["per_image_mean_kl"], ret)


@pytest.mark.parametrize("key", ["val_view_top1", "val_view_macro_recall"])
def test_teacher_report_mismatch_raises_without_replacing_output(prepared, tmp_path, key):
    directory, _, _ = prepared
    path = directory / "teacher_report.json"
    report = json.loads(path.read_text())
    report[key][3] = 1 if report[key][3] == 0 else 0
    path.write_text(json.dumps(report), encoding="utf-8")
    out = tmp_path / "report.json"
    out.write_bytes(b'{"existing": true}')
    with pytest.raises(ValueError, match=rf"{key}\[3\].*recomputed"):
        diagnostics.run_diagnostics(*prepared, out)
    assert out.read_bytes() == b'{"existing": true}'


@pytest.mark.parametrize("name", ["train_global", "train_views", "oof_view_logits", "formal_view_logits"])
def test_misaligned_training_artifacts_fail(prepared, tmp_path, name):
    directory, _, _ = prepared
    if name in ("train_global", "train_views"):
        path = directory / f"{name}.json"
        sidecar = json.loads(path.read_text())
        sidecar["meta"]["image_ids"].reverse()
        path.write_text(json.dumps(sidecar), encoding="utf-8")
    else:
        path = directory / f"{name}.npz"
        with np.load(path) as data:
            ids = data["image_ids"][::-1]
        replace_arrays(path, image_ids=ids)
    with pytest.raises(ValueError, match=name + ".*image_ids"):
        diagnostics.run_diagnostics(*prepared, tmp_path / "out.json")


def test_cross_fit_leak_fails(prepared, tmp_path):
    directory, _, _ = prepared
    with np.load(directory / "oof_view_logits.npz") as data:
        held_out = np.flatnonzero(data["folds"] == 2)[0]
    path = directory / "oof_heads.npz"
    with np.load(path) as heads:
        leaking = np.append(heads["train_indices_2"], held_out)
    replace_arrays(path, train_indices_2=leaking)
    with pytest.raises(AssertionError, match="complement of scoring fold 2"):
        diagnostics.run_diagnostics(*prepared, tmp_path / "out.json")


def test_stale_weight_inputs_and_modified_table_fail(prepared, tmp_path):
    _, manifest, tables = prepared
    table = tables / "ws_tc_g1.npz"
    with np.load(table) as data:
        wrong = data["weights"][::-1]
    replace_arrays(table, weights=wrong)
    with pytest.raises(ValueError, match="ws_tc_g1.npz.*SHA256"):
        diagnostics.run_diagnostics(*prepared, tmp_path / "out.json")
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="input SHA256"):
        diagnostics.run_diagnostics(*prepared, tmp_path / "out.json")


def test_zero_bw_cv_and_skipped_js_are_reportable(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    tables = tmp_path / "weights"
    weight_tables.generate_weight_tables(directory, manifest, tables, [0])
    report = diagnostics.run_diagnostics(directory, manifest, tables, tmp_path / "out.json", epochs=1)
    assert set(report["within_between"]) == {"bw_tc_g0.npz"}
    ratio, = report["caches_and_scores"]["wraw_vs_bw_tc"]
    assert ratio["bw_tc_cv"] == 0
    with np.load(tables / "wraw_match_g0.npz") as table:
        assert ratio["wraw_cv"] == table["weights"].std() / table["weights"].mean() > 0
    assert ratio["cv_ratio"] is None and "zero" in ratio["cv_ratio_reason"]


def test_diagnostics_can_read_archived_same_gamma_wraw(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    tables = tmp_path / "weights"
    index = weight_tables.generate_weight_tables(directory, manifest, tables, [0])
    entry = next(row for row in index["tables"] if row["type"] == "wraw_match")
    matched = tables / entry["filename"]
    with np.load(matched) as archive:
        ids, uniform = archive["image_ids"], np.ones_like(archive["weights"])
    matched.unlink()
    raw = tables / "wraw_g0.npz"
    np.savez(raw, image_ids=ids, weights=uniform)
    entry.clear()
    entry.update(filename=raw.name, type="wraw", gamma=0, sha256=file_sha256(raw), mean=1, cv=0, min=1, max=1)
    (tables / "index.json").write_text(json.dumps(index))
    report = diagnostics.run_diagnostics(directory, manifest, tables, tmp_path / "report.json", epochs=1)
    ratio, = report["caches_and_scores"]["wraw_vs_bw_tc"]
    assert ratio["wraw_cv"] == ratio["bw_tc_cv"] == 0 and ratio["cv_ratio"] is None


def test_saturated_targets_retain_finite_logit_kl_and_histogram_tail():
    logits = np.zeros((1, 10, 3))
    logits[0, 1, 0] = logits[0, 2, 1] = 4000
    kl, js, ret = diagnostics._target_distances(logits)
    assert kl[0, 0, 1] == 4000 / losses.TEMPERATURE
    assert js[0, 0, 1] == pytest.approx(np.log(2), abs=1e-15)
    assert np.isfinite(ret).all()
    tail = diagnostics._distribution(kl[0, :1, 1], diagnostics.MAGNITUDE_EDGES)
    assert tail["histogram"]["edges"][-1] is None and tail["histogram"]["counts"][-1] == 1


def ferkd_test_logits(true_probability):
    other = (1 - true_probability) / 2
    probs = np.stack((true_probability, other, other), axis=-1)
    return np.log(probs / probs.max(axis=-1, keepdims=True))


def test_ferkd_threshold_endpoints_and_score_types():
    thresholds = np.array([0.15, 0.30, 0.95])
    # Each row has three crops below, three at, and three above its threshold.
    local = np.repeat(thresholds[:, None] + [-0.001, 0, 0.001], 3, axis=1)
    logits = ferkd_test_logits(np.column_stack((np.full(3, 0.999), local)))
    labels = torch.zeros(3, dtype=torch.long)
    scores = baselines.ferkd_scores(torch.as_tensor(logits, dtype=torch.float32), labels, "true")
    assert torch.equal(scores[:, 4], torch.tensor(thresholds, dtype=torch.float32))
    assert (scores[:, 1] < scores[:, 4]).all() and (scores[:, 4] < scores[:, 7]).all()

    section = diagnostics.ferkd_diagnostics(logits, labels, 1.0)
    assert section["degenerate_thresholds"] == {"near_A": 0.01, "near_B": 0.99}
    assert [(r["score_type"], r["epsilon"]) for r in section["configs"]] == [
        ("true", 0.1), ("max", 0.1), ("true", 0.2), ("max", 0.2)]
    for row in section["configs"]:
        assert (row["lower"], row["calib_upper"], row["upper"]) == (0.15, 0.30, 0.95)
        assert (row["apply_to"], row["denominator"], row["overview_always_kept"]) == ("local", "kept", True)
        if row["score_type"] == "true":
            counts = {"dropped": 6, "calibrated": 12, "kept": 9}
            kept_per_image = [0, 3, 6]
        else:
            counts = {"dropped": 3, "calibrated": 0, "kept": 24}
            kept_per_image = [9, 9, 6]
        assert row["all_counts"] == {**counts, "kept": counts["kept"] + 3}
        assert row["local_counts"] == counts
        assert row["local_fractions"] == {name: count / 27 for name, count in counts.items()}
        assert row["local_kept_plus_calibrated_fraction"] == (counts["calibrated"] + counts["kept"]) / 27
        assert row["kept_locals_per_image_histogram"] == np.bincount(kept_per_image, minlength=10).tolist()
        assert row["degenerate"] is None


def test_ferkd_uses_training_precision_when_rounding_changes_plan():
    logits = ferkd_test_logits(np.full((1, 10), 0.30 + 1e-9))
    labels = torch.tensor([0])
    teacher64 = torch.from_numpy(logits)
    for teacher_logits, expected_state in ((teacher64, 2), (teacher64.float(), 1)):
        scores = baselines.ferkd_scores(teacher_logits, labels, "true")
        assert baselines.ferkd_plan(scores)[0, 1:].tolist() == [expected_state] * 9

    section = diagnostics.ferkd_diagnostics(logits, labels, 1.0, configs=diagnostics.FERKD_CONFIGS[:1])
    assert section["logits_dtype"] == "float32"
    row, = section["configs"]
    assert row["local_counts"] == {"dropped": 0, "calibrated": 9, "kept": 0}


@pytest.mark.parametrize(("kept", "flag"), [
    (8, "near_A"), (9, None), (10, None), (890, None), (891, None), (892, "near_B"),
])
def test_ferkd_strict_local_kept_fraction(kept, flag):
    # Uniform probabilities calibrate all four-class targets. Triple the true-class
    # mass on exactly the selected crops to give them a teacher probability of 0.5.
    logits = np.zeros((100, 10, 4))
    images, crops = np.divmod(np.arange(kept), 9)
    logits[images, crops + 1, 0] = np.log(3)
    labels = np.zeros(100, dtype=np.int64)
    section = diagnostics.ferkd_diagnostics(logits, labels, 1.0, configs=diagnostics.FERKD_CONFIGS[:1])
    row, = section["configs"]
    assert row["local_fractions"]["kept"] == kept / 900
    assert row["local_kept_plus_calibrated_fraction"] == 1.0
    assert row["degenerate"] == flag


def assert_matches_ferkd_plan(row, plan):
    local = plan[:, 1:]
    counts = baselines.ferkd_stats(local)
    assert row["all_counts"] == baselines.ferkd_stats(plan)
    assert row["local_counts"] == counts
    assert row["local_fractions"] == {name: count / local.numel() for name, count in counts.items()}
    assert row["local_kept_plus_calibrated_fraction"] == (counts["kept"] + counts["calibrated"]) / local.numel()
    kept_per_image = (local.numpy() == 2).sum(axis=1)
    assert row["kept_locals_per_image_histogram"] == np.bincount(kept_per_image, minlength=10).tolist()


def test_ferkd_batches_match_single_training_plan(monkeypatch):
    rng = np.random.default_rng(1301)
    logits = rng.normal(scale=3, size=(131, 10, 7))
    labels = rng.integers(7, size=131)
    score_T = 1.7
    score_fn = baselines.ferkd_scores
    batch_sizes = set()

    def record_scores(block, y, score_type, score_T):
        assert block.dtype == torch.float32
        batch_sizes.add(len(block))
        return score_fn(block, y, score_type, score_T)

    monkeypatch.setattr(baselines, "ferkd_scores", record_scores)
    section = diagnostics.ferkd_diagnostics(logits, labels, score_T)
    assert batch_sizes == {64, 3}
    teacher_logits = torch.as_tensor(logits, dtype=torch.float32)
    for row in section["configs"]:
        scores = score_fn(teacher_logits, torch.from_numpy(labels), row["score_type"], score_T)
        assert_matches_ferkd_plan(row, baselines.ferkd_plan(scores))


def test_ferkd_report_matches_dataset_and_cli_temperature(prepared, tmp_path):
    directory, manifest, tables = prepared
    dataset = RAVDDataset({
        "dataset": "synthetic", "manifest_path": manifest, "image_root": tmp_path,
        "formal_head_path": directory / "formal_head.npz", "weight_table_path": None,
        "teacher_global_cache": directory / "train_global.npz", "teacher_view_cache": directory / "train_views.npz",
    }, "train")
    data = weight_tables.load_training_inputs(directory, manifest)
    np.testing.assert_array_equal(dataset.t_views.numpy(), data.formal_logits.astype(np.float32))
    labels = torch.tensor([row["label"] for _, row in dataset.rows])
    default_path, explicit_path = tmp_path / "default.json", tmp_path / "explicit.json"
    default = diagnostics.run_diagnostics(*prepared, default_path, epochs=1)
    assert json.loads(default_path.read_text()) == default
    diagnostics.main(["--teacher-dir", str(directory), "--manifest", str(manifest), "--weights-dir", str(tables),
                      "--epochs", "1", "--out", str(explicit_path), "--ferkd-score-T", "4.0"])
    explicit = json.loads(explicit_path.read_text())
    for key in ("caches_and_scores", "within_between", "mismatch", "theory"):
        assert default[key] == explicit[key]
    tau = json.loads((directory / "teacher_report.json").read_text())["formal_raw_temperature"]
    for report, temperature, source in ((default, tau, "formal_raw_temperature"), (explicit, 4.0, "explicit")):
        section = report["ferkd"]
        assert (section["score_T"], section["score_T_source"], section["logits_dtype"]) == (
            temperature, source, "float32")
        for row in section["configs"]:
            scores = baselines.ferkd_scores(dataset.t_views, labels, row["score_type"], temperature)
            assert_matches_ferkd_plan(row, baselines.ferkd_plan(scores))


@pytest.mark.parametrize("temperature", [0, -1, np.nan, np.inf])
def test_ferkd_rejects_invalid_score_temperature(temperature):
    with pytest.raises(ValueError, match="score_T"):
        diagnostics.ferkd_diagnostics(np.zeros((1, 10, 2)), [0], temperature)


def test_ferkd_nonfinite_training_scores_cannot_count_as_dropped():
    logits = np.zeros((1, 10, 2))
    logits[..., 0] = 1e40
    with pytest.raises(ValueError, match="non-finite FerKD scores"):
        diagnostics.ferkd_diagnostics(logits, [0], 1.0)


def assert_delta_summary(summary, values):
    assert summary["n"] == values.size
    np.testing.assert_allclose([summary["mean"], summary["std"]], [values.mean(), values.std()],
                               rtol=1e-12, atol=2e-15)
    assert list(summary["quantiles"]) == [format(p, "g") for p in LEVELS[1:-1]]
    np.testing.assert_allclose(list(summary["quantiles"].values()), np.quantile(values, LEVELS[1:-1]),
                               rtol=1e-12, atol=2e-15)


def assert_spearman(result, x, y):
    coefficient, p = spearmanr(x, y)
    np.testing.assert_allclose([result["coefficient"], result["p_value"]], [coefficient, p],
                               rtol=1e-12, atol=2e-15)


def test_theory_against_five_heads_and_known_saturation_counts(tmp_path, monkeypatch):
    directory, manifest = make_teacher(tmp_path, theory_example=True)
    tables = tmp_path / "weights"
    weight_tables.generate_weight_tables(directory, manifest, tables, [1])
    cache_names = []
    load_cache = diagnostics.teacher.load_cache

    def checked_cache(path, **kwargs):
        assert path.name in {"train_global.npz", "train_views.npz", "val_views.npz"}
        cache_names.append(path.name)
        return load_cache(path, **kwargs)

    monkeypatch.setattr(diagnostics.teacher, "load_cache", checked_cache)
    report = diagnostics.run_diagnostics(directory, manifest, tables, tmp_path / "report.json", epochs=1)["theory"]
    assert set(cache_names) == {"train_global.npz", "train_views.npz", "val_views.npz"}
    assert report["validation_reason"] is None
    records = json.loads(manifest.read_bytes())["records"]
    y, val_y = (np.array([r["label"] for r in records if r["split"] == split]) for split in ("train", "val"))
    rows = np.arange(len(y))
    with np.load(directory / "formal_view_logits.npz") as formal, np.load(directory / "oof_view_logits.npz") as oof:
        scale = oof["tau_per_image"][:, None, None]
        d_tr = (log_softmax(formal["logits"][:, 1:] / scale, axis=-1)[rows, :, y]
                - log_softmax(oof["logits"][:, 1:] / scale, axis=-1)[rows, :, y])
    with np.load(directory / "formal_head.npz") as formal, np.load(directory / "oof_heads.npz") as oof:
        W, b, fold_W, fold_b, tau = formal["W"], formal["b"], oof["W"], oof["b"], oof["tau"]
    with np.load(directory / "train_global.npz") as cache:
        global_logits = cache["features"].astype(np.float64) @ W.T + b
    p_global_y = probability(global_logits)[rows, y]
    e1, e2, e3 = report["E1"], report["E2"], report["E3"]
    assert_delta_summary(e1["D_tr"], d_tr)
    np.testing.assert_allclose([e1["within_image_std_mean"], e1["between_image_std"]],
                               [d_tr.std(axis=1).mean(), d_tr.mean(axis=1).std()], rtol=1e-12, atol=2e-15)
    assert_spearman(e1["residual_spearman"], d_tr.mean(axis=1), 1 - p_global_y)
    assert e2["formal_W_frobenius"] == 2
    assert e2["train_global_top1"] == np.mean(global_logits.argmax(axis=-1) == y)
    assert e2["train_global_nll"] == pytest.approx(-np.log(p_global_y).mean(), rel=1e-14)
    # For four classes with only the true logit offset by z, p_y = exp(z)/(3 + exp(z)).
    # Four of nine offsets saturate at mean tau. The five fold counts are 8, 0, 4, 6, 0.
    assert e2["formal_saturated_fraction"] == 4 / 9
    assert e2["oof_saturated_fraction"] == (8 + 0 + 4 + 6 + 0) / 45

    with np.load(directory / "val_views.npz") as cache:
        x = cache["features"][:, 1:].astype(np.float64)
    formal = x @ W.T + b
    correct = formal.argmax(-1) == val_y[:, None]
    val_rows = np.arange(len(val_y))
    ps = [probability((x @ wk.T + bk) / t) for wk, bk, t in zip(fold_W, fold_b, tau)]
    py = [p[val_rows, :, val_y] for p in ps]
    d_val = np.stack([
        log_softmax(formal / t, axis=-1)[val_rows, :, val_y]
        - log_softmax((x @ wk.T + bk) / t, axis=-1)[val_rows, :, val_y]
        for wk, bk, t in zip(fold_W, fold_b, tau)
    ], axis=-1)
    actual_d, _, _ = diagnostics._validation_crop_scores(x, val_y, formal, fold_W, fold_b, tau)
    np.testing.assert_array_equal(actual_d[..., 0], np.zeros_like(correct))
    assert np.any(actual_d[..., 1:] != 0)
    assert_delta_summary(e1["D_val"], d_val)
    assert e1["mean_gap"] == pytest.approx(d_tr.mean() - d_val.mean(), rel=1e-12, abs=2e-15)

    scores = np.mean(py, axis=0).ravel()
    pairwise = []
    for p, q in combinations(ps, 2):
        midpoint = (p + q) / 2
        pairwise.append(.5 * (p * np.log(p / midpoint) + q * np.log(q / midpoint)).sum(axis=-1))
    js = np.mean(pairwise, axis=0).ravel()
    ordered = sorted(range(len(scores)), key=lambda i: (scores[i], i))
    accuracies, divergences = [], []
    assert len(e3["groups"]) == 10
    for i, idx in enumerate(np.array_split(ordered, 10)):
        row = e3["groups"][i]
        assert (row["group"], row["n"]) == (i + 1, len(idx))
        accuracies.append(correct.ravel()[idx].mean())
        divergences.append(js[idx].mean())
        np.testing.assert_allclose([row["mean_r_val"], row["formal_top1"], row["mean_pairwise_js"]],
                                   [scores[idx].mean(), accuracies[-1], divergences[-1]], rtol=1e-12, atol=2e-15)
    assert_spearman(e3["formal_top1_spearman"], np.arange(1, 11), accuracies)
    assert_spearman(e3["pairwise_js_spearman"], np.arange(1, 11), divergences)


@pytest.mark.parametrize("n", [9, 27])
def test_theory_stable_rank_ties_and_empty_groups(n):
    shape = (n // 9, 9)
    scores = np.full(shape, .5)
    js = np.full(shape, .125)
    correct = (np.arange(n) % 4 == 0).reshape(shape)
    result = diagnostics._reliability_groups(scores, js, correct)
    assert len(result["groups"]) == 10
    for row, positions in zip(result["groups"], np.array_split(np.arange(n), 10)):
        assert row["n"] == len(positions)
        if len(positions):
            assert row["formal_top1"] == np.mean(positions % 4 == 0)
            assert row["mean_r_val"] == .5 and row["mean_pairwise_js"] == .125
        else:
            assert row["formal_top1"] is row["mean_r_val"] is row["mean_pairwise_js"] is None
    assert result["pairwise_js_spearman"] == {"coefficient": None, "p_value": None}


@pytest.mark.parametrize("filename", ["val_views.npz", "val_views.json"])
def test_missing_validation_cache_preserves_train_theory(prepared, tmp_path, filename):
    directory, _, _ = prepared
    full = diagnostics.run_diagnostics(*prepared, tmp_path / "full.json", epochs=1)["theory"]
    (directory / filename).unlink()
    report = diagnostics.run_diagnostics(*prepared, tmp_path / "partial.json", epochs=1)
    actual = report["theory"]
    assert actual["E1"] == {**full["E1"], "D_val": None, "mean_gap": None}
    assert actual["E2"] == full["E2"] and actual["E3"] is None
    assert filename in actual["validation_reason"]
    caches = report["caches_and_scores"]
    assert caches["val_view_top1"] is caches["val_view_macro_recall"] is None
    assert actual["validation_reason"] == caches["val_view_metrics_reason"]


def test_validation_feature_ids_are_checked_before_theory(prepared, tmp_path):
    directory, _, _ = prepared
    sidecar = directory / "val_views.json"
    record = json.loads(sidecar.read_bytes())
    record["meta"]["image_ids"].reverse()
    sidecar.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="val_views.*image_ids"):
        diagnostics.run_diagnostics(*prepared, tmp_path / "report.json", epochs=1)


def test_validation_heads_score_features_in_bounded_blocks(tmp_path, monkeypatch):
    n = 513
    directory, manifest = make_teacher(tmp_path, n_val=n)
    tables = tmp_path / "weights"
    weight_tables.generate_weight_tables(directory, manifest, tables, [1])
    head_logits = diagnostics.teacher.head_logits
    batch_sizes = []

    def checked_logits(x, W, b):
        if x.ndim == 3:
            assert x.shape[1] == 9 and x.dtype == np.float64 and 0 < len(x) <= 512
            batch_sizes.append(len(x))
        return head_logits(x, W, b)

    monkeypatch.setattr(diagnostics.teacher, "head_logits", checked_logits)
    theory = diagnostics.run_diagnostics(directory, manifest, tables, tmp_path / "report.json", epochs=1)["theory"]
    assert sum(batch_sizes) == 6 * n
    assert theory["E1"]["D_val"]["n"] == n * 9 * 5
    assert sum(row["n"] for row in theory["E3"]["groups"]) == n * 9


def test_pairwise_js_for_saturated_validation_heads():
    features = np.ones((1, 9, 1))
    fold_W = np.zeros((5, 2, 1))
    fold_b = np.array([[1500., 0]] * 3 + [[0., 1500]] * 2)
    formal = np.broadcast_to(fold_b[0], (1, 9, 2))
    delta, scores, js = diagnostics._validation_crop_scores(features, np.array([0]), formal, fold_W, fold_b, np.ones(5))
    assert np.isfinite(delta).all()
    np.testing.assert_array_equal(scores, np.full((1, 9), 3 / 5))
    np.testing.assert_allclose(js, 6 / 10 * np.log(2), rtol=1e-15, atol=0)
