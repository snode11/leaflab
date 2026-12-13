"""Checks for the Cars prior sensitivity gates using synthetic arrays only."""

from copy import deepcopy

import numpy as np
import pytest

from experiments.ravd import single_stats as stats
from tools.class_prior_cars_sensitivity import apply_family, check_full, exact_ties


def test_tail_equality_is_exact_even_when_float_screen_includes_non_ties():
    labels = np.array([0, 1, 0])
    a = np.array([[True, False, False]])
    data = stats.Dataset(("a", "b", "c"), labels, 2, (101,), {"A": a, "B": np.zeros_like(a)}, {})
    draws = stats.bootstrap(data, [("A", "B"), ("A", "A")], n_boot=520, rng_seed=17)
    # One of two class-0 images contributes. Zero or two copies tie,
    # while one copy gives the observed mean of 25 pp.
    x = draws["A", "B"]["seeds_resampled"]
    expected = int(np.count_nonzero((x == 0) | (x == 50)))
    assert 0 < expected < len(x)
    x[:] = 1e-12
    assert exact_ties(data, draws, 17) == {("A", "B"): expected, ("A", "A"): 520}


def test_only_extreme_count_has_a_tie_budget():
    ref = {
        "dataset": "cars",
        "left": "A",
        "right": "B",
        "mean_pp": 1.0,
        "winning_seeds": 1,
        "seed_ids": [101],
        "per_seed_pp": {"101": 1.0},
        "ci95_pp": [0.1, 1.9],
        "ci90_pp": [0.2, 1.8],
        "decision": "difference",
        "p_two_sided": 5 / 20001,
        "q_bh": 10 / 20001,
    }
    official = {"statistics": {"n_boot": 20000}, "primary": [ref], "secondary": []}
    row = {**deepcopy(ref), "ties": 1, "p_two_sided": 6 / 20001}
    full = {"primary": [row], "secondary": []}
    assert check_full(full, official)[0]["extreme_difference"] == 1
    row["p_two_sided"] = 7 / 20001
    with pytest.raises(ValueError, match="full reproduction mismatch"):
        check_full(full, official)
    row["p_two_sided"] = ref["p_two_sided"]
    row["ci90_pp"][0] = np.nextafter(0.2, 1.0)
    with pytest.raises(ValueError, match="full reproduction mismatch"):
        check_full(full, official)


def test_filtered_family_uses_four_unchanged_p_values_and_strict_equivalence_bounds():
    def row(ds, p):
        return {"dataset": ds, "left": "A", "right": "B", "p_two_sided": p, "ci90_pp": [-0.5, 0.2]}

    official = {"primary": [row(ds, 0.8) for ds in ("cub", "aircraft", "cars") for _ in range(2)]}
    before = deepcopy(official)
    cohort = {"primary": [row("cars", 0.005), row("cars", 0.4)]}
    apply_family({"equivalence_bounds_pp": [-0.5, 0.5]}, official, cohort)
    assert official == before
    assert [r["p_two_sided"] for r in cohort["bh_family"]] == [0.8] * 4 + [0.005, 0.4]
    assert cohort["primary"][0]["q_bh"] == pytest.approx(0.03)
    assert [r["decision"] for r in cohort["primary"]] == ["difference", "unresolved"]
