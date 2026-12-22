"""Replay both W8 references before new inference, export bits and analyze offline."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path

import numpy as np
import torch

from tools.gpu_pool import GpuLockManager, NvidiaSmiProbe
from .. import evaluate, nine_plan, single_stats, students, train
from ..data.dataset import _ImageRows, file_sha256, make_loader
from ..gcal_plan import check, read
from ..target_audit.development import LOCKS, persist, publish_gate
from .controls import recipe
from .development import verify
from .plan import BASE, DATASETS, FAMILIES, NEW, SEEDS, WORK, csv_rows, extract, load

OFFICIAL = Path("outputs/ravd/nine/official.json")


def official_rows(spec, c):
    recipe(c)
    manifest = read(spec["manifest"])
    check(manifest["dataset"] == c["dataset"], "official dataset")
    rows = [(i, r) for i, r in enumerate(manifest["records"]) if r["split"] == "test"]
    return _ImageRows(manifest, spec["images"], rows, input_resolution=c["input_resolution"])


def predict(folder, row, c, data, device):
    path = folder / "selected.pt"
    check(file_sha256(path) == row["checkpoint_sha256"], "checkpoint drift")
    state = torch.load(path, map_location="cpu", weights_only=True)
    check(state["epoch"] == row["epoch"], "checkpoint selection")
    model = students.build_student(num_classes=data.num_classes, backbone=c["student_backbone"],
                                   pretrained_state=None, trainable_stages=c["trainable_stages"])
    model.load_state_dict(state["model_state_dict"], strict=True)
    model.to(device=device, dtype=torch.float32)
    return evaluate.evaluate_model(model, make_loader(data, c["batch_size"], num_workers=4), device)


def result(commit, row, spec, manifest_hash, device=None, folder_name="inference"):
    name = row["run_name"]
    folder = Path(row["directory"]) if row["arm"] == "R" else WORK / "runs" / name
    c = train.validate_config(folder / "config.json")
    check(c["run_name"] == name and c["dataset"] == row["dataset"] and c["seed"] == row["seed"]
          and train.config_sha256(c) == row["config_sha256"], name + " config")
    data = official_rows(spec, c)
    dest = WORK / folder_name / name
    file, receipt = dest / "test_predictions_selected.npz", dest / "run_record.json"
    identity = dict(commit=commit, name=name, epoch=row["epoch"], config_sha256=row["config_sha256"],
                    checkpoint_sha256=row["checkpoint_sha256"], resolution=c["input_resolution"],
                    manifest_sha256=manifest_hash, images=spec["images"])
    # The receipt is written last, so predictions without one come from an interrupted run.
    if not receipt.exists():
        check(device is not None, name + " missing inference")
        output, metrics = predict(folder, row, c, data, device)
        dest.mkdir(parents=True, exist_ok=True)
        evaluate.write_predictions(file, output)
        persist(receipt, dict(identity, gpu_uuid=os.environ["CUDA_VISIBLE_DEVICES"],
                              prediction_sha256=file_sha256(file), mr=metrics["macro_recall"]))
    rec = read(receipt)
    check(all(rec[k] == v for k, v in identity.items()) and rec["prediction_sha256"] == file_sha256(file)
          and rec["gpu_uuid"].startswith("GPU-"), name + " receipt")
    pred = single_stats.load_predictions(file)
    check(pred.image_ids.tolist() == data.image_ids and pred.labels.tolist() == [r["label"] for _, r in data.rows]
          and pred.probs.shape == (len(data), data.num_classes), name + " official order")
    aligned = single_stats.align({name: {row["seed"]: pred}}, n_seeds=1)
    mr = float(aligned.metrics[name][row["seed"]].macro_recall)
    check(mr == rec["mr"], name + " receipt MR")
    bits = "".join("1" if b else "0" for b in aligned.correct[name][0])
    if row["arm"] == "R":
        check(bits.count("1") == row["correct"] and abs(mr * 100 - row["mr_pct"]) < 1e-10,
              name + " W8 reproduction")
    return pred.labels.tolist(), dict(arm=row["arm"], seed=row["seed"], epoch=row["epoch"], mr=mr, bits=bits)


def replay(commit, device=None, folder_name="inference"):
    """Require each archived R s101 to reproduce its W8 outcome."""
    refs, _ = load()
    sources = read(OFFICIAL)
    datasets = {}
    for d in DATASETS:
        digest = refs["manifest_sha256"][d]
        check(file_sha256(sources[d]["manifest"]) == digest, d + " official manifest")
        row = dict(refs["runs"][d]["R"]["101"], dataset=d, arm="R", seed=101)
        labels, selection = result(commit, row, sources[d], digest, device, folder_name)
        datasets[d] = dict(labels=labels, replay_bits=selection["bits"], selections=[])
    return datasets


def collect(commit, frozen, device=None):
    refs, _ = load()
    rows = frozen["runs"]
    expected = {(d, a, s) for d in DATASETS for a in NEW for s in SEEDS}
    check(len(rows) == len(expected) and {(r["dataset"], r["arm"], r["seed"]) for r in rows} == expected,
          "paired run coverage")
    sources = read(OFFICIAL)
    datasets = replay(commit, device)
    for row in rows:
        d = row["dataset"]
        labels, selection = result(commit, row, sources[d], refs["manifest_sha256"][d], device)
        check(labels == datasets[d]["labels"], "label order")
        datasets[d]["selections"].append(selection)
    return datasets


@contextmanager
def l40(gpu):
    locks = GpuLockManager(LOCKS)
    check((LOCKS / f"gpu{gpu}.lock").is_file() and locks.acquire(gpu), "shared GPU lock unavailable")
    try:
        snap = NvidiaSmiProbe().query((gpu,))[gpu]
        os.environ["CUDA_VISIBLE_DEVICES"] = snap.uuid
        check(snap.uuid.startswith("GPU-") and torch.cuda.device_count() == 1
              and torch.cuda.get_device_name(0) == "NVIDIA L40", "inference device")
        device = torch.device("cuda:0")
        train.apply_determinism(device)
        yield device
    finally:
        locks.release_all()


def macro(labels, bits):
    check(isinstance(bits, str) and len(bits) == len(labels) and set(bits) <= {"0", "1"}, "invalid bits")
    y = np.asarray(labels)
    hit = np.frombuffer(bits.encode(), dtype="u1") == ord("1")
    support = np.bincount(y)
    return single_stats._exact_macro_recall(y, np.where(hit, y, -1), np.flatnonzero(support), support)


def evidence(refs):
    images = csv_rows("images.csv")
    rows = csv_rows("correctness.csv")
    correct = {r["model_id"]: r["correct_bits"] for r in rows}
    check(len(correct) == len(rows), "duplicate correctness model")
    datasets = {}
    for d in DATASETS:
        photos = [r for r in images if r["dataset"] == d]
        check([int(r["image_id"]) for r in photos] == list(range(len(photos))), d + " image indices")
        labels = [int(r["class_index"]) for r in photos]
        runs = {arm: {} for arm in BASE}
        for arm in BASE:
            for seed in SEEDS:
                ref = refs["runs"][d][arm][str(seed)]
                bits = correct[ref["model_id"]]
                check(len(labels) == ref["n_images"] and bits.count("1") == ref["correct"]
                      and abs(float(100 * macro(labels, bits)) - ref["mr_pct"]) < 1e-10, ref["run_name"] + " MR")
                runs[arm][seed] = bits
        datasets[d] = labels, runs
    return datasets


def decode(item, labels, reused):
    check(item["labels"] == labels and item["replay_bits"] == reused["R"][101], "label order or R replay bits")
    rows = item["selections"]
    expected = {(a, s) for a in NEW for s in SEEDS}
    check(len(rows) == len(expected) and {(r["arm"], r["seed"]) for r in rows} == expected, "arm or seed coverage")
    runs = {**reused, **{a: {} for a in NEW}}
    for r in rows:
        check(type(r["epoch"]) is int and 1 <= r["epoch"] <= 60 and type(r["seed"]) is int
              and float(macro(labels, r["bits"])) == r["mr"], "selection or MR")
        runs[r["arm"]][r["seed"]] = r["bits"]
    return runs


def paired(labels, runs, seed):
    """Encode correctness as one-hot indicators solely for the paired MR interface."""
    check(set(runs) == {*BASE, *NEW} and all(set(v) == set(SEEDS) for v in runs.values()), "arm or seed coverage")
    y = np.asarray(labels)
    ids, eye = np.arange(len(y)), np.eye(int(y.max()) + 1, dtype=np.uint8)
    arms = {}
    for a, values in runs.items():
        arms[a] = {}
        for s, bits in values.items():
            wrong = np.frombuffer(bits.encode(), dtype="u1") == ord("0")
            arms[a][s] = single_stats.Predictions(ids, y, eye[(y + wrong) % len(eye)])
    pairs = [(a, b) for group in FAMILIES.values() for a, b in group]
    return list(nine_plan._paired(arms, pairs, seed))


def analyze(outcomes):
    refs, plan = load()
    check(refs == extract(), "local reference drift")
    local = evidence(refs)
    spec = plan["statistics"]
    check(set(outcomes) == set(DATASETS) and spec["draws"] == nine_plan.PLAN["statistics"]["n_boot"], "analysis plan")
    families = {f: [] for f in FAMILIES}
    owner = {(a, b): f for f, pairs in FAMILIES.items() for a, b in pairs}
    decoded = {d: decode(outcomes[d], *local[d]) for d in DATASETS}
    seeds = {}
    for d, stream in zip(DATASETS, np.random.SeedSequence(spec["root"]).spawn(len(DATASETS)), strict=True):
        seeds[d] = int(stream.generate_state(1, dtype=np.uint64)[0])
        for row in paired(local[d][0], decoded[d], seeds[d]):
            for key in ("t", "df", "t_p"):
                del row[key]
            families[owner[row["left"], row["right"]]].append(dict(row, dataset=d))
    for rows in families.values():
        nine_plan._adjust(rows)
        for row in rows:
            row["decision"] = ("unresolved" if row["q"] > spec["alpha"] or row["mean_pp"] == 0
                               else "positive" if row["mean_pp"] > 0 else "negative")
    return dict(dataset_seeds=seeds, families=families, disclosure=plan["disclosure"],
                interpretation=plan["interpretation"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("replay", "infer", "export", "analyze"))
    parser.add_argument("--gpu", type=int, default=0)
    args = parser.parse_args()
    if args.action == "analyze":
        persist(WORK / "analysis.json", analyze(read(WORK / "outcomes.json")))
    elif args.action == "replay":
        with l40(args.gpu) as device:
            replay(publish_gate(), device, "preflight")
    else:
        commit, frozen = verify()
        check(read(WORK / "verified.json") == {"commit": commit}, "verification receipt")
        if args.action == "infer":
            with l40(args.gpu) as device:
                collect(commit, frozen, device)
        else:
            persist(WORK / "outcomes.json", collect(commit, frozen))
    print(args.action, "passed")


if __name__ == "__main__":
    main()
