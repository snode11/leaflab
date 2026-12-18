from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.ravd import losses, nine_plan as plan, single_flip, single_region, single_training, teacher
from experiments.ravd.nine_development import compare, native_name, targets, variant
from tests.ravd.test_single_diag_training import setup, _config, _tables
from tests.ravd.test_single_ranking import SpatialStudent


def configs(root, setup):
    g, (_, tau, *_) = setup
    g.update(dataset="aircraft", seed=101, input_resolution=352, epochs=60, batch_size=12, drop_last=True,
             recipe="modern_ft", lr_head=.001, lr_encoder=.0001, weight_decay=.0001, trainable_stages=0,
             selection_metric="macro_recall", selection_source="recal", val_bn_recal=True, run_name=native_name("aircraft", 101))
    manifest = Path(g["manifest_path"])
    manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), dataset=g["dataset"])))
    for key in ("teacher_global_cache", "teacher_view_cache"):
        arrays, meta = teacher.load_cache(g[key])
        teacher.save_cache(g[key], arrays, dict(meta, dataset=g["dataset"]))
    _tables(root, g)
    return _config(root, g, "region_uniform"), _config(root, g, "A", global_target="formal_cal"), tau


def test_variant(tmp_path, setup):
    c, _, _ = configs(tmp_path, setup)
    ref = deepcopy(c)
    for arm in ("G9", "Rcal", "repeat"):
        cfg = variant(c, arm)
        restored = dict(cfg, run_name=ref["run_name"], output_dir=ref["output_dir"])
        expected = deepcopy(ref)
        if arm == "G9":
            expected["method"] = "region_uniform_global"
        if arm == "Rcal":
            expected["method_params"]["global_target"] = "formal_cal"
        assert restored == expected and cfg["coef_a"].hex() == c["coef_a"].hex()
    assert ref == c
    with pytest.raises(ValueError):
        variant(dict(c, selection_source="raw"), "G9")


def test_targets(tmp_path, setup, monkeypatch):
    c, gc, tau = configs(tmp_path, setup)
    assert targets(c, gc, tau) == [16, 9, 3]
    with pytest.raises(ValueError, match="Rcal"):
        targets(c, gc, tau * 2)
    data = single_training.SingleImageTrainingData(variant(c, "G9"))
    calls = []
    kl = losses.kl_from_probs

    def capture(q, logits, temperature):
        calls.append(q.clone())
        return kl(q, logits, temperature)

    monkeypatch.setattr(losses, "kl_from_probs", capture)
    sample = data[0]
    for item in (sample, single_flip.mirror_sample(sample)):
        batch = {k: v[None] for k, v in item.items() if torch.is_tensor(v)}
        out, _ = single_region.auxiliary_loss(SpatialStudent(3), batch, single_region.G9)
        losses.global_kd(batch["t_glob"], out["s_over"], out["pooled"])
        assert torch.equal(calls[-2], calls[-1][:, None, :].expand(-1, 9, -1))
        assert torch.equal(calls[-1], (sample["t_glob"][None] / 4).softmax(-1))


def test_analysis():
    runs, epochs = {}, {}
    y = np.array([0, 0, 1, 1, 1])
    for d in plan.DATASETS:
        runs[d], epochs[d] = {}, {}
        for a in ("G", "R", "D", "M", "G9", "Rcal", "Gcal"):
            if d == "cars" and a.endswith("cal"):
                continue
            runs[d][a], epochs[d][a] = {}, {}
            for i, s in enumerate(plan.SEEDS):
                pred = y.copy()
                if a in ("G", "Gcal"):
                    pred[i] ^= 1
                runs[d][a][s] = plan.single_stats.Predictions(np.arange(len(y)), y, np.eye(2)[pred])
                epochs[d][a][s] = i + 1
    result = plan.analyze(runs, epochs)
    json.dumps(result, allow_nan=False)
    assert len({d["rng_seed"] for d in result["datasets"].values()}) == 3
    a, b = result["families"].values()
    assert (len(a), len(b)) == (12, 2)
    assert a[0]["mean_pp"] == pytest.approx(20)
    assert a[1]["zero_draws"] == a[1]["p_boundary_ties"] == 20000
    assert a[1]["q"] == 1 and a[1]["decision"] == "equivalent"
    assert all(r["df"] == 4 and r["q"] <= r["by"] and r["p"] <= r["holm"] for r in a + b)
    assert b[0]["p"] == a[0]["p"] and b[0]["ci95_pp"] == a[0]["ci95_pp"]
    for data in (runs, epochs):
        del data["cub"]["G9"][211]
    assert plan.analyze(runs, epochs)["families"]["A"][4]["seeds"] == [101, 307, 401, 503]


def test_reproduction_and_bounds():
    old = [dict(epoch=1, val_metrics={"nll": 0.}, val_metrics_raw={"nll": 0.})]
    new = deepcopy(old)
    new[0]["val_metrics_raw"]["nll"] = -0.
    with pytest.raises(ValueError, match="epoch 1 val_metrics_raw.nll"):
        compare("R", old, new)
    assert plan.decision(1, [0, 2], .05) == "positive"
    assert plan.decision(0, [-.5, .1], .051) == "unresolved"


def test_evaluation_lock(monkeypatch):
    from experiments.ravd import nine_evaluation as ev
    monkeypatch.setattr(ev, "git", lambda *args: "" if args[0] == "diff" else "confirmed")
    with pytest.raises(ValueError, match="unconfirmed"):
        ev.authorize("other")
    frozen = dict(plan=plan.PLAN, runs=[])
    receipt = {"commit": "wrong"}
    monkeypatch.setattr(ev, "read", lambda path: receipt if path.name == "verified.json" else frozen)
    with pytest.raises(ValueError, match="verification"):
        ev.authorize("confirmed")
    receipt["commit"] = "confirmed"
    with pytest.raises(ValueError, match="reproduction"):
        ev.authorize("confirmed")
    frozen["runs"] = [dict(arm="repeat", dataset=d, identical_epochs=60) for d in plan.DATASETS]
    frozen["runs"].extend([dict(arm="G9", status="nan"), dict(arm="Rcal", status="completed")])
    assert ev.authorize("confirmed") == [frozen["runs"][-1]]
    with pytest.raises(ValueError, match="unlisted"):
        ev.infer("confirmed", [], ["unlisted"])


def test_large_grid():
    from math import lcm
    sizes = [23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71]
    assert lcm(*sizes) > 2**63
    y = np.repeat(np.arange(len(sizes)), sizes)
    def arm(labels):
        preds = plan.single_stats.Predictions(np.arange(len(y)), y, np.eye(len(sizes))[labels])
        return dict.fromkeys(plan.SEEDS, preds)
    row, = plan._paired({"G9": arm(y), "G": arm((y + 1) % len(sizes))}, [("G9", "G")], 17)
    assert row["ci95_pp"] == pytest.approx([100., 100.])
    assert row["p"] == 1/20001
