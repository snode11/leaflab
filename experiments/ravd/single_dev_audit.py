"""Audit saved CUB development runs and return their paired validation results."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

if __package__:
    from .single_dev_jobs import MULTIPLIERS, STEP2_COMBO, STEP2_SINGLE, step2_config, step2_scales
else:
    from single_dev_jobs import MULTIPLIERS, STEP2_COMBO, STEP2_SINGLE, step2_config, step2_scales
    sys.path.append(str(Path(__file__).resolve().parents[2]))


SEEDS = (17, 29)
REGIONAL = ("whole_ensemble", "region_uniform", "crop_replay", "patch_region")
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


def students(root, control_dir):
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
        pairs = []
        for s in SEEDS:
            name = name_template.format(s=s)
            cfg = {**base[s], "run_name": name, "output_dir": str(parent), **changes}
            pairs.append(run_result(parent / name, cfg, val, refs[s]))
        groups[key] = pairs

    group("G_025", baselines[0].parent, "cub_mnv3l_sv_lr1e-04_s{s}")
    group("G_050", runs / "single_image_global_dev", "cub_mnv3l_g050_s{s}", method_params={"kd_weight": 0.5})
    g = max(("G_025", "G_050"), key=lambda k: mean(groups[k]))
    selected_kd = 0.25 if g == "G_025" else 0.5
    check(read(work / "global-selection.json")["kd_weight"] == selected_kd, "G selection")
    for m in ("mixup", "cutmix"):
        group(m, region, "cub_mnv3l_" + m + "_s{s}", method=m)
    chosen = {"G": g, "strong_augmentation": max(("mixup", "cutmix"), key=lambda k: mean(groups[k]))}
    first96 = [train[i]["image_id"] for i in order(len(train), 17, 1)[:96]]
    ratios = {}
    for m in REGIONAL:
        scale_path = work / "scales" / (m + ".json")
        path = work / "targets" / ("patch.npz" if m == "patch_region" else "crop.npz")
        scale = read(scale_path)
        ratio = median(scale["global_norms"]) / median(scale["auxiliary_norms"])
        check(len(scale["global_norms"]) == len(scale["auxiliary_norms"]) == 8
              and min(scale["global_norms"] + scale["auxiliary_norms"]) > 0
              and ratio == scale["ratio"] and scale["seed"] == 17
              and scale["image_ids"] == [first96[i:i+12] for i in range(0, 96, 12)]
              and scale["initial_state_sha256"] == refs[17]["initial_state_sha256"]
              and scale["target_sha256"] == sha(path) and scale["kd_weight"] == selected_kd
              and scale["method"] == m, f"gradient scale/target for {m}")
        ratios[m] = ratio
        candidates = []
        for suffix, multiplier in (("x25", 0.25), ("x100", 1.0)):
            key = f"{m}_{suffix}"
            group(key, region, "cub_mnv3l_" + key + "_s{s}", method=m,
                  method_params={"kd_weight": selected_kd, "scale_multiplier": multiplier},
                  coef_a=multiplier * ratio, region_targets_path=str(path), gradient_scale_path=str(scale_path))
            candidates.append(key)
        chosen[m] = max(candidates, key=lambda k: mean(groups[k]))
    uniform = chosen["region_uniform"]
    multiplier = groups[uniform][0]["method_params"]["scale_multiplier"]
    check(read(work / "uniform-selection.json")["multiplier"] == multiplier, "uniform selection")
    mismatch = uniform.replace("region_uniform", "region_vfixed")
    def matched_control(key, source_key, parent):
        seed0_cfg = read(Path(groups[source_key][0]["directory"]) / "config.json")
        group(key, parent, "cub_mnv3l_" + key + "_s{s}", method=key.rsplit("_x", 1)[0],
              **{k: seed0_cfg[k] for k in ("method_params", "coef_a", "region_targets_path", "gradient_scale_path")})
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
    contrasts = {k: paired(rows, groups[g]) for k, rows in groups.items()}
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
    return {"valid_runs": len(counts), "seeds": list(SEEDS), "class_support": [5]*200,
            "validation_ids_labels_sha256": object_hash([[r["image_id"], r["label"]] for r in val]),
            "manifest_path": str(manifest), "reference_by_seed": refs, "gradient_ratios": ratios,
            "selected_candidates": chosen, "groups": groups, "versus_selected_G": contrasts,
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
    sources = {m: {r["seed"]: read(Path(r["directory"]) / "config.json") for r in reference[m]}
               for m in ("G", "crop_replay")}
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
        candidates = []
        for x in MULTIPLIERS:
            key = f"{method}_x{int(100*x)}"
            pair = []
            for seed in SEEDS:
                expected = step2_config(work, out, source[seed], method, x, scales[method.removeprefix("replay_")])
                pair.append(run_result(out / expected["run_name"], expected, val, refs[seed]))
            groups[key] = pair
            candidates.append(key)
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    roots = parser.add_mutually_exclusive_group(required=True)
    roots.add_argument("root", nargs="?", type=Path)
    roots.add_argument("--root", dest="root_option", type=Path)
    parser.add_argument("--control-dir", type=Path, help="directory containing the paired replay mismatch runs")
    parser.add_argument("--step2", action="store_true", help="audit the regional candidates and select the main method")
    args = parser.parse_args(argv)
    root = (args.root or args.root_option).resolve()
    control = args.control_dir.resolve() if args.control_dir is not None else None
    result = step2(root, control) if args.step2 else students(root, control)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
