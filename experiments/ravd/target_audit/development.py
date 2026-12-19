"""Build auditable GPU queues and freeze validation selections without accessing official data."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import torch

from .. import single_flip, single_training, single_targets, train
from ..data import dataset as ds
from ..gcal_development import save
from ..gcal_plan import check, read
from ..global_view_development import same, selected
from ..nine_development import git
from . import controls, references
from .plan import NEW, DATASETS, HERE, SEEDS, WORK, history_digest, load

LOCKS = Path("/home/ET/chenhan/fyp-ravd/locks")
FREEZE = HERE / "frozen.json"


def publish_gate():
    commit = git("rev-parse", "HEAD")
    check(commit == git("rev-parse", "@{upstream}") and not git("status", "--porcelain",
          "--", "experiments/ravd", "tools/gpu_pool.py"), "publish clean code and plan first")
    return commit


def persist(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        check(read(path) == data, f"refuse to replace {path}")
    else:
        save(path, data)


def specs(sources, anchors):
    for d in DATASETS:
        for arm in (["anchor"] if anchors else NEW):
            for seed in ([101] if anchors else SEEDS):
                c = controls.config(sources[d], arm, seed)
                yield arm, train.validate_config(c)


def queues(sources, root=WORK):
    for anchors in (True, False):
        jobs = []
        name = "anchors" if anchors else "paired"
        for arm, c in specs(sources, anchors):
            path = Path("configs") / (c["run_name"] + ".json")
            persist(root / path, c)
            jobs.append(dict(config=str(path), arm=arm, run_name=c["run_name"]))
        persist(root / f"{name}.json", dict(schema="ravd_job_queue_v1", queue_name=name, jobs=jobs))
        print(name, len(jobs))


def precheck(sources):
    references.check_server(sources)
    gaps = {}
    for d, source in sources.items():
        for key in ("native", "swap", "S", "Mc"):
            c = source[key]["config"]
            ds.require_development_manifest(ds._read_manifest(c), c["image_root"])
            check(train._provenance(c, torch.device("cpu"))["input_sha256"] == source[key]["inputs"],
                  f"{d} {key} archived inputs")
            single_training.check_calibrations(c)
            with np.load(c["region_targets_path"], allow_pickle=False) as z:
                if key == "swap":
                    check((z["tau"] == source["swap_tau"]).all(), "override temperature")
        def cfg(arm):
            return controls.config(source, arm, SEEDS[0])

        base = single_training.SingleImageTrainingData(source["native"]["config"])
        gc = source["Gcal"]["config"]
        reference = single_flip.training_data(gc, ds.RAVDDataset(gc, "train")).data
        for arm in ("Rc10", "Rc01", "Rc11", "Sc", "Mc"):
            data = single_training.SingleImageTrainingData(cfg(arm))
            check(data.image_ids == reference.image_ids and same(data.t_glob, reference.t_glob), "global pairing")
        for cell in ("10", "01"):
            single_training.check_calibrations(cfg("R" + cell))
        y = [r["label"] for _, r in base.rows]
        folds = [r["fold"] for _, r in base.rows]
        conf = controls.confidence(base.targets)
        fixed = single_targets.select_donors(base.image_ids, y, folds)
        gaps[d] = {}
        for seed in SEEDS:
            drawn = controls.donors(base.image_ids, y, folds, seed)
            matched = controls.donors(base.image_ids, y, folds, seed, conf)
            check(np.all(abs(conf - conf[matched]) <= abs(conf - conf[drawn])), "nearest donor")
            gaps[d][str(seed)] = {a: float(np.mean(abs(conf - conf[idx]))) for a, idx in
                                  (("D00", fixed), ("Dr", drawn), ("Dm", matched))}
    return gaps


def audit(sources, anchors):
    queue = "anchors" if anchors else "paired"
    pool = read(WORK / queue / "pool_state.json")["jobs"]
    jobs = {j["run_name"]: j for j in pool}
    expected = list(specs(sources, anchors))
    check(len(pool) == len(jobs) == len(expected), "pool coverage")
    pairs, rows = {}, []
    code = read(WORK / "precheck.json")["code"]
    for arm, c in expected:
        d, seed, name = c["dataset"], c["seed"], c["run_name"]
        src = sources[d]
        path = WORK / "runs" / name
        job = jobs[name]
        check(job["status"] == "completed" and job["attempts"][-1]["gpu_uuid"]
              and job["attempts"][-1]["status"] == "completed", name)
        check(read(WORK / "configs" / (name + ".json")) == c, "queued configuration drift")
        meta, rec, history, _ = selected(path, c)
        check(rec["code_sha256"] == code, "training code drift")
        target, scale = controls.inputs(arm)
        inputs = dict(src[target]["inputs"], gradient_scale_path=src[scale]["inputs"]["gradient_scale_path"])
        check(rec["input_sha256"] == inputs, f"{name} inputs")
        check(rec["initial_state_sha256"] == src["reuse"]["R00"][str(seed)]["initial_state_sha256"]
              and references.order_digest(history) == src["orders"][str(seed)], f"{name} archived pairing")
        if anchors:
            check(history_digest(history) == src["anchor"] and meta["epoch"] == src["epoch"]
                  and rec["initial_state_sha256"] == src["initial"], "bitwise anchor drift " + d)
        pair = (rec["initial_state_sha256"], [(h["order_sha256"], h["steps"], h["samples"],
                                               h["lr_head"], h["lr_encoder"]) for h in history])
        check(pairs.setdefault((d, seed), pair) == pair, f"{name} pairing")
        rows.append(dict(dataset=d, seed=seed, arm=arm, run_name=name, **meta,
                         checkpoint_blob=git("hash-object", str(path / "selected.pt")),
                         gpu_uuid=job["attempts"][-1]["gpu_uuid"]))
    return rows


def verify():
    commit = publish_gate()
    sources, plan = load()
    freeze = read(FREEZE)
    pre = read(WORK / "precheck.json")
    check(commit == git("log", "-1", "--format=%H", "--", str(FREEZE))
          and git("rev-parse", "HEAD^") == pre["commit"]
          and git("diff", "--name-only", "HEAD^", "HEAD") == "experiments/ravd/target_audit/frozen.json",
          "require a published selection-only commit")
    check(freeze == read(WORK / "frozen.json") == dict(plan=plan, precheck=pre, anchors=audit(sources, True),
                                                      runs=audit(sources, False)), "selection replay")
    return commit, freeze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "train", "verify"])
    parser.add_argument("--gpus", default="0,1,2,3")
    args = parser.parse_args()
    sources, plan = load()
    if args.action == "verify":
        commit, _ = verify()
        persist(WORK / "verified.json", dict(commit=commit))
        return
    queues(sources)
    if args.action == "plan":
        return
    commit = publish_gate()
    check(not FREEZE.exists(), "selections already frozen")
    check(os.environ.get("CUBLAS_WORKSPACE_CONFIG") == ":4096:8", "CUDA determinism")
    for g in args.gpus.split(","):
        check((LOCKS / f"gpu{int(g)}.lock").is_file(), "missing shared lock")
        model = subprocess.check_output(["nvidia-smi", "-i", g, "--query-gpu=name",
                                         "--format=csv,noheader"], text=True).strip()
        check(model == "NVIDIA L40", "requires NVIDIA L40")
    pre = dict(commit=commit, confidence_gaps=precheck(sources),
               code=train._provenance(sources["cub"]["native"]["config"], torch.device("cpu"))["code_sha256"])
    persist(WORK / "precheck.json", pre)
    results = {}
    for queue in ("anchors", "paired"):
        check(publish_gate() == commit, "checkout drift")
        subprocess.run([sys.executable, "-m", "tools.gpu_pool", "run", "--queue", str(WORK / f"{queue}.json"),
                        "--state-dir", str(WORK / queue), "--gpus", args.gpus, "--gpu-lock-dir", str(LOCKS),
                        "--crash-retries", "0"], check=True)
        results[queue] = audit(sources, queue == "anchors")
    check(publish_gate() == commit, "checkout drift")
    persist(WORK / "frozen.json", dict(plan=plan, precheck=pre, anchors=results["anchors"], runs=results["paired"]))


if __name__ == "__main__":
    main()
