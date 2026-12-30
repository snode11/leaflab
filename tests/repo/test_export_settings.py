"""Read-only evidence checks and synthetic raw archives for the two exporters."""
import json

import numpy as np
import pytest

from tools import export_teacher_summaries as teachers
from tools import export_training_settings as settings


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def read(path):
    return json.loads(path.read_bytes())


@pytest.fixture
def archive(tmp_path):
    root = tmp_path / "raw"
    scores = {"correct": 3, "accuracy": 0.75, "macro_recall": 0.7, "nll": 0.4}
    report = {
        "N_val": 4, "val_global": dict(scores, owner="/home/private"),
        "val_view_macro_recall": [0.2, 0.3], "formal_raw_temperature": 1.5,
        "tau": [1.0, 2.0], "fit_info": {"oof": [{}, {}]},
        "lambda": 0.02, "lambda_table": [
            dict(scores, nll=0.5, **{"lambda": 0.01}), dict(scores, **{"lambda": 0.02})],
    }
    for subdir in ("teacher", "teacher_tv_vit_b16"):
        for ds in ("cub", "aircraft", "cars") if subdir == "teacher" else ("cub", "aircraft"):
            write(root / teachers.CACHE / subdir / ds / "teacher_report.json", report)

    jobs = []

    def add(name, model, ds, method, weight, short=False, **extra):
        cfg = dict(run_name=name, student_backbone=model, dataset=ds, method=method,
                   method_params={}, coef_a=weight, output_dir="/Users/private", seed=123)
        if short:
            cfg.update(epochs=13, trainable_stages=3 if model == settings.MOBILE else 4)
        else:
            cfg.update(recipe="modern_ft")
        cfg.update(extra)
        jobs.append({"train_config": cfg})

    add("short_eff", settings.EFFICIENT, "cub", "A", 0, short=True)
    for ds in ("cub", "aircraft"):
        for tag in ("dinov2", "vitb16"):
            for suffix in ("", "_cal"):
                add(f"diag_D1_{ds}_{tag}_mnv3l_region_uniform{suffix}_s123",
                    settings.MOBILE, ds, "region_uniform", 0.31 if suffix else 0.32, short=True)
        add(f"sdd_{ds}", settings.MOBILE, ds, "region_sdd", 0.34)
        add(f"w2_tauswap_{ds}", settings.MOBILE, ds, "region_uniform", 0.35)
    add("tail_a_cub_oof_example", settings.MOBILE, "cub", "region_uniform", 0.36)
    add("w3_G_modern_ls_s123", settings.MOBILE, "cub", "A", 0, method_params={"label_smoothing": 0.08})
    for model, datasets in settings.PAIRS.items():
        for ds in datasets:
            add(f"{model}_{ds}_regional", model, ds, "region_uniform", 0.5,
                gradient_scale_path="/home/private/example.json", method_params={"scale_multiplier": 0.25})
            add(f"{model}_{ds}_crop", model, ds, "crop_replay", 0.65)
    write(root / settings.PREREG, {"jobs": jobs})
    write(root / "cars_calibrated/cal/example.json", {
        "seed": 41, "ratio": 2, "image_ids": [[1], [2], [3]], "global_norms": [2, 2, 2],
        "auxiliary_norms": [1, 1, 1], "scale_inputs": {"student_backbone": settings.MOBILE, "dataset": "cub"},
    })
    return root


@pytest.mark.parametrize("module", [teachers, settings])
def test_export_and_read_only_comparison(archive, tmp_path, module, capsys):
    out = tmp_path / "export"
    assert module.main(["--out", str(out)], root=archive, inputs=tmp_path / "absent") == 0
    if module is settings:
        path = out / "training_settings.json"
        data = read(path)
        assert data["short"] == {"epochs": 13, "trainable_stages": {settings.MOBILE: 3, settings.EFFICIENT: 4}}
        assert data["calibration"] == {"seed": 41, "batches": 3}
        assert data["region_uniform_cal"]["diag_D1_cub_vitb16"] == {"coef_a": 0.31, "reference_coef_a": 0.32}
        assert data["teacher"]["folds"] == 2 and data["teacher"]["selected_l2"]["dinov2"]["cars"] == 0.02
        assert data["modern_coef_a"][settings.MOBILE]["cub"] == {
            "regional": 0.5, "crop_replay": 0.65, "swap": 0.35, "oof": 0.36}
        field, key = "teacher.lambda_grid[1]", data["teacher"]["lambda_grid"]
    else:
        assert {p.name for p in out.iterdir()} == {
            f"teacher_{t}_{ds}.json" for t in ("dinov2", "vit") for ds in ("cub", "air")}
        path = out / "teacher_vit_air.json"
        data = read(path)
        assert data["val_global"] == {"correct": 3, "accuracy": 0.75, "macro_recall": 0.7, "nll": 0.4}
        assert data["formal_raw_temperature"] == 1.5
        field, key = "val_view_macro_recall[1]", data["val_view_macro_recall"]
    assert all("private" not in p.read_text() and "run_name" not in p.read_text() for p in out.iterdir())
    assert module.main(["--check"], root=archive, inputs=out) == 0
    key[1] = 0.987
    write(path, data)
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in out.iterdir()}
    assert module.main(["--check"], root=archive, inputs=out) == 1
    log = capsys.readouterr().out
    assert field in log and "0.987" in log and "目标不一致" in log
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in out.iterdir()}


def test_independent_teacher_conflicts(archive, tmp_path, capsys):
    out = tmp_path / "out"
    assert teachers.main(["--out", str(out)], root=archive) == 0
    folder = archive / teachers.CACHE / "teacher/cub"
    np.savez(folder / "oof_heads.npz", tau=[2.0, 3.0])
    write(archive / teachers.DIAGNOSTICS / "dinov2/cub.json",
          {"caches_and_scores": {"formal_raw_temperature": 1.5, "val_view_macro_recall": [0.2, 0.30000000000000004]}})
    assert teachers.main(["--check"], root=archive, inputs=out) == 1
    log = capsys.readouterr().out
    assert "formal_raw_temperature" in log and "oof_heads.npz" in log and "2.5" in log
    assert "val_view_macro_recall[1]" not in log


def test_view_recall_tolerance_only_applies_to_diagnostics(archive, tmp_path, capsys):
    out = tmp_path / "out"
    assert teachers.main(["--out", str(out)], root=archive) == 0
    eps = np.finfo(np.float64).eps
    path = archive / teachers.DIAGNOSTICS / "dinov2/cub.json"
    scores = {"formal_raw_temperature": 1.5, "val_view_macro_recall": [0.2, 0.3 + 8 * eps]}
    write(path, {"caches_and_scores": scores})
    assert teachers.main(["--check"], root=archive, inputs=out) == 0

    target = out / "teacher_dinov2_cub.json"
    write(target, dict(read(target), val_view_macro_recall=[0.2 + eps, 0.3]))
    scores["val_view_macro_recall"][1] = 0.3 + 9 * eps
    scores["formal_raw_temperature"] += eps
    write(path, {"caches_and_scores": scores})
    assert teachers.main(["--check"], root=archive, inputs=out) == 1
    log = capsys.readouterr().out
    assert "val_view_macro_recall[1] 来源不一致" in log and "teacher_report.json" in log
    assert "formal_raw_temperature 来源不一致" in log
    assert "val_view_macro_recall[0] 目标不一致" in log


def test_run_calibration_and_head_conflicts(archive, tmp_path, capsys):
    out = tmp_path / "out"
    assert settings.main(["--out", str(out)], root=archive) == 0
    cfg = read(archive / settings.PREREG)["jobs"][0]["train_config"]
    write(archive / "returns/synthetic/short_eff/config.json", dict(cfg, epochs=19))
    path = archive / "cars_calibrated/cal/example.json"
    write(path, dict(read(path), ratio=3))
    np.savez(archive / teachers.CACHE / "teacher/cars/formal_head.npz", lam=0.8)
    assert settings.main(["--check"], root=archive, inputs=out) == 1
    log = capsys.readouterr().out
    assert "short.epochs 来源不一致" in log and "13" in log and "19" in log
    assert "cub.regional" in log and "example.json.ratio" in log and "0.75" in log
    assert "teacher.selected_l2.dinov2.cars" in log and "formal_head.npz" in log


def test_missing_field_and_extra_target_are_reported_together(archive, tmp_path, capsys):
    out = tmp_path / "out"
    assert teachers.main(["--out", str(out)], root=archive) == 0
    raw = archive / teachers.CACHE / "teacher/cub/teacher_report.json"
    report = read(raw)
    del report["val_view_macro_recall"]
    write(raw, report)
    path = out / "teacher_vit_cub.json"
    write(path, dict(read(path), unknown_measurement=0.9))
    assert teachers.main(["--check"], root=archive, inputs=out) == 1
    log = capsys.readouterr().out
    assert "val_view_macro_recall 未确认" in log and "unknown_measurement 未确认" in log


def test_raw_norms_verify_the_calibration_ratio(archive):
    path = archive / "cars_calibrated/cal/example.json"
    write(path, dict(read(path), global_norms=[3, 4, 5]))
    audit, = settings.extract(archive)
    assert any("cub.regional" in error and "median(global_norms)" in error for error in audit.conflicts)


@pytest.mark.parametrize("module,source,field", [
    (teachers, teachers.CACHE / "teacher/cub/teacher_report.json", "val_global.correct"),
    (settings, teachers.CACHE / "teacher/cars/teacher_report.json", "teacher.selected_l2.dinov2.cars"),
    (settings, "cars_calibrated/cal/example.json", "calibration.batches"),
])
def test_missing_source_cannot_be_filled_from_target(archive, tmp_path, capsys, module, source, field):
    out = tmp_path / "out"
    assert module.main(["--out", str(out)], root=archive) == 0
    (archive / source).unlink()
    assert module.main(["--check"], root=archive, inputs=out) == 1
    assert f"{field} 未确认" in capsys.readouterr().out
    partial = tmp_path / "partial"
    assert module.main(["--out", str(partial)], root=archive, inputs=out) == 1
    assert any("null" in path.read_text() for path in partial.iterdir())


def test_refuse_overwriting_inputs_or_raw_files(archive, tmp_path):
    inputs = tmp_path / "inputs"
    target = write(inputs / "training_settings.json", {"keep": True})
    alias = tmp_path / "alias"
    alias.symlink_to(inputs, target_is_directory=True)
    for path in (alias, inputs, archive):
        with pytest.raises(SystemExit):
            settings.main(["--out", str(path)], root=archive, inputs=inputs)
    assert read(target) == {"keep": True}


def test_local_training_sources():
    for path in (teachers.RAVD / settings.PREREG, teachers.INPUTS / "training_settings.json",
                 teachers.RAVD / teachers.CACHE / "teacher/cub/teacher_report.json",
                 teachers.RAVD / "returns/20261210_补充实验汇总/runs",
                 teachers.RAVD / "returns/20261222_SwinT参照核查/cal",
                 teachers.RAVD / "returns/W8_Cars_开发集/decomposition.json"):
        if not path.exists():
            pytest.skip(f"requires the local evidence source {path.name}")
    audit, = settings.extract()
    audit.check(teachers.INPUTS / audit.filename)
    assert not audit.conflicts
    assert not audit.missing


def test_local_teacher_reports():
    for teacher, folder in teachers.TEACHERS.items():
        for ds in teachers.DATASETS:
            if not (teachers.RAVD / teachers.CACHE / folder / ds / "teacher_report.json").is_file():
                pytest.skip(f"requires the local {teacher}/{ds} cache report")
    for audit in teachers.extract():
        target = teachers.INPUTS / audit.filename
        if not target.is_file():
            pytest.skip(f"requires local {audit.filename}")
        assert audit.data == read(target)
        assert not audit.missing
        assert not audit.conflicts
        _, alias, dataset = target.stem.split("_")
        ds = "aircraft" if dataset == "air" else dataset
        path = teachers.RAVD / teachers.DIAGNOSTICS / alias / f"{ds}.json"
        if not path.is_file():
            pytest.skip(f"requires the local validation diagnostics for {alias}/{ds}")
        views = read(path)["caches_and_scores"]["val_view_macro_recall"]
        actual = audit.data["val_view_macro_recall"]
        # The diagnostics pipeline uses this bound for independent class-wise averages.
        np.testing.assert_allclose(actual, views, rtol=0, atol=8 * np.finfo(np.float64).eps)
