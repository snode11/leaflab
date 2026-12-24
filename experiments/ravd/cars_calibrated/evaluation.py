"""Archived replay and selected-only inference with resumable, verified receipts."""
import os
from pathlib import Path

from .. import evaluate, single_stats, train
from ..data.dataset import _ImageRows, file_sha256
from ..gcal_plan import check, read
from ..swint_class_mean.evaluation import l40, predict
from . import inventory
from .checks import persist
from .plan import METHODS, SEEDS, STUDENTS, WORK, load, native


def _result(commit, row, spec, device=None, *, replay=False):
    name = row["run_name"]
    folder = Path(row["directory"]) if replay else WORK / "runs" / name
    c = train.validate_config(folder / "config.json")
    check(c["run_name"] == name and train.config_sha256(c) == row["config_sha256"], name + " config")
    check(file_sha256(spec["manifest"]) == spec["manifest_sha256"], "official manifest changed")
    manifest = read(spec["manifest"])
    rows = [(i, r) for i, r in enumerate(manifest["records"]) if r["split"] == "test"]
    data = _ImageRows(manifest, spec["images"], rows, input_resolution=c["input_resolution"])
    labels = [r["label"] for _, r in rows]
    check(manifest["dataset"] == c["dataset"] and len(data) == spec["n_images"] and
          train._json_sha256(labels) == spec["labels_sha256"] and data.num_classes == spec["classes"], "official rows")
    dest = WORK / ("preflight" if replay else "inference") / name
    file, receipt = dest / "test_predictions_selected.npz", dest / "run_record.json"
    identity = dict(commit=commit, run_name=name, epoch=row["epoch"], config_sha256=row["config_sha256"],
                    checkpoint_sha256=row["checkpoint_sha256"], manifest_sha256=spec["manifest_sha256"])
    if not receipt.exists():
        check(device is not None, name + " missing inference receipt")
        output, metrics = predict(folder, row, c, data, device)
        dest.mkdir(parents=True, exist_ok=True)
        evaluate.write_predictions(file, output)
        persist(receipt, dict(identity, prediction_sha256=file_sha256(file), gpu=os.environ["CUDA_VISIBLE_DEVICES"],
                              mr=metrics["macro_recall"]))
    rec = read(receipt)
    check(all(rec[k] == v for k, v in identity.items()) and rec["prediction_sha256"] == file_sha256(file)
          and rec["gpu"].startswith("GPU-"), name + " receipt drift")
    pred = single_stats.load_predictions(file)
    check(pred.image_ids.tolist() == data.image_ids and pred.labels.tolist() == labels
          and pred.probs.shape == (len(data), data.num_classes), name + " official order")
    aligned = single_stats.align({name: {c["seed"]: pred}}, n_seeds=1)
    mr = float(aligned.metrics[name][c["seed"]].macro_recall)
    check(mr == rec["mr"], name + " MR mismatch")
    bits = "".join("1" if hit else "0" for hit in aligned.correct[name][0])
    if replay:
        check(bits.count("1") == spec["correct"] and abs(100 * mr - spec["mr_pct"]) < 1e-10,
              name + " archived replay mismatch")
    return labels, dict(mr=mr, bits=bits)


def replay(commit, refs, device):
    results = {}
    for d in ("cars", "cub"):
        name = native(refs, d, "Rc", 101)["run_name"]
        ref = refs["runs"][name]
        row = dict(ref, run_name=name, epoch=ref["selected_epoch"])
        _, result = _result(commit, row, refs["official"][d], device, replay=True)
        record = WORK / "preflight" / name / "run_record.json"
        results[name] = dict(mr_pct=result["mr"] * 100, correct=result["bits"].count("1"),
                             receipt=file_sha256(record))
    return dict(commit=commit, results=results)


def require_replay(commit, refs):
    """Check the archived replay receipts without opening official data during development."""
    saved = read(WORK / "replay.json")
    check(saved["commit"] == commit and len(saved["results"]) == 2, "replay commit or coverage")
    for d in ("cars", "cub"):
        name = native(refs, d, "Rc", 101)["run_name"]
        row, spec, ref = saved["results"][name], refs["official"][d], refs["runs"][name]
        path = WORK / "preflight" / name / "run_record.json"
        rec = read(path)
        check(row["receipt"] == file_sha256(path) and rec["commit"] == commit and rec["run_name"] == name
              and rec["epoch"] == ref["selected_epoch"] and rec["config_sha256"] == ref["config_sha256"]
              and rec["checkpoint_sha256"] == ref["checkpoint_sha256"]
              and rec["manifest_sha256"] == spec["manifest_sha256"] and rec["gpu"].startswith("GPU-")
              and row["correct"] == spec["correct"] and rec["mr"] * 100 == row["mr_pct"]
              and abs(row["mr_pct"] - spec["mr_pct"]) < 1e-10, name + " replay receipt")


def collect(gpu=None):
    from .development import verify
    commit, frozen = verify()
    check(read(WORK / "verified.json") == {"commit": commit}, "missing or stale verification receipt")
    rows = frozen["runs"]
    expected = {(s, a, k) for s in STUDENTS for a in METHODS for k in SEEDS}
    check(len(rows) == len(expected) and {(r["student"], r["arm"], r["seed"]) for r in rows} == expected,
          "frozen coverage")
    refs = load()
    spec = refs["official"]["cars"]

    def gather(device=None):
        selections = []
        for row in rows:
            labels, outcome = _result(commit, row, spec, device)
            selections.append(dict(outcome, **{k: row[k] for k in ("student", "arm", "seed", "epoch")}))
        return dict(labels=labels, selections=selections)

    if gpu is None:
        return gather()
    problems = inventory.Problems()
    inventory.official(problems, {"official": {"cars": spec}})
    problems.finish()
    with l40(gpu) as device:
        return gather(device)
