"""Generate IJCAI-27 official test-set LaTeX tables from the frozen analysis_v1 report.

Pure standard-library Python (no numpy/torch/matplotlib dependency) so it runs identically on
development laptops and GPU servers. Use ``--check`` to verify byte-for-byte reproducibility
without writing files.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

REPO = Path(__file__).resolve().parents[1]
RETURNS = Path("outputs/ravd/returns")
ANALYSIS_REPORT = RETURNS / "20261209_analysis_v1_测试集正式结果/report/analysis_test_report.json"
BENCHMARK = RETURNS / "20261204_效率与部位/benchmark/benchmark.json"
DECOMPOSITION = RETURNS / "20261209_E4区域目标表/decomposition.json"
TEST_TABLES_DIR = Path("paper/ijcai2027/tables/generated_test")

TABLE_NAMES = (
    "tab_test_p1_efficiency.tex",
    "tab_test_p2_bn.tex",
    "tab_test_p3_mechanism.tex",
    "tab_test_p3_decomp.tex",
    "tab_test_p4_teacher.tex",
    "tab_test_v4.tex",
)


def read_json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _fmt_num(value: float, fmt: str = ".2f") -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"invalid numeric value: {value!r}")
    if abs(value) < 1e-12:
        value = 0.0
    return f"${value:{fmt}}$"


def _fmt_int(value: int) -> str:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"invalid integer value: {value!r}")
    return "$" + f"{value:,}".replace(",", "{,}") + "$"


def _fmt_ci(bounds: list[float], *, signed: bool = True) -> str:
    lo, hi = bounds
    if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
        raise ValueError(f"invalid interval bounds: {bounds!r}")
    lo = 0.0 if abs(lo) < 1e-12 else lo
    hi = 0.0 if abs(hi) < 1e-12 else hi
    spec = "+.2f" if signed else ".2f"
    return f"$[{lo:{spec}}, {hi:{spec}}]$"


def _fmt_verdict(verdict: str) -> str:
    mapping = {"confirmed": "Conf.", "opposite": "Opp.", "inconclusive": "Inc."}
    if verdict not in mapping:
        raise ValueError(f"unknown verdict: {verdict!r}")
    return mapping[verdict]


def _fmt_contrast_compact(c: dict) -> str:
    val = c["mean_pp"]
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
        raise ValueError(f"invalid numeric value: {val!r}")
    val = 0.0 if abs(val) < 1e-12 else val
    mark = r"^{\dagger}" if c["verdict"] == "confirmed" else ""
    return f"${val:+.2f}{mark}$ {_fmt_ci(c['interval_pp'])}"


def _row(cells: list[str]) -> str:
    return " & ".join(cells) + r" \\"


def _source_comments(sources: list[Path]) -> str:
    return "".join(f"% Source: {p.as_posix()}\n" for p in sources)


def _wrap_table(
    label: str,
    caption: str,
    body: list[str],
    sources: list[Path],
    *,
    wide: bool = True,
    tabcolsep: str = "4pt",
) -> str:
    env = "table*" if wide else "table"
    lines = [
        rf"\begin{{{env}}}[t]",
        r"\centering\small",
        rf"\setlength{{\tabcolsep}}{{{tabcolsep}}}",
        rf"\caption{{{caption}}}",
        rf"\label{{tab:{label}}}",
        *body,
        rf"\end{{{env}}}",
        "",
    ]
    return "\n".join(lines) + _source_comments(sources)


def _index_report(report: dict) -> tuple[dict[str, dict], dict[tuple[str, str, str, str], dict]]:
    if report.get("schema") != "ravd_analysis_test_report_v1" or report.get("split") != "test":
        raise ValueError("expected an official ravd_analysis_test_report_v1 test report")
    contrasts = {c["name"]: c for c in report["contrasts"]}
    arms = {(a["group"], a["dataset"], a["arm"], a["selection_source"]): a for a in report["arm_summary"]}
    return contrasts, arms


def _index_benchmark(benchmark: dict) -> dict[tuple[str, int, int], dict]:
    if benchmark.get("schema") != "ravd_benchmark_v1":
        raise ValueError("expected a ravd_benchmark_v1 benchmark file")
    out = {}
    for m in benchmark["models"]:
        key = (m["backbone"], m["num_views"], m["input_resolution"])
        out[key] = m
    return out


def build_p1_efficiency_table(report: dict, benchmark: dict, sources: list[Path]) -> str:
    contrasts, arms = _index_report(report)
    models = _index_benchmark(benchmark)

    specs = [
        (
            "MobileNetV3-Small ($B$, 10-view)",
            ("mobilenet_v3_small", 10, 224),
            ("tenview_dinov2_mnv3s", "cub", "B_a1", "raw"),
            None,
        ),
        (
            "ResNet-18 ($B$, 10-view)",
            ("resnet18", 10, 224),
            ("tenview_dinov2_rn18", "cub", "B_a1", "raw"),
            None,
        ),
        (
            "MobileNetV3-Large (1-view)",
            ("mobilenet_v3_large", 1, 352),
            ("p1_equal_macs_sv", "cub", "sv_mnv3l", "raw"),
            "p1_cub_sv_mnv3l_vs_tenview_mnv3s_B",
        ),
        (
            "EfficientNet-B0 (1-view)",
            ("efficientnet_b0", 1, 256),
            ("p1_equal_macs_sv", "cub", "sv_effb0", "raw"),
            "p1_cub_sv_effb0_vs_tenview_mnv3s_B",
        ),
    ]

    lines = [
        r"\begin{tabular}{llrrrrrrrl}",
        r"\toprule",
        _row([
            "", "", "", "",
            r"\multicolumn{2}{c}{GPU med.\ (ms)}",
            r"\multicolumn{2}{c}{CPU med.\ (ms)}",
            r"\multicolumn{2}{c}{CUB test MR (\%)}",
        ]),
        r"\cmidrule(lr){5-6}\cmidrule(lr){7-8}\cmidrule(lr){9-10}",
        _row([
            "Student", r"Views$\times$side", "Params", "MACs/img",
            "Fwd", "E2E", "Fwd", "E2E", "Mean", r"$\Delta$ vs.\ 10-view $B$ (pp)",
        ]),
        r"\midrule",
    ]
    for idx, (label, mkey, akey, cname) in enumerate(specs):
        if idx == 2:
            lines.append(r"\addlinespace[3pt]")
        m = models[mkey]
        arm = arms[akey]
        gpu_t = m["gpu"]["timings_ms"]
        cpu_t = m["cpu"]["timings_ms"]
        diff_cell = "---" if cname is None else _fmt_contrast_compact(contrasts[cname])
        lines.append(_row([
            label,
            rf"${mkey[1]}\times {mkey[2]}$",
            f"${m['params']['total'] / 1e6:.2f}$M",
            f"${m['macs_per_image']['total'] / 1e6:,.1f}$M".replace(",", "{,}"),
            _fmt_num(gpu_t["forward"]["median"], ".2f"),
            _fmt_num(gpu_t["end_to_end"]["median"], ".2f"),
            _fmt_num(cpu_t["forward"]["median"], ".2f"),
            _fmt_num(cpu_t["end_to_end"]["median"], ".2f"),
            _fmt_num(arm["macro_recall_pct"], ".2f"),
            diff_cell,
        ]))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    caption = (
        r"Deployment cost (batch~1, FP32, single-thread CPU; NVIDIA~L40) and official CUB-200-2011 "
        r"test macro-averaged recall (five paired seeds, $5{,}794$ test images). "
        r"End-to-end (E2E) latency spans file-byte read to host class prediction; "
        r"$\dagger$ marks preregistered $95\%$ stratified bootstrap confirmation."
    )
    return _wrap_table("test-p1-efficiency", caption, lines, sources, wide=True, tabcolsep="3.5pt")


def build_p2_bn_table(report: dict, sources: list[Path]) -> str:
    contrasts, arms = _index_report(report)

    arm_rows = [
        ("MNv3-L", r"$G_{\mathrm{modern}}$ (raw)", ("modern_ft_mnv3l_e4_raw", "cub", "G_modern", "raw"), ("modern_ft_mnv3l_e4_raw", "aircraft", "G_modern", "raw")),
        ("MNv3-L", r"$G_{\mathrm{modern}}$ + RRC (raw)", ("modern_ft_mnv3l_e4_raw", "cub", "G_modern_rrc", "raw"), ("modern_ft_mnv3l_e4_raw", "aircraft", "G_modern_rrc", "raw")),
        ("MNv3-L", r"\texttt{crop\_replay} (raw BN)", ("modern_ft_mnv3l_e4_raw", "cub", "crop_replay", "raw"), ("modern_ft_mnv3l_e4_raw", "aircraft", "crop_replay", "raw")),
        ("MNv3-L", r"\texttt{crop\_replay} (\texttt{val\_recal})", ("modern_ft_mnv3l_bnfix", "cub", "crop_replay_val_recal", "recal"), ("modern_ft_mnv3l_bnfix", "aircraft", "crop_replay_val_recal", "recal")),
        ("MNv3-L", r"\texttt{crop\_replay} (\texttt{crop\_bn\_batch})", ("modern_ft_mnv3l_bnfix", "cub", "crop_replay_crop_bn_batch", "raw"), ("modern_ft_mnv3l_bnfix", "aircraft", "crop_replay_crop_bn_batch", "raw")),
        ("MNv3-L", r"\texttt{region\_uniform} (raw)", ("modern_ft_mnv3l_e4_raw", "cub", "region_uniform", "raw"), ("modern_ft_mnv3l_e4_raw", "aircraft", "region_uniform", "raw")),
        ("MNv3-L", r"\texttt{region\_uniform} (\texttt{val\_recal})", ("modern_ft_mnv3l_bnfix", "cub", "region_uniform_val_recal", "recal"), ("modern_ft_mnv3l_bnfix", "aircraft", "region_uniform_val_recal", "recal")),
        ("EffB0", r"$G_{\mathrm{modern}}$ (\texttt{val\_recal})", ("modern_ft_effb0_gmodern_recal", "cub", "G_modern_val_recal", "recal"), ("modern_ft_effb0_gmodern_recal", "aircraft", "G_modern_val_recal", "recal")),
        ("EffB0", r"\texttt{crop\_replay} (\texttt{val\_recal})", ("modern_ft_effb0_e4", "cub", "crop_replay_val_recal", "recal"), ("modern_ft_effb0_e4", "aircraft", "crop_replay_val_recal", "recal")),
        ("EffB0", r"\texttt{crop\_replay} (\texttt{crop\_bn\_batch})", ("modern_ft_effb0_e4", "cub", "crop_replay_crop_bn_batch", "raw"), ("modern_ft_effb0_e4", "aircraft", "crop_replay_crop_bn_batch", "raw")),
        ("EffB0", r"\texttt{region\_uniform} (\texttt{val\_recal})", ("modern_ft_effb0_e4", "cub", "region_uniform_val_recal", "recal"), ("modern_ft_effb0_e4", "aircraft", "region_uniform_val_recal", "recal")),
    ]

    lines = [
        r"\begin{tabular}{llrrrr}",
        r"\toprule",
        _row(["", "", r"\multicolumn{2}{c}{CUB test ($5{,}794$)}", r"\multicolumn{2}{c}{Aircraft test ($3{,}333$)}"]),
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
        _row(["Backbone", "Method / BN mode", r"MR (\%)", "NLL", r"MR (\%)", "NLL"]),
        r"\midrule",
    ]
    for idx, (bb, label, ck, ak) in enumerate(arm_rows):
        if idx == 7:
            lines.append(r"\addlinespace[3pt]")
        ca, aa = arms[ck], arms[ak]
        lines.append(_row([
            bb, label,
            _fmt_num(ca["macro_recall_pct"], ".2f"), _fmt_num(ca["nll"], ".3f"),
            _fmt_num(aa["macro_recall_pct"], ".2f"), _fmt_num(aa["nll"], ".3f"),
        ]))
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\medskip",
        r"\begin{tabular}{lllrcl}",
        r"\toprule",
        _row(["Backbone", "Preregistered paired contrast", "Dataset", "Mean (pp)", "95\\% CI (pp)", "Verdict"]),
        r"\midrule",
    ])
    contrast_rows = [
        ("MNv3-L", r"raw \texttt{crop\_replay} $-$ \texttt{region\_uniform}", "Aircraft", "p2_mnv3l_aircraft_raw_crop_replay_vs_region_uniform"),
        ("MNv3-L", r"raw \texttt{crop\_replay} $-$ \texttt{region\_uniform}", "CUB", "p2_mnv3l_cub_raw_crop_replay_vs_region_uniform"),
        ("MNv3-L", r"Interaction (Aircraft $-$ CUB)", r"Ac$-$CUB", "p2_mnv3l_interaction_raw_crop_replay_vs_region_uniform"),
        ("MNv3-L", r"\texttt{crop\_bn\_batch} $-$ raw \texttt{crop\_replay}", "Aircraft", "p2_mnv3l_aircraft_crop_bn_batch_vs_raw_crop_replay"),
        ("MNv3-L", r"\texttt{val\_recal} $-$ raw \texttt{crop\_replay}", "Aircraft", "p2_mnv3l_aircraft_val_recal_vs_raw_crop_replay"),
        ("MNv3-L", r"\texttt{crop\_bn\_batch} $-$ \texttt{region\_uniform} (raw)", "Aircraft", "p2_mnv3l_aircraft_crop_bn_batch_vs_region_uniform_e4"),
        ("MNv3-L", r"\texttt{crop\_bn\_batch} $-$ \texttt{region\_uniform} (raw)", "CUB", "p2_mnv3l_cub_crop_bn_batch_vs_region_uniform_e4"),
        ("MNv3-L", r"\texttt{crop\_bn\_batch} $-$ \texttt{val\_recal}", "Aircraft", "p2_mnv3l_aircraft_crop_bn_batch_vs_val_recal"),
        ("EffB0", r"\texttt{crop\_bn\_batch} $-$ \texttt{val\_recal}", "Aircraft", "p2_effb0_aircraft_crop_bn_batch_vs_val_recal"),
        ("EffB0", r"\texttt{crop\_bn\_batch} $-$ \texttt{val\_recal}", "CUB", "p2_effb0_cub_crop_bn_batch_vs_val_recal"),
        ("EffB0", r"\texttt{crop\_bn\_batch} $-$ \texttt{region\_uniform}", "Aircraft", "p2_effb0_aircraft_crop_bn_batch_vs_region_uniform"),
        ("EffB0", r"\texttt{crop\_bn\_batch} $-$ \texttt{region\_uniform}", "CUB", "p2_effb0_cub_crop_bn_batch_vs_region_uniform"),
        ("EffB0", r"\texttt{region\_uniform} $-$ $G_{\mathrm{modern}}$ (\texttt{val\_recal})", "Aircraft", "p2_effb0_aircraft_region_uniform_vs_G_modern_recal"),
        ("EffB0", r"\texttt{region\_uniform} $-$ $G_{\mathrm{modern}}$ (\texttt{val\_recal})", "CUB", "p2_effb0_cub_region_uniform_vs_G_modern_recal"),
    ]
    for idx, (bb, label, ds, cname) in enumerate(contrast_rows):
        if idx == 8:
            lines.append(r"\addlinespace[3pt]")
        c = contrasts[cname]
        lines.append(_row([
            bb, label, ds,
            _fmt_num(c["mean_pp"], "+.2f"),
            _fmt_ci(c["interval_pp"]),
            f"{_fmt_verdict(c['verdict'])} ({c['positive_seeds']}/{c['n_seeds']})",
        ]))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    caption = (
        r"Crop-replay BN mismatch and repair under \texttt{modern\_ft} (DINOv2-B/14 teacher, five paired seeds) "
        r"on the official CUB and Aircraft test sets. Top: five-seed mean test macro recall (MR) and NLL. "
        r"Bottom: preregistered paired bootstrap contrasts (20{,}000 stratified resamples; positive seeds in parentheses)."
    )
    return _wrap_table("test-p2-bn", caption, lines, sources, wide=True, tabcolsep="4pt")


def build_p3_mechanism_table(report: dict, sources: list[Path]) -> str:
    contrasts, arms = _index_report(report)

    arm_rows = [
        (r"$G_{\mathrm{modern}}$ (whole-image KD)", ("modern_ft_mnv3l_mech", "cub", "G_modern", "recal"), ("modern_ft_mnv3l_mech", "aircraft", "G_modern", "recal")),
        (r"\texttt{region\_uniform} (true grid)", ("modern_ft_mnv3l_bnfix", "cub", "region_uniform_val_recal", "recal"), ("modern_ft_mnv3l_bnfix", "aircraft", "region_uniform_val_recal", "recal")),
        (r"\texttt{region\_uniform\_vfixed} (fixed perm.)", ("modern_ft_mnv3l_mech", "cub", "region_uniform_vfixed", "recal"), ("modern_ft_mnv3l_mech", "aircraft", "region_uniform_vfixed", "recal")),
        (r"\texttt{region\_uniform\_donor} (same-class donor)", ("modern_ft_mnv3l_mech", "cub", "region_uniform_donor", "recal"), ("modern_ft_mnv3l_mech", "aircraft", "region_uniform_donor", "recal")),
        (r"\texttt{region\_sdd} (SDD-style weighting)", ("modern_ft_mnv3l_mech", "cub", "region_sdd", "recal"), ("modern_ft_mnv3l_mech", "aircraft", "region_sdd", "recal")),
    ]
    lines = [
        r"\begin{tabular}{lrrrr}",
        r"\toprule",
        _row(["", r"\multicolumn{2}{c}{CUB test ($5{,}794$)}", r"\multicolumn{2}{c}{Aircraft test ($3{,}333$)}"]),
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
        _row([r"\texttt{modern\_ft} arm (MNv3-L, DINOv2, \texttt{val\_recal})", r"MR (\%)", "NLL", r"MR (\%)", "NLL"]),
        r"\midrule",
    ]
    for label, ck, ak in arm_rows:
        ca, aa = arms[ck], arms[ak]
        lines.append(_row([
            label,
            _fmt_num(ca["macro_recall_pct"], ".2f"), _fmt_num(ca["nll"], ".3f"),
            _fmt_num(aa["macro_recall_pct"], ".2f"), _fmt_num(aa["nll"], ".3f"),
        ]))
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\medskip",
        r"\begin{tabular}{llll}",
        r"\toprule",
        _row(["Mechanism contrast (pp, 95\\% CI)", "CUB test", "Aircraft test", r"Interaction (Ac$-$CUB)"]),
        r"\midrule",
    ])
    paired_triples = [
        (r"P1: \texttt{region\_uniform} $-$ \texttt{vfixed}", "p3_cub_P1_region_uniform_vs_vfixed", "p3_aircraft_P1_region_uniform_vs_vfixed", "p3_interaction_P1_region_uniform_vs_vfixed"),
        (r"P2: \texttt{region\_uniform} $-$ \texttt{donor}", "p3_cub_P2_region_uniform_vs_donor", "p3_aircraft_P2_region_uniform_vs_donor", "p3_interaction_P2_region_uniform_vs_donor"),
        (r"\texttt{vfixed} $-$ $G_{\mathrm{modern}}$", "p3_cub_vfixed_vs_G_modern", "p3_aircraft_vfixed_vs_G_modern", "p3_interaction_vfixed_vs_G_modern"),
        (r"\texttt{donor} $-$ $G_{\mathrm{modern}}$", "p3_cub_donor_vs_G_modern", "p3_aircraft_donor_vs_G_modern", "p3_interaction_donor_vs_G_modern"),
        (r"\texttt{region\_uniform} $-$ $G_{\mathrm{modern}}$", "p3_cub_region_uniform_vs_G_modern", "p3_aircraft_region_uniform_vs_G_modern", "p3_interaction_region_uniform_vs_G_modern"),
        (r"P3: \texttt{region\_sdd} $-$ \texttt{region\_uniform}", "p3_cub_P3_region_sdd_vs_region_uniform", "p3_aircraft_P3_region_sdd_vs_region_uniform", "p3_interaction_P3_region_sdd_vs_region_uniform"),
        (r"Std.\ E1: \texttt{crop\_replay} $-$ \texttt{vfixed}", "p3_e1_cub_crop_replay_vs_vfixed", "p3_e1_aircraft_crop_replay_vs_vfixed", "p3_e1_interaction_crop_replay_vs_vfixed"),
        (r"Std.\ E3: \texttt{deploy\_176} $-$ \texttt{region\_uniform}", "p3_e3_cub_deploy_176_vs_region_uniform", "p3_e3_aircraft_deploy_176_vs_region_uniform", "p3_e3_interaction_deploy_176_vs_region_uniform"),
    ]
    for idx, (label, c_cub, c_air, c_int) in enumerate(paired_triples):
        if idx == 6:
            lines.append(r"\addlinespace[3pt]")
        lines.append(_row([
            label,
            _fmt_contrast_compact(contrasts[c_cub]),
            _fmt_contrast_compact(contrasts[c_air]),
            _fmt_contrast_compact(contrasts[c_int]),
        ]))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    caption = (
        r"Dataset-dependent mechanism divergence on the official test sets (MNv3-L, DINOv2-B/14, five paired seeds). "
        r"Top: \texttt{modern\_ft} arms under unified \texttt{val\_recal} selection. Bottom: preregistered paired "
        r"and Aircraft$-$CUB interaction contrasts (20{,}000 stratified resamples; $\dagger$ marks $95\%$ confirmation). "
        r"Std.\ E1/E3 show the 20-epoch frozen-BN replay controls."
    )
    return _wrap_table("test-p3-mechanism", caption, lines, sources, wide=True, tabcolsep="3.5pt")


def build_p3_decomp_table(decomp: dict, sources: list[Path]) -> str:
    cub, air = decomp["cub"], decomp["aircraft"]
    rows = [
        (r"Training images / classes", f"{cub['n_images']:,} / {cub['classes']}".replace(",", "{,}"), f"{air['n_images']:,} / {air['classes']}".replace(",", "{,}")),
        (r"Local calibration temperature $\tau$", _fmt_num(cub["tau"]["mean"], ".3f"), _fmt_num(air["tau"]["mean"], ".3f")),
        (r"Total regional KL (nats)", _fmt_num(cub["total"]["mean"], ".4f"), _fmt_num(air["total"]["mean"], ".4f")),
        (r"Image-level share of KL (\%)", _fmt_num(cub["share_image_level"]["mean"] * 100, ".1f"), _fmt_num(air["share_image_level"]["mean"] * 100, ".1f")),
        (r"Positional KL (nats)", _fmt_num(cub["positional"]["mean"], ".4f"), _fmt_num(air["positional"]["mean"], ".4f")),
        (r"True-class share of positional KL (\%)", _fmt_num(cub["share_true_in_positional"]["mean"] * 100, ".1f"), _fmt_num(air["share_true_in_positional"]["mean"] * 100, ".1f")),
        (r"Single-region teacher top-1 (\%)", _fmt_num(cub["true_top1"]["mean"] * 100, ".1f"), _fmt_num(air["true_top1"]["mean"] * 100, ".1f")),
        (r"Mean-target top-1 (\%)", _fmt_num(cub["mean_target_top1"]["mean"] * 100, ".1f"), _fmt_num(air["mean_target_top1"]["mean"] * 100, ".1f")),
        (r"Mismatch L1 perturbation ($\lambda \cdot \mathrm{L1}_{\mathrm{vfixed}}$)", _fmt_num(cub["lambda_l1_vfixed"], ".3f"), _fmt_num(air["lambda_l1_vfixed"], ".3f")),
    ]
    lines = [
        r"\begin{tabular}{lrr}",
        r"\toprule",
        _row(["Descriptive regional target statistic", "CUB", "Aircraft"]),
        r"\midrule",
        *(_row([k, c, a]) for k, c, a in rows),
        r"\bottomrule",
        r"\end{tabular}",
    ]
    caption = (
        r"Descriptive decomposition of DINOv2-B/14 training-set regional targets $q_j$. "
        r"Aircraft carries a $2.3\times$ larger optimizer-weighted mismatch perturbation ($\lambda\cdot\mathrm{L1}_{\mathrm{vfixed}}$) "
        r"and nearly identical positional KL, ruling out an underpowered control; its targets are much flatter "
        r"($\tau=2.85$ vs.\ $0.75$) with only $4.5\%$ of positional KL on the true class."
    )
    return _wrap_table("test-p3-decomp", caption, lines, sources, wide=False, tabcolsep="5pt")


def build_p4_teacher_table(report: dict, sources: list[Path]) -> str:
    contrasts, arms = _index_report(report)

    tv_rows = [
        (
            "DINOv2 / CUB / MNv3-S",
            ("tenview_dinov2_mnv3s", "cub", "A", "raw"),
            ("tenview_dinov2_mnv3s", "cub", "B_a1", "raw"),
            ("tenview_dinov2_mnv3s", "cub", "bw_tc_g1", "raw"),
            "p4_tv_cub_mnv3s_dinov2_B_vs_A",
            "p4_tv_cub_mnv3s_dinov2_Bw_vs_B",
            "p4_tv_cub_mnv3s_dinov2_B_vs_Vfixed",
        ),
        (
            "DINOv2 / Aircraft / MNv3-S",
            ("tenview_dinov2_mnv3s", "aircraft", "A", "raw"),
            ("tenview_dinov2_mnv3s", "aircraft", "B_a1", "raw"),
            ("tenview_dinov2_mnv3s", "aircraft", "bw_tc_g1", "raw"),
            "p4_tv_aircraft_mnv3s_dinov2_B_vs_A",
            "p4_tv_aircraft_mnv3s_dinov2_Bw_vs_B",
            "p4_tv_aircraft_mnv3s_dinov2_B_vs_Vfixed",
        ),
        (
            "DINOv2 / CUB / ResNet-18",
            ("tenview_dinov2_rn18", "cub", "A", "raw"),
            ("tenview_dinov2_rn18", "cub", "B_a1", "raw"),
            ("tenview_dinov2_rn18", "cub", "bw_tc_g1", "raw"),
            "p4_tv_cub_rn18_dinov2_B_vs_A",
            "p4_tv_cub_rn18_dinov2_Bw_vs_B",
            "p4_tv_cub_rn18_dinov2_B_vs_Vfixed",
        ),
        (
            "ViT-B/16 / CUB / MNv3-S",
            ("tenview_vitb16_mnv3s", "cub", "A", "raw"),
            ("tenview_vitb16_mnv3s", "cub", "B_a1", "raw"),
            ("tenview_vitb16_mnv3s", "cub", "bw_tc_g1", "raw"),
            "p4_tv_cub_mnv3s_vitb16_B_vs_A",
            "p4_tv_cub_mnv3s_vitb16_Bw_vs_B",
            None,
        ),
        (
            "ViT-B/16 / Aircraft / MNv3-S",
            ("tenview_vitb16_mnv3s", "aircraft", "A", "raw"),
            ("tenview_vitb16_mnv3s", "aircraft", "B_a1", "raw"),
            ("tenview_vitb16_mnv3s", "aircraft", "bw_tc_g1", "raw"),
            "p4_tv_aircraft_mnv3s_vitb16_B_vs_A",
            "p4_tv_aircraft_mnv3s_vitb16_Bw_vs_B",
            None,
        ),
    ]

    lines = [
        r"\begin{tabular}{lrrrlll}",
        r"\toprule",
        _row([
            "Ten-view setting", r"$A$ (\%)", r"$B$ (\%)", r"$B_w$ (\%)",
            "$B - A$ (pp)", "$B_w - B$ (pp)", r"$B - V_{\mathrm{fixed}}$ (pp)",
        ]),
        r"\midrule",
    ]
    for idx, (label, ak, bk, bwk, c_ba, c_bwb, c_bvf) in enumerate(tv_rows):
        if idx == 3:
            lines.append(r"\addlinespace[3pt]")
        lines.append(_row([
            label,
            _fmt_num(arms[ak]["macro_recall_pct"], ".2f"),
            _fmt_num(arms[bk]["macro_recall_pct"], ".2f"),
            _fmt_num(arms[bwk]["macro_recall_pct"], ".2f"),
            _fmt_contrast_compact(contrasts[c_ba]),
            _fmt_contrast_compact(contrasts[c_bwb]),
            "---" if c_bvf is None else _fmt_contrast_compact(contrasts[c_bvf]),
        ]))
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\medskip",
        r"\begin{tabular}{llll}",
        r"\toprule",
        _row([
            "Single-image diagnostic (MNv3-L)",
            r"D1: $G_{\mathrm{cal}} - G$ (pp)",
            r"D1: $G_{\mathrm{cal}} - \texttt{region\_uniform}$ (pp)",
            r"E2: \texttt{hard} $-$ \texttt{soft} replay (pp)",
        ]),
        r"\midrule",
    ])
    diag_rows = [
        ("DINOv2 / CUB", "p4_d1_cub_dinov2_G_cal_vs_G", "p4_d1_cub_dinov2_G_cal_vs_region_uniform", "p4_e2_cub_dinov2_hard_vs_soft"),
        ("DINOv2 / Aircraft", "p4_d1_aircraft_dinov2_G_cal_vs_G", "p4_d1_aircraft_dinov2_G_cal_vs_region_uniform", "p4_e2_aircraft_dinov2_hard_vs_soft"),
        ("ViT-B/16 / CUB", "p4_d1_cub_vitb16_G_cal_vs_G", "p4_d1_cub_vitb16_G_cal_vs_region_uniform", "p4_e2_cub_vitb16_hard_vs_soft"),
        ("ViT-B/16 / Aircraft", "p4_d1_aircraft_vitb16_G_cal_vs_G", "p4_d1_aircraft_vitb16_G_cal_vs_region_uniform", "p4_e2_aircraft_vitb16_hard_vs_soft"),
    ]
    for idx, (label, c_d1, c_d1r, c_e2) in enumerate(diag_rows):
        if idx == 2:
            lines.append(r"\addlinespace[3pt]")
        lines.append(_row([
            label,
            _fmt_contrast_compact(contrasts[c_d1]),
            _fmt_contrast_compact(contrasts[c_d1r]),
            _fmt_contrast_compact(contrasts[c_e2]),
        ]))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    caption = (
        r"Teacher quality boundary and reliability weighting on the official CUB and Aircraft test sets "
        r"(five paired seeds; $\dagger$ marks $95\%$ stratified bootstrap confirmation). "
        r"Top: ten-view per-view supervision ($B - A$) reverses under ViT-B/16 on Aircraft, while reliability "
        r"down-weighting ($B_w - B$) yields no reproducible gain. Bottom: single-image whole-image temperature "
        r"calibration (D1) and hard-versus-soft crop replay targets (E2)."
    )
    return _wrap_table("test-p4-teacher", caption, lines, sources, wide=True, tabcolsep="3.5pt")


def build_v4_table(report: dict, sources: list[Path]) -> str:
    contrasts, _ = _index_report(report)
    rows = [
        (r"H1: \texttt{replay\_region\_ret} $-$ \texttt{crop\_replay}", "CUB", "MNv3-L", "v4_h1_cub_mnv3l_comparator"),
        (r"H1: \texttt{replay\_region\_ret} $-$ \texttt{crop\_replay}", "Aircraft", "MNv3-L", "v4_h1_aircraft_mnv3l_comparator"),
        (r"H2: \texttt{replay\_region\_ret} $-$ \texttt{vfixed}", "CUB", "MNv3-L", "v4_h2_cub_mnv3l_fixed_mismatch"),
        (r"H2: \texttt{replay\_region\_ret} $-$ \texttt{donor}", "CUB", "MNv3-L", "v4_h2_cub_mnv3l_cross_image_donor"),
        (r"Rep.: \texttt{replay\_region\_ret} $-$ \texttt{region\_sdd}", "CUB", "MNv3-L", "v4_reported_cub_mnv3l_strongest_aircraft"),
        (r"Rep.: \texttt{replay\_region\_ret} $-$ \texttt{region\_sdd}", "Aircraft", "MNv3-L", "v4_reported_aircraft_mnv3l_strongest_aircraft"),
        (r"Rep.: \texttt{replay\_region\_ret} $-$ \texttt{crop\_replay}", "CUB", "EffB0", "v4_reported_cub_effb0_comparator"),
        (r"Rep.: \texttt{replay\_region\_ret} $-$ \texttt{crop\_replay}", "Aircraft", "EffB0", "v4_reported_aircraft_effb0_comparator"),
    ]
    lines = [
        r"\begin{tabular}{lllrrcl}",
        r"\toprule",
        _row(["Preregistered v4 contrast", "Dataset", "Student", "Conf.", "Mean (pp)", "CI (pp)", "Verdict"]),
        r"\midrule",
    ]
    for label, ds, st, cname in rows:
        c = contrasts[cname]
        lines.append(_row([
            label, ds, st,
            f"${c['confidence'] * 100:.1f}\\%$",
            _fmt_num(c["mean_pp"], "+.2f"),
            _fmt_ci(c["interval_pp"]),
            f"{_fmt_verdict(c['verdict'])} ({c['positive_seeds']}/{c['n_seeds']})",
        ]))
    lines.extend([r"\bottomrule", r"\end{tabular}"])
    caption = (
        r"Complete official test-set audit of the preregistered v4 single-image matrix (80 frozen runs, DINOv2-B/14, "
        r"20-epoch frozen-BN recipe; H1/H2 use Bonferroni $97.5\%$ intervals and H1 requires $\ge 0.5$\,pp). "
        r"Included alongside the four main pillars to eliminate post-validation selection bias."
    )
    return _wrap_table("test-v4", caption, lines, sources, wide=True, tabcolsep="4pt")


def build_all(root: Path, stage: Path) -> list[Path]:
    report_path = root / ANALYSIS_REPORT
    bench_path = root / BENCHMARK
    decomp_path = root / DECOMPOSITION
    for p in (report_path, bench_path, decomp_path):
        if not p.is_file():
            raise FileNotFoundError(f"missing required input for analysis_v1 test tables: {p}")

    report = read_json(report_path)
    benchmark = read_json(bench_path)
    decomp = read_json(decomp_path)

    out_dir = stage / TEST_TABLES_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "tab_test_p1_efficiency.tex": build_p1_efficiency_table(report, benchmark, [ANALYSIS_REPORT, BENCHMARK]),
        "tab_test_p2_bn.tex": build_p2_bn_table(report, [ANALYSIS_REPORT]),
        "tab_test_p3_mechanism.tex": build_p3_mechanism_table(report, [ANALYSIS_REPORT]),
        "tab_test_p3_decomp.tex": build_p3_decomp_table(decomp, [DECOMPOSITION]),
        "tab_test_p4_teacher.tex": build_p4_teacher_table(report, [ANALYSIS_REPORT]),
        "tab_test_v4.tex": build_v4_table(report, [ANALYSIS_REPORT]),
    }
    written = []
    for name in TABLE_NAMES:
        target = out_dir / name
        target.write_text(outputs[name], encoding="utf-8")
        written.append(TEST_TABLES_DIR / name)
    return written


def publish(root: Path, stage: Path, *, check: bool) -> list[str]:
    changes = []
    dest = root / TEST_TABLES_DIR
    if check and dest.is_dir():
        changes.extend(
            f"unexpected {p.relative_to(root)}"
            for p in sorted(dest.iterdir())
            if p.name not in TABLE_NAMES and not p.name.startswith(".")
        )
    for name in TABLE_NAMES:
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
    print(f"Published {len(TABLE_NAMES)} official test-set tables in {TEST_TABLES_DIR}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
