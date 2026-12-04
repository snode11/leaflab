"""Audit saved CUB development runs and return their paired validation results."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

if __package__:
    from .single_dev_jobs import (BASELINE_VARIANTS, FERKD_RULES, MULTIPLIERS, STEP2_COMBO, STEP2_SINGLE,
                                  step2_config, step2_scales)
else:
    from single_dev_jobs import (BASELINE_VARIANTS, FERKD_RULES, MULTIPLIERS, STEP2_COMBO, STEP2_SINGLE,
                                 step2_config, step2_scales)
    sys.path.append(str(Path(__file__).resolve().parents[2]))


SEEDS = (17, 29)
REGIONAL = ("whole_ensemble", "region_uniform", "crop_replay", "patch_region")
CSTAR_BASELINES = ("strong_augmentation", "G", "whole_ensemble", "crop_replay", "ferkd_replay",
                   "region_uniform", "region_sdd", "region_ckd", "roi_align", "region_dkd", "explain_kd")
SHUFFLE = "ravd-pixel-precheck-edges-v1"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def object_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


@lru_cache(maxsize=None)
def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            digest.update(block)
    return digest.hexdigest()


def dev_manifest(path, dataset):
    m = read(path)
    check(m["dataset"] == dataset and m["scope"] == "development" and m["test_sealed"] is True,
          f"expected sealed development manifest {path}")
    check(all(r["split"] in ("train", "val") for r in m["records"]), "unexpected split")
    check(len({r["image_id"] for r in m["records"]}) == len(m["records"]), "duplicate manifest ID")
    return [r for r in m["records"] if r["split"] == "train"], [r for r in m["records"] if r["split"] == "val"]


def order(size, seed, epoch):
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, epoch])))
    return rng.permutation(size).astype("<i8", copy=False)


def initial_digest(config, code_root):
    import torch
    sys.path.insert(0, str(code_root))
    from experiments.ravd.students import build_student
    torch.set_num_threads(2)
    torch.manual_seed(config["seed"])
    model = build_student(200, config["student_backbone"], config["pretrained_state_path"],
                          trainable_stages=config["trainable_stages"]).float()
    digest = hashlib.sha256()
    for _, value in sorted(model.state_dict().items()):
        digest.update(value.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def metrics(path, val):
    with np.load(path, allow_pickle=False) as a:
        ids, y, over, pooled, p = (a[k] for k in ("image_ids", "labels", "s_over", "pooled", "fused_probs"))
    check(ids.tolist() == [r["image_id"] for r in val] and y.tolist() == [r["label"] for r in val],
          f"validation order, identity or labels: {path}")
    check(p.shape == over.shape == pooled.shape == (1000, 200) and np.array_equal(over, pooled),
          f"single-image logits: {path}")
    check(np.isfinite(p).all() and (p >= 0).all() and np.isfinite(over).all(), f"invalid predictions: {path}")
    shifted = over.astype(np.float64) - over.max(1, keepdims=True)
    exp = np.exp(shifted)
    np.testing.assert_allclose(p, exp / exp.sum(1, keepdims=True), rtol=4e-6, atol=1e-8)
    support = np.bincount(y, minlength=200)
    check(np.all(support == 5), "validation class supports must all equal five")
    hits = np.bincount(y[p.argmax(1) == y], minlength=200)
    score = sum(Fraction(int(c), int(n)) for c, n in zip(hits, support)) / 200
    true_p = p[np.arange(len(y)), y].astype(np.float64)
    check(np.all(true_p > 0), "invalid true-class probability")
    return {"macro_recall": float(score), "macro_fraction": str(score), "accuracy": int(hits.sum()) / len(y),
            "nll": float(-np.log(true_p).mean()), "correct": int(hits.sum()), "class_hits": hits.tolist()}


def run_result(directory, expected, val, seed_ref):
    import torch
    from experiments.ravd.train import config_sha256
    config = read(directory / "config.json")
    rec = read(directory / "run_record.json")
    hist = read(directory / "history.json")
    check(config == expected, f"unexpected configuration: {directory}")
    check(rec["status"] == "completed" and len(hist) == 20, f"incomplete run: {directory}")
    check(rec["initial_state_sha256"] == seed_ref["initial_state_sha256"], f"wrong initial weights: {directory}")
    check(rec["config_sha256"] == config_sha256(config)
          and rec["code_sha256"] == object_hash(rec["code_files_sha256"]), f"configuration/code digest: {directory}")
    input_paths = {k: config[k] for k in ("manifest_path", "pretrained_state_path", "formal_head_path",
                                          "teacher_global_cache", "teacher_view_cache", "weight_table_path")}
    for k in ("region_targets_path", "gradient_scale_path", "edge_targets_path", "rank_gradient_scale_path"):
        if k in config:
            input_paths[k] = config[k]
    for k in ("teacher_global_cache", "teacher_view_cache"):
        input_paths[k + "_sidecar"] = str(Path(config[k]).with_suffix(".json"))
    check({k: sha(v) if v is not None else None for k, v in input_paths.items()} == rec["input_sha256"],
          f"input hashes: {directory}")
    method = config["method"]
    required = ()
    if method in STEP2_COMBO:
        required = ("G", "replay", "ranking")
    elif method in STEP2_SINGLE:
        required = ("G", "ranking" if method in ("region_rank", "edge_rank") else method)
    elif method in ("ferkd_replay", "roi_align", "explain_kd"):
        required = ("G", method)
    for epoch, row in enumerate(hist, 1):
        check(row["epoch"] == epoch and row["samples"] == 4994 and row["steps"] == 417
              and row["order_sha256"] == seed_ref["order_sha256"][epoch-1]
              and "nonfinite" not in row and np.isfinite(list(row["loss_components"].values())).all()
              and np.isfinite(list(row["val_metrics"].values())).all(), f"epoch {epoch}: {directory}")
        check(all(key in row["loss_components"] for key in required), f"missing objective components: {directory}")
    scores = [row["val_metrics"]["macro_recall"] for row in hist]
    best_epochs = [i for i, s in enumerate(scores, 1) if s == max(scores)]
    epoch = best_epochs[0]
    check(epoch == rec["selected_epoch"], f"earliest maximum: {directory}")
    path = directory / "val_predictions_selected.npz"
    scores = metrics(path, val)
    for k in ("macro_recall", "accuracy", "nll"):
        np.testing.assert_allclose(scores[k], hist[epoch-1]["val_metrics"][k], rtol=0, atol=1e-12)
    ckpt = torch.load(directory / "selected.pt", weights_only=True, map_location="cpu")
    check(ckpt["epoch"] == epoch, f"checkpoint epoch: {directory}")
    names = ("config.json", "run_record.json", "history.json", "selected.pt", path.name)
    return {"directory": str(directory), "seed": config["seed"], "method": config["method"],
            "coef_a": config["coef_a"], "method_params": config["method_params"], "epoch": epoch,
            **({"coef_b": config["coef_b"]} if "rank_gradient_scale_path" in config else {}),
            "tied_best_epochs": best_epochs, **scores, "initial_state_sha256": rec["initial_state_sha256"],
            "order_list_sha256": object_hash(seed_ref["order_sha256"]), "input_sha256": rec["input_sha256"],
            "code_sha256": rec["code_sha256"], "config_sha256": rec["config_sha256"],
            "artifact_sha256": {name: sha(directory / name) for name in names}}


def paired(a, b):
    values = [(Fraction(x["macro_fraction"]) - Fraction(y["macro_fraction"])) * 100 for x, y in zip(a, b)]
    return {"by_seed_pp": [float(v) for v in values], "mean_pp": float(sum(values) / len(values))}


def mean(pair):
    return sum(Fraction(r["macro_fraction"]) for r in pair) / len(pair)


def _run_pair(configs, val, refs):
    return [run_result(Path(c["output_dir"]) / c["run_name"], c, val, refs[c["seed"]]) for c in configs]


def _source_configs(pair):
    return {row["seed"]: read(Path(row["directory"]) / "config.json") for row in pair}


def _scaled_candidates(work, out, method, sources, ratios, val, refs, multipliers=MULTIPLIERS):
    candidates = {}
    ratio = ratios[method.removeprefix("replay_")]
    for x in multipliers:
        configs = [step2_config(work, out, sources[s], method, x, ratio) for s in SEEDS]
        candidates[f"{method}_x{int(100*x)}"] = _run_pair(configs, val, refs)
    return candidates


def _first_baselines(root, regional_methods):
    runs, work = root / "runs", root / "run/single-image-region-dev"
    region = runs / "single_image_region_dev"
    baselines = [runs / "confirmation_replication" / f"cub_mnv3l_sv_lr1e-04_s{s}" for s in SEEDS]
    base = {s: read(d / "config.json") for s, d in zip(SEEDS, baselines)}
    required = dict(dataset="cub", student_backbone="mobilenet_v3_large", trainable_stages=12,
                    input_resolution=352, epochs=20, batch_size=12, drop_last=False, selection_metric="macro_recall",
                    lr_head=0.001, lr_encoder=0.0001, weight_decay=0.0001, method="A", method_params={},
                    coef_a=0, coef_b=0, weight_table_path=None)
    for s, d in zip(SEEDS, baselines):
        check(all(base[s][k] == v for k, v in required.items()) and base[s]["run_name"] == d.name
              and base[s]["output_dir"] == str(d.parent) and base[s]["seed"] == s, "unexpected G configuration")
    check({k: v for k, v in base[17].items() if k not in ("seed", "run_name")} ==
          {k: v for k, v in base[29].items() if k not in ("seed", "run_name")}, "G pairing")
    manifest = Path(base[17]["manifest_path"])
    train, val = dev_manifest(manifest, "cub")
    check((len(train), len(val)) == (4994, 1000), "CUB development denominators")
    refs = {s: {"initial_state_sha256": initial_digest(base[s], work / "code"),
                "order_sha256": [hashlib.sha256(order(len(train), s, e).tobytes()).hexdigest() for e in range(1, 21)]}
            for s in SEEDS}
    groups = {}

    def group(key, parent, name_template, **changes):
        configs = [{**base[s], "run_name": name_template.format(s=s), "output_dir": str(parent), **changes}
                   for s in SEEDS]
        groups[key] = _run_pair(configs, val, refs)

    group("G_025", baselines[0].parent, "cub_mnv3l_sv_lr1e-04_s{s}")
    group("G_050", runs / "single_image_global_dev", "cub_mnv3l_g050_s{s}", method_params={"kd_weight": 0.5})
    g = max(("G_025", "G_050"), key=lambda k: mean(groups[k]))
    selected_kd = 0.25 if g == "G_025" else 0.5
    check(read(work / "global-selection.json")["kd_weight"] == selected_kd, "G selection")
    for m in ("mixup", "cutmix"):
        group(m, region, "cub_mnv3l_" + m + "_s{s}", method=m)
    chosen = {"G": g, "strong_augmentation": max(("mixup", "cutmix"), key=lambda k: mean(groups[k]))}
    sources = _source_configs(groups[g])
    ratios = step2_scales(work, regional_methods, sources[17], train, refs[17]["initial_state_sha256"])
    for m in regional_methods:
        candidates = _scaled_candidates(work, region, m, sources, ratios, val, refs)
        groups.update(candidates)
        chosen[m] = max(candidates, key=lambda k: mean(groups[k]))
    return {"seeds": list(SEEDS), "class_support": [5]*200,
            "validation_ids_labels_sha256": object_hash([[r["image_id"], r["label"]] for r in val]),
            "manifest_path": str(manifest), "reference_by_seed": refs, "gradient_ratios": ratios,
            "selected_candidates": chosen, "groups": groups}, train, val


def students(root, control_dir):
    first, _, val = _first_baselines(root, REGIONAL)
    work, region = root / "run/single-image-region-dev", root / "runs/single_image_region_dev"
    groups, chosen = first["groups"], first["selected_candidates"]
    uniform = chosen["region_uniform"]
    multiplier = groups[uniform][0]["method_params"]["scale_multiplier"]
    check(read(work / "uniform-selection.json")["multiplier"] == multiplier, "uniform selection")
    mismatch = uniform.replace("region_uniform", "region_vfixed")

    def matched_control(key, source_key, parent):
        configs = []
        for row in groups[source_key]:
            source = read(Path(row["directory"]) / "config.json")
            configs.append({**source, "run_name": f"cub_mnv3l_{key}_s{row['seed']}", "output_dir": str(parent),
                            "method": key.rsplit("_x", 1)[0]})
        groups[key] = _run_pair(configs, val, first["reference_by_seed"])
        for old, new in zip(groups[source_key], groups[key]):
            a, b = [read(Path(r["directory"]) / "config.json") for r in (old, new)]
            differences = {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
            check({"run_name", "method"} <= differences <= {"run_name", "method", "output_dir"}
                  and old["input_sha256"] == new["input_sha256"], f"unpaired mismatch {key}")

    matched_control(mismatch, uniform, region)
    chosen["region_vfixed"] = mismatch
    names = {Path(r["directory"]).name for pair in groups.values() for r in pair if Path(r["directory"]).parent == region}
    check(len(names) == 22 and names == {p.name for p in region.glob("cub_mnv3l_*") if p.is_dir()},
          "original regional directory roster differs")
    replay = chosen["crop_replay"]
    replay_tag = replay.replace("crop_replay", "crop_replay_vfixed")
    pending = list(SEEDS) if control_dir is None else [
        s for s in SEEDS if not (control_dir / f"cub_mnv3l_{replay_tag}_s{s}/run_record.json").is_file()]
    if not pending:
        matched_control(replay_tag, replay, control_dir)
        chosen["crop_replay_vfixed"] = replay_tag
    counts = [r for pair in groups.values() for r in pair]
    for k in ("directory", "config_sha256"):
        check(len({r[k] for r in counts}) == len(counts), f"duplicated run {k}")
    contrasts = {k: paired(rows, groups[chosen["G"]]) for k, rows in groups.items()}
    against_mismatch = {"region_uniform": paired(groups[uniform], groups[mismatch])}
    if not pending:
        against_mismatch["crop_replay"] = paired(groups[replay], groups[replay_tag])
    positives = [m for m in ("region_uniform", "crop_replay") if contrasts[chosen[m]]["mean_pp"] > 0]
    both = [m for m in positives if m in against_mismatch and against_mismatch[m]["mean_pp"] > 0]
    if not positives:
        gate = "stop_no_positive_regional_gain"
    elif both:
        gate = "enter_second_step"
    elif any(m not in against_mismatch for m in positives):
        gate = "await_corresponding_mismatch"
    else:
        gate = "report_soft_targets_only"
    return {**first, "valid_runs": len(counts), "versus_selected_G": contrasts,
            "versus_corresponding_mismatch": against_mismatch,
            "replay_control": {"directory": None if control_dir is None else str(control_dir), "pending_seeds": pending,
                               "status": "pending" if pending else "verified"},
            "decision": {"positive_vs_G": positives, "positive_vs_both": both, "gate": gate}}


def _pixel_gate(root, manifest, head):
    from experiments.ravd import pixel_precheck as pixel

    directory = root / "runs/single_image_pixel_precheck/cub"
    summary = read(directory / "summary.json")
    selection = read(directory / "selection.json")
    sources = selection["sources_sha256"]
    _, rows = pixel.select_validation(read(manifest))
    check(summary["dataset"] == selection["dataset"] == "cub" and summary["split"] == selection["split"] == "val"
          and selection["rows"] == rows and sources["manifest"] == sha(manifest)
          and sources["formal_head.npz"] == sha(head)
          and sources["teacher_report.json"] == sha(head.with_name("teacher_report.json"))
          and summary["selection_sha256"] == sha(directory / "selection.json")
          and summary["raw_sha256"] == sha(directory / "raw.npz"), "CUB pixel precheck provenance")
    with np.load(directory / "raw.npz", allow_pickle=False) as table:
        raw = {k: table[k] for k in ("image_ids", "labels", "valid_edges", "area_pixels", "oriented_sizes_wh",
                                     "formal_view_margins", "masked_margins", "mismatch_edge_indices")}
    check(raw["image_ids"].tolist() == [r["image_id"] for r in rows]
          and raw["labels"].tolist() == [r["label"] for r in rows]
          and np.array_equal(raw["mismatch_edge_indices"], [pixel.mismatch_indices(r["image_id"]) for r in rows]),
          "CUB pixel precheck rows or edge permutation")
    pixel.score_agreements(raw)
    result = pixel.summarize(raw, "cub")
    check(all(summary[k] == v for k, v in result.items()) and type(result["cub_gate_passed"]) is bool,
          "CUB pixel precheck summary differs from its interventions")
    return result["cub_gate_passed"]


def _main_candidates(selected, pixel_passed):
    def qualifies(edge, baseline, *, strictly_positive):
        differences = [Fraction(e["macro_fraction"]) - Fraction(b["macro_fraction"])
                       for e, b in zip(selected[edge], selected[baseline])]
        return (sum(differences) / len(differences) >= Fraction(1, 200)
                and (min(differences) > 0 if strictly_positive else min(differences) >= 0))

    baseline = max(("region_uniform", "region_rank"), key=lambda m: mean(selected[m]))
    single = "region_uniform"
    if pixel_passed:
        single = "edge_rank" if qualifies("edge_rank", baseline, strictly_positive=False) else baseline
    combo = ("replay_edge_rank" if qualifies("replay_edge_rank", "replay_region_rank", strictly_positive=True)
             else "replay_region_rank")
    replay_score = mean(selected["crop_replay"])
    if mean(selected[single]) > replay_score:
        category, winner = "single_forward", single
    elif mean(selected[combo]) > replay_score:
        category, winner = "replay_combo", combo
    else:
        category, winner = "analysis_paper", None
    return {"pixel_precheck_passed": pixel_passed, "strongest_same_information_baseline": baseline,
            "edge_vs_strongest_baseline": paired(selected["edge_rank"], selected[baseline]),
            "replay_edge_vs_replay_region": paired(selected["replay_edge_rank"], selected["replay_region_rank"]),
            "single_forward_candidate": single, "replay_combo_candidate": combo,
            "main_method": category, "selected_method": winner}


def step2(root, control_dir=None):
    """Audit the paired CUB validation fits and select the method for confirmation."""
    root = Path(root).resolve()
    sha.cache_clear()
    work, out = root / "run/single-image-region-dev", root / "runs/single_image_step2"
    control = Path(control_dir).resolve() if control_dir is not None else root / "runs/single_image_replay_control"
    first = students(root, control)
    check(first["decision"]["gate"] == "enter_second_step", "first-step regional signal gate did not pass")
    names = first["selected_candidates"]
    reference = {m: first["groups"][names[m]] for m in ("G", "region_uniform", "crop_replay")}
    sources = {m: _source_configs(reference[m]) for m in ("G", "crop_replay")}
    check(read(work / "replay-selection.json")["multiplier"] == 0.25
          and all(cfg["method_params"]["scale_multiplier"] == 0.25 for cfg in sources["crop_replay"].values()),
          "audited replay differs from the frozen replay selection")
    manifest = Path(first["manifest_path"])
    train, val = dev_manifest(manifest, "cub")
    refs = first["reference_by_seed"]
    scales = step2_scales(work, (*STEP2_SINGLE, "crop_replay"), sources["G"][17], train,
                          refs[17]["initial_state_sha256"])
    groups, chosen = {}, {}
    for method in (*STEP2_SINGLE, *STEP2_COMBO):
        source = sources["crop_replay" if method in STEP2_COMBO else "G"]
        candidates = _scaled_candidates(work, out, method, source, scales, val, refs)
        groups.update(candidates)
        chosen[method] = max(candidates, key=lambda key: mean(groups[key]))
    fits = [r for pair in groups.values() for r in pair]
    check(len({r["config_sha256"] for r in fits}) == len(fits) == 28
          and {Path(r["directory"]).name for r in fits} == {p.name for p in out.glob("cub_mnv3l_*") if p.is_dir()},
          "second-step run roster differs")
    selected = {**reference, **{m: groups[key] for m, key in chosen.items()}}

    def scores(pair):
        return {"macro_recall_by_seed": [r["macro_recall"] for r in pair], "mean_macro_recall": float(mean(pair)),
                "vs_G": paired(pair, reference["G"]), "vs_replay": paired(pair, reference["crop_replay"])}

    return {"valid_runs": len(fits), "seeds": list(SEEDS), "groups": groups,
            "step1_references": {m: {"candidate": names[m], "runs": rows} for m, rows in reference.items()},
            "candidate_scores": {key: scores(pair) for key, pair in groups.items()},
            "methods": {m: {"selected_candidate": chosen.get(m, names.get(m)),
                            "coef_a": pair[0]["coef_a"], "coef_b": pair[0].get("coef_b", 0),
                            "method_params": pair[0]["method_params"], **scores(pair)} for m, pair in selected.items()},
            **_main_candidates(selected, _pixel_gate(root, manifest, Path(sources["G"][17]["formal_head_path"])))}


def cstar(root):
    """Audit every main-table baseline candidate and the fixed replay + region ranking reference."""
    root = Path(root).resolve()
    sha.cache_clear()
    work, runs = root / "run/single-image-region-dev", root / "runs"
    first, train, val = _first_baselines(root, ("whole_ensemble", "crop_replay", "region_uniform"))
    groups, chosen, refs = first["groups"], first["selected_candidates"], first["reference_by_seed"]
    g = groups[chosen["G"]]
    g_configs = _source_configs(g)
    replay = _source_configs(groups["crop_replay_x25"])
    second = ("region_sdd", "region_ckd", "region_dkd")
    scales = step2_scales(work, (*second, "region_rank", *BASELINE_VARIANTS),
                          g_configs[17], train, refs[17]["initial_state_sha256"])
    for variant in (*second, *BASELINE_VARIANTS):
        out = runs / ("single_image_step2" if variant in second else "single_image_baseline_dev")
        candidates = _scaled_candidates(work, out, variant, g_configs, scales, val, refs)
        groups.update(candidates)
        if variant not in FERKD_RULES:
            chosen[variant] = max(candidates, key=lambda k: mean(groups[k]))
    # A tie first favors the smaller multiplier, then the first listed score rule.
    ferkd = [f"{variant}_x{int(100*x)}" for x in MULTIPLIERS for variant in FERKD_RULES]
    chosen["ferkd_replay"] = max(ferkd, key=lambda k: mean(groups[k]))

    main = "replay_region_rank_x25"
    groups.update(_scaled_candidates(work, runs / "single_image_step2", "replay_region_rank", replay,
                                     scales, val, refs, multipliers=(0.25,)))
    baselines = {}
    for method in CSTAR_BASELINES:
        key = chosen[method]
        pair = groups[key]
        baselines[method] = {"selected_candidate": key, "macro_recall_by_seed": [r["macro_recall"] for r in pair],
                             "mean_macro_recall": float(mean(pair)), "vs_G": paired(pair, g),
                             "vs_main": paired(pair, groups[main])}
    winner = max(CSTAR_BASELINES, key=lambda m: mean(groups[chosen[m]]))
    return {"seeds": list(SEEDS), "valid_runs": sum(map(len, groups.values())), "groups": groups,
            "main_candidate": main, "baselines": baselines, "cstar": winner}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    roots = parser.add_mutually_exclusive_group(required=True)
    roots.add_argument("root", nargs="?", type=Path)
    roots.add_argument("--root", dest="root_option", type=Path)
    parser.add_argument("--control-dir", type=Path, help="directory containing the paired replay mismatch runs")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--step2", action="store_true", help="audit the regional candidates and select the main method")
    modes.add_argument("--cstar", action="store_true", help="select the strongest paired CUB main-table baseline")
    args = parser.parse_args(argv)
    root = (args.root or args.root_option).resolve()
    control = args.control_dir.resolve() if args.control_dir is not None else None
    if args.cstar:
        result = cstar(root)
    else:
        result = step2(root, control) if args.step2 else students(root, control)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
