from __future__ import annotations

from fractions import Fraction
import json

import numpy as np
import pytest

from experiments.ravd import single_stats, stats


SEEDS = (101, 211, 307, 401, 503)


def _probs(labels, correct, num_classes):
    """Valid probability rows whose argmax is the label where correct, else the next class."""
    labels = np.asarray(labels)
    pred = np.where(correct, labels, (labels + 1) % num_classes)
    probs = np.full((len(labels), num_classes), 0.2 / (num_classes - 1))
    probs[np.arange(len(labels)), pred] = 0.8
    return probs


def _run(labels, correct, num_classes, ids=None):
    labels = np.asarray(labels, dtype=np.int64)
    ids = np.asarray([f"img-{i:03d}" for i in range(len(labels))] if ids is None else ids)
    return single_stats.Predictions(ids, labels, _probs(labels, correct, num_classes))


def _method(labels, correct_by_seed, num_classes=4):
    return {seed: _run(labels, correct, num_classes) for seed, correct in zip(SEEDS, correct_by_seed)}


def _random_method(labels, chance, rng, num_classes=4):
    return _method(labels, [rng.random(len(labels)) < chance for _ in SEEDS], num_classes)


LABELS = np.array([0] * 3 + [1] * 4 + [2] * 5 + [3] * 6)
rng0 = np.random.default_rng(0)
LABELS = LABELS[rng0.permutation(len(LABELS))]  # classes interleaved in file order


def test_point_estimate_equals_the_known_macro_recall_difference():
    base = [np.zeros(len(LABELS), dtype=bool) for _ in SEEDS]
    better = []
    for k, seed_correct in enumerate(base):
        row = seed_correct.copy()
        cls = k % 4
        row[np.flatnonzero(LABELS == cls)[0]] = True  # one extra correct photo in class cls
        better.append(row)
    data = single_stats.align({"a": _method(LABELS, better), "b": _method(LABELS, base)})
    sizes = {0: 3, 1: 4, 2: 5, 3: 6}
    expected_by_seed = [Fraction(100, 4 * sizes[k % 4]) for k in range(5)]
    expected = sum(expected_by_seed) / 5
    report, _ = single_stats.analyze({"cub": {"a": _method(LABELS, better), "b": _method(LABELS, base)},
                                      "air": {"a": _method(LABELS, better), "b": _method(LABELS, base)}},
                                     [("cub", "a", "b"), ("air", "a", "b")], n_boot=200)
    row = report["h1"]["contrasts"][0]
    assert row["point_estimate_pp_exact"] == str(expected)
    assert row["per_seed"]["macro_recall_pp"] == [float(v) for v in expected_by_seed]
    assert row["per_seed"]["top1_pp"] == pytest.approx([100 / len(LABELS)] * 5)
    for seed in SEEDS:
        y, pred = LABELS, better[SEEDS.index(seed)]
        assert float(data.metrics["a"][seed].macro_recall) == pytest.approx(
            stats.macro_recall(y, np.where(pred, y, (y + 1) % 4), 4), abs=1e-15)


def test_every_replicate_equals_the_difference_when_it_does_not_depend_on_the_draw():
    a = _method(LABELS, [np.ones(len(LABELS), bool)] * 5)
    b = _method(LABELS, [np.zeros(len(LABELS), bool)] * 5)
    data = single_stats.align({"a": a, "b": b})
    draws = single_stats.bootstrap(data, [("a", "b")], n_boot=300, rng_seed=7)[("a", "b")]
    np.testing.assert_allclose(draws["seeds_resampled"], 100, rtol=0, atol=1e-12)
    np.testing.assert_allclose(draws["fixed_models"], 100, rtol=0, atol=1e-12)


def test_top1_nll_and_flip_counts_are_reported_per_seed():
    rng = np.random.default_rng(3)
    a, b = _random_method(LABELS, 0.6, rng), _random_method(LABELS, 0.5, rng)
    data = single_stats.align({"a": a, "b": b})
    flips = single_stats.flip_counts(data, "a", "b")
    assert flips["classes"] == [0, 1, 2, 3]
    for i, seed in enumerate(SEEDS):
        ca, cb = data.correct["a"][i], data.correct["b"][i]
        for k in range(4):
            in_class = LABELS == k
            assert flips["correct_to_wrong"][i][k] == int((cb & ~ca & in_class).sum())
            assert flips["wrong_to_correct"][i][k] == int((~cb & ca & in_class).sum())
        assert data.metrics["a"][seed].top1 == stats.accuracy(LABELS, a[seed].probs.argmax(1))
        assert data.metrics["a"][seed].nll == stats.nll(LABELS, a[seed].probs)
    total = np.array(flips["wrong_to_correct"]).sum(0) - np.array(flips["correct_to_wrong"]).sum(0)
    assert flips["wrong_to_correct_total"] == np.array(flips["wrong_to_correct"]).sum(0).tolist()
    assert total.sum() == (data.correct["a"].sum() - data.correct["b"].sum())


def test_stratified_draws_keep_every_class_size_and_seed_count():
    sizes = np.bincount(LABELS)
    n = 0
    for seed_counts, photo_counts in single_stats.resample_counts(LABELS, 5, 1234, 11, chunk=100):
        n += len(seed_counts)
        assert (seed_counts.sum(axis=1) == 5).all()
        for k, size in enumerate(sizes):
            assert (photo_counts[:, LABELS == k].sum(axis=1) == size).all()
        assert photo_counts.min() >= 0
    assert n == 1234


def test_draws_are_reproducible_and_independent_of_chunk_size():
    def collect(chunk, seed=11):
        blocks = list(single_stats.resample_counts(LABELS, 5, 777, seed, chunk=chunk))
        return np.concatenate([b[0] for b in blocks]), np.concatenate([b[1] for b in blocks])

    first, second, other = collect(100), collect(777), collect(64, seed=12)
    for x, y in zip(first, second):
        np.testing.assert_array_equal(x, y)
    assert not np.array_equal(first[1], other[1])


def test_all_contrasts_and_both_interval_kinds_share_the_same_draws():
    rng = np.random.default_rng(5)
    runs = {m: _random_method(LABELS, p, rng) for m, p in (("a", 0.7), ("b", 0.5), ("c", 0.4))}
    data = single_stats.align(runs)
    pairs = [("a", "b"), ("b", "c"), ("a", "c")]
    draws = single_stats.bootstrap(data, pairs, n_boot=500, rng_seed=21, chunk=128)
    for kind in ("seeds_resampled", "fixed_models"):
        np.testing.assert_allclose(draws[("a", "c")][kind],
                                   draws[("a", "b")][kind] + draws[("b", "c")][kind], rtol=0, atol=1e-9)
    alone = single_stats.bootstrap(single_stats.align({"a": runs["a"], "b": runs["b"]}),
                                   [("a", "b")], n_boot=500, rng_seed=21, chunk=500)
    for kind in ("seeds_resampled", "fixed_models"):
        np.testing.assert_array_equal(alone[("a", "b")][kind], draws[("a", "b")][kind])
    assert not np.allclose(draws[("a", "b")]["seeds_resampled"], draws[("a", "b")]["fixed_models"])

    # With identical runs for every seed, seed resampling changes nothing and both
    # kinds must coincide, which holds only if they use the same photograph draws.
    same = {m: {s: runs[m][SEEDS[0]] for s in SEEDS} for m in ("a", "b")}
    fixed = single_stats.bootstrap(single_stats.align(same), [("a", "b")], n_boot=400, rng_seed=4)
    np.testing.assert_allclose(fixed[("a", "b")]["seeds_resampled"], fixed[("a", "b")]["fixed_models"],
                               rtol=0, atol=1e-9)
    assert np.std(fixed[("a", "b")]["fixed_models"]) > 0


def test_seed_resampling_pairs_the_same_seed_of_both_methods():
    # Seed i of a beats seed i of b by exactly one class-0 photo; any mismatched pairing would vary.
    base = [np.random.default_rng(s).random(len(LABELS)) < 0.5 for s in SEEDS]
    first0 = np.flatnonzero(LABELS == 0)[0]
    lifted = []
    for row in base:
        row = row.copy()
        row[first0] = False
        lifted.append(row)
    better = [row.copy() for row in lifted]
    for row in better:
        row[first0] = True
    data = single_stats.align({"a": _method(LABELS, better), "b": _method(LABELS, lifted)})
    draws = single_stats.bootstrap(data, [("a", "b")], n_boot=400, rng_seed=9)[("a", "b")]
    # Every replicate counts photo first0 a random number of times, so values vary only
    # through the photograph draw; the seed draw alone leaves them unchanged.
    np.testing.assert_allclose(draws["seeds_resampled"], draws["fixed_models"], rtol=0, atol=1e-9)


@pytest.mark.parametrize("family_size, tails", [(1, (0.025, 0.975)), (2, (0.0125, 0.9875)),
                                                (3, (0.05 / 6, 1 - 0.05 / 6))])
def test_bonferroni_quantile_levels(family_size, tails):
    assert single_stats.tail_probabilities(family_size) == pytest.approx(tails, abs=1e-15)
    draws = np.random.default_rng(1).normal(size=20_001)
    assert single_stats.percentile_interval(draws, family_size) == pytest.approx(
        tuple(np.quantile(draws, tails, method="linear")), abs=1e-12)


def test_h1_family_uses_the_97_5_percent_interval_and_secondary_the_95_percent_interval():
    rng = np.random.default_rng(8)
    runs = {m: _random_method(LABELS, p, rng) for m, p in (("main", 0.6), ("cstar", 0.5), ("mis", 0.45))}
    datasets = {"cub": runs, "aircraft": runs}
    report, draws = single_stats.analyze(
        datasets, [("cub", "main", "cstar"), ("aircraft", "main", "cstar")],
        secondary=[("cub", "main", "cstar")], n_boot=1000, rng_seed=2)
    h1 = report["h1"]["contrasts"][0]
    sec = report["secondary"][0]
    dist = draws[("cub", "main", "cstar")]
    assert h1["coverage"] == pytest.approx(0.975) and sec["coverage"] == pytest.approx(0.95)
    assert h1["interval_pp"] == list(np.quantile(dist["seeds_resampled"], [0.0125, 0.9875], method="linear"))
    assert sec["interval_pp"] == list(np.quantile(dist["seeds_resampled"], [0.025, 0.975], method="linear"))
    assert h1["fixed_models_interval_pp"] == list(
        np.quantile(dist["fixed_models"], [0.0125, 0.9875], method="linear"))
    assert h1["interval_pp"][0] <= sec["interval_pp"][0] <= sec["interval_pp"][1] <= h1["interval_pp"][1]


@pytest.mark.parametrize("point, lower, upper, outcome", [
    (Fraction(1, 2), 1e-9, 2.0, "meets_criterion"),
    (1.2, 0.1, 2.3, "meets_criterion"),
    (0.2, -0.1, 0.4999, "excludes_prespecified_gain"),
    (-1.0, -2.0, -0.5, "excludes_prespecified_gain"),
    (0.6, 0.0, 1.5, "undecided"),
    (0.3, -0.4, 0.5, "undecided"),
    (0.3, 0.05, 0.9, "not_met"),
    (0.6, 0.1, 0.5, "meets_criterion"),
])
def test_h1_outcome_rules_and_boundaries(point, lower, upper, outcome):
    result = single_stats.h1_outcome(point, lower, upper)
    assert result["outcome"] == outcome
    assert result["meets_criterion"] == (Fraction(point) >= Fraction(1, 2) and lower > 0)
    assert result["excludes_prespecified_gain"] == (upper < 0.5)
    assert result["undecided"] == (lower <= 0 and upper >= 0.5)


def _two_dataset_report(correct_main, correct_cstar, h2=(), n_boot=400):
    runs = {"main": _method(LABELS, correct_main), "cstar": _method(LABELS, correct_cstar),
            "mis": _method(LABELS, correct_cstar)}
    return single_stats.analyze({"cub": runs, "aircraft": runs},
                                [("cub", "main", "cstar"), ("aircraft", "main", "cstar")],
                                h2=h2, n_boot=n_boot, rng_seed=1)[0]


def test_h1_passes_when_both_contrasts_meet_and_gates_h2():
    report = _two_dataset_report([np.ones(len(LABELS), bool)] * 5, [np.zeros(len(LABELS), bool)] * 5,
                                 h2=[("cub", "main", "mis")])
    assert report["h1"]["verdict"] == "pass"
    assert [r["outcome"] for r in report["h1"]["contrasts"]] == ["meets_criterion"] * 2
    assert report["h2"]["tested"] is True
    assert report["h2"]["contrasts"][0]["lower_bound_positive"] is True
    assert report["h2"]["contrasts"][0]["coverage"] == pytest.approx(0.95)


def test_identical_methods_exclude_the_prespecified_gain_and_leave_h2_untested():
    rng = np.random.default_rng(13)
    same = [rng.random(len(LABELS)) < 0.5 for _ in SEEDS]
    report = _two_dataset_report(same, same, h2=[("cub", "main", "mis")])
    assert report["h1"]["verdict"] == "fail"
    assert [r["outcome"] for r in report["h1"]["contrasts"]] == ["excludes_prespecified_gain"] * 2
    assert report["h2"]["tested"] is False
    assert report["h2"]["contrasts"][0]["lower_bound_positive"] is None


def test_noisy_small_difference_is_undecided():
    labels = np.repeat(np.arange(4), 50)
    rng = np.random.default_rng(4)
    main = [rng.random(len(labels)) < 0.52 for _ in SEEDS]
    cstar = [rng.random(len(labels)) < 0.50 for _ in SEEDS]
    runs = {"main": _method(labels, main), "cstar": _method(labels, cstar)}
    report, _ = single_stats.analyze({"cub": runs, "aircraft": runs},
                                     [("cub", "main", "cstar"), ("aircraft", "main", "cstar")],
                                     n_boot=2000, rng_seed=1)
    row = report["h1"]["contrasts"][0]
    assert row["interval_pp"][0] <= 0 and row["interval_pp"][1] >= 0.5
    assert row["outcome"] == "undecided"
    assert report["h1"]["verdict"] == "fail"


def test_inconsistent_image_ids_labels_or_seeds_raise():
    rng = np.random.default_rng(2)
    good = _random_method(LABELS, 0.5, rng)
    swapped_ids = good[SEEDS[0]].image_ids.copy()
    swapped_ids[[0, 1]] = swapped_ids[[1, 0]]
    bad_ids = dict(good)
    bad_ids[SEEDS[2]] = good[SEEDS[2]]._replace(image_ids=swapped_ids)
    with pytest.raises(ValueError, match="image IDs"):
        single_stats.align({"a": good, "b": bad_ids})

    other_labels = LABELS.copy()
    other_labels[[0, 1]] = (other_labels[[0, 1]] + 1) % 4
    with pytest.raises(ValueError, match="labels"):
        single_stats.align({"a": good, "b": _method(other_labels, [np.ones(len(LABELS), bool)] * 5)})

    with pytest.raises(ValueError, match="seeds"):
        single_stats.align({"a": good, "b": {s + 1: run for s, run in good.items()}})
    with pytest.raises(ValueError, match="exactly 5 seeds"):
        single_stats.align({"a": {s: good[s] for s in SEEDS[:4]}})
    with pytest.raises(ValueError, match="duplicates"):
        dup = good[SEEDS[0]].image_ids.copy()
        dup[1] = dup[0]
        single_stats.align({"a": {s: run._replace(image_ids=dup) for s, run in good.items()}})


def test_h1_needs_two_contrasts_on_two_datasets():
    rng = np.random.default_rng(6)
    runs = {"a": _random_method(LABELS, 0.5, rng), "b": _random_method(LABELS, 0.5, rng)}
    with pytest.raises(ValueError, match="H1"):
        single_stats.analyze({"cub": runs}, [("cub", "a", "b")], n_boot=10)
    with pytest.raises(ValueError, match="H1"):
        single_stats.analyze({"cub": runs}, [("cub", "a", "b"), ("cub", "b", "a")], n_boot=10)


def test_command_line_reads_prediction_files_and_writes_the_report(tmp_path):
    rng = np.random.default_rng(10)
    spec = {"datasets": {}, "h1": [["cub", "main", "cstar"], ["aircraft", "main", "cstar"]],
            "h2": [["cub", "main", "mis"]]}
    for dataset in ("cub", "aircraft"):
        spec["datasets"][dataset] = {}
        for method, chance in (("main", 0.9), ("cstar", 0.3), ("mis", 0.3)):
            files = {}
            for seed in SEEDS:
                run = _run(LABELS, rng.random(len(LABELS)) < chance, 4)
                name = f"{dataset}/{method}_s{seed}/test_predictions_selected.npz"
                (tmp_path / name).parent.mkdir(parents=True)
                np.savez(tmp_path / name, image_ids=run.image_ids, labels=run.labels,
                         fused_probs=run.probs.astype(np.float32), s_over=np.zeros(1))
                files[str(seed)] = name
            spec["datasets"][dataset][method] = files
    (tmp_path / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    single_stats.main([str(tmp_path / "spec.json"), str(tmp_path / "out/report.json"),
                       "--distributions", str(tmp_path / "out/draws.npz")])
    report = json.loads((tmp_path / "out/report.json").read_text(encoding="utf-8"))
    assert report["settings"]["n_boot"] == single_stats.N_BOOT == 20_000
    assert report["settings"]["rng_seed"] == single_stats.RNG_SEED
    assert report["h1"]["verdict"] == "pass"
    assert report["h2"]["tested"] is True
    assert report["datasets"]["cub"]["seed_ids"] == list(SEEDS)
    with np.load(tmp_path / "out/draws.npz") as draws:
        assert draws["cub/main-vs-cstar/seeds_resampled"].shape == (20_000,)
        assert "aircraft/main-vs-cstar/fixed_models" in draws.files


def test_missing_prediction_arrays_raise(tmp_path):
    np.savez(tmp_path / "p.npz", image_ids=np.array(["a"]), labels=np.array([0]))
    with pytest.raises(ValueError, match="fused_probs"):
        single_stats.load_predictions(tmp_path / "p.npz")
