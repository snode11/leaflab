"""Register Cars rules and recover reference identities from local evidence."""
import argparse
import json
from pathlib import Path

from .. import train
from ..gcal_plan import check, read
from ..swint_class_mean.plan import FROZEN, csv_rows
from ..swint_class_mean.evaluation import macro
from ..target_audit.references import EVIDENCE

HERE = Path(__file__).resolve().parent
WORK = Path("outputs/ravd/cars_calibrated")
RETURNS = FROZEN.parent.parent
STUDENTS = ["mnv3l", "swint"]
SEEDS = [101, 211, 307, 401, 503]
METHODS = {"Gc": "A", "Rc": "region_uniform", "Mc": "region_uniform_class_mean"}
PAIRS = [["Rc", "Gc"], ["Mc", "Gc"], ["Rc", "Mc"]]
PLAN = dict(
    dataset="cars", students=STUDENTS, seeds=SEEDS, arms=METHODS,
    design="30 runs. DINOv2-B/14 center crop, formal_cal for every arm. Divide formal logits by the "
           "held-out fold temperature. Use the sealed W8 Cars split, teacher and fixed targets. "
           "Gc has no regional loss. Rc uses aligned crops. Mc broadcasts same-class other-fold means "
           "to nine sites. Pair initialization, order and deterministic horizontal flips within student and seed.",
    recipe="W8 modern_ft, 60 epochs, earliest maximum validation macro recall. MNv3-L 352 inherits each "
           "native configuration and selects and evaluates the BN-recalibrated state. Swin-T 224 uses W8 "
           "ImageNet initialization, hyperparameters and raw selection without BN recalibration.",
    calibration="MNv3-L inherits the archived native region_uniform coefficient. For Swin-T use W8 "
                "single_training.calibrate once on raw G, seed 17, region_uniform, first eight full "
                "batches. Multiply the ratio of median encoder gradient norms by 0.25 exactly once. "
                "Require a finite positive coefficient shared by Rc and Mc for all five seeds.",
    checks="Before new training replay the archived Cars MNv3-L and CUB Swin-T native R s101 checkpoints. "
           "Require exact correct counts and absolute MR error below 1e-10 pp. Repeat both development jobs "
           "and match initialization, order, learning rates, all 60 validation metrics and selection. "
           "Exclude these checks from the family. Publish and verify a development-only freeze before "
           "testing any new model on all 8041 official images, selected state only.",
    failures="Log attempts. Retry OOM or interruptions unchanged. Retry nonfinite runs once unchanged. "
             "On recurrence finish other jobs and stop before inference. No substitutions, tuning or extensions.",
    statistics=dict(root=20270701, draws=20000, alpha=.05, pairs=PAIRS,
                    sampling="Pass the root directly to resample_counts. Resample paired seeds and images "
                             "within class with replacement, sharing one draw across both students and all arms.",
                    metric="Macro recall in percent. Differences in pp, seed differences, wins, losses, ties. "
                           "Linear percentile 95% and 90% intervals.",
                    testing="Integer LCM grid, p=(1+count(abs(draw-point)>=abs(point)))/20001. "
                            "One independent BH family of six Cars tests. Also report BY and Holm."),
    interpretation="Both Rc-Gc and Rc-Mc must be positive with BH q<=0.05 to support local detail. "
                   "Report all directions and the count across six groups using the existing four decisions. "
                   "Unresolved means 未能分辨. No equivalence or between-student tests.",
    disclosure="設計時已看過 Cars 上 MNv3-L 的未校準測試結果，以及 CUB、Aircraft 的全部結果。既有檢驗族和判決保持不變。",
    pending_server=["待伺服器核對：歸檔配置、記錄、歷史、權重、資料、教師、折、溫度、目標表及檔案摘要",
                    "待伺服器核對：MNv3-L 標定檔與 Swin-T 共用 λ 的實測值、批次和來源",
                    "待伺服器核對：兩個開發重跑、官方重放、正式配對、選輪和凍結核驗"])


def native(refs, dataset, arm, seed):
    """Reconstruct a W8 template only when it matches that run's frozen configuration."""
    base = dict(refs["templates"][dataset], seed=seed)
    if dataset == "cars":
        suffix = "G_modern" if arm == "Gc" else METHODS[arm]
        base.update(run_name=f"w8_cars_dinov2_mnv3l_{suffix}_s{seed}", method=METHODS[arm])
        if arm != "Mc":
            del base["control_targets_path"]
        if arm == "Gc":
            del base["region_targets_path"], base["gradient_scale_path"]
            base.update(coef_a=0, method_params={"kd_weight": .25})
    else:
        check((dataset, arm, seed) == ("cub", "Rc", 101), "unregistered anchor")
    row = refs["runs"][base["run_name"]]
    check(train.config_sha256(base) == row["config_sha256"] and
          str(Path(base["output_dir"]) / base["run_name"]) == row["directory"], base["run_name"])
    return base


def prior_decisions():
    def family(name, key):
        return read(EVIDENCE / f"inputs/{name}_report.json")["families"][key]

    nine, audit = family("nine", "B"), family("audit", "calibrated_mean")
    swin = family("swint_class_mean", "calibrated")
    groups = {}
    for dataset in ("cub", "aircraft"):
        for student in STUDENTS:
            if student == "mnv3l":
                a, = [r for r in nine if r["dataset"] == dataset and (r["left"], r["right"]) == ("Rcal", "Gcal")]
                b, = [r for r in audit if r["dataset"] == dataset and r["name"] == "Rc00-Mc"]
            else:
                a, b = [next(r for r in swin if (r["dataset"], r["left"], r["right"]) == (dataset, "Rc", right))
                        for right in ("Gc", "Mc")]
            for row in (a, b):
                check((row["decision"] == "positive") == (row["mean_pp"] > 0 and row["q"] <= .05), "prior decision")
            groups[f"{dataset}_{student}"] = a["decision"] == b["decision"] == "positive"
    return groups


def extract():
    from analysis.ravd_replay import w8_swint_jobs as w8
    from .checks import history_summary

    frozen = read(FROZEN)
    summary = read(RETURNS / "W8_Cars_开发集/validation_summary.json")
    cars = RETURNS / "20261216_区域损失训练记录/runs"
    cub = RETURNS / "20261222_SwinT参照核查"
    folders = {"cars": cars / "w8_cars_dinov2_mnv3l_region_uniform_class_mean_s101",
               "cub": cub / "w8_cub_dinov2_swint_region_uniform_s101"}
    refs = dict(templates={d: read(p / "config.json") for d, p in folders.items()},
                inputs={d: read(p / "run_record.json")["input_sha256"] for d, p in folders.items()},
                runs={}, official={}, prior=prior_decisions())
    sample = read(RETURNS / "20261212_类别先验置换对照/configs/prior_cars_class_mean_anchor_s101.json")
    m = refs["templates"]["cars"]
    check(m == dict(sample, run_name=m["run_name"], output_dir=m["output_dir"])
          and m["coef_a"] == 0.621861392856735, "Cars class mean sample or coefficient")
    check(refs["inputs"]["cub"]["pretrained_state_path"] == w8.IMAGENET1K_SHA256, "Swin-T ImageNet weights")
    for dataset in ("cars", "cub"):
        for arm in (METHODS if dataset == "cars" else ["Rc"]):
            for seed in (SEEDS if dataset == "cars" else [101]):
                group, view = ("5b", "recal") if dataset == "cars" else ("5a", "raw")
                label = {"Gc": "G_modern", "Rc": "RegKL", "Mc": "ClassMean"}[arm]
                row, = [r for r in frozen["stage2"] if (r["dataset"], r["group"], r["arm"], r["seed"])
                        == (dataset, group, label, seed)]
                name = row["run_name"]
                check(row["views"] == [view] and row["selection_source"] == view and row["method"] == METHODS[arm]
                      and row["checkpoint_name"] == "selected.pt", name)
                ref = refs["runs"][name] = {k: row[k] for k in
                    ("directory", "config_sha256", "history_sha256", "checkpoint_sha256", "selected_epoch")}
                c = train.validate_config(native(refs, dataset, arm, seed))
                if dataset == "cars":
                    entry = summary["arms"]["G_modern" if arm == "Gc" else METHODS[arm]]["by_seed"][str(seed)]
                    check(entry["run_name"] == name and entry["selected_epoch"] == row["selected_epoch"], name)
                if arm == "Gc":
                    continue
                path = (cars if dataset == "cars" else cub) / name
                rec = read(path / "run_record.json")
                info = history_summary(read(path / "history.json"), c)
                inputs = dict(refs["inputs"][dataset])
                if dataset == "cars" and arm == "Rc":
                    del inputs["control_targets_path"]
                check(read(path / "config.json") == c and rec["config_sha256"] == ref["config_sha256"]
                      and train.file_sha256(path / "history.json") == ref["history_sha256"]
                      and rec["status"] == "completed" and rec["input_sha256"] == inputs
                      and info["epoch"] == rec["selected_epoch"] == row["selected_epoch"], name)
                ref.update(initial=rec["initial_state_sha256"], order=info["order"])
    for seed in SEEDS:
        r, m = [refs["runs"][native(refs, "cars", a, seed)["run_name"]] for a in ("Rc", "Mc")]
        check((r["initial"], r["order"]) == (m["initial"], m["order"]), "Cars pairing")
    check_replay_refs(refs, frozen, read(cub / "official.json"))
    return refs


def check_replay_refs(refs, frozen, official):
    report = read(EVIDENCE / "inputs/stage2_report.json")["jobs"]
    models, images, outcomes = (csv_rows(k + ".csv") for k in ("models", "images", "correctness"))
    for d, expected in (("cars", 87.6722785747956), ("cub", 85.59530310332212)):
        source = frozen["datasets"][d]
        c = native(refs, d, "Rc", 101)
        name, view = c["run_name"], c["selection_source"]
        model, = [m for m in models if m["run_name"] == name and m["selected_view"] == "1"]
        job, = [j for j in report if j["run_name"] == name]
        state = job["test_states"][view]
        bits, = [r["correct_bits"] for r in outcomes if r["model_id"] == model["model_id"]]
        photos = [r for r in images if r["dataset"] == d]
        labels = [int(r["class_index"]) for r in photos]
        check([int(r["image_id"]) for r in photos] == list(range(len(labels)))
              and model["view"] == job["selection_source"] == view and job["dataset"] == model["dataset"] == d
              and state["n_images"] == len(labels) == source["counts"]["test"]
              and bits.count("1") == state["correct"] and float(model["mr_pct"]) == state["macro_recall_pct"] == expected
              and abs(float(macro(labels, bits) * 100) - expected) < 1e-10, name + " official reference")
        check(source["manifest"] == official[d]["manifest"] and source["image_root"] == official[d]["images"]
              and source["development_sha256"] == refs["inputs"][d]["manifest_path"], d + " manifest")
        refs["official"][d] = dict(manifest=source["manifest"], images=source["image_root"],
                                   manifest_sha256=source["manifest_sha256"], labels_sha256=train._json_sha256(labels),
                                   n_images=len(labels), classes=source["classes"], mr_pct=expected, correct=state["correct"])


def load():
    check(read(HERE / "plan.json") == PLAN, "Cars registration drift")
    return read(HERE / "references.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, value in (("plan", PLAN), ("references", extract())):
        data = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        path = HERE / f"{name}.json"
        if args.check:
            check(path.read_bytes() == data, name + " drift")
        else:
            with path.open("xb") as f:
                f.write(data)
    print("15 Cars + 1 CUB identities, 11 archived histories, 2 replay references, 4 prior decisions checked")


if __name__ == "__main__":
    main()
