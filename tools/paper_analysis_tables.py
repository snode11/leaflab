"""Generate IJCAI test tables and numerical macros from frozen reports."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_CEILING
import json
import math
import os
import re
from pathlib import Path
from statistics import mean, median, stdev
import shutil
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

REPO = Path(__file__).resolve().parents[1]
RETURNS = Path("outputs/ravd/returns")
STAGE1_REPORT = RETURNS / "20261209_analysis_v1_测试集正式结果/report/analysis_test_report.json"
STAGE2_REPORT = RETURNS / "20261212_Stage2_CUB验证/results.json"
BENCHMARK_W5 = RETURNS / "20261210_补充实验汇总/w5_benchmark_mmapfix/benchmark.json"
EFFB0_DEV_CONTRASTS = RETURNS / "20261209_EffB0_E4/contrasts.json"
CARS_VAL_SUMMARY = RETURNS / "W8_Cars_开发集/validation_summary.json"
DECOMP_CUB_AIR = RETURNS / "20261209_E4区域目标表/decomposition.json"
DECOMP_CARS = RETURNS / "W8_Cars_开发集/decomposition.json"
# Public inputs used by tools/paper_tables.py.
ANALYSIS_REPORT = STAGE1_REPORT
BENCHMARK = BENCHMARK_W5
DECOMPOSITION = DECOMP_CUB_AIR

TEST_TABLES_DIR = Path("paper/ijcai2027/tables/generated_test")

PRIOR_FREEZE = RETURNS / "20261212_类别先验置换对照/frozen.json"
PRIOR_REPORT = PRIOR_FREEZE.parent / "results.json"
PRIOR_CONFIG = PRIOR_FREEZE.parent / "configs/prior_cub_class_mean_perm_s101.json"

PRIOR_CARS_SENSITIVITY = RETURNS / "20261213_类别先验置换_Cars去重敏感性/results.json"
CARS_SENSITIVITY = RETURNS / "20261211_Cars_去重敏感性/results.json"
SWAP_CONFIGS = {
    ds: RETURNS / "20261210_补充实验汇总/runs/w2_tau_swap" /
    f"w2_tauswap_{ds}_t{tau}_dinov2_mnv3l_region_uniform_s101/config.json"
    for ds, tau in (("cub", "2p85"), ("aircraft", "0p75"))
}

EVIDENCE_INPUTS = Path("paper/ijcai2027/evidence/inputs")
TEACHER_DINOV2_CUB = EVIDENCE_INPUTS / "teacher_dinov2_cub.json"
TEACHER_DINOV2_AIR = EVIDENCE_INPUTS / "teacher_dinov2_air.json"
TEACHER_VIT_CUB = EVIDENCE_INPUTS / "teacher_vit_cub.json"
TEACHER_VIT_AIR = EVIDENCE_INPUTS / "teacher_vit_air.json"
ROBUSTNESS = EVIDENCE_INPUTS / "robustness.json"
TIMING = EVIDENCE_INPUTS / "timing.json"
EQUIVALENCE = EVIDENCE_INPUTS / "equivalence.json"
REGIONAL_LOSS = EVIDENCE_INPUTS / "regional_loss.json"
COMPARISONS = EVIDENCE_INPUTS.parent / "comparisons.json"
FULL_FRAME_FREEZE = EVIDENCE_INPUTS / "full_frame_freeze.json"
FULL_FRAME_REPORT = EVIDENCE_INPUTS / "full_frame_report.json"
GCAL_FREEZE = EVIDENCE_INPUTS / "gcal_freeze.json"
GCAL_REPORT = EVIDENCE_INPUTS / "gcal_report.json"
NINE_FREEZE = EVIDENCE_INPUTS / "nine_freeze.json"
NINE_REPORT = EVIDENCE_INPUTS / "nine_report.json"
FULL_FRAME_CUB_FREEZE = EVIDENCE_INPUTS / "full_frame_cub_freeze.json"
FULL_FRAME_CUB_REPORT = EVIDENCE_INPUTS / "full_frame_cub_report.json"
STAGE1_MULTIPLICITY = EVIDENCE_INPUTS / "stage1_multiplicity.json"

TRAINING_SETTINGS = EVIDENCE_INPUTS / "training_settings.json"
SEED_T = EVIDENCE_INPUTS / "seed_t.json"
STAGE1_ALL = EVIDENCE_INPUTS / "stage1_multiplicity_all.json"
SWINT_PLAN, SWINT_OUTCOMES, SWINT_REPORT = (
    EVIDENCE_INPUTS / f"swint_class_mean_{name}.json" for name in ("plan", "outcomes", "report"))
SWINT_CHANGE = EVIDENCE_INPUTS / "swint_calibration_change.json"
CARSCAL_PLAN, CARSCAL_OUTCOMES, CARSCAL_REPORT = (
    EVIDENCE_INPUTS / f"cars_calibrated_{name}.json" for name in ("plan", "outcomes", "report"))
AUDIT_PLANS = (EVIDENCE_INPUTS / "audit_plan.json", EVIDENCE_INPUTS / "local_audit_plan.json")

REQUIRED_INPUTS = (
    SWINT_PLAN,
    SWINT_OUTCOMES,
    SWINT_REPORT,
    SWINT_CHANGE,
    CARSCAL_PLAN,
    CARSCAL_OUTCOMES,
    CARSCAL_REPORT,
    *AUDIT_PLANS,
    TRAINING_SETTINGS,
    SEED_T,
    STAGE1_ALL,
    ROBUSTNESS,
    REGIONAL_LOSS,
    COMPARISONS,
    EQUIVALENCE,
    TIMING,
    GCAL_FREEZE,
    GCAL_REPORT,
    NINE_FREEZE,
    NINE_REPORT,
    FULL_FRAME_CUB_FREEZE,
    FULL_FRAME_CUB_REPORT,
    STAGE1_MULTIPLICITY,
    CARS_SENSITIVITY,
    PRIOR_CARS_SENSITIVITY,
    *SWAP_CONFIGS.values(),
    PRIOR_FREEZE,
    PRIOR_REPORT,
    PRIOR_CONFIG,
    FULL_FRAME_FREEZE,
    FULL_FRAME_REPORT,
    STAGE1_REPORT,
    STAGE2_REPORT,
    BENCHMARK_W5,
    EFFB0_DEV_CONTRASTS,
    CARS_VAL_SUMMARY,
    DECOMP_CUB_AIR,
    DECOMP_CARS,
    TEACHER_DINOV2_CUB,
    TEACHER_DINOV2_AIR,
    TEACHER_VIT_CUB,
    TEACHER_VIT_AIR,
)

TABLE_NAMES = (
    "tab_teacher_summary.tex",
    "tab_bn_dynamics.tex",
    "tab_mechanism_main.tex",
    "tab_target_scores.tex",
    "tab_target_decomp.tex",
    "tab_boundary_efficiency.tex",
    "tab_supp_contrasts.tex",
    "tab_robustness.tex",
    "tab_timings.tex",
    "tab_arm_means.tex",
    "tab_gcal.tex",
    "tab_gcal_seeds.tex",
    "tab_family_roadmap.tex",
    "tab_training_coefficients.tex",
    "tab_regional_loss.tex",
    "tab_prior.tex",
    "tab_nine_supp.tex",
    "tab_swint_class_mean.tex",
    "tab_swint_class_mean_seeds.tex",
    "tab_cars_calibrated.tex",
    "tab_cars_calibrated_seeds.tex",
)


GENERATED_NAMES = TABLE_NAMES + ("paper_numbers.tex",)


def read_json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _fmt_q(q: float) -> str:
    """Format a BH-adjusted value with its relation, preserving significant zeros."""
    if not 0 <= q <= 1:
        raise ValueError(f"invalid q value: {q!r}")
    return "q<0.001" if q < 0.001 else f"q={q:#.2g}"


def _fmt_bound(v: float) -> str:
    if abs(v) < 1e-12:
        return "+0.00"
    if abs(v) < 0.005:
        return f"{v:+.3f}"
    return f"{v:+.2f}"


def _fmt_ci(bounds: list[float]) -> str:
    lo, hi = bounds
    if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
        raise ValueError(f"invalid interval bounds: {bounds!r}")
    return f"$[{_fmt_bound(lo)}, {_fmt_bound(hi)}]$"


def _source_comments(sources: list[Path]) -> str:
    return "\n".join(f"% Source: {p.name}" for p in sources)


def _index_s1(s1: dict) -> tuple[dict, dict]:
    s1c = {c["name"]: c for c in s1["contrasts"]}
    s1a = {(a["group"], a["dataset"], a["arm"], a["selection_source"]): a for a in s1["arm_summary"]}
    return s1c, s1a


def _index_s2(s2: dict) -> tuple[dict, dict]:
    s2c = {(c["group"], c["dataset"], c["left"], c["right"], c["kind"]): c for c in s2["contrasts"]}
    s2a = {(a["group"], a["dataset"], a["arm"], a["view"]): a for a in s2["arm_summaries"]}
    return s2c, s2a


def paper_effects(s1: dict, s2: dict, seeds: dict | None = None) -> dict:
    """Return signed MR differences for prose and plots in the same orientation.

    When ``seeds`` is a dict, it receives (positive seeds, paired seeds) for each name.
    """
    first, _ = _index_s1(s1)
    second, _ = _index_s2(s2)
    effects = {}

    def add(name, row, reverse=False):
        mean_pp = row["mean_pp"]
        if "verdict" in row:
            assert row["confidence"] == .95
            lo, hi = row["interval_pp"]
            decision = row["verdict"] == "confirmed"
            source = row["name"]
        else:
            assert row["bh_family"] == "stage2_core"
            lo, hi = row["ci95_pp"]
            decision = row["reject_bh_005"]
            source = " ".join(row[k] for k in ("group", "dataset", "left", "right", "kind"))
        if reverse:
            mean_pp, lo, hi = -mean_pp, -hi, -lo
            source += " (reversed)"
        effects[name] = (mean_pp, lo, hi, decision, row.get("q_bh"), source)
        if seeds is not None:
            positive = row["negative_seeds"] if reverse else row["positive_seeds"]
            seeds[name] = (positive, row["n_seeds"])

    for ds, prefix in (("cub", "Cub"), ("aircraft", "Air"), ("cars", "Cars")):
        for suffix, key, left, right in [
            ("Pair", "P1_region_uniform_vs_vfixed", "RegKL", "VFixed"),
            ("Net", "region_uniform_vs_G_modern", "RegKL", "G_modern"),
            ("Mismatch", "vfixed_vs_G_modern", "VFixed", "G_modern"),
            ("Local", "P2_region_uniform_vs_donor", "RegKL", "Donor"),
            ("Borrow", "donor_vs_G_modern", "Donor", "G_modern"),
        ]:
            if ds == "cars":
                add(prefix + suffix, second["5b", ds, left, right, "paired"])
            else:
                add(prefix + suffix, first[f"p3_{ds}_{key}"])
                add("Swin" + prefix + suffix, second["5a", ds, left, right, "paired"])
        if ds == "cars":
            add("CarsPrior", second["5b", ds, "ClassMean", "G_modern", "paired"])
            add("CarsGap", second["5b", ds, "RegKL", "ClassMean", "paired"], True)
            add("CarsSmooth", second["5b", ds, "ClassMean", "G_modern_ls", "paired"])
        else:
            add(prefix + "Prior", second["W3", ds, "ClassMean", "Stage1/G_modern", "paired"])
            add(prefix + "Gap", second["W3", ds, "ClassMean", "Stage1/RegKL", "paired"])
            add(prefix + "Smooth", second["W3", ds, "G_modern_ls", "ClassMean", "paired"], True)
            add(prefix + "Recal", second["W4", ds, "train_update/recal", "train_update/raw", "paired"])
            add(prefix + "Sdd", first[f"p3_{ds}_P3_region_sdd_vs_region_uniform"])
    add("LocalInteraction", first["p3_interaction_P2_region_uniform_vs_donor"])
    add("BorrowInteraction", first["p3_interaction_donor_vs_G_modern"])
    add("SwinLocalInteraction", second["5a", "aircraft-cub", "RegKL", "Donor", "interaction"])
    add("SwinInteraction", second["5a", "aircraft-cub", "Donor", "G_modern", "interaction"])
    return effects


def aircraft_swap(s2):
    """Descriptive paired mean shared by the sensitivity text and Table S1."""
    def aircraft_mr(jobs, group, arm):
        return {j["seed"]: j["test_states"][j["selection_source"]]["macro_recall_pct"]
                for j in jobs if j["group"] == group and j["dataset"] == "aircraft" and j["arm"] == arm}

    swapped = aircraft_mr(s2["jobs"], "W2", "RegKL")
    baseline = aircraft_mr(s2["stage1_reference_jobs"], "Stage1", "G_modern")
    if not swapped or swapped.keys() != baseline.keys():
        raise ValueError("Aircraft swap and global baseline need matching seeds")
    return len(swapped), mean(swapped[s] - baseline[s] for s in swapped)


def cars_matched(cars):
    """Compare Cars cohorts with the same descriptive BH family on all three splits."""
    def primary(cohort):
        rows = [r for r in cars["schemes"][cohort]["contrasts"] if r["primary"]]
        pairs = {(r["left"], r["right"]): r for r in rows}
        if len(rows) != 28 or len(pairs) != len(rows):
            raise ValueError(f"Expected 28 distinct primary Cars contrasts in {cohort}")
        return pairs

    full = primary("full")
    filtered = {mask: primary("without_" + mask) for mask in ("S", "A")}
    if any(rows.keys() != full.keys() for rows in filtered.values()):
        raise ValueError("Cars primary comparisons differ between cohorts")

    # The archived full-split q values belong to the formal Stage 2 family.
    # Keep the descriptive adjustment separate and use only full-split p values.
    ordered = sorted(full, key=lambda pair: full[pair]["p_two_sided"])
    full_q = {}
    q = 1.0
    for rank, pair in reversed(list(enumerate(ordered, 1))):
        q = min(q, full[pair]["p_two_sided"] * len(full) / rank)
        full_q[pair] = q

    names = {"G_modern": "$G$", "G_modern_ls": "$G$+LS", "crop_replay_recal": "PreciseBN",
             "crop_replay_bn": r"Replay$_{\mathrm{bn}}$"}
    changes = {mask: [] for mask in filtered}
    lines = []
    for pair, row in full.items():
        label = " $-$ ".join(names.get(arm, arm) for arm in pair)
        base = row["mean_pp"]
        cells = [f"{base:+.3f}", f"{full_q[pair]:.4f}"]
        for mask, cohort in filtered.items():
            effect, q = cohort[pair]["mean_pp"], cohort[pair]["q_bh"]
            changed = (q <= cars["alpha"]) != (full_q[pair] <= cars["alpha"])
            if changed:
                changes[mask].append(label)
            mark = r"^{\dagger}" if changed else ""
            cells.extend([f"{effect:+.3f}", f"{effect - base:+.5f}", f"{q:.4f}{mark}"])
        lines.append(" & ".join([label, *(f"${v}$" for v in cells)]) + r" \\")
    return lines, changes


def prior_cars_rows(sensitivity, prior, cars):
    """Display the two Cars rows from the separate six-test class-prior family."""
    groups = ("full", "without_S", "without_A")
    rows = []
    for key in groups:
        scheme = sensitivity["schemes"][key]
        if scheme["n_images"] != cars["schemes"][key]["n_images"] or len(scheme["primary"]) != 2:
            raise ValueError(f"Unexpected Cars prior cohort: {key}")
        family = scheme["bh_family"]
        for actual, ref in zip(family, prior["primary"], strict=True):
            if any(actual[k] != ref[k] for k in ("dataset", "left", "right")):
                raise ValueError("Cars sensitivity differs from the frozen prior family")
            if ref["dataset"] != "cars" and actual["p_two_sided"] != ref["p_two_sided"]:
                raise ValueError("Non-Cars prior p value changed")
        for item, row in zip((x for x in family if x["dataset"] == "cars"), scheme["primary"], strict=True):
            if any(row[k] != v for k, v in item.items()):
                raise ValueError("Cars estimates and BH family disagree")
        rows.append(scheme["primary"])

    names = {"ClassMean": "ClassMean", "ClassMeanPerm": "Perm", "ClassMeanFlat": "Flat"}
    lines = []
    for ref, base, same, all_matches in zip(
            (r for r in prior["primary"] if r["dataset"] == "cars"), *rows, strict=True):
        if any(base[k] != ref[k] for k in ("mean_pp", "q_bh", "decision")):
            raise ValueError("Full Cars prior sensitivity differs from published estimates")
        label = names[base["left"]] + " $-$ " + names[base["right"]]
        cells = [f"{base['mean_pp']:+.3f}", f"{base['q_bh']:.4f}"]
        for item in (same, all_matches):
            mark = r"^{\dagger}" if (item["q_bh"] <= cars["alpha"]) != (base["q_bh"] <= cars["alpha"]) else ""
            cells.extend([f"{item['mean_pp']:+.3f}", f"{item['mean_pp'] - base['mean_pp']:+.5f}",
                          f"{item['q_bh']:.4f}{mark}"])
        lines.append(" & ".join([label, *(f"${v}$" for v in cells)]) + r" \\")
    return lines


def teacher_views(teacher, report):
    """Read validation MR from the teacher export and verify both follow-up views."""
    views = {"center_crop": teacher["val_global"]["macro_recall"],
             "full_frame": teacher["val_view_macro_recall"][0]}
    # The independent exports can differ in the final binary digit of a mean.
    if any(f"{100 * report['teacher_validation_mr'][key]:.2f}" != f"{100 * value:.2f}"
           for key, value in views.items()):
        raise ValueError("Displayed teacher MR differs from the full-frame follow-up")
    return views


def paper_numbers(s1, s2, config, freeze, prior, cars, prior_cars, native, swaps, teacher, air_teacher,
                  full_frame_freeze, full_frame_report, settings):
    lines = [_source_comments([STAGE1_REPORT, STAGE2_REPORT, PRIOR_CONFIG, PRIOR_FREEZE, PRIOR_REPORT])]

    def define(key, value):
        lines.append(rf"\newcommand{{\{key}}}{{{value}}}")

    for name, (m, lo, hi, _, q, source) in paper_effects(s1, s2).items():
        lines.append("% " + source)
        define(name, f"{m:+.2f}")
        define(name + "CI", _fmt_ci([lo, hi]).strip("$"))
        if q is not None:
            define(name + "Q", _fmt_q(q))
    lines.append(_source_comments([DECOMP_CUB_AIR, *SWAP_CONFIGS.values(), TEACHER_DINOV2_CUB,
                                    CARS_SENSITIVITY]))
    second_rows, _ = _index_s2(s2)
    cub_swap = second_rows["W2", "cub", "RegKL", "Donor", "paired"]
    define("CubSwapLocal", f"{cub_swap['mean_pp']:+.2f}")
    define("CubSwapLocalQ", _fmt_q(cub_swap["q_bh"]))
    delta = second_rows["W2", "cub", "RegKL", "Donor", "difference_of_differences"]
    if (cub_swap["bh_family"] != "stage2_core" or delta["bh_family"] is not None
            or delta["subtract"] != ["Stage1/RegKL", "Stage1/Donor"]):
        raise ValueError("Unexpected within-recipe or cross-recipe comparison")
    define("CubSwapDelta", f"{delta['mean_pp']:+.2f}")
    define("CubSwapDeltaP", f"p={delta['p_two_sided']:.6f}")
    # CUB with out-of-fold regional targets: paired contrasts and their change from the full-split head.
    for ref, key in (("VFixed", "OofCubPair"), ("Donor", "OofCubLocal")):
        row = second_rows["Tail A", "cub", "RegKL", ref, "paired"]
        change = second_rows["Tail A", "cub", "RegKL", ref, "difference_of_differences"]
        if row["bh_family"] != "stage2_core" or change["bh_family"] is not None:
            raise ValueError("Unexpected out-of-fold comparison family")
        define(key, f"{row['mean_pp']:+.2f}")
        define(key + "Q", _fmt_q(row["q_bh"]))
        define(key + "ChangeP", f"p={change['p_two_sided']:.2f}")
    air = _index_s1(s1)[0]["p3_aircraft_P2_region_uniform_vs_donor"]
    if min(air["per_seed"]["macro_recall_pp"]) <= 0 or air["verdict"] != "inconclusive":
        raise ValueError("Aircraft donor description requires positive seeds and an unresolved interval")
    define("AirLocalLower", f"{air['interval_pp'][0]:+.5f}")
    define("AirSwapNet", f"{aircraft_swap(s2)[1]:+.2f}")
    for ds, key in (("cub", "Cub"), ("aircraft", "Air")):
        cfg = swaps[ds]
        job, = (j for j in s2["jobs"] if j["run_name"] == cfg["run_name"])
        if (job["group"], job["dataset"], job["arm"]) != ("W2", ds, "RegKL"):
            raise ValueError("Swap configuration does not match the reported contrast")
        tau, = {float(re.search(r"_t(\d+p\d+)_", j["run_name"])[1].replace("p", "."))
                for j in s2["jobs"] if j["group"] == "W2" and j["dataset"] == ds}
        define(key + "SwapTau", f"{tau:.2f}")
        define(key + "NativeLambda", f"{native[ds]['coef_a']:.3f}")
        define(key + "SwapLambda", f"{cfg['coef_a']:.3f}")

    # View zero is the overview. Two ideal half-size crops overlap in area
    # exactly when their grid indices differ by less than two on both axes.
    n = len(teacher["val_view_macro_recall"]) - 1
    side = math.isqrt(n)
    if side != 3 or side * side != n:
        raise ValueError("Expected a three-by-three local grid")
    sites = [divmod(i, side) for i in range(n)]
    pairs = [(a, b) for a in sites for b in sites if a != b]
    define("GridPairs", len(pairs))
    define("GridOverlaps", sum(max(abs(x-u), abs(y-v)) < 2 for (x, y), (u, v) in pairs))

    full = cars["schemes"]["full"]
    if (not cars["full_reproduction"]["matched"]
            or full["n_images"] != s2["datasets"]["cars"]["counts"]["test"]
            or cars["full_reproduction"]["official_bh_family_size"] != s2["statistics"]["family_size"]
            or cars["alpha"] != s2["statistics"]["bh_alpha"]):
        raise ValueError("Cars sensitivity reference differs from the official design")
    labels = {"VFixed": "VFixed", "G_modern_ls": "$G$+LS", "ClassMean": "ClassMean"}
    size = sum(row["primary"] for row in full["contrasts"])
    define("CarsFamily", size)
    for mask in ("S", "A"):
        cohort = "without_" + mask
        changes = cars["comparison_to_official"][cohort]
        if cars["q_families"][cohort] != f"{size} Cars primary":
            raise ValueError("Unexpected Cars sensitivity family")
        affected = []
        for row in changes["significance_changes"]:
            left, right = row["comparison"].split(" − ")
            if left != "crop_replay_recal" or not row["full_significant"] or row["filtered_significant"]:
                raise ValueError("Unexpected direction or arm in the Cars sensitivity summary")
            affected.append(labels[right])
        key = "CarsWithout" + mask
        define(key + "Count", f"{cars['schemes'][cohort]['n_images']:,}".replace(",", "{,}"))
        define(key + "Direction", len(changes["direction_changes"]))
        define(key + "Decision", len(affected))
        define(key + "Affected", ", ".join(affected))

    matched, changes = cars_matched(cars)
    define("CarsMatchedRows", "\n".join(matched))
    lines.append(_source_comments([PRIOR_CARS_SENSITIVITY]))
    define("PriorCarsRows", "\n".join(prior_cars_rows(prior_cars, prior, cars)))
    for mask, affected in changes.items():
        define("CarsMatched" + mask + "Changes", len(affected))
        define("CarsMatched" + mask + "Affected", ", ".join(affected) or "---")

    _, initial = _index_s1(s1)
    _, second = _index_s2(s2)
    for ds, name in (("cub", "Cub"), ("aircraft", "Air")):
        for view in ("raw", "recal"):
            score = second["W4", ds, "train_update", view]["mean"]["macro_recall_pct"]
            define(name + "TrainBN" + view.capitalize(), f"{score:.2f}")
        replay = initial["modern_ft_mnv3l_bnfix", ds, "crop_replay_crop_bn_batch", "raw"]
        define(name + "ReplayBN", f"{replay['macro_recall_pct']:.2f}")
    for ds, name in (("cub", "Cub"), ("cars", "Cars"), ("aircraft", "Air")):
        item = s2["datasets"][ds]
        define(name + "Classes", item["classes"])
        for split, n in item["counts"].items():
            define(name + split.capitalize(), f"{n:,}".replace(",", "{,}"))
    stats = s2["statistics"]
    define("Draws", f"{stats['n_boot']:,}".replace(",", "{,}"))
    define("CoreSize", stats["family_size"])
    define("FdrLevel", stats["bh_alpha"])
    define("CoverageLevel", round(100 * stats["confidence"]))
    define("NumSeeds", len(freeze["seeds"]))
    define("TrainingSeeds", ", ".join(map(str, freeze["seeds"])))
    define("FirstTests", len(s1["contrasts"]))
    define("SecondTests", len(s2["contrasts"]))
    define("FirstJobs", len(s1["jobs"]))
    define("SecondJobs", len(s2["jobs"]))
    define("FirstRandom", s1["statistics"]["rng_seed"])
    define("SecondRandom", stats["rng_seed"])
    define("PriorRandom", freeze["statistics"]["rng_seed"])
    for ds, name in (("cub", "Cub"), ("cars", "Cars"), ("aircraft", "Air")):
        records = [j for j in freeze["jobs"] + freeze["anchors"] if j["dataset"] == ds]
        if not all(j["bit_equal"] and j["coef_a"].hex() == j["source_coef_a"].hex() for j in records):
            raise ValueError(f"ClassMean coefficient mismatch for {ds}")
        coefficient, = {j["coef_a"] for j in records}
        if coefficient != settings["modern_coef_a"]["mobilenet_v3_large"][ds]["regional"]:
            raise ValueError(f"Native and class-prior coefficients differ for {ds}")
        define(name + "Weight", f"{coefficient:.3f}")
        define(name + "WeightShort", f"{coefficient:.3f}")
    expected_runs = {j["run_name"] for j in freeze["jobs"] + freeze["anchors"]}
    if (prior["missing"] or prior["statistics"] != freeze["statistics"]
            or {j["run_name"] for j in prior["jobs"]} != expected_runs
            or len(prior["jobs"]) != len(expected_runs)
            or {a["run_name"] for a in prior["anchors"]} != {a["run_name"] for a in freeze["anchors"]}
            or len(prior["anchors"]) != len(freeze["anchors"])
            or not all(a["passed"] and not a["mismatch"] and a["epochs"] == config["epochs"]
                       and a["selected_epoch"] == a["reference_epoch"] for a in prior["anchors"])
            or s2["coverage"]["missing_development_runs"]
            or any(c["seed_ids"] != freeze["seeds"] for c in s2["contrasts"])):
        raise ValueError("The manuscript requires complete seed coverage and matching anchors")
    rows = []
    labels = {"ClassMean": "Identity", "ClassMeanPerm": "Shape"}
    for expected, row in zip(freeze["primary_bh_family"], prior["primary"], strict=True):
        if any(row[k] != v for k, v in expected.items()) or row["seed_ids"] != freeze["seeds"]:
            raise ValueError("Unexpected class-prior contrast or paired seeds")
        lo, hi = row["ci90_pp"]
        lower, upper = freeze["equivalence_bounds_pp"]
        decision = ("difference" if row["q_bh"] <= stats["bh_alpha"] else
                    "practical_equivalence" if lower < lo <= hi < upper else "unresolved")
        if row["decision"] != decision:
            raise ValueError("Class-prior decision disagrees with the frozen rule")
        rows.append(rf"{_DATASET_NAMES[row['dataset']]} & {labels[row['left']]} & "
                    rf"${row['mean_pp']:+.2f}$ & {_fmt_ci(row['ci95_pp'])} & ${_fmt_q(row['q_bh'])}$ \\")
    define("PriorRows", "\n".join(rows))
    define("PriorTests", len(freeze["primary_bh_family"]))
    primary, secondary = map(int, re.findall(r"(\d+)%", freeze["statistics"]["intervals"]))
    if primary != round(100 * stats["confidence"]):
        raise ValueError("Interval levels disagree")
    define("EquivCoverage", secondary)
    define("DirectionalAlpha", f"{(100-primary)/200:g}")
    define("SeedDF", len(freeze["seeds"]) - 1)
    define("MarginPP", freeze["equivalence_bounds_pp"][1])
    define("NumEpochs", config["epochs"])
    define("BatchCount", config["batch_size"])
    define("KdWeight", config["method_params"]["kd_weight"])
    define("ScaleFactor", config["method_params"]["scale_multiplier"])
    define("MobileRes", config["input_resolution"])
    if config["lr_scheduler"]["eta_min"] != 1e-6:
        raise ValueError("Unexpected cosine learning-rate minimum")
    define("MinLearningRate", r"10^{-6}")
    if (config["lr_head"], config["lr_encoder"], config["weight_decay"]) != (1e-3, 1e-4, 1e-4):
        raise ValueError("Unexpected learning rates or weight decay")
    define("LrHead", r"10^{-3}")
    define("LrEncoder", r"10^{-4}")
    define("WeightDecay", r"10^{-4}")
    lines.append(_source_comments([TRAINING_SETTINGS]))
    short = settings["short"]
    define("ShortEpochs", short["epochs"])
    define("LargeFrozenBlocks", short["trainable_stages"]["mobilenet_v3_large"])
    define("EffFrozenBlocks", short["trainable_stages"]["efficientnet_b0"])
    define("LabelSmoothing", settings["G_modern_ls"]["label_smoothing"])
    define("CalibrationSeed", settings["calibration"]["seed"])
    define("CalibrationBatches", settings["calibration"]["batches"])
    define("TeacherFolds", settings["teacher"]["folds"])
    grid = settings["teacher"]["lambda_grid"]
    if grid != [10.0 ** i for i in range(-6, 1)]:
        raise ValueError("Expected consecutive powers of ten for the teacher penalty")
    define("TeacherPenaltyGrid", r"\{10^{-6},10^{-5},\ldots,1\}")
    for ds, key in (("cub", "Cub"), ("aircraft", "Air")):
        if settings["modern_coef_a"]["mobilenet_v3_large"][ds]["swap"] != swaps[ds]["coef_a"]:
            raise ValueError(f"Temperature swap coefficient mismatch for {ds}")
        define(key + "SddLambda", f"{settings['region_sdd'][ds]['coef_a']:.3f}")
        for teacher_id in ("dinov2", "vitb16"):
            pair = settings["region_uniform_cal"][f"diag_D1_{ds}_{teacher_id}"]
            if pair["coef_a"] != pair["reference_coef_a"]:
                raise ValueError(f"Global calibration changed the regional weight for {ds}, {teacher_id}")
    for teacher_id, label in (("dinov2", "Dino"), ("vitb16", "Vit")):
        penalties = settings["teacher"]["selected_l2"][teacher_id]
        for ds, key in (("cub", "Cub"), ("aircraft", "Air"), ("cars", "Cars")):
            if ds == "cars" and teacher_id == "vitb16":
                continue
            exponent = grid.index(penalties[ds]) - 6
            define(label + key + "Penalty", rf"10^{{{exponent}}}")
    define("CubOofLambda", f"{settings['modern_coef_a']['mobilenet_v3_large']['cub']['oof']:.3f}")
    # students.py: _overview_head and ViewStudent. teacher.py: TeacherSpec input sizes.
    define("HeadWidth", 128)
    define("SmallFrozenBlocks", 8)
    define("DinoInput", 448)
    define("VitInput", 224)
    swin_res, = {j["input_resolution"] for j in s2["jobs"] if j["group"] == "5a"}
    define("SwinRes", swin_res)

    lines.append(_source_comments([FULL_FRAME_FREEZE, FULL_FRAME_REPORT]))
    ff_stats = full_frame_report["statistics"]
    if (full_frame_report["seeds"] != full_frame_freeze["seeds"]
            or full_frame_report["seeds"] != freeze["seeds"]
            or ff_stats != full_frame_freeze["plan"]["statistics"]
            or full_frame_report["jobs"]["failed"] != 0
            or full_frame_report["jobs"]["nan"] != 0
            or full_frame_report["jobs"]["retries"] != 0):
        raise ValueError("Full-frame teacher view report disagrees with frozen specification")
    ff_lo_bound, ff_hi_bound = ff_stats["equivalence_bounds_pp"]
    for key in ("P1", "P2"):
        row = full_frame_report["primary"][key]
        lo90, hi90 = row["ci90_pp"]
        expected_dec = (
            ("positive difference" if row["mean_pp"] > 0 else "negative difference")
            if row["q"] <= ff_stats["q_threshold"]
            else ("practically equivalent" if ff_lo_bound < lo90 <= hi90 < ff_hi_bound else "unresolved")
        )
        if row["decision"] != expected_dec:
            raise ValueError(f"Full-frame {key} decision disagrees with frozen rule")
    ff_p1 = full_frame_report["primary"]["P1"]
    ff_p2 = full_frame_report["primary"]["P2"]
    define("FullFrameTests", len(ff_stats["bh_family"]))
    define("FullFrameRandom", ff_stats["rng_seed"])
    define("FullFrameNet", f"{ff_p1['mean_pp']:+.2f}")
    define("FullFrameNetCI", _fmt_ci(ff_p1["ci95_pp"]).strip("$"))
    define("FullFrameNetCINinety", _fmt_ci(ff_p1["ci90_pp"]).strip("$"))
    define("FullFrameNetQ", _fmt_q(ff_p1["q"]))
    define("FullFrameInter", f"{ff_p2['mean_pp']:+.2f}")
    define("FullFrameInterCI", _fmt_ci(ff_p2["ci95_pp"]).strip("$"))
    define("FullFrameInterCINinety", _fmt_ci(ff_p2["ci90_pp"]).strip("$"))
    define("FullFrameInterQ", _fmt_q(ff_p2["q"]))
    define("FullFrameBaseDiff", f"{full_frame_report['descriptive']['G′ − G']['mean_pp']:+.2f}")
    define("FullFrameRegDiff", f"{full_frame_report['descriptive']['R′ − R']['mean_pp']:+.2f}")
    ff_abs = full_frame_report["absolute_mr_percent"]
    define("FullFrameGMR", f"{ff_abs['G']['mean']:.2f}")
    define("FullFrameRMR", f"{ff_abs['R']['mean']:.2f}")
    define("FullFrameGPrimeMR", f"{ff_abs['G_prime']['mean']:.2f}")
    define("FullFrameRPrimeMR", f"{ff_abs['R_prime']['mean']:.2f}")
    ff_tv = teacher_views(air_teacher, full_frame_report)
    define("FullFrameTeacherVal", f"{100 * ff_tv['full_frame']:.2f}")
    define("CenterCropTeacherVal", f"{100 * ff_tv['center_crop']:.2f}")
    return "\n".join(lines) + "\n"


def gcal_numbers(freeze, report):
    """Numerical commands for the calibrated center-crop baseline check (Gc arm)."""
    plan = freeze["plan"]
    seeds = plan["seeds"]
    stats = plan["statistics"]
    if (report["seeds"] != seeds or freeze["seeds"] != seeds or seeds != [101, 211, 307, 401, 503]
            or report["statistics"] != stats or stats["bh_family"] != ["P1", "P2", "P3", "P4"]
            or report["jobs"] != dict(training=10, inference=10, retries=0, failed=0, nan=0)
            or set(report["datasets"]) != set(plan["datasets"]) or len(freeze["pairs"]) != 10):
        raise ValueError("Gc report disagrees with frozen specification")
    lines = [_source_comments([GCAL_FREEZE, GCAL_REPORT])]

    def define(key, value):
        lines.append(rf"\newcommand{{\Gcal{key}}}{{{value}}}")

    define("Tests", len(stats["bh_family"]))
    define("Random", stats["rng_seed"])
    lower, upper = stats["equivalence_bounds_pp"]
    for dataset, label in (("aircraft", "Aircraft"), ("cub", "Cub")):
        data = report["datasets"][dataset]
        epochs = {p["seed"]: p["epoch"] for p in freeze["pairs"] if p["dataset"] == dataset}
        primary = {k: arms for k, (d, *arms) in plan["primary"].items() if d == dataset}
        if (sorted(epochs) != seeds or [epochs[s] for s in seeds] != data["selected_epochs"]
                or set(data["primary"]) != set(primary)):
            raise ValueError(f"Gc {dataset} pair or contrast mismatch")
        for arm in ("G", "R", "Gc"):
            define(label + arm + "MR", f"{data['absolute_mr_percent'][arm]['mean']:.2f}")
        for key, arms in primary.items():
            row = data["primary"][key]
            prefix = label + {("R", "Gc"): "Net", ("Gc", "G"): "Calibration"}[tuple(arms)]
            lo, hi = row["ci90_pp"]
            if row["q"] <= stats["q_threshold"]:
                decision = "positive difference" if row["mean_pp"] > 0 else "negative difference"
            else:
                decision = "practically equivalent" if lower < lo <= hi < upper else "unresolved"
            if row["decision"] != decision:
                raise ValueError(f"Gc {key} decision disagrees with frozen rule")
            define(prefix, f"{row['mean_pp']:+.2f}")
            define(prefix + "CI", _fmt_ci(row["ci95_pp"]).strip("$"))
            define(prefix + "CINinety", _fmt_ci(row["ci90_pp"]).strip("$"))
            define(prefix + "Q", _fmt_q(row["q"]))
            if row["wins"] + row["losses"] + row["tied_seeds"] != len(seeds):
                raise ValueError(f"Gc {key} seed counts disagree with the paired seeds")
            define(prefix + "Wins", row["wins"])
    return "\n".join(lines) + "\n"


def nine_numbers(freeze: dict, report: dict) -> str:
    """Numerical commands for the nine-site broadcast (G9) and symmetric calibration (Rcal) study."""
    plan = freeze["plan"]
    seeds = freeze["seeds"]
    stats = plan["statistics"]
    if (report["plan"] != plan or report["seeds"] != seeds or seeds != [101, 211, 307, 401, 503]
            or stats["root"] != 20270319 or stats["n_boot"] != 20000
            or report["jobs"] != dict(training=28, inference=25, repeats=3, retries=0, failed=0, nan=0)
            or set(report["datasets"]) != set(plan["datasets"])):
        raise ValueError("Nine-site report disagrees with frozen specification")
    repeats = {r["dataset"]: r for r in freeze["runs"] if r["arm"] == "repeat"}
    if (set(repeats) != set(plan["datasets"])
            or any(r["status"] != "completed" or r.get("identical_epochs") != 60 or r["seed"] != 101
                   for r in repeats.values())):
        raise ValueError("Nine-site native R s101 reproduction checks failed")
    lines = [_source_comments([NINE_FREEZE, NINE_REPORT])]

    def define(key, value):
        lines.append(rf"\newcommand{{\Nine{key}}}{{{value}}}")

    fam_a = report["families"]["A"]
    fam_b = report["families"]["B"]
    if len(fam_a) != 12 or len(fam_b) != 2:
        raise ValueError("Unexpected nine-site family sizes")
    for fam_name, rows in (("A", fam_a), ("B", fam_b)):
        if [[r["dataset"], r["left"], r["right"]] for r in rows] != plan["families"][fam_name]:
            raise ValueError(f"Nine-site family {fam_name} contrast order disagrees with plan")
        p_vals = [r["p"] for r in rows]
        for r, bh_q, by_q, holm_p in zip(rows, _adjust(p_vals, "bh"), _adjust(p_vals, "by"),
                                         _adjust(p_vals, "holm"), strict=True):
            lo90, hi90 = r["ci90_pp"]
            dec = (("positive" if r["mean_pp"] > 0 else "negative") if bh_q <= 0.05
                   else ("equivalent" if -0.5 < lo90 <= hi90 < 0.5 else "unresolved"))
            abs_mr = report["datasets"][r["dataset"]]["absolute_mr_percent"]
            if (r["decision"] != dec or abs(r["q"] - bh_q) > 1e-12
                    or abs(r["by"] - by_q) > 1e-12 or abs(r["holm"] - holm_p) > 1e-12
                    or abs((abs_mr[r["left"]]["mean"] - abs_mr[r["right"]]["mean"]) - r["mean_pp"]) > 1e-9
                    or r["wins"] + r["losses"] + r["tied_seeds"] != len(seeds)):
                raise ValueError(f"Nine-site family {fam_name} row disagrees with frozen rule: {r}")

    define("ATests", len(fam_a))
    define("BTests", len(fam_b))
    define("TotalTests", len(fam_a) + len(fam_b))
    define("Random", stats["root"])
    define("NewRuns", report["jobs"]["inference"])
    define("TotalJobs", report["jobs"]["training"])
    define("Repeats", report["jobs"]["repeats"])
    repeat_seed, = {row["seed"] for row in repeats.values()}
    define("RepeatSeed", repeat_seed)
    define("KDTemperature", re.search(r"\bT=(\d+)\b", plan["arms"]["G9"])[1])

    ds_labels = {"cub": "Cub", "aircraft": "Air", "cars": "Cars"}
    for ds, label in ds_labels.items():
        rep = repeats[ds]
        define(label + "RepeatEpoch", rep["epoch"])
        define(label + "RepeatValMR", f"{100 * rep['val_mr']:.2f}")
        abs_mr = report["datasets"][ds]["absolute_mr_percent"]
        define(label + "GNineMR", f"{abs_mr['G9']['mean']:.2f}")
        if "Rcal" in abs_mr:
            define(label + "RcalMR", f"{abs_mr['Rcal']['mean']:.2f}")
        desc = report["datasets"][ds]["descriptive"]
        for key, suffix in (("Rcal - R", "RcalVsR"), ("Rcal - G", "RcalVsG")):
            if key in desc:
                define(label + suffix, f"{desc[key]['mean_pp']:+.2f}")
                define(label + suffix + "Wins", desc[key]["wins"])

    kind_map = {("G9", "G"): "Struct", ("R", "G9"): "Reg", ("M", "G9"): "Mean", ("D", "G9"): "Donor"}
    for row in fam_a:
        prefix = ds_labels[row["dataset"]] + kind_map[row["left"], row["right"]]
        define(prefix, f"{row['mean_pp']:+.2f}")
        define(prefix + "CI", _fmt_ci(row["ci95_pp"]).strip("$"))
        define(prefix + "CINinety", _fmt_ci(row["ci90_pp"]).strip("$"))
        define(prefix + "Q", _fmt_q(row["q"]))
        define(prefix + "BYVal", f"{row['by']:#.2g}")
        define(prefix + "HolmVal", f"{row['holm']:#.2g}")
        define(prefix + "TPVal", f"{row['t_p']:#.2g}")
        define(prefix + "Wins", row["wins"])
        define(prefix + "Losses", row["losses"])

    for row in fam_b:
        prefix = ds_labels[row["dataset"]] + "Sym"
        define(prefix, f"{row['mean_pp']:+.2f}")
        define(prefix + "CI", _fmt_ci(row["ci95_pp"]).strip("$"))
        define(prefix + "CINinety", _fmt_ci(row["ci90_pp"]).strip("$"))
        define(prefix + "Q", _fmt_q(row["q"]))
        define(prefix + "Wins", row["wins"])

    return "\n".join(lines) + "\n"


def full_frame_cub_numbers(freeze, report, teacher):
    """Numerical commands for the CUB full-frame global teacher check."""
    plan = freeze["plan"]
    stats = plan["statistics"]
    seeds = freeze["seeds"]
    if (plan["dataset"] != "cub" or report["seeds"] != seeds or seeds != [101, 211, 307, 401, 503]
            or stats["bh_family"] != ["P1", "P2"] or len(freeze["pairs"]) != 2 * len(seeds)):
        raise ValueError("CUB full-frame report disagrees with frozen specification")
    absolute = {arm: report["absolute_mr_percent"][arm]["mean"] for arm in ("G", "R", "G_prime", "R_prime")}
    net = absolute["R_prime"] - absolute["G_prime"]
    observed = {"P1": net, "P2": net - (absolute["R"] - absolute["G"])}
    rows = report["primary"]
    ranked = sorted(stats["bh_family"], key=lambda k: rows[k]["p"])
    m, running = len(ranked), 1.0
    bh = {}
    for rank in range(m, 0, -1):
        key = ranked[rank - 1]
        running = min(running, rows[key]["p"] * m / rank)
        bh[key] = running
    lower, upper = stats["equivalence_bounds_pp"]
    for key in stats["bh_family"]:
        row = rows[key]
        lo, hi = row["ci90_pp"]
        if row["q"] <= stats["q_threshold"]:
            decision = "positive difference" if row["mean_pp"] > 0 else "negative difference"
        else:
            decision = "practically equivalent" if lower < lo <= hi < upper else "unresolved"
        if (row["decision"] != decision or abs(row["mean_pp"] - observed[key]) > 1e-9
                or abs(row["q"] - bh[key]) > 1e-12
                or row["wins"] + row["tied_seeds"] > len(seeds) or len(row["per_seed_pp"]) != len(seeds)):
            raise ValueError(f"CUB full-frame {key} disagrees with frozen rule")
    lines = [_source_comments([FULL_FRAME_CUB_FREEZE, FULL_FRAME_CUB_REPORT])]

    def define(key, value):
        lines.append(rf"\newcommand{{\FullFrameCub{key}}}{{{value}}}")

    define("Random", stats["rng_seed"])
    for key, label in (("P1", "Net"), ("P2", "Inter")):
        row = rows[key]
        define(label, f"{row['mean_pp']:+.2f}")
        define(label + "CI", _fmt_ci(row["ci95_pp"]).strip("$"))
        define(label + "CINinety", _fmt_ci(row["ci90_pp"]).strip("$"))
        define(label + "Q", _fmt_q(row["q"]))
        define(label + "Wins", row["wins"])
    define("BaseDiff", f"{report['descriptive']['G′ − G']['mean_pp']:+.2f}")
    define("RegDiff", f"{report['descriptive']['R′ − R']['mean_pp']:+.2f}")
    define("GMR", f"{absolute['G']:.2f}")
    define("RMR", f"{absolute['R']:.2f}")
    define("GPrimeMR", f"{absolute['G_prime']:.2f}")
    define("RPrimeMR", f"{absolute['R_prime']:.2f}")
    tv = teacher_views(teacher, freeze)
    define("TeacherVal", f"{100 * tv['full_frame']:.2f}")
    define("CenterTeacherVal", f"{100 * tv['center_crop']:.2f}")
    return "\n".join(lines) + "\n"


def stage1_holm_lost(s1, mult):
    """Validate the Stage 1 multiplicity sensitivity analysis and return the contrasts Holm does not retain."""
    settings = mult["settings"]
    rows = mult["contrasts"]
    primary = {c["name"]: c for c in s1["contrasts"] if c["tier"] == "primary"}
    if (settings["family"]["tier"] != "primary" or settings["n_boot"] != s1["statistics"]["n_boot"]
            or settings["root_seed"] != s1["statistics"]["rng_seed"]
            or settings["dataset_rng_seeds"] != s1["statistics"]["dataset_rng_seeds"]
            or settings["archive_check"]["status"] != "passed"
            or sorted(r["name"] for r in rows) != sorted(primary)):
        raise ValueError("Stage 1 multiplicity analysis disagrees with the Stage 1 report")
    alpha = settings["alpha"]
    m = len(rows)
    ranked = sorted(rows, key=lambda r: r["p_two_sided"])
    holm, running = {}, 0.0
    for rank, r in enumerate(ranked):
        running = max(running, min(1.0, (m - rank) * r["p_two_sided"]))
        holm[r["name"]] = running
    bh, running = {}, 1.0
    for rank in range(m, 0, -1):
        r = ranked[rank - 1]
        running = min(running, r["p_two_sided"] * m / rank)
        bh[r["name"]] = running
    for r in rows:
        ref = primary[r["name"]]
        claim = r["verdict"] in ("confirmed", "opposite")
        if (r["verdict"] != ref["verdict"] or abs(r["mean_pp"] - ref["mean_pp"]) > 1e-9
                or any(abs(a - b) > 1e-9 for a, b in zip(r["interval95_pp"], ref["interval_pp"]))
                or abs(r["p_holm"] - holm[r["name"]]) > 1e-12 or abs(r["q_bh"] - bh[r["name"]]) > 1e-12
                or r["verdict_survives_holm"] != ((r["p_holm"] <= alpha) if claim else None)
                or r["verdict_survives_bh"] != ((r["q_bh"] <= alpha) if claim else None)
                or not r["tie_robust"]):
            raise ValueError(f"Stage 1 multiplicity record disagrees: {r['id']}")
    return {r["name"] for r in rows if r["verdict_survives_holm"] is False}


def stage1_multiplicity_numbers(s1, mult):
    """Numerical commands for Holm and BH sensitivity of the Stage 1 primary interval decisions."""
    lost = stage1_holm_lost(s1, mult)
    rows = mult["contrasts"]
    claims = [r for r in rows if r["verdict"] in ("confirmed", "opposite")]
    lost_bh = [r for r in claims if not r["verdict_survives_bh"]]
    summary = mult["summary"]
    if (summary["n_contrasts"] != len(rows) or summary["n_nonnull_verdicts"] != len(claims)
            or summary["n_retained_holm"] != len(claims) - len(lost)
            or summary["n_retained_bh"] != len(claims) - len(lost_bh)
            or sorted(summary["lost_holm"]) != sorted(r["id"] for r in rows if r["name"] in lost)):
        raise ValueError("Stage 1 multiplicity summary disagrees with its records")
    # The text names the lost contrasts as crop replay against RegKL on CUB, outside the target substitutions.
    if any(r["pillar"] != "P2_bn_mismatch" or r["dataset"] != "cub"
           or "crop_bn_batch_vs_region_uniform" not in r["name"] for r in rows if r["name"] in lost):
        raise ValueError("Holm-lost Stage 1 contrasts differ from the description in the paper")
    lines = [_source_comments([STAGE1_REPORT, STAGE1_MULTIPLICITY])]

    def define(key, value):
        lines.append(rf"\newcommand{{\StageOne{key}}}{{{value}}}")

    define("Family", len(rows))
    define("Claims", len(claims))
    define("HolmKept", len(claims) - len(lost))
    define("BhKept", len(claims) - len(lost_bh))
    define("Alpha", mult["settings"]["alpha"])
    return "\n".join(lines) + "\n"


def _adjust(p: list[float], method: str) -> list[float]:
    """Holm, BH or BY adjusted p values in input order."""
    m = len(p)
    order = sorted(range(m), key=lambda i: (p[i], i))
    out = [1.0] * m
    if method == "holm":
        running = 0.0
        for rank, i in enumerate(order):
            running = max(running, min(1.0, (m - rank) * p[i]))
            out[i] = running
        return out
    scale = m * (sum(1 / i for i in range(1, m + 1)) if method == "by" else 1.0)
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, scale * p[i] / rank)
        out[i] = running
    return out


def sensitivity_numbers(s1: dict, s2: dict, prior: dict, seed_t: dict, s1_all: dict) -> str:
    """Commands for the class-prior BY and Holm checks, the paired-t check, the full Stage 1
    adjustment and the Stage 1 seed sets outside the main training seeds."""
    lines = [_source_comments([PRIOR_REPORT, SEED_T, STAGE1_ALL, STAGE1_REPORT])]

    def define(key, value):
        lines.append(rf"\newcommand{{\{key}}}{{{value}}}")

    alpha = s2["statistics"]["bh_alpha"]
    rows = prior["primary"]
    p = [r["p_two_sided"] for r in rows]
    if any(abs(q - r["q_bh"]) > 1e-12 for q, r in zip(_adjust(p, "bh"), rows)):
        raise ValueError("Recomputed class-prior BH disagrees with the archive")
    kept = {m: [(r["dataset"], r["left"]) for r, q in zip(rows, _adjust(p, m)) if q <= alpha]
            for m in ("bh", "by", "holm")}
    if kept["by"] or kept["holm"] != [("cub", "ClassMeanPerm")]:
        raise ValueError(f"Class-prior BY or Holm survivors differ from the description: {kept}")
    define("PriorBhKept", len(kept["bh"]))
    define("PriorByKept", len(kept["by"]))
    define("PriorHolmKept", len(kept["holm"]))

    effects = paper_effects(s1, s2)
    table1 = {(s + d + t) for s in ("", "Swin") for d in DATASET_KEYS.values() for t in TABLE1_LABELS.values()}
    summary = seed_t["summary"]
    second = summary["stage2_core"]
    family = [c for c in s2["contrasts"] if c["bh_family"] == "stage2_core"]
    if (seed_t["settings"]["degrees_of_freedom"] != 4 or second["n"] != len(family)
            or second["bootstrap_rejections"] != sum(c["reject_bh_005"] for c in family)):
        raise ValueError("Paired-t extract does not match the Stage 2 family")
    names = {r["id"]: r["name"] for r in seed_t["contrasts"]}
    lost_sources = {names[k] for k in second["lost_under_t"]}
    lost_cells = sorted(n for n, e in effects.items() if n in table1 and e[3] and e[5] in lost_sources)
    first_lost = {names[k] for k in summary["stage1_interval"]["lost_under_t"]}
    if lost_cells != ["CarsPair", "SwinCubBorrow", "SwinCubNet"] or any(
            effects[n][5] in first_lost for n in table1 if n in effects):
        raise ValueError(f"Table 1 cells lost under the paired t check differ from the description: {lost_cells}")
    define("TBhRejections", second["t_rejections"])
    define("TBhKept", second["bootstrap_retained_under_t"])
    define("TTableLost", len(lost_cells))
    define("TStageOneKept", summary["stage1_interval"]["retained_under_t"])
    define("TStageOneClaims", summary["stage1_interval"]["bootstrap_claims"])
    define("TPriorKept", summary["prior_bh"]["bootstrap_retained_under_t"])

    full = s1_all["summary"]
    if full["n_contrasts"] != len(s1["contrasts"]) or s1_all["settings"]["family"]["tier"] != "all":
        raise ValueError("The full Stage 1 adjustment must cover every Stage 1 contrast")
    by_id = {r["id"]: r for r in s1_all["contrasts"]}
    lost = {m: sorted(n for n in table1 if n in effects and effects[n][3] and any(
        by_id[k]["name"] == effects[n][5] for k in full[f"lost_{m}"])) for m in ("holm", "bh")}
    if lost != {"holm": ["AirBorrow"], "bh": []}:
        raise ValueError(f"Table 1 cells lost under the full Stage 1 adjustment differ: {lost}")
    define("StageOneAllClaims", full["n_nonnull_verdicts"])
    define("StageOneAllHolmKept", full["n_retained_holm"])
    define("StageOneAllBhKept", full["n_retained_bh"])

    sets: dict[tuple, int] = {}
    for c in s1["contrasts"]:
        seeds = tuple(c["per_seed"]["seed_ids"])
        sets[seeds] = sets.get(seeds, 0) + 1
    main = tuple(s2["contrasts"][0]["seed_ids"])
    other = sorted((s for s in sets if s != main), key=lambda s: s[0])
    if len(other) != 2 or other[0][:3] != (17, 29, 43):
        raise ValueError(f"Unexpected Stage 1 seed sets: {sorted(sets)}")
    for key, seeds in zip(("DevSeed", "VFourSeed"), other):
        define(key + "s", ", ".join(map(str, seeds)))
        define(key + "Tests", sets[seeds])
    return "\n".join(lines) + "\n"


def _seed_summary(diffs: dict) -> tuple[float, int]:
    """Mean paired difference and the number of seeds with a positive difference."""
    return mean(diffs.values()), sum(d > 0 for d in diffs.values())


def recipe_swap(s1, s2):
    """Descriptive paired differences from G under the native and swapped regional recipes."""
    def scores(jobs, group, ds, arm):
        return {j["seed"]: j["test_states"][j["selection_source"]]["macro_recall_pct"]
                for j in jobs if j["group"] == group and j["dataset"] == ds and j["arm"] == arm}

    effects = paper_effects(s1, s2)
    second, _ = _index_s2(s2)
    native_jobs, swap_jobs = s2["stage1_reference_jobs"], s2["jobs"]
    rows = {}
    for ds, key in (("cub", "Cub"), ("aircraft", "Air")):
        base = scores(native_jobs, "Stage1", ds, "G_modern")
        tau, = {float(re.search(r"_t(\d+p\d+)_", j["run_name"])[1].replace("p", "."))
                for j in swap_jobs if j["group"] == "W2" and j["dataset"] == ds}
        for recipe, jobs, group in (("native", native_jobs, "Stage1"), ("swap", swap_jobs, "W2")):
            arm = {name: scores(jobs, group, ds, name) for name in ("RegKL", "VFixed", "Donor")}
            if not base or any(a.keys() != base.keys() for a in arm.values()):
                raise ValueError(f"{ds} {recipe} arms need the paired seeds of G")
            rows[ds, recipe] = {
                "R-G": {s: arm["RegKL"][s] - base[s] for s in base},
                "V-G": {s: arm["VFixed"][s] - base[s] for s in base},
                "D-G": {s: arm["Donor"][s] - base[s] for s in base},
                "R-D": {s: arm["RegKL"][s] - arm["Donor"][s] for s in base},
            }
        rows[ds, "swap_tau"] = tau
        for contrast, suffix in (("R-G", "Net"), ("V-G", "Mismatch"), ("D-G", "Borrow"), ("R-D", "Local")):
            if abs(_seed_summary(rows[ds, "native"][contrast])[0] - effects[key + suffix][0]) > 1e-6:
                raise ValueError(f"{ds} native {contrast} disagrees with Stage 1")
        swap_local = second["W2", ds, "RegKL", "Donor", "paired"]["mean_pp"]
        if abs(_seed_summary(rows[ds, "swap"]["R-D"])[0] - swap_local) > 1e-6:
            raise ValueError(f"{ds} swapped RegKL - Donor disagrees with Stage 2")
    if abs(_seed_summary(rows["aircraft", "swap"]["R-G"])[0] - aircraft_swap(s2)[1]) > 1e-9:
        raise ValueError("Aircraft swapped RegKL - G disagrees with the sensitivity mean")
    return rows


def review_numbers(s1, s2):
    """Numerical commands for the recipe swap, calibration, crop replay and seed-count statements."""
    first, _ = _index_s1(s1)
    second, _ = _index_s2(s2)
    rows = recipe_swap(s1, s2)
    lines = [_source_comments([STAGE1_REPORT, STAGE2_REPORT])]

    def define(key, value):
        lines.append(rf"\newcommand{{\{key}}}{{{value}}}")

    for ds, key in (("cub", "Cub"), ("aircraft", "Air")):
        m, pos = _seed_summary(rows[ds, "swap"]["D-G"])
        define(key + "SwapBorrow", f"{m:+.2f}")
        define(key + "SwapBorrowPos", pos)
        m, pos = _seed_summary(rows[ds, "swap"]["V-G"])
        define(key + "SwapMismatch", f"{m:+.2f}")
    define("CubSwapNet", f"{_seed_summary(rows['cub', 'swap']['R-G'])[0]:+.2f}")
    for name, aircraft, cub in (("CommonLowTau", "swap", "native"), ("CommonHighTau", "native", "swap")):
        air_d, cub_d = rows["aircraft", aircraft]["D-G"], rows["cub", cub]["D-G"]
        m, pos = _seed_summary({s: air_d[s] - cub_d[s] for s in air_d})
        define(name + "Interaction", f"{m:+.2f}")
        define(name + "InteractionPos", pos)

    calibration = {
        "GcalTwentyAirCal": ("p4_d1_aircraft_dinov2_G_cal_vs_G", "inconclusive"),
        "GcalTwentyAirGap": ("p4_d1_aircraft_dinov2_G_cal_vs_region_uniform", "confirmed"),
        "GcalTwentyAirBoth": ("p4_d1_aircraft_dinov2_region_uniform_cal_vs_G_cal", "confirmed"),
        "GcalTwentyCubBoth": ("p4_d1_cub_dinov2_region_uniform_cal_vs_G_cal", "inconclusive"),
        "GcalTwentyVitAirBoth": ("p4_d1_aircraft_vitb16_region_uniform_cal_vs_G_cal", "inconclusive"),
        "GcalTwentyVitAirCal": ("p4_d1_aircraft_vitb16_G_cal_vs_G", "confirmed"),
        "GcalTwentyVitAirGap": ("p4_d1_aircraft_vitb16_G_cal_vs_region_uniform", "confirmed"),
        "MobileCubPrecise": ("p2_mnv3l_cub_val_recal_crop_replay_vs_region_uniform", "confirmed"),
        "MobileAirPrecise": ("p2_mnv3l_aircraft_val_recal_crop_replay_vs_region_uniform", "confirmed"),
        "EffCubNet": ("p2_effb0_cub_region_uniform_vs_G_modern_recal", "confirmed"),
        "EffAirNet": ("p2_effb0_aircraft_region_uniform_vs_G_modern_recal", "confirmed"),
        "EffCubPreciseVsG": ("p2_effb0_cub_val_recal_crop_replay_vs_G_modern_recal", "confirmed"),
        "EffAirPreciseVsG": ("p2_effb0_aircraft_val_recal_crop_replay_vs_G_modern_recal", "confirmed"),
    }
    for name, (source, verdict) in calibration.items():
        row = first[source]
        if row["verdict"] != verdict or row["confidence"] != .95:
            raise ValueError(f"{source} no longer matches the reported decision")
        ci = _fmt_ci(row["interval_pp"]).strip("$")
        if name not in ("EffCubPreciseVsG", "EffAirPreciseVsG"):
            define(name, f"{row['mean_pp']:+.2f}")
            define(name + "CI", ci)
    replay = {
        "SwinCubReplay": ("5a", "cub", "crop_replay", "RegKL"),
        "SwinAirReplay": ("5a", "aircraft", "crop_replay", "RegKL"),
        "CarsPrecise": ("5b", "cars", "crop_replay_recal", "RegKL"),
        "AirTrainBNRawVsG": ("W4", "aircraft", "train_update/raw", "Stage1/G_modern"),
        "AirTrainBNRecalVsG": ("W4", "aircraft", "train_update/recal", "Stage1/G_modern"),
    }
    for name, (group, ds, left, right) in replay.items():
        row = second[group, ds, left, right, "paired"]
        define(name, f"{row['mean_pp']:+.2f}")
        define(name + "CI", _fmt_ci(row["ci95_pp"]).strip("$"))
        define(name + "Q", _fmt_q(row["q_bh"]))

    seeds = {}
    paper_effects(s1, s2, seeds)
    for name in ("CubMismatch", "CubBorrow", "AirBorrow", "BorrowInteraction"):
        define(name + "Pos", seeds[name][0])
    return "\n".join(lines) + "\n"


def build_training_coefficients(settings):
    lines = [
        _source_comments([TRAINING_SETTINGS]),
        r"\begin{table}[!ht]", r"\centering\small", r"\begin{tabular}{@{}lccc@{}}", r"\toprule",
        r"Student & CUB & Aircraft & Cars \\", r"\midrule",
    ]
    for model, label in (("mobilenet_v3_large", "MNv3-L"), ("efficientnet_b0", "EffB0"), ("swin_t", "Swin-T")):
        weights = settings["modern_coef_a"][model]
        cells = [label]
        for ds in ("cub", "aircraft", "cars"):
            if ds == "cars" and model != "mobilenet_v3_large":
                cells.append("---")
                continue
            regional, replay = weights[ds]["regional"], weights[ds]["crop_replay"]
            if not all(math.isfinite(x) and x > 0 for x in (regional, replay)):
                raise ValueError(f"Invalid coefficient for {model} on {ds}")
            cells.append(f"{regional:.3f} / {replay:.3f}")
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}", ""])
    return "\n".join(lines)


def build_arm_means_table(s1, s2, decomp_ca, decomp_cars, swint_scores, sources):
    _, s1a = _index_s1(s1)
    _, s2a = _index_s2(s2)
    dec = {"cub": decomp_ca["cub"], "aircraft": decomp_ca["aircraft"], "cars": decomp_cars["cars"]}

    def first(group, ds, arm, state="recal"):
        return s1a[group, ds, arm, state]["macro_recall_pct"]

    def second(group, ds, arm, view):
        return s2a[group, ds, arm, view]["mean"]["macro_recall_pct"]

    mech, bnfix = "modern_ft_mnv3l_mech", "modern_ft_mnv3l_bnfix"
    mobile = [
        ("$G$", [first(mech, "cub", "G_modern"), first(mech, "aircraft", "G_modern"), second("5b", "cars", "G_modern", "recal")]),
        ("$G$+LS", [second("W3", "cub", "G_modern_ls", "recal"), second("W3", "aircraft", "G_modern_ls", "recal"), second("5b", "cars", "G_modern_ls", "recal")]),
        (r"\vf{}", [first(mech, "cub", "region_uniform_vfixed"), first(mech, "aircraft", "region_uniform_vfixed"), second("5b", "cars", "VFixed", "recal")]),
        (r"\don{}", [first(mech, "cub", "region_uniform_donor"), first(mech, "aircraft", "region_uniform_donor"), second("5b", "cars", "Donor", "recal")]),
        (r"\cmn{}", [second("W3", "cub", "ClassMean", "recal"), second("W3", "aircraft", "ClassMean", "recal"), second("5b", "cars", "ClassMean", "recal")]),
        (r"\reg{}", [first(bnfix, "cub", "region_uniform_val_recal"), first(bnfix, "aircraft", "region_uniform_val_recal"), second("5b", "cars", "RegKL", "recal")]),
        (r"\textsc{Replay}$_{\mathrm{bn}}$", [first(bnfix, "cub", "crop_replay_crop_bn_batch", "raw"), first(bnfix, "aircraft", "crop_replay_crop_bn_batch", "raw"), second("5b", "cars", "crop_replay_bn", "raw")]),
        ("PreciseBN", [first(bnfix, "cub", "crop_replay_val_recal"), first(bnfix, "aircraft", "crop_replay_val_recal"), second("5b", "cars", "crop_replay_recal", "recal")]),
    ]
    swin = [
        (label, [second("5a", "cub", arm, "raw"), second("5a", "aircraft", arm, "raw"), None])
        for label, arm in (("$G$", "G_modern"), (r"\vf{}", "VFixed"), (r"\don{}", "Donor"),
                           (r"\reg{}", "RegKL"), (r"\textsc{Replay}", "crop_replay"))
    ]
    means = {d: [mr for (ds, arm, _), (_, mr) in swint_scores.items() if (ds, arm) == (d, "M")]
             for d in ("cub", "aircraft")}
    swin.insert(3, (r"\cmn{}", [*(sum(v) / len(v) for v in means.values()), None]))
    order = ("cub", "aircraft", "cars")
    top1 = [100 * float(dec[ds]["true_top1"]["mean"]) for ds in order]
    taus = [float(dec[ds]["tau"]["mean"]) for ds in order]
    lines = [
        r"\begin{table}[t]", r"\centering\small", r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}llrrr@{}}",
        r"\toprule", r" & & CUB & Aircraft & Cars \\", r"\midrule",
        r"Teacher & Region top-1 (\%) & " + " & ".join(f"{v:.1f}" for v in top1) + r" \\",
        r" & Local $\tau$ & " + " & ".join(f"{v:.3f}" for v in taus) + r" \\",
        r" & MNv3-L $\lambda$ & $\CubWeightShort$ & $\AirWeightShort$ & $\CarsWeightShort$ \\",
        r"\midrule",
    ]
    for student, block in (("MNv3-L", mobile), ("Swin-T", swin)):
        if student == "Swin-T":
            lines.append(r"\midrule")
        best = [max(r[i] for _, r in block if r[i] is not None) if any(r[i] is not None for _, r in block) else None
                for i in range(3)]
        for i, (label, values) in enumerate(block):
            cells = [student if i == 0 else "", label]
            for v, top in zip(values, best):
                cells.append("--" if v is None else (rf"\textbf{{{v:.2f}}}" if v == top else f"{v:.2f}"))
            lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule", r"\end{tabular*}",
        r"\caption{Regional teacher and mean test macro recall (\%) over $\NumSeeds$ seeds. The teacher rows give "
        r"the top-1 accuracy of single DINOv2 regional targets on training images, the fitted local temperature "
        r"(Supplementary Table~S4) and the gradient-calibrated MNv3-L regional coefficient. Bold marks the highest arm for each student and dataset, and dashes denote "
        r"uncalibrated settings that were not run. Tables~\ref{tab:mechanism-main} and~S1 give the paired contrasts, and Figure~\ref{fig:class-mean} the calibrated tests.}",
        r"\label{tab:arm-means}", r"\end{table}", _source_comments(sources), "",
    ])
    return "\n".join(lines)


def _stage2_key(c: dict) -> tuple:
    return c["group"], c["dataset"], c["left"], c["right"], c["kind"]


def by_adjust(s2: dict) -> dict:
    """Benjamini-Yekutieli q values for the frozen Stage 2 family, after recomputing its BH q values."""
    family = [c for c in s2["contrasts"] if c["bh_family"] == "stage2_core"]
    m = len(family)
    if m != 95:
        raise ValueError("Stage 2 family needs 95 tests")
    harmonic = sum(1 / i for i in range(1, m + 1))
    order = sorted(range(m), key=lambda i: family[i]["p_two_sided"])
    bh, by = [1.0] * m, [1.0] * m
    run_bh = run_by = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        p = family[i]["p_two_sided"]
        run_bh = min(run_bh, m * p / rank)
        run_by = min(run_by, m * harmonic * p / rank)
        bh[i], by[i] = run_bh, min(run_by, 1.0)
    for c, q in zip(family, bh):
        if abs(q - c["q_bh"]) > 1e-12 or (q <= .05) != c["reject_bh_005"]:
            raise ValueError(f"Recomputed BH disagrees with the archived q for {_stage2_key(c)}")
    return {_stage2_key(c): q for c, q in zip(family, by)}


TABLE1_LABELS = {"RegKL - VFixed": "Pair", "VFixed - G": "Mismatch", "RegKL - G": "Net", "RegKL - Donor": "Local",
                 "Donor - G": "Borrow", "ClassMean - G": "Prior", "ClassMean - RegKL": "Gap"}
DATASET_KEYS = {"cub": "Cub", "aircraft": "Air", "cars": "Cars"}


def table1_by_losses(effects, by):
    """BH-supported Table 1 contrasts not retained under BY."""
    lost = []
    for name, (_, _, _, supported, q, source) in effects.items():
        if q is None or not supported or name not in {
                (s + d + t) for s in ("", "Swin") for d in DATASET_KEYS.values() for t in TABLE1_LABELS.values()}:
            continue
        key = tuple(source.replace(" (reversed)", "").split(" "))
        if by[key] > .05:
            lost.append(name)
    if sorted(lost) != ["CarsPair", "SwinAirMismatch", "SwinAirPair", "SwinCubBorrow", "SwinCubNet"]:
        raise ValueError(f"Unexpected Table 1 cells lost under BY: {lost}")
    return set(lost)


_SWINT_CONTRASTS = {("M", "G"): "Prior", ("M", "R"): "Gap", ("Rc", "Gc"): "CalNet",
                    ("Mc", "Gc"): "CalPrior", ("Rc", "Mc"): "CalAligned"}
_SWINT_ARMS = {"G": "G", "R": "R", "M": "M", "Gc": r"G_{\rm cal}", "Rc": r"R_{\rm cal}", "Mc": r"M_{\rm cal}"}


def swint_class_mean(report: dict) -> dict:
    """Index the registered Swin-T class-mean contrasts by the effect names used for Table 1."""
    rows = {}
    for r in (r for family in report["families"].values() for r in family):
        rows["Swin" + DATASET_KEYS[r["dataset"]] + _SWINT_CONTRASTS[r["left"], r["right"]]] = r
    if len(rows) != 10 or {f: len(v) for f, v in report["families"].items()} != {"native": 4, "calibrated": 6}:
        raise ValueError("Swin-T class-mean families are incomplete")
    for name, r in rows.items():
        expected = "unresolved" if r["q"] > .05 else "positive" if r["mean_pp"] > 0 else "negative"
        if r["decision"] != expected or len(r["per_seed_pp"]) != 5:
            raise ValueError(f"Swin-T class-mean decision disagrees with q for {name}")
    return rows


def table1_effects(s1: dict, s2: dict, swint: dict) -> tuple[dict, dict, set]:
    """Effects, seed counts and BY losses for every cell of Table 1 and the supplementary contrast chain."""
    seeds = {}
    effects = paper_effects(s1, s2, seeds)
    lost = table1_by_losses(effects, by_adjust(s2))
    for name, r in swint_class_mean(swint).items():
        if name.endswith(("CalNet", "CalPrior", "CalAligned")):
            continue
        supported = r["decision"] != "unresolved"
        effects[name] = (r["mean_pp"], *r["ci95_pp"], supported, r["q"],
                         f"swint_class_mean {r['dataset']} {r['left']} {r['right']}")
        seeds[name] = (r["wins"], len(r["per_seed_pp"]))
        if supported and r["by"] > .05:
            lost.add(name)
    return effects, seeds, lost


def swint_arm_scores(plan: dict, outcomes: dict, report: dict) -> dict:
    """Selected epoch and test MR (%) per dataset, arm and seed, checked against every registered contrast."""
    scores = {}
    for d in plan["datasets"]:
        for arm, seeds in plan["reuse"][d].items():
            for s, r in seeds.items():
                scores[d, arm, int(s)] = (r["epoch"], r["mr_pct"])
        for r in outcomes["datasets"][d]["selections"]:
            scores[d, r["arm"], r["seed"]] = (r["epoch"], 100 * r["mr"])
    if set(scores) != {(d, a, s) for d in plan["datasets"] for a in _SWINT_ARMS for s in plan["seeds"]}:
        raise ValueError("Swin-T class-mean runs are incomplete")
    for r in (r for family in report["families"].values() for r in family):
        for s, diff in zip(plan["seeds"], r["per_seed_pp"], strict=True):
            if abs(scores[r["dataset"], r["left"], s][1] - scores[r["dataset"], r["right"], s][1] - diff) > 1e-9:
                raise ValueError("Swin-T recalls disagree with a paired difference")
    return scores


_SWINT_CHANGES = {"baseline": ("BaseShift", r"G_{\rm cal} - G"), "aligned": ("AlignShift", r"R_{\rm cal} - R"),
                  "net_gain": ("NetShift", r"\Delta(R - G)")}


def swint_calibration_change(change: dict, scores: dict) -> dict:
    """Post hoc calibration effects by macro name, with each paired mean recomputed from the arm recalls."""
    rows = {}
    for r in change["contrasts"]:
        diffs = [sum(w * scores[r["dataset"], a, s][1] for a, w in r["weights"].items()) for s in change["seeds"]]
        if (max(abs(x - y) for x, y in zip(diffs, r["per_seed_pp"], strict=True)) > 1e-9
                or abs(sum(diffs) / len(diffs) - r["mean_pp"]) > 1e-9 or sum(x > 0 for x in diffs) != r["wins"]):
            raise ValueError(f"Swin-T calibration change disagrees with the recalls: {r['dataset']} {r['contrast']}")
        rows["Swin" + DATASET_KEYS[r["dataset"]] + _SWINT_CHANGES[r["contrast"]][0]] = r
    if len(rows) != 6 or change["status"] != "post hoc, unadjusted":
        raise ValueError("Swin-T calibration change is incomplete")
    return rows


def swint_calibration_change_numbers(rows: dict) -> str:
    macros = {}
    for name, r in rows.items():
        macros[name] = f"{r['mean_pp']:+.2f}"
        macros[name + "CI"] = _fmt_ci(r["ci95_pp"]).strip("$")
        macros[name + "P"] = _fmt_q(r["p"]).replace("q", "p", 1)
        macros[name + "Pos"] = r["wins"]
    return "".join(rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in macros.items())


def swint_class_mean_numbers(plan: dict, report: dict) -> str:
    macros = {"SwinMeanNativeTests": len(report["families"]["native"]),
              "SwinMeanCalTests": len(report["families"]["calibrated"]),
              "SwinMeanRandom": plan["statistics"]["root"],
              "SwinMeanNewRuns": len(plan["datasets"]) * len(plan["new_arms"]) * len(plan["seeds"]),
              "SwinMeanReusedRuns": sum(len(seeds) for d in plan["reuse"].values() for seeds in d.values())}
    for name, r in swint_class_mean(report).items():
        macros[name] = f"{r['mean_pp']:+.2f}"
        macros[name + "CI"] = _fmt_ci(r["ci95_pp"]).strip("$")
        macros[name + "Q"] = _fmt_q(r["q"])
        macros[name + "Pos"] = r["wins"]
    return "".join(rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in macros.items())


def build_swint_class_mean_table(report: dict, change: dict, sources: list[Path]) -> str:
    lines = [
        r"\begin{table}[!ht]", r"\centering", r"\footnotesize\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular}{@{}llrrrrrrrrl@{}}", r"\toprule",
        r"Contrast & Dataset & pp & 95\% CI & 90\% CI & $+/5$ & $p$ & BH $q$ & BY & Holm & Decision \\",
    ]
    for family, title in (("native", r"Uncalibrated global target"), ("calibrated", r"Calibrated global target")):
        rows = report["families"][family]
        lines += [r"\midrule", rf"\multicolumn{{11}}{{@{{}}l}}{{{title} ({len(rows)}-test BH family)}} \\"]
        for r in rows:
            value = f"{r['mean_pp']:+.2f}"
            if r["decision"] != "unresolved":
                value = r"\mathbf{" + value + "}" + (r"^{\circ}" if r["by"] > .05 else "")
            lines.append(" & ".join([
                f"${_SWINT_ARMS[r['left']]} - {_SWINT_ARMS[r['right']]}$", _DATASET_NAMES[r["dataset"]], f"${value}$",
                _fmt_ci(r["ci95_pp"]), _fmt_ci(r["ci90_pp"]), f"{r['wins']}/5",
                *(f"{r[k]:.5f}" for k in ("p", "q", "by", "holm")), r["decision"]]) + r" \\")
    lines += [r"\midrule", r"\multicolumn{11}{@{}l}{Effect of calibrating the global target (post hoc)} \\"]
    for r in sorted(change.values(), key=lambda r: list(DATASET_KEYS).index(r["dataset"])):
        lines.append(" & ".join([
            f"${_SWINT_CHANGES[r['contrast']][1]}$", _DATASET_NAMES[r["dataset"]], f"${r['mean_pp']:+.2f}$",
            _fmt_ci(r["ci95_pp"]), _fmt_ci(r["ci90_pp"]), f"{r['wins']}/5", f"{r['p']:.5f}",
            "--", "--", "--", "--"]) + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabular}",
        r"\caption{Swin-T class-mean contrasts in test macro recall. Each family spans both datasets "
        r"($q\le\FdrLevel$). $+/5$ counts positive paired differences. Bold marks BH support; every supported "
        r"contrast is also retained under BY and Holm. The last panel was added after all results were known. It "
        r"has unadjusted $p$ values and no decisions, and $\Delta(R-G)=(R_{\rm cal}-G_{\rm cal})-(R-G)$.}",
        r"\label{tab:swint-class-mean}", r"\end{table}", _source_comments(sources), "",
    ]
    if any(max(r["by"], r["holm"]) > .05 for f in report["families"].values() for r in f
           if r["decision"] != "unresolved"):
        raise ValueError("The Swin-T caption states that BY and Holm retain every supported contrast")
    return "\n".join(lines)


def build_swint_class_mean_seeds_table(plan: dict, scores: dict, sources: list[Path]) -> str:
    seeds = plan["seeds"]
    lines = [
        r"\begin{table}[!ht]", r"\centering\footnotesize", r"\begin{tabular}{@{}ll" + "r" * (len(seeds) + 1) + r"@{}}",
        r"\toprule", "Dataset & Arm & " + " & ".join(f"Seed {s}" for s in seeds) + r" & Mean \\",
    ]
    for d in plan["datasets"]:
        lines.append(r"\midrule")
        for i, (arm, tex) in enumerate(_SWINT_ARMS.items()):
            runs = [scores[d, arm, s] for s in seeds]
            lines.append(" & ".join([_DATASET_NAMES[d] if i == 0 else "", f"${tex}$",
                                     *(f"{mr:.2f} ({epoch})" for epoch, mr in runs),
                                     f"{sum(mr for _, mr in runs) / len(runs):.2f}"]) + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabular}",
        r"\caption{Swin-T test macro recall (\%) with the selected epoch in parentheses. $G$ and $R$ are the "
        r"Stage~2 runs.}",
        r"\label{tab:swint-class-mean-seeds}", r"\end{table}", _source_comments(sources), "",
    ]
    return "\n".join(lines)


_STUDENT_NAMES = {"mnv3l": "MNv3-L", "swint": "Swin-T"}


def cars_calibrated(plan: dict, outcomes: dict, report: dict, weight: float) -> tuple[dict, dict]:
    """Registered calibrated Cars contrasts by effect name, and selected epoch and test MR (%) per run."""
    scores = {(r["student"], r["arm"], r["seed"]): (r["epoch"], 100 * r["mr"]) for r in outcomes["selections"]}
    if set(scores) != {(s, a, k) for s in plan["students"] for a in plan["arms"] for k in plan["seeds"]}:
        raise ValueError("Calibrated Cars runs are incomplete")
    rows = {}
    for r in report["family"]:
        name = ("Swin" if r["student"] == "swint" else "") + "Cars" + _SWINT_CONTRASTS[r["left"], r["right"]]
        rows[name] = r
        expected = "unresolved" if r["q"] > .05 else "positive" if r["mean_pp"] > 0 else "negative"
        if r["decision"] != expected:
            raise ValueError(f"Calibrated Cars decision disagrees with q for {name}")
        for s, diff in zip(plan["seeds"], r["per_seed_pp"], strict=True):
            if abs(scores[r["student"], r["left"], s][1] - scores[r["student"], r["right"], s][1] - diff) > 1e-9:
                raise ValueError(f"Calibrated Cars recalls disagree with a paired difference for {name}")
    if weight != plan["regional_weight"]["mnv3l"]:
        raise ValueError("Calibrated MNv3-L runs on Cars must keep the native regional coefficient")
    if len(rows) != 6 or len(report["both_tests"]) != 6:
        raise ValueError("The calibrated Cars family or the six student-dataset pairs are incomplete")
    passed = [sum(p[k] is True or p[k] == "positive" for p in report["both_tests"].values())
              for k in ("global_kd", "class_mean", "both")]
    if passed != [3, 2, 0] or report["passed"] != 0:
        raise ValueError(f"The paper states that 3, 2 and 0 of six pairs pass the first, second and both tests: {passed}")
    lost = {n for n, r in rows.items() if r["decision"] != "unresolved" and r["by"] > .05}
    if lost != {"CarsCalNet", "CarsCalAligned"}:
        raise ValueError(f"Unexpected calibrated Cars contrasts lost under BY: {sorted(lost)}")
    return rows, scores


def require_class_mean_wins(audit: dict, swint: dict, cars: dict) -> None:
    """The text states that the class mean beats calibrated global distillation in four of six pairs."""
    rows = [r for r in audit["families"]["calibrated_mean"] if r["name"] == "Mc-Gcal"]
    rows += [r for r in swint["families"]["calibrated"] + cars["family"] if (r["left"], r["right"]) == ("Mc", "Gc")]
    wins = [r for r in rows if r["decision"] == "positive"]
    if len(rows) != 6 or len(wins) != 4 or any(max(r["by"], r["holm"]) > .05 for r in wins):
        raise ValueError("The class mean must beat calibrated global distillation in four of six pairs under BY and Holm")


def cars_calibrated_numbers(plan: dict, rows: dict, scores: dict) -> str:
    macros = {"CarsCalTests": len(rows), "CarsCalRuns": len(scores), "CarsCalRandom": plan["statistics"]["root"],
              "CarsCalSwinWeight": f"{plan['regional_weight']['swint']:.3f}"}
    for name, r in rows.items():
        macros[name] = f"{r['mean_pp']:+.2f}"
        macros[name + "CI"] = _fmt_ci(r["ci95_pp"]).strip("$")
        macros[name + "Q"] = _fmt_q(r["q"])
        macros[name + "Pos"] = r["wins"]
        if name.endswith("CalAligned"):  # The text gives the lead of the class mean, M minus R.
            lead = name.replace("CalAligned", "CalLead")
            macros[lead] = f"{-r['mean_pp']:+.2f}"
            macros[lead + "CI"] = _fmt_ci([-v for v in reversed(r["ci95_pp"])]).strip("$")
            macros[lead + "Pos"] = r["losses"]
    return "".join(rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in macros.items())


def build_cars_calibrated_table(plan: dict, report: dict, sources: list[Path]) -> str:
    lines = [
        r"\begin{table}[!ht]", r"\centering", r"\footnotesize\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular}{@{}llrrrrrrrrl@{}}", r"\toprule",
        r"Student & Contrast & pp & 95\% CI & 90\% CI & $+/5$ & $p$ & BH $q$ & BY & Holm & Decision \\",
    ]
    for student in plan["students"]:
        lines.append(r"\midrule")
        for i, r in enumerate(r for r in report["family"] if r["student"] == student):
            value = f"{r['mean_pp']:+.2f}"
            if r["decision"] != "unresolved":
                value = r"\mathbf{" + value + "}" + (r"^{\circ}" if r["by"] > .05 else "")
            lines.append(" & ".join([
                _STUDENT_NAMES[student] if i == 0 else "", f"${_SWINT_ARMS[r['left']]} - {_SWINT_ARMS[r['right']]}$",
                f"${value}$", _fmt_ci(r["ci95_pp"]), _fmt_ci(r["ci90_pp"]), f"{r['wins']}/5",
                *(f"{r[k]:.5f}" for k in ("p", "q", "by", "holm")), r["decision"]]) + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabular}",
        r"\caption{Calibrated contrasts on Cars in test macro recall. One BH family spans both students "
        r"($q\le\FdrLevel$). $+/5$ counts positive paired differences. Bold marks BH support, and $^{\circ}$ marks "
        r"support lost under BY. Holm loses the same two contrasts.}",
        r"\label{tab:cars-calibrated}", r"\end{table}", _source_comments(sources), "",
    ]
    if any((r["by"] > .05) != (r["holm"] > .05) for r in report["family"]):
        raise ValueError("The calibrated Cars caption states that BY and Holm lose the same contrasts")
    return "\n".join(lines)


def build_cars_calibrated_seeds_table(plan: dict, scores: dict, sources: list[Path]) -> str:
    seeds = plan["seeds"]
    lines = [
        r"\begin{table}[!ht]", r"\centering\footnotesize", r"\begin{tabular}{@{}ll" + "r" * (len(seeds) + 1) + r"@{}}",
        r"\toprule", "Student & Arm & " + " & ".join(f"Seed {s}" for s in seeds) + r" & Mean \\",
    ]
    for student in plan["students"]:
        lines.append(r"\midrule")
        for i, arm in enumerate(plan["arms"]):
            runs = [scores[student, arm, s] for s in seeds]
            lines.append(" & ".join([_STUDENT_NAMES[student] if i == 0 else "", f"${_SWINT_ARMS[arm]}$",
                                     *(f"{mr:.2f} ({epoch})" for epoch, mr in runs),
                                     f"{sum(mr for _, mr in runs) / len(runs):.2f}"]) + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabular}",
        r"\caption{Calibrated Cars test macro recall (\%) with the selected epoch in parentheses.}",
        r"\label{tab:cars-calibrated-seeds}", r"\end{table}", _source_comments(sources), "",
    ]
    return "\n".join(lines)


def review_numbers_extra(s1, s2, equivalence):
    """Commands for the BY sensitivity, the post hoc equivalence check and the label-smoothing contrasts."""
    second, _ = _index_s2(s2)
    effects = paper_effects(s1, s2)
    lines = [_source_comments([STAGE1_REPORT, STAGE2_REPORT, EQUIVALENCE])]

    def define(key, value):
        lines.append(rf"\newcommand{{\{key}}}{{{value}}}")

    by = by_adjust(s2)
    family = [c for c in s2["contrasts"] if c["bh_family"] == "stage2_core"]
    define("BhRejections", sum(c["reject_bh_005"] for c in family))
    define("ByRejections", sum(by[_stage2_key(c)] <= .05 for c in family))
    table1_by_losses(effects, by)
    for name in ("CubPrior", "AirPrior", "CarsPrior"):
        _, _, _, supported, q, source = effects[name]
        if not supported or by[tuple(source.split(" "))] > .05:
            raise ValueError(f"{name} should remain supported under BY")

    if equivalence["margin_pp"] != 0.5 or equivalence["rng_root"] != s2["statistics"]["rng_seed"]:
        raise ValueError("Equivalence extract uses other settings")
    unresolved = 0
    for row in equivalence["rows"].values():
        name = ("Swin" if row["student"] == "Swin-T" else "") + DATASET_KEYS[row["dataset"]] + TABLE1_LABELS[row["contrast"]]
        mean_pp, lo, hi, supported, _, _ = effects[name]
        if max(abs(mean_pp - row["mean_pp"]), abs(lo - row["ci95_pp"][0]), abs(hi - row["ci95_pp"][1])) > 2e-6:
            raise ValueError(f"Equivalence extract disagrees with the report for {name}")
        if row["equivalent"]:
            raise ValueError(f"{name} now meets the equivalence margin; revise the text")
        unresolved += not supported
        if name == "CubNet":
            define("CubNetCINinety", _fmt_ci(row["ci90_pp"]).strip("$"))
    define("TableOneUnresolved", unresolved)

    for name, key, reverse in (
        ("CubLsReg", ("W3", "cub", "G_modern_ls", "Stage1/RegKL", "paired"), False),
        ("AirLsReg", ("W3", "aircraft", "G_modern_ls", "Stage1/RegKL", "paired"), False),
        ("CarsLsReg", ("5b", "cars", "RegKL", "G_modern_ls", "paired"), True),
    ):
        row = second[key]
        define(name, f"{-row['mean_pp'] if reverse else row['mean_pp']:+.2f}")
        define(name + "Q", _fmt_q(row["q_bh"]))
        define(name + "Pos", row["negative_seeds"] if reverse else row["positive_seeds"])
    return "\n".join(lines) + "\n"


def _cell(mean_pp: float, positive: int, supported: bool) -> str:
    value = rf"\mathbf{{{mean_pp:+.2f}}}" if supported else f"{mean_pp:+.2f}"
    return rf"${value}_{{\,{positive}}}$"


def build_gcal_tables(s1, s2, freeze, report, nine_freeze, nine_report, sources):
    first, _ = _index_s1(s1)
    seeds = {}
    effects = paper_effects(s1, s2, seeds)
    gcal_numbers(freeze, report)  # validates the follow-up against its frozen plan
    nine_numbers(nine_freeze, nine_report)  # validates Family B against its frozen plan
    q_max = freeze["plan"]["statistics"]["q_threshold"]
    fam_b = {r["dataset"]: r for r in nine_report["families"]["B"]}

    def stage1(name, reverse=False):
        row = first[name]
        values = row["per_seed"]["macro_recall_pp"]
        mean_pp = -row["mean_pp"] if reverse else row["mean_pp"]
        positive = sum((v < 0) if reverse else (v > 0) for v in values)
        if len(values) != 5:
            raise ValueError(f"{name} needs five paired seeds")
        return _cell(mean_pp, positive, row["verdict"] == "confirmed")

    def follow_up(dataset, arms):
        data = report["datasets"][dataset]
        key, = [k for k, (d, *a) in freeze["plan"]["primary"].items() if d == dataset and tuple(a) == arms]
        row = data["primary"][key]
        return _cell(row["mean_pp"], row["wins"], row["q"] <= q_max)

    def sym_cal(dataset):
        row = fam_b[dataset]
        return _cell(row["mean_pp"], row["wins"], row["decision"] == "positive")

    lines = [
        r"\begin{table}[t]", r"\centering\small", r"\setlength{\tabcolsep}{1.5pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}llrrrr@{}}",
        r"\toprule", r"Epochs, teacher & Data & $R\!-\!G$ & $G_{\rm cal}\!-\!G$ & "
        r"$R\!-\!G_{\rm cal}$ & $R_{\rm cal}\!-\!G_{\rm cal}$ \\", r"\midrule",
    ]
    for i, (ds, key) in enumerate((("cub", "Cub"), ("aircraft", "Air"))):
        mean_pp, _, _, supported, _, _ = effects[key + "Net"]
        lines.append(" & ".join([r"\NumEpochs, DINOv2" if i == 0 else "", _DATASET_NAMES[ds],
                                 _cell(mean_pp, seeds[key + "Net"][0], supported),
                                 follow_up(ds, ("Gc", "G")), follow_up(ds, ("R", "Gc")),
                                 sym_cal(ds)]) + r" \\")
    for teacher, label in (("dinov2", r"\ShortEpochs, DINOv2"), ("vitb16", r"\ShortEpochs, ViT-B/16")):
        lines.append(r"\midrule")
        for i, ds in enumerate(("cub", "aircraft")):
            base = f"p4_d1_{ds}_{teacher}_"
            lines.append(" & ".join([label if i == 0 else "", _DATASET_NAMES[ds],
                                     stage1(base + "region_uniform_vs_G"), stage1(base + "G_cal_vs_G"),
                                     stage1(base + "G_cal_vs_region_uniform", reverse=True),
                                     stage1(base + "region_uniform_cal_vs_G_cal")]) + r" \\")
    lines.extend([
        r"\bottomrule", r"\end{tabular*}",
        r"\caption{MNv3-L calibration. Differences (pp) show positive seed counts in subscripts "
        r"and supported effects in bold. At \NumEpochs{} epochs the middle two contrasts share a BH "
        r"family and the last has its own. Other cells use Stage~1 intervals. "
        r"Supplementary Table~S14 gives per-seed recalls and selected epochs of the \NumEpochs-epoch calibrated runs.}",
        r"\label{tab:gcal}", r"\end{table}", _source_comments(sources), "",
    ])
    main = "\n".join(lines)
    lines = [
        r"\begin{table}[!ht]", r"\centering\small",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular*}{0.78\linewidth}{@{\extracolsep{\fill}}lrrrr@{}}",
        r"\toprule", r"& \multicolumn{2}{c}{CUB} & \multicolumn{2}{c}{Aircraft}\\",
        r"Seed & $G_{\rm cal}$ & $R_{\rm cal}$ & $G_{\rm cal}$ & $R_{\rm cal}$\\", r"\midrule",
    ]
    for i, seed in enumerate(freeze["seeds"]):
        cells = [str(seed)]
        for ds in ("cub", "aircraft"):
            for arm in ("Gcal", "Rcal"):
                row = nine_report["datasets"][ds]["absolute_mr_percent"][arm]
                records = freeze["pairs"] if arm == "Gcal" else [
                    x for x in nine_freeze["runs"] if x["arm"] == arm]
                run, = [x for x in records if (x["dataset"], x["seed"]) == (ds, seed)]
                if row["seeds"][i] != seed or row["epochs"][i] != run["epoch"]:
                    raise ValueError("Calibrated seed or selected epoch mismatch")
                cells.append(rf'{row["per_seed"][i]:.2f} ({run["epoch"]})')
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\midrule", r"Mean & $\GcalCubGcMR$ & $\NineCubRcalMR$ & $\GcalAircraftGcMR$ & $\NineAirRcalMR$\\",
        r"Paired CI & \multicolumn{2}{c}{$\NineCubSymCI$} & \multicolumn{2}{c}{$\NineAirSymCI$}\\",
        r"Matched $q$ & \multicolumn{2}{c}{$\NineCubSymQ$} & \multicolumn{2}{c}{$\NineAirSymQ$}\\",
        r"\bottomrule", r"\end{tabular*}",
        r"\caption{MNv3-L test macro recall (\%) and selected epoch in parentheses for each "
        r"\NumEpochs-epoch calibrated run. Paired $\CoverageLevel\%$ intervals (pp) and $q$ refer to "
        r"$R_{\rm cal}-G_{\rm cal}$.}",
        r"\label{tab:gcal-seeds}", r"\end{table}", _source_comments(sources), "",
    ])
    return main, "\n".join(lines)


def _upper_bound(pairs) -> str:
    """Round the largest absolute difference in unrounded percentage points upward."""
    gaps = (abs(Decimal(str(a)) - Decimal(str(b))) for a, b in pairs)
    return str(max(gaps).quantize(Decimal("0.01"), rounding=ROUND_CEILING))


def _top1_bound(blocks: list[tuple[str, list]]) -> str:
    return _upper_bound(
        (cell["accuracy_pct"], cell["macro_recall_pct"])
        for _, rows in blocks for _, cells, _ in rows for cell in cells if cell is not None
    )


def _rank_block(rows_list: list, col_widths: list[int]) -> list[tuple[str, str, bool]]:
    """Rank MR and NLL using the same unrounded records as the caption."""
    ranks, lowest = [], []
    for i in range(len(col_widths)):
        col = [cells[i] for _, cells, _ in rows_list if cells[i] is not None]
        ranks.append(sorted((r["macro_recall_pct"] for r in col), reverse=True))
        lowest.append(min((r["nll"] for r in col), default=None))

    out = []
    for name, metrics, shaded in rows_list:
        cells = []
        for i, (record, width) in enumerate(zip(metrics, col_widths, strict=True)):
            if record is None:
                cells.extend(["--"] * width)
                continue
            mr = record["macro_recall_pct"]
            value = f"{mr:.2f}"
            if abs(mr - ranks[i][0]) < 1e-9:
                value = rf"\textbf{{{value}}}"
            elif len(ranks[i]) > 1 and abs(mr - ranks[i][1]) < 1e-9:
                value = rf"\underline{{{value}}}"
            cells.append(value)
            if width == 2:
                nll = record["nll"]
                cells.append(rf"\textbf{{{nll:.3f}}}" if abs(nll - lowest[i]) < 1e-9 else f"{nll:.3f}")
        out.append((name, " & ".join(cells), shaded))
    return out


def _emit_grouped_rows(blocks: list[tuple[str, list]], col_widths: list[int]) -> list[str]:
    """Emit multirow backbone blocks cleanly using \\multirow{-N} on last row + \\cellcolor{white}."""
    lines = []
    for bi, (bb_lbl, raw_rows) in enumerate(blocks):
        if bi > 0:
            lines.append(r"\midrule")
        ranked = _rank_block(raw_rows, col_widths)
        n = len(ranked)
        for ri, (rname, cell_str, shaded) in enumerate(ranked):
            is_last = (ri == n - 1)
            col1 = rf"\multirow{{-{n}}}{{*}}{{{bb_lbl}}}" if is_last else ""
            if shaded:
                lines.append(rf"\rowcolor{{rowtint}} \cellcolor{{white}}{col1} & {rname} & {cell_str} \\")
            else:
                lines.append(rf"{col1} & {rname} & {cell_str} \\")
    return lines


# =============================================================================
# TABLE 1: Frozen Teacher Summary (4 Complete Rows, Zero Dashes)
# =============================================================================
def build_teacher_summary_table(
    teachers: dict[str, dict],
    decomp_cars: dict,
    sources: list[Path],
) -> str:
    def _t_row(t: str, d: str, trep: dict) -> str:
        vg = f"{trep['val_global']['macro_recall'] * 100:.2f}"
        v0 = f"{trep['val_view_macro_recall'][0] * 100:.2f}"
        v9 = f"{sum(trep['val_view_macro_recall'][1:]) / 9 * 100:.2f}"
        tg = f"{trep['formal_raw_temperature']:.3f}"
        return f"{t} & {d} & {vg} & {v0} & {v9} & {tg} \\\\"

    cars_top1 = float(decomp_cars["cars"]["true_top1"]["mean"]) * 100.0
    cars_tau = float(decomp_cars["cars"]["tau"]["mean"])

    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{4.0pt}",
        r"\renewcommand{\arraystretch}{1.00}",
        r"\begin{tabular}{llcccc}",
        r"\toprule",
        r"\multirow{2}{*}{Teacher} & \multirow{2}{*}{Dataset} & \multicolumn{3}{c}{Validation MR (\%)} & OOF \\",
        r"\cmidrule(lr){3-5}",
        r" &  & Center & Full & 9-Crop & $\tau_g$ \\",
        r"\midrule",
        _t_row(r"\multirow{2}{*}{DINOv2-B/14}", "CUB", teachers["dinov2_cub"]),
        _t_row("", "Aircraft", teachers["dinov2_air"]),
        r"\midrule",
        _t_row(r"\multirow{2}{*}{ViT-B/16}", "CUB", teachers["vit_cub"]),
        _t_row("", "Aircraft", teachers["vit_air"]),
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{Frozen linear-head teacher validation macro recall (\%) on center crop, "
            r"full frame, and mean across nine half-size crops, with five-fold OOF global "
            r"temperature $\tau_g$. Three-dataset DINOv2-B/14 local target statistics---including "
            rf"Stanford Cars (${cars_top1:.1f}\%$ single-crop training top-1, "
            rf"$\tau_{{\mathrm{{loc}}}}={cars_tau:.3f}$)---are summarized in Table~\ref{{tab:target-decomp}}.}}"
        ),
        r"\label{tab:teacher-summary}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ]
    return "\n".join(lines)


# =============================================================================
# TABLE 2: Crop replay — Four-Way Crop-Replay BN Decomposition (Unified PreciseBN)
# =============================================================================
def build_bn_dynamics_table(s1: dict, s2: dict, sources: list[Path]) -> str:
    _, s1a = _index_s1(s1)
    _, s2a = _index_s2(s2)

    def _s1_mn(g, d, a, s):
        return s1a[(g, d, a, s)]

    def _s2_mn(g, d, a, v):
        return s2a[(g, d, a, v)]["mean"]

    paired_datasets = ("cub", "aircraft")
    mn_ref = [_s1_mn("modern_ft_mnv3l_mech", ds, "G_modern", "recal") for ds in paired_datasets]
    ef_ref = [_s1_mn("modern_ft_effb0_gmodern_recal", ds, "G_modern_val_recal", "recal")
              for ds in paired_datasets]
    mn_rows = [
        (r"$G_{\mathrm{mod}}$ (recal)", [*mn_ref, _s2_mn("5b", "cars", "G_modern", "recal")], False),
        (r"\texttt{train-BN} (raw)", [_s2_mn("W4", "cub", "train_update", "raw"), _s2_mn("W4", "aircraft", "train_update", "raw"), None], False),
        (r"\texttt{train-BN} (recal)", [_s2_mn("W4", "cub", "train_update", "recal"), _s2_mn("W4", "aircraft", "train_update", "recal"), None], False),
        (r"\texttt{eval-BN} (raw)", [_s1_mn("modern_ft_mnv3l_e4_raw", "cub", "crop_replay", "raw"), _s1_mn("modern_ft_mnv3l_e4_raw", "aircraft", "crop_replay", "raw"), None], False),
        (r"\textsc{PreciseBN}", [_s1_mn("modern_ft_mnv3l_bnfix", "cub", "crop_replay_val_recal", "recal"), _s1_mn("modern_ft_mnv3l_bnfix", "aircraft", "crop_replay_val_recal", "recal"), _s2_mn("5b", "cars", "crop_replay_recal", "recal")], False),
        (r"\textsc{Replay}$_{\mathrm{bn}}$", [_s1_mn("modern_ft_mnv3l_bnfix", "cub", "crop_replay_crop_bn_batch", "raw"), _s1_mn("modern_ft_mnv3l_bnfix", "aircraft", "crop_replay_crop_bn_batch", "raw"), _s2_mn("5b", "cars", "crop_replay_bn", "raw")], True),
        (r"\textsc{RegKL} (single-pass)", [_s1_mn("modern_ft_mnv3l_bnfix", "cub", "region_uniform_val_recal", "recal"), _s1_mn("modern_ft_mnv3l_bnfix", "aircraft", "region_uniform_val_recal", "recal"), _s2_mn("5b", "cars", "RegKL", "recal")], True),
    ]
    ef_rows = [
        (r"$G_{\mathrm{mod}}$ (recal)", [*ef_ref, None], False),
        (r"\textsc{PreciseBN}", [_s1_mn("modern_ft_effb0_e4", "cub", "crop_replay_val_recal", "recal"), _s1_mn("modern_ft_effb0_e4", "aircraft", "crop_replay_val_recal", "recal"), None], False),
        (r"\textsc{Replay}$_{\mathrm{bn}}$", [_s1_mn("modern_ft_effb0_e4", "cub", "crop_replay_crop_bn_batch", "raw"), _s1_mn("modern_ft_effb0_e4", "aircraft", "crop_replay_crop_bn_batch", "raw"), None], True),
        (r"\textsc{RegKL} (single-pass)", [_s1_mn("modern_ft_effb0_e4", "cub", "region_uniform_val_recal", "recal"), _s1_mn("modern_ft_effb0_e4", "aircraft", "region_uniform_val_recal", "recal"), None], True),
    ]
    sw_rows = [
        (r"$G_{\mathrm{mod}}$ (LN-only)", [_s2_mn("5a", "cub", "G_modern", "raw"), _s2_mn("5a", "aircraft", "G_modern", "raw"), None], False),
        (r"\textsc{Replay} (LN-only)", [_s2_mn("5a", "cub", "crop_replay", "raw"), _s2_mn("5a", "aircraft", "crop_replay", "raw"), None], True),
        (r"\textsc{RegKL} (LN-only)", [_s2_mn("5a", "cub", "RegKL", "raw"), _s2_mn("5a", "aircraft", "RegKL", "raw"), None], True),
    ]

    blocks = [("MNv3-L (46 BN)", mn_rows), ("EffB0 (49 BN)", ef_rows), ("Swin-T (0 BN)", sw_rows)]
    top1_bound = _top1_bound(blocks)
    baseline_bound = _upper_bound(
        (s1a[group, dataset, arm, "raw"]["macro_recall_pct"], recal["macro_recall_pct"])
        for group, arm, references in [
            ("modern_ft_mnv3l_e4_raw", "G_modern", mn_ref),
            ("modern_ft_effb0_e4", "G_modern_raw", ef_ref),
        ]
        for dataset, recal in zip(paired_datasets, references, strict=True)
    )
    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{6.0pt}",
        r"\renewcommand{\arraystretch}{0.98}",
        r"\begin{tabular}{llccccc}",
        r"\toprule",
        r"\multirow{2}{*}{Backbone} & \multirow{2}{*}{Method / BN Mode} & \multicolumn{2}{c}{CUB-200} & \multicolumn{2}{c}{FGVC-Aircraft} & Cars \\",
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-7}",
        r" &  & MR$\uparrow$ & NLL$\downarrow$ & MR$\uparrow$ & NLL$\downarrow$ & MR$\uparrow$ \\",
        r"\midrule",
        *_emit_grouped_rows(blocks, [2, 2, 1]),
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{Crop-replay BN modes with DINOv2-B/14 (60 epochs, 5 paired seeds). "
            rf"Top-1 differs from MR by $\le {top1_bound}$\,pp. "
            r"\textsc{PreciseBN} uses \texttt{eval-BN} for crops and recalibrates on whole images. "
            r"Raw and recalibrated $G_{\mathrm{mod}}$ differ by "
            rf"$\le {baseline_bound}$\,pp in MR on CUB and Aircraft for MNv3-L and EffB0. "
            r"Per backbone, the best MR and NLL are \textbf{bold} and the second-best MR is "
            r"\underline{underlined}.}"
        ),
        r"\label{tab:bn-dynamics}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ]
    return "\n".join(lines)


# =============================================================================
# Paired evidence and descriptive target scores
# =============================================================================
CHIP_SATURATION_PP = 2.5  # |effect| at which the shading of a supported cell saturates
CHIP_TINT = (14, 50)      # percent of gainblue/lossred at zero and at saturation


def _chip(mean_pp: float, supported: bool) -> str:
    """Shaded value for a supported contrast, gray value otherwise (macros defined in main.tex)."""
    text = f"{mean_pp:+.2f}".replace("-", "$-$")
    if not supported:
        return rf"\nochip{{{text}}}"
    lo, hi = CHIP_TINT
    tint = round(lo + (hi - lo) * min(abs(mean_pp), CHIP_SATURATION_PP) / CHIP_SATURATION_PP)
    return rf"\chip{{{'gainblue' if mean_pp > 0 else 'lossred'}!{tint}}}{{{text}}}"


def build_mechanism_main_table(s1, s2, swint, sources):
    _, a = _index_s1(s1)
    _, b = _index_s2(s2)
    effects, seed_counts, by_losses = table1_effects(s1, s2, swint)
    lines = [
        r"\begin{table*}[t]", r"\centering\small", r"\setlength{\tabcolsep}{0pt}",
        r"\renewcommand{\arraystretch}{1.18}",
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}ll*{9}{c}@{}}",
        r"\toprule",
        r" & & \multicolumn{2}{c}{Test MR (\%)} & \multicolumn{3}{c}{Reference choice (pp)} & "
        r"\multicolumn{2}{c}{Donor (pp)} & \multicolumn{2}{c}{Class mean (pp)} \\",
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-7}\cmidrule(lr){8-9}\cmidrule(l){10-11}",
        r"Student & Dataset & $G$ & $R$ & $R-V$ & $V-G$ & $R-G$ & $R-D$ & $D-G$ & $R-M$ & $M-G$ \\",
        r"\midrule",
    ]
    for prefix, student, datasets in (("", "MNv3-L", ("cub", "aircraft", "cars")), ("Swin", "Swin-T", ("cub", "aircraft"))):
        if prefix:
            lines.append(r"\midrule")
        for ds in datasets:
            key = {"cub": "Cub", "aircraft": "Air", "cars": "Cars"}[ds]
            cells = [student if ds == "cub" else "", _DATASET_NAMES[ds]]
            if prefix or ds == "cars":
                group, view = ("5a", "raw") if prefix else ("5b", "recal")
                scores = [b[group, ds, arm, view]["mean"]["macro_recall_pct"] for arm in ("G_modern", "RegKL")]
            else:
                scores = [a[group, ds, arm, "recal"]["macro_recall_pct"] for group, arm in
                          (("modern_ft_mnv3l_mech", "G_modern"), ("modern_ft_mnv3l_bnfix", "region_uniform_val_recal"))]
            cells.extend(f"{m:.2f}" for m in scores)
            if abs(scores[1] - scores[0] - effects[prefix + key + "Net"][0]) > 1e-9:
                raise ValueError("Net gain and unrounded arm means disagree")
            pair, mismatch, net = (effects[prefix + key + s][0] for s in ("Pair", "Mismatch", "Net"))
            if abs(pair + mismatch - net) > 1e-9:
                raise ValueError("R-G must equal (R-V) + (V-G)")
            prior, gap = (effects[prefix + key + s][0] for s in ("Prior", "Gap"))
            if abs(prior - gap - net) > 1e-9:
                raise ValueError("R-G must equal (R-M) + (M-G)")
            for suffix in ("Pair", "Mismatch", "Net", "Local", "Borrow", "Gap", "Prior"):
                m, _, _, supported, _, _ = effects[prefix + key + suffix]
                if suffix == "Gap":  # effects store M-R; the table shows R-M
                    m = -m
                if seed_counts[prefix + key + suffix][1] != 5:
                    raise ValueError("Table 1 cells expect five paired seeds")
                marker = r"$^{\circ}$" if prefix + key + suffix in by_losses else ""
                cells.append(_chip(m, supported) + marker)
            lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule", r"\end{tabular*}",
        r"\caption{Absolute macro recall and paired differences over $\NumSeeds$ seeds. "
        r"$G$ uses center-crop distillation, $R$ aligned targets, $V$ a fixed mismatch, $D$ a donor and $M$ ClassMean, "
        r"so that $R-G=(R-V)+(V-G)=(R-D)+(D-G)=(R-M)+(M-G)$. "
        r"Shaded values meet the support rule (Stage~1 intervals for the first five MNv3-L contrasts on CUB and Aircraft, "
        r"a separate $\SwinMeanNativeTests$-test BH family for Swin-T $M$, Stage~2 BH with $\CoreSize$ tests otherwise), "
        r"blue for gains and red for losses, darker for larger effects. Gray values are unresolved. "
        r"$^{\circ}$ BH-supported but not retained under BY. "
        r"Contrasts use unrounded values. Tables~S1 and S29 give intervals, "
        r"listing $R-M$ as $M-R$ (Cars: $\CarsGapQ$), and Table~S13 the separate permutation family.}",
        r"\label{tab:mechanism-main}", r"\end{table*}", _source_comments(sources), "",
    ])
    return "\n".join(lines)

def robustness_table(data, s1, s2, prior):
    seeds = data["seeds"]
    if data["roots"] != [20270113, 20270114] or data["n_boot"] != s2["statistics"]["n_boot"]:
        raise ValueError("Unexpected diagnostic streams")
    records = data["rows"]
    if len(records) != 37 or sum(k.startswith("P") for k in records) != 6:
        raise ValueError("Incomplete sensitivity panel")
    lines = [r"\begin{table}[!ht]", r"\centering\footnotesize",
             r"\caption{Descriptive sensitivity of the 31 Stage~1 and Stage~2 contrasts in Table~1 and the six primary "
             r"class-prior contrasts (pp). Table~S29 gives the Swin-T class-mean contrasts and Table~S30 their recalls by seed. "
             r"Seed columns are paired differences. LOO gives the range of means after omitting one seed pair. "
             r"The last columns give marginal 95\% intervals with the indicated bootstrap roots. "
             r"These intervals do not replace any formal decision.}",
             r"\label{tab:robustness}", r"\setlength{\tabcolsep}{1.5pt}", r"\renewcommand{\arraystretch}{1.08}",
             r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrrrrrrcc@{}}", r"\toprule",
             "ID & Data & " + " & ".join(map(str, seeds)) + " & LOO & " +
             " & ".join(map(str, data["roots"])) + r" \\", r"\midrule"]
    names = {"RegKL": "R", "VFixed": "V", "Donor": "D", "ClassMean": "M"}
    previous = None
    for key, row in records.items():
        i = int(key[1:]) - 1
        if key.startswith("I"):
            c = s1["contrasts"][i]
            paired = c["per_seed"]["macro_recall_pp"]
            order = c["per_seed"]["seed_ids"]
        else:
            c = (prior["primary"] if key.startswith("P") else s2["contrasts"])[i]
            order = c["seed_ids"]
            paired = [c["per_seed_pp"][str(s)] for s in order]
        if key == "B106":
            paired = [-x for x in paired]
        if (order != seeds or row["dataset"] != c["dataset"] or paired != row["paired_pp"]
                or len(row["intervals"]) != 2):
            raise ValueError(f"Incorrect seed mapping for {key}")
        group = "Permutation" if key.startswith("P") else row["student"]
        if group != previous:
            if previous:
                lines.append(r"\midrule")
            lines.append(r"\rowcolor{rowtint}\multicolumn{10}{@{}l}{\textbf{" + group + r"}} \\")
            previous = group
        label = row["contrast"]
        for arm, short in names.items():
            label = label.replace(arm, short)
        if " - " in label:
            label = "$" + label.replace(" - ", "-") + "$"
        cells = [key + " " + label, _DATASET_NAMES[row["dataset"]]]
        cells.extend(f"${x:+.2f}$" for x in paired)
        cells.append(_fmt_ci(row["loo_pp"]))
        cells.extend(rf"$[{lo:+.3f},{hi:+.3f}]$" for lo, hi in row["intervals"])
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular*}", r"\end{table}", _source_comments([ROBUSTNESS]), ""])
    return "\n".join(lines)


def timing_table(data, bench):
    def times(group, arm, ds, epochs):
        runs = [r for r in data["training"] if
                (r["group"], r["arm"], r["dataset"], r["epochs"]) == (group, arm, ds, epochs)]
        if len(runs) != 5 or len({r["seed"] for r in runs}) != 5:
            raise ValueError(f"Incomplete timing for {group}, {arm}, {ds}")
        return f"{median(r['train_seconds'] for r in runs):,.1f}"

    lines = [r"\begin{table}[!ht]", r"\centering\small",
             r"\caption{Recorded wall times. Blank cells lack a separately timed observation for the stated scope. "
             r"Cache extraction is shared by students. Training is the median across seeds of summed epoch training "
             r"seconds, excluding validation. GPU and CPU columns give architecture benchmarks in ms per image.}",
             r"\label{tab:timings}", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lllrrrr@{}}", r"\toprule",
             r"Student & Data & Recipe & Cache (s) & Train (s) & GPU & CPU \\", r"\midrule",
             r"\multicolumn{7}{@{}l}{\textbf{Shared DINOv2-B/14 feature extraction, training and validation images}} \\"]
    for ds in ("cub", "aircraft", "cars"):
        cache = data["extraction_seconds"].get(ds)
        seconds = f"{cache['train'] + cache['val']:,.1f}" if cache else ""
        lines.append(rf"All & {_DATASET_NAMES[ds]} & Teacher & {seconds} & & & \\")
    lines.append(r"\midrule\multicolumn{7}{@{}l}{\textbf{Native calibration, $\NumEpochs$ epochs}} \\")
    recipes = [
        ("$G$", "modern_ft_mnv3l_mech", "G_modern"),
        ("RegKL", "modern_ft_mnv3l_bnfix", "region_uniform_val_recal"),
        ("VFixed", "modern_ft_mnv3l_mech", "region_uniform_vfixed"),
        ("Donor", "modern_ft_mnv3l_mech", "region_uniform_donor"),
        ("ClassMean", "W3", "ClassMean"), ("$G$+LS", "W3", "G_modern_ls"),
        ("RegSDD", "modern_ft_mnv3l_mech", "region_sdd"),
        ("Train-BN", "W4", "train_update"),
        ("Replay$_{\\mathrm{bn}}$", "modern_ft_mnv3l_bnfix", "crop_replay_crop_bn_batch"),
        ("PreciseBN", "modern_ft_mnv3l_bnfix", "crop_replay_val_recal"),
    ]
    for ds in ("cub", "aircraft"):
        if ds == "aircraft":
            lines.append(r"\midrule")
        for name, group, arm in recipes:
            lines.append(rf"MNv3-L & {_DATASET_NAMES[ds]} & {name} & & {times(group, arm, ds, 60)} & & \\")
        lines.append(rf"MNv3-L & {_DATASET_NAMES[ds]} & Perm, Flat & & & & \\")
        lines.append(rf"Swin-T & {_DATASET_NAMES[ds]} & All tested arms & & & & \\")
    lines.append(r"\midrule MNv3-L & Cars & All tested arms & & & & \\")
    lines.append(r"\midrule\multicolumn{7}{@{}l}{\textbf{Frozen BN, 20 epochs and separate random-weight inference benchmarks (Table~S5)}} \\")
    for name, group, arm, backbone, recipe in [
        ("MNv3-S", "tenview_dinov2_mnv3s", "B_a1", "mobilenet_v3_small", "10 views"),
        ("ResNet-18", "tenview_dinov2_rn18", "B_a1", "resnet18", "10 views"),
        ("MNv3-L", "p1_equal_macs_sv", "sv_mnv3l", "mobilenet_v3_large", "Single view"),
        ("EffB0", "p1_equal_macs_sv", "sv_effb0", "efficientnet_b0", "Single view"),
    ]:
        m, = (item for item in bench["models"] if item["backbone"] == backbone)
        values = [f"{m[device]['timings_ms']['end_to_end']['median']:.2f}" for device in ("gpu", "cpu")]
        lines.append(rf"{name} & CUB & {recipe} & & {times(group, arm, 'cub', 20)} & " +
                     " & ".join(values) + r" \\")
    pool = data["cars_pool"]
    swin = data["swin_pool"]
    lines.extend([r"\bottomrule", r"\end{tabular*}", r"\end{table}",
                  rf"\newcommand{{\CarsPoolSeconds}}{{{pool['wall_seconds']:,.1f}}}",
                  rf"\newcommand{{\CarsPoolJobs}}{{{pool['jobs']}}}",
                  rf"\newcommand{{\SwinPoolSeconds}}{{{swin['wall_seconds']:,}}}",
                  rf"\newcommand{{\SwinPoolJobs}}{{{swin['jobs']}}}",
                  _source_comments([TIMING, BENCHMARK_W5]), ""])
    return "\n".join(lines)


def build_target_scores_table(
    s1: dict,
    s2: dict,
    decomp_ca: dict,
    decomp_cars: dict,
    sources: list[Path],
) -> str:
    _, s1a = _index_s1(s1)
    _, s2a = _index_s2(s2)

    def _s1_mn(g, d, a, s):
        return s1a[(g, d, a, s)]

    def _s2_mn(g, d, a, v):
        return s2a[(g, d, a, v)]["mean"]

    t_cub = float(decomp_ca["cub"]["tau"]["mean"])
    t_cars = float(decomp_cars["cars"]["tau"]["mean"])
    t_air = float(decomp_ca["aircraft"]["tau"]["mean"])

    mn_rows = [
        (r"$G_{\mathrm{mod}}$ (center-crop KD)", [_s1_mn("modern_ft_mnv3l_mech", "cub", "G_modern", "recal"), _s1_mn("modern_ft_mnv3l_mech", "aircraft", "G_modern", "recal"), _s2_mn("5b", "cars", "G_modern", "recal")], False),
        (r"$G_{\mathrm{mod}}$+LS ($\epsilon{=}0.1$)", [_s2_mn("W3", "cub", "G_modern_ls", "recal"), _s2_mn("W3", "aircraft", "G_modern_ls", "recal"), _s2_mn("5b", "cars", "G_modern_ls", "recal")], False),
        (r"\textsc{VFixed} (deranged grid)", [_s1_mn("modern_ft_mnv3l_mech", "cub", "region_uniform_vfixed", "recal"), _s1_mn("modern_ft_mnv3l_mech", "aircraft", "region_uniform_vfixed", "recal"), _s2_mn("5b", "cars", "VFixed", "recal")], False),
        (r"\textsc{Donor} (same-class img)", [_s1_mn("modern_ft_mnv3l_mech", "cub", "region_uniform_donor", "recal"), _s1_mn("modern_ft_mnv3l_mech", "aircraft", "region_uniform_donor", "recal"), _s2_mn("5b", "cars", "Donor", "recal")], False),
        (r"\textsc{ClassMean} (cross-fold)", [_s2_mn("W3", "cub", "ClassMean", "recal"), _s2_mn("W3", "aircraft", "ClassMean", "recal"), _s2_mn("5b", "cars", "ClassMean", "recal")], True),
        (r"\textsc{RegKL} (true $3\times 3$ grid)", [_s1_mn("modern_ft_mnv3l_bnfix", "cub", "region_uniform_val_recal", "recal"), _s1_mn("modern_ft_mnv3l_bnfix", "aircraft", "region_uniform_val_recal", "recal"), _s2_mn("5b", "cars", "RegKL", "recal")], True),
    ]
    sw_rows = [
        (r"$G_{\mathrm{mod}}$ (center-crop KD)", [_s2_mn("5a", "cub", "G_modern", "raw"), _s2_mn("5a", "aircraft", "G_modern", "raw"), None], False),
        (r"\textsc{VFixed} (deranged grid)", [_s2_mn("5a", "cub", "VFixed", "raw"), _s2_mn("5a", "aircraft", "VFixed", "raw"), None], False),
        (r"\textsc{Donor} (same-class img)", [_s2_mn("5a", "cub", "Donor", "raw"), _s2_mn("5a", "aircraft", "Donor", "raw"), None], False),
        (r"\textsc{RegKL} (true $3\times 3$ grid)", [_s2_mn("5a", "cub", "RegKL", "raw"), _s2_mn("5a", "aircraft", "RegKL", "raw"), None], True),
    ]

    blocks = [("MNv3-L", mn_rows), ("Swin-T", sw_rows)]
    top1_bound = _top1_bound(blocks)
    scores = []
    for backbone, rows in blocks:
        if scores:
            scores.append(r"\midrule")
        for i, (name, records, _) in enumerate(rows):
            cells = [backbone if i == 0 else "", name]
            for r in records:
                cells.extend(["--", "--"] if r is None else
                             [f"{r['macro_recall_pct']:.2f}", f"{r['nll']:.3f}"])
            scores.append(" & ".join(cells) + r" \\")
    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{4pt}",
        r"\renewcommand{\arraystretch}{1.18}",
        r"\begin{tabular}{llcccccc}",
        r"\toprule",
        (
            rf"\multirow{{2}}{{*}}{{Backbone}} & \multirow{{2}}{{*}}{{Method (60-ep, DINOv2-B/14)}} & "
            rf"\multicolumn{{2}}{{c}}{{CUB ($\tau{{=}}{t_cub:.3f}$)}} & "
            rf"\multicolumn{{2}}{{c}}{{Aircraft ($\tau{{=}}{t_air:.3f}$)}} & "
            rf"\multicolumn{{2}}{{c}}{{Cars ($\tau{{=}}{t_cars:.3f}$)}} \\"
        ),
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}",
        r" &  & MR$\uparrow$ & NLL$\downarrow$ & MR$\uparrow$ & NLL$\downarrow$ & MR$\uparrow$ & NLL$\downarrow$ \\",
        r"\midrule",
        *scores,
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{Descriptive test MR (\%) and NLL over $\NumSeeds$ seeds. "
            rf"Top-1 differs from MR by $\le {top1_bound}$\,pp. "
            r"Dashes denote uncalibrated settings that were not run. Table~S1 gives paired decisions, and Table~S30 the Swin-T \cmn{} recalls.}"
        ),
        r"\label{tab:target-scores}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ]
    return "\n".join(lines)


# =============================================================================
# TABLE 4: Training-Set Regional Target Decomposition (incl. Cars)
# =============================================================================
def build_target_decomp_table(decomp_ca: dict, decomp_cars: dict, sources: list[Path]) -> str:
    dec = {"cub": decomp_ca["cub"], "cars": decomp_cars["cars"], "aircraft": decomp_ca["aircraft"]}

    def _v(ds: str, k: str, sub: str | None = None) -> float:
        x = dec[ds][k]
        return float(x[sub]) if sub else float(x)

    def _ic(ds: str) -> str:
        return f"{int(dec[ds]['n_images']):,}/{int(dec[ds]['classes'])}".replace(",", "{,}")

    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{2.8pt}",
        r"\renewcommand{\arraystretch}{0.96}",
        r"\begin{tabular}{lrrr}",
        r"\toprule",
        r"Regional target statistic & CUB & Aircraft & Cars \\",
        r"\midrule",
        f"Train images / classes & {_ic('cub')} & {_ic('aircraft')} & {_ic('cars')} \\\\",
        f"Local calibration temp.\\ $\\tau$ & ${_v('cub','tau','mean'):.3f}$ & ${_v('aircraft','tau','mean'):.3f}$ & ${_v('cars','tau','mean'):.3f}$ \\\\",
        f"Total regional KL (nats) & ${_v('cub','total','mean'):.4f}$ & ${_v('aircraft','total','mean'):.4f}$ & ${_v('cars','total','mean'):.4f}$ \\\\",
        f"Image-level share of KL (\\%) & ${_v('cub','share_image_level','mean')*100:.1f}$ & ${_v('aircraft','share_image_level','mean')*100:.1f}$ & ${_v('cars','share_image_level','mean')*100:.1f}$ \\\\",
        f"True-class share of positional KL (\\%) & ${_v('cub','share_true_in_positional','mean')*100:.1f}$ & ${_v('aircraft','share_true_in_positional','mean')*100:.1f}$ & ${_v('cars','share_true_in_positional','mean')*100:.1f}$ \\\\",
        f"Single-region top-1 (\\%) & ${_v('cub','true_top1','mean')*100:.1f}$ & ${_v('aircraft','true_top1','mean')*100:.1f}$ & ${_v('cars','true_top1','mean')*100:.1f}$ \\\\",
        f"Unweighted $\\mathrm{{L1}}_{{\\vf}}$ & ${_v('cub','l1_vfixed','mean'):.3f}$ & ${_v('aircraft','l1_vfixed','mean'):.3f}$ & ${_v('cars','l1_vfixed','mean'):.3f}$ \\\\",
        f"Gradient-calibrated $\\lambda$ & ${_v('cub','coef_a'):.3f}$ & ${_v('aircraft','coef_a'):.3f}$ & ${_v('cars','coef_a'):.3f}$ \\\\",
        f"Weighted $\\lambda\\cdot\\mathrm{{L1}}_{{\\vf}}$ & ${_v('cub','lambda_l1_vfixed'):.3f}$ & ${_v('aircraft','lambda_l1_vfixed'):.3f}$ & ${_v('cars','lambda_l1_vfixed'):.3f}$ \\\\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\caption{Training-set statistics of DINOv2-B/14 regional targets $q_j$ ($T=4$). For each image, with "
        r"$\bar q=\frac19\sum_j q_j$ and $U$ uniform over classes, the total KL $\frac19\sum_j\mathrm{KL}(q_j\Vert U)$ is the "
        r"sum of the image-level KL $\mathrm{KL}(\bar q\Vert U)$ and the positional KL "
        r"$\frac19\sum_j\mathrm{KL}(q_j\Vert\bar q)$. $\mathrm{L1}_{\vf}=\frac19\sum_j\lVert q_{\pi(j)}-q_j\rVert_1$ uses "
        r"the \vf{} cycle $\pi$. KL and L1 values are averaged over training images, and the shares are ratios of these averages.}",
        r"\label{tab:target-decomp}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ]
    return "\n".join(lines)


# =============================================================================
# TABLES 5 & 6: 20-Epoch Deployment Parity + Teacher-Quality Boundaries
# =============================================================================
def build_boundary_efficiency_table(s1: dict, bench_json: dict, sources: list[Path]) -> str:
    s1c, s1a = _index_s1(s1)
    bench = {(m["backbone"], int(m["num_views"]), int(m["input_resolution"])): m for m in bench_json["models"]}

    eff_rows = [
        ("MNv3-S (10-view)", ("mobilenet_v3_small", 10, 224), ("tenview_dinov2_mnv3s", "cub", "B_a1", "raw"), False),
        ("ResNet-18 (10-view)", ("resnet18", 10, 224), ("tenview_dinov2_rn18", "cub", "B_a1", "raw"), False),
        ("MNv3-L (1-view)", ("mobilenet_v3_large", 1, 352), ("p1_equal_macs_sv", "cub", "sv_mnv3l", "raw"), True),
        ("EffB0 (1-view)", ("efficientnet_b0", 1, 256), ("p1_equal_macs_sv", "cub", "sv_effb0", "raw"), True),
    ]
    if any(bench[key]["weights"]["source"] != "random_initialization" for _, key, _, _ in eff_rows):
        raise ValueError("Table 5 requires the randomly initialized latency benchmark")
    macs_vals = [bench[mkey]["macs_per_image"]["total"] for _, mkey, _, _ in eff_rows]
    gpu_vals = [bench[mkey]["gpu"]["timings_ms"]["end_to_end"]["median"] for _, mkey, _, _ in eff_rows]
    cpu_vals = [bench[mkey]["cpu"]["timings_ms"]["end_to_end"]["median"] for _, mkey, _, _ in eff_rows]
    mr_vals = [s1a[akey]["macro_recall_pct"] for _, _, akey, _ in eff_rows]
    min_macs, min_gpu, min_cpu, max_mr = min(macs_vals), min(gpu_vals), min(cpu_vals), max(mr_vals)
    second_mr = sorted(mr_vals, reverse=True)[1]

    t5_body = []
    for idx, (lbl, mkey, akey, hi) in enumerate(eff_rows):
        if idx == 2:
            t5_body.append(r"\midrule")
        m = bench[mkey]
        arm = s1a[akey]
        mv = m["macs_per_image"]["total"]
        ge = m["gpu"]["timings_ms"]["end_to_end"]["median"]
        ce = m["cpu"]["timings_ms"]["end_to_end"]["median"]
        mr = arm["macro_recall_pct"]
        macs_s = f"{mv / 1e6:,.0f}M".replace(",", "{,}")
        if abs(mv - min_macs) < 1e-6:
            macs_s = rf"\textbf{{{macs_s}}}"
        ge_s = rf"\textbf{{{ge:.2f}}}" if abs(ge - min_gpu) < 1e-6 else f"{ge:.2f}"
        ce_s = rf"\textbf{{{ce:.2f}}}" if abs(ce - min_cpu) < 1e-6 else f"{ce:.2f}"
        if abs(mr - max_mr) < 1e-9:
            mr_s = rf"\textbf{{{mr:.2f}}}"
        elif abs(mr - second_mr) < 1e-9:
            mr_s = rf"\underline{{{mr:.2f}}}"
        else:
            mr_s = f"{mr:.2f}"
        prefix = r"\rowcolor{rowtint} " if hi else ""
        t5_body.append(f"{prefix}{lbl} & ${mkey[1]}\\!\\times\\!{mkey[2]}$ & {macs_s} & {ge_s} & {ce_s} & {mr_s} \\\\")

    d_mnv3 = mr_vals[2] - mr_vals[0]
    d_eff = mr_vals[3] - mr_vals[0]
    d_mnv3_rn = mr_vals[2] - mr_vals[1]
    d_eff_rn = mr_vals[3] - mr_vals[1]
    ratio_lo = gpu_vals[0] / gpu_vals[3]
    ratio_hi = gpu_vals[0] / gpu_vals[2]

    tab5 = "\n".join([
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{2.4pt}",
        r"\renewcommand{\arraystretch}{0.93}",
        r"\begin{tabular}{lccccc}",
        r"\toprule",
        r"Student & Views$\times$Sz & MACs$\downarrow$ & GPU$\downarrow$ & CPU$\downarrow$ & MR$\uparrow$ \\",
        r"\midrule",
        *t5_body,
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{CUB test MR (\%) uses trained models (20 epochs, frozen BN, 5 seeds). "
            r"End-to-end latency (ms) uses randomly initialized models of the same architectures "
            r"(batch~1, FP32, L40 GPU or single-thread CPU). At comparable MACs, MNv3-L and EffB0 "
            rf"gain $+{d_mnv3:.2f}$ and $+{d_eff:.2f}$\,pp (both confirmed in Table~S1) over 10-view MNv3-S "
            rf"with ${ratio_lo:.1f}$--${ratio_hi:.1f}\times$ GPU speedup. Gains over 10-view ResNet-18 "
            rf"are $+{d_mnv3_rn:.2f}$ and $+{d_eff_rn:.2f}$\,pp.}}"
        ),
        r"\label{tab:boundary-efficiency}",
        r"\end{table}",
    ])

    # Table 6: 20-Epoch Teacher-Quality Boundaries (Monochrome + True Bold Math + Student in Column Headers)
    b_rows = [
        ("DINOv2 / CUB", "p4_tv_cub_mnv3s_dinov2_B_vs_A", "p4_tv_cub_mnv3s_dinov2_Bw_vs_B", "p4_d1_cub_dinov2_G_cal_vs_G", "p4_e2_cub_dinov2_hard_vs_soft"),
        (r"DINOv2 / CUB (RN18$^\ddagger$)", "p4_tv_cub_rn18_dinov2_B_vs_A", "p4_tv_cub_rn18_dinov2_Bw_vs_B", None, None),
        ("DINOv2 / Aircraft", "p4_tv_aircraft_mnv3s_dinov2_B_vs_A", "p4_tv_aircraft_mnv3s_dinov2_Bw_vs_B", "p4_d1_aircraft_dinov2_G_cal_vs_G", "p4_e2_aircraft_dinov2_hard_vs_soft"),
        ("ViT-B / CUB", "p4_tv_cub_mnv3s_vitb16_B_vs_A", "p4_tv_cub_mnv3s_vitb16_Bw_vs_B", "p4_d1_cub_vitb16_G_cal_vs_G", "p4_e2_cub_vitb16_hard_vs_soft"),
        ("ViT-B / Aircraft", "p4_tv_aircraft_mnv3s_vitb16_B_vs_A", "p4_tv_aircraft_mnv3s_vitb16_Bw_vs_B", "p4_d1_aircraft_vitb16_G_cal_vs_G", "p4_e2_aircraft_vitb16_hard_vs_soft"),
    ]

    def _mono_cell(k: str | None) -> str:
        if k is None:
            return "--"
        c = s1c[k]
        v = float(c["mean_pp"])
        conf = c["verdict"] == "confirmed"
        s = f"{v:+.2f}"
        return rf"$\mathbf{{{s}^\dagger}}$" if conf else f"${s}$"

    t6_body = []
    for idx, (lbl, k1, k2, k3, k4) in enumerate(b_rows):
        if idx == 3:
            t6_body.append(r"\midrule")
        prefix = r"\rowcolor{rowgray} " if idx == 4 else ""
        t6_body.append(f"{prefix}{lbl} & {_mono_cell(k1)} & {_mono_cell(k2)} & {_mono_cell(k3)} & {_mono_cell(k4)} \\\\")

    vit_rev = float(s1c["p4_tv_aircraft_mnv3s_vitb16_B_vs_A"]["mean_pp"])
    vit_cal = float(s1c["p4_d1_aircraft_vitb16_G_cal_vs_G"]["mean_pp"])
    vit_cal_reg = float(s1c["p4_d1_aircraft_vitb16_G_cal_vs_region_uniform"]["mean_pp"])

    tab6 = "\n".join([
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{2.2pt}",
        r"\renewcommand{\arraystretch}{0.93}",
        r"\begin{tabular}{lcccc}",
        r"\toprule",
        r"\multirow{2}{*}{Teacher / Dataset} & \multicolumn{2}{c}{10v (MNv3-S$^\ddagger$)} & \multicolumn{2}{c}{1v (MNv3-L)} \\",
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
        r" & PV$-$Gl & RelWt & Calib & Hard$-$Soft \\",
        r"\midrule",
        *t6_body,
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{Teacher comparisons under the 20-epoch recipe (pp; 5 seeds; \textbf{bold} $\dagger$: "
            r"confirmed by the prespecified 95\% interval; $^\ddagger$row~2 uses ResNet-18 for 10v). "
            r"\textbf{PV$-$Gl}: 10v PerView$-$Global KD; \textbf{RelWt}: OOF-weighted PerView$-$uniform PerView; "
            r"\textbf{Calib}: 1v OOF-calibrated$-$uncalibrated Global KD; \textbf{Hard$-$Soft}: 1v Hard replay vs.\ Soft replay. "
            rf"On Aircraft with ViT-B/16, PerView trails Global KD (${vit_rev:+.2f}^\dagger$\,pp). "
            rf"In a separate comparison, center-crop OOF calibration adds $+{vit_cal:.2f}^\dagger$\,pp ($+{vit_cal_reg:.2f}^\dagger$ over uncalibrated \textsc{{RegKL}}).}}"
        ),
        r"\label{tab:teacher-boundary}",
        r"\end{table}",
    ])

    return tab5 + "\n\n" + tab6 + "\n" + _source_comments(sources) + "\n"


# =============================================================================
# SUPPLEMENTARY TABLE: Paired MR contrasts and validation diagnostics
# =============================================================================
def paired_t_interval(differences: list[float]) -> tuple[float, float, float]:
    """Descriptive 95% t interval over five paired seeds."""
    if len(differences) != 5:
        raise ValueError("The paired t interval requires five paired seeds for its df=4 interval")
    m = mean(differences)
    half_width = 2.776445105 * stdev(differences) / math.sqrt(len(differences))
    return m, m - half_width, m + half_width


_DATASET_NAMES = {
    "cub": "CUB", "cars": "Cars", "aircraft": "Aircraft",
    "aircraft-cub": r"Aircraft $-$ CUB", "aircraft_minus_cub": r"Aircraft $-$ CUB",
}


def _contrast_row(label: str, c: dict, *, reverse: bool = False, by: float | None = None) -> str:
    """Reverse both endpoints with the mean, preserving the original two-sided test."""
    if "verdict" in c:
        lo, hi = c["interval_pp"]
        level = c["confidence"]
        evidence = c["verdict"]
    else:
        lo, hi = c["ci95_pp"]
        level = 0.95
        if c["bh_family"] == "stage2_core":
            star = "^*" if c["reject_bh_005"] else ""
            evidence = rf"${_fmt_q(c['q_bh'])}{star}$"
            if by is not None:
                evidence += rf"\,/\,${_fmt_q(by)[1:].lstrip('=')}$"
        else:
            evidence = rf"$p={c['p_two_sided']:.6f}$"
    m = c["mean_pp"]
    if reverse:
        m, lo, hi = -m, -hi, -lo
    if not all(math.isfinite(x) for x in (m, lo, hi)) or lo > hi:
        raise ValueError(f"Invalid reported contrast for {label}")
    return (rf"{label} & {_DATASET_NAMES[c['dataset']]} & {c['n_seeds']} & "
            rf"${m:+.2f}$ & ${100 * level:g}\%$ & {_fmt_ci([lo, hi])} & {evidence} \\")


def _supp_page(title: str, groups: list, note: str, *, first: bool = False) -> str:
    """Keep related comparisons together under one continued Table S1."""
    lines = [r"\begin{table}[!ht]", r"\centering\small"]
    if not first:
        lines.append(r"\ContinuedFloat")
    lines.append(r"\caption{" + title + ("" if first else " (continued)") + r".}")
    if first:
        lines.append(r"\label{tab:supp-contrasts}")
    lines.extend([
        r"\setlength{\tabcolsep}{2pt}",
        r"\renewcommand{\arraystretch}{1.06}",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}>{\raggedright\arraybackslash}p{2.8in}lrrrcr@{}}",
        r"\toprule",
        r"Contrast (left minus right) & Dataset & $n$ & MR (pp) & Level & CI (pp) & Evidence \\",
    ])
    for heading, rows in groups:
        lines.extend([r"\midrule", rf"\multicolumn{{7}}{{@{{}}l}}{{\textbf{{{heading}}}}} \\", *rows])
    lines.extend([
        r"\bottomrule", r"\end{tabular*}", r"\par\smallskip",
        r"\parbox{\linewidth}{\raggedright " + note + "}",
        r"\end{table}", r"\clearpage",
    ])
    return "\n".join(lines)


def _supp_contrast_panels(g: str, ls: str, replay: str) -> list:
    """Map report keys to panel labels, preserving the reported subtraction order."""
    cal = r"$G_{\mathrm{cal}}$"
    mobile = "60-epoch, MNv3-L, DINOv2-B/14"
    eff = "60-epoch, EffB0, DINOv2-B/14"
    swin = "60-epoch, Swin-T, DINOv2-B/14"
    frozen = "20-epoch frozen BN, MNv3-L, DINOv2-B/14"
    vit = "20-epoch frozen BN, MNv3-L, ViT-B/16"
    small = "20-epoch frozen BN, MNv3-S, DINOv2-B/14"
    small_vit = "20-epoch frozen BN, MNv3-S, ViT-B/16"
    resnet = "20-epoch frozen BN, ResNet-18, DINOv2-B/14"

    def label(setting, comparison):
        return rf"{comparison}\newline {{\footnotesize\itshape {setting}}}"

    return [
        ("Crop replay, BN states and regional losses", [
            ("MNv3-L with evaluation-mode or batch statistics on crops", {
                "p2_mnv3l_interaction_raw_crop_replay_vs_region_uniform":
                    label(mobile, "eval-BN raw $-$ RegKL raw"),
                "p2_mnv3l_cub_val_recal_crop_replay_vs_region_uniform":
                    label(mobile, "PreciseBN $-$ RegKL recal"),
                "p2_mnv3l_aircraft_val_recal_crop_replay_vs_region_uniform":
                    label(mobile, "PreciseBN $-$ RegKL recal"),
                "p2_mnv3l_aircraft_crop_bn_batch_vs_raw_crop_replay":
                    label(mobile, f"{replay} raw $-$ eval-BN raw"),
            }),
            ("MNv3-L with training-mode BN on crops", {
                ("W4", "cub", "train_update/raw", "Stage1/Replay_recal", "paired"):
                    label(mobile, "train-BN raw $-$ PreciseBN"),
                ("W4", "aircraft", "train_update/raw", "Stage1/Replay_recal", "paired"):
                    label(mobile, "train-BN raw $-$ PreciseBN"),
                ("W4", "cub", "train_update/recal", "Stage1/Replay_recal", "paired"):
                    label(mobile, "train-BN recal $-$ PreciseBN"),
                ("W4", "aircraft", "train_update/recal", "Stage1/Replay_recal", "paired"):
                    label(mobile, "train-BN recal $-$ PreciseBN"),
                ("W4", "cub", "train_update/recal", "Stage1/Replay_bn", "paired"):
                    label(mobile, f"train-BN recal $-$ {replay} raw"),
                ("W4", "aircraft", "train_update/recal", "Stage1/Replay_bn", "paired"):
                    label(mobile, f"train-BN recal $-$ {replay} raw"),
            }),
            ("EffB0 with raw or recalibrated BN", {
                "p2_effb0_cub_val_recal_crop_replay_vs_region_uniform":
                    label(eff, "PreciseBN $-$ RegKL recal"),
                "p2_effb0_aircraft_val_recal_crop_replay_vs_region_uniform":
                    label(eff, "PreciseBN $-$ RegKL recal"),
                "p2_effb0_cub_region_uniform_vs_G_modern_recal":
                    label(eff, f"RegKL recal $-$ {g} recal"),
                "p2_effb0_aircraft_region_uniform_vs_G_modern_recal":
                    label(eff, f"RegKL recal $-$ {g} recal"),
                "p2_effb0_cub_region_uniform_vs_G_modern_raw":
                    label(eff, f"RegKL recal $-$ {g} raw"),
                "p2_effb0_aircraft_region_uniform_vs_G_modern_raw":
                    label(eff, f"RegKL recal $-$ {g} raw"),
                "p2_effb0_cub_crop_bn_batch_vs_G_modern_recal":
                    label(eff, f"{replay} raw $-$ {g} recal"),
                "p2_effb0_aircraft_crop_bn_batch_vs_G_modern_recal":
                    label(eff, f"{replay} raw $-$ {g} recal"),
            }),
            ("Regional weighting and global label smoothing", {
                "p3_interaction_P3_region_sdd_vs_region_uniform":
                    label(mobile, "RegSDD recal $-$ RegKL recal"),
                ("W3", "cub", "G_modern_ls", "Stage1/RegKL", "paired"):
                    label(mobile, f"{ls} recal $-$ RegKL recal"),
                ("W3", "aircraft", "G_modern_ls", "Stage1/RegKL", "paired"):
                    label(mobile, f"{ls} recal $-$ RegKL recal"),
                ("W3", "cub", "G_modern_ls", "Stage1/Donor", "paired"):
                    label(mobile, f"{ls} recal $-$ Donor recal"),
                ("W3", "aircraft", "G_modern_ls", "Stage1/Donor", "paired"):
                    label(mobile, f"{ls} recal $-$ Donor recal"),
            }),
        ], r"PreciseBN uses eval-BN crop replay with whole-image recalibration. For train-BN, raw and recal "
           rf"use the same raw-selected epoch. {replay} uses crop batch statistics without updating running "
           r"buffers. RegSDD doubles the regional KL weight when teacher predictions differ in correctness "
           r"between a crop and the separate full-frame overview. LS smooths global labels. Aircraft $-$ CUB denotes the difference "
           r"between dataset-specific contrasts."),
        ("Crop resolution, context and target assignment", [
            ("Crop source and access to whole-image context", {
                "p3_d2_cub_crop_replay_vs_region_uniform":
                    label(frozen, "Native replay $-$ RegKL"),
                "p3_d2_aircraft_crop_replay_vs_region_uniform":
                    label(frozen, "Native replay $-$ RegKL"),
                "p3_d2_cub_crop_replay_vs_deploy_grid":
                    label(frozen, "Native replay $-$ overview replay (352 px)"),
                "p3_d2_aircraft_crop_replay_vs_deploy_grid":
                    label(frozen, "Native replay $-$ overview replay (352 px)"),
                "p3_e3_cub_deploy_grid_vs_deploy_176":
                    label(frozen, "Overview replay (352 px) $-$ overview replay (176 px)"),
                "p3_e3_aircraft_deploy_grid_vs_deploy_176":
                    label(frozen, "Overview replay (352 px) $-$ overview replay (176 px)"),
                "p3_e3_cub_deploy_176_vs_region_uniform":
                    label(frozen, "Overview replay (176 px) $-$ RegKL"),
                "p3_e3_aircraft_deploy_176_vs_region_uniform":
                    label(frozen, "Overview replay (176 px) $-$ RegKL"),
                "p3_e3_interaction_deploy_176_vs_region_uniform":
                    label(frozen, "Overview replay (176 px) $-$ RegKL"),
            }),
            ("Supervision of native crops", {
                "p3_d2_cub_crop_replay_vs_overview":
                    label(frozen, "Replay with crop targets $-$ Replay with overview targets"),
                "p3_d2_aircraft_crop_replay_vs_overview":
                    label(frozen, "Replay with crop targets $-$ Replay with overview targets"),
                "p3_d2_cub_crop_replay_hard_vs_G":
                    label(frozen, "Hard replay $-$ $G$"),
                "p3_d2_aircraft_crop_replay_hard_vs_G":
                    label(frozen, "Hard replay $-$ $G$"),
                "p3_d2_cub_crop_replay_vs_G":
                    label(frozen, "Soft replay $-$ $G$"),
                "p3_d2_aircraft_crop_replay_vs_G":
                    label(frozen, "Soft replay $-$ $G$"),
            }),
            ("Alignment of teacher targets with replayed crops", {
                "p3_e1_cub_crop_replay_vs_vfixed":
                    label(frozen, "Aligned crop replay $-$ VFixed replay"),
                "p3_e1_aircraft_crop_replay_vs_vfixed":
                    label(frozen, "Aligned crop replay $-$ VFixed replay"),
                "p3_e1_interaction_crop_replay_vs_vfixed":
                    label(frozen, "Aligned crop replay $-$ VFixed replay"),
                "p3_e1_cub_crop_replay_vfixed_vs_G":
                    label(frozen, "VFixed replay $-$ $G$"),
                "p3_e1_aircraft_crop_replay_vfixed_vs_G":
                    label(frozen, "VFixed replay $-$ $G$"),
            }),
        ], r"Native replay crops the original image and resizes each crop to $352\times352$. Overview replay "
           r"crops the $352\times352$ whole-image input and resizes each crop to the indicated side length "
           r"in pixels. RegKL pools regions from shared whole-image features. Soft replay uses the "
           r"corresponding teacher crop, Hard replay uses the image label and VFixed replay permutes crop "
           r"targets within the image. With DINOv2, Native replay, Replay with crop targets, Soft replay and "
           r"Aligned crop replay name the same runs. $G$ denotes center-crop KD. Aircraft $-$ CUB subtracts the CUB "
           r"contrast from the Aircraft contrast."),
        ("Teacher calibration and crop supervision", [
            ("Ten-view reliability weighting versus confidence-based crop supervision", {
                "p4_tv_cub_mnv3s_dinov2_Bw_vs_FerKD":
                    label(small, "OOF-weighted PerView $-$ FerKD"),
                "p4_tv_aircraft_mnv3s_dinov2_Bw_vs_FerKD":
                    label(small, "OOF-weighted PerView $-$ FerKD"),
                "p4_tv_cub_rn18_dinov2_Bw_vs_FerKD":
                    label(resnet, "OOF-weighted PerView $-$ FerKD"),
                "p4_tv_cub_mnv3s_vitb16_Bw_vs_FerKD":
                    label(small_vit, "OOF-weighted PerView $-$ FerKD"),
                "p4_tv_aircraft_mnv3s_vitb16_Bw_vs_FerKD":
                    label(small_vit, "OOF-weighted PerView $-$ FerKD"),
            }),
            ("Calibrated center-crop KD versus regional KD", {
                "p4_d1_cub_dinov2_G_cal_vs_region_uniform":
                    label(frozen, f"{cal} (full head) $-$ RegKL"),
                "p4_d1_aircraft_dinov2_G_cal_vs_region_uniform":
                    label(frozen, f"{cal} (full head) $-$ RegKL"),
                "p4_d1_cub_vitb16_G_cal_vs_region_uniform":
                    label(vit, f"{cal} (full head) $-$ RegKL"),
            }),
            ("Calibrated center-crop KD with different teacher heads", {
                "p4_d1_cub_dinov2_G_oof_vs_G_cal":
                    label(frozen, f"{cal} (OOF head) $-$ {cal} (full head)"),
                "p4_d1_aircraft_dinov2_G_oof_vs_G_cal":
                    label(frozen, f"{cal} (OOF head) $-$ {cal} (full head)"),
                "p4_d1_cub_vitb16_G_oof_vs_G_cal":
                    label(vit, f"{cal} (OOF head) $-$ {cal} (full head)"),
                "p4_d1_aircraft_vitb16_G_oof_vs_G_cal":
                    label(vit, f"{cal} (OOF head) $-$ {cal} (full head)"),
            }),
            ("Hard and soft crop labels with the supervised teacher", {
                "p4_e2_cub_vitb16_hard_vs_G":
                    label(vit, "Hard replay $-$ $G$"),
                "p4_e2_aircraft_vitb16_hard_vs_G":
                    label(vit, "Hard replay $-$ $G$"),
                "p4_e2_cub_vitb16_soft_vs_G":
                    label(vit, "Soft replay $-$ $G$"),
                "p4_e2_aircraft_vitb16_soft_vs_G":
                    label(vit, "Soft replay $-$ $G$"),
            }),
            ("Relative regional logits and regional loss weighting", {
                "v4_reported_cub_mnv3l_strongest_aircraft":
                    label(frozen, "Relative-logit replay $-$ RegSDD"),
                "v4_reported_aircraft_mnv3l_strongest_aircraft":
                    label(frozen, "Relative-logit replay $-$ RegSDD"),
            }),
        ], r"PerView weights reflect out-of-fold confidence in the true class. FerKD filters and "
           r"calibrates crop targets by teacher confidence. $G$ uses uncalibrated center-crop logits. Both "
           rf"versions of {cal} use out-of-fold temperatures. The full head sees the full training split and "
           r"the OOF head excludes the image's fold. Relative-logit KD matches regional logits after "
           r"subtracting the separate full-frame overview logits."),
        ("Regional temperature, teacher heads and Swin-T", [
            ("Swapped regional temperature", {
                ("W2", "cub", "Donor", "VFixed", "paired"):
                    label(mobile, r"Donor (swapped $\tau$) $-$ VFixed (swapped $\tau$)"),
                ("W2", "aircraft", "Donor", "VFixed", "paired"):
                    label(mobile, r"Donor (swapped $\tau$) $-$ VFixed (swapped $\tau$)"),
                ("W2", "cub", "Donor", "VFixed", "difference_of_differences"):
                    label(mobile, r"(Donor $-$ VFixed), swapped $\tau$ $-$ native $\tau$"),
                ("W2", "aircraft", "Donor", "VFixed", "difference_of_differences"):
                    label(mobile, r"(Donor $-$ VFixed), swapped $\tau$ $-$ native $\tau$"),
            }),
            ("Out-of-fold regional targets", {
                ("Tail A", "cub", "Donor", "VFixed", "paired"):
                    label(mobile, "OOF Donor $-$ OOF VFixed"),
                ("Tail A", "cub", "Donor", "VFixed", "difference_of_differences"):
                    label(mobile, "(Donor $-$ VFixed), OOF $-$ full head"),
                ("Tail A", "cub", "RegKL", "Stage1/RegKL", "paired"):
                    label(mobile, "OOF RegKL $-$ full-head RegKL"),
                ("Tail A", "cub", "Donor", "Stage1/Donor", "paired"):
                    label(mobile, "OOF Donor $-$ full-head Donor"),
                ("Tail A", "cub", "VFixed", "Stage1/VFixed", "paired"):
                    label(mobile, "OOF VFixed $-$ full-head VFixed"),
            }),
            ("Swin-T crop replay and regional controls", {
                ("5a", "cub", "crop_replay", "Donor", "paired"):
                    label(swin, "Replay $-$ Donor"),
                ("5a", "aircraft", "crop_replay", "Donor", "paired"):
                    label(swin, "Replay $-$ Donor"),
                ("5a", "aircraft-cub", "crop_replay", "Donor", "interaction"):
                    label(swin, "Replay $-$ Donor"),
                ("5a", "cub", "crop_replay", "VFixed", "paired"):
                    label(swin, "Replay $-$ VFixed"),
                ("5a", "aircraft", "crop_replay", "VFixed", "paired"):
                    label(swin, "Replay $-$ VFixed"),
                ("5a", "aircraft-cub", "crop_replay", "VFixed", "interaction"):
                    label(swin, "Replay $-$ VFixed"),
                ("5a", "cub", "Donor", "VFixed", "paired"):
                    label(swin, "Donor $-$ VFixed"),
                ("5a", "aircraft", "Donor", "VFixed", "paired"):
                    label(swin, "Donor $-$ VFixed"),
                ("5a", "aircraft-cub", "Donor", "VFixed", "interaction"):
                    label(swin, "Donor $-$ VFixed"),
                ("5a", "cub", "VFixed", "G_modern", "paired"):
                    label(swin, f"VFixed $-$ {g}"),
                ("5a", "aircraft", "VFixed", "G_modern", "paired"):
                    label(swin, f"VFixed $-$ {g}"),
                ("5a", "aircraft-cub", "VFixed", "G_modern", "interaction"):
                    label(swin, f"VFixed $-$ {g}"),
            }),
        ], r"The swap changes the regional temperature and recalibrates the loss weight. Native denotes the "
           r"original calibration. OOF regional targets exclude the receiving fold, whereas full-head "
           r"targets use the entire training split. MNv3-L uses recalibrated BN. Swin-T uses LayerNorm. "
           r"Parentheses enclose a paired contrast evaluated under both settings. Aircraft $-$ CUB denotes "
           r"an interaction. Unadjusted $p$ values mark exploratory comparisons."),
        ("Stanford Cars with raw and recalibrated BN", [
            ("Crop replay with batch statistics at the raw-selected epoch", {
                ("5b", "cars", "crop_replay_bn", "crop_replay_recal", "paired"):
                    label(mobile, f"{replay} raw $-$ PreciseBN"),
                ("5b", "cars", "crop_replay_bn", "ClassMean", "paired"):
                    label(mobile, f"{replay} raw $-$ ClassMean recal"),
                ("5b", "cars", "crop_replay_bn", "Donor", "paired"):
                    label(mobile, f"{replay} raw $-$ Donor recal"),
                ("5b", "cars", "crop_replay_bn", "VFixed", "paired"):
                    label(mobile, f"{replay} raw $-$ VFixed recal"),
                ("5b", "cars", "crop_replay_bn", "G_modern_ls", "paired"):
                    label(mobile, f"{replay} raw $-$ {ls} recal"),
                ("5b", "cars", "crop_replay_bn", "G_modern", "paired"):
                    label(mobile, f"{replay} raw $-$ {g} recal"),
            }),
            ("The same replay model after BN recalibration", {
                ("5b", "cars", "crop_replay_bn/recal", "crop_replay_recal/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ PreciseBN"),
                ("5b", "cars", "crop_replay_bn/recal", "RegKL/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ RegKL recal"),
                ("5b", "cars", "crop_replay_bn/recal", "ClassMean/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ ClassMean recal"),
                ("5b", "cars", "crop_replay_bn/recal", "Donor/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ Donor recal"),
                ("5b", "cars", "crop_replay_bn/recal", "VFixed/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ VFixed recal"),
                ("5b", "cars", "crop_replay_bn/recal", "G_modern_ls/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ {ls} recal"),
                ("5b", "cars", "crop_replay_bn/recal", "G_modern/recal", "paired"):
                    label(mobile, f"{replay} recal $-$ {g} recal"),
            }),
            ("Recalibrated evaluation-mode crop replay versus single-pass students", {
                ("5b", "cars", "crop_replay_recal", "RegKL", "paired"):
                    label(mobile, "PreciseBN $-$ RegKL recal"),
                ("5b", "cars", "crop_replay_recal", "ClassMean", "paired"):
                    label(mobile, "PreciseBN $-$ ClassMean recal"),
                ("5b", "cars", "crop_replay_recal", "Donor", "paired"):
                    label(mobile, "PreciseBN $-$ Donor recal"),
                ("5b", "cars", "crop_replay_recal", "VFixed", "paired"):
                    label(mobile, "PreciseBN $-$ VFixed recal"),
                ("5b", "cars", "crop_replay_recal", "G_modern_ls", "paired"):
                    label(mobile, f"PreciseBN $-$ {ls} recal"),
                ("5b", "cars", "crop_replay_recal", "G_modern", "paired"):
                    label(mobile, f"PreciseBN $-$ {g} recal"),
            }),
            ("Single-pass controls with recalibrated BN", {
                ("5b", "cars", "RegKL", "G_modern_ls", "paired"):
                    label(mobile, f"RegKL recal $-$ {ls} recal"),
                ("5b", "cars", "ClassMean", "VFixed", "paired"):
                    label(mobile, "ClassMean recal $-$ VFixed recal"),
                ("5b", "cars", "Donor", "VFixed", "paired"):
                    label(mobile, "Donor recal $-$ VFixed recal"),
                ("5b", "cars", "Donor", "G_modern_ls", "paired"):
                    label(mobile, f"Donor recal $-$ {ls} recal"),
                ("5b", "cars", "VFixed", "G_modern_ls", "paired"):
                    label(mobile, f"VFixed recal $-$ {ls} recal"),
            }),
        ], rf"{replay} uses the raw-selected epoch in the first two panels. The second panel replaces its running "
           r"statistics at that epoch. All other arms use recalibrated BN for selection and evaluation. "
           rf"PreciseBN recalibrates eval-BN crop replay. {g} is center-crop KD and LS smooths its hard "
           r"labels. Rows with $p$ compare the recalibrated states outside the core BH family."),
    ]


def build_supp_contrasts_table(s1: dict, s2: dict, sources: list[Path], *,
                               eff_dev: dict, cars_val: dict, holm_lost: set) -> str:
    s1c, s1a = _index_s1(s1)
    s2c, _ = _index_s2(s2)
    by_q = by_adjust(s2)
    pair = ("cub", "aircraft")
    g = r"$G_{\mathrm{mod}}$"
    ls = rf"({g}+LS)"
    replay = r"Replay$_{\mathrm{bn}}$"

    shown_first, shown_second = set(), set()

    def first(label, key, *, reverse=False):
        if key in shown_first:
            raise ValueError(f"Duplicate report contrast: {key}")
        shown_first.add(key)
        row = _contrast_row(label, s1c[key], reverse=reverse)
        if key in holm_lost:
            row = row.replace(" & confirmed \\\\", r" & confirmed$^\dagger$ \\", 1)
            if r"$^\dagger$" not in row:
                raise ValueError(f"Holm marker not applied: {key}")
        return row

    def second(label, group, ds, left, right, kind="paired", *, reverse=False):
        key = (group, ds, left, right, kind)
        if key in shown_second:
            raise ValueError(f"Duplicate report contrast: {key}")
        shown_second.add(key)
        return _contrast_row(label, s2c[key], reverse=reverse, by=by_q.get(key))

    def descriptive(label, ds, n, value, bounds=None):
        level, ci, source = "--", "--", "descriptive"
        if bounds is not None:
            level, ci, source = r"$95\%$", _fmt_ci(bounds), r"paired $t$"
        return rf"{label} & {_DATASET_NAMES[ds]} & {n} & ${value:+.2f}$ & {level} & {ci} & {source} \\"

    # BN state and selection are properties of each side of a comparison.
    train_bn, eval_bn, eff_bn, desc_bn = [], [], [], []
    for ds in pair:
        for a, b, name in [
            ("train_update/raw", "Stage1/G_modern", f"train-BN raw $-$ {g} recal"),
            ("train_update/recal", "Stage1/G_modern", f"train-BN recal $-$ {g} recal"),
            ("train_update/raw", "Stage1/Replay_bn", f"train-BN raw $-$ {replay}"),
            ("train_update/recal", "train_update/raw", "train-BN recal $-$ raw (same epoch)"),
        ]:
            train_bn.append(second(name, "W4", ds, a, b))
        for suffix, label in [
            ("raw_crop_replay_vs_G_modern", f"eval-BN raw $-$ {g} raw"),
            ("raw_crop_replay_vs_region_uniform", "eval-BN raw $-$ RegKL raw"),
            ("G_modern_rrc_vs_G_modern", f"{g} with RRC $-$ {g} raw"),
            ("crop_bn_batch_vs_region_uniform_e4", f"{replay} $-$ RegKL raw"),
            ("crop_bn_batch_vs_val_recal", f"{replay} $-$ PreciseBN"),
        ]:
            reverse = ds == "aircraft" and suffix == "crop_bn_batch_vs_region_uniform_e4"
            eval_bn.append(first(f"RegKL raw $-$ {replay}" if reverse else label,
                                 f"p2_mnv3l_{ds}_{suffix}", reverse=reverse))
        for suffix, label in [
            ("G_modern_recal_vs_raw", f"{g} recal $-$ raw"),
            ("val_recal_crop_replay_vs_G_modern_recal", f"PreciseBN $-$ {g} recal"),
            ("crop_bn_batch_vs_val_recal", f"{replay} $-$ PreciseBN"),
            ("crop_bn_batch_vs_region_uniform", f"{replay} $-$ RegKL recal"),
        ]:
            reverse = ds == "aircraft" and suffix == "crop_bn_batch_vs_region_uniform"
            eff_bn.append(first(f"RegKL recal $-$ {replay}" if reverse else label,
                                f"p2_effb0_{ds}_{suffix}", reverse=reverse))

        def scores(group, arm):
            return {j["seed"]: j["macro_recall_pct"] for j in s1["jobs"]
                    if j["group"] == group and j["dataset"] == ds and j["arm"] == arm}

        ref = scores("modern_ft_mnv3l_mech", "G_modern")
        raw = scores("modern_ft_mnv3l_e4_raw", "G_modern")
        desc_bn.append(descriptive(f"{g} recal $-$ raw", ds, len(ref), mean(ref[s] - raw[s] for s in ref)))
        for label, arm in [("PreciseBN", "crop_replay_val_recal"), (replay, "crop_replay_crop_bn_batch")]:
            obs = scores("modern_ft_mnv3l_bnfix", arm)
            m, lo, hi = paired_t_interval([obs[s] - ref[s] for s in ref])
            desc_bn.append(descriptive(f"{label} $-$ {g} recal", ds, len(ref), m, (lo, hi)))
    eval_bn.append(first("PreciseBN $-$ eval-BN raw", "p2_mnv3l_aircraft_val_recal_vs_raw_crop_replay"))
    cars_bn = [
        second(f"RegKL $-$ {replay}", "5b", "cars", "crop_replay_bn", "RegKL", reverse=True),
        second(f"{replay} raw $-$ recal (same epoch)", "5b", "cars",
               "crop_replay_bn/recal", "crop_replay_bn/raw", reverse=True),
    ]
    dev = []
    for name, key in [(g, "G_modern/raw"), ("PreciseBN", "crop_replay/val_recal"),
                      (replay, "crop_replay/crop_bn_batch")]:
        runs = eff_dev["bn_trajectory"]["aircraft"][key]
        change = 100 * mean(r["epoch60_recal_recall"] for r in runs) - eff_dev["arm_means_pct"]["aircraft"][key]
        dev.append(descriptive(f"EffB0, {name}, epoch 60 recal $-$ selected", "aircraft", len(runs), change))
    for name, key in [("PreciseBN", "crop_replay_recal"), (replay, "crop_replay_bn")]:
        rows = cars_val["arms"][key]["by_seed"].values()
        change = mean(r["raw"]["macro_recall_pct"] - r["recal"]["macro_recall_pct"] for r in rows)
        dev.append(descriptive(f"MNv3-L, {name}, raw $-$ recal", "cars", len(rows), change))
    bn = _supp_page("Batch normalization and crop replay", [
        ("MNv3-L with training-mode crop statistics", train_bn),
        ("MNv3-L with raw and recalibrated selection", eval_bn),
        ("MNv3-L descriptive comparisons", desc_bn),
        ("EfficientNet-B0", eff_bn),
        ("MNv3-L on Stanford Cars", cars_bn),
        ("Validation only", dev),
    ], r"Raw and recal denote the original and recalibrated BN states. PreciseBN and eval-BN raw "
       r"select epochs separately. The paired $t$ intervals use the five paired seed differences "
       r"with four degrees of freedom. RRC denotes random resized cropping. Cars validation uses "
       r"the same selected epoch for both states. $\dagger$: confirmed by the interval rule but not "
       r"retained by Holm correction across the Stage~1 primary contrasts.", first=True)

    regional, regularizers, interactions = [], [], []
    comparisons = [
        ("P1_region_uniform_vs_vfixed", "RegKL", "VFixed"),
        ("P2_region_uniform_vs_donor", "RegKL", "Donor"),
        ("region_uniform_vs_G_modern", "RegKL", "G_modern"),
        ("vfixed_vs_G_modern", "VFixed", "G_modern"),
        ("donor_vs_G_modern", "Donor", "G_modern"),
    ]
    for suffix, left, right in comparisons:
        label = f"{left} $-$ {g if right == 'G_modern' else right}"
        regional.extend([first(label, f"p3_cub_{suffix}"),
                         second(label, "5b", "cars", left, right),
                         first(label, f"p3_aircraft_{suffix}")])
        interactions.append(first(label, f"p3_interaction_{suffix}"))
    for label, a, b in [
        (f"{ls} $-$ {g}", "G_modern_ls", "G_modern"),
        (f"ClassMean $-$ {g}", "ClassMean", "G_modern"),
        (f"ClassMean $-$ {ls}", "ClassMean", "G_modern_ls"),
        ("ClassMean $-$ RegKL", "ClassMean", "RegKL"),
        ("ClassMean $-$ Donor", "ClassMean", "Donor"),
    ]:
        for ds in ("cub", "cars", "aircraft"):
            if ds == "cars":
                rev = b == "RegKL"
                left, right = (b, a) if rev else (a, b)
                row = second(label, "5b", ds, left, right, reverse=rev)
            elif b == "G_modern_ls":
                row = second(label, "W3", ds, b, a, reverse=True)
            else:
                row = second(label, "W3", ds, a, f"Stage1/{b}")
            regularizers.append(row)
    controls = [first("RegSDD $-$ RegKL", f"p3_{ds}_P3_region_sdd_vs_region_uniform") for ds in pair]
    mechanism = _supp_page("Regional targets on MNv3-L at the calibrated temperature", [
        ("Alignment, image identity and global baselines", regional),
        ("Class means and global label smoothing", regularizers),
        ("Cross-dataset differences in the indicated contrasts", interactions),
        ("Regional loss weighting", controls),
    ], rf"{g} is the center-crop KD baseline. LS smooths global labels. Donor uses the corresponding "
       r"locations of another same-class image. ClassMean broadcasts a cross-fold class average. "
       r"Each interaction subtracts the CUB contrast from the Aircraft contrast.")

    changes, within, oof = [], [], []
    for ds in pair:
        for arm in ("RegKL", "Donor", "VFixed"):
            changes.append(second(arm, "W2", ds, arm, f"Stage1/{arm}"))
        for arm in ("VFixed", "Donor"):
            label = f"RegKL $-$ {arm}"
            changes.append(second(f"({label})", "W2", ds, "RegKL", arm, "difference_of_differences"))
            within.append(second(label, "W2", ds, "RegKL", arm))
    for arm in ("VFixed", "Donor"):
        label = f"RegKL $-$ {arm}"
        oof.append(second(label, "Tail A", "cub", "RegKL", arm))
        oof.append(second(f"({label}), OOF $-$ full-split head", "Tail A", "cub",
                          "RegKL", arm, "difference_of_differences"))
    n_swap, delta = aircraft_swap(s2)
    swap_vs_g = descriptive(f"RegKL after swap $-$ {g}", "aircraft", n_swap, delta)

    swin, swin_int = [], []
    for left, right in [("crop_replay", "G_modern"), ("crop_replay", "RegKL"),
                        ("RegKL", "G_modern"), ("RegKL", "VFixed"), ("RegKL", "Donor"),
                        ("Donor", "G_modern")]:
        label = f"{'Replay' if left == 'crop_replay' else left} $-$ {g if right == 'G_modern' else right}"
        swin.extend(second(label, "5a", ds, left, right) for ds in pair)
        swin_int.append(second(label, "5a", "aircraft-cub", left, right, "interaction"))
    interventions = _supp_page("Temperature, out-of-fold targets and the Swin-T control", [
        (r"MNv3-L temperature swap minus original setting (exploratory, unadjusted $p$)", changes),
        (r"MNv3-L comparisons within the swapped setting (BH-adjusted $q$)", within),
        ("MNv3-L with swapped temperature versus center-crop KD", [swap_vs_g]),
        ("MNv3-L with out-of-fold (OOF) regional targets", oof),
        ("Swin-T with original calibration", swin),
        ("Swin-T cross-dataset differences", swin_int),
    ], r"The swap recalibrates the regional weight $\lambda$ with the new $\tau$. Parentheses mark "
       r"a change in a paired difference. OOF replaces regional targets on CUB and recalibrates $\lambda$ by the same rule. Each comparison uses "
       r"only the available common seeds. The BH family is unchanged across panels.")

    efficiency = []
    for student, arm in [("MNv3-L", "mnv3l"), ("EffB0", "effb0")]:
        efficiency.append(first(f"{student} $-$ 10-view MNv3-S", f"p1_cub_sv_{arm}_vs_tenview_mnv3s_B"))
        single = s1a["p1_equal_macs_sv", "cub", f"sv_{arm}", "raw"]
        multi = s1a["tenview_dinov2_rn18", "cub", "B_a1", "raw"]
        efficiency.append(descriptive(f"{student} $-$ 10-view ResNet-18", "cub", single["n_seeds"],
                                      single["macro_recall_pct"] - multi["macro_recall_pct"]))
    ten_view, diagnostics = [], []
    for teacher, tid in [("DINOv2", "dinov2"), ("ViT-B/16", "vitb16")]:
        for ds in pair:
            for model, mid in [("MNv3-S", "mnv3s"), ("RN18", "rn18")]:
                if mid == "rn18" and (ds != "cub" or tid != "dinov2"):
                    continue
                for suffix, name in [("B_vs_A", "PerView $-$ Global KD"), ("Bw_vs_B", "OOF-weighted PerView $-$ PerView"),
                                     ("B_vs_Vfixed", "PerView $-$ VFixed")]:
                    if suffix != "B_vs_Vfixed" or tid == "dinov2":
                        ten_view.append(first(f"{teacher}, {model}, {name}", f"p4_tv_{ds}_{mid}_{tid}_{suffix}"))
            for suffix, name in [
                ("G_cal_vs_G", r"$G_{\rm cal} - G$"),
                ("region_uniform_vs_G", r"RegKL $-$ $G$"),
                ("region_uniform_cal_vs_G_cal", r"$R_{\rm cal}$ $-$ $G_{\rm cal}$"),
            ]:
                diagnostics.append(first(f"{teacher}, {name}", f"p4_d1_{ds}_{tid}_{suffix}"))
            if tid == "vitb16" and ds == "aircraft":
                diagnostics.append(first(r"ViT-B/16, $G_{\rm cal}$ $-$ RegKL",
                                         "p4_d1_aircraft_vitb16_G_cal_vs_region_uniform"))
            diagnostics.append(first(f"{teacher}, Hard replay $-$ Soft replay", f"p4_e2_{ds}_{tid}_hard_vs_soft"))
    relative = [first(f"{student}, Relative-logit replay $-$ plain replay", f"v4_{prefix}_{ds}_{mid}_comparator")
                for student, prefix, mid in [("MNv3-L", "h1", "mnv3l"), ("EffB0", "reported", "effb0")]
                for ds in pair]
    relative.extend([first("MNv3-L, Relative-logit replay $-$ same with VFixed relative-logit targets", "v4_h2_cub_mnv3l_fixed_mismatch"),
                     first("MNv3-L, Relative-logit replay $-$ same with Donor relative-logit targets", "v4_h2_cub_mnv3l_cross_image_donor")])
    boundary = _supp_page("Single-image, ten-view and teacher comparisons with frozen BN (20 epochs)", [
        ("CUB single-image versus ten-view students", efficiency),
        ("Ten-view students with each teacher", ten_view),
        ("Single-image MNv3-L with each teacher", diagnostics),
        ("Relative-logit controls", relative),
    ], r"OOF-weighted PerView uses out-of-fold reliability. RN18 denotes ResNet-18. The subscript cal marks calibration "
       r"of the global center-crop target. Hard replay and Soft replay refer to the crop supervision. The 97.5\% Relative-logit replay "
       r"versus plain replay contrasts on MNv3-L additionally require a mean improvement of at least 0.5\,pp.")

    extra = []
    for title, panels, note in _supp_contrast_panels(g, ls, replay):
        groups = []
        for heading, labels in panels:
            rows = []
            for key, label in labels.items():
                if isinstance(key, str):
                    rows.append(first(label, key))
                else:
                    rows.append(second(label, *key))
            groups.append((heading, rows))
        extra.append(_supp_page(title, groups, note))

    unmapped = (s1c.keys() - shown_first) | (s2c.keys() - shown_second)
    if unmapped:
        raise ValueError(f"Unmapped report contrasts: {sorted(map(str, unmapped))}")
    if len(shown_first) + len(shown_second) != len(s1["contrasts"]) + len(s2["contrasts"]):
        raise ValueError("A report contrast is duplicated or missing")
    return "\n\n".join([bn, mechanism, interventions, boundary, *extra, _source_comments(sources)]) + "\n"


# =============================================================================
# SUPPLEMENTARY: test-family overview and logged regional loss
# =============================================================================
_STAGE1_RULE = r"Prespecified 95\% interval rule, directional or two-sided, no correction"
_STAGE1_REPORTED_RULE = (
    r"Prespecified interval rule (95\%; 97.5\% for four contrasts, two of which also require a mean gain of at least "
    r"0.5\,pp), directional or two-sided, no correction"
)


def build_family_roadmap_table(comparisons: list, audit: dict, local: dict, swint: dict, cars: dict,
                               sources: list[Path]) -> str:
    def count(family: str, tier: str | None = None) -> int:
        n = sum(1 for c in comparisons if c["family_id"] == family and (tier is None or c.get("tier") == tier))
        if n == 0:
            raise ValueError(f"no comparisons in family {family!r} tier {tier!r}")
        return n

    reported = [c for c in comparisons if c["family_id"] == "stage1_interval" and c.get("tier") == "reported"]
    strict = [c for c in reported if c["confidence"] == 0.975]
    if (len(strict), sum(c.get("min_effect_pp") == 0.5 for c in strict)) != (4, 2):
        raise ValueError("the reported tier no longer matches its interval rule")
    cars_s, cars_a = count("cars_without_S_bh"), count("cars_without_A_bh")
    if cars_s != cars_a:
        raise ValueError("the two Cars cohorts must share one family size")
    def separate(plan):
        sizes = [len(plan["datasets"]) * len(tests) for tests in plan["families"].values()]
        listed = ", ".join(map(str, sizes[:-1])) + f" and {sizes[-1]}"
        return sum(sizes), f"Separate BH families of {listed} tests; BY and Holm as sensitivity"

    followup = r"Separate BH family; equivalence if the 90\% interval lies inside $\pm\MarginPP$\,pp"
    rows = [
        ("Stage~1 primary", count("stage1_interval", "primary"),
         _STAGE1_RULE + "; Holm and BH as sensitivity", "Development results"),
        ("Stage~1 secondary", count("stage1_interval", "secondary"), _STAGE1_RULE, "Development results"),
        ("Stage~1 reported", count("stage1_interval", "reported"), _STAGE1_REPORTED_RULE, "Development results"),
        ("Stage~1 interactions", count("stage1_interval", "interaction"), _STAGE1_RULE, "Development results"),
        ("Stage~2 core", count("stage2_core"),
         r"Two-sided bootstrap $p$, BH at $q\le\FdrLevel$; BY as sensitivity", "Stage~1 results"),
        ("Stage~2 exploratory", count("stage2_exploratory"), r"Unadjusted two-sided $p$, descriptive",
         "Stage~1 results"),
        ("Class-prior primary", count("prior_bh"), followup, r"Initial Stage~2 results, including \mbox{ClassMean}"),
        ("Class-prior descriptive", count("prior_descriptive"), "Descriptive",
         r"Initial Stage~2 results, including \mbox{ClassMean}"),
        ("Full frame, Aircraft", r"\FullFrameTests", followup, "Stage~1 results"),
        ("Full frame, CUB", r"\FullFrameTests", followup, "Stage~1 and Aircraft full-frame results"),
        (r"$G_{\mathrm{cal}}$, CUB and Aircraft", r"\GcalTests", followup,
         "Stage~1 results, including 20-epoch calibration"),
        (r"Nine-site control (\globnine{}), Family~A", count("nine_a_bh"),
         followup + r"; BY, Holm and paired $t$ as sensitivity",
         r"Stage~1, Stage~2, class-prior and $G_{\mathrm{cal}}$ results"),
        (r"Matched $R_{\mathrm{cal}}$, Family~B", count("nine_b_bh"),
         followup + r"; BY, Holm and paired $t$ as sensitivity",
         r"Stage~1, Stage~2, class-prior and $G_{\mathrm{cal}}$ results"),
        (r"Matched $R_{\mathrm{cal}}$ descriptive", count("nine_descriptive"), "Descriptive",
         r"Stage~1, Stage~2, class-prior and $G_{\mathrm{cal}}$ results"),
        ("Paired target audit", *separate(audit), "Main and follow-up results, including joint recipe swaps"),
        ("Local recipe and dispersion", *separate(local), "Main results, including joint recipe swaps"),
        ("Swin-T class mean", *separate(swint), "All preceding results"),
        ("Swin-T calibration effect", len(swint["datasets"]) * len(_SWINT_CHANGES), "Unadjusted two-sided $p$, post hoc",
         "All results; reuses existing predictions"),
        ("Calibrated Cars", len(cars["students"]) * len(cars["statistics"]["pairs"]),
         "Separate BH family across both students; BY and Holm as sensitivity",
         "All preceding results, including uncalibrated MNv3-L on Cars"),
        ("Cars cohorts $S$ and $A$", f"{cars_s}+{cars_a}",
         f"BH within the {cars_s} Cars comparisons of each cohort, descriptive",
         "Full-split results; reuses existing predictions"),
        ("Cars supplementary", count("cars_supplementary"), "Descriptive",
         "Full-split results; reuses existing predictions"),
    ]
    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\setlength{\tabcolsep}{3pt}\renewcommand{\arraystretch}{0.97}",
        r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.22\linewidth}r >{\raggedright\arraybackslash}p{0.39\linewidth} >{\raggedright\arraybackslash}p{0.305\linewidth}@{}}",
        r"\toprule",
        r"Family & Tests & Decision rule & Results visible at specification \\",
        r"\midrule",
    ]
    lines += [f"{name} & {n} & {rule} & {seen} \\\\" for name, n, rule, seen in rows]
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{Test families. Each family is corrected only within itself. \emph{Reported} marks registered Stage~1 "
            r"contrasts outside the primary, secondary and interaction tiers. \emph{Cars supplementary} compares recalibrated "
            r"\replaybn{} with the other seven Cars arms and with its own raw state in cohorts $S$ and $A$. The last column gives "
            r"the results that were visible when the family was specified, as recorded in the evidence "
            r"package; the follow-up families were frozen before their new test predictions.}"
        ),
        r"\label{tab:family-roadmap}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ]
    return "\n".join(lines)


_LOSS_ARMS = ("RegKL", "VFixed", "Donor", "ClassMean", "Perm", "Flat")
_LOSS_DATASETS = (("cub", "CUB"), ("aircraft", "Aircraft"), ("cars", "Cars"))


def build_regional_loss_table(data: dict, sources: list[Path]) -> str:
    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small\renewcommand{\arraystretch}{0.95}",
        r"\begin{tabular}{llrrr}",
        r"\toprule",
        r"Dataset & Arm & Epoch 1 & Selected epoch & $\lambda\times$ selected \\",
        r"\midrule",
    ]
    largest_sd = 0.0
    for k, (ds, label) in enumerate(_LOSS_DATASETS):
        block = data["datasets"][ds]
        coef = float(block["coef_a"])
        if k:
            lines.append(r"\midrule")
        for j, arm in enumerate(_LOSS_ARMS):
            runs = block["arms"][arm]
            if len(runs) != 5:
                raise ValueError(f"{ds} {arm}: expected five seeds")
            first = [float(r["local_epoch1"]) for r in runs]
            chosen = [float(r["local_selected"]) for r in runs]
            largest_sd = max(largest_sd, stdev(first), stdev(chosen))
            lines.append(
                f"{label if j == 0 else ''} & {arm} & ${mean(first):.3f}$ & ${mean(chosen):.3f}$ "
                f"& ${coef * mean(chosen):.3f}$ \\\\"
            )
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        (
            r"\caption{Logged regional term of MNv3-L, $\frac{T^2}{9}\sum_j\mathrm{KL}(r_j\Vert s_T(z_j))$ "
            r"before multiplication by $\lambda$, averaged over the training minibatches of an epoch and "
            r"over $\NumSeeds$ seeds. The selected epoch is the checkpoint each run used for testing. "
            r"All arms of a dataset share $\lambda$ ($\CubWeight$ on CUB, $\AirWeight$ on Aircraft and "
            r"$\CarsWeight$ on Cars). Perm permutes non-target probabilities and Flat equalizes them. "
            f"Seed standard deviations are at most ${largest_sd:.3f}$.}}"
        ),
        r"\label{tab:regional-loss}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ]
    return "\n".join(lines)


_PRIOR_DATASETS = (("cub", "W3"), ("aircraft", "W3"), ("cars", "5b"))
_PRIOR_CONTRASTS = (("ClassMean", "ClassMeanPerm"), ("ClassMeanPerm", "ClassMeanFlat"))


def _signed(value: float, bold: bool = False) -> str:
    text = f"{value:+.2f}".replace("-", "$-$")
    return rf"\textbf{{\boldmath {text}}}" if bold else text


def build_prior_table(s2, prior, sources):
    """Class-prior study: arm means and the six primary contrasts of the separate BH family."""
    _, s2a = _index_s2(s2)
    primary = {(r["dataset"], r["left"], r["right"]): r for r in prior["primary"]}
    if len(primary) != len(_PRIOR_DATASETS) * len(_PRIOR_CONTRASTS):
        raise ValueError("Unexpected class-prior primary family")
    scores = {}
    for job in prior["jobs"]:
        if job["arm"] in ("ClassMeanPerm", "ClassMeanFlat"):
            scores.setdefault((job["dataset"], job["arm"]), {})[job["seed"]] = 100 * float(job["macro_recall"])
    means = {}
    for ds, group in _PRIOR_DATASETS:
        summary = s2a[group, ds, "ClassMean", "recal"]
        seeds = summary["seed_ids"]
        means[ds, "ClassMean"] = summary["mean"]["macro_recall_pct"]
        for arm in ("ClassMeanPerm", "ClassMeanFlat"):
            if sorted(scores[ds, arm]) != sorted(seeds):
                raise ValueError(f"{ds} {arm}: seeds differ from ClassMean")
            means[ds, arm] = mean(scores[ds, arm].values())
        for left, right in _PRIOR_CONTRASTS:
            row = primary[ds, left, right]
            if sorted(row["seed_ids"]) != sorted(seeds):
                raise ValueError(f"{ds} {left}-{right}: unexpected paired seeds")
            if abs(means[ds, left] - means[ds, right] - row["mean_pp"]) > 1e-9:
                raise ValueError(f"{ds} {left}-{right}: arm means disagree with the paired contrast")
            if row["decision"] not in ("difference", "unresolved"):
                raise ValueError(f"{ds} {left}-{right}: caption assumes no equivalence, got {row['decision']}")

    order = [ds for ds, _ in _PRIOR_DATASETS]
    alpha = s2["statistics"]["bh_alpha"]
    p_vals = [r["p_two_sided"] for r in prior["primary"]]
    by_vals = _adjust(p_vals, "by")
    holm_vals = _adjust(p_vals, "holm")
    by_map = {(r["dataset"], r["left"], r["right"]): q for r, q in zip(prior["primary"], by_vals, strict=True)}
    holm_map = {(r["dataset"], r["left"], r["right"]): q for r, q in zip(prior["primary"], holm_vals, strict=True)}
    lost = {(r["dataset"], r["left"], r["right"]) for r, q in zip(prior["primary"], by_vals, strict=True)
            if r["decision"] == "difference" and q > alpha}
    if len(lost) != sum(r["decision"] == "difference" for r in prior["primary"]):
        raise ValueError("Class-prior table expects every BH difference to lose support under BY")
    if any(-0.5 < r["ci90_pp"][0] <= r["ci90_pp"][1] < 0.5 for r in prior["primary"]):
        raise ValueError("Class-prior table expects no contrast within the +-0.5 pp equivalence bounds")
    lines = [
        r"\begin{table}[!ht]",
        r"\centering\small",
        r"\caption{Complete class-prior permutation and flattening study (MNv3-L, \NumEpochs{} epochs, DINOv2-B/14, "
        r"$\NumSeeds$ paired seeds). Panel~A reports mean test macro recall (\%); all arms share the dataset's "
        r"native regional coefficient and preserve the true-class probability of \cmn{}. Panel~B reports the "
        r"separate $\PriorTests$-test BH family ($\Draws$ draws, root seed $\PriorRandom$), with $\CoverageLevel\%$ "
        r"and $\EquivCoverage\%$ bootstrap intervals (equivalence requires the $\EquivCoverage\%$ interval strictly "
        r"inside $\pm\MarginPP$\,pp), within-family BH, BY and Holm adjustments, positive seed counts and frozen "
        r"decisions ($^{\circ}$: BH-supported at $q\le\FdrLevel$ but not retained under BY).}",
        r"\label{tab:prior}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular*}{0.72\linewidth}{@{\extracolsep{\fill}}lccc@{}}",
        r"\toprule",
        r"\multicolumn{4}{@{}l}{\textbf{A. Mean test macro recall (\%)}} \\",
        r"Arm & CUB & Aircraft & Cars \\",
        r"\midrule",
    ]
    for label, arm in ((r"\cmn{}", "ClassMean"), (r"\textsc{ClassMeanPerm}", "ClassMeanPerm"),
                       (r"\textsc{ClassMeanFlat}", "ClassMeanFlat")):
        lines.append(rf"{label} & " + " & ".join(f"{means[ds, arm]:.2f}" for ds in order) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular*}",
        r"\par\medskip",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{1.4pt}",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrcclrrrrl@{}}",
        r"\toprule",
        r"\multicolumn{11}{@{}l}{\textbf{B. Primary contrasts (pp; separate $\PriorTests$-test BH family)}} \\",
        r"Dataset & Contrast & Mean & $\CoverageLevel\%$ CI & $\EquivCoverage\%$ CI & Wins & "
        r"\multicolumn{1}{c}{$p$} & BH $q$ & BY & Holm & Decision \\",
        r"\midrule",
    ])
    contrast_labels = {
        ("ClassMean", "ClassMeanPerm"): r"Identity (\cmn{}$-$Perm)",
        ("ClassMeanPerm", "ClassMeanFlat"): r"Shape (Perm$-$Flat)",
    }
    dec_labels = {"difference": "Difference", "unresolved": "Unresolved"}
    for ds in order:
        for left, right in _PRIOR_CONTRASTS:
            r = primary[ds, left, right]
            supported = r["decision"] == "difference"
            mark = r"$^{\circ}$" if (ds, left, right) in lost else ""
            lines.append(" & ".join([
                _DATASET_NAMES[ds],
                contrast_labels[left, right],
                "$" + (rf"\mathbf{{{r['mean_pp']:+.2f}}}" if supported else f"{r['mean_pp']:+.2f}") + "$" + mark,
                _fmt_ci(r["ci95_pp"]),
                _fmt_ci(r["ci90_pp"]),
                f"{r['winning_seeds']}/{len(r['seed_ids'])}",
                f"${r['p_two_sided']:.5f}$",
                f"${r['q_bh']:.5f}$",
                f"${by_map[ds, left, right]:.5f}$",
                f"${holm_map[ds, left, right]:.5f}$",
                f"{dec_labels[r['decision']]}{mark}",
            ]) + r" \\")
    lines += [
        r"\bottomrule", r"\end{tabular*}", r"\end{table}", _source_comments(sources), "",
    ]
    return "\n".join(lines)


def build_nine_supp_table(freeze: dict, report: dict, sources: list[Path]) -> str:
    """Complete supplementary table for Families A and B, descriptive contrasts and new arm scores."""
    nine_numbers(freeze, report)
    seeds = freeze["seeds"]
    arm_tex = {"G9": r"\globnine{}", "G": "$G$", "R": "$R$", "M": "$M$", "D": "$D$",
               "Rcal": r"$R_{\mathrm{cal}}$", "Gcal": r"$G_{\mathrm{cal}}$"}
    dec_tex = {"positive": "Positive", "negative": "Negative", "equivalent": "Equivalent", "unresolved": "Unresolved"}

    def fmt_p(val: float) -> str:
        return f"${val:.5f}$"

    lines = [
        r"\begin{table}[!ht]",
        r"\centering\footnotesize",
        r"\caption{Complete statistics for the nine-site broadcast (\globnine{}) and matched global-calibration "
        r"($R_{\mathrm{cal}}$) follow-up (MNv3-L, \NumEpochs{} epochs, DINOv2-B/14, $\NumSeeds$ paired seeds). "
        r"Panel~A gives the $\NineATests$-test Family~A and $\NineBTests$-test Family~B bootstrap results "
        r"($\Draws$ draws on the exact integer macro-recall grid, root seed $\NineRandom$), within-family BH, BY "
        r"and Holm adjustments, unadjusted paired-$t$ two-sided $p$ values ($\mathrm{df}=4$) and frozen decisions "
        r"($^{\circ}$: BH-supported but not retained under BY; Holm and paired $t$ also drop it). "
        r"Panel~B gives descriptive paired differences outside the two BH families. "
        r"Panel~C gives mean validation and test macro recall (\%) and per-seed test macro recall / selected epoch "
        r"for the $\NineNewRuns$ newly trained runs.}",
        r"\label{tab:nine-supp}",
        r"\setlength{\tabcolsep}{1.2pt}",
        r"\renewcommand{\arraystretch}{1.05}",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}cllrcclrrrrl@{}}",
        r"\toprule",
        r"\multicolumn{12}{@{}l}{\textbf{A. Formal test families (BH within Family~A, 12 tests, and Family~B, 2 tests)}} \\",
        r"Fam. & Dataset & Contrast & Mean & 95\% CI & 90\% CI & \multicolumn{1}{c}{$p$} & BH $q$ & BY & Holm & $t$ $p$ & Decision \\",
        r"\midrule",
    ]
    for fam_key in ("A", "B"):
        if fam_key == "B":
            lines.append(r"\midrule")
        for r in report["families"][fam_key]:
            contrast = f"{arm_tex[r['left']]} $-$ {arm_tex[r['right']]}"
            supported = r["decision"] in ("positive", "negative")
            mark = r"$^{\circ}$" if supported and r["by"] > 0.05 else ""
            lines.append(" & ".join([
                fam_key,
                _DATASET_NAMES[r["dataset"]],
                contrast,
                f"${r['mean_pp']:+.2f}$",
                _fmt_ci(r["ci95_pp"]),
                _fmt_ci(r["ci90_pp"]),
                fmt_p(r["p"]),
                fmt_p(r["q"]),
                fmt_p(r["by"]),
                fmt_p(r["holm"]),
                fmt_p(r["t_p"]),
                dec_tex[r["decision"]] + mark,
            ]) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular*}",
        r"\par\medskip",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrrrrrrr@{}}",
        r"\toprule",
        r"\multicolumn{9}{@{}l}{\textbf{B. Descriptive differences (pp; not tested)}} \\",
        "Dataset & Contrast & Mean & " + " & ".join(map(str, seeds)) + r" & Wins \\",
        r"\midrule",
    ])
    for ds in ("aircraft", "cub"):
        for key in ("Rcal - R", "Rcal - G"):
            left, right = key.split(" - ")
            row = report["datasets"][ds]["descriptive"][key]
            cells = [
                _DATASET_NAMES[ds],
                f"{arm_tex[left]} $-$ {arm_tex[right]}",
                f"${row['mean_pp']:+.2f}$",
                *(f"${v:+.2f}$" for v in row["per_seed_pp"]),
                f"{row['wins']}/{len(seeds)}",
            ]
            lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular*}",
        r"\par\medskip",
        r"\setlength{\tabcolsep}{2pt}",
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}llrrccccc@{}}",
        r"\toprule",
        r"\multicolumn{9}{@{}l}{\textbf{C. Newly trained arms: mean validation and test MR (\%) and per-seed test MR (\%) / selected epoch}} \\",
        "Dataset & Arm & Val MR & Test MR & " + " & ".join(map(str, seeds)) + r" \\",
        r"\midrule",
    ])
    val_by_run = {(r["dataset"], r["arm"], r["seed"]): 100 * r["val_mr"]
                  for r in freeze["runs"] if r["arm"] in ("G9", "Rcal")}
    for ds, arms in (("aircraft", ("G9", "Rcal")), ("cub", ("G9", "Rcal")), ("cars", ("G9",))):
        for arm in arms:
            info = report["datasets"][ds]["absolute_mr_percent"][arm]
            val_mean = mean(val_by_run[ds, arm, s] for s in seeds)
            per_seed_cells = [f"{mr:.2f} / {ep}" for mr, ep in zip(info["per_seed"], info["epochs"], strict=True)]
            lines.append(" & ".join([
                _DATASET_NAMES[ds],
                arm_tex[arm],
                f"{val_mean:.2f}",
                f"{info['mean']:.2f}",
                *per_seed_cells,
            ]) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular*}",
        r"\end{table}",
        _source_comments(sources),
        "",
    ])
    return "\n".join(lines)


# Arm names are typeset only after report keys and contrasts have been validated.
_ARM_MACROS = {
    "RegKL": "reg", "VFixed": "vf", "Donor": "don", "ClassMean": "cmn",
    "ClassMeanPerm": "permarm", "Perm": "permarm",
    "ClassMeanFlat": "flatarm", "Flat": "flatarm",
    "PreciseBN": "precisebn", "Replay": "replayarm", "RegSDD": "regsdd",
    "train-BN": "trainbn", "Train-BN": "trainbn", "eval-BN": "evalbn",
    "Relative-logit replay": "relreplay", "Aligned crop replay": "alignedreplay",
    "Hard replay": "hardreplay", "Soft replay": "softreplay",
    "Native replay": "nativereplay", "Overview replay": "overviewreplay",
    "overview replay": "overviewreplay", "plain replay": "plainreplay",
    "PerView": "perview", "Global KD": "globalkd", "FerKD": "ferkdarm",
}
_ARM_NAME = re.compile(r"\b(?:" + "|".join(map(re.escape, _ARM_MACROS)) + r")\b")


def format_arm_names(tex: str) -> str:
    """Use the same TeX commands for static labels and report-derived arm names."""
    def typeset(line):
        if line.lstrip().startswith("%"):
            return line
        line = re.sub(r"\\text(?:sc|tt)\{([^{}]+)\}",
                      lambda m: m[1] if m[1] in _ARM_MACROS else m[0], line)
        line = line.replace(r"Replay$_{\mathrm{bn}}$", r"\replaybn{}")
        line = line.replace(r"$G_{\mathrm{mod}}$", "$G$")
        return _ARM_NAME.sub(lambda m: "\\" + _ARM_MACROS[m[0]] + "{}", line)

    return "".join(typeset(line) for line in tex.splitlines(keepends=True))


def audit_names(root, *, local=False):
    inputs = root / EVIDENCE_INPUTS
    study = "local_audit" if local else "audit"
    present = (inputs / f"{study}_report.json").exists()
    if present != (inputs / f"{study}_outcomes.json").exists():
        raise ValueError(f"Incomplete {study} return")
    if not present:
        return ()
    if str(inputs.parent) not in sys.path:
        sys.path.insert(0, str(inputs.parent))
    if local:
        from local_audit_tables import NAMES
    else:
        from audit_tables import NAMES
    return NAMES


def generated_names(root):
    return GENERATED_NAMES + audit_names(root) + audit_names(root, local=True)


def build_all(root: Path, stage: Path) -> list[Path]:
    for rel in REQUIRED_INPUTS:
        p = root / rel
        if not p.is_file():
            raise FileNotFoundError(f"missing required first-party input: {p}")

    s1 = read_json(root / STAGE1_REPORT)
    s2 = read_json(root / STAGE2_REPORT)
    bench = read_json(root / BENCHMARK_W5)
    decomp_ca = read_json(root / DECOMP_CUB_AIR)
    decomp_cars = read_json(root / DECOMP_CARS)
    teachers = {
        "dinov2_cub": read_json(root / TEACHER_DINOV2_CUB),
        "dinov2_air": read_json(root / TEACHER_DINOV2_AIR),
        "vit_cub": read_json(root / TEACHER_VIT_CUB),
        "vit_air": read_json(root / TEACHER_VIT_AIR),
    }

    out_dir = stage / TEST_TABLES_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    settings = read_json(root / TRAINING_SETTINGS)
    swint_plan, swint_report = read_json(root / SWINT_PLAN), read_json(root / SWINT_REPORT)
    swint_scores = swint_arm_scores(swint_plan, read_json(root / SWINT_OUTCOMES), swint_report)
    swint_change = swint_calibration_change(read_json(root / SWINT_CHANGE), swint_scores)
    outputs = {
        "tab_training_coefficients.tex": build_training_coefficients(settings),
        "tab_robustness.tex": robustness_table(read_json(root / ROBUSTNESS), s1, s2, read_json(root / PRIOR_REPORT)),
        "tab_timings.tex": timing_table(read_json(root / TIMING), bench),
        "paper_numbers.tex": paper_numbers(s1, s2, read_json(root / PRIOR_CONFIG), read_json(root / PRIOR_FREEZE), read_json(root / PRIOR_REPORT),
                                           read_json(root / CARS_SENSITIVITY), read_json(root / PRIOR_CARS_SENSITIVITY), decomp_ca,
                                           {d: read_json(root / f) for d, f in SWAP_CONFIGS.items()},
                                           teachers["dinov2_cub"], teachers["dinov2_air"],
                                           read_json(root / FULL_FRAME_FREEZE), read_json(root / FULL_FRAME_REPORT),
                                           settings),
        "tab_teacher_summary.tex": build_teacher_summary_table(
            teachers, decomp_cars,
            [TEACHER_DINOV2_CUB, TEACHER_DINOV2_AIR, TEACHER_VIT_CUB, TEACHER_VIT_AIR, DECOMP_CARS],
        ),
        "tab_bn_dynamics.tex": build_bn_dynamics_table(s1, s2, [STAGE1_REPORT, STAGE2_REPORT]),
        "tab_mechanism_main.tex": build_mechanism_main_table(
            s1, s2, swint_report, [STAGE1_REPORT, STAGE2_REPORT, SWINT_REPORT]),
        "tab_target_scores.tex": build_target_scores_table(
            s1, s2, decomp_ca, decomp_cars, [STAGE1_REPORT, STAGE2_REPORT, DECOMP_CUB_AIR, DECOMP_CARS],
        ),
        "tab_target_decomp.tex": build_target_decomp_table(decomp_ca, decomp_cars, [DECOMP_CUB_AIR, DECOMP_CARS]),
        "tab_boundary_efficiency.tex": build_boundary_efficiency_table(s1, bench, [STAGE1_REPORT, BENCHMARK_W5]),
        "tab_supp_contrasts.tex": build_supp_contrasts_table(
            s1, s2, [STAGE1_REPORT, STAGE2_REPORT, EFFB0_DEV_CONTRASTS, CARS_VAL_SUMMARY],
            eff_dev=read_json(root / EFFB0_DEV_CONTRASTS), cars_val=read_json(root / CARS_VAL_SUMMARY),
            holm_lost=stage1_holm_lost(s1, read_json(root / STAGE1_MULTIPLICITY)),
        ),
    }
    outputs["tab_arm_means.tex"] = build_arm_means_table(
        s1, s2, decomp_ca, decomp_cars, swint_scores,
        [STAGE1_REPORT, STAGE2_REPORT, DECOMP_CUB_AIR, DECOMP_CARS, SWINT_PLAN, SWINT_OUTCOMES])
    outputs["tab_swint_class_mean.tex"] = build_swint_class_mean_table(
        swint_report, swint_change, [SWINT_REPORT, SWINT_CHANGE])
    outputs["tab_swint_class_mean_seeds.tex"] = build_swint_class_mean_seeds_table(
        swint_plan, swint_scores, [SWINT_PLAN, SWINT_OUTCOMES])
    cars_plan, cars_report = read_json(root / CARSCAL_PLAN), read_json(root / CARSCAL_REPORT)
    cars_rows, cars_scores = cars_calibrated(cars_plan, read_json(root / CARSCAL_OUTCOMES), cars_report,
                                             decomp_cars["cars"]["coef_a"])
    outputs["tab_cars_calibrated.tex"] = build_cars_calibrated_table(cars_plan, cars_report, [CARSCAL_REPORT])
    outputs["tab_cars_calibrated_seeds.tex"] = build_cars_calibrated_seeds_table(
        cars_plan, cars_scores, [CARSCAL_PLAN, CARSCAL_OUTCOMES])
    outputs["tab_gcal.tex"], outputs["tab_gcal_seeds.tex"] = build_gcal_tables(
        s1, s2, read_json(root / GCAL_FREEZE), read_json(root / GCAL_REPORT),
        read_json(root / NINE_FREEZE), read_json(root / NINE_REPORT),
        [STAGE1_REPORT, STAGE2_REPORT, GCAL_FREEZE, GCAL_REPORT, NINE_FREEZE, NINE_REPORT],
    )
    outputs["tab_family_roadmap.tex"] = build_family_roadmap_table(
        read_json(root / COMPARISONS), *(read_json(root / p) for p in AUDIT_PLANS), swint_plan, cars_plan,
        [COMPARISONS, *AUDIT_PLANS, SWINT_PLAN, CARSCAL_PLAN])
    outputs["tab_regional_loss.tex"] = build_regional_loss_table(read_json(root / REGIONAL_LOSS), [REGIONAL_LOSS])
    outputs["tab_prior.tex"] = build_prior_table(s2, read_json(root / PRIOR_REPORT), [STAGE2_REPORT, PRIOR_REPORT])
    nine_f, nine_r = read_json(root / NINE_FREEZE), read_json(root / NINE_REPORT)
    outputs["tab_nine_supp.tex"] = build_nine_supp_table(nine_f, nine_r, [NINE_FREEZE, NINE_REPORT])
    outputs["paper_numbers.tex"] += review_numbers_extra(s1, s2, read_json(root / EQUIVALENCE))
    outputs["paper_numbers.tex"] += review_numbers(s1, s2)
    outputs["paper_numbers.tex"] += gcal_numbers(read_json(root / GCAL_FREEZE), read_json(root / GCAL_REPORT))
    outputs["paper_numbers.tex"] += nine_numbers(nine_f, nine_r)
    outputs["paper_numbers.tex"] += full_frame_cub_numbers(read_json(root / FULL_FRAME_CUB_FREEZE),
                                                            read_json(root / FULL_FRAME_CUB_REPORT), teachers["dinov2_cub"])
    outputs["paper_numbers.tex"] += stage1_multiplicity_numbers(s1, read_json(root / STAGE1_MULTIPLICITY))
    outputs["paper_numbers.tex"] += sensitivity_numbers(s1, s2, read_json(root / PRIOR_REPORT),
                                                        read_json(root / SEED_T), read_json(root / STAGE1_ALL))
    outputs["paper_numbers.tex"] += swint_class_mean_numbers(swint_plan, swint_report)
    outputs["paper_numbers.tex"] += swint_calibration_change_numbers(swint_change)
    outputs["paper_numbers.tex"] += cars_calibrated_numbers(cars_plan, cars_rows, cars_scores)
    if audit_names(root):
        require_class_mean_wins(read_json(root / EVIDENCE_INPUTS / "audit_report.json"), swint_report, cars_report)
        import audit_tables
        audit_outputs, audit_numbers = audit_tables.build(root / EVIDENCE_INPUTS)
        outputs.update(audit_outputs)
        outputs["paper_numbers.tex"] += audit_numbers
        outputs["paper_numbers.tex"] += "\\newcommand{\\AuditAvailable}{}\n"
    if audit_names(root, local=True):
        import local_audit_tables
        local_outputs, local_numbers = local_audit_tables.build(root / EVIDENCE_INPUTS, _fmt_ci, _fmt_q)
        outputs.update(local_outputs)
        outputs["paper_numbers.tex"] += local_numbers
    written = []
    for name in generated_names(root):
        target = out_dir / name
        target.write_text(format_arm_names(outputs[name]), encoding="utf-8")
        written.append(TEST_TABLES_DIR / name)
    return written


def publish(root: Path, stage: Path, *, check: bool) -> list[str]:
    changes = []
    dest = root / TEST_TABLES_DIR
    names = generated_names(root)
    if dest.is_dir():
        for p in sorted(dest.iterdir()):
            # tab_test_* inputs elsewhere in the paper share the output directory.
            if check and p.name not in names and not p.name.startswith(".") and not p.match("tab_test_*.tex"):
                changes.append(f"unexpected {p.relative_to(root)}")
    for name in names:
        rel = TEST_TABLES_DIR / name
        src, dst = stage / rel, root / rel
        if src.is_file() and dst.is_file() and src.read_bytes() == dst.read_bytes():
            continue
        if check:
            kind = "missing" if not dst.exists() else "changed"
            changes.append(f"{kind} {rel}")
        else:
            dest.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=dest, delete=False) as stream:
                temp = Path(stream.name)
            try:
                shutil.copyfile(src, temp)
                os.replace(temp, dst)
            finally:
                temp.unlink(missing_ok=True)
    return changes


def main(argv=None, *, root: Path = REPO) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="regenerate privately and compare all table bytes")
    args = cli.parse_args(argv)
    with TemporaryDirectory(prefix="paper-test-tables-") as scratch:
        stage = Path(scratch)
        try:
            build_all(root, stage)
            changes = publish(root, stage, check=args.check)
        except (OSError, KeyError, ValueError, TypeError) as exc:
            print(f"paper_analysis_tables: {exc}", file=sys.stderr)
            return 1
    if args.check:
        print("\n".join(changes) if changes else "All generated official test-set tables match byte for byte.")
        return int(bool(changes))
    print(f"Published {len(generated_names(root)) - 1} official test-set tables in {TEST_TABLES_DIR}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
