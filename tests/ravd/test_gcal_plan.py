from copy import deepcopy

import numpy as np
import pytest

from experiments.ravd import gcal_plan as study, single_stats as stats, train
from experiments.ravd.gcal_development import save, variant
from experiments.ravd.gcal_launch import outcome
from tests.ravd._support import make_job


@pytest.fixture
def config(tmp_path):
    return dict(make_job(tmp_path, n_test=0), run_name="e4_mech_val_recal_aircraft_dinov2_mnv3l_G_modern_s101",
                dataset="aircraft", seed=101, student_backbone="mobilenet_v3_large", trainable_stages=0,
                input_resolution=352, method="A", method_params={"kd_weight": .25}, coef_a=0, coef_b=0,
                recipe="modern_ft", epochs=60, batch_size=12, drop_last=True, lr_encoder=.0001, lr_head=.001,
                weight_decay=.0001, bn_mode={"overview": "train", "crops": "eval"}, val_bn_recal=True,
                selection_source="recal", lr_scheduler={"name": "cosine", "T_max": 60, "eta_min": 1e-6})


def test_variant(config):
    original = deepcopy(config)
    gc = variant(config)
    assert config == original
    assert gc == dict(original, run_name="gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s101",
                      method_params={"kd_weight": .25, "global_target": "formal_cal"})


def test_full_frame_rejected(config):
    with pytest.raises(ValueError, match="full_frame"):
        train.validate_config(dict(variant(config), global_teacher_source="full_frame"))


def test_registered_analysis():
    seeds = study.PLAN["seeds"]
    frozen = {"plan": deepcopy(study.PLAN), "seeds": seeds, "pairs": []}
    runs = {}
    labels = np.array([0, 0, 1, 1, 1])
    for d in study.PLAN["datasets"]:
        runs[d] = {a: {} for a in study.ARMS}
        for i, s in enumerate(seeds):
            frozen["pairs"].append({"dataset": d, "seed": s, "epoch": i + 1})
            for a in study.ARMS:
                pred = labels.copy()
                if a == "G" or (a == "Gc" and d == "aircraft"):
                    pred[i] ^= 1
                runs[d][a][s] = stats.Predictions(np.arange(len(labels)), labels, np.eye(2)[pred])
    result = study.analyze(runs, frozen)
    assert result == study.analyze(runs, frozen)
    for d, pos, zero in (("aircraft", "P1", "P3"), ("cub", "P4", "P2")):
        row = result["datasets"][d]
        p, z = row["primary"][pos], row["primary"][zero]
        assert p["mean_pp"] == pytest.approx(20) and p["wins"] == 5
        assert p["q"] == pytest.approx(min(1., 2 * p["p"]))
        assert z["zero_draws"] == z["p_boundary_ties"] == 20000
        assert z["p"] == z["q"] == 1 and z["decision"] == "實務等效"
        assert "p" not in row["descriptive"]["R − G"]
    frozen["plan"]["statistics"]["rng_seed"] += 1
    with pytest.raises(ValueError, match="analysis plan"):
        study.analyze(runs, frozen)


def test_strict_bounds():
    assert study.decision(-1, [-2, 0], .05) == "負向差異"
    assert study.decision(1, [0, 2], .05) == "正向差異"
    for ci in ([-.5, .3], [-.1, .5]):
        assert study.decision(.1, ci, .051) == "未定"


def test_queue_terminal_states(tmp_path):
    assert outcome(tmp_path, 1) == "failed"
    save(tmp_path / "history.json", [{"nonfinite": ["total"]}])
    assert outcome(tmp_path, 0) == "nan"
    clean = tmp_path / "clean"
    clean.mkdir()
    save(clean / "history.json", [{}] * 60)
    save(clean / "run_record.json", {"status": "completed"})
    assert outcome(clean, 0) == "completed"
    assert outcome(clean, 1) == "failed"
