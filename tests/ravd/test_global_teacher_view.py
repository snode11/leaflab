from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from experiments.ravd import global_teacher_view as study
from experiments.ravd import single_stats as stats


def test_aircraft_frozen_plan():
    path = Path(study.__file__).with_name("global_view") / "frozen.json"
    assert study.read(path)["plan"] == study.PLANS["aircraft"] == study.PLAN


def test_cub_rng_is_registered():
    frozen = {"plan": deepcopy(study.PLAN_CUB)}
    assert frozen["plan"]["statistics"]["rng_seed"] == 20270116
    frozen["plan"]["statistics"]["rng_seed"] += 1
    with pytest.raises(ValueError, match="analysis plan"):
        study.analyze({}, frozen, dataset="cub")


def test_unknown_dataset():
    with pytest.raises(ValueError, match="unknown dataset"):
        study.analyze({}, {"plan": study.PLAN}, dataset="unknown")


def test_bh_families_are_independent():
    aircraft, cub = (study.PLANS[d]["statistics"] for d in ("aircraft", "cub"))
    assert cub == dict(aircraft, rng_seed=20270116)
    assert cub["bh_family"] == aircraft["bh_family"] == ["P1", "P2"]
    assert cub["bh_family"] is not aircraft["bh_family"]


def test_exact_ties_and_strict_bounds():
    row = study._primary([Fraction(1)] * 5, np.array([0, 5, 10, 15]), Fraction(1, 5))
    assert row["zero_draws"] == 1 and row["p_boundary_ties"] == 2
    assert row["p"] == 4 / 5
    assert study.decision(.1, [-.4, .4], .05) == "正向差異"
    assert study.decision(-.1, [-.4, .4], .05) == "負向差異"
    assert study.decision(.1, [-.4, .4], .051) == "實務等效"
    for ci in ([-.5, .4], [-.3, .5]):
        assert study.decision(.1, ci, .051) == "未定"
    with pytest.raises(ValueError, match="exact grid integers"):
        study._primary([Fraction(1)] * 5, np.array([0., 1., 2., 3.]), Fraction(1, 5))


def test_shared_draws_and_interaction():
    labels = np.array([0, 0, 1, 1, 1])
    ids = np.arange(len(labels))
    seeds = [3, 4, 6, 9, 11]
    frozen = {"seeds": seeds, "plan": deepcopy(study.PLAN)}
    runs = {arm: {} for arm in study.ARMS}
    for seed in seeds:
        for arm in study.ARMS:
            pred = labels.copy()
            if arm.startswith("G"):
                pred[seed % 5] ^= 1
            runs[arm][seed] = stats.Predictions(ids, labels, np.eye(2)[pred])
    result = study.analyze(runs, frozen)
    p1, p2 = result["primary"].values()
    assert p1["wins"] == 5 and p1["mean_pp"] == pytest.approx(20.)
    assert p2["zero_draws"] == p2["p_boundary_ties"] == 20000
    assert p2["p"] == p2["q"] == 1 and p2["ci95_pp"] == [0., 0.]
    assert p2["decision"] == "實務等效"
    assert all("p" not in row and "q" not in row for row in result["descriptive"].values())
    frozen["plan"]["statistics"]["rng_seed"] += 1
    with pytest.raises(ValueError, match="analysis plan"):
        study.analyze(runs, frozen)


def _synthetic_runs(sizes, seeds, accuracy, rng):
    labels = np.repeat(np.arange(len(sizes)), sizes)
    ids = np.arange(len(labels))
    runs = {arm: {} for arm in study.ARMS}
    for seed in seeds:
        for arm in study.ARMS:
            pred = np.where(rng.random(len(labels)) < accuracy[arm], labels, (labels + 1) % len(sizes))
            runs[arm][seed] = stats.Predictions(ids, labels, np.eye(len(sizes))[pred])
    return runs


# Official CUB test class sizes: 200 classes, 5,794 photographs, lcm about 6.85e9.
CUB_SIZES = [30] * 148 + [29] * 29 + [28] * 4 + [27] * 2 + [26] * 3 + [23] * 3 + [22] + [21] \
    + [20] * 4 + [19] + [18] + [15] + [14] + [11]
ACCURACY = {"G": .80, "R": .81, "G_prime": .80, "R_prime": .815}


def test_cub_sized_grid_uses_exact_draws():
    from math import lcm
    seeds = [101, 211, 307, 401, 503]
    data = stats.align(_synthetic_runs(CUB_SIZES, seeds, ACCURACY, np.random.default_rng(0)))
    effects = [(("R_prime", 1), ("G_prime", -1))]
    ticks, unit = study._exact_draws(data, effects, 2000, 20270116)
    assert unit == Fraction(100, 5 * len(CUB_SIZES) * lcm(*CUB_SIZES))
    floats = stats.bootstrap(data, [("R_prime", "G_prime")], n_boot=2000,
                             rng_seed=20270116)[("R_prime", "G_prime")]["seeds_resampled"]
    # Float64 draws cannot be snapped onto this grid, but they agree with the exact draws.
    assert np.max(np.abs(floats / float(unit) - np.rint(floats / float(unit)))) > 1e-5
    assert np.max(np.abs(ticks[0] * float(unit) - floats)) < 1e-9


def test_exact_draws_match_grid_rounding_on_small_lcm():
    seeds = [3, 4, 6, 9, 11]
    sizes = [33] * 67 + [34] * 33
    data = stats.align(_synthetic_runs(sizes, seeds, ACCURACY, np.random.default_rng(1)))
    pairs = [("R_prime", "G_prime"), ("R", "G")]
    effects = [(("R_prime", 1), ("G_prime", -1)), (("R_prime", 1), ("G_prime", -1), ("R", -1), ("G", 1))]
    ticks, unit = study._exact_draws(data, effects, 4000, 20270115)
    draws = stats.bootstrap(data, pairs, n_boot=4000, rng_seed=20270115)
    d1, d0 = (draws[p]["seeds_resampled"] for p in pairs)
    for exact, approximate in zip(ticks, (d1, d1 - d0), strict=True):
        np.testing.assert_array_equal(exact, np.rint(approximate / float(unit)).astype(np.int64))
