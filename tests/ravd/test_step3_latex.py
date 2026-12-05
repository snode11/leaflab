"""LaTeX table generator for the step-3 analysis products.

SYNTHETIC DATA ONLY. Every preregistration, product and number in this file is constructed by hand for
the test and has no relation to any training run, prediction or result. Nothing here reads real
analysis products or writes into paper/ijcai2027/tables.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from analysis.ravd_step3 import latex

SEEDS = (101, 211, 307, 401, 503)
WALL_SEEDS = (101, 211, 307)
MAIN = "replay_region_rank_x25"  # synthetic main candidate name
CSTAR = "crop_replay_x100"  # synthetic C* candidate name


def synthetic_preregistration():
    """Hand-built preregistration with only the fields the generator reads (synthetic)."""
    jobs = []
    for dataset in latex.PRIMARY:
        for candidate in (MAIN, CSTAR, "G_025"):
            jobs += [f"{dataset}_dinov2_mnv3l_{candidate}_s{s}" for s in SEEDS]
        jobs += [f"{dataset}_dinov2_mnv3l_strong_{c}_s{s}" for c in ("G_025", CSTAR, MAIN) for s in SEEDS]
        jobs += [f"{dataset}_dinov2_mnv3l_wall_{c}_s{s}" for c in ("G_025", "region_uniform_x25")
                 for s in WALL_SEEDS]
    methods = {"main": {"name": MAIN, "config": {"method": "replay_region_rank"}, "edge_ranking": False},
               "comparator": {"name": CSTAR, "config": {"method": "crop_replay"}},
               "fixed_mismatch": {"name": "control_rank_vfixed_x25", "config": {"method": "control_rank_vfixed"}},
               "cross_image_donor": {"name": "control_cross_image_donor_x25",
                                     "config": {"method": "control_cross_image_donor"}}}
    return {"schema": "ravd_single_preregistration_v1", "label": "v3", "methods": methods,
            "primary_family": [{"name": f"h1_{d}", "a": MAIN, "b": CSTAR, "dataset": d} for d in latex.PRIMARY],
            "secondary_family": [{"name": f"h2_{role}", "a": MAIN, "b": methods[role]["name"], "dataset": "cub"}
                                 for role in ("fixed_mismatch", "cross_image_donor")],
            "seeds": list(SEEDS), "jobs": [{"train_config": {"run_name": name}} for name in jobs]}


def contrast(dataset, method, comparator, point, low, high, coverage=0.975):
    """One synthetic confirmatory contrast row."""
    return {"dataset": dataset, "method": method, "comparator": comparator, "point_estimate_pp": point,
            "coverage": coverage, "interval_pp": [low, high], "fixed_models_interval_pp": [low + 0.1, high - 0.1]}


def synthetic_confirm():
    secondary = []
    for d in latex.PRIMARY:
        secondary += [contrast(d, f"effb0/{MAIN}", f"effb0/{CSTAR}", 0.31, -0.2, 0.8, 0.95),
                      contrast(d, MAIN, "replay_edge_rank", 0.12, -0.3, 0.5, 0.95),
                      contrast(d, MAIN, "control_strip_rank", 0.22, -0.1, 0.6, 0.95)]
    methods = {name: {"mean_macro_recall": 0.5 + 0.01 * i} for i, name in enumerate(
        (MAIN, CSTAR, "control_rank_vfixed_x25", "control_cross_image_donor_x25", f"effb0/{MAIN}",
         f"effb0/{CSTAR}", "replay_edge_rank", "control_strip_rank"))}
    return {"h1": {"verdict": "pass", "contrasts": [
                {**contrast("cub", MAIN, CSTAR, 1.111, 0.21, 2.0), "outcome": "meets_criterion"},
                {**contrast("aircraft", MAIN, CSTAR, 0.777, 0.11, 1.5), "outcome": "meets_criterion"}]},
            "h2": {"tested": True, "contrasts": [
                {**contrast("cub", MAIN, "control_rank_vfixed_x25", 0.444, 0.05, 0.9), "lower_bound_positive": True},
                {**contrast("cub", MAIN, "control_cross_image_donor_x25", -0.333, -0.8, 0.1),
                 "lower_bound_positive": False}]},
            "secondary": secondary, "datasets": {d: {"methods": methods} for d in latex.PRIMARY}}


def group(mean_main):
    return {"n_photos": 7, "n_edges": 42, "models": {m: {"mean": mean_main - 0.01 * i}
                                                       for i, m in enumerate(latex.OCCLUSION_MODELS)}}


def synthetic_mechanism(directory, split):
    datasets = {}
    for d in latex.PRIMARY:
        flow = {"mean": -1.5, "interval": [-2.5, -0.5], "fixed_models_interval": [-2.0, -1.0]}
        datasets[d] = {"occlusion": {k: group(0.6) for k, _ in latex.OCCLUSION_ORDERS},
                       "neighbor_flow": {"main_minus": {"comparator": flow, "G": {**flow, "mean": -3.25}}},
                       "raw": f"/server/work/analysis/ravd_step3/stage/occlusion-{d}-{split}.npz"}
    strata = {f"visible_parts_{i}": {"n_crops": 3, **group(0.55)} for i in range(2)}
    strata["background"] = {"n_crops": 0, "n_photos": 0, "n_edges": 0,
                            "models": {m: {"mean": None} for m in latex.OCCLUSION_MODELS}}
    datasets["cub"]["parts"] = {"training_low_cutoff": 0.123, "excluded_orientation": 2, "strata": strata}
    return {"datasets": datasets}


def synthetic_h3():
    row = {"point_pp": 0.42, "interval_pp": [-0.1, 0.9], "fixed_models_interval_pp": [0.0, 0.8], "includes_zero": True}
    return {"datasets": {d: {"difference_in_differences": row,
                             "entropy_minus_uniform": {**row, "point_pp": -0.05, "includes_zero": False}}
                         for d in latex.PRIMARY}}


def synthetic_collect():
    runs = {f"{d}_dinov2_mnv3l_{MAIN}_s{s}": {"training_wall_seconds": 1000.0 + s} for d in latex.PRIMARY for s in SEEDS}
    return {"runs": runs}


@pytest.fixture
def workspace(tmp_path):
    prereg = tmp_path / "synthetic_preregistration.json"
    prereg.write_text(json.dumps(synthetic_preregistration()), encoding="utf-8")
    products = tmp_path / "synthetic_products"
    products.mkdir()
    return tmp_path, prereg, products, hashlib.sha256(prereg.read_bytes()).hexdigest()


def write_product(products, name, kind, split, result, digest, frozen=None):
    item = {"kind": kind, "split": split, "preregistration": "synthetic", "preregistration_digest": digest,
            "frozen_digest": frozen, "sources": {}, "result": result}
    (products / name).write_text(json.dumps(item), encoding="utf-8")


def write_all(products, digest, split="test"):
    frozen = "f" * 64 if split == "test" else None
    write_product(products, "collect.json", "collect", None, synthetic_collect(), digest)
    write_product(products, "stop-rule.json", "stop-rule", "val", {"decision": "proceed", "datasets": {
        d: {"method": MAIN, "comparator": CSTAR, "mean_pp": 0.987} for d in latex.PRIMARY}}, digest)
    write_product(products, "confirm.json", "confirm", "test", synthetic_confirm(), digest, "f" * 64)
    write_product(products, f"h3-{split}.json", "h3", split, synthetic_h3(), digest, frozen)
    write_product(products, f"mechanism-{split}.json", "mechanism", split, synthetic_mechanism(products, split),
                  digest, frozen)


def generate(workspace, split="test"):
    root, prereg, products, _ = workspace
    out = root / "tables"
    paths = latex.write_tables(latex.Products(products, prereg, root), split, out)
    return {p.stem.removeprefix("step3_"): p.read_text(encoding="utf-8") for p in paths}


def test_synthetic_products_fill_main_mechanism_and_weak_teacher_tables(workspace):
    root, _, products, digest = workspace
    write_all(products, digest)
    tables = generate(workspace)
    assert set(tables) == set(latex.TABLES)
    main = tables["main"]
    assert r"\pending{}" not in main and main.startswith(latex.HEADER)
    assert r"\caption{\pending{caption}}" in main and r"\label{tab:step3-main}" in main
    assert "$+1.11$" in main and "$+0.99$" in main and "$[0.21, 2.00]$" in main and "97.5" in main
    assert r"Main $-$ $C^*$ &" in main and r"Main $-$ $C^*$, EffNet-B0" in main and "$C^*$: Crop replay." in main
    assert "meets" in main and "LB $>0$" in main and r"LB $\le 0$" in main and "descriptive" in main
    assert "50.00 / 51.00" in main  # synthetic macro recall 0.50 and 0.51 shown as percent
    assert r"Source: \texttt{synthetic\_preregistration.json}; \texttt{synthetic\_products/\allowbreak{}stop-rule.json}" in main
    assert r"synthetic\_products/\allowbreak{}confirm.json" in main

    mechanism = tables["mechanism"]
    assert r"\pending{}" not in mechanism
    for label in ("tab:step3-occlusion", "tab:step3-neighbors", "tab:step3-parts"):
        assert f"\\label{{{label}}}" in mechanism
    assert "60.0 & 59.0 & 58.0" in mechanism and "$-3.25$" in mechanism
    assert "occlusion-cub-test.npz" in mechanism and "occlusion-aircraft-test.npz" in mechanism
    assert "Visible parts $= 1$" in mechanism and "Pure background & 0 & 0 & 0 & -- & -- & --" in mechanism
    assert "Split: test." in mechanism and "0.123" in mechanism

    weak = tables["weak_teacher"]
    assert r"\pending{}" not in weak and "$+0.42$" in weak and "$[-0.10, 0.90]$" in weak
    assert r"synthetic\_products/\allowbreak{}h3-test.json" in weak


def test_strong_and_wall_clock_rows_come_from_the_preregistration(workspace):
    _, _, products, digest = workspace
    write_all(products, digest)
    tables = generate(workspace)
    strong = tables["strong"]
    assert strong.count(r"\\") - strong.count(r"\\[") == 1 + 6  # header plus 3 methods x 2 datasets
    assert r"CUB & $G$ & 5 & \pending{} & \pending{} \\" in strong
    assert r"Aircraft & Main & 5 & \pending{} & \pending{} \\" in strong
    assert "covers the strong-recipe group" in strong and "synthetic\\_preregistration.json" in strong

    wall = tables["wall_clock"]
    # Synthetic reference seconds 1000 + seed over seeds 101, 211 and 307.
    expected = f"{1000 + sum(WALL_SEEDS) / 3:.0f}"
    assert f"CUB & Uniform region KL & 3 & {expected} & \\pending{{}} & \\pending{{}} \\\\" in wall
    assert r"synthetic\_products/\allowbreak{}collect.json" in wall


def test_missing_products_leave_pending_cells_with_expected_paths(workspace):
    tables = generate(workspace, split="val")
    main = tables["main"]
    # Two H1, two H2 and three secondary contrasts per primary dataset.
    assert main.count(r"\pending{} & \pending{} & \pending{} & \pending{} & \pending{} & \pending{}") == 10
    assert "replay_edge_rank" not in main and "Replay + edge rank" in main and "Same-strip ranking" in main
    assert "Pending cells:" in main and "stop-rule.json" in main and "confirm.json" in main
    assert "Source:" not in tables["weak_teacher"] and "h3-val.json" in tables["weak_teacher"]
    assert "mechanism-val.json" in tables["mechanism"] and "Pure background & " + r"\pending{}" in tables["mechanism"]
    assert r"Uniform region KL & 3 & \pending{}" in tables["wall_clock"]


def test_products_must_match_preregistration_split_and_unlock(workspace):
    root, prereg, products, digest = workspace
    write_product(products, "stop-rule.json", "stop-rule", "val", {"datasets": {}}, "0" * 64)
    with pytest.raises(ValueError, match="different preregistration"):
        latex.main_table(latex.Products(products, prereg, root))
    write_product(products, "stop-rule.json", "stop-rule", "test", {"datasets": {}}, digest)
    with pytest.raises(ValueError, match="expected kind"):
        latex.main_table(latex.Products(products, prereg, root))
    (products / "stop-rule.json").unlink()
    write_product(products, "confirm.json", "confirm", "test", synthetic_confirm(), digest)
    with pytest.raises(ValueError, match="without a frozen record"):
        latex.main_table(latex.Products(products, prereg, root))
    write_all(products, digest)
    write_product(products, "h3-test.json", "h3", "test", synthetic_h3(), digest, "e" * 64)
    with pytest.raises(ValueError, match="different TEST_UNLOCK"):
        latex.render(latex.Products(products, prereg, root), "test")


def test_stop_rule_must_name_the_h1_contrast(workspace):
    root, prereg, products, digest = workspace
    write_product(products, "stop-rule.json", "stop-rule", "val", {"datasets": {
        d: {"method": CSTAR, "comparator": MAIN, "mean_pp": 0.5} for d in latex.PRIMARY}}, digest)
    with pytest.raises(ValueError, match="no cub contrast"):
        latex.main_table(latex.Products(products, prereg, root))


def test_nonfinite_values_are_rejected(workspace):
    root, prereg, products, digest = workspace
    h3 = synthetic_h3()
    h3 = copy.deepcopy(h3)
    h3["datasets"]["cub"]["difference_in_differences"]["point_pp"] = float("nan")
    write_product(products, "h3-val.json", "h3", "val", h3, digest)
    with pytest.raises(ValueError, match="nonfinite"):
        latex.weak_teacher_table(latex.Products(products, prereg, root), "val")


def test_preregistration_schema_and_run_names_are_checked(tmp_path):
    reg = synthetic_preregistration()
    path = tmp_path / "synthetic_preregistration.json"
    path.write_text(json.dumps({**reg, "schema": "other"}), encoding="utf-8")
    with pytest.raises(ValueError, match="not a v3 preregistration"):
        latex.Products(tmp_path, path)
    reg["jobs"].append({"train_config": {"run_name": "unparseable"}})
    path.write_text(json.dumps(reg), encoding="utf-8")
    with pytest.raises(ValueError, match="unrecognized"):
        latex.strong_table(latex.Products(tmp_path, path))


def test_labels_and_escaping():
    roles = {MAIN: "main", CSTAR: "comparator"}
    assert latex.method_label(f"effb0/{CSTAR}", roles) == "$C^*$ (EffNet-B0)"
    assert latex.comparison(f"effb0/{MAIN}", f"effb0/{CSTAR}", roles) == "Main $-$ $C^*$, EffNet-B0"
    assert latex.method_label("region_entropy_gate_x100") == "Entropy gate"
    assert latex.method_label("G_050") == "$G$"
    assert latex.method_label("new_method_x25") == r"\texttt{new\_method\_x25}"
    assert latex.escape("a_b&c%d$e#f{g}h~i^j\\") == (r"a\_b\&c\%d\$e\#f\{g\}h\textasciitilde{}i"
                                                     r"\textasciicircum{}j\textbackslash{}")
    assert latex.signed(-0.004) == "$-0.00$" and latex.signed(None) == "--"
    with pytest.raises(ValueError):
        latex.interval([1.0, 0.0])


def test_command_line_writes_selected_tables_and_reports_errors(workspace, capsys):
    root, prereg, products, digest = workspace
    write_all(products, digest, split="val")
    out = root / "cli_tables"
    args = ["--products", str(products), "--preregistration", str(prereg), "--out-dir", str(out),
            "--relative-to", str(root)]
    assert latex.main([*args, "--table", "weak_teacher", "--table", "strong"]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["step3_strong.tex", "step3_weak_teacher.tex"]
    assert r"synthetic\_products/\allowbreak{}h3-val.json" in (out / "step3_weak_teacher.tex").read_text()
    assert latex.main([*args]) == 0
    assert len(list(out.glob("*.tex"))) == len(latex.TABLES) and not list(out.glob("*.tmp"))
    printed = capsys.readouterr().out.split()
    assert Path(printed[-1]).name == "step3_wall_clock.tex"
    write_product(products, "collect.json", "collect", None, {"runs": {}}, "0" * 64)
    assert latex.main(args) == 1
    assert "different preregistration" in capsys.readouterr().err
