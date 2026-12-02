from __future__ import annotations

from itertools import product

import numpy as np
import pytest

from experiments.ravd import stats


def test_metrics_count_only_supported_classes_in_macro_recall():
    y = [0, 0, 0, 0, 1, 1, 3]
    pred = [0, 0, 0, 2, 1, 0, 2]
    assert stats.macro_recall(y, pred, 5) == pytest.approx((3/4 + 1/2 + 0) / 3)
    assert stats.accuracy(y, pred) == pytest.approx(4/7)
    expected = [[3, 0, 1, 0, 0], [1, 1, 0, 0, 0], [0, 0, 0, 0, 0],
                [0, 0, 1, 0, 0], [0, 0, 0, 0, 0]]
    np.testing.assert_array_equal(stats.confusion_matrix(y, pred, 5), expected)


def test_nll_validates_and_then_floors_only_the_true_probability():
    probs = [[0, 1], [0.75, 0.25], [0.4, 0.6000008], [1e-15, 1 - 1e-15]]
    expected = -np.mean(np.log([1e-12, 0.25, 0.6000008, 1e-12]))
    assert stats.nll([0, 1, 1, 0], probs) == pytest.approx(expected, abs=1e-14, rel=0)


@pytest.mark.parametrize("row", [
    [1, np.nan], [1, np.inf], [1.01, -0.01], [1 + 1e-8, 0], [0.3, 0.699998], [0, 0],
])
def test_nll_rejects_invalid_rows_including_unchosen_entries(row):
    with pytest.raises(ValueError):
        stats.nll([0], [row])


@pytest.mark.parametrize("operation", [
    lambda: stats.accuracy([0, 1], [0]),
    lambda: stats.confusion_matrix([0], [-1], 2),
    lambda: stats.macro_recall([2], [0], 2),
    lambda: stats.macro_recall([], [], 2),
    lambda: stats.paired_flips([0], [0.5], [0]),
    lambda: stats.nll([2], [[0.5, 0.5]]),
])
def test_metrics_reject_invalid_or_misaligned_labels(operation):
    with pytest.raises(ValueError):
        operation()


def test_paired_flips_count_photographs_in_the_specified_order():
    flips = stats.paired_flips([0] * 10, [0, 0, 0, 1, 1, 0, 1, 1, 1, 1],
                               [1, 1, 1, 0, 0, 0, 1, 1, 1, 1])
    assert flips == (3, 2, 1, 4)


def _predictions_for_flips(y, d, num_classes):
    wrong = (y + 1) % num_classes
    return np.where(d > 0, y, wrong), np.where(d < 0, y, wrong)


def test_development_se_counts_singletons_and_uses_sample_variance():
    y = np.array([4, 0, 0, 2, 0, 0])
    a, b = _predictions_for_flips(y, np.array([-1, 1, 0, 1, -1, 1]), 5)
    result = stats.macro_recall_diff_se(y, a, b, 5)
    delta, se = result
    assert delta == pytest.approx((1/4 + 1 - 1) / 3)
    assert se == pytest.approx(np.sqrt((11/12) / 4) / 3)
    assert result.singleton_classes == (2, 4)
    assert stats.macro_recall_diff_se(y, b, a, 5) == pytest.approx((-delta, se))


def test_development_se_matches_exhaustive_stratified_sampling():
    # The observed strata have the sample variances of the two generating
    # populations, 1/2 and 1/4. Enumerate every equiprobable ordered sample.
    y = np.array([0] * 5 + [2] * 4)
    a, b = _predictions_for_flips(y, np.array([-1, 0, 0, 0, 1, 0, 0, 0, 1]), 3)
    result = stats.macro_recall_diff_se(y, a, b, 3)
    first = np.array([sum(draw) / 5 for draw in product((-1, 0, 0, 1), repeat=5)])
    second = np.array([sum(draw) / 4 for draw in product((0, 1), repeat=4)])
    sampling_distribution = (first[:, None] + second[None, :]) / 2
    assert result[1] == pytest.approx(sampling_distribution.std(ddof=0), rel=0.10)
    assert result.singleton_classes == ()


def test_config_choice_uses_first_eligible_candidate_and_strict_threshold():
    means = {"best": 1, "middle": 0.875, "simple": 0.75, "complex": 0.9375}
    order = ["simple", "middle", "best", "complex"]
    assert stats.simpler_config_choice(means, 0.5, order) == "simple"
    assert stats.simpler_config_choice(means, 0.25, order) == "middle"
    assert stats.simpler_config_choice(means, 0.125, order) == "best"
    assert stats.simpler_config_choice(means, {"simple": 0.1, "middle": 0.2}, order) == "middle"
    assert stats.simpler_config_choice({"b": 1, "a": 1}, 0, ["a", "b"]) == "a"
    with pytest.raises(ValueError):
        stats.simpler_config_choice(means, {}, order)


def _direct_contrast(y, a, b, rows):
    differences = []
    for label in np.unique(y):
        sampled = rows[y[rows] == label]
        differences.append((a[sampled] == label).mean() - (b[sampled] == label).mean())
    return 100 * np.mean(differences)


@pytest.mark.parametrize("resample_seeds", [False, True])
@pytest.mark.parametrize("clustered", [False, True])
def test_bootstrap_contrasts_replay_actual_shared_draws(monkeypatch, clustered, resample_seeds):
    y = np.array([2, 0, 2, 4, 0, 0, 2, 4, 4, 4, 2, 0, 2])
    clusters = np.array(["x", "a", "x", "k", "a", "a", "v", "l", "l", "m", "w", "b", "w"])
    seed_ids = (17, 29, 43, 61, 83)
    rng = np.random.default_rng(721)
    preds = {}
    for method, chance in [("a", 0.55), ("b", 0.65), ("c", 0.4)]:
        ids = reversed(seed_ids) if method == "b" else seed_ids
        preds[method] = {s: np.where(rng.random(len(y)) < chance, y, (y + 1) % 5) for s in ids}
    pairs = [("b", "a"), ("c", "b"), ("c", "a"), ("a", "b")]
    actual_draws = []
    draw_indices = stats._draw_indices

    def capture(*args):
        seeds, photos = draw_indices(*args)
        actual_draws.append((seeds.copy(), [rows.copy() for rows in photos]))
        return seeds, photos

    monkeypatch.setattr(stats, "_draw_indices", capture)
    repeats = 31
    args = (y, preds, pairs, 5, repeats, 973, clusters if clustered else None, resample_seeds)
    results = stats.paired_bootstrap(*args)
    monkeypatch.setattr(stats, "_draw_indices", draw_indices)
    replay = stats.paired_bootstrap(*args)
    assert len(actual_draws) == repeats
    saw_repeated_seed = saw_repeated_photo = saw_variable_size = False
    for iteration, (positions, photos) in enumerate(actual_draws):
        assert len(positions) == len(seed_ids)
        assert np.all((0 <= positions) & (positions < len(seed_ids)))
        if not resample_seeds:
            np.testing.assert_array_equal(positions, np.arange(len(seed_ids)))
        saw_repeated_seed |= len(set(positions)) < len(seed_ids)
        assert len(photos) == len(np.unique(y))
        for label, draw in zip(np.unique(y), photos):
            assert (y[draw] == label).all()
            original = np.flatnonzero(y == label)
            counts = np.bincount(draw, minlength=len(y))
            saw_repeated_photo |= bool(np.any(counts > 1))
            if clustered:
                cluster_draw_count = 0
                for key in np.unique(clusters[original]):
                    multiplicities = counts[clusters == key]
                    assert (multiplicities == multiplicities[0]).all()
                    cluster_draw_count += multiplicities[0]
                assert cluster_draw_count == len(set(clusters[original]))
                saw_variable_size |= len(draw) != len(original)
            else:
                assert len(draw) == len(original)
        rows = np.concatenate(photos)
        for a, b in pairs:
            expected = [_direct_contrast(y, preds[a][seed_ids[s]], preds[b][seed_ids[s]], rows)
                        for s in positions]
            assert results[a, b]["distribution"][iteration] == pytest.approx(np.mean(expected),
                                                                             abs=1e-12, rel=0)
    assert saw_repeated_photo
    assert saw_repeated_seed == resample_seeds
    assert saw_variable_size == clustered
    for (a, b), result in results.items():
        assert result["seed_ids"] == seed_ids
        original = [_direct_contrast(y, preds[a][s], preds[b][s], np.arange(len(y))) for s in seed_ids]
        np.testing.assert_allclose(result["per_seed_diffs"], original, atol=1e-12, rtol=0)
        assert result["point_estimate"] == pytest.approx(np.mean(original), abs=1e-12, rel=0)
        assert result["interval_95"] == pytest.approx(np.percentile(result["distribution"], [2.5, 97.5]))
        assert result["n_boot"] == repeats and result["rng_seed"] == 973
        assert result["resample_seeds"] is resample_seeds
        assert result["resampling_unit"] == ("cluster" if clustered else "photo")
        for key in result:
            np.testing.assert_array_equal(replay[a, b][key], result[key])


def test_identical_and_separated_predictions_have_exact_tail_probabilities():
    y = np.array([0, 0, 1, 2])
    preds = {"a": [y] * 5, "copy": np.tile(y, (5, 1)), "b": [(y + 1) % 3] * 5}
    pairs = [("a", "copy"), ("a", "b"), ("b", "a")]
    result = stats.paired_bootstrap(y, preds, pairs, 4, 127, 19)
    for pair, difference, p in zip(pairs, [0, 100, -100], [1, 1/128, 1]):
        assert result[pair]["point_estimate"] == difference
        np.testing.assert_array_equal(result[pair]["distribution"], np.full(127, difference))
        assert result[pair]["p_value"] == p


def test_reproducible_mixed_tail_includes_ties_and_fixed_seeds_remove_seed_variation():
    y = np.array([0])
    preds = {"a": [[0], [0], [1], [1], [1]], "b": [[1], [1], [1], [0], [0]]}
    args = (y, preds, [("a", "b")], 2, 199, 97)
    first = stats.paired_bootstrap(*args)["a", "b"]
    second = stats.paired_bootstrap(*args)["a", "b"]
    draws = first["distribution"]
    assert np.any(draws > 0) and np.any(draws < 0) and np.any(draws == 0)
    assert first["p_value"] == (1 + sum(draws <= 0)) / 200
    for key in first:
        np.testing.assert_array_equal(first[key], second[key])
    fixed = stats.paired_bootstrap(*args, resample_seeds=False)["a", "b"]
    np.testing.assert_array_equal(fixed["distribution"], np.zeros(199))
    assert fixed["interval_95"] == (0, 0)


@pytest.mark.parametrize("runs, clusters, error", [
    ({"a": {0: [0, 1]}, "b": {1: [0, 1]}}, None, "seed IDs"),
    ({"a": [[0, 1]], "b": [[0]]}, None, "per photograph"),
    ({"a": [[0, 1]], "b": [[1, 0]]}, [4, 4], "single true class"),
    ({"a": [[0, 1]], "b": [[1, 0]]}, [np.nan, 2], "finite"),
    ({"a": [[0, 1]], "b": [[1, 0]]}, [1], "per photograph"),
])
def test_bootstrap_rejects_unpaired_inputs(runs, clusters, error):
    with pytest.raises(ValueError, match=error):
        stats.paired_bootstrap([0, 1], runs, [("a", "b")], 2, 3, 0, clusters)


def test_manifest_ungrouped_photos_draw_as_distinct_singletons():
    y = [0, 1, 0, 0, 1, 0]
    preds = {"a": [y], "b": [[1, 1, 0, 1, 0, 0]]}
    pair = ("a", "b")
    args = (y, preds, [pair], 2, 63, 29)
    manifest = [None, None, "duplicate", "duplicate", None, None]
    explicit = ["p0", "p1", "duplicate", "duplicate", "p4", "p5"]
    original = stats.paired_bootstrap(*args, clusters=manifest)[pair]
    reference = stats.paired_bootstrap(*args, clusters=explicit)[pair]
    np.testing.assert_array_equal(original["distribution"], reference["distribution"])
    assert np.unique(original["distribution"]).size > 1


def test_holm_textbook_step_down_and_rank_specific_percentiles():
    pvalues = {"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.005}
    result = stats.holm(pvalues)
    expected = {"d": (0.02, True, 1, 4), "a": (0.03, True, 2, 3),
                "c": (0.06, False, 3, 2), "b": (0.06, False, 4, 1)}
    draws = np.array([-9.0, -1, 4, 12])
    boot = {"d": draws, "a": {"distribution": draws}, "c": draws, "b": draws}
    bounds = stats.holm_lower_bounds(boot, result)
    for key, (adjusted, reject, rank, remaining) in expected.items():
        assert result[key]["adjusted_p"] == pytest.approx(adjusted)
        assert result[key]["reject"] is reject
        assert result[key]["rank"] == rank
        assert result[key]["level"] == pytest.approx(0.05 / remaining)
        assert bounds[key]["lower"] == pytest.approx(-9 + 8 * 3 * 0.05 / remaining)


def test_holm_ties_follow_registration_order_and_adjusted_p_is_capped():
    result = stats.holm({"z": 0.7, "a": 0.7})
    assert result["z"]["rank"] == 1 and result["a"]["rank"] == 2
    assert result["z"]["adjusted_p"] == result["a"]["adjusted_p"] == 1


def test_tost_uses_central_percentiles_and_closed_margins():
    draws = np.arange(-50, 51) / 100
    result = stats.tost(draws)
    assert result["interval"] == pytest.approx((-0.45, 0.45))
    assert result["equivalent"]
    endpoints = [-0.5] * 50 + [0.5] * 50
    assert stats.tost(endpoints)["equivalent"]
    assert not stats.tost(endpoints, margin=np.nextafter(0.5, 0))["equivalent"]
    assert stats.tost(draws, margin=0.25, alpha=0.25)["interval"] == pytest.approx((-0.25, 0.25))
    assert not stats.tost([-0.51, -0.51])["equivalent"]
    assert not stats.tost([0.51, 0.51])["equivalent"]


def _formal_result(diffs, draws):
    pair = ("a", "b")
    draws = np.asarray(draws)
    entry = {"point_estimate": np.mean(diffs), "distribution": draws}
    p = (1 + np.count_nonzero(draws <= 0)) / (len(draws) + 1)
    tests = stats.holm({pair: p, "other1": 1, "other2": 1, "other3": 1})
    boot = {key: draws for key in tests}
    bound = stats.holm_lower_bounds(boot, tests)[pair]
    return stats.classify(entry, diffs, bound, stats.tost(draws))


@pytest.mark.parametrize("diffs, support, labels", [
    ([0.875, 0.625, 0.5, 0.5, 0], [0.125, 1], ["superiority"]),
    ([1, 1, 1, -0.25, -0.25], [0.125, 1], ["inconclusive"]),
    ([0.375] * 5, [0.125, 0.75], ["small_improvement"]),
    ([0.25] * 5, [0.125, 0.375], ["small_improvement", "equivalent"]),
    ([0] * 5, [-0.5, 0.5], ["equivalent"]),
    ([-0.75] * 5, [-1, -0.625], ["worse"]),
    ([-0.25] * 5, [-0.375, -0.125], ["worse", "equivalent"]),
    ([0.5] * 5, [-1, 1], ["inconclusive"]),
    ([0.5] * 5, [0, 1], ["inconclusive"]),
    ([-0.5] * 5, [-1, 0], ["inconclusive"]),
])
def test_classification_labels_and_evidence(diffs, support, labels):
    draws = np.repeat(support, 100)
    report = _formal_result(diffs, draws)
    assert report["labels"] == labels
    assert report["mean_diff"] == pytest.approx(np.mean(diffs))
    assert report["per_seed_diffs"] == tuple(diffs)
    assert report["n_positive"] == sum(d > 0 for d in diffs)
    assert report["n_seeds"] == 5
    assert report["mean_threshold"] == 0.5 and report["required_positive"] == 4
    assert report["holm"]["lower"] == support[0] and report["holm"]["upper"] == support[1]
    assert report["holm"]["level"] == 0.05 / 4
    assert report["tost"]["interval"] == tuple(support)
    assert report["tost"]["margin"] == 0.5 and report["tost"]["alpha"] == 0.05


def test_small_improvement_requires_holm_rejection_with_a_positive_lower_bound():
    report = _formal_result([0.25] * 5, [0.25] * 19)
    assert report["mean_diff"] == report["holm"]["lower"] == 0.25
    assert report["holm_reject"] is False
    assert report["labels"] == ["equivalent"]


def test_worse_uses_upper_bound_at_symmetric_holm_level():
    draws = np.array([-2] * 96 + [1] * 5)
    assert np.quantile(draws, 0.95) < 0
    report = _formal_result([-1] * 5, draws)
    assert report["holm"]["upper"] == 1
    assert report["labels"] == ["inconclusive"]


def test_formal_decision_requires_five_paired_differences_and_matching_point():
    bound = {"lower": 0.1, "level": 0.01, "reject": False}
    entry = {"point_estimate": 1, "distribution": [1, 1]}
    equivalence = stats.tost(entry["distribution"])
    with pytest.raises(ValueError, match="five"):
        stats.classify(entry, [1] * 3, bound, equivalence)
    with pytest.raises(ValueError, match="mean"):
        stats.classify(entry, [2] * 5, bound, equivalence)
    entry["per_seed_diffs"] = [3, 2, 0, 0, 0]
    with pytest.raises(ValueError, match="seed order"):
        stats.classify(entry, [1] * 5, bound, equivalence)


@pytest.mark.parametrize("decision", [
    {},
    {"reject": None},
    {"reject": 0},
    {"reject": 1},
    {"reject": "False"},
    {"reject": np.bool_(True)},
])
def test_classify_requires_a_boolean_holm_reject(decision):
    entry = {"point_estimate": 0.25, "distribution": [0.25] * 19}
    bound = {"lower": 0.25, "level": 0.0125, **decision}
    with pytest.raises(ValueError, match="reject"):
        stats.classify(entry, [0.25] * 5, bound, stats.tost(entry["distribution"]))


def test_exactly_cancelling_class_rates_stay_zero_through_the_formal_decision():
    # The class rates contribute 1/2, -1/3 and -1/6. One cluster per class
    # and identical training runs make that cancellation hold in every draw.
    y = np.repeat([0, 1, 2], [2, 3, 6])
    d = np.array([1, 0, -1, 0, 0, -1, 0, 0, 0, 0, 0])
    a, b = _predictions_for_flips(y, d, 3)
    assert stats.macro_recall(y, a, 3) == stats.macro_recall(y, b, 3)
    assert stats.macro_recall_diff_se(y, a, b, 3)[0] == 0
    pair = ("a", "b")
    boot = stats.paired_bootstrap(y, {"a": [a] * 5, "b": [b] * 5}, [pair], 3, 99, 3, clusters=y)
    entry = boot[pair]
    assert entry["point_estimate"] == 0 and entry["p_value"] == 1
    np.testing.assert_array_equal(entry["distribution"], np.zeros(99))
    bound = stats.holm_lower_bounds(boot, stats.holm({pair: entry["p_value"]}))[pair]
    report = stats.classify(entry, entry["per_seed_diffs"], bound, stats.tost(entry["distribution"]))
    assert report["n_positive"] == 0 and report["labels"] == ["equivalent"]


@pytest.mark.parametrize("repeats, reject, labels", [
    (19, False, ["inconclusive"]),
    (199, True, ["superiority"]),
])
def test_formal_family_preserves_exact_half_pp_and_reports_holm_separately(repeats, reject, labels):
    y = np.zeros(440, dtype=int)
    b = np.ones((5, len(y)), dtype=int)
    a = b.copy()
    for row, correct in zip(a, [1, 1, 3, 3, 3]):
        row[:correct] = 0
    preds = {"a": a, "b": b, "copy": b}
    pair = ("a", "b")
    pairs = [pair, ("a", "copy"), ("b", "a"), ("b", "copy")]
    boot = stats.paired_bootstrap(y, preds, pairs, 2, repeats, 17, clusters=y)
    entry = boot[pair]
    assert entry["point_estimate"] == 0.5  # 100 * 11 / (5 * 440)
    tests = stats.holm({key: value["p_value"] for key, value in boot.items()})
    bound = stats.holm_lower_bounds(boot, tests)[pair]
    assert bound["lower"] > 0 and bound["reject"] is reject
    assert bound["adjusted_p"] == 4 / (repeats + 1)
    report = stats.classify(entry, entry["per_seed_diffs"], bound, stats.tost(entry["distribution"]))
    assert report["mean_diff"] == 0.5
    assert report["n_positive"] == 5
    for key, value in bound.items():
        assert report["holm"][key] == value
    assert report["holm_reject"] is reject
    assert report["tost"]["equivalent"] is False
    assert report["labels"] == labels
