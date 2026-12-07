"""Exploratory step-3 statistics from the returned validation predictions."""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from statistics import mean

from experiments.ravd import single_stats as stats
from tools import paper_tables_data as data


WORK = data.RETURNS / "20261206_第三步確認矩陣最終"
PREREG = WORK / "prereg_v3.json"
RESULTS = WORK / "validation_results.json"
STATS_PATH = Path("outputs/ravd/analysis/paper_products/step3_val_stats.json")
MAIN_SETTINGS = tuple(f"{dataset}_dinov2_{student}" for dataset in ("cub", "aircraft")
                      for student in ("mnv3l", "effb0"))
OTHER_GROUPS = ("strong", "weak_teacher", "ceiling", "wall_clock")
G = "G_025"
RET = "control_region_ret_x25"

# Use the same paper names in every panel and table. Unknown identifiers remain literal.
METHOD_NAMES = {
    "mixup": "Mixup", G: "G", "whole_ensemble_x25": "Whole-image ensemble",
    "crop_replay_x25": "Crop replay", "ferkd_replay_max_x25": "FerKD replay (max)",
    "region_uniform_x25": "Uniform region KL", "region_sdd_x25": "SDD-style",
    "region_ckd_x25": "CKD-style", "roi_align_x25": "ROI alignment", "region_dkd_x25": "Region DKD",
    "explain_kd_x25": "Explanation KD", "replay_region_rank_x25": "Replay + region rank",
    "control_rank_vfixed_x25": "Fixed mismatch", "control_cross_image_donor_x25": "Cross-image donor",
    "control_formal_confuser_x25": "Formal-head confuser", "control_sampled_confuser_x25": "Sampled confuser",
    "replay_edge_rank_x25": "Replay + edge rank", "control_strip_rank_x25": "Same-strip ranking",
    RET: "Replay + region RET", "control_deletion_ce_x25": "Replay + deletion CE",
    "region_rld_x25": "RLD-style", "region_entropy_gate_x25": "Entropy gate",
    "region_budget_uniform_x25": "Budget-matched uniform",
}
GROUP_NAMES = {"mechanism": "Mechanism", "strong": "Strong recipe", "weak_teacher": "Weak teacher",
               "ceiling": "Ceiling", "wall_clock": "Wall-clock matched"}
SETTING_NAMES = {"cub": "CUB", "aircraft": "Aircraft", "flowers": "Flowers",
                 "dinov2": "DINOv2", "vitb16": "ViT-B/16", "effb0": "EffNet-B0", "mnv3l": "MNv3-L"}


def method_name(key):
    return METHOD_NAMES.get(key, key)


def _run_index(prereg, results):
    """Bind every returned row, including its group and selected file, to a registered job."""
    registered = {}
    for job in prereg["jobs"]:
        config = job["train_config"]
        name = config["run_name"]
        if name in registered:
            raise ValueError(f"duplicate preregistered job: {name}")
        registered[name] = config["seed"]

    index = {}
    seen = set()
    for row in results["runs"]:
        group, setting, method, seed = (row[k] for k in ("group", "setting", "method", "seed"))
        token = {"strong": "strong_", "wall_clock": "wall_"}.get(group, "")
        name = f"{setting}_{token}{method}_s{seed}"
        path = Path("runs", f"step3_{group}", name, "val_predictions_selected.npz")
        if (name != row["run"] or name in seen or registered.get(name) != seed
                or seed not in prereg["seeds"] or row["path"] != path.as_posix()
                or path.is_absolute() or ".." in path.parts):
            raise ValueError(f"unregistered, duplicate or misidentified validation run: {row['run']}")
        seen.add(name)
        index.setdefault((group, setting), {}).setdefault(method, {})[seed] = row
    if seen != registered.keys():
        raise ValueError(f"missing registered validation jobs: {sorted(registered.keys() - seen)}")
    return index


def _check_recalls(key, rows, summary, block):
    checked = 0
    for method, entry in summary.items():
        scores = block.metrics[method]
        if {str(s) for s in scores} != entry["by_seed"].keys():
            raise ValueError(f"{key}/{method}: seed IDs differ from validation summary")
        for seed, metrics in scores.items():
            row = rows[method][seed]
            # validation_stats.py serializes float(exact_fraction) for these two fields.
            score = float(metrics.macro_recall)
            by_seed = entry["by_seed"][str(seed)]
            if score != row["macro_recall"] or score != by_seed:
                raise ValueError(f"{row['run']}: macro_recall {score!r} differs from "
                                 f"run {row['macro_recall']!r} or summary {by_seed!r}")
            checked += 1
        if float(mean(m.macro_recall for m in scores.values())) != entry["mean"]:
            raise ValueError(f"{key}/{method}: mean macro_recall differs from validation summary")
    return checked


def verify(root):
    """Complete both numerical gates for the entire inventory before any resampling."""
    prereg, results = (data.read_json(root / path) for path in (PREREG, RESULTS))
    main = prereg["methods"]["main"]["name"]
    cstar = prereg["methods"]["comparator"]["name"]
    index = _run_index(prereg, results)
    summaries = results["validation_macro_recall"]
    if set(summaries) != {"main", "mechanism", *OTHER_GROUPS}:
        raise ValueError("incomplete validation group inventory")
    if set(index) != {(g, s) for g, settings in summaries.items() for s in settings}:
        raise ValueError("validation settings differ between runs and macro-recall summary")
    main_diffs = results["paired_differences_pp"]
    if set(summaries["main"]) != set(MAIN_SETTINGS) or set(main_diffs) != set(MAIN_SETTINGS):
        raise ValueError("expected the four main settings in recalls and paired_differences_pp")

    aligned, paths, exact_means = {}, {}, {}
    verified = 0
    for group, settings in summaries.items():
        for setting, summary in settings.items():
            key = (group, setting)
            if index[key].keys() != summary.keys():
                raise ValueError(f"{key}: methods differ between runs and macro-recall summary")
            if group == "main" and summary.keys() != summaries["main"][MAIN_SETTINGS[0]].keys():
                raise ValueError(f"{key}: main settings must contain the same methods")
            rows = {method: index[key][method] for method in summary}
            if group == "mechanism":
                for ref in (main, cstar):
                    if ref in rows:
                        raise ValueError(f"{key}: ambiguous source for {ref}")
                    rows[ref] = index["main", setting][ref]
            # align checks seed identities, photo IDs/order, labels and probability columns
            # across the controls AND the two main-group references in mechanism blocks.
            paths[key] = {m: {s: WORK / row["path"] for s, row in by_seed.items()}
                          for m, by_seed in rows.items()}
            predictions = {m: {s: stats.load_predictions(root / path) for s, path in files.items()}
                           for m, files in paths[key].items()}
            n_seeds = len(next(iter(summary.values()))["by_seed"])
            block = stats.align(predictions, n_seeds=n_seeds)
            del predictions
            aligned[key] = block
            verified += _check_recalls(key, rows, summary, block)
            if group == "main":
                differences, _ = stats._paired_seed_differences(block, main, cstar)
                exact = mean(differences)
                expected = main_diffs[setting]["mean_pp_exact"]
                if exact != Fraction(expected):
                    raise ValueError(f"{setting}: mean_pp_exact {exact} differs from returned {expected}")
                exact_means[setting] = {"returned": expected, "recomputed": str(exact)}

    checks = {"registered_runs": len(prereg["jobs"]), "macro_recalls_matched": verified,
              "main_mean_pp_exact": exact_means}
    return aligned, paths, main, cstar, checks


def _pairs(group, methods, main, cstar):
    if group == "mechanism":
        return [(m, main) for m in methods if m not in (main, cstar)] + [(RET, cstar)]
    if group == "strong":
        return [(main, cstar), (G, cstar)]
    if group == "wall_clock":
        return [("region_uniform_x25", G)]
    reference = cstar if group == "main" else G
    return [(m, reference) for m in methods if m != reference]


def compute(root, *, n_boot=stats.N_BOOT):
    aligned, paths, main, cstar, checks = verify(root)
    groups = {}
    for (group, setting), block in aligned.items():
        methods = stats._method_summary(block)
        for method, summary in methods.items():
            files = paths[group, setting][method]
            summary["prediction_paths"] = {str(s): files[s].as_posix() for s in block.seeds}
            summary["source_group"] = "main" if group == "mechanism" and method in (main, cstar) else group
        pairs = _pairs(group, methods, main, cstar)
        # One call shares BOTH the seed and stratified photo draws across all these pairs.
        draws = stats.bootstrap(block, pairs, n_boot=n_boot, rng_seed=stats.RNG_SEED)
        contrasts = []
        for a, b in pairs:
            contrast, _ = stats._contrast(block, draws[a, b], a, b, family_size=1, alpha=stats.ALPHA)
            n = len(block.seeds)
            positive = sum(d > 0 for d in contrast["per_seed"]["macro_recall_pp"])
            contrast.update(n_seeds=n, positive_seeds=positive, positive_over_n=f"{positive}/{n}")
            for direction in ("correct_to_wrong", "wrong_to_correct"):
                contrast[direction] = sum(contrast["flips"][direction + "_total"])
            contrasts.append(contrast)
        groups.setdefault(group, {})[setting] = {
            "seed_ids": list(block.seeds), "n_photos": len(block.labels),
            "methods": methods, "contrasts": contrasts,
        }
    return {"split": "val", "analysis": "exploratory", "main_method": main, "comparator": cstar,
            "sources": [PREREG.as_posix(), RESULTS.as_posix()], "checks": checks,
            "bootstrap": {"n_boot": n_boot, "rng_seed": stats.RNG_SEED, "family_size": 1,
                          "alpha": stats.ALPHA, "quantile_method": stats.QUANTILE_METHOD,
                          "interval": "two-sided unadjusted percentile",
                          "resampling": "photos within true class and paired seeds independently "
                                        "with replacement, shared across contrasts within group and setting"},
            "flip_unit": "seed-photograph pairs, from comparator to method", "groups": groups}


def sources(report, method_summaries):
    paths = [STATS_PATH, *(Path(p) for p in report["sources"])]
    for summary in method_summaries:
        paths.extend(Path(p) for p in summary["prediction_paths"].values())
    return list(dict.fromkeys(paths))


def _metrics(summary):
    return [f"{100 * summary['mean_macro_recall']:.2f}", f"{100 * summary['mean_top1']:.2f}",
            f"{summary['mean_nll']:.3f}"]


def _difference(c):
    return data.cell(c["point_estimate_pp"], "+.2f") + " " + data.interval(c["interval_pp"])


def main_table(report):
    blocks = [report["groups"]["main"][s] for s in MAIN_SETTINGS]
    pairs = [{c["method"]: c for c in b["contrasts"]} for b in blocks]
    headers = []
    for setting, block in zip(MAIN_SETTINGS, blocks, strict=True):
        dataset, teacher, student = [SETTING_NAMES[k] for k in setting.split("_")]
        headers.append(r"\shortstack{\textbf{" + dataset + " / " + student + r"}\\" + teacher
                       + rf" ($n={len(block['seed_ids'])}$)" + "}")
    lines = [r"\begin{tabular}{lcccc}", r"\toprule", data.row([r"\textbf{Method}", *headers]), r"\midrule"]
    methods = list(blocks[0]["methods"])
    for idx, method in enumerate(methods):
        if idx > 0:
            if method in (report["comparator"], report["main_method"]) or methods[idx - 1] == report["comparator"]:
                lines.append(r"\midrule")
            else:
                lines.append(r"\addlinespace[2.5pt]")
        label = data.escape(method_name(method))
        if method == report["comparator"]:
            label += r" ($C^*$)"
        cells = [label]
        for block, contrasts in zip(blocks, pairs, strict=True):
            numbers = [" / ".join(_metrics(block["methods"][method]))]
            if method in contrasts:
                c = contrasts[method]
                numbers.extend([
                    r"{\scriptsize " + _difference(c) + "}",
                    r"{\scriptsize " + f"{c['positive_over_n']}, {c['correct_to_wrong']} / {c['wrong_to_correct']}" + "}",
                ])
            cells.append(r"\shortstack{" + r"\\".join(numbers) + "}")
        lines.append(data.row(cells))
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\par\smallskip\footnotesize",
                  r"Top line: MR (\%) / Top-1 (\%) / NLL (nats).\\",
                  r"Middle line: paired $\Delta$ vs.\ $C^*$ [unadjusted 95\% bootstrap CI] (pp).\\",
                  r"Bottom line: positive seeds/$n$, correct-to-wrong / wrong-to-correct (summed over seeds)."])
    return data.table("step3-val-main", lines, sources(report, (m for b in blocks for m in b["methods"].values())))


def detail_table(report, groups, label):
    headers = [r"\textbf{Method}", r"\textbf{Reference}", r"\textbf{MR (\%)}", r"\textbf{Top-1 (\%)}",
               r"\textbf{NLL}", r"\textbf{$\Delta$ [95\% CI] (pp)}", r"\textbf{Pos./$n$}",
               r"\textbf{C$\to$W}", r"\textbf{W$\to$C}"]
    lines = [r"\begin{tabular}{llrrrrrrr}", r"\toprule", data.row(headers)]
    used = []
    for group in groups:
        for setting, block in report["groups"][group].items():
            title = " / ".join([GROUP_NAMES[group], *(SETTING_NAMES[k] for k in setting.split("_"))])
            lines.extend([
                r"\midrule",
                data.row([rf"\multicolumn{{9}}{{l}}{{\textbf{{{title}}} ($n={len(block['seed_ids'])}$)}}"]),
                r"\addlinespace[2pt]",
            ])
            used.extend(block["methods"].values())
            for method, summary in block["methods"].items():
                name = data.escape(method_name(method))
                fields = _metrics(summary)
                contrasts = [c for c in block["contrasts"] if c["method"] == method]
                if not contrasts:
                    lines.append(data.row([name, "--", *fields, "--", "--", "--", "--"]))
                for c in contrasts:
                    ref = data.escape(method_name(c["comparator"]))
                    lines.append(data.row([name, ref, *fields, _difference(c), c["positive_over_n"],
                                           str(c["correct_to_wrong"]), str(c["wrong_to_correct"])]))
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\par\smallskip\footnotesize",
                  r"NLL in nats. Unadjusted 95\% bootstrap CI. C = correct, W = wrong; flips summed over seeds."])
    return data.table(label, lines, sources(report, used))
