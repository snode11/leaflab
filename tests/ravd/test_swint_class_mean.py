"""CPU checks for registered Swin-T development, evaluation and evidence alignment."""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import evaluate, jobs, nine_plan, single_diag, single_flip, single_stats
from experiments.ravd import single_targets, single_training, teacher, train
from experiments.ravd.data import dataset as ds
from experiments.ravd.gcal_plan import read
from experiments.ravd.swint_class_mean import controls, development as dev, evaluation as ev, plan
from tests.ravd._support import make_job
from tests.ravd.test_single_diag_training import _config, _tables
from tests.ravd.test_single_ranking import SpatialStudent


def write(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(value))


def history():
    return [dict(epoch=i, val_metrics=dict(macro_recall=.5 if i in (3, 8) else .25, accuracy=.5),
                 loss_components=dict(total=.75), steps=1, samples=12, order_sha256=f"order-{i}",
                 lr_head=.001/i, lr_encoder=.0001/i) for i in range(1, 61)]


def synthetic(root, d):
    root.mkdir()
    g = make_job(root, n_train=16, n_val=3, n_test=0)
    g.update(dataset=d, seed=101, student_backbone="swin_t", input_resolution=224, trainable_stages=0,
             coef_a=0, coef_b=0, epochs=60, batch_size=12, drop_last=True, recipe="modern_ft",
             lr_head=.001, lr_encoder=.0001, weight_decay=.0001, selection_source="raw", val_bn_recal=False,
             development_only=True)
    manifest = Path(g["manifest_path"])
    write(manifest, dict(read(manifest), dataset=d, scope="development", test_sealed=True))
    for key in ("teacher_global_cache", "teacher_view_cache"):
        arrays, meta = teacher.load_cache(g[key])
        teacher.save_cache(g[key], arrays, dict(meta, dataset=d))
    folds, *_, q = _tables(root, g)
    g = _config(root, g, "A")
    r = _config(root, g, "region_uniform")
    crop = Path(r["region_targets_path"])
    write(Path(r["gradient_scale_path"]), dict(method="region_uniform", kd_weight=.25, seed=17,
          ratio=r["coef_a"] * 4, target_sha256=ds.file_sha256(crop), scale_inputs=single_training._scale_inputs(r)))
    path = root / "mean.npz"
    with np.load(crop) as table:
        mean, counts = single_targets.compute_crop_class_mean(q, table["labels"], folds)
        meta = dict(json.loads(str(table["metadata"])), kind="crop_class_mean", n_train=len(q),
                    label_source=single_targets.CLASS_MEAN_LABEL_SOURCE, min_donor_count=int(counts.min()))
        np.savez(path, image_ids=table["image_ids"], labels=table["labels"], region_targets=mean,
                 donor_counts=counts, metadata=json.dumps(meta))
    target = dict(control_targets_path=str(path), control_sha256=ds.file_sha256(path), region_sha256=ds.file_sha256(crop))
    return dict(G=g, R=r), target


def save_run(c):
    folder = Path(c["output_dir"]) / c["run_name"]
    write(folder / "config.json", c)
    write(folder / "history.json", history())
    rec = train._provenance(c, torch.device("cpu"))
    write(folder / "run_record.json", dict(rec, status="completed", selected_epoch=3,
                                          initial_state_sha256=f"init-{c['seed']}"))
    torch.save(dict(epoch=3, model_state_dict={"w": torch.ones(1)}), folder / "selected.pt")
    return dict(directory=str(folder), run_name=c["run_name"], epoch=3, config_sha256=train.config_sha256(c),
                history_sha256=ds.file_sha256(folder / "history.json"),
                checkpoint_sha256=ds.file_sha256(folder / "selected.pt"))


@pytest.fixture
def study(tmp_path, monkeypatch):
    work = tmp_path / "work"
    for module in (dev, ev, controls):
        monkeypatch.setattr(module, "WORK", work)
    monkeypatch.setattr(dev, "FREEZE", tmp_path / "package/frozen.json")
    monkeypatch.setattr(dev, "publish_gate", lambda: "parent")
    refs, registration = dict(runs={}), dict(targets={})
    bases = {}
    for d in plan.DATASETS:
        bases[d], registration["targets"][d] = synthetic(tmp_path / d, d)
        refs["runs"][d] = {}
        for arm, base in bases[d].items():
            refs["runs"][d][arm] = {}
            for s in plan.SEEDS:
                c = dict(base, seed=s, run_name=f"{d}_{arm}_{s}")
                refs["runs"][d][arm][str(s)] = save_run(c)
    for module in (dev, ev, controls):
        monkeypatch.setattr(module, "load", lambda: (refs, registration))
    return bases, registration, refs


def test_derivation_and_mc_gate(study):
    bases, reg, _ = study
    native, target = bases["cub"], reg["targets"]["cub"]
    r = native["R"]
    for a in [*plan.NEW, "anchor"]:
        base = native["G"] if a == "Gc" else r
        c = train.validate_config(controls.config(base, a, target))
        controls.validate(c, a)
        expected = {"run_name", "output_dir"}
        if a in ("M", "Mc"):
            expected |= {"method", "control_targets_path"}
            assert c["coef_a"].hex() == r["coef_a"].hex()
        if a in ("Gc", "Rc", "Mc"):
            expected.add("method_params")
            assert c["method_params"] == dict(base["method_params"], global_target="formal_cal")
        if a == "Mc":
            expected.add("swint_class_mean_arm")
        assert {k for k in base.keys() | c.keys() if base.get(k) != c.get(k)} == expected
        for edit in (dict(coef_a=float(np.nextafter(c["coef_a"], 1.))), dict(input_resolution=352),
                     dict(selection_source="recal"), dict(seed=211), dict(val_bn_recal=True)):
            with pytest.raises(ValueError):
                controls.validate(dict(c, **edit), a)
    mc = controls.config(r, "Mc", target)
    for edit in (dict(swint_class_mean_arm="M"), dict(audit_arm="Mc"), dict(student_backbone="mobilenet_v3_large"),
                 dict(method_params=r["method_params"]), dict(run_name="other"), dict(control_targets_path="other"),
                 dict(coef_a=float(np.nextafter(mc["coef_a"], 0.)))):
        with pytest.raises(ValueError):
            train.validate_config(dict(mc, **edit))
    del mc["swint_class_mean_arm"]
    with pytest.raises(ValueError, match="global_target"):
        train.validate_config(mc)


def test_targets_flip_and_backward(study):
    bases, reg, _ = study
    g, r = bases["aircraft"].values()
    configs = {a: train.validate_config(controls.config(g if a == "Gc" else r, a, reg["targets"]["aircraft"]))
               for a in plan.NEW}
    raw = ds.RAVDDataset(g, "train")
    expected = single_diag.calibrated_global(g, raw, "formal_cal")
    assert not torch.equal(raw.t_glob, expected)
    gc = single_flip.training_data(configs["Gc"], raw).data
    native, m, rc, mc = [single_training.SingleImageTrainingData(c)
                         for c in (r, configs["M"], configs["Rc"], configs["Mc"])]
    for data in (gc, rc, mc):
        assert dev.same(data.t_glob, expected)
    assert dev.same(m.t_glob, raw.t_glob) and dev.same(m.targets, mc.targets)
    assert dev.same(native.targets, rc.targets) and not dev.same(native.targets, m.targets)
    mean, _ = single_targets.compute_crop_class_mean(native.targets.numpy(), [v["label"] for _, v in native.rows],
                                                    [v["fold"] for _, v in native.rows])
    assert dev.same(m.targets, torch.from_numpy(mean))
    data = single_flip.training_data(configs["M"], m)
    i = next(i for i, name in enumerate(m.image_ids) if single_flip.flipped(101, 1, name))
    assert torch.equal(data[i]["views"], m[i]["views"].flip(-1))
    assert torch.equal(data[i]["region_targets"], torch.from_numpy(mean[i]))
    model = SpatialStudent(3)
    batch = next(iter(ds.make_loader(data, 2, num_workers=0)))
    loss, _ = single_training.training_objective(configs["M"])(model, batch, 1)
    loss.backward()
    assert torch.isfinite(loss) and all(torch.isfinite(p.grad).all() and p.grad.count_nonzero()
                                        for p in model.parameters())
    val = ds.RAVDDataset(configs["M"], "val")
    _, metrics = evaluate.evaluate_model(model, ds.make_loader(val, 3, num_workers=0), "cpu")
    rows = [dict(h, val_metrics=metrics) for h in history()]
    assert dev.raw_selection(rows)["epoch"] == 1


def test_prepare_queues_freeze_and_verify(study, monkeypatch):
    dev.prepare()
    for queue, count in (("anchors", 2), ("paired", 40)):
        jobs_in_queue = jobs.load_queue(dev.WORK / f"{queue}.json").jobs
        assert len(jobs_in_queue) == count
        for job in jobs_in_queue:
            save_run(read(job["config_path"]))
    frozen = dev.snapshot("parent")
    assert len(frozen["anchors"]) == 2 and len(frozen["runs"]) == 40
    assert not {"mr_pct", "model_id", "correct"} & frozen["precheck"]["archives"][0].keys()
    write(dev.FREEZE, frozen)
    write(dev.WORK / "frozen.json", frozen)
    monkeypatch.setattr(dev, "publish_gate", lambda: "published")
    diff = "A\texperiments/ravd/swint_class_mean/frozen.json"
    monkeypatch.setattr(dev, "git", lambda cmd, *args: {"diff": diff, "log": "published", "rev-parse": "parent"}[cmd])
    assert dev.verify() == ("published", frozen)
    frozen["runs"][0]["epoch"] += 1
    write(dev.FREEZE, frozen)
    write(dev.WORK / "frozen.json", frozen)
    with pytest.raises(ValueError, match="selection replay"):
        dev.verify()
    anchor = dev.WORK / "runs" / frozen["anchors"][0]["run_name"] / "history.json"
    rows = read(anchor)
    rows[-1]["val_metrics"]["accuracy"] = float(np.nextafter(.5, 1.))
    write(anchor, rows)
    with pytest.raises(ValueError, match="validation"):
        dev.snapshot("parent")
    diff = "M\texperiments/ravd/swint_class_mean/frozen.json"
    with pytest.raises(ValueError, match="selection-only"):
        dev.verify()


def test_raw_history_and_pairing():
    rows = history()
    assert dev.raw_selection(rows)["epoch"] == 3
    for edit in (dict(nonfinite=["total"]), dict(loss_components=dict(total=float("inf"))),
                 dict(val_metrics=dict(macro_recall=float("nan"))), dict(epoch=4)):
        with pytest.raises(ValueError):
            dev.raw_selection([dict(rows[0], **edit), *rows[1:]])
    with pytest.raises(ValueError):
        dev.raw_selection(rows[:-1])
    ref = dict(run_name="R", initial_state_sha256="a", order=dev.order_digest(rows), epoch=3, validation="v")
    for key in ("order_sha256", "lr_head", "lr_encoder"):
        changed = [*rows[:-1], dict(rows[-1], **{key: 0})]
        with pytest.raises(ValueError, match="order"):
            dev.paired(dict(ref, order=dev.order_digest(changed)), ref)
    with pytest.raises(ValueError, match="initial_state"):
        dev.paired(dict(ref, initial_state_sha256="b"), ref)


def test_real_references():
    refs, spec = plan.load()
    assert refs == plan.extract()
    assert spec["statistics"]["root"] == 20270612 and spec["statistics"]["draws"] == 20000
    actual = ev.evidence(refs)
    assert sum(len(v) for _, runs in actual.values() for v in runs.values()) == 20


def test_paired_and_families(monkeypatch):
    labels = [0, 0, 1, 1, 1]
    y = np.array(labels)
    runs = {a: {} for a in [*plan.BASE, *plan.NEW]}
    bits = deepcopy(runs)
    for a in runs:
        for i, s in enumerate(plan.SEEDS):
            pred = y.copy()
            if a in ("G", "Gc"):
                pred[i] ^= 1
            runs[a][s] = single_stats.Predictions(np.arange(len(y)), y, np.eye(2)[pred])
            bits[a][s] = "".join("1" if ok else "0" for ok in pred == y)
    pairs = [("M", "G"), ("M", "R"), ("Rc", "Gc"), ("Mc", "Gc"), ("Rc", "Mc")]
    assert ev.paired(labels, bits, 73) == list(nine_plan._paired(runs, pairs, 73))
    reused = {a: bits[a] for a in plan.BASE}
    item = dict(labels=labels, replay_bits=bits["R"][101], selections=[
        dict(arm=a, seed=s, epoch=5, mr=float(ev.macro(labels, bits[a][s])), bits=bits[a][s])
        for a in plan.NEW for s in plan.SEEDS])
    monkeypatch.setattr(ev, "evidence", lambda refs: {d: (labels, reused) for d in plan.DATASETS})
    result = ev.analyze({d: item for d in plan.DATASETS})
    native, cal = result["families"].values()
    assert (len(native), len(cal)) == (4, 6)
    assert native[0]["p"] == cal[1]["p"] and native[0]["ci95_pp"] == cal[1]["ci95_pp"]
    assert all(row["decision"] == "unresolved" for row in native + cal if row["mean_pp"] == 0)
    assert all(row["p"] <= row["holm"] and row["q"] <= row["by"] for row in native + cal)
    for edit in (dict(labels=labels[::-1]), dict(replay_bits="01111"),
                 dict(selections=item["selections"][:-1]), dict(selections=item["selections"][5:]),
                 dict(selections=[item["selections"][1], *item["selections"][1:]])):
        with pytest.raises(ValueError):
            ev.decode(dict(item, **edit), labels, reused)


def test_inference_order_resolution_receipts_and_coverage(study, monkeypatch):
    bases, reg, refs = study
    dev.prepare()
    monkeypatch.setattr(ev, "OFFICIAL", dev.WORK / "official.json")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "GPU-synthetic")
    monkeypatch.setattr(ev, "make_loader", lambda data, batch, num_workers: ds.make_loader(data, batch, num_workers=0))
    seen = []

    class Student(SpatialStudent):
        def forward(self, views):
            seen.append(tuple(views.shape))
            return super().forward(views)

    monkeypatch.setattr(ev.students, "build_student", Student)
    model = Student(3)
    with torch.no_grad():
        model.overview_head[-1].weight.zero_()
        model.overview_head[-1].bias.copy_(torch.tensor([1., 0., 0.]))

    def checkpoint(path):
        torch.save(dict(epoch=3, model_state_dict=model.state_dict()), path)
        return ds.file_sha256(path)

    sources = {}
    refs["manifest_sha256"] = {}
    for d in plan.DATASETS:
        c = bases[d]["R"]
        manifest = read(c["manifest_path"])
        manifest["records"] = [dict(r, split="test") for r in manifest["records"] if r["split"] == "val"]
        path = dev.WORK / f"{d}.json"
        write(path, manifest)
        refs["manifest_sha256"][d] = ds.file_sha256(path)
        spec = sources[d] = dict(manifest=str(path), images=c["image_root"])
        with pytest.raises(ValueError, match="recipe"):
            ev.official_rows(spec, dict(c, input_resolution=352))
        ref = refs["runs"][d]["R"]["101"]
        ref.update(checkpoint_sha256=checkpoint(Path(ref["directory"]) / "selected.pt"), correct=1, mr_pct=100/3)
    write(ev.OFFICIAL, sources)
    rows = []
    for job in jobs.load_queue(dev.WORK / "paired.json").jobs:
        c = read(job["config_path"])
        folder = dev.WORK / "runs" / c["run_name"]
        write(folder / "config.json", c)
        arm = c["run_name"].split("_")[-2]
        rows.append(dict(dataset=c["dataset"], seed=c["seed"], arm=arm, run_name=c["run_name"], epoch=3,
                         config_sha256=train.config_sha256(c), checkpoint_sha256=checkpoint(folder / "selected.pt")))
    with pytest.raises(ValueError, match="coverage"):
        ev.collect("commit", dict(runs=rows[:-1]), "cpu")
    ref["correct"] = 2
    with pytest.raises(ValueError, match="reproduction"):
        ev.collect("commit", dict(runs=rows), "cpu")
    assert len(seen) == 2
    ref["correct"] = 1
    ref["mr_pct"] += 1e-9
    with pytest.raises(ValueError, match="reproduction"):
        ev.collect("commit", dict(runs=rows), "cpu")
    ref["mr_pct"] = 100/3
    preflight = ev.replay("training", "cpu", "preflight")
    assert all(v["replay_bits"] == "100" and not v["selections"] for v in preflight.values())
    assert len(list((dev.WORK / "preflight").iterdir())) == len(seen) - 2 == 2
    results = ev.collect("commit", dict(runs=rows), "cpu")
    assert seen == [(3, 1, 3, 224, 224)] * 44
    assert ev.collect("commit", dict(runs=rows)) == results
    for item in results.values():
        assert set(item) == {"labels", "replay_bits", "selections"}
        assert item["replay_bits"] == "100" and len(item["selections"]) == 20
        assert all(set(r) == {"arm", "seed", "epoch", "mr", "bits"} for r in item["selections"])
    with pytest.raises(ValueError, match="receipt"):
        ev.collect("other", dict(runs=rows))
    file = dev.WORK / "inference" / rows[0]["run_name"] / "test_predictions_selected.npz"
    file.write_bytes(file.read_bytes() + b"drift")
    with pytest.raises(ValueError, match="receipt"):
        ev.collect("commit", dict(runs=rows))
    # An interrupted inference leaves predictions without a receipt and is recomputed on rerun.
    file.with_name("run_record.json").unlink()
    with pytest.raises(ValueError, match="missing inference"):
        ev.collect("commit", dict(runs=rows))
    assert ev.collect("commit", dict(runs=rows), "cpu") == results
    assert len(seen) == 45


def test_archive_drift(study):
    bases, reg, refs = study
    row = refs["runs"]["cub"]["G"]["101"]
    path = Path(row["directory"]) / "history.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="history_sha256"):
        dev.prepare()
    path.write_bytes(path.read_bytes()[:-1])
    reg["targets"]["cub"]["region_sha256"] = "wrong"
    with pytest.raises(ValueError, match="shared inputs"):
        dev.prepare()
    reg["targets"]["cub"]["control_sha256"] = "wrong"
    with pytest.raises(ValueError, match="class mean"):
        dev.prepare()
    assert not (dev.WORK / "precheck.json").exists()
