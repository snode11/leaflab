"""Shrunk targets, the rho rule and the workflow, checked on synthetic images with real student networks."""
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from torchvision import models

from experiments.ravd import single_targets, single_training, teacher, train
from experiments.ravd.data import dataset as ds
from experiments.ravd.gcal_plan import read
from experiments.ravd.shrinkage import controls, plan, run, segment
from experiments.ravd.swint_class_mean import controls as swint_controls
from experiments.ravd.target_audit import controls as audit_controls, plan as audit_plan
from tests.ravd._support import make_job
from tests.ravd.test_single_diag_training import _tables
from tests.ravd.test_swint_class_mean import write


def test_registry_and_rejections():
    rows = plan.endpoints()
    assert len(rows) == 60 and len({r["run_name"] for r in rows.values()}) == 60
    sources, _ = audit_plan.load()
    for d in audit_plan.DATASETS:
        mean = audit_controls.config(sources[d], "Mc", 211)
        c = train.validate_config(controls.config(mean, .35))
        assert {k for k in c.keys() | mean.keys() if c.get(k) != mean.get(k)} == {
            "audit_arm", "shrinkage_rho", "run_name", "output_dir"}
        for edit in (dict(shrinkage_rho=.3501), dict(shrinkage_rho=1.5), dict(shrinkage_rho=1), dict(shrinkage_rho=.4),
                     dict(seed=307), dict(coef_a=.3), dict(method="region_uniform"), dict(audit_arm="Mc"),
                     dict(student_backbone="efficientnet_b0"),
                     dict(method_params=dict(c["method_params"], global_target="formal_raw"))):
            with pytest.raises(ValueError):
                train.validate_config(dict(c, **edit))


def test_rule_on_quadratic_and_scale_invariance():
    points = (-plan.XI, plan.XI, 1 - plan.XI, 1 + plan.XI)
    for best in (-.4, .3, .734, 1.6):
        a = segment.slopes({k: 3 + 2 * (k - best) ** 2 for k in points})
        assert a == pytest.approx((4 * best, 4 * best - 4))
        assert segment.propose(*a) == pytest.approx(min(1, max(0, best)))
    assert segment.propose(-.1, .1) is None
    g = torch.Generator().manual_seed(3)
    z = torch.randn(4000, 6, generator=g, dtype=torch.double)
    y = torch.multinomial((.7 * z).softmax(-1), 1, generator=g)[:, 0]
    loss, b = segment.calibrated_loss(z, y)
    for scale in (.1, 5):
        assert segment.calibrated_loss(scale * z, y) == pytest.approx((loss, b / scale), rel=1e-9)
    assert loss <= min(torch.nn.functional.cross_entropy(s * z, y).item() for s in np.linspace(.3, 1.2, 91))


@pytest.fixture(params=["mnv3l", "swint"])
def study(request, tmp_path, monkeypatch):
    """Native calibrated R and M configurations of one pair, with tables built by the project's own code."""
    student = request.param
    torch.manual_seed(0)
    cfg = make_job(tmp_path, n_train=30, n_val=9, n_test=0)
    manifest = dict(read(cfg["manifest_path"]), dataset="cub", scope="development", test_sealed=True)
    write(Path(cfg["manifest_path"]), manifest)
    for key in ("teacher_global_cache", "teacher_view_cache"):
        arrays, meta = teacher.load_cache(cfg[key])
        teacher.save_cache(cfg[key], arrays, dict(meta, dataset="cub", split_manifest_sha256=ds.file_sha256(cfg["manifest_path"])))
    folds, *_, q = _tables(tmp_path, cfg)
    with np.load(tmp_path / "crop.npz") as z:
        arrays = dict(z)
    values, counts = single_targets.compute_crop_class_mean(q, arrays["labels"], folds)
    meta = dict(json.loads(str(arrays["metadata"])), kind="crop_class_mean", n_train=len(q),
                min_donor_count=int(counts.min()), label_source=single_targets.CLASS_MEAN_LABEL_SOURCE)
    np.savez(tmp_path / "mean.npz", **dict(arrays, region_targets=values, donor_counts=counts, metadata=json.dumps(meta)))
    backbone, size = dict(mnv3l=("mobilenet_v3_large", 96), swint=("swin_t", 224))[student]
    torch.save(getattr(models, backbone)(weights=None).state_dict(), tmp_path / "encoder.pt")
    cfg.update(student_backbone=backbone, input_resolution=size, trainable_stages=0, pretrained_state_path=str(tmp_path / "encoder.pt"),
               recipe="modern_ft", epochs=60, batch_size=12, drop_last=True, lr_head=1e-3, lr_encoder=1e-4, weight_decay=1e-4,
               lr_scheduler=dict(name="cosine", T_max=60, eta_min=1e-6), bn_mode=dict(overview="train", crops="eval"),
               val_bn_recal=student == "mnv3l", selection_source="recal" if student == "mnv3l" else "raw",
               dataset="cub", seed=101, coef_a=.5, coef_b=0, method="region_uniform", run_name="native_R",
               method_params=dict(kd_weight=.25, scale_multiplier=.25, global_target="formal_cal"),
               region_targets_path=str(tmp_path / "crop.npz"), gradient_scale_path=str(tmp_path / "scale.json"))
    write(tmp_path / "scale.json", dict(seed=17, method="region_uniform", kd_weight=.25, ratio=2.,
          scale_inputs=single_training._scale_inputs(cfg), target_sha256=ds.file_sha256(tmp_path / "crop.npz")))
    mean = dict(cfg, run_name="native_M", method="region_uniform_class_mean", control_targets_path=str(tmp_path / "mean.npz"))
    mean[controls.ARMS[student, "cub"]] = "Mc"
    # The archived arms bind to server files. Only their registration checks are replaced here.
    monkeypatch.setattr(audit_controls, "validate", lambda c: None)
    monkeypatch.setattr(audit_controls, "calibration_target", lambda c: c["region_targets_path"])
    monkeypatch.setattr(swint_controls, "validate", lambda c: None)
    root = tmp_path / "runs"
    rows = {(student, "cub", 101, arm): dict(run_name=c["run_name"], config_sha256=train.config_sha256(c),
                                             folder=str(root / "smoke_1" / c["run_name"]), epoch=1)
            for arm, c in (("R", cfg), ("M", mean))}
    for module in (controls, segment, run):
        monkeypatch.setattr(module, "endpoints", lambda: rows)
    return student, cfg, mean, root


def test_endpoints_are_reproduced_and_measured(study):
    student, aligned, mean, root = study
    a, m = (single_training.SingleImageTrainingData(c) for c in (aligned, mean))
    half = single_training.SingleImageTrainingData(train.validate_config(controls.config(mean, .5)))
    assert torch.equal(half.targets, .5 * m.targets + .5 * a.targets) and torch.equal(half.t_glob, a.t_glob)
    assert not torch.equal(m.targets, a.targets)

    def fit(c):
        rec = train.run_training(c, device="cpu", num_workers=0, run_root=root, stop_after=1)
        assert rec["status"] == "smoke_completed"
        folder = root / "smoke_1" / c["run_name"]
        return segment.final_state(folder, 1)

    native = {0.: fit(mean), 1.: fit(aligned)}
    for rho, (state, last) in native.items():
        got, entry = fit(controls.config(mean, rho))
        assert all(torch.equal(v, got[k]) for k, v in state.items())
        assert all(entry.get(k) == last.get(k) for k in run.COMPARED)
    middle, _ = fit(controls.config(mean, .5))
    assert any(not torch.equal(v, middle[k]) for k, v in native[0.][0].items())

    result = segment.measure(student, "cub", torch.device("cpu"), seeds=[101], epochs=1)
    curve = {p["rho"]: p for p in result["per_seed"]["101"]["curve"]}
    assert set(curve) >= {*plan.GRID, -plan.XI, plan.XI, 1 - plan.XI, 1 + plan.XI}
    assert result["loss"][str(result["rho"])] == min(result["loss"].values())
    assert result["a0"] == pytest.approx((curve[-plan.XI]["loss"] - curve[plan.XI]["loss"]) / (2 * plan.XI))
    history = read(root / "smoke_1/native_M/history.json")
    history[-1]["val_metrics"]["nll"] += 1e-3
    write(root / "smoke_1/native_M/history.json", history)
    with pytest.raises(ValueError, match="final epoch"):
        segment.measure(student, "cub", torch.device("cpu"), seeds=[101], epochs=1)


def test_cells_skip_endpoints_and_duplicates():
    rules = {p: dict(rho=r) for p, r in zip(plan.PAIRS, (0., 1., .25, .734, .5, .102))}
    cells = run.cells(rules)
    assert len(cells) == len(set(cells)) == 5 * (6 * 3 + 2)
    assert not any(c[3] in (0., 1.) for c in cells)


def test_prepare_and_audit(tmp_path, monkeypatch):
    rows = {(s, d, k, a): dict(run_name=f"{s}{d}{k}{a}", folder=str(tmp_path / f"{s}{d}{k}{a}"), epoch=3, config_sha256=None)
            for s, d in plan.PAIRS for k in plan.SEEDS for a in "MR"}

    def fake(folder, name, recall, pair, config):
        history = [dict(epoch=e, order_sha256=f"{pair}{e}", steps=1, samples=12, lr_head=.1, lr_encoder=.1,
                        val_metrics=dict(macro_recall=recall if e in (3, 9) else .1)) for e in range(1, 61)]
        write(folder / "config.json", config)
        write(folder / "history.json", history)
        write(folder / "run_record.json", dict(status="completed", selected_epoch=3, code_sha256="code",
                                                  initial_state_sha256=str(pair)))
        torch.save(dict(epoch=60, history=history, model_state_dict={}), folder / "last.pt")

    for (s, d, k, a), row in rows.items():
        c = dict(run_name=row["run_name"], seed=k)
        row["config_sha256"] = train.config_sha256(c)
        fake(Path(row["folder"]), row["run_name"], .5 if a == "M" else .6, (s, d, k), c)
    work = tmp_path / "work"
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "endpoints", lambda: rows)
    monkeypatch.setattr(run, "publish_gate", lambda: "commit")
    monkeypatch.setattr(run, "mean_config", lambda *a: a)
    monkeypatch.setattr(run.controls, "config", lambda mean, rho: dict(cell=[*mean, rho]))
    monkeypatch.setattr(run.train, "validate_config", lambda c: c)
    (tmp_path / "swintcub307R/last.pt").unlink()
    run.prepare()
    assert read(work / "missing.json") == [["swint", "cub", 307, 1.]]
    for s, d in plan.PAIRS:
        write(work / "rho" / f"{s}_{d}.json", dict(rho=1. if d == "cars" else .4))
    for s, d, k, rho in run.cells(run.rhos()):
        name = controls.run_name(s, d, rho, k)
        fake(work / "runs" / name, name, .7, (s, d, k), dict(cell=[s, d, k, rho]))
    run.audit()
    table = read(work / "validation.json")
    assert len(table) == 2 * 5 + 4 * 6 and sum(r["rule"] for r in table) == 6
    assert {round(r["mean"], 6) for r in table if r["rho"] == 1} == {60.}
    record = tmp_path / "mnv3lcub101M/run_record.json"
    write(record, dict(read(record), selected_epoch=9))
    with pytest.raises(ValueError, match="mnv3lcub101M"):
        run.prepare()


def test_fan_out_spreads_jobs_and_reports_failures(tmp_path, monkeypatch):
    fake = tmp_path / "python"
    fake.write_text('#!/bin/sh\necho "$CUDA_VISIBLE_DEVICES $*"\n[ "$6" != bad ]\n')
    fake.chmod(0o755)
    for gpu in (0, 1):
        (tmp_path / f"gpu{gpu}.lock").touch()

    class Probe:
        def query(self, gpus):
            return {g: SimpleNamespace(uuid=f"GPU-{g}") for g in gpus}
    monkeypatch.setattr(run.sys, "executable", str(fake))
    monkeypatch.setattr(run, "NvidiaSmiProbe", Probe)
    monkeypatch.setattr(run, "LOCKS", tmp_path)
    monkeypatch.setattr(run, "WORK", tmp_path / "work")
    run.fan_out("measure", [["a", "x"], ["b", "x"], ["c", "x"]], (0, 1))
    logs = sorted((tmp_path / "work/logs").iterdir())
    assert [log.read_text().split()[0] for log in logs] == ["GPU-0", "GPU-1", "GPU-0"]
    assert logs[0].read_text().split()[1:] == ["-B", "-u", "-m", "experiments.ravd.shrinkage.run", "measure", "a", "x"]
    with pytest.raises(ValueError, match="measure_bad.log"):
        run.fan_out("measure", [["bad"], ["d"]], (0, 1))
    assert (tmp_path / "work/logs/measure_d.log").read_text()
    held = run.GpuLockManager(tmp_path)
    assert held.acquire(0)
    with pytest.raises(ValueError, match="GPU 0 unavailable"):
        run.fan_out("measure", [["e"]], (0, 1))


def test_shell_stops_on_first_failure(tmp_path, monkeypatch):
    fake, log = tmp_path / "python", tmp_path / "commands"
    fake.write_text(f'#!/bin/sh\necho "$3" >> "{log}"\n[ "$3" != rho ]\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PYTHON", str(fake))
    assert subprocess.run(["bash", "tools/run_shrinkage.sh", "all"]).returncode == 1
    assert log.read_text().split() == ["prepare", "check", "endpoints", "rho"]
