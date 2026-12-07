"""Exploration products from synthetic source reports in private temporary roots."""
from pathlib import Path
import json

import pytest

from tools import paper_exploration as paper
from tools import paper_tables as legacy

V4_TABLE = paper.TABLES / "tab_v4_val.tex"
DIAG_TABLE = paper.TABLES / "tab_diag_d1_d3.tex"
REPLAY_TABLE = paper.TABLES / "tab_replay_s1_s4_e1_e2.tex"
S4_TABLE = paper.TABLES / "tab_replay_s4_mismatch.tex"
FOREST = paper.FIGURES / "fig_d2_e1_decomposition.pdf"
BASE = {V4_TABLE, DIAG_TABLE, REPLAY_TABLE, S4_TABLE, FOREST}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(path.read_bytes())


def paired(specs, offset):
    rows = {}
    for group, teacher, comparisons in specs:
        for comparison in comparisons.split():
            for dataset in ("cub", "aircraft", "aircraft-cub"):
                idx = len(rows)
                mean = round((idx % 7 - 3) * 0.46 + offset, 4)
                record = {"mean_pp": mean, "interval_pp": [mean - 0.87, mean + 1.13],
                          "positive_seeds": idx % 4, "direction": "未决"}
                if not group.startswith("D"):
                    record["level"] = "次要"
                    if dataset != "aircraft-cub":
                        record["flips"] = {"wrong_to_correct_total": 17 + idx, "correct_to_wrong_total": 29 + idx}
                rows[f"{group}/{dataset}/{teacher}/{comparison}"] = record
    return {"coverage": 0.95, "seeds": [11, 13, 19], "contrasts": rows}


def diagnostic_source():
    diag = paired([
        ("D1", "vitb16", "G_cal-G G_oof-G_cal"),
        ("D2", "dinov2", "crop_replay-region_uniform crop_replay-crop_replay_deploy_grid "
         "crop_replay-crop_replay_overview crop_replay_hard-G crop_replay-G"),
        ("D3", "dinov2", "region_sdd-crop_replay"),
    ], -0.0333)
    diag["rules"] = {
        "D1.1/Aircraft/温度解释": {"conclusion": "未决", "conditions": {"均差 ≥ 0": False},
                                "finding": "未满足撤回表述的条件。"},
        "D2.2/cub/区域教师分布": {"conclusion": "支持", "conditions": {"区间支持": True},
                              "finding": "位置对应的区域教师分布仍有贡献。"},
        "D3.2/Aircraft/弱教师排序": {"conclusion": "未决", "conditions": {"排序减重放区间相反": False},
                                  "finding": "不作下降归因。"},
    }
    diag["step3_reruns"] = {
        "diag_D1_cub_dinov2_mnv3l_G_s11": {"step3_run": "cub_dinov2_mnv3l_G_s11", "seed": 11, "difference_pp": 0.0123},
        "diag_D1_cub_dinov2_mnv3l_G_s13": {"step3_run": "cub_dinov2_mnv3l_G_s13", "seed": 13, "difference_pp": -0.0412},
    }
    return diag


def markdown(diag):
    parts = []
    for group in ("D1", "D2", "D3"):
        parts += [f"\n## {group}\n", "| 对比（前者减后者） | 均差 pp | 正种子 / 3 | 95% 区间 pp | 方向 |",
                  "|---|---:|---:|---:|---|"]
        for key, c in diag["contrasts"].items():
            if key.startswith(group):
                lo, hi = c["interval_pp"]
                parts.append(f"| {key} | {c['mean_pp']:.4f} | {c['positive_seeds']} | "
                             f"[{lo:.4f}, {hi:.4f}] | {c['direction']} |")
        parts += ["", "| 判读规则 | 结论 | 条件 | 解释 |", "|---|---|---|---|"]
        for key, rule in diag["rules"].items():
            if key.startswith(group):
                flags = "，".join(f"{test}（{'是' if flag else '否'}）" for test, flag in rule["conditions"].items())
                parts.append(f"| {key} | {rule['conclusion']} | {flags} | {rule['finding']} |")
    parts += ["", "| 重跑 | 第三步运行 | 种子 | 重跑减原值 pp |", "|---|---|---:|---:|"]
    for run, r in diag["step3_reruns"].items():
        parts.append(f"| {run} | {r['step3_run']} | {r['seed']} | {r['difference_pp']:.4f} |")
    return "\n".join(parts) + "\n"


def v4_source():
    method = {"seed_ids": [11, 13, 19], "mean_macro_recall": 0.871234,
              "mean_top1": 0.876543, "mean_nll": 0.7654321}
    contrast = {"dataset": "cub", "student": "mnv3l", "method": "replay_region_ret",
                "comparator": "crop_replay", "point_estimate_pp": -0.4321,
                "coverage": 0.975, "interval_pp": [-1.2678, 0.2436], "fixed_models_interval_pp": [-0.8432, 0.1145]}
    return {"split": "val", "result": {
        "settings": {"n_boot": 20000, "threshold_pp": 0.5},
        "datasets": {"cub": {"n_photos": 53, "students": {"mnv3l": {"crop_replay": method}}}},
        "h1": {"verdict": "fail", "contrasts": [{**contrast, "outcome": "undecided"}]},
        "h2": {"tested": False, "contrasts": [{**contrast, "comparator": "replay_region_ret_donor"}]},
        "reported": [{**contrast, "comparator": "region_sdd", "coverage": 0.95},
                     {"dataset": "aircraft", "student": "effb0", "method": "replay_region_ret",
                      "comparator": "crop_replay", "point_estimate_pp": 0.3123,
                      "direction_only": True, "direction": "positive"}],
        "gate": {"enabled": False, "decision": "proceed"},
    }}


def s4_source():
    def distribution(mean):
        return {"mean": mean, "min": 0.0, "p05": mean - 0.045, "p25": mean - 0.031,
                "p50": mean - 0.012, "p75": mean + 0.051, "p95": mean + 0.094}
    comparisons = {}
    for i, target in enumerate(("mismatched_vfixed", "repeated_overview", "nine_crop_mean")):
        comparisons[target] = {"kl_nats": distribution(0.26302 + 0.1 * i),
                               "js_nats": distribution(0.19845 + 0.1 * i),
                               "argmax_agreement_rate": 0.715259 + 0.1 * i,
                               "true_prob_diff": distribution(0.02357 + 0.1 * i),
                               "abs_true_prob_diff": distribution(0.31238 + 0.1 * i)}
    iou = {"mapped_vfixed": distribution(0.22561), "mapped_vfixed_zero_overlap_rate": 0.282098,
           "mapped_vfixed_center_crop": distribution(0.31899), "mapped_vfixed_non_center_crops": distribution(0.11313)}
    return {"divergence_unit": "nat", "cells": {"cub/dinov2": {"comparisons": comparisons, "window_iou": iou}}}


@pytest.fixture
def bundle(tmp_path):
    diag = diagnostic_source()
    step0 = paired([("S1", "dinov2", "crop_replay_hard-crop_replay"), ("S2", "vitb16", "crop_replay-G"),
                    ("S3", "dinov2", "crop_replay_deploy_grid-region_uniform")], 0.0567)
    version_a = paired([("E1", "dinov2", "crop_replay-crop_replay_vfixed crop_replay_vfixed-G crop_replay-G"),
                        ("E2", "vitb16-dinov2", "H")], 0.1876)
    version_a["contrasts"]["E2/mean/vitb16-dinov2/H"] = {
        **version_a["contrasts"]["E2/aircraft-cub/vitb16-dinov2/H"], "level": "次要中的首要"}
    version_a["pairing_mode"] = "cross_batch_reused"
    version_a["coefficients"] = {"cub/dinov2": {"a_KL": 0.8117345, "a_CE": 0.1289573,
                                                 "a_CE_over_a_KL": 0.1588663}}
    version_c = paired([("E3", "dinov2", "crop_replay_deploy_grid-crop_replay_deploy_176 "
                         "crop_replay_deploy_176-region_uniform crop_replay_deploy_grid-region_uniform"),
                        ("E4", "dinov2", "crop_replay-region_uniform crop_replay-G_modern crop_replay-G_modern_rrc "
                         "region_uniform-G_modern G_modern_rrc-G_modern")], -0.2198)
    for path, report in [(paper.V4, v4_source()), (paper.S1_S3, step0), (paper.S4, s4_source()),
                         (paper.E1_E2, version_a), (paper.E3_E4, version_c)]:
        write_json(tmp_path / path, report)
    (tmp_path / paper.DIAG).write_text(markdown(diag), encoding="utf-8")
    return tmp_path


def assert_contrast_rows(text, report):
    for key, c in report["contrasts"].items():
        marker = f"% Contrast: {key}\n"
        assert text.count(marker) == 1
        values = text.split(marker)[1].splitlines()[0].removesuffix(r" \\").split(" & ")
        lo, hi = c["interval_pp"]
        assert values[1:4] == ["$%.4f$" % c["mean_pp"], f"$[{lo:.4f}, {hi:.4f}]$",
                               f"{c['positive_seeds']}/{len(report['seeds'])}"]
        if "level" in c:
            flips = c.get("flips")
            assert values[-1] == (f"{flips['wrong_to_correct_total']} / {flips['correct_to_wrong_total']}"
                                  if flips else "---")


def test_complete_build_sources_numbers_and_vector_pdfs(bundle):
    from matplotlib.backends.backend_pdf import pdfRepr

    assert paper.main([], root=bundle) == 0
    status = read(bundle / paper.STATUS)
    assert status["split"] == "val" and status["omitted"] == []
    assert set(map(Path, status["products"])) == BASE | {paper.C_TABLE, paper.C_FIGURE}
    assert set(map(Path, status["sources"])) == {paper.DIAG, paper.V4, paper.S1_S3, paper.S4, paper.E1_E2, paper.E3_E4}
    sources = {V4_TABLE: [paper.V4], DIAG_TABLE: [paper.DIAG], REPLAY_TABLE: [paper.S1_S3, paper.E1_E2],
               S4_TABLE: [paper.S4], FOREST: [paper.DIAG, paper.E1_E2],
               paper.C_TABLE: [paper.E3_E4, paper.DIAG], paper.C_FIGURE: [paper.E3_E4, paper.DIAG]}
    for path, inputs in sources.items():
        raw = (bundle / path).read_bytes()
        if path.suffix == ".tex":
            assert raw.startswith(b"% Generated by tools/paper_exploration.py. Do not edit by hand.\n")
            assert all(f"% Source: {p}\n".encode() in raw for p in inputs)
        else:
            assert raw.startswith(b"%PDF-") and b"/Subtype /Image" not in raw
            assert b"/CreationDate" not in raw and b"/ModDate" not in raw
            assert b"/Subject " + pdfRepr("\n".join(f"Source: {p}" for p in inputs)) in raw

    v4 = read(bundle / paper.V4)["result"]
    text = (bundle / V4_TABLE).read_text()
    method = v4["datasets"]["cub"]["students"]["mnv3l"]["crop_replay"]
    assert (f"53 & 3 & {100 * method['mean_macro_recall']:.4f} & {100 * method['mean_top1']:.4f} & "
            f"{method['mean_nll']:.6f}") in text
    for c in [*v4["h1"]["contrasts"], *v4["h2"]["contrasts"], *v4["reported"]]:
        cells = ["$%.4f$" % c["point_estimate_pp"]]
        if c.get("direction_only"):
            cells.extend(["---", "---", "---", "Direction only (positive)"])
        else:
            cells.append(f"{c['coverage'] * 100:g}\\%")
            cells.extend(f"$[{c[k][0]:.4f}, {c[k][1]:.4f}]$" for k in ("interval_pp", "fixed_models_interval_pp"))
        assert " & ".join(cells) in text
    assert "H1 missed" in text and "H2 testing was disabled" in text and "decision proceed" in text
    assert "& Descriptive \\\\" in text and "& descriptive \\\\" not in text

    diag = diagnostic_source()
    text = (bundle / DIAG_TABLE).read_text()
    assert_contrast_rows(text, diag)
    for key in diag["rules"]:
        assert text.count(f"% Rule: {key}\n") == 1
    assert "Withdrawal criterion unmet." in text and "interval supported (yes)" in text
    assert "ranking minus replay interval opposite (no)" in text
    assert "0.0123 & -0.0412" in text
    assert all(f"% Rerun: {run} - {r['step3_run']}\n" in text for run, r in diag["step3_reruns"].items())
    text = (bundle / REPLAY_TABLE).read_text()
    for path in (paper.S1_S3, paper.E1_E2):
        assert_contrast_rows(text, read(bundle / path))
    coeff = read(bundle / paper.E1_E2)["coefficients"]["cub/dinov2"]
    assert " & ".join(f"{coeff[k]:.6f}" for k in ("a_KL", "a_CE", "a_CE_over_a_KL")) in text
    assert_contrast_rows((bundle / paper.C_TABLE).read_text(), read(bundle / paper.E3_E4))

    text = (bundle / S4_TABLE).read_text()
    cell = read(bundle / paper.S4)["cells"]["cub/dinov2"]
    def distribution(d):
        return f"{d['mean']:.4f} ({d['p50']:.4f}) [{d['p25']:.4f}, {d['p75']:.4f}]"
    for c in cell["comparisons"].values():
        assert f"{distribution(c['kl_nats'])} & {distribution(c['js_nats'])}" in text
        delta, absolute = c["true_prob_diff"], c["abs_true_prob_diff"]
        assert (f"{100 * c['argmax_agreement_rate']:.4f} & {absolute['mean']:.4f} ({absolute['p50']:.4f}) & "
                f"{delta['mean']:.4f} & [{delta['p05']:.4f}, {delta['p50']:.4f}, {delta['p95']:.4f}]") in text
    iou = cell["window_iou"]
    center = iou["mapped_vfixed_center_crop"]
    assert (f"{distribution(iou['mapped_vfixed'])} & {100 * iou['mapped_vfixed_zero_overlap_rate']:.4f} & "
            f"{center['mean']:.4f} ({center['min']:.4f}) & {iou['mapped_vfixed_non_center_crops']['mean']:.4f}") in text
    assert paper.main(["--check"], root=bundle) == 0


def test_optional_json_precedence_and_custom_version_c(bundle):
    alternate = Path("custom/diagnostic.json")
    c_path = Path("custom/version-c.json")
    diag = diagnostic_source()
    key = "D1/cub/vitb16/G_cal-G"
    diag["contrasts"][key].update(mean_pp=0.27934891, interval_pp=[-0.1234567, 0.99876543])
    diag["rules"]["D1.1/Aircraft/温度解释"]["finding"] = "Synthetic finding A & B"
    write_json(bundle / alternate, diag)
    (bundle / paper.E3_E4).rename(bundle / c_path)
    (bundle / paper.DIAG).write_bytes(b"unused markdown")
    args = ["--diag-json", str(bundle / alternate), "--e3-e4", str(c_path)]
    assert paper.main(args, root=bundle) == 0
    text = (bundle / DIAG_TABLE).read_text()
    assert_contrast_rows(text, diag)
    assert r"Synthetic finding A \& B" in text
    assert f"% Source: {alternate}\n" in text and str(paper.DIAG) not in text
    assert f"% Source: {c_path}\n" in (bundle / paper.C_TABLE).read_text()
    assert read(bundle / paper.STATUS)["sources"] == list(map(str, [paper.V4, alternate, paper.S1_S3,
                                                                    paper.S4, paper.E1_E2, c_path]))
    assert paper.main(["--check", *args], root=bundle) == 0


def test_missing_optional_report_removes_only_stale_owned_products(bundle, capsys):
    other = bundle / legacy.PRODUCTS / "step3_val_stats.json"
    write_json(other, {"legacy": True})
    assert paper.main([], root=bundle) == 0
    (bundle / paper.E3_E4).unlink()
    assert paper.main(["--check"], root=bundle) == 1
    out = capsys.readouterr().out
    for path in (paper.C_TABLE, paper.C_FIGURE):
        assert f"stale {path}" in out and (bundle / path).exists()
    assert paper.main([], root=bundle) == 2
    status = read(bundle / paper.STATUS)
    assert set(map(Path, status["products"])) == BASE
    for path in (paper.C_TABLE, paper.C_FIGURE):
        assert not (bundle / path).exists()
        assert any(str(path) in reason and str(paper.E3_E4) in reason for reason in status["omitted"])
    assert read(other) == {"legacy": True}
    assert paper.main(["--check"], root=bundle) == 0


def test_check_reports_tampering_extras_and_missing_products_without_repair(bundle, capsys):
    assert paper.main([], root=bundle) == 0
    edited = [V4_TABLE, FOREST, paper.STATUS]
    extras = [paper.TABLES / "notes.tex", paper.FIGURES / "other.pdf", paper.STATUS.parent / "extra.json"]
    for path in [*edited, *extras]:
        (bundle / path).write_bytes(b"hand edited")
    (bundle / DIAG_TABLE).unlink()
    assert paper.main(["--check"], root=bundle) == 1
    out = capsys.readouterr().out
    for path in edited:
        assert f"changed {path}" in out
    for path in extras:
        assert f"unexpected {path}" in out
    assert all((bundle / path).read_bytes() == b"hand edited" for path in [*edited, *extras])
    assert f"missing {DIAG_TABLE}" in out and not (bundle / DIAG_TABLE).exists()


def test_invalid_present_json_and_wrong_split_do_not_publish(bundle):
    assert paper.main([], root=bundle) == 0
    files = [*BASE, paper.C_TABLE, paper.C_FIGURE, paper.STATUS]
    before = {p: (bundle / p).read_bytes() for p in files}
    (bundle / paper.E3_E4).write_text("{bad JSON")
    assert paper.main([], root=bundle) == 1
    (bundle / paper.E3_E4).unlink()
    write_json(bundle / paper.V4, {**v4_source(), "split": "test"})
    assert paper.main([], root=bundle) == 1
    assert before == {p: (bundle / p).read_bytes() for p in files}


def test_custom_input_cannot_be_overwritten_by_manifest(bundle):
    write_json(bundle / paper.STATUS, diagnostic_source())
    before = (bundle / paper.STATUS).read_bytes()
    assert paper.main(["--diag-json", str(paper.STATUS)], root=bundle) == 1
    assert (bundle / paper.STATUS).read_bytes() == before and not (bundle / V4_TABLE).exists()


def test_exploration_manifest_stays_isolated_from_legacy_products(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    assert paper.STATUS.parent != legacy.PRODUCTS
    write_json(tmp_path / paper.STATUS, {})
    assert legacy.publish(tmp_path, stage, True) == []


def test_check_ignores_dotfiles_like_ds_store(bundle):
    assert paper.main([], root=bundle) == 0
    for directory in (paper.TABLES, paper.FIGURES, paper.STATUS.parent):
        (bundle / directory / ".DS_Store").write_bytes(b"finder metadata")
    assert paper.main(["--check"], root=bundle) == 0


def test_external_source_paths_are_rejected(bundle, tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}_outside.json"
    write_json(outside, diagnostic_source())
    try:
        assert paper.main(["--diag-json", str(outside)], root=bundle) == 1
        assert paper.main(["--e3-e4", str(outside)], root=bundle) == 1
        assert paper.main(["--diag-json", "../" + outside.name], root=bundle) == 1
        assert not (bundle / V4_TABLE).exists()
    finally:
        outside.unlink(missing_ok=True)


@pytest.mark.parametrize("keep_prefix", ["E3/", "E4/"])
def test_partial_version_c_report_builds_table_and_figure(bundle, keep_prefix):
    full = read(bundle / paper.E3_E4)
    partial = {**full, "contrasts": {k: v for k, v in full["contrasts"].items() if k.startswith(keep_prefix)}}
    write_json(bundle / paper.E3_E4, partial)
    assert paper.main([], root=bundle) == 0
    text = (bundle / paper.C_TABLE).read_text(encoding="utf-8")
    assert_contrast_rows(text, partial)
    assert (bundle / paper.C_FIGURE).read_bytes().startswith(b"%PDF-")
    assert paper.main(["--check"], root=bundle) == 0


def test_forest_intervals_and_recipe_sources(bundle, monkeypatch):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    plotted = {}

    def inspect(fig, *args, **kwargs):
        ax = fig.axes[0]
        canvas = FigureCanvasAgg(fig)
        canvas.draw()
        renderer = canvas.get_renderer()
        assert fig.legends[0].get_window_extent(renderer).y1 < ax.xaxis.label.get_window_extent(renderer).y0
        assert fig.get_figwidth() == pytest.approx(3.3)
        assert any(list(line.get_xdata()) == [0, 0] for line in ax.lines)
        centers = [line for line in ax.lines if line.get_marker() in ("o", "D")]
        assert len(centers) == len(ax.collections) == 2 * len(ax.get_yticks())
        for point, bar in zip(centers, ax.collections, strict=True):
            y = point.get_ydata()[0]
            label = min(ax.get_yticklabels(), key=lambda t: abs(t.get_position()[1] - y))
            # Standard-recipe rows appear in two panels, with separate comparators.
            heading = max((t for t in ax.texts if t.get_position()[1] < y), key=lambda t: t.get_position()[1])
            ds = {"o": "cub", "D": "aircraft"}[point.get_marker()]
            endpoints = bar.get_segments()[0][:, 0].tolist()
            plotted[heading.get_text(), label.get_text(), ds] = (point.get_xdata()[0], endpoints)

    monkeypatch.setattr(Figure, "savefig", inspect)
    diag, a, c = diagnostic_source()["contrasts"], read(bundle / paper.E1_E2)["contrasts"], read(bundle / paper.E3_E4)["contrasts"]
    paper.figures.decomposition(diag, a, [])
    paper.figures.mechanisms(diag, c, [])
    for dataset in ("cub", "aircraft"):
        for heading, label, source, key in [
            ("D2   Replay controls", "Replay − overview", diag, f"D2/{dataset}/dinov2/crop_replay-crop_replay_overview"),
            ("E1   Position mismatch", "Replay − mismatch", a, f"E1/{dataset}/dinov2/crop_replay-crop_replay_vfixed"),
            ("E2   Teacher × target", "(Hard − soft), ViT − DINOv2", a, f"E2/{dataset}/vitb16-dinov2/H"),
            ("E3   Deployment-grid scale", "352 px − 176 px", c, f"E3/{dataset}/dinov2/crop_replay_deploy_grid-crop_replay_deploy_176"),
            ("E4   Replay minus uniform KL", "Standard recipe (D2)", diag, f"D2/{dataset}/dinov2/crop_replay-region_uniform"),
            ("E4   Replay minus uniform KL", "Modern fine-tuning", c, f"E4/{dataset}/dinov2/crop_replay-region_uniform"),
            ("E4   Replay minus whole-image KD", "Standard recipe (D2)", diag, f"D2/{dataset}/dinov2/crop_replay-G"),
            ("E4   Replay minus whole-image KD", "Modern fine-tuning", c, f"E4/{dataset}/dinov2/crop_replay-G_modern"),
        ]:
            assert plotted[heading, label, dataset] == (source[key]["mean_pp"], source[key]["interval_pp"])
