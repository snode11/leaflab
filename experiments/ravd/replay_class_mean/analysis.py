"""Offline paired bootstrap analysis for CUB crop-replay class-mean controls."""
from __future__ import annotations

from fractions import Fraction
import math

import numpy as np
from scipy.stats import false_discovery_control

from .. import single_stats, train
from ..gcal_plan import check, read
from ..swint_class_mean.evaluation import macro
from ..swint_class_mean.plan import csv_rows
from ..target_audit.references import EVIDENCE
from .plan import ARMS, DATASET, FAMILIES, NEW_ARMS, PLAN, REF_ARMS, SEEDS, STUDENTS, load


def reference_outcomes(refs: dict) -> dict:
    """Load and verify the 30 CUB reference bitstrings from paper/ijcai2027/evidence."""
    spec = refs["official"][DATASET]
    photos = [r for r in csv_rows("images.csv") if r["dataset"] == DATASET]
    check([int(r["image_id"]) for r in photos] == list(range(len(photos))), "evidence CUB image order")
    labels = [int(r["class_index"]) for r in photos]
    check(len(labels) == spec["n_images"] and train._json_sha256(labels) == spec["labels_sha256"]
          and set(labels) == set(range(spec["classes"])), "evidence CUB labels")

    models = [r for r in csv_rows("models.csv") if r["selected_view"] == "1"]
    corr = {r["model_id"]: r["correct_bits"] for r in csv_rows("correctness.csv")}
    gcal_rep = read(EVIDENCE / "inputs/gcal_report.json")["datasets"]["cub"]["absolute_mr_percent"]["Gc"]["per_seed"]
    nine_rep = read(EVIDENCE / "inputs/nine_report.json")["datasets"]["cub"]["absolute_mr_percent"]
    audit_rep = read(EVIDENCE / "inputs/audit_report.json")["datasets"]["cub"]["absolute_mr_percent"]["Mc"]
    sw_rep = [r for r in read(EVIDENCE / "inputs/swint_class_mean_report.json")["families"]["calibrated"]
              if r["dataset"] == "cub"]
    audit_cub = read(EVIDENCE / "inputs/audit_outcomes.json")["datasets"]["cub"]
    sw_cub = read(EVIDENCE / "inputs/swint_class_mean_outcomes.json")["datasets"]["cub"]
    check(audit_cub["labels"] == labels and sw_cub["labels"] == labels,
          "reference outcome label order mismatch")

    selections = []
    sw_scores = {a: [] for a in REF_ARMS}
    for arm in REF_ARMS:
        for seed in SEEDS:
            row, = [r for r in sw_cub["selections"] if r["arm"] == arm and r["seed"] == seed]
            mr = macro(labels, row["bits"])
            check(float(mr) == row["mr"], f"swint {arm} s{seed} MR")
            sw_scores[arm].append(float(mr * 100))
            selections.append(dict(student="swint", arm=arm, seed=seed,
                                   epoch=row["epoch"], mr=float(mr), bits=row["bits"]))
    for row in sw_rep:
        diffs = [a - b for a, b in zip(sw_scores[row["left"]], sw_scores[row["right"]], strict=True)]
        check(all(abs(x - y) < 1e-10 for x, y in zip(diffs, row["per_seed_pp"], strict=True)),
              f"swint calibrated report {row['left']}-{row['right']}")

    for i, seed in enumerate(SEEDS):
        for arm, prefix, rep_vals in (
            ("Gc", "gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s", gcal_rep),
            ("Rc", "nine_cub_Rcal_s", nine_rep["Rcal"]["per_seed"]),
        ):
            name = f"{prefix}{seed}"
            m, = [r for r in models if r["run_name"] == name]
            bits = corr[m["model_id"]]
            mr = macro(labels, bits)
            mr_pct = float(mr * 100)
            check(m["dataset"] == DATASET and m["view"] == "recal" and int(m["seed"]) == seed
                  and abs(mr_pct - float(m["mr_pct"])) < 1e-10 and abs(mr_pct - rep_vals[i]) < 1e-10,
                  name + " report MR")
            if arm == "Gc":
                check(abs(mr_pct - nine_rep["Gcal"]["per_seed"][i]) < 1e-10, name + " nine Gcal MR")
            epoch = refs["reference_arms"]["mnv3l"][arm][str(seed)]["epoch"]
            selections.append(dict(student="mnv3l", arm=arm, seed=seed,
                                   epoch=epoch, mr=float(mr), bits=bits))
        mc_row, = [r for r in audit_cub["selections"] if r["arm"] == "Mc" and r["seed"] == seed]
        mr = macro(labels, mc_row["bits"])
        check(float(mr) == mc_row["mr"] and abs(float(mr * 100) - audit_rep[i]) < 1e-10,
              f"mnv3l Mc s{seed} report MR")
        selections.append(dict(student="mnv3l", arm="Mc", seed=seed,
                               epoch=mc_row["epoch"], mr=float(mr), bits=mc_row["bits"]))
    check(len(selections) == 30, "expected 30 reference outcomes")
    return dict(labels=labels, selections=selections)


def _decode_rows(rows: list[dict], labels: list[int], arms: list[str]) -> tuple[dict, dict]:
    expected = {(s, a, k) for s in STUDENTS for a in arms for k in SEEDS}
    check(len(rows) == len(expected) and {(r["student"], r["arm"], r["seed"]) for r in rows} == expected,
          "incomplete or duplicate student/arm/seed rows")
    hits, scores = {}, {}
    for r in rows:
        check(set(r) == {"student", "arm", "seed", "epoch", "mr", "bits"}
              and type(r["epoch"]) is int and 1 <= r["epoch"] <= 60 and type(r["seed"]) is int,
              "invalid selection entry")
        mr = macro(labels, r["bits"])
        check(float(mr) == r["mr"], f"{r['student']} {r['arm']} s{r['seed']} outcome MR mismatch")
        key = r["student"], r["arm"], r["seed"]
        hits[key] = (np.frombuffer(r["bits"].encode("ascii"), dtype=np.uint8) == ord("1")).astype(np.int64)
        scores[key] = mr * 100
    return hits, scores


def _adjust(rows: list[dict], alpha: float) -> None:
    p = np.asarray([r["p"] for r in rows], dtype=np.float64)
    order = np.argsort(p)
    holm = np.empty_like(p)
    holm[order] = np.minimum(1.0, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    for row, bh, by, h in zip(rows, false_discovery_control(p),
                              false_discovery_control(p, method="by"), holm, strict=True):
        mean = row["mean_pp"]
        decision = "unresolved" if bh > alpha or mean == 0 else "positive" if mean > 0 else "negative"
        row.update(q=float(bh), by=float(by), holm=float(h), decision=decision)


def _student_verdict(decisions: dict[str, str]) -> dict:
    rg = decisions["RepR-Gc"]
    rm = decisions["RepR-RepM"]
    mg = decisions["RepM-Gc"]
    rr = decisions["RepR-Rc"]
    inter = decisions["(RepR-RepM)-(Rc-Mc)"]

    passes_both = rg == "positive" and rm == "positive"
    interaction_positive = inter == "positive"
    amplifies = passes_both and interaction_positive
    class_mean_gain = mg == "positive" and rm != "positive"

    if passes_both and interaction_positive:
        verdict = "both_passed_and_amplified"
        summary = ("裁切塊輸入下同時通過兩個檢驗，現有主張須限於單次整圖輸入；"
                   "且交互項為正，裁切塊輸入放大了對齊目標相對類別平均的優勢。")
    elif passes_both:
        verdict = "both_passed_not_amplified"
        summary = ("裁切塊輸入下同時通過兩個檢驗，現有主張須限於單次整圖輸入；"
                   "但交互項未達正向門檻，不能宣稱裁切塊輸入放大了對齊目標相對類別平均的優勢。")
    elif class_mean_gain and rm == "unresolved":
        verdict = "class_mean_gain_aligned_unresolved"
        summary = ("類別平均在裁切塊輸入下也能帶來增益；"
                   "RepR−RepM 未分出差異，不能說等價。")
    elif class_mean_gain:
        verdict = "class_mean_gain_over_aligned"
        summary = "類別平均在裁切塊輸入下也能帶來增益，且 RepR−RepM 為負。"
    else:
        verdict = "other_observed"
        summary = "未同時通過兩個檢驗，亦不屬於類別平均單獨增益情形，按實測方向報告。"

    return dict(
        verdict=verdict,
        passes_both_tests=passes_both,
        restrict_claim_to_single_pass=passes_both,
        interaction_positive=interaction_positive,
        amplifies_aligned_over_class_mean=amplifies,
        class_mean_gain_without_aligned_advantage=class_mean_gain,
        aligned_vs_class_mean_note="unresolved_not_equivalent" if rm == "unresolved" else rm,
        decisions=dict(decisions, **{"RepR-Rc": rr}),
        summary=summary,
    )


def analyze(outcomes: dict, *, references: dict | None = None) -> dict:
    refs = load()
    check(set(outcomes) == {"labels", "selections"}, "unexpected outcome fields")
    labels = outcomes["labels"]
    spec_official = refs["official"][DATASET]
    check(len(labels) == spec_official["n_images"]
          and train._json_sha256(labels) == spec_official["labels_sha256"]
          and set(labels) == set(range(spec_official["classes"])), "official label order")

    if references is None:
        references = reference_outcomes(refs)
    else:
        check(set(references) == {"labels", "selections"} and references["labels"] == labels,
              "reference outcomes label mismatch")

    new_hits, new_scores = _decode_rows(outcomes["selections"], labels, NEW_ARMS)
    ref_hits, ref_scores = _decode_rows(references["selections"], labels, REF_ARMS)
    hits = {**ref_hits, **new_hits}
    scores = {**ref_scores, **new_scores}

    y = np.asarray(labels, dtype=np.int64)
    sizes = np.bincount(y)
    base = math.lcm(*map(int, sizes))
    n_seeds = len(SEEDS)
    denom = base * len(sizes) * n_seeds
    groups = [(np.flatnonzero(sizes[y] == size), base // int(size)) for size in np.unique(sizes)]

    spec = PLAN["statistics"]
    tests = [
        (family_name, student, contrast_name, coeff)
        for family_name, defs in FAMILIES.items()
        for student in STUDENTS
        for contrast_name, coeff in defs.items()
    ]
    check(len(tests) == 10, "expected 6 primary + 4 secondary contrasts")

    effects = np.stack([
        np.stack([
            sum(weight * hits[student, arm, seed] for arm, weight in coeff.items())
            for seed in SEEDS
        ])
        for _, student, _, coeff in tests
    ])
    max_abs = int(np.abs(effects).max()) * denom
    large = max_abs >= 2**62
    blocks = []
    for sc, pc in single_stats.resample_counts(y, n_seeds, spec["draws"], spec["root"]):
        block = np.zeros((len(tests), len(sc)), dtype=object if large else np.int64)
        for idx, weight in groups:
            totals = ((pc[:, idx] @ effects[:, :, idx].transpose(0, 2, 1)) * sc).sum(2)
            block += (totals.astype(object) if large else totals) * weight
        blocks.append(block)

    families = {"primary": [], "secondary": []}
    for (family_name, student, contrast_name, coeff), draws in zip(
        tests, np.concatenate(blocks, axis=1), strict=True
    ):
        exact_diffs = [
            sum(Fraction(weight) * scores[student, arm, seed] for arm, weight in coeff.items())
            for seed in SEEDS
        ]
        point_frac = sum(exact_diffs) * Fraction(denom, 100 * n_seeds)
        check(point_frac.denominator == 1, f"off-grid point for {student} {contrast_name}")
        point = int(point_frac)
        delta = np.abs(draws - point)
        edge = abs(point)
        lo, l90, u90, hi = np.quantile(draws, [0.025, 0.05, 0.95, 0.975], method="linear") * (100 / denom)
        per_seed_pp = [float(d) for d in exact_diffs]
        families[family_name].append(dict(
            student=student,
            name=contrast_name,
            coefficients=coeff,
            seeds=list(SEEDS),
            mean_pp=float(sum(exact_diffs) / n_seeds),
            per_seed_pp=per_seed_pp,
            wins=sum(d > 0 for d in exact_diffs),
            losses=sum(d < 0 for d in exact_diffs),
            tied_seeds=sum(d == 0 for d in exact_diffs),
            ci95_pp=[float(lo), float(hi)],
            ci90_pp=[float(l90), float(u90)],
            zero_draws=int(np.count_nonzero(draws == 0)),
            p_boundary_ties=int(np.count_nonzero(delta == edge)),
            p=(1 + int(np.count_nonzero(delta >= edge))) / (spec["draws"] + 1),
        ))

    check(len(families["primary"]) == 6 and len(families["secondary"]) == 4, "family sizes")
    for rows in families.values():
        _adjust(rows, spec["alpha"])

    mean_mr_pct = {
        student: {
            arm: float(sum(scores[student, arm, seed] for seed in SEEDS) / n_seeds)
            for arm in ARMS
        }
        for student in STUDENTS
    }
    per_seed_mr_pct = {
        student: {
            arm: {str(seed): float(scores[student, arm, seed]) for seed in SEEDS}
            for arm in ARMS
        }
        for student in STUDENTS
    }
    verdicts = {}
    for student in STUDENTS:
        student_decisions = {
            r["name"]: r["decision"]
            for rows in families.values()
            for r in rows
            if r["student"] == student
        }
        verdicts[student] = _student_verdict(student_decisions)

    return dict(
        dataset=DATASET,
        statistics=spec,
        mean_mr_pct=mean_mr_pct,
        per_seed_mr_pct=per_seed_mr_pct,
        families=families,
        verdicts=verdicts,
        limitations=PLAN["limitations"],
        disclosure=PLAN["disclosure"],
        interpretation=PLAN["interpretation"],
    )
