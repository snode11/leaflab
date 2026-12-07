"""All inputs are synthetic validation products under tmp_path."""
import json

import numpy as np
import pytest

from tools import paper_tables as paper
from tools import paper_tables_data as data
from tools import paper_step3 as step3
from tests.repo.test_paper_step3 import synthetic_return


def assert_pdf_sources(raw, paths):
    from matplotlib.backends.backend_pdf import pdfRepr

    # PDF literal strings escape parentheses and backslashes *after* UTF-16 encoding.
    expected = "\n".join(f"Source: {p.as_posix()}" for p in paths)
    assert b"/Subject " + pdfRepr(expected) in raw


def write_json(root, rel, content):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")


@pytest.fixture
def bundle(tmp_path):
    write_json(tmp_path, data.REPLICATION, {"settings": {"CUB x MNv3-S": {
        "methods": {"B_a1": {"mean_pp": 64.125, "per_seed_pp": [10] * 5}},
        "contrasts": {"B - A": {"mean_pp": -2.35, "ci95_pp": [-3.14, 0.21]},
                      "B_w - B": {"mean_pp": 1.2, "ci95_pp": None}}}}})
    model = {"backbone": data.SMALL[0], "num_views": 10, "input_resolution": 224, "num_classes": 2,
             "macs_per_image": {"total": 123456789}, "params": {"total": 1234, "trainable": 100},
             "gpu": {"status": "ok", "timings_ms": {"forward": {"median": 1.2349, "mean": 30},
                                                    "end_to_end": {"median": 2.99}}},
             "cpu": {"status": "ok", "timings_ms": {"forward": {"median": 8.111}}}}
    write_json(tmp_path, data.BENCHMARK, {"schema": "ravd_benchmark_v1", "data": {"split": "val", "dataset": "cub"},
                                         "settings": {"summary_unit": "ms"}, "models": [model]})
    # Three majority-class photographs, one minority-class photograph, always predict class 1.
    for path in data.prediction_paths("mnv3s").values():
        path = tmp_path / path
        path.parent.mkdir(parents=True)
        np.savez(path, image_ids=list("abcd"), labels=[0, 0, 0, 1], fused_probs=np.tile([0.2, 0.8], (4, 1)))
    return tmp_path


def test_replication_preserves_reported_means_intervals_and_missing_cells(bundle):
    body = data.replication_table(data.read_json(bundle / data.REPLICATION), [data.REPLICATION])
    assert r"$B$ & $64.12$ & \pending{}" in body
    assert r"$-2.35$ $[-3.14, 0.21]$ & \pending{} & $+1.20$ \pending{}" in body
    assert body.endswith(f"% Source: {data.REPLICATION}\n")
    assert r"\caption{\pending{caption}}" in body


def test_efficiency_uses_totals_device_medians_and_only_val(bundle):
    source = data.read_json(bundle / data.BENCHMARK)
    body = data.efficiency_table(data.benchmark_models(source), [data.BENCHMARK])
    assert r"$1{,}234$ & $123{,}456{,}789$ & $1.235$ & $2.990$ & $8.111$ & \pending{}" in body
    assert body.endswith(f"% Source: {data.BENCHMARK}\n")
    source["data"]["split"] = "test"
    with pytest.raises(ValueError, match="validation"):
        data.benchmark_models(source)


def test_interval_eliminates_negative_zero_noise():
    assert data.interval([-7.256359638072919e-17, 1.8300653594771243]) == "$[0.00, 1.83]$"
    assert data.interval([-0.004, 0.5]) == "$[-0.00, 0.50]$"


def test_cost_pairs_models_with_all_five_macro_recalls(bundle):
    models = data.benchmark_models(data.read_json(bundle / data.BENCHMARK))
    omitted = []
    points, sources = data.cost_points(bundle, models, omitted)
    assert points == {data.SMALL: (123.456789, 50.0)}
    assert sources == list(data.prediction_paths("mnv3s").values())
    assert len(omitted) == 2
    path = sources[0]
    (bundle / path).unlink()
    # A precomputed mean cannot replace a missing requested job.
    write_json(bundle, data.REPLICATION, {"single_view": {"B (MNv3-S, ten views)": {"mean_pp": 80}}})
    assert data.cost_points(bundle, models, omitted) == ({}, [])
    assert any(str(path) in reason for reason in omitted)


def test_check_covers_all_products_and_retired_tables_without_repair(bundle, monkeypatch, capsys):
    synthetic_return(bundle)
    # The real CLI always uses N_BOOT. Keep repeated end-to-end checks small.
    compute = step3.compute
    monkeypatch.setattr(step3, "compute", lambda root: compute(root, n_boot=71))
    legacy = bundle / paper.TABLES / "tab_step3_main.tex"
    legacy.parent.mkdir(parents=True)
    legacy.write_text(r"\pending{}")
    assert paper.main([], root=bundle) == 2  # Two intentionally absent data points on the cost plot.
    assert not legacy.exists()
    status_path = bundle / paper.PRODUCTS / "build_status.json"
    status = data.read_json(status_path)
    stats = data.read_json(bundle / step3.STATS_PATH)
    assert status["step3"]["checks"] == stats["checks"]
    assert status["step3"]["bootstrap"] == stats["bootstrap"]
    generated = [step3.STATS_PATH, *(paper.TABLES / t for t in paper.STEP3_TABLES), paper.STEP3_FIGURE]
    assert status["step3"]["products"] == [str(p) for p in generated]
    assert all((bundle / p).is_file() for p in generated)
    assert not any("step3" in msg for msg in status["omitted"])
    assert paper.main(["--check"], root=bundle) == 0
    capsys.readouterr()

    pdf = paper.FIGURES / "fig_cost_accuracy.pdf"
    assert_pdf_sources((bundle / pdf).read_bytes(), [data.BENCHMARK, *data.prediction_paths("mnv3s").values()])
    edited = [*generated, pdf, paper.TABLES / "tab_efficiency.tex"]
    for path in edited:
        (bundle / path).write_bytes(b"hand edited")
    legacy.write_text(r"\pending{}")
    status_path.unlink()
    foreign = bundle / paper.PRODUCTS / "confirm.json"
    foreign.write_bytes(b"sealed")
    assert paper.main(["--check"], root=bundle) == 1
    out = capsys.readouterr().out
    assert all(f"changed {path}" in out and (bundle / path).read_bytes() == b"hand edited" for path in edited)
    assert f"stale {legacy.relative_to(bundle)}" in out and legacy.is_file()
    assert f"missing {status_path.relative_to(bundle)}" in out and not status_path.exists()
    assert f"unexpected {foreign.relative_to(bundle)}" in out and foreign.read_bytes() == b"sealed"


