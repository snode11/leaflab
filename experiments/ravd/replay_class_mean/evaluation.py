"""Archived crop_replay s101 replay and selected-only CUB inference with verified receipts."""
from __future__ import annotations

import os
from pathlib import Path

from .. import evaluate, single_stats, train
from ..data.dataset import _ImageRows, file_sha256
from ..gcal_plan import check, read
from ..swint_class_mean.evaluation import l40, predict
from . import inventory
from .checks import persist
from .plan import DATASET, NEW_ARMS, SEEDS, STUDENTS, WORK, load, native_name


def _result(commit: str, row: dict, spec: dict, device=None, *, replay_spec: dict | None = None):
    name = row["run_name"]
    folder = Path(row["directory"]) if replay_spec is not None else WORK / "runs" / name
    c = train.validate_config(folder / "config.json")
    check(c["run_name"] == name and train.config_sha256(c) == row["config_sha256"], name + " config")
    check(file_sha256(spec["manifest"]) == spec["manifest_sha256"], "official manifest changed")
    manifest = read(spec["manifest"])
    rows = [(i, r) for i, r in enumerate(manifest["records"]) if r["split"] == "test"]
    data = _ImageRows(manifest, spec["images"], rows, input_resolution=c["input_resolution"])
    labels = [r["label"] for _, r in rows]
    check(manifest["dataset"] == c["dataset"] == DATASET and len(data) == spec["n_images"]
          and train._json_sha256(labels) == spec["labels_sha256"] and data.num_classes == spec["classes"],
          "official rows")
    dest = WORK / ("preflight" if replay_spec is not None else "inference") / name
    file, receipt = dest / "test_predictions_selected.npz", dest / "run_record.json"
    identity = dict(
        commit=commit,
        run_name=name,
        epoch=row["epoch"],
        config_sha256=row["config_sha256"],
        checkpoint_sha256=row["checkpoint_sha256"],
        manifest_sha256=spec["manifest_sha256"],
    )
    if not receipt.exists():
        check(device is not None, name + " missing inference receipt")
        output, metrics = predict(folder, row, c, data, device)
        dest.mkdir(parents=True, exist_ok=True)
        evaluate.write_predictions(file, output)
        persist(receipt, dict(identity, prediction_sha256=file_sha256(file),
                              gpu=os.environ["CUDA_VISIBLE_DEVICES"], mr=metrics["macro_recall"]))
    rec = read(receipt)
    check(all(rec[k] == v for k, v in identity.items())
          and rec["prediction_sha256"] == file_sha256(file)
          and str(rec.get("gpu", "")).startswith("GPU-"), name + " receipt drift")
    pred = single_stats.load_predictions(file)
    check(pred.image_ids.tolist() == data.image_ids and pred.labels.tolist() == labels
          and pred.probs.shape == (len(data), data.num_classes), name + " official order")
    aligned = single_stats.align({name: {c["seed"]: pred}}, n_seeds=1)
    mr = float(aligned.metrics[name][c["seed"]].macro_recall)
    check(mr == rec["mr"], name + " MR mismatch")
    bits = "".join("1" if hit else "0" for hit in aligned.correct[name][0])
    if replay_spec is not None:
        check(bits.count("1") == replay_spec["correct"] and abs(100 * mr - replay_spec["mr_pct"]) < 1e-10,
              name + " archived crop_replay mismatch")
    return labels, dict(mr=mr, bits=bits)


def replay(commit: str, refs: dict, device) -> dict:
    spec = refs["official"][DATASET]
    results = {}
    for student in STUDENTS:
        name = native_name(student, 101)
        ref = refs["runs"][name]
        replay_spec = spec["replay"][student]
        row = dict(ref, run_name=name, epoch=ref["selected_epoch"])
        _, result = _result(commit, row, spec, device, replay_spec=replay_spec)
        record = WORK / "preflight" / name / "run_record.json"
        results[name] = dict(mr_pct=result["mr"] * 100, correct=result["bits"].count("1"),
                             receipt=file_sha256(record))
    return dict(commit=commit, results=results)


def require_replay(commit: str, refs: dict) -> None:
    """Verify archived crop_replay s101 replay receipts without opening official data during development."""
    saved = read(WORK / "replay.json")
    spec = refs["official"][DATASET]
    check(saved["commit"] == commit and len(saved["results"]) == len(STUDENTS),
          "replay commit or coverage")
    for student in STUDENTS:
        name = native_name(student, 101)
        row, replay_spec, ref = saved["results"][name], spec["replay"][student], refs["runs"][name]
        path = WORK / "preflight" / name / "run_record.json"
        rec = read(path)
        check(row["receipt"] == file_sha256(path)
              and rec["commit"] == commit
              and rec["run_name"] == name
              and rec["epoch"] == ref["selected_epoch"]
              and rec["config_sha256"] == ref["config_sha256"]
              and rec["checkpoint_sha256"] == ref["checkpoint_sha256"]
              and rec["manifest_sha256"] == spec["manifest_sha256"]
              and str(rec.get("gpu", "")).startswith("GPU-")
              and row["correct"] == replay_spec["correct"]
              and rec["mr"] * 100 == row["mr_pct"]
              and abs(row["mr_pct"] - replay_spec["mr_pct"]) < 1e-10,
              name + " replay receipt")


def collect(gpu: int | None = None) -> dict:
    from .development import verify
    commit, frozen = verify()
    check(read(WORK / "verified.json") == {"commit": commit}, "missing or stale verification receipt")
    rows = frozen["runs"]
    expected = {(s, a, k) for s in STUDENTS for a in NEW_ARMS for k in SEEDS}
    check(len(rows) == len(expected) == 20
          and {(r["student"], r["arm"], r["seed"]) for r in rows} == expected,
          "frozen coverage")
    refs = load()
    spec = refs["official"][DATASET]

    def gather(device=None):
        selections = []
        for row in rows:
            labels, outcome = _result(commit, row, spec, device)
            selections.append(dict(outcome, **{k: row[k] for k in ("student", "arm", "seed", "epoch")}))
        return dict(labels=labels, selections=selections)

    if gpu is None:
        return gather()
    problems = inventory.Problems()
    inventory.official(problems, {"official": {DATASET: spec}})
    problems.finish()
    with l40(gpu) as device:
        return gather(device)
