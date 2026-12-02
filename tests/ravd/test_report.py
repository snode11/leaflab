from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

import numpy as np
import pytest

from experiments.ravd import freeze, report, stats, train


SEEDS = (83, 17, 61, 29, 43)
METHODS = ("A|甲", "B", "C")
FILES = {"report.json", "bootstrap.npz", "tables.md"}


def _put(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _get(path):
    return json.loads(path.read_bytes())


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _spec(root, *, seeds=SEEDS, split="val", n_boot=97):
    labels = np.array([0, 2, 1, 0, 1, 1, 0, 1, 2])
    ids = [f"{split}-图-{12 - i}" for i in range(len(labels))]
    groups = ["d0", None, "d1", "d0", None, "d1", None, None, None]
    rows = [{"split": split, "image_id": i, "label": int(y), "dup_group": g}
            for i, y, g in zip(ids, labels, groups, strict=True)]
    rows.insert(2, {"split": "train", "image_id": "excluded", "label": 2, "dup_group": None})
    _put(root / "manifest.json", {"schema": "ravd_split_manifest_v1", "dataset": "synthetic",
                                  "records": rows, "class_names": ["zero", "one", "two", "absent"]})
    runs = {}
    for i, name in enumerate(METHODS):
        runs[name] = {}
        for seed in seeds:
            directory = root / "runs" / f"method-{i}-{seed}"
            directory.mkdir(parents=True)
            runs[name][str(seed)] = str(directory.relative_to(root))
            config = {"run_name": directory.name, "seed": seed, "dataset": "synthetic", "method": "B",
                      "method_params": {}, "student_backbone": "mobilenet_v3_small", "trainable_stages": None,
                      "coef_a": (i + 1) / 4, "coef_b": 0, "epochs": 1, "batch_size": 2, "drop_last": False,
                      "lr_head": 0.01, "lr_encoder": 0.001, "weight_decay": 0.01, "selection_metric": "macro_recall",
                      "image_root": "images", "manifest_path": "manifest.json", "teacher_global_cache": "global.npz",
                      "teacher_view_cache": "views.npz", "formal_head_path": "head.npz", "weight_table_path": None,
                      "pretrained_state_path": "student.pt", "output_dir": "runs"}
            _put(directory / "config.json", config)
            _put(directory / "run_record.json", {"status": "completed", "config_sha256": train.config_sha256(config)})
            rng = np.random.default_rng([seed, i])
            probs = rng.uniform(0.1, 0.6, size=(len(labels), 4))
            correct = rng.random(len(labels)) < (0.85, 0.2, 0.55)[i]
            winners = np.where(correct, labels, (labels + 1) % 4)
            probs[np.arange(len(labels)), winners] += 2
            probs /= probs.sum(axis=1, keepdims=True)
            probs[0] = [0.5, 0.5, 0, 0]
            np.savez(directory / f"{split}_predictions_selected.npz", image_ids=ids, labels=labels, fused_probs=probs)
    a, b, c = METHODS
    primary = [[c, b], [a, b]]
    if split == "test":
        primary += [[b, c], [b, a]]
    spec = {"schema": "ravd_report_v1", "dataset": "synthetic", "split": split, "runs": runs,
            "manifest_path": "manifest.json", "primary_family": primary, "secondary": [[a, c]],
            "n_boot": n_boot, "rng_seed": 20261210, "alpha": 0.05, "tost_margin": 0.5, "clusters": "manifest_dup_group"}
    if split == "test":
        spec.update(frozen_config_path="frozen.json", unlock_path="TEST_UNLOCK.sha256")
    return _put(root / "report spec.json", spec)


def _reference(path):
    spec = _get(path)
    manifest = _get(path.parent / spec["manifest_path"])
    rows = [r for r in manifest["records"] if r["split"] == spec["split"]]
    y = np.array([r["label"] for r in rows])
    nc = len(manifest["class_names"])
    clusters = [r["dup_group"] for r in rows] if spec["clusters"] else None
    methods, preds = {}, {}
    for name, runs in spec["runs"].items():
        per_seed, preds[name] = {}, {}
        for key in sorted(runs, key=int):
            with np.load(path.parent / runs[key] / f"{spec['split']}_predictions_selected.npz") as saved:
                probs = saved["fused_probs"]
            # The first maximal column is the expected prediction even on the exact tie.
            winner = np.array([np.flatnonzero(row == row.max())[0] for row in probs])
            preds[name][int(key)] = winner
            per_seed[str(int(key))] = {"macro_recall": stats.macro_recall(y, winner, nc),
                                       "top1": stats.accuracy(y, winner), "nll": stats.nll(y, probs)}
        means = {k: np.mean([row[k] for row in per_seed.values()]) for k in ("macro_recall", "top1", "nll")}
        methods[name] = {"per_seed": per_seed, "mean": means}
    primary = list(map(tuple, spec["primary_family"]))
    pairs = primary + list(map(tuple, spec.get("secondary", [])))
    boot = stats.paired_bootstrap(y, preds, pairs, nc, spec["n_boot"], spec["rng_seed"], clusters=clusters)
    bounds = {}
    if primary:
        holm = stats.holm({p: boot[p]["p_value"] for p in primary}, spec["alpha"])
        bounds = stats.holm_lower_bounds(boot, holm)
    return methods, preds, y, boot, bounds


def _check_outputs(spec_path, out, expected):
    spec, result = _get(spec_path), _get(out / "report.json")
    methods, preds, y, boot, bounds = expected
    assert {p.name for p in out.iterdir()} == FILES
    assert (result["dataset"], result["split"]) == (spec["dataset"], spec["split"])
    assert result["methods"] == methods
    assert result["spec_path"] == str(spec_path)
    assert result["spec_sha256"] == _sha(spec_path)
    assert result["manifest_sha256"] == _sha(spec_path.parent / spec["manifest_path"])
    assert result["bootstrap_sha256"] == _sha(out / result["bootstrap_file"])
    assert result["tables_sha256"] == _sha(out / "tables.md")
    assert result["statistics"] == {k: spec[k] for k in ("n_boot", "rng_seed", "alpha", "tost_margin", "clusters")} | {
        "resample_seeds": True, "resampling_unit": "cluster" if spec["clusters"] else "photo"}
    pairs = spec["primary_family"] + spec.get("secondary", [])
    assert [[r["a"], r["b"]] for r in result["primary_family"]] == spec["primary_family"]
    assert [[r["a"], r["b"]] for r in result["secondary"]] == spec.get("secondary", [])
    with np.load(out / result["bootstrap_file"], allow_pickle=False) as archive:
        np.testing.assert_array_equal(archive["pairs"], pairs)
        assert archive["distributions"].shape == (len(pairs), spec["n_boot"])
        for i, row in enumerate(result["primary_family"] + result["secondary"]):
            a, b = pairs[i]
            entry = boot[a, b]
            np.testing.assert_array_equal(archive["distributions"][i], entry["distribution"])
            assert row["bootstrap_row"] == i
            assert row["point_estimate"] == entry["point_estimate"]
            assert row["interval_95"] == list(entry["interval_95"])
            assert row["seed_ids"] == list(entry["seed_ids"])
            assert row["per_seed_diffs"] == entry["per_seed_diffs"].tolist()
            assert row["paired_flips"] == {
                str(s): stats.paired_flips(y, preds[a][s], preds[b][s])._asdict() for s in entry["seed_ids"]}
            assert "distribution" not in row
            if (a, b) not in bounds:
                assert {"p_value", "holm", "tost", "classification", "classification_skip_reason"}.isdisjoint(row)
                continue
            assert row["p_value"] == entry["p_value"]
            assert row["holm"] == bounds[a, b]
            tost = stats.tost(entry["distribution"], margin=spec["tost_margin"], alpha=spec["alpha"])
            assert row["tost"] == json.loads(json.dumps(tost))
            if len(entry["seed_ids"]) == 5:
                label = stats.classify(entry, entry["per_seed_diffs"], bounds[a, b], tost)
                assert row["classification"] == json.loads(json.dumps(label))
                assert "classification_skip_reason" not in row
            else:
                assert row["classification"] is None
                assert f"当前有 {len(entry['seed_ids'])} 个" in row["classification_skip_reason"]
                assert "需要 5 个配对种子" in row["classification_skip_reason"]
    return result


def test_five_seed_frozen_settings_match_joint_stats_and_provenance(tmp_path, monkeypatch):
    path = _spec(tmp_path, n_boot=10000)
    spec, expected = _get(path), _reference(path)
    calls = []
    original = stats.paired_bootstrap

    def observe(y, preds, pairs, *args, **kwargs):
        calls.append(list(pairs))
        return original(y, preds, pairs, *args, **kwargs)

    monkeypatch.setattr(stats, "paired_bootstrap", observe)
    out = tmp_path / "out"
    report.generate_report(path, out)
    result = _check_outputs(path, out, expected)
    assert calls == [list(map(tuple, spec["primary_family"] + spec["secondary"]))]
    sources = {s["path"]: s for s in result["provenance"]}
    assert len(sources) == len(result["provenance"]) == 2 + len(METHODS) * len(SEEDS) * 3
    assert sources[str(path)] == {"role": "spec", "path": str(path), "sha256": _sha(path)}
    manifest = tmp_path / "manifest.json"
    assert sources[str(manifest)] == {"role": "manifest", "path": str(manifest), "sha256": _sha(manifest)}
    for method, runs in spec["runs"].items():
        for key, name in runs.items():
            directory = tmp_path / name
            digest = train.config_sha256(_get(directory / "config.json"))
            for role, filename in (("config", "config.json"), ("run_record", "run_record.json"),
                                   ("predictions", "val_predictions_selected.npz")):
                source = directory / filename
                assert sources[str(source)] == {"role": role, "path": str(source), "sha256": _sha(source),
                                                "method": method, "seed": int(key), "config_sha256": digest,
                                                "status": "completed"}


@pytest.mark.parametrize(("settings", "tost_header"), [
    ({"n_boot": 10000}, "TOST 90% 区间 (pp)"),
    ({"clusters": None, "rng_seed": 713, "alpha": 0.1, "tost_margin": 1.25}, "TOST 80% 区间 (pp)"),
], ids=["frozen-development", "photo-custom-settings"])
def test_three_seeds_keep_inference_and_skip_classification(tmp_path, monkeypatch, settings, tost_header):
    path = _spec(tmp_path, seeds=(17, 29, 43))
    _put(path, {**_get(path), **settings})
    monkeypatch.setattr(stats, "classify", lambda *a, **kw: pytest.fail("classified a three-seed pair"))
    out = tmp_path / "out"
    report.generate_report(path, out)
    result = _check_outputs(path, out, _reference(path))
    text = (out / "tables.md").read_text()
    assert result["primary_family"][0]["classification_skip_reason"] in text
    assert tost_header in text


def test_cli_is_byte_reproducible_and_markdown_matches_json(tmp_path):
    path = _spec(tmp_path)
    out = tmp_path / "one"
    for directory in (out, tmp_path / "two"):
        subprocess.run([sys.executable, "-m", "experiments.ravd.report", "--spec", str(path), "--out", str(directory)],
                       cwd=Path(__file__).resolve().parents[2], check=True)
    assert {p.name for p in out.iterdir()} == FILES
    for name in FILES:
        assert (out / name).read_bytes() == (tmp_path / "two" / name).read_bytes()
    result, md = _get(out / "report.json"), (out / "tables.md").read_text()
    tables = md.split("\n## ")[1:]
    assert [t.splitlines()[0] for t in tables] == ["方法汇总表", "主家族表", "次要比较表", "逐种子差表", "溯源表"]
    footer = f"来源 [report.json](report.json) · 规格 [{path}]({quote(str(path))})"
    for table in tables:
        assert table.rstrip().splitlines()[-1] == footer
        assert table.splitlines().count(footer) == 1
    assert "| 方法 | 种子 | Macro recall (%) | Top-1 (%) | NLL (nats) |" in tables[0]
    name = METHODS[0].replace("|", r"\|")
    m = result["methods"][METHODS[0]]["mean"]
    assert f"| {name} | 均值 | {100 * m['macro_recall']:.2f} | {100 * m['top1']:.2f} | {m['nll']:.4f} |" in tables[0]
    assert "| p | Holm 调整 p | Holm 拒绝 | step-down 下界 (pp) | TOST 90% 区间 (pp) | 等效 | 标签 |" in tables[1]
    p = result["primary_family"][0]
    lo, hi = p["interval_95"]
    bound, tost = p["holm"], p["tost"]
    lo_t, hi_t = tost["interval"]
    assert (f"| C | B | {p['point_estimate']:.2f} | [{lo:.2f}, {hi:.2f}] | {p['p_value']:.4f} | "
            f"{bound['adjusted_p']:.4f} | {'是' if bound['reject'] else '否'} | {bound['lower']:.2f} | "
            f"[{lo_t:.2f}, {hi_t:.2f}] | {'是' if tost['equivalent'] else '否'} | "
            f"{'、'.join(p['classification']['labels'])} |") in tables[1]
    assert "| A | B | A − B (pp) | 未校正 95% 区间 (pp) |" in tables[2]
    assert "| 种子 | A − B (pp) | 仅 A 正确 | 仅 B 正确 | 均正确 | 均错误 |" in tables[3]
    seed = p["seed_ids"][0]
    f = p["paired_flips"][str(seed)]
    assert (f"| C | B | {seed} | {p['per_seed_diffs'][0]:.2f} | {f['a_only']} | "
            f"{f['b_only']} | {f['both_correct']} | {f['both_wrong']} |") in tables[3]
    assert "| 文件类型 | 路径 | SHA256 | 方法 | 种子 | config_sha256 | run_record.status |" in tables[4]
    assert result["manifest_sha256"] in tables[4]


@pytest.mark.parametrize(("fault", "reason"), [("order", "image_ids"), ("labels", "labels"), ("dtype", "labels"),
                                               ("width", "fused_probs"), ("array", "fused_probs")])
def test_invalid_predictions_leave_last_report_intact(tmp_path, fault, reason):
    spec = _spec(tmp_path, seeds=(17,))
    out = tmp_path / "out"
    report.generate_report(spec, out)
    before = {f: (out / f).read_bytes() for f in FILES}
    path = tmp_path / "runs/method-0-17/val_predictions_selected.npz"
    with np.load(path) as loaded:
        arrays = dict(loaded)
    if fault == "order":
        arrays["image_ids"] = arrays["image_ids"][::-1]
    elif fault == "labels":
        arrays["labels"][0] += 1
    elif fault == "dtype":
        arrays["labels"] = arrays["labels"].astype(float)
    elif fault == "width":
        arrays["fused_probs"] = arrays["fused_probs"][:, :-1]
    else:
        del arrays["fused_probs"]
    np.savez(path, **arrays)
    with pytest.raises(ValueError, match=reason):
        report.generate_report(spec, out)
    assert {f: (out / f).read_bytes() for f in FILES} == before


def test_lists_all_incomplete_runs_before_reading_predictions(tmp_path):
    path = _spec(tmp_path, seeds=(9,))
    for i, status in enumerate(("nan", "running")):
        directory = tmp_path / f"runs/method-{i}-9"
        _put(directory / "run_record.json", {"status": status})
        (directory / "val_predictions_selected.npz").unlink()
    with pytest.raises(ValueError) as error:
        report.generate_report(path, tmp_path / "out")
    assert all(s in str(error.value) for s in ("method-0-9", "method-1-9", "nan", "running"))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("missing", ["manifest.json", "runs/method-0-9/config.json", "runs/method-0-9/run_record.json",
                                     "runs/method-0-9/val_predictions_selected.npz"])
def test_missing_inputs_identify_the_file(tmp_path, missing):
    path = _spec(tmp_path, seeds=(9,))
    (tmp_path / missing).unlink()
    with pytest.raises(FileNotFoundError) as error:
        report.generate_report(path, tmp_path / "out")
    assert str(tmp_path / missing) in str(error.value)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(("key", "value"), [
    ("schema", "unknown"), ("split", "train"), ("dataset", ""), ("n_boot", True), ("rng_seed", -1),
    ("alpha", 0.5), ("alpha", "0.05"), ("tost_margin", 0), ("tost_margin", float("nan")),
    ("clusters", "photo"), ("unexpected", 3), ("prediction_filename", "val_predictions_last.npz"),
    ("primary_family", [["B", "unknown"]]), ("primary_family", [["B", "B"]]), ("primary_family", ["BC"]),
    ("secondary", [["C", "B"]]), ("unlock_path", "lock"), ("runs", {"x": {"-1": "."}}),
    ("runs", {"x": {"1": ".", "01": "."}}),
])
def test_invalid_spec_fields(tmp_path, key, value):
    path = _spec(tmp_path, seeds=(9,))
    _put(path, {**_get(path), key: value})
    with pytest.raises(ValueError):
        report.generate_report(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("field", ["n_boot", "rng_seed", "alpha", "tost_margin", "clusters", "primary_family"])
def test_spec_has_no_implicit_required_fields(tmp_path, field):
    path = _spec(tmp_path, seeds=(9,))
    spec = _get(path)
    del spec[field]
    _put(path, spec)
    with pytest.raises(ValueError, match=field):
        report.generate_report(path, tmp_path / "out")


def test_repeated_json_key_is_rejected(tmp_path):
    path = _spec(tmp_path, seeds=(9,))
    path.write_text(path.read_text().replace('"n_boot":', '"n_boot": 47, "n_boot":'))
    with pytest.raises(ValueError, match="duplicate.*n_boot"):
        report.generate_report(path, tmp_path / "out")


def test_compared_methods_require_same_seed_ids(tmp_path):
    path = _spec(tmp_path, seeds=(17, 29, 43))
    spec = _get(path)
    del spec["runs"]["C"]["29"]
    _put(path, spec)
    with pytest.raises(ValueError, match="same nonempty set of seed IDs"):
        report.generate_report(path, tmp_path / "out")


@pytest.mark.parametrize(("fault", "reason"), [
    ("missing group", "dup_group"), ("cross-class group", "single true class"),
    ("wrong seed", "seed"), ("wrong digest", "config_sha256"),
])
def test_run_and_cluster_evidence_must_match(tmp_path, fault, reason):
    path = _spec(tmp_path, seeds=(9,))
    manifest_path = tmp_path / "manifest.json"
    manifest = _get(manifest_path)
    directory = tmp_path / "runs/method-1-9"
    if fault == "missing group":
        del manifest["records"][0]["dup_group"]
        _put(manifest_path, manifest)
    elif fault == "cross-class group":
        manifest["records"][1]["dup_group"] = manifest["records"][0]["dup_group"]
        _put(manifest_path, manifest)
    elif fault == "wrong seed":
        config = _get(directory / "config.json")
        _put(directory / "config.json", {**config, "seed": 73})
    else:
        _put(directory / "run_record.json", {"status": "completed", "config_sha256": "0" * 64})
    with pytest.raises(ValueError, match=reason):
        report.generate_report(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("split", ["val", "test"])
def test_secondary_only_reports_use_descriptive_results(tmp_path, monkeypatch, split):
    path = _spec(tmp_path, seeds=(17, 29, 43), split=split)
    if split == "test":
        _lock_spec(path)
    _put(path, {**_get(path), "primary_family": []})
    for fn in ("holm", "holm_lower_bounds", "classify", "tost"):
        monkeypatch.setattr(stats, fn, lambda *a, **kw: pytest.fail("tested a descriptive comparison"))
    out = tmp_path / "out"
    report.generate_report(path, out)
    result = _check_outputs(path, out, _reference(path))
    assert result["primary_family"] == [] and len(result["secondary"]) == 1


def test_secondary_is_optional_and_classification_never_subsets_extra_seeds(tmp_path):
    path = _spec(tmp_path, seeds=(*SEEDS, 123))
    spec = _get(path)
    del spec["secondary"]
    _put(path, spec)
    out = tmp_path / "out"
    report.generate_report(path, out)
    result = _check_outputs(path, out, _reference(path))
    assert result["secondary"] == []
    assert "## 次要比较表" not in (out / "tables.md").read_text()


@pytest.mark.parametrize("fault", ["unlock field", "frozen field", "missing file", "digest"])
def test_denied_lock_precedes_test_data(tmp_path, fault):
    path = _spec(tmp_path, seeds=(9,), split="test")
    spec = _get(path)
    (tmp_path / spec["manifest_path"]).unlink()
    (tmp_path / spec["frozen_config_path"]).write_bytes(b"locked fixture")
    if fault == "unlock field":
        del spec["unlock_path"]
    elif fault == "frozen field":
        del spec["frozen_config_path"]
    elif fault == "digest":
        (tmp_path / spec["unlock_path"]).write_text("0" * 64)
    _put(path, spec)
    with pytest.raises((PermissionError, ValueError), match="unlock_path|frozen_config_path|TEST_UNLOCK|unlock SHA256"):
        report.generate_report(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def _lock_spec(path):
    spec = _get(path)
    checkpoint = path.parent / "selected.pt"
    checkpoint.write_bytes(b"synthetic selected checkpoint")
    jobs = [f"{d}/config.json" for seeds in spec["runs"].values() for d in seeds.values()]
    record = {"label": "v2", "manifests": {spec["dataset"]: spec["manifest_path"]}, "job_configs": jobs,
              "selection_rules": {}, "primary_family": [{"name": str(i), "a": a, "b": b}
                                                        for i, (a, b) in enumerate(spec["primary_family"])],
              "statistics": {"n_boot": spec["n_boot"], "rng_seed": spec["rng_seed"], "alpha": spec["alpha"],
                             "tost_margin_pp": spec["tost_margin"], "mean_threshold_pp": 0.5, "required_positive": 4},
              "test_checkpoints": [{"config": job, "checkpoint": checkpoint.name} for job in jobs]}
    frozen = path.parent / spec["frozen_config_path"]
    freeze.build_frozen(_put(path.parent / "freeze spec.json", record), frozen)
    unlock = path.parent / spec["unlock_path"]
    freeze.write_unlock(frozen, unlock)
    checkpoint.unlink()
    return frozen, unlock


def test_test_split_accepts_verified_v2_and_lists_lock_sources(tmp_path):
    path = _spec(tmp_path, split="test")
    frozen, unlock = _lock_spec(path)
    unlock.write_text("  " + _sha(frozen).upper() + "\n", encoding="ascii")
    out = tmp_path / "out"
    report.generate_report(path, out)
    result = _check_outputs(path, out, _reference(path))
    sources = {s["path"]: s for s in result["provenance"]}
    for src in result["provenance"]:
        assert src["sha256"] == _sha(Path(src["path"]))
    assert sources[str(frozen)]["role"] == "frozen_config" and sources[str(unlock)]["role"] == "unlock"
    assert sources[str(Path(stats.__file__).resolve())]["role"] == "frozen_code"
    assert all(s["path"].endswith("test_predictions_selected.npz")
               for s in result["provenance"] if s["role"] == "predictions")


@pytest.mark.parametrize(("fault", "reason"), [
    ("code", "code SHA256"), ("manifest", "manifest SHA256"), ("ids", "test_ids_sha256"),
    ("family", "ordered frozen family"), ("statistics", "n_boot"), ("job", "frozen selected checkpoints"),
])
def test_matching_unlock_still_binds_frozen_evidence(tmp_path, fault, reason):
    path = _spec(tmp_path, seeds=(9,), split="test")
    spec = _get(path)
    frozen, unlock = _lock_spec(path)
    obj = _get(frozen)
    if fault == "code":
        obj["code"]["files"]["report.py"] = "0" * 64
        obj["code"]["sha256"] = train._json_sha256(obj["code"]["files"])
    elif fault == "manifest":
        with (tmp_path / spec["manifest_path"]).open("ab") as stream:
            stream.write(b"\n")
    elif fault == "ids":
        obj["datasets"]["synthetic"]["test_ids_sha256"] = "0" * 64
    elif fault == "family":
        spec["primary_family"].reverse()
    elif fault == "statistics":
        spec["n_boot"] += 1
    else:
        obj["test_checkpoints"].pop()
    frozen.write_bytes(freeze.canonical_bytes(obj))
    unlock.write_text(_sha(frozen) + "\n")
    _put(path, spec)
    with pytest.raises((ValueError, PermissionError), match=reason):
        report.generate_report(path, tmp_path / "out")
    assert not (tmp_path / "out").exists()
