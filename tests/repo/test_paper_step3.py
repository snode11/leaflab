"""Small returned matrices with known class-weighted scores and nontrivial flips."""
from fractions import Fraction
import json
from pathlib import Path
from statistics import mean

import numpy as np
import pytest

from experiments.ravd import single_stats
from tools import paper_step3 as step3
from tools import paper_tables as paper
from tools import paper_tables_figures as figures


MAIN, CROP, G = "replay_region_rank_x25", "crop_replay_x25", "G_025"
RET, UNIFORM, TWIN = "control_region_ret_x25", "region_uniform_x25", "other_50"
SEEDS = (101, 211, 307, 401, 503)
CUB, CUB_B0, AIR, AIR_B0 = step3.MAIN_SETTINGS
MATRIX = {
    "main": (step3.MAIN_SETTINGS, (CROP, MAIN, TWIN)),
    "mechanism": ((CUB, AIR), (RET, "control_deletion_ce_x25")),
    "strong": ((CUB, AIR), (G, MAIN, CROP)),
    "weak_teacher": (("cub_vitb16_mnv3l", "aircraft_vitb16_mnv3l"), (G, MAIN, UNIFORM)),
    "ceiling": (("flowers_dinov2_effb0",), (G, MAIN)),
    "wall_clock": ((CUB, AIR), (G, UNIFORM)),
}


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def synthetic_return(root):
    summaries, runs, jobs, main_diffs = {}, [], [], {}
    labels = np.array([0, 0, 0, 1])
    for group, (settings, methods) in MATRIX.items():
        seeds = SEEDS[:3] if group in ("ceiling", "wall_clock") else SEEDS
        summaries[group] = {}
        for setting in settings:
            summaries[group][setting] = {}
            exact = {}
            for method in methods:
                scores = {}
                for i, seed in enumerate(seeds):
                    main_mask = [1, 1, 1, i % 2]
                    crop_mask = [1, 0, 0, 1]
                    if setting in (AIR, AIR_B0):
                        main_mask[1] = 0
                    if setting in (CUB_B0, AIR_B0):
                        crop_mask[1:3] = [1, 1]
                    if group == "strong":
                        main_mask, crop_mask = crop_mask, main_mask
                    masks = {CROP: crop_mask, MAIN: main_mask, TWIN: main_mask, G: [1, 1, 0, 0]}
                    mask = masks.get(method, [0, 1, 1, 1])
                    score = (Fraction(sum(mask[:3]), 3) + mask[3]) / 2
                    pred = np.where(mask, labels, 1 - labels)
                    probs = np.where(pred[:, None] == np.arange(2), 0.8, 0.2)
                    token = {"strong": "strong_", "wall_clock": "wall_"}.get(group, "")
                    name = f"{setting}_{token}{method}_s{seed}"
                    rel = Path("runs", "step3_" + group, name, "val_predictions_selected.npz")
                    path = root / step3.WORK / rel
                    path.parent.mkdir(parents=True)
                    np.savez(path, image_ids=list("abcd"), labels=labels, fused_probs=probs)
                    runs.append(dict(group=group, setting=setting, method=method, seed=seed,
                                     run=name, path=str(rel), macro_recall=float(score)))
                    jobs.append({"train_config": {"run_name": name, "seed": seed}})
                    scores[seed] = score
                exact[method] = scores
                summaries[group][setting][method] = {"by_seed": {s: float(v) for s, v in scores.items()},
                                                      "mean": float(mean(scores.values()))}
            if group == "main":
                point = mean(100 * (exact[MAIN][s] - exact[CROP][s]) for s in seeds)
                main_diffs[setting] = {"mean_pp_exact": str(point)}
    write_json(root / step3.PREREG, {"seeds": list(SEEDS), "jobs": jobs,
                                     "methods": {"main": {"name": MAIN}, "comparator": {"name": CROP}}})
    # Pair by IDs even when the inventory starts at the last job and seed.
    write_json(root / step3.RESULTS, {"runs": runs[::-1], "paired_differences_pp": main_diffs,
                                      "validation_macro_recall": summaries})


@pytest.fixture
def bundle(tmp_path):
    synthetic_return(tmp_path)
    return tmp_path


def test_registration_directions_metrics_and_shared_draws(bundle, monkeypatch):
    calls = []
    original = single_stats.resample_counts

    def counted(labels, n_seeds, n_boot, rng_seed, chunk):
        calls.append((n_seeds, n_boot, rng_seed))
        yield from original(labels, n_seeds, n_boot, rng_seed, chunk)

    monkeypatch.setattr(single_stats, "resample_counts", counted)
    report = step3.compute(bundle, n_boot=251)
    blocks = report["groups"]
    assert report["bootstrap"]["family_size"] == 1
    assert len(calls) == sum(len(settings) for settings in blocks.values())
    assert sorted(calls) == sorted((len(b["seed_ids"]), 251, single_stats.RNG_SEED)
                                   for settings in blocks.values() for b in settings.values())
    checks = report["checks"]
    jobs = json.loads((bundle / step3.PREREG).read_bytes())["jobs"]
    assert checks["registered_runs"] == checks["macro_recalls_matched"] == len(jobs)
    points = {CUB: "10/3", CUB_B0: "-30", AIR: "-40/3", AIR_B0: "-140/3"}
    assert checks["main_mean_pp_exact"] == {s: {"returned": p, "recomputed": p} for s, p in points.items()}

    pairs = {"main": {(MAIN, CROP), (TWIN, CROP)}, "mechanism": {(RET, MAIN), ("control_deletion_ce_x25", MAIN),
             (RET, CROP)}, "strong": {(MAIN, CROP), (G, CROP)}, "weak_teacher": {(MAIN, G), (UNIFORM, G)},
             "ceiling": {(MAIN, G)}, "wall_clock": {(UNIFORM, G)}}
    for group, settings in blocks.items():
        seeds = SEEDS[:3] if group in ("wall_clock", "ceiling") else SEEDS
        for b in settings.values():
            assert {(c["method"], c["comparator"]) for c in b["contrasts"]} == pairs[group]
            for c in b["contrasts"]:
                assert c["per_seed"]["seed_ids"] == list(seeds)
                assert c["n_seeds"] == len(seeds)
                assert c["positive_over_n"] == f"{c['positive_seeds']}/{len(seeds)}"

    def contrast(group, a, b):
        return next(c for c in blocks[group][CUB]["contrasts"] if (c["method"], c["comparator"]) == (a, b))

    c = contrast("main", MAIN, CROP)
    assert c["positive_over_n"] == "2/5"
    assert c["per_seed"]["macro_recall_pp"] == [float(Fraction(x, 3)) for x in (-50, 100, -50, 100, -50)]
    assert (c["correct_to_wrong"], c["wrong_to_correct"]) == (3, 10)
    assert c["flips"]["correct_to_wrong_total"] == [0, 3]
    assert c["flips"]["wrong_to_correct_total"] == [10, 0]
    assert contrast("mechanism", RET, MAIN)["point_estimate_pp_exact"] == "40/3"
    assert contrast("mechanism", RET, CROP)["point_estimate_pp_exact"] == "50/3"
    assert contrast("strong", MAIN, CROP)["point_estimate_pp_exact"] == "-10/3"
    assert blocks["mechanism"][CUB]["methods"][CROP]["prediction_paths"] == blocks["main"][CUB]["methods"][CROP]["prediction_paths"]

    baseline = blocks["main"][CUB]["methods"][CROP]
    assert baseline["mean_macro_recall"] == float(Fraction(2, 3))
    assert baseline["mean_top1"] == 0.5
    assert baseline["mean_nll"] == pytest.approx(-(np.log(.2) + np.log(.8)) / 2)
    # A subset computed with the frozen primitive must yield the same percentile interval.
    pred = {m: {s: single_stats.load_predictions(bundle / p) for s, p in
                blocks["main"][CUB]["methods"][m]["prediction_paths"].items()} for m in (MAIN, CROP)}
    sample = single_stats.align(pred, n_seeds=len(SEEDS))
    draws = single_stats.bootstrap(sample, [(MAIN, CROP)], n_boot=251, rng_seed=single_stats.RNG_SEED)
    expected = single_stats.percentile_interval(draws[MAIN, CROP]["seeds_resampled"], family_size=1)
    assert c["interval_pp"] == list(expected) == contrast("main", TWIN, CROP)["interval_pp"]
    assert c["interval_pp"] != c["fixed_models_interval_pp"]


def test_table_cells_and_plot_marks_represent_the_serialized_statistics(bundle, monkeypatch):
    path = bundle / step3.STATS_PATH
    write_json(path, step3.compute(bundle, n_boot=97))
    report = json.loads(path.read_bytes())
    blocks = report["groups"]
    main = step3.main_table(report)
    assert r"\caption{\pending{caption}}" in main
    assert r"other\_50 &" in main  # Unknown method ID retains its literal underscore in print.
    for i, setting in enumerate(step3.MAIN_SETTINGS):
        for c in blocks["main"][setting]["contrasts"]:
            name = step3.method_name(c["method"]).replace("_", r"\_")
            row = next(line for line in main.splitlines() if line.startswith(name + " &"))
            cell = row.split(" & ")[i + 1]
            a = blocks["main"][setting]["methods"][c["method"]]
            lo, hi = c["interval_pp"]
            assert f"{100 * a['mean_macro_recall']:.2f} / {100 * a['mean_top1']:.2f} / {a['mean_nll']:.3f}" in cell
            assert f"${c['point_estimate_pp']:+.2f}$ $[{lo:.2f}, {hi:.2f}]$" in cell
            assert f"{c['positive_over_n']}, {c['correct_to_wrong']} / {c['wrong_to_correct']}" in cell

    for groups in [("mechanism",), step3.OTHER_GROUPS]:
        body = step3.detail_table(report, groups, "details")
        for group in groups:
            for b in blocks[group].values():
                for c in b["contrasts"]:
                    a = b["methods"][c["method"]]
                    lo, hi = c["interval_pp"]
                    fields = [step3.method_name(c["method"]), step3.method_name(c["comparator"]),
                              f"{100 * a['mean_macro_recall']:.2f}", f"{100 * a['mean_top1']:.2f}",
                              f"{a['mean_nll']:.3f}", f"${c['point_estimate_pp']:+.2f}$ $[{lo:.2f}, {hi:.2f}]$",
                              c["positive_over_n"], str(c["correct_to_wrong"]), str(c["wrong_to_correct"])]
                    assert " & ".join(fields) + r" \\" in body
                    assert all(f"% Source: {p}\n" in body for p in a["prediction_paths"].values())
        assert all(f"% Source: {p}\n" in body for p in (step3.STATS_PATH, step3.PREREG, step3.RESULTS))
        assert r"\caption{\pending{caption}}" in body

    monkeypatch.setenv("MPLCONFIGDIR", str(bundle / "mpl-cache"))
    monkeypatch.setenv("MPL_IGNORE_SYSTEM_FONTS", "1")
    from matplotlib.collections import LineCollection, PathCollection
    from matplotlib.backends.backend_pdf import pdfRepr

    save = figures.save

    def check_marks(fig, dest, sources):
        expected_sources = {step3.STATS_PATH, step3.PREREG, step3.RESULTS}
        for setting, ax in zip((CUB, AIR), fig.axes, strict=True):
            segments = [line.get_segments()[0][:, 0].tolist() for line in ax.collections if isinstance(line, LineCollection)]
            dots = [line.get_offsets()[:, 0].tolist() for line in ax.collections if isinstance(line, PathCollection)]
            means = [line.get_xdata()[0] for line in ax.lines if line.get_marker() == "D"]
            expected = []
            for group in ("main", "mechanism"):
                b = blocks[group][setting]
                for c in b["contrasts"]:
                    if c["comparator"] == CROP:
                        expected.append(c)
                        for method in (c["method"], CROP):
                            expected_sources.update(map(Path, b["methods"][method]["prediction_paths"].values()))
            assert segments == [c["interval_pp"] for c in expected]
            assert dots == [c["per_seed"]["macro_recall_pp"] for c in expected]
            assert means == [c["point_estimate_pp"] for c in expected]
            assert [t.get_text() for t in ax.texts if t.get_text()[0].isdigit()] == [c["positive_over_n"] for c in expected]
        assert set(sources) == expected_sources
        save(fig, dest, sources)
        raw = dest.read_bytes()
        metadata = "\n".join(f"Source: {p.as_posix()}" for p in sources)
        assert b"/Subject " + pdfRepr(metadata) in raw
        assert b"/MediaBox [ 0 0 237.6 " in raw and b"/FontFile2" in raw and b"/Subtype /Image" not in raw

    monkeypatch.setattr(figures, "save", check_marks)
    figures.step3_plot(report, bundle / "diffs.pdf")


@pytest.mark.parametrize(("change", "diagnostic"), [("run", "macro_recall"), ("summary", "macro_recall"),
                         ("fraction", "mean_pp_exact"), ("missing", "missing registered"), ("path", "validation run")])
def test_failed_checks_prevent_bootstrap_and_publication(bundle, change, diagnostic, capsys, monkeypatch):
    path = bundle / step3.RESULTS
    results = json.loads(path.read_bytes())
    row = results["runs"][0]
    if change == "run":
        row["macro_recall"] = float(np.nextafter(row["macro_recall"], 0))
    elif change == "summary":
        entry = results["validation_macro_recall"][row["group"]][row["setting"]][row["method"]]["by_seed"]
        entry[str(row["seed"])] = float(np.nextafter(row["macro_recall"], 0))
    elif change == "fraction":
        # Both exact fractions serialize to the same float.
        exact = Fraction(results["paired_differences_pp"][AIR_B0]["mean_pp_exact"])
        close = exact + Fraction(1, 10**30)
        assert float(close) == float(exact)
        results["paired_differences_pp"][AIR_B0]["mean_pp_exact"] = str(close)
    elif change == "missing":
        results["runs"].pop()
    else:
        row["path"] = row["path"].replace("val_predictions_selected", "test_predictions_selected")
    write_json(path, results)
    monkeypatch.setattr(single_stats, "bootstrap", lambda *args, **kwargs: pytest.fail("bootstrap before audit"))
    assert paper.main([], root=bundle) == 1
    assert diagnostic in capsys.readouterr().err
    for directory in (paper.TABLES, paper.FIGURES, paper.PRODUCTS):
        assert not (bundle / directory).exists()


def test_mechanism_must_align_to_the_main_photos_even_if_all_recalls_match(bundle):
    runs = json.loads((bundle / step3.RESULTS).read_bytes())["runs"]
    for row in runs:
        if row["group"] == "mechanism" and row["setting"] == CUB:
            path = bundle / step3.WORK / row["path"]
            pred = single_stats.load_predictions(path)
            # All controls still agree with each other and retain the same per-class recall.
            np.savez(path, image_ids=pred.image_ids[::-1], labels=pred.labels[::-1], fused_probs=pred.probs[::-1])
    with pytest.raises(ValueError, match="image IDs or their order differ"):
        step3.verify(bundle)
