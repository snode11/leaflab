"""Validate W8 development artifacts, prepare queues and verify raw selections."""
import argparse
from pathlib import Path

import torch

from analysis.ravd_replay.jobs_c import _make_queue
from .. import single_diag, single_flip, single_training, train
from ..data import dataset as ds
from ..gcal_plan import check, read
from ..global_view_development import same
from ..nine_development import git
from ..target_audit.development import persist, publish_gate
from ..target_audit.references import order_digest
from . import controls
from .plan import BASE, DATASETS, HERE, NEW, SEEDS, WORK, load

FREEZE = HERE / "frozen.json"


def raw_selection(history):
    check([h["epoch"] for h in history] == list(range(1, 61)) and all(
        "nonfinite" not in h and "val_metrics_raw" not in h and h["steps"] > 0 and h["samples"] > 0
        and h["order_sha256"] and h["loss_components"] and isinstance(h["val_metrics"], dict)
        and 0 <= h["val_metrics"]["macro_recall"] <= 1 and h["lr_head"] >= 0 and h["lr_encoder"] >= 0
        for h in history), "incomplete or nonfinite raw history")
    train._json_sha256(history)
    return max(history, key=lambda h: h["val_metrics"]["macro_recall"])


def selected(path, c):
    name = c["run_name"]
    controls.recipe(c)
    check(path.name == name and train._json_sha256(read(path / "config.json")) == train._json_sha256(c),
          name + " config")
    rec = read(path / "run_record.json")
    history = read(path / "history.json")
    best = raw_selection(history)
    checkpoint = path / "selected.pt"
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    check(rec["status"] == "completed" and rec["initial_state_sha256"]
          and rec["config_sha256"] == train.config_sha256(c)
          and rec["selected_epoch"] == best["epoch"] == state["epoch"], name + " raw selection")
    check(state["model_state_dict"] and all(torch.isfinite(t).all() for t in state["model_state_dict"].values()),
          name + " nonfinite checkpoint")
    return dict(run_name=name, dataset=c["dataset"], seed=c["seed"], epoch=best["epoch"],
                val_mr=best["val_metrics"]["macro_recall"], config_sha256=rec["config_sha256"],
                checkpoint_sha256=ds.file_sha256(checkpoint), history_sha256=ds.file_sha256(path / "history.json"),
                initial_state_sha256=rec["initial_state_sha256"], inputs=rec["input_sha256"],
                code=rec["code_sha256"], order=order_digest(history),
                validation=train._json_sha256([h["val_metrics"] for h in history]))


def paired(row, ref, anchor=False):
    keys = ["initial_state_sha256", "order"]
    if anchor:
        keys += ["epoch", "validation"]
    for key in keys:
        check(row[key] == ref[key], f"{row['run_name']} {key} differs from {ref['run_name']}")


def archives(refs, plan):
    records = {}
    provenance = {}
    for d in DATASETS:
        target = plan["targets"][d]
        check(ds.file_sha256(target["control_targets_path"]) == target["control_sha256"], d + " class mean")
        for seed in SEEDS:
            for arm in BASE:
                ref = refs["runs"][d][arm][str(seed)]
                path = Path(ref["directory"])
                c = train.validate_config(path / "config.json")
                check((c["dataset"], c["seed"], c["method"]) == (d, seed, BASE[arm][2]), ref["run_name"])
                row = selected(path, c)
                for key in ("run_name", "epoch", "config_sha256", "checkpoint_sha256", "history_sha256"):
                    check(row[key] == ref[key], f"{ref['run_name']} {key}")
                ds.require_development_manifest(ds._read_manifest(c), c["image_root"])
                paths = tuple(c.get(k) for k in (*train._INPUT_FILES, *single_training.TARGET_FILES))
                if paths not in provenance:
                    provenance[paths] = train._provenance(c, torch.device("cpu"))
                check(provenance[paths]["input_sha256"] == row["inputs"], row["run_name"] + " inputs")
                records[d, arm, seed] = c, row
            g, r = (records[d, a, seed][1] for a in BASE)
            paired(r, g)
            inputs = dict(r["inputs"])
            check(inputs.pop("region_targets_path") == target["region_sha256"] and inputs.pop("gradient_scale_path")
                  and inputs == g["inputs"], r["run_name"] + " shared inputs")
    return records, next(iter(provenance.values()))["code_sha256"]


def specs(records, plan, queue):
    check(queue in ("anchors", "paired"), "queue")
    for d in DATASETS:
        for arm in (["anchor"] if queue == "anchors" else NEW):
            for seed in ([101] if queue == "anchors" else SEEDS):
                base, ref = records[d, "G" if arm == "Gc" else "R", seed]
                c = train.validate_config(controls.config(base, arm, plan["targets"][d]))
                controls.validate(c, arm)
                inputs = dict(ref["inputs"])
                if arm in ("M", "Mc"):
                    inputs["control_targets_path"] = plan["targets"][d]["control_sha256"]
                yield arm, c, inputs


def check_targets(g, configs):
    native = ds.RAVDDataset(g, "train")
    expected = single_diag.calibrated_global(g, native, "formal_cal")
    check(not same(expected, native.t_glob), "global calibration has no effect")
    mean = single_training.SingleImageTrainingData(configs["M"])
    check(same(mean.t_glob, native.t_glob), "M global target")
    for arm in ("Gc", "Rc", "Mc"):
        c = configs[arm]
        data = (single_flip.training_data(c, native).data if arm == "Gc"
                else single_training.SingleImageTrainingData(c))
        check(data.image_ids == mean.image_ids == native.image_ids and same(expected, data.t_glob),
              arm + " global calibration")
        if arm == "Mc":
            check(same(data.targets, mean.targets), "Mc regional target")


def precheck(commit, records, code):
    return dict(commit=commit, code=code, archives=[row for _, row in records.values()])


def prepare():
    commit = publish_gate()
    check(not FREEZE.exists(), "already frozen")
    refs, plan = load()
    records, code = archives(refs, plan)
    queues = {}
    samples = {d: {} for d in DATASETS}
    for queue in ("anchors", "paired"):
        configs = []
        for arm, c, _ in specs(records, plan, queue):
            if c["method"] != "A":
                single_training.check_calibrations(c)
            if queue == "paired" and c["seed"] == 101:
                samples[c["dataset"]][arm] = c
            configs.append(c)
        queues[queue] = configs
    for d in DATASETS:
        check_targets(records[d, "G", 101][0], samples[d])
    for queue, configs in queues.items():
        jobs = _make_queue(queue, configs, per_gpu=1)
        for job, c in zip(jobs["jobs"], configs, strict=True):
            job["config"] = "configs/" + job["config"]
            persist(WORK / job["config"], c)
        persist(WORK / f"{queue}.json", jobs)
    persist(WORK / "precheck.json", precheck(commit, records, code))


def audit(records, plan, code, queue):
    rows = []
    for arm, c, inputs in specs(records, plan, queue):
        name, d, seed = c["run_name"], c["dataset"], c["seed"]
        check(train._json_sha256(read(WORK / "configs" / f"{name}.json")) == train._json_sha256(c), name)
        row = selected(WORK / "runs" / name, c)
        check(row["inputs"] == inputs and row["code"] == code, name + " inputs or code")
        paired(row, records[d, "R", seed][1], anchor=arm == "anchor")
        paired(row, records[d, "G", seed][1])
        rows.append(dict(arm=arm, **row))
    return rows


def snapshot(commit, *, anchors_only=False):
    refs, plan = load()
    records, code = archives(refs, plan)
    pre = precheck(commit, records, code)
    check(train._json_sha256(read(WORK / "precheck.json")) == train._json_sha256(pre), "precheck drift")
    anchors = audit(records, plan, code, "anchors")
    if anchors_only:
        return anchors
    return dict(precheck=pre, anchors=anchors, runs=audit(records, plan, code, "paired"))


def verify():
    commit = publish_gate()
    parent = git("rev-parse", "HEAD^")
    path = "experiments/ravd/swint_class_mean/frozen.json"
    check(git("diff", "--name-status", "HEAD^", "HEAD") == "A\t" + path
          and git("log", "-1", "--format=%H", "--", path) == commit, "published selection-only commit required")
    frozen = read(FREEZE)
    check(FREEZE.read_bytes() == (WORK / "frozen.json").read_bytes()
          and train._json_sha256(frozen) == train._json_sha256(snapshot(parent)), "selection replay")
    return commit, frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "audit-anchors", "freeze", "verify"))
    action = parser.parse_args().action
    if action == "prepare":
        prepare()
    elif action == "verify":
        commit, _ = verify()
        persist(WORK / "verified.json", dict(commit=commit))
    elif action == "audit-anchors":
        persist(WORK / "anchor_audit.json", snapshot(publish_gate(), anchors_only=True))
    else:
        check(not FREEZE.exists(), "already frozen")
        persist(WORK / "frozen.json", snapshot(publish_gate()))
    print(action, "passed")


if __name__ == "__main__":
    main()
