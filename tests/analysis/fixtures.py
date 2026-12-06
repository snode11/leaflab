"""Small registered matrices with real freeze records and synthetic student outputs."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from analysis.ravd_step3.matrix import read_json
from experiments.ravd import evaluate, freeze, pixel_precheck, single_step3_jobs as jobs, teacher, train, views
from experiments.ravd.data.dataset import file_sha256
from tests.ravd._support import make_job
from tests.ravd.test_freeze import _prereg_spec, _single_image, _write, RATIOS


class TinyStudent(torch.nn.Module):
    def __init__(self, num_classes=3, **kwargs):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.arange(num_classes, dtype=torch.float32))

    def forward(self, batch):
        pixel = batch[:, 0, 0, 0, 0, None]
        logits = self.bias + pixel * self.bias.square()
        return {"s_over": logits, "pooled": logits}


class TinyEncoder(torch.nn.Module):
    def forward_features(self, batch):
        return {"x_norm_clstoken": batch[:, :, 0, 0].contiguous()}


def _catalogs(root, base):
    original = read_json(base["manifest_path"])
    root_image = Path(base["image_root"]).parent
    rows = [{**r, "image_id": str(i + 1), "path": "images/" + r["path"]} for i, r in enumerate(original["records"])]
    parts = root_image / "parts"
    parts.mkdir()
    (root_image / "images.txt").write_text("".join(f"{r['image_id']} {Path(r['path']).name}\n" for r in rows))
    (root_image / "bounding_boxes.txt").write_text("".join(f"{r['image_id']} 0 0 10 10\n" for r in rows))
    (parts / "parts.txt").write_text("".join(f"{i} part_{i}\n" for i in range(1, 16)))
    (parts / "part_locs.txt").write_text("".join(f"{r['image_id']} {p} 4 4 {int(p == 1)}\n"
                                                 for r in rows for p in range(1, 16)))
    for dataset in jobs.PRIMARY:
        full = {**original, "dataset": dataset, "records": rows}
        _write(root / dataset / "full.json", full)
        dev = {**full, "records": [r for r in rows if r["split"] != "test"], "scope": "development", "test_sealed": True}
        _write(root / dataset / "dev.json", dev)
        _teacher_files(root / dataset, dev)
    return root_image


def _teacher_files(folder, manifest):
    val = [r for r in manifest["records"] if r["split"] == "val"]
    training = [r for r in manifest["records"] if r["split"] == "train"]
    ids = [r["image_id"] for r in training]
    folds = np.array([r["fold"] for r in training], dtype=np.int64)
    w = np.eye(3)
    b = np.zeros(3)
    rng = np.random.default_rng(31)
    logits = rng.normal(size=(len(ids), 10, 3))
    np.savez(folder / "formal_head.npz", W=w, b=b)
    np.savez(folder / "oof_heads.npz", W=np.stack([w] * 5), b=np.stack([b] * 5), tau=np.ones(5),
             **{f"train_indices_{i}": np.flatnonzero(folds != i) for i in range(5)})
    np.savez(folder / "formal_view_logits.npz", image_ids=ids, logits=-logits)
    np.savez(folder / "oof_view_logits.npz", image_ids=ids, logits=logits, folds=folds, tau_per_image=np.ones(len(ids)))
    encoder = folder.parent / "encoder.pt"
    encoder.write_bytes(b"fixture encoder")
    meta = {"dataset": manifest["dataset"], "split": "val", "image_ids": [r["image_id"] for r in val],
            "labels": [r["label"] for r in val], "split_manifest_sha256": file_sha256(folder / "dev.json"),
            "encoder_sha256": file_sha256(encoder), "head_sha256": "none", "code_sha256": {},
            "class_order_sha256": pixel_precheck._json_sha(manifest["class_names"]), "oriented_sizes": [[24, 24]] * len(val),
            "view_boxes": [views.grid_boxes(24, 24)] * len(val)}
    teacher.save_cache(folder / "val_views.npz", {"features": rng.normal(size=(len(val), 10, 3)).astype("f4")}, meta)
    files = ["formal_head.npz", "oof_heads.npz", "formal_view_logits.npz", "oof_view_logits.npz",
             "val_views.json", "val_views.npz"]
    _write(folder / "teacher_report.json", {"encoder_sha256": meta["encoder_sha256"],
           "split_manifest_sha256": meta["split_manifest_sha256"],
           "artifact_sha256": {n: file_sha256(folder / n) for n in files}})


class Case:
    def __init__(self, root, *, full=False, edge=False, wall=False, n_val=3):
        self.root = root
        base = make_job(root, n_val=n_val)
        spec = read_json(_prereg_spec(root, base, edge=edge))
        image_root = _catalogs(root, base)
        self.main = "replay_edge_rank" if edge else "replay_region_rank"
        self.registration = root / "prereg.json"
        self.frozen, self.token = root / "frozen.json", root / "TEST_UNLOCK"
        self.out = root / "analysis" / "ravd_step3"
        self.configs = {}
        self.common = ["--work", str(root), "--preregistration", str(self.registration)]
        self.auth = ["--frozen", str(self.frozen), "--unlock", str(self.token)]
        self.full_paths = []
        gate = root / "gate.npz"
        np.savez(gate, gate_weights=np.full((1, 9), .5, dtype="f4"),
                 metadata='{"kind": "gate", "lambda_mean": 0.5}')
        schedule = {"main": [("dinov2", "mnv3l", [self.main, "crop_replay"])]}
        if full:
            schedule = {"main": [("dinov2", "mnv3l", [self.main, "crop_replay", "G_025"]),
                                 ("dinov2", "effb0", [self.main, "crop_replay"])],
                        "mechanism": [("dinov2", "mnv3l", ["control_rank_vfixed", "control_cross_image_donor",
                                                           jobs.SWAPPED_READOUT[self.main], jobs.STRIP_CONTROL])],
                        "weak_teacher": [("vitb16", "mnv3l", [self.main, "G_025", "region_entropy_gate",
                                                              jobs.BUDGET])]}
        if wall:
            schedule[jobs.WALL] = [("dinov2", "mnv3l", ["G_025"])]
        plan = SimpleNamespace(main_method=self.main, rank_x=.25)
        paths = []
        for dataset in jobs.PRIMARY:
            folder = root / dataset
            self.full_paths.extend(["--test-manifest", f"{dataset}={folder / 'full.json'}"])
            dataset_schedule = schedule.copy()
            if not full and dataset == "cub":
                dataset_schedule["mechanism"] = [("dinov2", "mnv3l", ["control_rank_vfixed", "control_cross_image_donor"])]
            for group, settings in dataset_schedule.items():
                for teacher_name, student, methods in settings:
                    cfg = _single_image(base, epochs=20, dataset=dataset, image_root=str(image_root),
                                        manifest_path=str(folder / "dev.json"), formal_head_path=str(folder / "formal_head.npz"),
                                        teacher_global_cache=str(folder / teacher_name / "global.npz"),
                                        student_backbone=jobs.STUDENTS[student],
                                        trainable_stages=12 if student == "mnv3l" else 6,
                                        input_resolution=352 if student == "mnv3l" else 256)
                    setting = SimpleNamespace(g=cfg, kd_weight=.25, tag=f"{dataset}_{teacher_name}_{student}",
                                              ratio=lambda k: RATIOS.get(k, 1), scale=lambda k: root / "scales" / f"{k}.json",
                                              target=lambda k: root / f"{k}.npz")
                    for method in methods:
                        for seed in (jobs.SHORT_SEEDS if group == jobs.WALL else jobs.SEEDS):
                            row = method if method == "G_025" else method + "_x25"
                            job = jobs.candidate_config(setting, plan, row, seed, group, root / "runs" / f"step3_{group}")
                            path = _write(root / "configs" / (job["run_name"] + ".json"), job)
                            paths.append(str(path))
                            self.configs[job["run_name"]] = job
        spec.update(job_configs=paths, manifests={d: str(root / d / "full.json") for d in jobs.PRIMARY})
        freeze.build_preregistration(_write(root / "prereg_spec.json", spec), self.registration)
        self.code_digest = freeze.load_preregistration(self.registration)[0]["code"]["sha256"]
        for cfg in self.configs.values():
            self.finish(cfg)

    def directory(self, name):
        return Path(self.configs[name]["output_dir"]) / name

    def finish(self, cfg):
        directory = self.directory(cfg["run_name"])
        wall = cfg["epochs"] == jobs.WALL_EPOCHS
        history = [{"epoch": i + 1, "train_seconds": 1, "val_seconds": .5, "val_metrics": {"macro_recall": .25}}
                   for i in range(jobs.STANDARD_EPOCHS if wall else cfg["epochs"])]
        if wall:
            cfg[train.WALL_CLOCK_LIMIT] = train.training_wall_seconds({"status": "completed"}, history)
        _write(directory / "config.json", cfg)
        _write(directory / "history.json", history)
        record = {"status": "completed", "selected_epoch": 1,
               "config_sha256": train.config_sha256(cfg), "code_sha256": self.code_digest,
               "input_sha256": {k: file_sha256(cfg[k]) for k in ("manifest_path", "formal_head_path")}}
        if wall:
            record.update(wall_clock_limit_seconds=cfg[train.WALL_CLOCK_LIMIT], stopped_by_wall_clock=True,
                          stopped_epoch=len(history), wall_clock_used_seconds=cfg[train.WALL_CLOCK_LIMIT])
        _write(directory / "run_record.json", record)
        torch.save({"epoch": 1, "model_state_dict": TinyStudent().state_dict()}, directory / "selected.pt")
        (directory / "last.pt").write_bytes(b"last")
        self.prediction(cfg, cfg["method"] == self.main)

    def prediction(self, cfg, correct):
        """Write validation predictions using a single flag or one flag per image."""
        rows = [r for r in read_json(cfg["manifest_path"])["records"] if r["split"] == "val"]
        labels = np.array([r["label"] for r in rows])
        predicted = np.where(correct, labels, (labels + 1) % 3)
        evaluate.write_predictions(self.directory(cfg["run_name"]) / "val_predictions_selected.npz",
            {"image_ids": np.array([r["image_id"] for r in rows]), "labels": labels,
             "fused_probs": np.eye(3)[predicted] * .7 + .1})

    def authorize(self, names=None):
        spec = read_json(self.root / "prereg_spec.json")
        names = self.configs if names is None else names
        unlock_spec = {"label": "v3", "preregistration": str(self.registration), "manifests": spec["manifests"],
                       "job_configs": spec["job_configs"], "test_checkpoints": [
                           {"config": f"configs/{name}.json", "checkpoint": str(self.directory(name) / "selected.pt")}
                           for name in names]}
        freeze.build_frozen(_write(self.root / "unlock_spec.json", unlock_spec), self.frozen)
        freeze.write_unlock(self.frozen, self.token)
