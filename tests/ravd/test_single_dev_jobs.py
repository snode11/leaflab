from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from experiments.ravd import configs, jobs, train
from experiments.ravd.data.dataset import epoch_order, order_sha256


SEEDS = (17, 29)
# Each pair counts hits in two classes with three and one validation images.
LOWER_MACRO = ((3, 0), (2, 0))
HIGHER_MACRO = ((0, 0), (3, 1))


def _json_bytes(obj):
    return (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()


def _write_run(cfg, hits):
    directory = Path(cfg["output_dir"]) / cfg["run_name"]
    directory.mkdir(parents=True)
    (directory / "config.json").write_bytes(_json_bytes(cfg))
    labels = np.array([0, 0, 0, 1])
    predicted = np.array([0] * hits[0] + [1] * (3 - hits[0]) + [hits[1]])
    ids = np.array(["val-a", "val-b", "val-c", "val-d"])
    np.savez(directory / "val_predictions_selected.npz", image_ids=ids, labels=labels,
             fused_probs=np.eye(2)[predicted])
    score = float(np.mean([(predicted[labels == c] == c).mean() for c in (0, 1)]))
    seed = cfg["seed"]
    history = [{"epoch": e, "order_sha256": order_sha256(epoch_order(8, seed, e)),
                "val_metrics": {"macro_recall": score}} for e in range(1, 21)]
    (directory / "history.json").write_bytes(_json_bytes(history))
    record = {"status": "completed", "selected_epoch": 1,
              "initial_state_sha256": hashlib.sha256(f"initial-{seed}".encode()).hexdigest(),
              "input_sha256": {"manifest_path": hashlib.sha256(labels.tobytes()).hexdigest()}}
    (directory / "run_record.json").write_bytes(_json_bytes(record))


def _make_runs(root, x25=LOWER_MACRO, x100=HIGHER_MACRO):
    work = root / "run" / "single-image-region-dev"
    (work / "configs").mkdir(parents=True)
    runs = root / "runs"
    inputs = {"image_root": str(root / "images"), "manifest_path": str(root / "manifest.json"),
              "formal_head_path": str(root / "head.npz"), "teacher_global_cache": str(root / "global.npz"),
              "teacher_view_cache": str(root / "views.npz"), "weights_dir": str(root / "weights"),
              "pretrained_state_path": {"mobilenet_v3_large": str(root / "initial.pt")}}
    for i, seed in enumerate(SEEDS):
        base = configs.base_config({"datasets": {"cub": inputs}}, "cub", "mobilenet_v3_large", seed,
                                   "sv_lr1e-04", runs / "confirmation_replication")
        g = configs.method_config(base, "A", {}, 0)
        _write_run(g, (2, 0))
        _write_run({**g, "run_name": f"cub_mnv3l_g050_s{seed}", "method_params": {"kd_weight": 0.5},
                    "output_dir": str(runs / "single_image_global_dev")}, (2, 1))
        for multiplier, by_seed in ((0.25, x25), (1.0, x100)):
            name = f"cub_mnv3l_crop_replay_x{int(100 * multiplier)}_s{seed}"
            _write_run({**g, "run_name": name, "method": "crop_replay",
                        "output_dir": str(runs / "single_image_region_dev"),
                        "coef_a": 1.2345678901234567 * multiplier,
                        "method_params": {"kd_weight": 0.5, "scale_multiplier": multiplier},
                        "region_targets_path": str(work / "targets" / "crop.npz"),
                        "gradient_scale_path": str(work / "scales" / "crop_replay.json")}, by_seed[i])
    return work


def _generate(work, *, check=True):
    return subprocess.run([sys.executable, "-m", "experiments.ravd.single_dev_jobs", str(work), "replay_mismatch"],
                          check=check, capture_output=True, text=True)


@pytest.mark.parametrize("x25,x100,winner", [
    (LOWER_MACRO, HIGHER_MACRO, 1.0),
    (HIGHER_MACRO, LOWER_MACRO, 0.25),
    (((1, 0), (2, 1)), ((0, 1), (3, 0)), 0.25),
], ids=["x100", "x25", "tie-after-rounding"])
def test_selects_replay_and_copies_paired_configs(tmp_path, x25, x100, winner):
    work = _make_runs(tmp_path, x25, x100)
    assert _generate(work).stdout == "replay_mismatch 2 fits\n"
    candidates = []
    for multiplier, hits in ((0.25, x25), (1.0, x100)):
        scores = [(majority / 3 + minority) / 2 for majority, minority in hits]
        candidates.append({"multiplier": multiplier, "mean": sum(scores) / 2, "scores": scores})
    assert json.loads((work / "replay-selection.json").read_bytes()) == {
        "candidates": candidates, "multiplier": winner}

    region = tmp_path / "runs" / "single_image_region_dev"
    control = tmp_path / "runs" / "single_image_replay_control"
    cfg_dir = work / "configs"
    entries = []
    for seed in SEEDS:
        suffix = f"x{int(100 * winner)}_s{seed}"
        source = json.loads((region / f"cub_mnv3l_crop_replay_{suffix}" / "config.json").read_bytes())
        name = f"cub_mnv3l_crop_replay_vfixed_{suffix}"
        expected = {**source, "run_name": name, "method": "crop_replay_vfixed", "output_dir": str(control)}
        path = cfg_dir / (name + ".json")
        assert path.read_bytes() == _json_bytes(expected)
        assert train.validate_config(path) == expected
        entries.append({"config": path.name})
    queue_path = cfg_dir / "replay_mismatch.queue.json"
    assert json.loads(queue_path.read_bytes()) == {
        "schema": "ravd_job_queue_v1", "queue_name": "single_replay_mismatch", "gpus": [0, 1, 2, 3],
        "per_gpu": 1, "num_workers": 4, "gpu_hour_budget": sys.float_info.max, "jobs": entries}
    assert jobs.load_queue(queue_path).output_dir == control
    assert {path.name for path in cfg_dir.iterdir()} == {queue_path.name, *(e["config"] for e in entries)}
    assert not list(region.glob("*vfixed*"))


@pytest.mark.parametrize("mismatch", ["initial_state_sha256", "order_sha256", "validation_order"])
def test_rejects_unpaired_replay_even_in_losing_candidate(tmp_path, mismatch):
    work = _make_runs(tmp_path)
    source = tmp_path / "runs/single_image_region_dev/cub_mnv3l_crop_replay_x25_s29"
    if mismatch == "initial_state_sha256":
        path = source / "run_record.json"
        record = json.loads(path.read_bytes())
        record[mismatch] = hashlib.sha256(b"different initialization").hexdigest()
        path.write_bytes(_json_bytes(record))
    elif mismatch == "order_sha256":
        path = source / "history.json"
        history = json.loads(path.read_bytes())
        history[-1][mismatch] = order_sha256(epoch_order(8, 17, 20))
        path.write_bytes(_json_bytes(history))
    else:
        path = source / "val_predictions_selected.npz"
        with np.load(path, allow_pickle=False) as table:
            reordered = {key: table[key][::-1] for key in table.files}
        np.savez(path, **reordered)
    result = _generate(work, check=False)
    assert result.returncode != 0
    assert "replay region-fit initialization or order differs from G" in result.stderr
    assert not (work / "replay-selection.json").exists()
    assert not list((work / "configs").iterdir())


def test_checks_predictions_against_history(tmp_path):
    work = _make_runs(tmp_path)
    path = tmp_path / "runs/single_image_region_dev/cub_mnv3l_crop_replay_x100_s29/val_predictions_selected.npz"
    with np.load(path, allow_pickle=False) as table:
        ids, labels, probs = table["image_ids"], table["labels"], table["fused_probs"]
    np.savez(path, image_ids=ids, labels=labels, fused_probs=probs[:, ::-1])
    result = _generate(work, check=False)
    assert result.returncode != 0
    assert "history disagrees with predictions" in result.stderr
    assert not (work / "replay-selection.json").exists()


def test_rerun_preserves_files_and_rejects_conflicting_config(tmp_path):
    work = _make_runs(tmp_path)
    _generate(work)
    for path in work.rglob("*.json"):
        os.utime(path, (1_000_000_000, 1_000_000_000))

    def snapshot():
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in work.rglob("*.json")}

    before = snapshot()
    _generate(work)
    assert snapshot() == before
    path = work / "configs/cub_mnv3l_crop_replay_vfixed_x100_s29.json"
    cfg = json.loads(path.read_bytes())
    cfg["coef_a"] *= 2
    path.write_bytes(_json_bytes(cfg))
    conflicting = snapshot()
    result = _generate(work, check=False)
    assert result.returncode != 0
    assert f"configuration differs from existing file: {path}" in result.stderr
    assert snapshot() == conflicting
