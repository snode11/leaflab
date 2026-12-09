"""Authorized test-set evaluation, bootstrap contrast calculation, and report generation for analysis_v1."""
from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction
import json
import math
from pathlib import Path

import numpy as np

from experiments.ravd import evaluate, freeze, freeze_analysis as fa, single_stats as stats, train
from experiments.ravd.data.dataset import file_sha256
from .stats_common import dataset_rng_seeds, summarize_flips

REPORT_SCHEMA = "ravd_analysis_test_report_v1"
_VERDICT_ZH = {
    "confirmed": "确认",
    "opposite": "相反",
    "inconclusive": "未能确认",
}


def authorize(frozen_path: Path, unlock_path: Path, prereg_path: Path | None = None) -> tuple[dict, str]:
    """Verify frozen analysis_v1 config, TEST_UNLOCK digest, optional preregistration, and code snapshot."""
    frozen_path = Path(frozen_path)
    unlock_path = Path(unlock_path)
    try:
        token = unlock_path.read_text(encoding="ascii").strip().lower()
        digest = file_sha256(frozen_path)
        if token != digest:
            raise ValueError("TEST_UNLOCK SHA256 does not match the frozen config")
        frozen, loaded_digest = fa.load_frozen(frozen_path)
        if loaded_digest != digest:
            raise ValueError("frozen config SHA256 changed during authorization")
        if prereg_path is not None:
            reg, reg_digest = fa.load_preregistration(prereg_path)
            if (reg_digest != frozen["preregistration"]["sha256"]
                    or reg != frozen["preregistration"]["record"]):
                raise ValueError("preregistration does not match the frozen config")
        report = fa.verify_frozen(frozen_path, expected_sha256=digest)
        if not report["ok"]:
            raise ValueError(f"code differs from analysis_v1 preregistration: {report['code_mismatch']}")
        return frozen, digest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PermissionError(f"analysis_v1 test authorization denied: {exc}") from exc


def _load_run_dirs(run_dirs_path: Path) -> dict[str, Path]:
    path = Path(run_dirs_path).resolve()
    raw = json.loads(path.read_bytes())
    mapping = raw["run_dirs"] if isinstance(raw, dict) and "run_dirs" in raw else raw
    if not isinstance(mapping, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()):
        raise ValueError("run_dirs JSON must map run_name strings to directory paths")
    return {name: (path.parent / target).resolve() for name, target in mapping.items()}


def evaluate_all(
    frozen_path: Path,
    unlock_path: Path,
    run_dirs: dict[str, Path],
    test_manifests: dict[str, Path],
    test_image_roots: dict[str, Path],
    *,
    prereg_path: Path | None = None,
    device: str = "cuda:0",
    num_workers: int = 4,
    student_factory=None,
) -> dict[str, dict]:
    """Run evaluate.evaluate_checkpoint(split='test') for every preregistered analysis_v1 checkpoint."""
    frozen, _ = authorize(frozen_path, unlock_path, prereg_path)
    reg = frozen["preregistration"]["record"]
    jobs_by_name = {j["train_config"]["run_name"]: j for j in reg["jobs"]}
    if set(run_dirs) != set(jobs_by_name):
        missing = sorted(set(jobs_by_name) - set(run_dirs))
        extra = sorted(set(run_dirs) - set(jobs_by_name))
        raise ValueError(f"run_dirs must match all preregistered jobs (missing={missing[:5]}, extra={extra[:5]})")

    results: dict[str, dict] = {}
    kwargs = {"student_factory": student_factory} if student_factory is not None else {}
    for run_name in sorted(jobs_by_name):
        job = jobs_by_name[run_name]
        ds = job["train_config"]["dataset"]
        run_dir = Path(run_dirs[run_name])
        ckpt = run_dir / fa.CHECKPOINT
        cfg = train.validate_config(run_dir / "config.json")
        results[run_name] = evaluate.evaluate_checkpoint(
            cfg,
            ckpt,
            "test",
            frozen_config_path=frozen_path,
            unlock_path=unlock_path,
            device=device,
            num_workers=num_workers,
            preregistration=prereg_path,
            test_manifest=test_manifests.get(ds),
            test_image_root=test_image_roots.get(ds),
            **kwargs,
        )
    return results


def _load_authorized_test_prediction(
    run_dir: Path,
    *,
    run_name: str,
    dataset: str,
    frozen_digest: str,
    prereg_digest: str,
    expected_ckpt_sha256: str,
    expected_test_ids_sha256: str,
) -> tuple[stats.Predictions, dict]:
    metrics_path = run_dir / "test_metrics_selected.json"
    pred_path = run_dir / "test_predictions_selected.npz"
    if not metrics_path.is_file() or not pred_path.is_file():
        raise ValueError(f"missing test outputs for preregistered run {run_name} in {run_dir}")
    metrics = json.loads(metrics_path.read_bytes())
    if metrics.get("frozen_config_sha256") != frozen_digest:
        raise ValueError(f"{run_name}: test_metrics_selected.json frozen_config_sha256 mismatch")
    if metrics.get("preregistration_sha256") != prereg_digest:
        raise ValueError(f"{run_name}: test_metrics_selected.json preregistration_sha256 mismatch")
    if metrics.get("checkpoint_sha256") != expected_ckpt_sha256:
        raise ValueError(f"{run_name}: test_metrics_selected.json checkpoint_sha256 mismatch")
    pred = stats.load_predictions(pred_path)
    if (pred.image_ids.ndim != 1 or pred.labels.shape != pred.image_ids.shape
            or pred.probs.ndim != 2 or len(pred.probs) != len(pred.image_ids)):
        raise ValueError(f"{run_name}: invalid test prediction array shapes")
    actual_ids_digest = freeze.test_ids_sha256(pred.image_ids.tolist())
    if actual_ids_digest != expected_test_ids_sha256:
        raise ValueError(f"{run_name}: test prediction image_ids digest does not match frozen {dataset} test set")
    return pred, metrics


def _interval_for_confidence(draws: np.ndarray, confidence: float) -> list[float]:
    low, high = stats.percentile_interval(draws, family_size=1, alpha=1.0 - confidence)
    return [low, high]


def _seed_map(run_names: list[str], jobs_by_name: dict[str, dict], preds: dict[str, stats.Predictions]) -> dict[int, stats.Predictions]:
    return {jobs_by_name[name]["train_config"]["seed"]: preds[name] for name in run_names}


def confirm(
    frozen_path: Path,
    unlock_path: Path,
    run_dirs: dict[str, Path],
    *,
    prereg_path: Path | None = None,
    n_boot: int | None = None,
) -> dict:
    """Audit all authorized test outputs, run paired stratified bootstrap per contrast, and apply decision rules."""
    frozen, frozen_digest = authorize(frozen_path, unlock_path, prereg_path)
    prereg_digest = frozen["preregistration"]["sha256"]
    reg = frozen["preregistration"]["record"]
    jobs_by_name = {j["train_config"]["run_name"]: j for j in reg["jobs"]}
    ckpt_sha_by_name = {e["run_name"]: e["checkpoint_sha256"] for e in frozen["test_checkpoints"]}
    if set(run_dirs) != set(jobs_by_name):
        missing = sorted(set(jobs_by_name) - set(run_dirs))
        extra = sorted(set(run_dirs) - set(jobs_by_name))
        raise ValueError(f"run_dirs must match all preregistered jobs (missing={missing[:5]}, extra={extra[:5]})")

    preds: dict[str, stats.Predictions] = {}
    job_rows: list[dict] = []
    for run_name in sorted(jobs_by_name):
        job = jobs_by_name[run_name]
        cfg = job["train_config"]
        ds = cfg["dataset"]
        pred, metrics = _load_authorized_test_prediction(
            Path(run_dirs[run_name]),
            run_name=run_name,
            dataset=ds,
            frozen_digest=frozen_digest,
            prereg_digest=prereg_digest,
            expected_ckpt_sha256=ckpt_sha_by_name[run_name],
            expected_test_ids_sha256=reg["datasets"][ds]["test_ids_sha256"],
        )
        preds[run_name] = pred
        job_rows.append({
            "run_name": run_name,
            "group": job["group"],
            "arm": job["arm"],
            "dataset": ds,
            "seed": cfg["seed"],
            "selection_source": job["selection_source"],
            "macro_recall_pct": float(metrics["macro_recall"]) * 100.0,
            "accuracy_pct": float(metrics["accuracy"]) * 100.0,
            "nll": float(metrics["nll"]),
            "checkpoint_sha256": ckpt_sha_by_name[run_name],
        })

    stat_cfg = reg["statistics"]
    draws_n = stat_cfg["n_boot"] if n_boot is None else int(n_boot)
    rng_seed = stat_cfg["rng_seed"]
    ds_seeds = dataset_rng_seeds(rng_seed)

    # Group bootstrap workloads by (dataset, seed_tuple) so all contrasts on the same dataset and
    # seed set share one class-stratified image + paired-seed resampling stream.
    grouped_arms: dict[tuple[str, tuple[int, ...]], dict[str, dict[int, stats.Predictions]]] = defaultdict(dict)
    grouped_pairs: dict[tuple[str, tuple[int, ...]], list[tuple[str, str]]] = defaultdict(list)

    def _register_pair(ds: str, a_runs: list[str], b_runs: list[str]) -> tuple[tuple[str, tuple[int, ...]], tuple[str, str]]:
        a_map = _seed_map(a_runs, jobs_by_name, preds)
        b_map = _seed_map(b_runs, jobs_by_name, preds)
        seed_tuple = tuple(sorted(a_map))
        key = (ds, seed_tuple)
        a_id = "|".join(sorted(a_runs))
        b_id = "|".join(sorted(b_runs))
        grouped_arms[key][a_id] = a_map
        grouped_arms[key][b_id] = b_map
        pair = (a_id, b_id)
        if pair not in grouped_pairs[key]:
            grouped_pairs[key].append(pair)
        return key, pair

    contrast_refs = []
    for contrast in reg["contrasts"]:
        if contrast["tier"] == "interaction":
            ac_key, ac_pair = _register_pair("aircraft", contrast["aircraft_a_runs"], contrast["aircraft_b_runs"])
            cb_key, cb_pair = _register_pair("cub", contrast["cub_a_runs"], contrast["cub_b_runs"])
            contrast_refs.append((contrast, ("interaction", ac_key, ac_pair, cb_key, cb_pair)))
        else:
            ds_key, ds_pair = _register_pair(contrast["dataset"], contrast["a_runs"], contrast["b_runs"])
            contrast_refs.append((contrast, ("single", ds_key, ds_pair)))

    aligned_by_key: dict[tuple[str, tuple[int, ...]], stats.Dataset] = {}
    boot_by_key: dict[tuple[str, tuple[int, ...]], dict] = {}
    for key, arms in grouped_arms.items():
        ds, seed_tuple = key
        data = stats.align(arms, n_seeds=len(seed_tuple))
        aligned_by_key[key] = data
        boot_by_key[key] = stats.bootstrap(data, grouped_pairs[key], n_boot=draws_n, rng_seed=ds_seeds[ds])

    contrast_results: list[dict] = []
    for contrast, ref in contrast_refs:
        conf = float(contrast["confidence"])
        if ref[0] == "single":
            _, key, pair = ref
            data = aligned_by_key[key]
            macro, per_seed = stats._paired_seed_differences(data, *pair)
            mean_exact = sum(macro, Fraction(0)) / len(macro)
            mean_pp = float(mean_exact)
            full_draws = boot_by_key[key][pair]["seeds_resampled"]
            fixed_draws = boot_by_key[key][pair]["fixed_models"]
            interval_pp = _interval_for_confidence(full_draws, conf)
            fixed_interval_pp = _interval_for_confidence(fixed_draws, conf)
            verdict = fa.interpret_contrast(contrast, mean_pp, interval_pp[0], interval_pp[1])
            flips = summarize_flips(data, *pair)
            contrast_results.append({
                "name": contrast["name"],
                "pillar": contrast["pillar"],
                "tier": contrast["tier"],
                "dataset": contrast["dataset"],
                "expected_direction": contrast["expected_direction"],
                "confidence": conf,
                "min_effect_pp": contrast["min_effect_pp"],
                "mean_pp": mean_pp,
                "mean_pp_exact": str(mean_exact),
                "positive_seeds": sum(x > 0 for x in macro),
                "n_seeds": len(macro),
                "interval_pp": interval_pp,
                "fixed_models_interval_pp": fixed_interval_pp,
                "verdict": verdict,
                "verdict_zh": _VERDICT_ZH[verdict],
                "per_seed": per_seed,
                "flips": {
                    "unit": flips["unit"],
                    "wrong_to_correct_total": flips["wrong_to_correct_total"],
                    "correct_to_wrong_total": flips["correct_to_wrong_total"],
                    "net_total": flips["net_total"],
                },
            })
        else:
            _, ac_key, ac_pair, cb_key, cb_pair = ref
            ac_data, cb_data = aligned_by_key[ac_key], aligned_by_key[cb_key]
            ac_macro, ac_per = stats._paired_seed_differences(ac_data, *ac_pair)
            cb_macro, cb_per = stats._paired_seed_differences(cb_data, *cb_pair)
            diff_macro = [a - c for a, c in zip(ac_macro, cb_macro)]
            mean_exact = sum(diff_macro, Fraction(0)) / len(diff_macro)
            mean_pp = float(mean_exact)
            full_draws = boot_by_key[ac_key][ac_pair]["seeds_resampled"] - boot_by_key[cb_key][cb_pair]["seeds_resampled"]
            fixed_draws = boot_by_key[ac_key][ac_pair]["fixed_models"] - boot_by_key[cb_key][cb_pair]["fixed_models"]
            interval_pp = _interval_for_confidence(full_draws, conf)
            fixed_interval_pp = _interval_for_confidence(fixed_draws, conf)
            verdict = fa.interpret_contrast(contrast, mean_pp, interval_pp[0], interval_pp[1])
            contrast_results.append({
                "name": contrast["name"],
                "pillar": contrast["pillar"],
                "tier": contrast["tier"],
                "dataset": contrast["dataset"],
                "expected_direction": contrast["expected_direction"],
                "confidence": conf,
                "min_effect_pp": contrast["min_effect_pp"],
                "mean_pp": mean_pp,
                "mean_pp_exact": str(mean_exact),
                "positive_seeds": sum(x > 0 for x in diff_macro),
                "n_seeds": len(diff_macro),
                "interval_pp": interval_pp,
                "fixed_models_interval_pp": fixed_interval_pp,
                "verdict": verdict,
                "verdict_zh": _VERDICT_ZH[verdict],
                "per_seed": {
                    "seed_ids": ac_per["seed_ids"],
                    "macro_recall_pp": [float(v) for v in diff_macro],
                    "aircraft_macro_recall_pp": ac_per["macro_recall_pp"],
                    "cub_macro_recall_pp": cb_per["macro_recall_pp"],
                },
                "flips": None,
            })

    # Aggregate mean test metrics per (group, dataset, arm, selection_source).
    arm_groups: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for row in job_rows:
        arm_groups[(row["group"], row["dataset"], row["arm"], row["selection_source"])].append(row)
    arm_summary = [
        {
            "group": g,
            "dataset": ds,
            "arm": arm,
            "selection_source": sel,
            "n_seeds": len(rows),
            "macro_recall_pct": float(np.mean([r["macro_recall_pct"] for r in rows])),
            "accuracy_pct": float(np.mean([r["accuracy_pct"] for r in rows])),
            "nll": float(np.mean([r["nll"] for r in rows])),
        }
        for (g, ds, arm, sel), rows in sorted(arm_groups.items())
    ]

    return {
        "schema": REPORT_SCHEMA,
        "label": fa.LABEL,
        "split": "test",
        "frozen_config_sha256": frozen_digest,
        "preregistration_sha256": prereg_digest,
        "v4_inclusion": reg["v4_inclusion"],
        "statistics": {**stat_cfg, "n_boot_executed": draws_n, "dataset_rng_seeds": ds_seeds},
        "contrasts": contrast_results,
        "arm_summary": arm_summary,
        "jobs": job_rows,
    }


def render_markdown(report: dict) -> str:
    """Render a structured Markdown summary grouped by preregistered pillar."""
    lines = [
        "# Analysis Paper (analysis_v1) 官方测试集确认报告",
        "",
        f"- 冻结配置 SHA256：`{report['frozen_config_sha256']}`",
        f"- 预注册 SHA256：`{report['preregistration_sha256']}`",
        f"- Bootstrap 抽样次数：`{report['statistics']['n_boot_executed']}`，随机种子：`{report['statistics']['rng_seed']}`",
        f"- v4 纳入状态：`{report['v4_inclusion']['included']}`（{report['v4_inclusion']['note']}）",
        "",
    ]
    by_pillar: dict[str, list[dict]] = defaultdict(list)
    for item in report["contrasts"]:
        by_pillar[item["pillar"]].append(item)

    for pillar in fa.PILLARS:
        items = by_pillar.get(pillar)
        if not items:
            continue
        lines.extend([
            f"## {pillar}",
            "",
            "| 比较 | 层级 | 数据集 | 均差 pp | 正种子 | 置信度 | 区间 pp | 固定模型区间 pp | 判读 |",
            "|---|---|---|---:|---:|---:|---|---|---|",
        ])
        for item in items:
            lo, hi = item["interval_pp"]
            flo, fhi = item["fixed_models_interval_pp"]
            pct = f"{item['confidence'] * 100:.1f}%"
            lines.append(
                f"| {item['name']} | {item['tier']} | {item['dataset']} | {item['mean_pp']:+.4f} | "
                f"{item['positive_seeds']}/{item['n_seeds']} | {pct} | [{lo:+.4f}, {hi:+.4f}] | "
                f"[{flo:+.4f}, {fhi:+.4f}] | {item['verdict_zh']} ({item['verdict']}) |"
            )
        lines.append("")

    lines.extend([
        "## 各组臂测试集均值",
        "",
        "| 组别 | 数据集 | 实验臂 | 选轮口径 | 种子数 | 宏召回 (%) | Top-1 (%) | NLL |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ])
    for row in report["arm_summary"]:
        lines.append(
            f"| {row['group']} | {row['dataset']} | {row['arm']} | {row['selection_source']} | "
            f"{row['n_seeds']} | {row['macro_recall_pct']:.3f} | {row['accuracy_pct']:.3f} | {row['nll']:.6f} |"
        )
    lines.append("")
    return "\n".join(lines)


def _parse_kv_paths(items: list[str], flag: str) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for entry in items:
        key, sep, value = entry.partition("=")
        if not sep or key not in fa.DATASETS or not value.strip():
            raise ValueError(f"{flag} entries must use dataset=path with dataset in {fa.DATASETS}")
        out[key] = Path(value)
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("evaluate", help="run test inference for all frozen analysis_v1 checkpoints")
    p_eval.add_argument("--frozen", type=Path, required=True)
    p_eval.add_argument("--unlock", type=Path, required=True)
    p_eval.add_argument("--run-dirs", type=Path, required=True, help="JSON mapping run_name -> run directory")
    p_eval.add_argument("--preregistration", type=Path)
    p_eval.add_argument("--test-manifest", action="append", default=[], help="dataset=path (repeatable)")
    p_eval.add_argument("--test-image-root", action="append", default=[], help="dataset=path (repeatable)")
    p_eval.add_argument("--device", default="cuda:0")
    p_eval.add_argument("--num-workers", type=int, default=4)

    p_conf = sub.add_parser("confirm", help="compute bootstrap contrasts and write JSON + Markdown test report")
    p_conf.add_argument("--frozen", type=Path, required=True)
    p_conf.add_argument("--unlock", type=Path, required=True)
    p_conf.add_argument("--run-dirs", type=Path, required=True, help="JSON mapping run_name -> run directory")
    p_conf.add_argument("--preregistration", type=Path)
    p_conf.add_argument("--out-dir", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        run_dirs = _load_run_dirs(args.run_dirs)
        if args.command == "evaluate":
            manifests = _parse_kv_paths(args.test_manifest, "--test-manifest")
            roots = _parse_kv_paths(args.test_image_root, "--test-image-root")
            metrics = evaluate_all(
                args.frozen, args.unlock, run_dirs, manifests, roots,
                prereg_path=args.preregistration, device=args.device, num_workers=args.num_workers,
            )
            print(json.dumps({"evaluated": len(metrics)}, sort_keys=True))
            return 0
        report = confirm(args.frozen, args.unlock, run_dirs, prereg_path=args.preregistration)
        out_dir = args.out_dir.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        evaluate.write_json(out_dir / "analysis_test_report.json", report)
        with evaluate.atomic_output(out_dir / "REPORT.md") as stream:
            stream.write(render_markdown(report).encode("utf-8"))
        summary = {item["name"]: item["verdict"] for item in report["contrasts"]}
        print(json.dumps({"contrasts": len(report["contrasts"]), "verdicts": summary}, ensure_ascii=False, sort_keys=True))
        return 0
    except (PermissionError, OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
