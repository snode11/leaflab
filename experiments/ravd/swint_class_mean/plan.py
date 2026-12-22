"""Bind the two Swin-T comparison families to the archived raw selections."""
import argparse
import csv
import json
from pathlib import Path

from .. import train
from ..gcal_plan import check, read
from ..target_audit.references import EVIDENCE

HERE = Path(__file__).resolve().parent
WORK = Path("outputs/ravd/swint_class_mean")
FROZEN = Path("outputs/ravd/returns/20261211_Stage2_测试集正式结果/frozen.json")
DATASETS = ["cub", "aircraft"]
SEEDS = [101, 211, 307, 401, 503]
NEW = ["M", "Gc", "Rc", "Mc"]
FAMILIES = {"native": [["M", "G"], ["M", "R"]],
            "calibrated": [["Rc", "Gc"], ["Mc", "Gc"], ["Rc", "Mc"]]}
BASE = {"G": ("G_modern", "G_modern", "A"), "R": ("RegKL", "region_uniform", "region_uniform")}


def csv_rows(name):
    with (EVIDENCE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def extract():
    frozen = read(FROZEN)
    report = read(EVIDENCE / "inputs/stage2_report.json")["jobs"]
    models = csv_rows("models.csv")
    refs = {}
    ids = set()
    for d in DATASETS:
        refs[d] = {}
        for arm, (label, suffix, method) in BASE.items():
            runs = refs[d][arm] = {}
            for seed in SEEDS:
                name = f"w8_{d}_dinov2_swint_{suffix}_s{seed}"
                identity = dict(dataset=d, group="5a", arm=label, seed=seed)
                entries = []
                for source, rows in (("frozen", frozen["stage2"]), ("report", report), ("models", models)):
                    matches = [r for r in rows if r["run_name"] == name]
                    check(len(matches) == 1, f"{name} {source} run_name coverage")
                    row = matches[0]
                    for key, expected in identity.items():
                        check(str(row[key]) == str(expected), f"{name} {source} {key}")
                    entries.append(row)
                ref, job, model = entries
                for key, expected in dict(selection_source="raw", input_resolution=224,
                                          selected_epoch=ref["selected_epoch"]).items():
                    check(ref[key] == job[key] == expected, f"{name} {key}")
                check(ref["method"] == method and ref["views"] == ["raw"] and ref["checkpoint_name"] == "selected.pt"
                      and Path(ref["directory"]).name == name and 1 <= ref["selected_epoch"] <= 60,
                      f"{name} frozen raw selection")
                check(model["study"] == "stage2" and model["view"] == "raw" and model["selected_view"] == "1"
                      and model["model_id"] not in ids, f"{name} model_id or view")
                ids.add(model["model_id"])
                raw = job["test_states"]["raw"]
                check(raw["status"] == "available" and abs(float(model["mr_pct"]) - raw["macro_recall_pct"]) < 1e-10,
                      f"{name} raw MR")
                runs[str(seed)] = dict(run_name=name, directory=ref["directory"], epoch=ref["selected_epoch"],
                                       config_sha256=ref["config_sha256"], checkpoint_sha256=ref["checkpoint_sha256"],
                                       history_sha256=ref["history_sha256"], model_id=model["model_id"],
                                       mr_pct=raw["macro_recall_pct"], correct=raw["correct"], n_images=raw["n_images"])
    return dict(runs=refs, manifest_sha256={d: frozen["datasets"][d]["manifest_sha256"] for d in DATASETS})


def registration(refs):
    sources = read(HERE.parent / "local_audit/sources.json")
    targets = {}
    for d in DATASETS:
        src = sources[d]["Mc"]
        targets[d] = dict(control_targets_path=src["config"]["control_targets_path"],
                          control_sha256=src["inputs"]["control_targets_path"],
                          region_sha256=src["inputs"]["region_targets_path"])
    return dict(
        datasets=DATASETS, seeds=SEEDS, new_arms=NEW, families=FAMILIES, targets=targets,
        references_sha256=train._json_sha256(refs),
        arms=dict(G="Reuse W8 G_modern", R="Reuse W8 region_uniform",
                  M="R with region_uniform_class_mean and the same-class cross-fold mean broadcast to nine sites",
                  Gc="G with formal_cal", Rc="R with formal_cal", Mc="M with formal_cal and swint_class_mean_arm=Mc"),
        design="Swin-T, 224, modern_ft, 60 epochs. Inherit each archived dataset/seed configuration exactly "
               "except run identity and the specified intervention. Keep native coef_a without refitting.",
        selection="Earliest maximum raw validation macro recall. No BN recalibration. Require native R s101 "
                  "anchors to reproduce all 60 validation metrics, orders, initialization and selected epoch. "
                  "Exclude anchors from inference. Verify the published freeze and replay both archived R s101 "
                  "checkpoints before evaluating any new model.",
        disclosure="All existing test results were seen at design time. Report every direction and decision. "
                   "No added seeds, tuning, incomplete pairs or changes to the 95 stage2_core tests or decisions.",
        statistics=dict(root=20270612, draws=20000, alpha=.05,
                        sampling="SeedSequence.spawn in dataset order, one uint64 per child. Simultaneous paired "
                                 "five-seed and within-class image resampling with replacement. Share draws "
                                 "across both families within dataset.",
                        metric="Macro recall differences in percentage points. Per-seed differences, wins, losses "
                               "and ties. Linear percentile 95% and 90% intervals.",
                        testing="Two-sided p=(1+count(abs(draw-point)>=abs(point)))/20001 on the integer LCM grid. "
                                "Separate BH across datasets for native (4) and calibrated (6). Report BY and Holm. "
                                "At q<=0.05 use the sign of the mean, otherwise unresolved. No equivalence."),
        interpretation=[
            "Only positive Aircraft M-G extends the native global class-mean gain to Swin-T. Otherwise restrict "
            "this claim to MobileNetV3-L.",
            "Only negative CUB M-R supports the same per-image advantage over class mean on Swin-T.",
            "M-G includes the effect of an uncalibrated global target and cannot rule out calibration.",
            "Only positive Aircraft Mc-Gc extends the calibrated class-mean gain to Swin-T.",
            "Unresolved Rc-Mc means only that the comparison did not distinguish the targets. "
            "Report all other outcomes as observed without changing the rules."])


def load():
    refs, plan = read(HERE / "references.json"), read(HERE / "plan.json")
    check(train._json_sha256(plan) == train._json_sha256(registration(refs)), "registration drift")
    return refs, plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    refs = extract()
    for name, value in (("references", refs), ("plan", registration(refs))):
        path = HERE / f"{name}.json"
        data = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
        if args.check:
            check(path.read_bytes() == data, f"{name} drift")
        else:
            with path.open("xb") as f:
                f.write(data)
    print("20 references, 2 anchors, 40 paired runs, families of 4 and 6")


if __name__ == "__main__":
    main()
