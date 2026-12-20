"""Development input verification, paired queues and selection replay."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import torch

from .. import single_flip, single_training, train
from ..data import dataset as ds
from ..gcal_plan import check, read
from ..global_view_development import same, selected
from ..nine_development import git
from ..target_audit.development import LOCKS, persist, publish_gate
from ..target_audit.plan import history_digest
from ..target_audit.references import order_digest
from . import controls, references
from .plan import ARMS, DATASETS, HERE, NEIGHBORHOOD, NEW, SEEDS, WORK, load

FREEZE = HERE / "frozen.json"


def specs(sources, queue):
    check(queue in ("anchors", "paired"), "unknown queue")
    arms, seeds = (["anchor"], [101]) if queue == "anchors" else (NEW, SEEDS)
    for d in DATASETS:
        for arm in arms:
            for seed in seeds:
                yield arm, train.validate_config(controls.config(sources[d], arm, seed))


def queues(sources, root=WORK):
    for queue in ("anchors", "paired"):
        jobs = []
        for arm, c in specs(sources, queue):
            path = Path("configs") / (c["run_name"] + ".json")
            persist(root / path, c)
            jobs.append(dict(config=str(path), arm=arm, run_name=c["run_name"]))
        persist(root / (queue + ".json"), dict(schema="ravd_job_queue_v1", queue_name=queue, jobs=jobs))
        print(queue, len(jobs))


def precheck(sources):
    references.check_server(sources)
    diagnostics = {}
    for d, src in sources.items():
        for key in ("native", "Mc", "Gcal"):
            c = src[key]["config"]
            ds.require_development_manifest(ds._read_manifest(c), c["image_root"])
            check(train._provenance(c, torch.device("cpu"))["input_sha256"] == src[key]["inputs"],
                  f"{d} {key} archived inputs")
            if key != "Gcal":
                single_training.check_calibrations(c)
        native, gc = src["native"]["config"], src["Gcal"]["config"]
        base = single_training.SingleImageTrainingData(native)
        calibrated = single_flip.training_data(gc, ds.RAVDDataset(gc, "train")).data
        check(calibrated.image_ids == base.image_ids, "global IDs")
        receipt, stats = references.reconstruct(
            d, src, native["region_targets_path"], src["donor_path"], Path(native["formal_head_path"]).parent,
            np.asarray(base.image_ids), np.array([r["fold"] for _, r in base.rows]))
        check(receipt == src["targets"], "training target replay")
        diagnostics[d] = stats
        for arm in NEW:
            c = controls.config(src, arm, 101)
            single_training.check_calibrations(c)
            data = single_training.SingleImageTrainingData(c)
            ref = calibrated if arm in NEIGHBORHOOD or arm == "Mch" else base
            check(data.image_ids == ref.image_ids and same(data.t_glob, ref.t_glob), f"{d} {arm} global pairing")
            if arm == "Mh":
                matched = data.targets
            elif arm == "Mch":
                check(same(matched, data.targets), "matched ClassMean drift")
    return diagnostics


def audit(sources, queue):
    pool = read(WORK / queue / "pool_state.json")["jobs"]
    jobs = {j["run_name"]: j for j in pool}
    expected = list(specs(sources, queue))
    check(len(pool) == len(jobs) == len(expected), "pool coverage")
    code = read(WORK / "precheck.json")["code"]
    rows = []
    for arm, c in expected:
        name, d, seed = c["run_name"], c["dataset"], c["seed"]
        path, src, job = WORK / "runs" / name, sources[d], jobs[name]
        attempt = job["attempts"][-1]
        check(job["status"] == attempt["status"] == "completed" and attempt["gpu_uuid"]
              and read(WORK / "configs" / (name + ".json")) == c, name)
        meta, rec, history, _ = selected(path, c)
        check(rec["code_sha256"] == code and rec["input_sha256"] == src["native"]["inputs"]
              and rec["initial_state_sha256"] == src["reuse"]["G"][str(seed)]["initial_state_sha256"]
              and order_digest(history) == src["orders"][str(seed)], f"{name} pairing")
        if queue == "anchors":
            check(history_digest(history) == src["anchor"] and meta["epoch"] == src["epoch"]
                  and rec["initial_state_sha256"] == src["initial"], "bitwise anchor drift " + d)
        else:
            meta["regional_loss"] = {}
            for key, h in (("first", history[0]), ("selected", history[meta["epoch"] - 1])):
                value = h["loss_components"]["local"]
                meta["regional_loss"][key] = dict(local=value, weighted=value * c["coef_a"])
            if arm == "Rt080":
                values = rec["initial_region"]
                check(set(values) == set(ARMS) and all(np.isfinite(values[a]["weighted"])
                      for a in ARMS if a not in ("G", "Gcal")), "initial loss coverage")
                meta["initial_region"] = values
        rows.append(dict(dataset=d, arm=arm, seed=seed, run_name=name, gpu_uuid=attempt["gpu_uuid"],
                         checkpoint_blob=git("hash-object", str(path / "selected.pt")), **meta))
    return rows


def snapshot(sources, plan, pre):
    return dict(plan=plan, precheck=pre, anchors=audit(sources, "anchors"), runs=audit(sources, "paired"))


def verify():
    commit = publish_gate()
    sources, plan = load()
    pre = read(WORK / "precheck.json")
    check(commit == git("log", "-1", "--format=%H", "--", str(FREEZE))
          and git("rev-parse", "HEAD^") == pre["commit"]
          and git("diff", "--name-only", "HEAD^", "HEAD") == "experiments/ravd/local_audit/frozen.json",
          "require a published selection-only commit")
    frozen = read(FREEZE)
    check(frozen == read(WORK / "frozen.json") == snapshot(sources, plan, pre), "selection replay")
    return commit, frozen


def train_pairs(sources, plan, gpus):
    commit = publish_gate()
    check(not FREEZE.exists() and os.environ.get("CUBLAS_WORKSPACE_CONFIG") == ":4096:8", "freeze or CUDA gate")
    for g in gpus.split(","):
        check((LOCKS / f"gpu{int(g)}.lock").is_file(), "missing shared lock")
        model = subprocess.check_output(["nvidia-smi", "-i", g, "--query-gpu=name",
                                         "--format=csv,noheader"], text=True).strip()
        check(model == "NVIDIA L40", "requires NVIDIA L40")
    pre = dict(commit=commit, entropy=precheck(sources),
               code=train._provenance(sources["cub"]["native"]["config"], torch.device("cpu"))["code_sha256"])
    persist(WORK / "precheck.json", pre)
    for queue in ("anchors", "paired"):
        check(publish_gate() == commit, "checkout drift")
        subprocess.run([sys.executable, "-m", "tools.gpu_pool", "run", "--queue", str(WORK / f"{queue}.json"),
                        "--state-dir", str(WORK / queue), "--gpus", gpus, "--gpu-lock-dir", str(LOCKS),
                        "--crash-retries", "0"], check=True)
        if queue == "anchors":
            audit(sources, queue)
    check(publish_gate() == commit, "checkout drift")
    persist(WORK / "frozen.json", snapshot(sources, plan, pre))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "train", "verify"))
    parser.add_argument("--gpus", default="0,1,2,3")
    args = parser.parse_args()
    if args.action == "verify":
        commit, _ = verify()
        persist(WORK / "verified.json", dict(commit=commit))
        return
    sources, plan = load()
    queues(sources)
    if args.action == "train":
        train_pairs(sources, plan, args.gpus)


if __name__ == "__main__":
    main()
