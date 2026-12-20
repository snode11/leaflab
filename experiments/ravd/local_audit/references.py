"""Bind development runs and reconstruct the training tables from their archived inputs."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .. import perms, single_targets, train
from ..data.dataset import file_sha256
from ..gcal_plan import check, read
from ..nine_development import git, variant
from ..nine_evaluation import reference_name
from ..target_audit import controls as target_controls, plan as target_plan
from ..target_audit.references import match, order_digest
from . import controls
from .plan import DATASETS, REUSED, SEEDS, TAU

RETURNS = Path("outputs/ravd/returns")


def check_history(path, src, ref, seed):
    history = read(path / "history.json")
    check(order_digest(history) == src["orders"][str(seed)] and all("nonfinite" not in h for h in history)
          and max(history, key=lambda h: h["val_metrics"]["macro_recall"])["epoch"] == ref["epoch"],
          f"{path.name} training order or selection")
    json.dumps(history, allow_nan=False)
    return history


def local_record(returns, d, arm, seed, src, base):
    name = reference_name(d, "M", seed) if arm == "M" else base["reuse"][arm][str(seed)]["name"]
    if arm == "Gcal":
        path = returns.parent / "gcal/verified/runs" / name
        cfg = returns.parent / "gcal/configs" / (name + ".json")
    else:
        folder = {"R00": "20261208_E4_BN修正重跑/runs", "M": "20261210_补充实验汇总/runs/w3_reg_baselines"}
        path = returns / folder.get(arm, "20261209_E4机制对照结果/runs") / name
        cfg = path / "config.json"
    c = train.validate_config(cfg)
    record = read(path / "run_record.json")
    init = base["reuse"]["R00"][str(seed)]["initial_state_sha256"]
    if arm == "M":
        expected = dict(src["Mc"]["config"], seed=seed, run_name=name)
        native = src["native"]["config"]
        check({"crop_bn_mode": "frozen", **expected} == dict(native, seed=seed, run_name=name, method="region_uniform_class_mean",
              control_targets_path=expected["control_targets_path"], output_dir=expected["output_dir"]), name)
        ref = dict(name=name, epoch=record["selected_epoch"], config_sha256=train.config_sha256(expected),
                   input_sha256=src["Mc"]["inputs"], initial_state_sha256=init)
    else:
        ref = base["reuse"][arm][str(seed)]
    match(c, record, ref)
    check((c["dataset"], c["seed"], c["run_name"]) == (d, seed, name)
          and c["selection_source"] == "recal" and c["val_bn_recal"] and c["epochs"] == 60
          and c["selection_metric"] == "macro_recall" and c["recipe"] == "modern_ft"
          and ref["initial_state_sha256"] == init, name)
    history = check_history(path, src, ref, seed)
    if arm == "R00":
        variant(c, "Rcal")
        if seed == 101:
            check(target_plan.history_digest(history) == src["anchor"] and src["epoch"] == ref["epoch"]
                  and c == src["native"]["config"] and init == src["initial"], "native anchor")
    if arm == "D00" and seed == 101:
        src["donor_path"] = c["control_targets_path"]
    return c, ref


def frozen_record(d, arm, seed, src, base, native, frozen):
    mc = arm == "Mc"
    cfg = target_controls.config(base, "Mc", seed) if mc else variant(native, "Rcal")
    row, = [r for r in frozen["runs"] if r["run_name"] == cfg["run_name"]]
    check((row["dataset"], row["seed"], row["arm"]) == (d, seed, "Mc" if mc else "Rcal")
          and 1 <= row["epoch"] <= 60 and row["checkpoint_blob"], "frozen reference")
    ref = dict(name=cfg["run_name"], epoch=row["epoch"], config_sha256=train.config_sha256(cfg),
               input_sha256=src["Mc" if mc else "native"]["inputs"],
               initial_state_sha256=base["reuse"]["R00"][str(seed)]["initial_state_sha256"],
               checkpoint_blob=row["checkpoint_blob"], server="target_audit" if mc else "nine")
    if not mc:
        old = base["reuse"][arm][str(seed)]
        check(dict(ref, model_id=old["model_id"]) == old, "Rc00 reference drift")
    return ref


def rebuild_mean(d, src, ids, labels, folds, probs, tau, meta):
    mean, counts = single_targets.compute_crop_class_mean(probs, labels, folds)
    # W3 binds the full NPZ, including field order in the serialized metadata.
    common = dict(kind="crop_class_mean", T=meta["T"], label_source=single_targets.CLASS_MEAN_LABEL_SOURCE,
                  temperature_selection=meta["temperature_selection"], n_train=len(ids),
                  min_donor_count=int(counts.min()), teacher_report_sha256=meta["teacher_report_sha256"],
                  manifest_sha256=meta["manifest_sha256"])
    with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
        path = Path(tmp) / "mean.npz"
        single_targets.write_class_mean(path, (d, ids, labels, tau, mean, counts, common), "crop_class_mean")
        check(file_sha256(path) == src["Mc"]["inputs"]["control_targets_path"], "W3 ClassMean archive")
    return mean


def reconstruct(d, src, crop, donor, teacher, ids, folds):
    check(file_sha256(crop) == src["native"]["inputs"]["region_targets_path"]
          and file_sha256(donor) == src["reuse"]["D00"]["101"]["input_sha256"]["control_targets_path"],
          "native or donor input")
    with np.load(crop, allow_pickle=False) as z:
        labels, tau, q = z["labels"], z["tau"], z["region_targets"]
        meta = json.loads(str(z["metadata"]))
        check(np.array_equal(z["image_ids"], ids) and meta["manifest_sha256"] == src["native"]["inputs"]["manifest_path"]
              and meta["temperature_selection"]["selected"] == "local_lofo" and meta["T"] == 4
              and np.array_equal(np.unique(folds), np.arange(5)), "native training rows")
        by_fold = meta["temperature_selection"]["local_by_fold"]
        check(np.array_equal(tau, np.asarray(by_fold)[folds]), "fold temperatures")
    logits = controls.teacher_logits(teacher, meta, ids)
    check(controls.scaled(logits, tau, 1.).tobytes() == q.tobytes(), "native tau identity")
    tables = {a: controls.digest(controls.scaled(logits, tau, m)) for a, m in TAU.items()}
    rows = single_targets.select_donors(ids, labels, folds)
    cycle = perms.cycle_table(ids, perms.SALT_VFIXED)
    dv = controls.dv(ids, labels, folds, q)
    with np.load(donor, allow_pickle=False) as z:
        check(np.array_equal(z["image_ids"], ids) and np.array_equal(z["donor_rows"], rows)
              and np.array_equal(z["donor_ids"], ids[rows]) and np.array_equal(z["region_targets"], q[rows])
              and np.array_equal(np.take_along_axis(z["region_targets"], cycle[..., None], axis=1), dv),
              "D00 donor or V00 receiver cycle")
    tables["DV"] = controls.digest(dv)
    mean = rebuild_mean(d, src, ids, labels, folds, single_targets._crop_probs(logits, tau), tau, meta)
    _, stats = controls.sharpen(q, mean, labels, folds)
    print(d, "native x1, W3, DV exact. Mh/Mch groups", len(stats["groups"]), "max error", stats["max_abs_error"])
    return dict(tau_by_fold=by_fold, formal_logits=file_sha256(teacher / "formal_view_logits.npz"),
                folds=controls.digest(folds.astype("<i8")), donor=controls.digest(rows), cycle=controls.digest(cycle),
                tables=tables), stats


def extract(returns=RETURNS):
    archived, registration = target_plan.load()
    target = read(target_plan.HERE / "frozen.json")
    check(target["plan"] == registration, "target audit freeze")
    nine = read(target_plan.HERE.parent / "nine/frozen.json")
    sources = {}
    for d in DATASETS:
        base = archived[d]
        src = sources[d] = {k: base[k] for k in ("native", "Mc", "Gcal", "orders", "initial", "anchor", "epoch")}
        src["reuse"] = {a: {} for a in REUSED}
        for seed in SEEDS:
            native, _ = local_record(returns, d, "R00", seed, src, base)
            for arm in REUSED:
                if arm in ("Mc", "Rc00"):
                    ref = frozen_record(d, arm, seed, src, base, native, target if arm == "Mc" else nine)
                else:
                    _, ref = local_record(returns, d, arm, seed, src, base)
                src["reuse"][arm][str(seed)] = ref
        path = returns / "20261209_E4区域目标表" / d
        teacher = returns / "20261203_教师缓存_GPU/teacher" / d
        with np.load(path / "folds.npz", allow_pickle=False) as z:
            src["targets"], _ = reconstruct(d, src, path / "crop.npz", path / "crop_donor.npz", teacher,
                                            z["image_ids"], z["folds"])
        src["server_checks"] = ["development manifest and images", "teacher caches and pretrained state",
                                "native gradient calibration", "original W3 ClassMean and donor files",
                                "Rc00 and Mc completed histories, inputs, initialization and selected weights"]
    return sources


def check_server(sources, root=Path("outputs/ravd")):
    for src in sources.values():
        for arm in ("Rc00", "Mc"):
            for seed, ref in src["reuse"][arm].items():
                path = root / ref["server"] / "runs" / ref["name"]
                cfg = train.validate_config(path / "config.json")
                match(cfg, read(path / "run_record.json"), ref)
                check_history(path, src, ref, seed)
                check(git("hash-object", str(path / "selected.pt")) == ref["checkpoint_blob"], ref["name"])
