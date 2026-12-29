"""Register CUB crop-replay class-mean rules and bind archived identities from local returns."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import median

from .. import train
from ..data.dataset import file_sha256
from ..gcal_plan import check, read
from ..swint_class_mean.evaluation import macro
from ..swint_class_mean.plan import FROZEN, HERE as SWINT_HERE, csv_rows
from ..target_audit.references import EVIDENCE, order_digest

HERE = Path(__file__).resolve().parent
WORK = Path("outputs/ravd/replay_class_mean")
RETURNS = FROZEN.parent.parent
DATASET = "cub"
STUDENTS = ["swint", "mnv3l"]
BACKBONES = {"swint": "swin_t", "mnv3l": "mobilenet_v3_large"}
SEEDS = [101, 211, 307, 401, 503]
NEW_ARMS = ["RepR", "RepM"]
REF_ARMS = ["Gc", "Rc", "Mc"]
ARMS = [*REF_ARMS, *NEW_ARMS]
COEF_A = {"swint": 1.3766740250254823, "mnv3l": 0.4243114729451185}
RESOLUTIONS = {"swint": 224, "mnv3l": 352}
VIEWS = {"swint": "raw", "mnv3l": "recal"}
CONTROL_TARGETS_PATH = "/home/ET/chenhan/fyp-ravd/run/supp-w2-w5-20261209/w3/targets/cub_crop_class_mean.npz"
MNV3L_ARCHIVE_ROOT = "/home/ET/chenhan/fyp-ravd/releases/7398375-e4-bn-auto-FgfTy6Yr/work/runs"

FAMILIES = {
    "primary": {
        "RepR-Gc": {"RepR": 1, "Gc": -1},
        "RepR-RepM": {"RepR": 1, "RepM": -1},
        "RepM-Gc": {"RepM": 1, "Gc": -1},
    },
    "secondary": {
        "RepR-Rc": {"RepR": 1, "Rc": -1},
        "(RepR-RepM)-(Rc-Mc)": {"RepR": 1, "RepM": -1, "Rc": -1, "Mc": 1},
    },
}

PLAN = dict(
    dataset=DATASET,
    teacher="DINOv2-B/14",
    students=STUDENTS,
    seeds=SEEDS,
    new_arms=dict(
        RepR="crop_replay with nine aligned crop targets from the same image and formal_cal global target.",
        RepM="Identical to RepR except the nine crop targets are replaced by same-class cross-fold means "
             "broadcast to all nine sites.",
    ),
    reference_arms=dict(
        swint=dict(
            Gc="experiments/ravd/swint_class_mean Gc (swint_class_mean_cub_Gc_s*)",
            Rc="experiments/ravd/swint_class_mean Rc (swint_class_mean_cub_Rc_s*)",
            Mc="experiments/ravd/swint_class_mean Mc (swint_class_mean_cub_Mc_s*)",
        ),
        mnv3l=dict(
            Gc="experiments/ravd/gcal Gcal (gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s*)",
            Rc="experiments/ravd/nine Rcal (nine_cub_Rcal_s*)",
            Mc="experiments/ravd/target_audit Mc (audit_cub_Mc_s*)",
        ),
    ),
    settings=dict(
        swint=dict(
            archive_prefix="w8_cub_dinov2_swint_crop_replay_s",
            input_resolution=224,
            coef_a=COEF_A["swint"],
            selection_source="raw",
            val_bn_recal=False,
            crop_bn_mode="frozen",
            recipe="modern_ft",
            epochs=60,
        ),
        mnv3l=dict(
            archive_prefix="bnfix_val_recal_cub_dinov2_mnv3l_crop_replay_s",
            input_resolution=352,
            coef_a=COEF_A["mnv3l"],
            selection_source="recal",
            val_bn_recal=True,
            crop_bn_mode="frozen",
            recipe="modern_ft",
            epochs=60,
        ),
    ),
    control_targets_path=CONTROL_TARGETS_PATH,
    design="20 new runs on CUB (2 arms x 2 students x 5 seeds) with frozen DINOv2-B/14 center-crop teacher "
           "and formal_cal global target (formal logits divided by held-out fold temperature). Reuse 30 "
           "archived reference runs without retraining. Derive each new configuration from the same-seed "
           "archived crop_replay configuration, changing only run identity, formal_cal global target, "
           "class-mean target on RepM and the replay_class_mean_arm registration field. Schedule Swin-T "
           "before MNv3-L in one unified GPU pool queue without an intermediate barrier.",
    recipe="modern_ft, 60 epochs, earliest maximum validation macro recall, crop_bn_mode=frozen. Swin-T uses "
           "224 input and raw selection/inference without BN recalibration. MNv3-L uses 352 input and "
           "BN-recalibrated selection/inference.",
    calibration="RepR and RepM share coef_a from each student's native crop_replay calibration file without "
                "refitting or substituting region_uniform scales. Reuse CUB control_targets_path from "
                "swint_class_mean/plan.json without building a new table.",
    checks="prepare checks archived configs, records, histories, checkpoints, calibrations, target tables, "
           "folds and temperatures in one pass. check replays both students' archived crop_replay s101 "
           "checkpoints on official CUB (exact correct count and absolute MR error < 1e-10 pp) and reruns "
           "epoch 1 of both archived s101 configurations to match initialization, sample order, steps, "
           "learning rates, training losses and validation metrics (explaining and skipping any field absent "
           "from an archive). train audits paired initialization and sample order across RepR, RepM and Gc "
           "and verifies RepR and RepM differ only in targets. Freeze all 20 verified selections together "
           "before any official test inference on new models.",
    failures="Log all attempts. Retry OOM or interruptions unchanged. Retry nonfinite runs at most once "
             "unchanged; if nonfinite recurs, finish remaining jobs and stop before freeze. No seed changes, "
             "hyperparameter tuning or deletion of incomplete pairs.",
    statistics=dict(
        root=20270815,
        draws=20000,
        alpha=0.05,
        families=FAMILIES,
        sampling="Pass root directly to single_stats.resample_counts. Simultaneously resample paired seeds "
                 "and images within class with replacement, sharing one draw across both students, all arms "
                 "and both families.",
        metric="Official CUB test macro recall differences in percentage points (pp). Report per-seed "
               "differences, wins, losses, ties, mean difference, and linear percentile 95% and 90% intervals.",
        testing="Exact integer LCM grid, two-sided p=(1+count(abs(draw-point)>=abs(point)))/20001. "
                "Separate BH within primary (6) and secondary (4); also report BY and Holm.",
    ),
    interpretation=[
        "Judge each student separately at BH q <= 0.05.",
        "Both RepR-Gc and RepR-RepM positive: the student passes both tests under crop inputs, so the "
        "existing single-pass claim must be restricted to single whole-image inputs.",
        "Only when the interaction (RepR-RepM)-(Rc-Mc) is also positive may crop inputs be said to amplify "
        "the aligned-over-class-mean advantage.",
        "RepM-Gc positive while RepR-RepM does not reach the positive threshold: class-mean targets also "
        "yield a gain under crop inputs. If RepR-RepM is unresolved, state only that no difference was "
        "resolved, never equivalence.",
        "Report any other combination as observed without adding post-hoc rules.",
    ],
    limitations="RepR-Gc includes the effect of adding nine crop inputs; only RepR-RepM compares target "
                "content under identical inputs.",
    disclosure="設計時已看過所有既有測試結果，包括未校準 crop_replay 在 CUB 上的結果。既有檢驗族與判決不變。",
    pending_server=[
        "待伺服器核對：Swin-T 與 MNv3-L 歸檔 crop_replay 原檔、檢查點、Swin-T 原生 crop_replay 標定檔及完整開發資料集",
        "待伺服器核對：兩個學生種子 101 檢查點官方重放與第 1 輪開發重跑核驗",
        "待伺服器核對：20 次正式訓練配對、選輪、凍結提交核驗與測試推論",
    ],
)


def native_name(student: str, seed: int) -> str:
    check(student in STUDENTS and type(seed) is int and seed in SEEDS, "unregistered student or seed")
    prefix = PLAN["settings"][student]["archive_prefix"]
    return f"{prefix}{seed}"


def native(refs: dict, student: str, seed: int) -> dict:
    """Reconstruct the archived crop_replay configuration and verify its frozen digest."""
    name = native_name(student, seed)
    base = dict(refs["templates"][student], seed=seed, run_name=name)
    row = refs["runs"][name]
    check(train.config_sha256(base) == row["config_sha256"], name + " config_sha256")
    if student == "swint":
        check(str(Path(base["output_dir"]) / name) == row["directory"], name + " directory")
    return base


def _reconstruct_swint_crop_replay(region_cfg: dict, seed: int) -> dict:
    c = dict(region_cfg)
    check(c["dataset"] == DATASET and c["seed"] == seed and c["method"] == "region_uniform",
          "expected CUB Swin-T region_uniform template")
    scale = c["gradient_scale_path"]
    check("region_uniform" in Path(scale).name, "unexpected Swin-T gradient_scale_path")
    c.update(
        run_name=native_name("swint", seed),
        method="crop_replay",
        coef_a=COEF_A["swint"],
        crop_bn_mode="frozen",
        gradient_scale_path=str(Path(scale).with_name(Path(scale).name.replace("region_uniform", "crop_replay"))),
    )
    return train.validate_config(c)


def _check_reference_outcomes(labels: list[int]) -> dict:
    models = [r for r in csv_rows("models.csv") if r["selected_view"] == "1"]
    corr = {r["model_id"]: r["correct_bits"] for r in csv_rows("correctness.csv")}
    gcal_rep = read(EVIDENCE / "inputs/gcal_report.json")["datasets"]["cub"]["absolute_mr_percent"]["Gc"]["per_seed"]
    nine_rep = read(EVIDENCE / "inputs/nine_report.json")["datasets"]["cub"]["absolute_mr_percent"]
    audit_rep = read(EVIDENCE / "inputs/audit_report.json")["datasets"]["cub"]["absolute_mr_percent"]["Mc"]
    sw_rep = [r for r in read(EVIDENCE / "inputs/swint_class_mean_report.json")["families"]["calibrated"]
              if r["dataset"] == "cub"]
    audit_cub = read(EVIDENCE / "inputs/audit_outcomes.json")["datasets"]["cub"]
    sw_cub = read(EVIDENCE / "inputs/swint_class_mean_outcomes.json")["datasets"]["cub"]
    check(audit_cub["labels"] == labels and sw_cub["labels"] == labels, "reference outcome label order")

    sw_fr = read(SWINT_HERE / "frozen.json")["runs"]
    gcal_fr = read(HERE.parent / "gcal/frozen.json")["pairs"]
    nine_fr = read(HERE.parent / "nine/frozen.json")["runs"]
    audit_fr = read(HERE.parent / "target_audit/frozen.json")["runs"]

    summary = {"swint": {}, "mnv3l": {}}
    sw_scores = {}
    for arm in REF_ARMS:
        summary["swint"][arm] = {}
        sw_scores[arm] = []
        for seed in SEEDS:
            out_row, = [r for r in sw_cub["selections"] if r["arm"] == arm and r["seed"] == seed]
            fr_row, = [r for r in sw_fr if (r["dataset"], r["arm"], r["seed"]) == ("cub", arm, seed)]
            mr = macro(labels, out_row["bits"])
            check(float(mr) == out_row["mr"] and out_row["epoch"] == fr_row["epoch"], f"swint {arm} s{seed}")
            mr_pct = float(mr * 100)
            sw_scores[arm].append(mr_pct)
            summary["swint"][arm][str(seed)] = dict(run_name=fr_row["run_name"], epoch=out_row["epoch"], mr_pct=mr_pct)
    for row in sw_rep:
        diffs = [a - b for a, b in zip(sw_scores[row["left"]], sw_scores[row["right"]], strict=True)]
        check(all(abs(x - y) < 1e-10 for x, y in zip(diffs, row["per_seed_pp"], strict=True)),
              f"swint report {row['left']}-{row['right']}")

    for arm in REF_ARMS:
        summary["mnv3l"][arm] = {}
    for i, seed in enumerate(SEEDS):
        for arm, prefix, fr_rows, rep_vals in (
            ("Gc", "gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s", gcal_fr, gcal_rep),
            ("Rc", "nine_cub_Rcal_s", nine_fr, nine_rep["Rcal"]["per_seed"]),
        ):
            name = f"{prefix}{seed}"
            m, = [r for r in models if r["run_name"] == name]
            fr_row, = [r for r in fr_rows if r["run_name"] == name]
            bits = corr[m["model_id"]]
            mr_pct = float(macro(labels, bits) * 100)
            check(m["dataset"] == "cub" and m["view"] == "recal" and int(m["seed"]) == seed
                  and abs(mr_pct - float(m["mr_pct"])) < 1e-10 and abs(mr_pct - rep_vals[i]) < 1e-10,
                  name + " report MR")
            if arm == "Gc":
                check(abs(mr_pct - nine_rep["Gcal"]["per_seed"][i]) < 1e-10, name + " nine Gcal MR")
            summary["mnv3l"][arm][str(seed)] = dict(run_name=name, model_id=m["model_id"],
                                                    epoch=fr_row["epoch"], mr_pct=mr_pct)
        mc_name = f"audit_cub_Mc_s{seed}"
        mc_out, = [r for r in audit_cub["selections"] if r["arm"] == "Mc" and r["seed"] == seed]
        mc_fr, = [r for r in audit_fr if r["run_name"] == mc_name]
        mr = macro(labels, mc_out["bits"])
        mr_pct = float(mr * 100)
        check(float(mr) == mc_out["mr"] and mc_out["epoch"] == mc_fr["epoch"]
              and abs(mr_pct - audit_rep[i]) < 1e-10, mc_name + " report MR")
        summary["mnv3l"]["Mc"][str(seed)] = dict(run_name=mc_name, epoch=mc_out["epoch"], mr_pct=mr_pct)
    return summary


def extract() -> dict:
    from analysis.ravd_replay import w8_swint_jobs as w8
    from .checks import epoch1_summary, history_summary

    swint_plan = read(SWINT_HERE / "plan.json")
    cub_targets = swint_plan["targets"]["cub"]
    check(cub_targets["control_targets_path"] == CONTROL_TARGETS_PATH, "CUB control_targets_path drift")

    stage2 = read(FROZEN)
    w8_val = read(RETURNS / "W8_SwinT_开发集/validation_summary.json")["datasets"]["cub"]["arms"]["crop_replay"]["by_seed"]
    swint_check_dir = RETURNS / "20261222_SwinT参照核查"
    swint_frozen = read(SWINT_HERE / "frozen.json")["runs"]

    mnv_dir = RETURNS / "20261208_E4_BN修正重跑"
    av1 = {r["run_name"]: r for r in read(RETURNS / "20261209_analysis_v1_测试集正式结果/frozen_analysis_v1.json")["test_checkpoints"]}
    gcal_fr = {r["seed"]: r for r in read(HERE.parent / "gcal/frozen.json")["pairs"] if r["dataset"] == "cub"}
    gcal_verified = RETURNS.parent / "gcal/verified/runs"
    mnv_cal_file = RETURNS / "20261207_版本C_E3_E4/calibrations/cub_e4_crop_replay.json"
    mnv_cal = read(mnv_cal_file)
    ratio = w8._check_positive_calibration(mnv_cal, expected_method="crop_replay", batch_size=12, label=str(mnv_cal_file))
    g_norms, a_norms = mnv_cal["global_norms"], mnv_cal["auxiliary_norms"]
    check(len(g_norms) == len(a_norms) == 8 and all(math.isfinite(x) and x > 0 for x in g_norms + a_norms)
          and ratio == median(g_norms) / median(a_norms) and 0.25 * ratio == COEF_A["mnv3l"],
          "MNv3-L crop_replay calibration")

    swint_templates = {s: _reconstruct_swint_crop_replay(
        read(swint_check_dir / f"w8_cub_dinov2_swint_region_uniform_s{s}/config.json"), s) for s in SEEDS}
    mnv_templates = {s: train.validate_config(
        mnv_dir / f"configs/{native_name('mnv3l', s)}.json") for s in SEEDS}
    for s in SEEDS:
        check(swint_templates[s] == dict(swint_templates[101], seed=s, run_name=native_name("swint", s)),
              f"Swin-T s{s} template uniformity")
        check(mnv_templates[s] == dict(mnv_templates[101], seed=s, run_name=native_name("mnv3l", s)),
              f"MNv3-L s{s} template uniformity")
        check(mnv_templates[s]["coef_a"] == COEF_A["mnv3l"] and mnv_templates[s]["crop_bn_mode"] == "frozen"
              and mnv_templates[s]["input_resolution"] == 352 and mnv_templates[s]["val_bn_recal"] is True
              and mnv_templates[s]["selection_source"] == "recal", f"MNv3-L s{s} settings")

    swint_inputs = dict(read(swint_check_dir / "w8_cub_dinov2_swint_region_uniform_s101/run_record.json")["input_sha256"],
                        gradient_scale_path=None)
    check(swint_inputs["pretrained_state_path"] == w8.IMAGENET1K_SHA256
          and swint_inputs["region_targets_path"] == cub_targets["region_sha256"], "Swin-T input digests")
    mnv_inputs = read(mnv_dir / f"runs/{native_name('mnv3l', 101)}/run_record.json")["input_sha256"]
    check(mnv_inputs["gradient_scale_path"] == file_sha256(mnv_cal_file)
          and mnv_inputs["region_targets_path"] == cub_targets["region_sha256"], "MNv3-L input digests")
    for k in ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
              "teacher_global_cache_sidecar", "teacher_view_cache_sidecar", "region_targets_path"):
        check(swint_inputs[k] == mnv_inputs[k], f"shared CUB input digest {k}")

    refs = dict(
        targets=cub_targets,
        templates={"swint": swint_templates[101], "mnv3l": mnv_templates[101]},
        inputs={"swint": swint_inputs, "mnv3l": mnv_inputs},
        pairing={"swint": {}, "mnv3l": {}},
        runs={},
        official={},
        reference_arms={},
    )

    for seed in SEEDS:
        # Swin-T archived crop_replay and Gc pairing
        sname = native_name("swint", seed)
        srow, = [r for r in stage2["stage2"] if (r["dataset"], r["group"], r["arm"], r["seed"])
                 == ("cub", "5a", "crop_replay", seed)]
        check(srow["run_name"] == sname and srow["method"] == "crop_replay" and srow["views"] == ["raw"]
              and srow["selection_source"] == "raw" and srow["checkpoint_name"] == "selected.pt"
              and w8_val[str(seed)]["selected_epoch"] == srow["selected_epoch"], sname)
        gc_sw, = [r for r in swint_frozen if (r["dataset"], r["arm"], r["seed"]) == ("cub", "Gc", seed)]
        ru_rec = read(swint_check_dir / f"w8_cub_dinov2_swint_region_uniform_s{seed}/run_record.json")
        ru_ord = order_digest(read(swint_check_dir / f"w8_cub_dinov2_swint_region_uniform_s{seed}/history.json"))
        gm_rec = read(swint_check_dir / f"w8_cub_dinov2_swint_G_modern_s{seed}/run_record.json")
        check(gc_sw["initial_state_sha256"] == ru_rec["initial_state_sha256"] == gm_rec["initial_state_sha256"]
              and gc_sw["order"] == ru_ord, f"Swin-T s{seed} Gc pairing")
        refs["pairing"]["swint"][str(seed)] = dict(gc_run_name=gc_sw["run_name"],
                                                   initial=gc_sw["initial_state_sha256"], order=gc_sw["order"])
        refs["runs"][sname] = dict(
            student="swint",
            seed=seed,
            directory=srow["directory"],
            config_sha256=srow["config_sha256"],
            history_sha256=srow["history_sha256"],
            checkpoint_sha256=srow["checkpoint_sha256"],
            selected_epoch=srow["selected_epoch"],
            initial=gc_sw["initial_state_sha256"],
            order=gc_sw["order"],
        )
        native(refs, "swint", seed)

        # MNv3-L archived crop_replay and Gcal pairing
        mname = native_name("mnv3l", seed)
        mpath = mnv_dir / "runs" / mname
        mrec = read(mpath / "run_record.json")
        mhist = read(mpath / "history.json")
        minfo = history_summary(mhist, mnv_templates[seed])
        mav1 = av1[mname]
        gcal_name = gcal_fr[seed]["run_name"]
        gcal_rec = read(gcal_verified / gcal_name / "run_record.json")
        gcal_ord = order_digest(read(gcal_verified / gcal_name / "history.json"))
        check(read(mpath / "config.json") == mnv_templates[seed]
              and mrec["status"] == "completed" and mrec["gpu_name"] == "NVIDIA L40"
              and mrec["config_sha256"] == mav1["config_sha256"] == train.config_sha256(mnv_templates[seed])
              and mrec["input_sha256"] == mnv_inputs
              and minfo["epoch"] == mrec["selected_epoch"]
              and mrec["initial_state_sha256"] == gcal_rec["initial_state_sha256"]
              and minfo["order"] == gcal_ord, mname)
        refs["pairing"]["mnv3l"][str(seed)] = dict(gc_run_name=gcal_name,
                                                   initial=gcal_rec["initial_state_sha256"], order=gcal_ord)
        entry = dict(
            student="mnv3l",
            seed=seed,
            directory=f"{MNV3L_ARCHIVE_ROOT}/{mname}",
            config_sha256=mrec["config_sha256"],
            history_sha256=file_sha256(mpath / "history.json"),
            checkpoint_sha256=mav1["checkpoint_sha256"],
            selected_epoch=mrec["selected_epoch"],
            initial=mrec["initial_state_sha256"],
            order=minfo["order"],
        )
        if seed == 101:
            entry["epoch1"] = epoch1_summary(mhist, mnv_templates[seed])
        refs["runs"][mname] = entry
        native(refs, "mnv3l", seed)

    # Official CUB test manifest & replay s101 references for both students
    official = read(swint_check_dir / "official.json")["cub"]
    source = stage2["datasets"]["cub"]
    photos = [r for r in csv_rows("images.csv") if r["dataset"] == "cub"]
    labels = [int(r["class_index"]) for r in photos]
    check([int(r["image_id"]) for r in photos] == list(range(len(labels)))
          and len(labels) == source["counts"]["test"] == 5794 and source["classes"] == 200
          and source["manifest"] == official["manifest"] and source["image_root"] == official["images"]
          and source["development_sha256"] == swint_inputs["manifest_path"], "CUB official manifest")

    models = [r for r in csv_rows("models.csv") if r["selected_view"] == "1"]
    outcomes = {r["model_id"]: r["correct_bits"] for r in csv_rows("correctness.csv")}
    reports = {
        "swint": read(EVIDENCE / "inputs/stage2_report.json")["jobs"],
        "mnv3l": read(EVIDENCE / "inputs/stage1_report.json")["jobs"],
    }
    replay_refs = {}
    for student in STUDENTS:
        name = native_name(student, 101)
        view = VIEWS[student]
        model, = [m for m in models if m["run_name"] == name]
        job, = [j for j in reports[student] if j["run_name"] == name]
        bits = outcomes[model["model_id"]]
        correct = bits.count("1")
        mr_pct = float(macro(labels, bits) * 100)
        if "test_states" in job:
            state = job["test_states"][view]
            report_mr = state["macro_recall_pct"]
            check(state["n_images"] == len(labels) and state["correct"] == correct, name + " test_states")
        else:
            report_mr = job["macro_recall_pct"]
            check(abs(correct * 100 / len(labels) - job["accuracy_pct"]) < 1e-10, name + " accuracy_pct")
        check(model["dataset"] == job["dataset"] == "cub" and model["view"] == job["selection_source"] == view
              and len(bits) == len(labels) and float(model["mr_pct"]) == report_mr
              and abs(mr_pct - report_mr) < 1e-10, name + " replay reference")
        replay_refs[student] = dict(run_name=name, model_id=model["model_id"], view=view,
                                    mr_pct=report_mr, correct=correct)

    refs["official"]["cub"] = dict(
        manifest=source["manifest"],
        images=source["image_root"],
        manifest_sha256=source["manifest_sha256"],
        labels_sha256=train._json_sha256(labels),
        n_images=len(labels),
        classes=source["classes"],
        replay=replay_refs,
    )
    refs["reference_arms"] = _check_reference_outcomes(labels)
    return refs


def load() -> dict:
    check(read(HERE / "plan.json") == PLAN, "replay_class_mean registration drift")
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
    print("10 crop_replay archives, 10 Gc pairings, 2 replay references, 30 reference test MRs checked")


if __name__ == "__main__":
    main()
