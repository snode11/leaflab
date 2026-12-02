from __future__ import annotations

import json
import subprocess
import sys

import numpy as np
import pytest

from experiments.ravd import diagnostics, losses, perms, views, weight_tables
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
    assert set(report) == {"caches_and_scores", "within_between", "mismatch"}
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
        raw_cv, bw_cv = cvs[f"wraw_g{g:g}.npz"], cvs[f"bw_tc_g{g:g}.npz"]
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
    assert ratio["bw_tc_cv"] == 0 and ratio["wraw_cv"] == 0
    assert ratio["cv_ratio"] is None and "zero" in ratio["cv_ratio_reason"]


def test_saturated_targets_retain_finite_logit_kl_and_histogram_tail():
    logits = np.zeros((1, 10, 3))
    logits[0, 1, 0] = logits[0, 2, 1] = 4000
    kl, js, ret = diagnostics._target_distances(logits)
    assert kl[0, 0, 1] == 4000 / losses.TEMPERATURE
    assert js[0, 0, 1] == pytest.approx(np.log(2), abs=1e-15)
    assert np.isfinite(ret).all()
    tail = diagnostics._distribution(kl[0, :1, 1], diagnostics.MAGNITUDE_EDGES)
    assert tail["histogram"]["edges"][-1] is None and tail["histogram"]["counts"][-1] == 1
