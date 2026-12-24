"""Synthetic Cars protocol checks. No model training, calibration or prediction required."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess

import numpy as np
import pytest
import torch

from experiments.ravd import nine_plan, single_flip, single_targets, single_training, teacher, train
from experiments.ravd.cars_calibrated import analysis, checks, controls, development as dev
from experiments.ravd.cars_calibrated import evaluation, inventory, plan, pool
from experiments.ravd.data import dataset as ds
from experiments.ravd.gcal_plan import read
from experiments.ravd.swint_class_mean import evaluation as sw, plan as old
from tests.ravd._support import make_job
from tests.ravd.test_single_diag_training import _tables
from tests.ravd.test_swint_class_mean import write
from tools import gpu_pool


def test_local_registration():
    assert plan.load() == plan.extract()
    assert plan.PLAN["statistics"]["root"] == 20270701
    assert "sha256" not in json.dumps(plan.PLAN)
    assert not any(plan.load()["prior"].values())
    assert old.load()[0] == old.extract()
    assert old.DATASETS == ["cub", "aircraft"]
    assert old.load()[1]["statistics"]["root"] == 20270612


@pytest.fixture
def study(tmp_path, monkeypatch):
    work = tmp_path / "work"
    for module in (controls, dev, evaluation, pool):
        monkeypatch.setattr(module, "WORK", work)
    monkeypatch.setattr(dev, "FREEZE", tmp_path / "published/frozen.json")
    refs = plan.load()
    base = refs["templates"]["cars"]
    job = make_job(tmp_path, n_train=96, n_val=3, n_test=0)
    for k in (*train._INPUT_FILES, "image_root", "output_dir"):
        base[k] = job[k]
    path = Path(base["manifest_path"])
    manifest = dict(read(path), dataset="cars", scope="development", test_sealed=True)
    root = Path(base["image_root"])
    (root / "cars_train").mkdir()
    for r in manifest["records"]:
        dest = "cars_train/" + r["path"]
        (root / r["path"]).rename(root / dest)
        r["path"] = dest
    write(path, manifest)
    for key in ("teacher_global_cache", "teacher_view_cache"):
        arrays, meta = teacher.load_cache(base[key])
        teacher.save_cache(base[key], arrays, dict(meta, dataset="cars", split_manifest_sha256=ds.file_sha256(path)))
    folds, tau, w, b, _, _, q = _tables(tmp_path, base)
    heads = tmp_path / "oof_heads.npz"
    np.savez(heads, W=w, b=b, tau=tau, **{f"train_indices_{i}": np.flatnonzero(folds != i) for i in range(5)})
    report = tmp_path / "teacher_report.json"
    info = dict(read(report), tau=tau.tolist(), N_train=96, N_val=3, C=3, D=4, encoder_sha256=meta["encoder_sha256"])
    info["artifact_sha256"][heads.name] = ds.file_sha256(heads)
    for key in ("formal_head_path", "teacher_global_cache", "teacher_view_cache"):
        artifact = Path(base[key])
        info["artifact_sha256"][artifact.name] = ds.file_sha256(artifact)
        if key != "formal_head_path":
            sidecar = artifact.with_suffix(".json")
            info["artifact_sha256"][sidecar.name] = ds.file_sha256(sidecar)
    write(report, info)
    crop, mean = tmp_path / "crop.npz", tmp_path / "mean.npz"
    with np.load(crop) as z:
        arrays = dict(z)
    meta = dict(json.loads(str(arrays["metadata"])), teacher_report_sha256=ds.file_sha256(report))
    np.savez(crop, **dict(arrays, metadata=json.dumps(meta)))
    values, counts = single_targets.compute_crop_class_mean(q, arrays["labels"], folds)
    meta.update(kind="crop_class_mean", n_train=len(q), min_donor_count=int(counts.min()),
                label_source=single_targets.CLASS_MEAN_LABEL_SOURCE)
    np.savez(mean, **dict(arrays, region_targets=values, donor_counts=counts, metadata=json.dumps(meta)))
    base.update(control_targets_path=str(mean), region_targets_path=str(crop),
                gradient_scale_path=str(tmp_path / "native.json"))
    cub = refs["templates"]["cub"]
    for key in (*train._INPUT_FILES, "image_root", "output_dir", "gradient_scale_path", "region_targets_path"):
        if cub[key]:
            cub[key] = str(tmp_path / "cub" / Path(cub[key]).name)
    cub["pretrained_state_path"] = str(tmp_path / "swin.pt")
    refs["runs"][cub["run_name"]].update(config_sha256=train.config_sha256(cub),
                                        directory=str(Path(cub["output_dir"]) / cub["run_name"]))
    for d, spec in refs["official"].items():
        spec.update(manifest=str(tmp_path / (d + "_full.json")), images=str(tmp_path / d))
    (tmp_path / "swin.pt").write_bytes(b"synthetic Swin-T")
    refs["inputs"]["cub"]["pretrained_state_path"] = ds.file_sha256(tmp_path / "swin.pt")
    ids = arrays["image_ids"][ds.epoch_order(96, 17, 1)].reshape(8, 12).tolist()
    for cfg, scale, ratio in ((base, Path(base["gradient_scale_path"]), 4 * base["coef_a"]),
                              (controls.swin_base(refs), controls.scale_path(), 1.5)):
        write(scale, dict(seed=17, method="region_uniform", scale_inputs=single_training._scale_inputs(cfg),
                          target_sha256=ds.file_sha256(crop), kd_weight=.25, ratio=ratio, image_ids=ids,
                          initial_state_sha256="synthetic", global_norms=[ratio] * 8, auxiliary_norms=[1.] * 8))
    refs["inputs"]["cars"] = train._provenance(base, torch.device("cpu"))["input_sha256"]
    for arm in plan.METHODS:
        for seed in plan.SEEDS:
            suffix = "G_modern" if arm == "Gc" else plan.METHODS[arm]
            c = dict(base, run_name=f"w8_cars_dinov2_mnv3l_{suffix}_s{seed}", seed=seed, method=plan.METHODS[arm])
            if arm != "Mc":
                del c["control_targets_path"]
            if arm == "Gc":
                del c["gradient_scale_path"], c["region_targets_path"]
                c.update(coef_a=0, method_params={"kd_weight": .25})
            refs["runs"][c["run_name"]].update(config_sha256=train.config_sha256(c),
                                               directory=str(Path(c["output_dir"]) / c["run_name"]))
    for module in (controls, dev, evaluation):
        monkeypatch.setattr(module, "load", lambda: refs)
    return refs


def test_matrix_and_inheritance(study):
    specs = dev.queue(study, "paired", create=True)
    jobs = gpu_pool.load_pool_jobs([dev.WORK / "paired.json"], [], [])
    assert len(jobs) == len(specs) == len({j["run_name"] for j in jobs}) == 30
    assert len(dev.queue(study, "anchors", create=True)) == 2
    assert dev.calibration(study)["coef_a"] == .375
    for student in plan.STUDENTS:
        for seed in plan.SEEDS:
            g, r, m = [c for s, _, c in specs if s == student and c["seed"] == seed]
            def diff(a, b):
                return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
            assert diff(g, r) == {"run_name", "method", "method_params", "coef_a",
                                  "gradient_scale_path", "region_targets_path"}
            assert diff(r, m) == {"run_name", "method", "control_targets_path", "cars_calibrated_arm"}
            assert r["method_params"] == dict(g["method_params"], scale_multiplier=.25)
            assert g["method_params"] == dict(kd_weight=.25, global_target="formal_cal")
            assert r["coef_a"] == m["coef_a"] == (.375 if student == "swint" else .621861392856735)
            for arm, c in zip(plan.METHODS, (g, r, m), strict=True):
                if student == "mnv3l":
                    original = plan.native(study, "cars", arm, seed)
                    assert diff(c, original) == {"run_name", "output_dir", "method_params"} | (
                        {"cars_calibrated_arm"} if arm == "Mc" else set())
                    assert c["selection_source"] == "recal" and c["val_bn_recal"] and c["input_resolution"] == 352
                else:
                    assert c["selection_source"] == "raw" and not c["val_bn_recal"] and c["input_resolution"] == 224
                    assert c["pretrained_state_path"] == study["templates"]["cub"]["pretrained_state_path"]
                assert c["development_only"] and c["epochs"] == 60
                if arm != "Gc":
                    single_training.check_calibrations(c)
    assert dev.queue(study, "paired") == specs


@pytest.mark.parametrize("student", plan.STUDENTS)
def test_actual_targets_and_rejections(study, student):
    configs = [controls.config(study, student, a, 101) for a in plan.METHODS]
    g, r, m = configs
    raw = ds.RAVDDataset(g, "train")
    with np.load(Path(g["formal_head_path"]).with_name("oof_view_logits.npz")) as z:
        expected = torch.from_numpy((raw.t_glob.numpy() / z["tau_per_image"][:, None]).astype("f4"))
    assert not torch.equal(expected, raw.t_glob)
    wrapped = []
    for c in configs:
        train.validate_config(c)
        data = raw if c is g else single_training.SingleImageTrainingData(c)
        wrapped.append(single_flip.training_data(c, data))
        assert torch.equal(wrapped[-1].data.t_glob, expected)
        for change in (dict(seed=102), dict(seed=307), dict(run_name="other"), dict(dataset="cub"),
                       dict(output_dir="other"), dict(coef_a=.3), dict(audit_arm="Mc"),
                       dict(method_params=dict(c["method_params"], global_target="formal_raw"))):
            with pytest.raises(ValueError):
                train.validate_config(dict(c, **change))
    assert not torch.equal(wrapped[1].data.targets, wrapped[2].data.targets)
    means, _ = single_targets.compute_crop_class_mean(wrapped[1].data.targets.numpy(),
                [r["label"] for _, r in raw.rows], [r["fold"] for _, r in raw.rows])
    assert torch.equal(wrapped[2].data.targets, torch.from_numpy(means))
    i = next(i for i, name in enumerate(raw.image_ids) if single_flip.flipped(101, 1, name))
    for data in wrapped:
        assert torch.equal(data[i]["views"], raw[i]["views"].flip(-1))
        assert torch.equal(data[i]["t_glob"], expected[i])
    for edit in (dict(cars_calibrated_arm="Rc"), dict(control_targets_path="other"),
                 dict(swint_class_mean_arm="Mc"), dict(method=r["method"])):
        with pytest.raises(ValueError):
            train.validate_config(dict(m, **edit))
    del m["cars_calibrated_arm"]
    with pytest.raises(ValueError):
        train.validate_config(m)


def test_scale_oof_and_inventory(study):
    base = study["templates"]["cars"]
    inventory.oof(base)
    report = Path(base["formal_head_path"]).with_name("teacher_report.json")
    value = read(report)
    value["tau"][0] += .01
    write(report, value)
    with pytest.raises(ValueError, match="temperatures"):
        inventory.oof(base)
    path = controls.scale_path()
    scale = read(path)
    for edit in (dict(seed=101), dict(global_norms=[1.] * 8), dict(ratio=float("inf")), dict(ratio=-1),
                 dict(target_sha256="other"), dict(image_ids=scale["image_ids"][:-1])):
        write(path, dict(scale, **edit))
        with pytest.raises(ValueError):
            controls.config(study, "swint", "Mc", 101)
    write(path, dict(scale, image_ids=scale["image_ids"][::-1]))
    with pytest.raises(ValueError, match="batch order"):
        dev.calibration(study)
    Path(base["gradient_scale_path"]).unlink()
    Path(base["control_targets_path"]).write_bytes(b"drift")
    with pytest.raises(ValueError) as error:
        inventory.inspect_server(study, replay=True)
    for text in ("native.json", "mean.npz", "temperatures", "selected.pt", "config.json", "run_record.json",
                 "history.json", "cars_full.json", "w8_cub_dinov2_swint_region_uniform_s101"):
        assert text in str(error.value)


def test_inference_gates(study, monkeypatch):
    def forbidden(*args):
        pytest.fail("GPU or prediction accessed before authorization")
    monkeypatch.setattr(evaluation, "l40", forbidden)
    monkeypatch.setattr(evaluation, "predict", forbidden)
    with pytest.raises(ValueError, match="published freeze"):
        evaluation.collect(0)
    monkeypatch.setattr(dev, "verify", lambda: ("commit", {}))
    write(dev.WORK / "verified.json", {"commit": "other"})
    with pytest.raises(ValueError, match="verification receipt"):
        evaluation.collect(0)
    write(dev.WORK / "verified.json", {"commit": "commit"})
    monkeypatch.setattr(dev, "verify", lambda: ("commit", dict(runs=[])))
    with pytest.raises(ValueError, match="coverage"):
        evaluation.collect(0)
    for action in ("replay", "anchors", "calibrate", "paired", "freeze"):
        with pytest.raises(ValueError, match="prepare required"):
            dev.develop(action, (0,), 0)


def test_statistics_match_swint_and_one_family(monkeypatch):
    labels = [0, 0, 1, 1, 1, 2, 2, 2, 2]
    refs = plan.load()
    refs["official"]["cars"].update(n_images=len(labels), classes=3, labels_sha256=train._json_sha256(labels))
    monkeypatch.setattr(analysis, "load", lambda: refs)
    item = dict(labels=labels, selections=[])
    expected = []
    for j, student in enumerate(plan.STUDENTS):
        bits = {a: {} for a in (*old.BASE, *old.NEW)}
        for i, seed in enumerate(plan.SEEDS):
            for arm in bits:
                b = "1" * len(labels)
                if arm == "Gc":
                    b = "0" * (i + 1 + j) + b[i + 1 + j:]
                if arm == "Mc" and j == 1:
                    b = "0" * 5 + "1111"
                bits[arm][seed] = b
                if arm in plan.METHODS:
                    item["selections"].append(dict(student=student, arm=arm, seed=seed, epoch=1,
                                                   bits=b, mr=float(sw.macro(labels, b))))
        rows = sw.paired(labels, bits, 20270701)[-3:]
        for r in rows:
            for k in ("t", "df", "t_p"):
                del r[k]
            expected.append(dict(r, student=student))
    nine_plan._adjust(expected)
    for r in expected:
        if r["q"] > .05 or r["mean_pp"] == 0:
            r["decision"] = "未能分辨"
    result = analysis.analyze(item)
    assert result["family"] == expected and len(expected) == 6
    assert result["mean_mr_pct"]["swint"]["Rc"] == 100
    assert result["passed"] == 1 and result["simultaneous"]["cars_swint"]
    assert not result["simultaneous"]["cars_mnv3l"] and expected[2]["p_boundary_ties"] == 20000
    for change in (dict(labels=labels[::-1]), dict(selections=item["selections"][:-1]),
                   dict(selections=[item["selections"][1], *item["selections"][1:]])):
        with pytest.raises(ValueError):
            analysis.analyze(dict(item, **change))
    for change in (dict(bits="0" * len(labels)), dict(epoch=61), dict(image_ids=["private"])):
        bad = deepcopy(item)
        bad["selections"][0].update(change)
        with pytest.raises(ValueError):
            analysis.analyze(bad)


def test_nonfinite_retry_does_not_pause_others(study):
    dev.queue(study, "paired", create=True)
    jobs = gpu_pool.load_pool_jobs([dev.WORK / "paired.json"], [], [])
    runner = pool.CarsPool(jobs, dev.WORK / "paired", gpu_pool.PoolPolicy())
    failed = [j for j in jobs if j["method"] == "A"][:2]
    for j in failed:
        j.update(status="nan", attempts=[dict(status="nan")])
        write(Path(j["output_dir"]) / j["run_name"] / "run_record.json", {"status": "nan"})
    assert len(runner._waiting_jobs()) == 30
    for j in failed:
        assert Path(j["attempts"][0]["renamed_dir"]).is_dir()
        j.update(status="nan")
        j["attempts"].append(dict(status="nan"))
    assert len(runner._waiting_jobs()) == 28 and all(j["status"] == "failed" for j in failed)
    assert not any(j["status"] == "paused_nan" for j in jobs)


def test_rerun_requeues_crashes_but_not_nonfinite(study, tmp_path, monkeypatch):
    dev.queue(study, "paired", create=True)
    jobs = gpu_pool.load_pool_jobs([dev.WORK / "paired.json"], [], [])
    for j in jobs:
        j["status"] = "completed"
    oom, crash, nan = jobs[:3]
    for j, status, kind in ((oom, "crashed", "cuda_oom"), (crash, "crashed", "crash"), (nan, "nan", None)):
        j.update(status="failed", attempts=[dict(status=status, failure_kind=kind) for _ in range(2)])
    pool.CarsPool(jobs, dev.WORK / "paired", gpu_pool.PoolPolicy()).save()
    (tmp_path / "gpu0.lock").touch()
    monkeypatch.setattr(pool, "LOCKS", tmp_path)
    monkeypatch.setattr(pool.subprocess, "check_output", lambda *a, **kw: "NVIDIA L40\n")
    requeued = []

    def finish(self):
        for j in self._waiting_jobs():
            requeued.append(j["run_name"])
            j["status"] = "completed"
        return self.state
    monkeypatch.setattr(pool.CarsPool, "run", finish)
    with pytest.raises(ValueError, match="incomplete") as error:
        pool.run("paired", (0,))
    assert requeued == [oom["run_name"], crash["run_name"]]
    assert str(error.value).endswith(f"incomplete: {[nan['run_name']]}")


@pytest.mark.parametrize("action,first", [("check", "replay"), ("train", "calibrate"), ("infer", "infer")])
def test_shell_stops_on_first_failure(tmp_path, action, first, monkeypatch):
    fake = tmp_path / "python"
    log = tmp_path / "commands"
    fake.write_text(f'#!/bin/sh\necho "$3" >> "{log}"\nexit 7\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PYTHON", str(fake))
    assert subprocess.run(["bash", "tools/run_cars_calibrated.sh", action]).returncode == 7
    assert log.read_text().splitlines() == [first]


def fake_records(refs, pre, kind):
    jobs = []
    for student, arm, c in dev.queue(refs, kind, create=True):
        name = c["run_name"]
        folder = dev.WORK / "runs" / name
        n = 7164 if c["dataset"] == "cars" else 4994
        history = []
        for i in range(1, 61):
            metrics = dict(macro_recall=.75 if i in (3, 7) else .5, accuracy=.5, nll=.8)
            h = dict(epoch=i, val_metrics=metrics, steps=n//12, samples=n//12*12, loss_components=dict(total=.3),
                     order_sha256=ds.order_sha256(ds.epoch_order(n, c["seed"], i)), lr_head=.001/i, lr_encoder=.0001/i)
            if c["val_bn_recal"]:
                h.update(val_metrics_raw=dict(metrics, macro_recall=1. if i == 5 else .2))
            history.append(h)
        info = checks.history_summary(history, c)
        assert info["epoch"] == 3
        initial = f"{student}-{c['seed']}"
        if arm == "anchor" or student == "mnv3l":
            key = plan.native(refs, c["dataset"], "Rc", c["seed"])["run_name"]
            pre["archives"][key] = dict(info, initial=initial)
        write(folder / "config.json", c)
        write(folder / "history.json", history)
        write(folder / "run_record.json", dict(status="completed", selected_epoch=3, gpu_name="NVIDIA L40",
              code_sha256=pre["code"], input_sha256=inventory.inputs(refs, c), config_sha256=train.config_sha256(c),
              initial_state_sha256=initial))
        torch.save(dict(epoch=3, model_state_dict={"w": torch.ones(1)}), folder / "selected.pt")
        if c["val_bn_recal"]:
            for suffix in ("", "_recal"):
                np.savez(folder / f"val_predictions_selected{suffix}.npz", fused_probs=np.eye(3))
        jobs.append(dict(run_name=name, status="completed", config_sha256=train.config_sha256(c),
                         attempts=[dict(status="completed", gpu_uuid="GPU-synthetic")]))
    write(dev.WORK / kind / "pool_state.json", dict(jobs=jobs, stop_signal=None))


def test_freeze_verify_and_anonymous_export(study, monkeypatch):
    pre = dict(commit="parent", code="synthetic", archives={})
    monkeypatch.setattr(dev, "precheck", lambda *a, **kw: pre)
    monkeypatch.setattr(dev, "published", lambda: "parent")
    for kind, file in (("anchors", "anchor_audit.json"), ("paired", "paired_audit.json")):
        fake_records(study, pre, kind)
        write(dev.WORK / file, dev.audit(study, pre, kind))
    write(dev.WORK / "precheck.json", pre)
    replay = {}
    for d in ("cub", "cars"):
        name = plan.native(study, d, "Rc", 101)["run_name"]
        ref, spec = study["runs"][name], study["official"][d]
        spec.update(correct=2, mr_pct=50.)
        record = dev.WORK / "preflight" / name / "run_record.json"
        write(record, dict(commit="parent", run_name=name, epoch=ref["selected_epoch"], gpu="GPU-fake", mr=.5,
                           config_sha256=ref["config_sha256"], checkpoint_sha256=ref["checkpoint_sha256"],
                           manifest_sha256=spec["manifest_sha256"]))
        replay[name] = dict(mr_pct=50., correct=2, receipt=ds.file_sha256(record))
    write(dev.WORK / "replay.json", dict(commit="parent", results=replay))
    evaluation.require_replay("parent", study)
    spec["correct"] += 1
    with pytest.raises(ValueError, match="replay receipt"):
        evaluation.require_replay("parent", study)
    spec["correct"] -= 1
    write(dev.WORK / "scale.json", dev.calibration(study))
    dev.develop("freeze", (0,), 0)
    frozen = read(dev.WORK / "frozen.json")
    assert len(frozen["runs"]) == 30 and len(frozen["anchors"]) == 2
    assert not any(key in json.dumps(frozen) for key in ("mr_pct", "official", "bits", "correct"))
    write(dev.FREEZE, frozen)
    (dev.WORK / "frozen.json").write_bytes(dev.FREEZE.read_bytes())
    monkeypatch.setattr(dev, "published", lambda: "published")
    diff = "A\texperiments/ravd/cars_calibrated/frozen.json"
    monkeypatch.setattr(dev, "git", lambda cmd, *a: {"diff": diff, "rev-parse": "parent",
                                                     "rev-list": "published parent"}[cmd])
    assert dev.verify() == ("published", frozen)
    write(dev.WORK / "verified.json", {"commit": "published"})
    spec = study["official"]["cars"]
    labels = [0, 1, 2]
    ids = ["private-0", "private-1", "private-2"]
    write(Path(spec["manifest"]), dict(dataset="cars", class_names=["a", "b", "c"],
          records=[dict(split="test", label=i, image_id=x) for i, x in enumerate(ids)]))
    spec.update(classes=3, n_images=3, labels_sha256=train._json_sha256(labels),
                manifest_sha256=ds.file_sha256(spec["manifest"]))
    write(record, dict(read(record), manifest_sha256=spec["manifest_sha256"]))
    replay[name]["receipt"] = ds.file_sha256(record)
    write(dev.WORK / "replay.json", dict(commit="parent", results=replay))
    for row in frozen["runs"]:
        dest = dev.WORK / "inference" / row["run_name"]
        dest.mkdir(parents=True)
        file = dest / "test_predictions_selected.npz"
        np.savez(file, labels=labels, image_ids=ids, fused_probs=np.eye(3))
        write(dest / "run_record.json", dict(commit="published", run_name=row["run_name"], epoch=3,
              config_sha256=row["config_sha256"], checkpoint_sha256=row["checkpoint_sha256"],
              manifest_sha256=spec["manifest_sha256"], prediction_sha256=ds.file_sha256(file), gpu="GPU-fake", mr=1.))
    outcomes = evaluation.collect()
    assert outcomes["labels"] == labels and len(outcomes["selections"]) == 30
    assert all(set(r) == {"student", "arm", "seed", "epoch", "bits", "mr"} and r["bits"] == "111"
               for r in outcomes["selections"])
    assert "private" not in json.dumps(outcomes)
    file.write_bytes(file.read_bytes() + b"drift")
    with pytest.raises(ValueError, match="receipt drift"):
        evaluation.collect()
    diff = "M\texperiments/ravd/cars_calibrated/frozen.json"
    with pytest.raises(ValueError, match="selection-only"):
        dev.verify()
    path = dev.WORK / "runs" / frozen["anchors"][0]["run_name"] / "history.json"
    history = read(path)
    history[-1]["val_metrics_raw"]["accuracy"] = .4
    write(path, history)
    with pytest.raises(ValueError, match="validation"):
        dev.audit(study, pre, "anchors")
    path = dev.WORK / "runs" / frozen["runs"][-1]["run_name"] / "run_record.json"
    write(path, dict(read(path), initial_state_sha256="unpaired"))
    with pytest.raises(ValueError, match="unpaired"):
        dev.audit(study, pre, "paired")
