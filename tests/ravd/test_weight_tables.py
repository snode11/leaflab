from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_STORED, ZipFile

import numpy as np
from PIL import Image
import pytest

from experiments.ravd import perms, teacher, views, weight_tables, weights
from experiments.ravd.data.dataset import RAVDDataset


def make_teacher(root, *, theory_example=False, n_val=6):
    """Small, hand-built five-fold teacher artifacts, including an unsupported validation class."""
    directory = root / "teacher"
    directory.mkdir()
    rng = np.random.default_rng(1407)
    classes = ["甲", "乙", "丙", "丁"]
    train_labels = np.array([2, 0, 1, 2, 3, 0, 3, 1, 2, 3, 0, 1, 2, 3, 0])
    val_labels = np.resize([2, 1, 1, 0, 1, 2], n_val)
    folds = (np.arange(len(train_labels)) * 2 + 3) % 5
    records = []
    for split, labels in (("train", train_labels), ("val", val_labels)):
        for i, y in enumerate(labels):
            image_id = f"{split}-花-{len(labels) - i:02d}"
            records.append({"split": split, "image_id": image_id, "label": int(y),
                            "fold": int(folds[i]) if split == "train" else None,
                            "path": image_id + ".png", "dup_group": None, "file_sha256": None})
    records.insert(3, records.pop())
    records.insert(0, {"split": "test", "image_id": "test-only", "label": 0, "fold": None,
                       "path": "test-only.png", "dup_group": None, "file_sha256": None})
    manifest = {"schema": "ravd_split_manifest_v1", "dataset": "synthetic",
                "class_names": classes, "records": records}
    manifest_path = root / "split.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    dim = 5
    W = rng.normal(scale=.8, size=(len(classes), dim))
    b = rng.normal(scale=.2, size=len(classes))
    lam = 0.01
    fold_W = rng.normal(scale=.6, size=(5, len(classes), dim))
    fold_b = rng.normal(scale=.25, size=(5, len(classes)))
    tau = np.array([.75, 1.35, 1.9, .95, 1.55])
    if theory_example:
        W = np.eye(len(classes), dim)
        b = np.full(len(classes), 7.0)
        fold_W = np.array([1, 0, -1, 2, .5])[:, None, None] * W
        fold_b = np.tile(b, (5, 1))
        tau = np.array([.5, 1, 1.5, 2, 2.5])
    np.savez(directory / "formal_head.npz", W=W, b=b, lam=lam)
    np.savez(directory / "oof_heads.npz", W=fold_W, b=fold_b, tau=tau,
             **{f"train_indices_{k}": np.flatnonzero(folds != k) for k in range(5)})
    features = {}
    for split in ("train", "val"):
        rows = [r for r in records if r["split"] == split]
        sizes = [(12, 8) if i % 2 == 0 else (11, 7 + i % 4) for i in range(len(rows))]
        meta = {
            "dataset": manifest["dataset"], "split": split, "image_ids": [r["image_id"] for r in rows],
            "labels": [r["label"] for r in rows], "oriented_sizes": sizes,
            "class_order_sha256": hashlib.sha256(json.dumps(classes).encode()).hexdigest(),
            "split_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "encoder_sha256": hashlib.sha256(b"synthetic").hexdigest(),
            "head_sha256": hashlib.sha256((directory / "formal_head.npz").read_bytes()).hexdigest(),
            "code_sha256": {"teacher.py": hashlib.sha256(Path(teacher.__file__).read_bytes()).hexdigest()},
        }
        for kind in ("global", "views"):
            name = f"{split}_{kind}"
            shape = (len(rows), 10, dim) if kind == "views" else (len(rows), dim)
            features[name] = rng.normal(size=shape).astype(np.float32)
            if theory_example and name == "train_views":
                features[name][:, 1:] = 0
                features[name][np.arange(len(rows)), 1:, meta["labels"]] = [-12, -8, -6, -3, 0, 3, 6, 8, 12]
            boxes = [views.grid_boxes(w, h) if kind == "views" else [(0, 0, w, h)] for w, h in sizes]
            teacher.save_cache(directory / f"{name}.npz", {"features": features[name]},
                               {**meta, "view_boxes": boxes})

    ids = np.asarray([r["image_id"] for r in records if r["split"] == "train"])
    train = features["train_views"].astype(np.float64)
    oof = np.stack([x @ fold_W[k].T + fold_b[k] for x, k in zip(train, folds)])
    np.savez(directory / "oof_view_logits.npz", image_ids=ids, folds=folds,
             logits=oof, tau_per_image=tau[folds])
    np.savez(directory / "formal_view_logits.npz", image_ids=ids, logits=train @ W.T + b)

    y = np.array([r["label"] for r in records if r["split"] == "val"])
    val_global = features["val_global"].astype(np.float64)
    global_acc = np.mean((val_global @ W.T + b).argmax(-1) == y)
    gaps = [np.mean((val_global @ wk.T + bk).argmax(-1) == y) - global_acc
            for wk, bk in zip(fold_W, fold_b)]
    correct = (features["val_views"].astype(np.float64) @ W.T + b).argmax(-1) == y[:, None]
    report = {"tau": tau.tolist(), "formal_raw_temperature": float(tau.mean()), "lambda": lam,
              "fold_accuracy_gap": gaps, "val_view_top1": correct.mean(axis=0).tolist(),
              "val_view_macro_recall": np.mean([correct[y == c].mean(axis=0) for c in np.unique(y)],
                                              axis=0).tolist()}
    (directory / "teacher_report.json").write_text(json.dumps(report), encoding="utf-8")
    return directory, manifest_path


def replace_arrays(path, **updates):
    with np.load(path, allow_pickle=False) as archive:
        arrays = dict(archive)
    np.savez(path, **{**arrays, **updates})


def test_cli_tables_equal_reference_and_are_catalogued(tmp_path):
    directory, manifest_path = make_teacher(tmp_path)
    out = tmp_path / "weights"
    out.mkdir()
    subprocess.run([sys.executable, "-m", "experiments.ravd.weight_tables", "--teacher-dir", directory,
                    "--manifest", manifest_path, "--out", out, "--gammas", "0.5", "1", "2"], check=True)
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    inputs = {"manifest": manifest_path, **{f: directory / f for f in
              ("oof_heads.npz", "oof_view_logits.npz", "formal_view_logits.npz")}}
    assert index["input_sha256"] == {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in inputs.items()}
    assert index["failed_tables"] == []
    entries = {entry["filename"]: entry for entry in index["tables"]}
    assert len(entries) == len(index["tables"]) == 24
    assert set(entries) == {p.name for p in out.glob("*.npz")}
    rows = [r for r in json.loads(manifest_path.read_text())["records"] if r["split"] == "train"]
    ids, labels = np.array([r["image_id"] for r in rows]), np.array([r["label"] for r in rows])
    with np.load(directory / "oof_view_logits.npz") as oof, np.load(directory / "formal_view_logits.npz") as formal:
        r = weights.true_class_scores(oof["logits"][:, 1:], oof["tau_per_image"], labels)
        js_score = weights.js_consistency_scores(oof["logits"], oof["tau_per_image"])
        with np.load(directory / "oof_heads.npz") as heads:
            raw_tau = teacher.formal_raw_temperature([{"fold": k, "tau": t} for k, t in enumerate(heads["tau"])])
        raw_taus = np.full(len(ids), raw_tau)
        raw = weights.true_class_scores(formal["logits"][:, 1:], raw_taus, labels)
        raw_js = weights.js_consistency_scores(formal["logits"], raw_taus)
    mapping = perms.cycle_table(ids, perms.SALT_WS)
    for g in (.5, 1., 2.):
        bw = weights.normalise(r, g)
        target = weights.coefficient_of_variation(bw)
        gamma_js, achieved = weights.match_gamma(js_score, target_cv=target)
        js = weights.normalise(js_score, gamma_js)
        assert abs(weights.coefficient_of_variation(js) - target) <= 1e-9
        expected = {"bw_tc": bw,
                    "wm_tc": weights.image_mean_weights(bw), "ws_tc": weights.permute_weights(bw, mapping),
                    "js_match": js, "wm_js_match": weights.image_mean_weights(js),
                    "ws_js_match": weights.permute_weights(js, mapping)}
        for kind, scores, pair in (("wraw_match", raw, "bw_tc"), ("wraw_js_match", raw_js, "js_match")):
            raw_target = weights.coefficient_of_variation(expected[pair])
            matched_gamma, _ = weights.match_gamma(scores, raw_target)
            expected[kind] = weights.normalise(scores, matched_gamma)
            entry = entries[f"{kind}_g{g:g}.npz"]
            assert (entry["kind"], entry["paired_table"]) == (kind, f"{pair}_g{g:g}.npz")
            assert entry["reachable"] is True and entry["reason"] is None
            assert (entry["gamma_raw"], entry["target_cv"]) == (matched_gamma, raw_target)
            assert entry["achieved_cv"] == entry["cv"]
            assert entry["residual"] == entry["achieved_cv"] - raw_target
            assert abs(entry["residual"]) < 1e-8
        for kind, values in expected.items():
            name = f"{kind}_g{g:g}.npz"
            entry = entries[name]
            assert (entry["type"], entry["gamma"]) == (kind, g)
            assert entry["sha256"] == hashlib.sha256((out / name).read_bytes()).hexdigest()
            with ZipFile(out / name) as archive:
                assert all(item.compress_type == ZIP_STORED for item in archive.infolist())
            with np.load(out / name, allow_pickle=False) as table:
                assert set(table.files) == {"image_ids", "weights"}
                assert table["image_ids"].dtype.kind == "U" and table["weights"].dtype == np.float64
                np.testing.assert_array_equal(table["image_ids"], ids)
                np.testing.assert_array_equal(table["weights"], values)
            assert entry["mean"] == values.mean()
            assert abs(entry["mean"] - 1) <= 1e-12
            assert (entry["cv"], entry["min"], entry["max"]) == (values.std() / values.mean(),
                                                                values.min(), values.max())
            if kind in ("js_match", "wm_js_match", "ws_js_match"):
                assert (entry["gamma_js"], entry["achieved_cv"], entry["target_cv"]) == (gamma_js, achieved, target)


def test_dataset_reads_generated_table(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    out = tmp_path / "weights"
    weight_tables.generate_weight_tables(directory, manifest, out, [1])
    config = {"manifest_path": manifest, "dataset": "synthetic", "image_root": tmp_path,
              "formal_head_path": directory / "formal_head.npz", "teacher_global_cache": directory / "train_global.npz",
              "teacher_view_cache": directory / "train_views.npz", "weight_table_path": out / "ws_tc_g1.npz"}
    dataset = RAVDDataset(config, "train")
    with np.load(config["weight_table_path"], allow_pickle=False) as table:
        assert dataset.image_ids == table["image_ids"].tolist()
        np.testing.assert_array_equal(dataset.weights.numpy(), table["weights"].astype(np.float32))
    _, row = dataset.rows[1]
    Image.new("RGB", (11, 8)).save(tmp_path / row["path"])
    sample = dataset[1]
    assert sample["image_id"] == row["image_id"]
    np.testing.assert_array_equal(sample["weights"].numpy(), dataset.weights[1].numpy())


@pytest.mark.parametrize("filename", ["oof_view_logits.npz", "formal_view_logits.npz"])
def test_manifest_order_mismatch_raises(tmp_path, filename):
    directory, manifest = make_teacher(tmp_path)
    path = directory / filename
    with np.load(path) as data:
        reversed_ids = data["image_ids"][::-1]
    replace_arrays(path, image_ids=reversed_ids)
    with pytest.raises(ValueError, match=filename + ".*image_ids"):
        weight_tables.generate_weight_tables(directory, manifest, tmp_path / "out", [1])
    assert not (tmp_path / "out").exists()


def test_nonempty_directory_and_filename_collision(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / ".keep").write_bytes(b"keep")
    with pytest.raises(ValueError, match="empty"):
        weight_tables.generate_weight_tables(directory, manifest, out, [1])
    assert list(out.iterdir()) == [out / ".keep"] and (out / ".keep").read_bytes() == b"keep"
    with pytest.raises(ValueError, match="duplicate"):
        weight_tables.generate_weight_tables(directory, manifest, tmp_path / "collision", [1, 1.0000001])


def test_js_failure_records_three_reasons_and_continues_with_next_gamma(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    out = tmp_path / "out"
    index = weight_tables.generate_weight_tables(directory, manifest, out, [0, 1])
    failures = index["failed_tables"]
    assert {x["filename"] for x in failures} == {f"{k}_g0.npz" for k in ("js_match", "wm_js_match", "ws_js_match")}
    assert all(x["target_cv"] == 0 and "outside reachable range" in x["reason"] for x in failures)
    assert all(not (out / x["filename"]).exists() for x in failures)
    assert len(index["tables"]) == 4 + 8
    assert all((out / f"{k}_g0.npz").is_file() for k in ("bw_tc", "wraw_match", "wm_tc", "ws_tc"))
    assert not (out / "wraw_js_match_g0.npz").exists()
    assert (out / "js_match_g1.npz").is_file()
    assert json.loads((out / "index.json").read_text())["failed_tables"] == failures


def test_constant_js_with_varying_true_class_scores_skips_only_js(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    path = directory / "oof_view_logits.npz"
    with np.load(path) as data:
        same_views = np.repeat(data["logits"][:, :1], 10, axis=1)
    replace_arrays(path, logits=same_views)
    index = weight_tables.generate_weight_tables(directory, manifest, tmp_path / "weights", [.5, 1, 2])
    assert len(index["tables"]) == 12 and len(index["failed_tables"]) == 9
    assert all(e["type"] in {"bw_tc", "wraw_match", "wm_tc", "ws_tc"} for e in index["tables"])
    assert all(e["target_cv"] > 0 and "not increasing" in e["reason"] for e in index["failed_tables"])


@pytest.mark.parametrize("constant,endpoint", [(True, 1e-3), (False, 64.0)])
def test_unreachable_raw_controls_use_closest_endpoint_in_both_families(tmp_path, constant, endpoint):
    directory, manifest = make_teacher(tmp_path)
    path = directory / "formal_view_logits.npz"
    labels = [r["label"] for r in json.loads(manifest.read_bytes())["records"] if r["split"] == "train"]
    with np.load(path) as archive:
        logits = archive["logits"] * .001
    if constant:
        logits.fill(0)
        logits[np.arange(len(labels)), :, labels] = 100
    replace_arrays(path, logits=logits)
    with np.load(directory / "oof_heads.npz") as archive:
        tau = np.full(len(labels), archive["tau"].mean())
    out = tmp_path / "weights"
    weight_tables.generate_weight_tables(directory, manifest, out, [1])
    entries = {e["filename"]: e for e in json.loads((out / "index.json").read_bytes())["tables"]}
    for kind, pair, scores in (
        ("wraw_match", "bw_tc", weights.true_class_scores(logits[:, 1:], tau, labels)),
        ("wraw_js_match", "js_match", weights.js_consistency_scores(logits, tau)),
    ):
        entry = entries[f"{kind}_g1.npz"]
        target = entries[f"{pair}_g1.npz"]["cv"]
        with pytest.raises(RuntimeError) as failure:
            weights.match_gamma(scores, target)
        assert entry["reachable"] is False and entry["reason"] == str(failure.value)
        assert (entry["kind"], entry["paired_table"], entry["gamma"]) == (kind, f"{pair}_g1.npz", 1)
        assert (entry["gamma_raw"], entry["target_cv"]) == (endpoint, target)
        diffs = [abs(weights.coefficient_of_variation(weights.normalise(scores, g)) - target) for g in (1e-3, 64)]
        if constant:
            assert diffs[0] == diffs[1]
        else:
            assert diffs[0] > diffs[1]
        with np.load(out / entry["filename"]) as archive:
            np.testing.assert_array_equal(archive["weights"], weights.normalise(scores, endpoint))
            assert entry["achieved_cv"] == entry["cv"] == weights.coefficient_of_variation(archive["weights"])
        assert entry["residual"] == entry["achieved_cv"] - target


@pytest.mark.parametrize("field", ["folds", "tau_per_image"])
def test_scoring_fold_and_temperature_must_match_manifest_and_heads(tmp_path, field):
    directory, manifest = make_teacher(tmp_path)
    path = directory / "oof_view_logits.npz"
    with np.load(path) as data:
        wrong = np.roll(data[field], 1)
    replace_arrays(path, **{field: wrong})
    with pytest.raises(ValueError, match=field):
        weight_tables.generate_weight_tables(directory, manifest, tmp_path / "out", [1])


def test_zero_wraw_score_fails_without_publishing_partial_output(tmp_path):
    directory, manifest = make_teacher(tmp_path)
    path = directory / "formal_view_logits.npz"
    with np.load(path) as data:
        logits = data["logits"]
    train = [r for r in json.loads(manifest.read_text())["records"] if r["split"] == "train"]
    logits[0, 1, train[0]["label"]] = -1e6
    replace_arrays(path, logits=logits)
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ValueError, match="Wraw scores.*strictly positive"):
        weight_tables.generate_weight_tables(directory, manifest, out, [.5, 1, 2])
    assert list(out.iterdir()) == []
