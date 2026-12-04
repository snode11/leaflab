from __future__ import annotations

from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np
import pytest
import torch
from torch import nn

from experiments.ravd import configs, jobs, pixel_precheck as pixel, single_dev_audit as audit
from experiments.ravd import single_dev_jobs as dev, single_training, students, train
from experiments.ravd.data.dataset import epoch_order, file_sha256, order_sha256
from experiments.ravd.evaluate import write_json


SINGLES = ("region_rank", "edge_rank", "region_sdd", "region_ckd", "region_dkd")
COMBOS = ("replay_region_rank", "replay_edge_rank")
SEEDS = (17, 29)
MULTIPLIERS = (0.25, 1.0)


def _student(num_classes, backbone, pretrained, *, trainable_stages):
    encoder = nn.Linear(3, 4)
    encoder.load_state_dict(torch.load(pretrained, weights_only=True))
    return nn.Sequential(encoder, nn.Linear(4, num_classes))


class CubRuns:
    """Synthetic artifacts with the CUB development denominators and model selection rule."""

    def __init__(self, root):
        self.root = root
        self.work = root / "run/single-image-region-dev"
        self.runs = root / "runs"
        self.out = self.runs / "single_image_step2"
        self.control = self.runs / "single_image_replay_control"
        for folder in ("configs", "targets", "scales"):
            (self.work / folder).mkdir(parents=True)
        self.rows = [{"image_id": f"train-{i}", "split": "train", "label": i % 200} for i in range(4994)]
        self.val = [{"image_id": f"val-{i}", "split": "val", "label": i % 200} for i in range(1000)]
        self.manifest = root / "manifest.json"
        write_json(self.manifest, {"schema": "ravd_split_manifest_v1", "dataset": "cub",
                                   "scope": "development", "test_sealed": True,
                                   "class_names": [str(i) for i in range(200)], "records": self.rows + self.val})
        state = root / "weights.pt"
        torch.save(nn.Linear(3, 4).state_dict(), state)
        entry = {"image_root": str(root), "weights_dir": str(root), "manifest_path": str(self.manifest),
                 "pretrained_state_path": {"mobilenet_v3_large": str(state)}}
        for key in ("teacher_global_cache", "teacher_view_cache", "formal_head_path"):
            path = root / (key + ".npz")
            np.savez(path, sample=np.arange(3))
            entry[key] = str(path)
            write_json(path.with_suffix(".json"), {"npz_sha256": file_sha256(path)})
        write_json(root / "teacher_report.json", {"split_manifest_sha256": file_sha256(self.manifest),
                   "artifact_sha256": {"formal_head.npz": file_sha256(entry["formal_head_path"])}})
        self.gs, self.initial, self.orders, self.predictions = {}, {}, {}, {}
        for s in SEEDS:
            base = configs.base_config({"datasets": {"cub": entry}}, "cub", "mobilenet_v3_large", s,
                                       "sv_lr1e-04", self.runs / "confirmation_replication")
            g = configs.method_config(base, "A", {}, 0)
            torch.manual_seed(s)
            self.initial[s] = train._state_sha256(_student(200, g["student_backbone"], state, trainable_stages=12))
            self.orders[s] = [order_sha256(epoch_order(len(self.rows), s, e)) for e in range(1, 21)]
            self.fit(g, 690)
            self.gs[s] = {**g, "run_name": f"cub_mnv3l_g050_s{s}", "output_dir": str(self.runs / "single_image_global_dev"),
                          "method_params": {"kd_weight": 0.5}}
            self.fit(self.gs[s], 699 if s == 17 else 701)

    def prediction(self, hits):
        if hits not in self.predictions:
            y = np.array([r["label"] for r in self.val])
            argmax = y.copy()
            argmax[hits:] = (argmax[hits:] + 1) % 200
            logits = np.eye(200, dtype=np.float32)[argmax]
            exp = np.exp(logits.astype(np.float64) - 1)
            p = (exp / exp.sum(1, keepdims=True)).astype(np.float32)
            correct = p.argmax(1) == y
            score = sum(Fraction(int(correct[y == c].sum()), int((y == c).sum())) for c in range(200)) / 200
            metrics = {"accuracy": correct.mean(), "macro_recall": float(score),
                       "nll": float(-np.log(p[np.arange(len(y)), y].astype(np.float64)).mean())}
            buffer = BytesIO()
            np.savez_compressed(buffer, image_ids=[r["image_id"] for r in self.val], labels=y,
                                s_over=logits, pooled=logits, fused_probs=p)
            self.predictions[hits] = buffer.getvalue(), metrics
        return self.predictions[hits]

    def fit(self, cfg, hits):
        s = cfg["seed"]
        directory = Path(cfg["output_dir"]) / cfg["run_name"]
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "config.json", cfg)
        data, metrics = self.prediction(hits)
        (directory / "val_predictions_selected.npz").write_bytes(data)
        parts = {"H": 1., "K": 0., "G": 1-cfg["method_params"].get("kd_weight", 0.25)}
        if cfg["method"] in COMBOS:
            parts.update(replay=0.5, ranking=0.25)
        elif cfg["method"] in SINGLES:
            parts["ranking" if cfg["method"] in SINGLES[:2] else cfg["method"]] = 0.25
        parts["total"] = parts["G"] + (0.5*cfg["coef_a"] + 0.25*cfg["coef_b"] if cfg["method"] in COMBOS
                                       else 0.25*cfg["coef_a"])
        history = [{"epoch": e, "samples": 4994, "steps": 417, "val_metrics": metrics,
                    "loss_components": parts, "order_sha256": digest} for e, digest in enumerate(self.orders[s], 1)]
        write_json(directory / "history.json", history)
        torch.save({"epoch": 1}, directory / "selected.pt")
        input_keys = ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
                      "weight_table_path", "pretrained_state_path", *single_training.TARGET_FILES)
        hashes = {k: file_sha256(cfg[k]) if cfg[k] is not None else None for k in input_keys if k in cfg}
        for k in ("teacher_global_cache", "teacher_view_cache"):
            hashes[k + "_sidecar"] = file_sha256(Path(cfg[k]).with_suffix(".json"))
        code = {"train.py": file_sha256(train.__file__)}
        write_json(directory / "run_record.json", {"status": "completed", "selected_epoch": 1,
                   "input_sha256": hashes, "initial_state_sha256": self.initial[s], "config_sha256": train.config_sha256(cfg),
                   "code_files_sha256": code, "code_sha256": audit.object_hash(code)})

    def prepare(self):
        self.ratios = {}
        for kind in ("crop", "patch", "edges"):
            np.savez(self.work / "targets" / f"{kind}.npz", kind=kind, image_ids=[r["image_id"] for r in self.rows])
        g = self.gs[17]
        ids = [self.rows[i]["image_id"] for i in epoch_order(len(self.rows), 17, 1)[:96]]
        for n, m in enumerate((*audit.REGIONAL, *SINGLES), 1):
            kind = "edges" if m in SINGLES[:2] else "patch" if m == "patch_region" else "crop"
            glob, aux = [float(i+2) for i in range(8)], [float(i+n) for i in range(8)]
            self.ratios[m] = median(glob) / median(aux)
            write_json(self.work / "scales" / (m + ".json"), {"method": m, "kd_weight": 0.5, "seed": 17,
                       "initial_state_sha256": self.initial[17], "image_ids": [ids[i:i+12] for i in range(0, 96, 12)],
                       "global_norms": glob, "auxiliary_norms": aux, "ratio": self.ratios[m],
                       "scale_inputs": single_training._scale_inputs(g),
                       "target_sha256": file_sha256(self.work / "targets" / (kind + ".npz"))})
        region = self.runs / "single_image_region_dev"
        for s in SEEDS:
            g = self.gs[s]
            for m in ("mixup", "cutmix"):
                self.fit({**g, "method": m, "run_name": f"cub_mnv3l_{m}_s{s}", "method_params": {},
                          "output_dir": str(region)}, 705)
            for m in audit.REGIONAL:
                kind = "patch" if m == "patch_region" else "crop"
                for x in MULTIPLIERS:
                    suffix = f"x{int(100*x)}_s{s}"
                    cfg = {**g, "method": m, "run_name": f"cub_mnv3l_{m}_{suffix}", "output_dir": str(region),
                           "coef_a": self.ratios[m] * x, "method_params": {"kd_weight": 0.5, "scale_multiplier": x},
                           "gradient_scale_path": str(self.work / "scales" / (m + ".json")),
                           "region_targets_path": str(self.work / "targets" / (kind + ".npz"))}
                    hits = (718 if s == 17 else 722) if m == "crop_replay" else 714
                    self.fit(cfg, hits if x == 0.25 else hits-2)
                    if x == 0.25 and m in ("region_uniform", "crop_replay"):
                        replay = m == "crop_replay"
                        control = "crop_replay_vfixed" if replay else "region_vfixed"
                        self.fit({**cfg, "method": control, "run_name": f"cub_mnv3l_{control}_{suffix}",
                                  "output_dir": str(self.control if replay else region)}, 695)
        write_json(self.work / "uniform-selection.json", {"multiplier": 0.25})

    def precheck(self, *, passed):
        out = self.runs / "single_image_pixel_precheck/cub"
        out.mkdir(parents=True, exist_ok=True)
        _, selected = pixel.select_validation(json.loads(self.manifest.read_bytes()))
        ids = [r["image_id"] for r in selected]
        write_json(out / "selection.json", {"dataset": "cub", "split": "val", "rows": selected,
                   "sources_sha256": {"manifest": file_sha256(self.manifest),
                                      "formal_head.npz": file_sha256(self.gs[17]["formal_head_path"]),
                                      "teacher_report.json": file_sha256(self.root / "teacher_report.json")}})
        margins = np.tile([0., 1, 2, 1, 2, 1, 2, 1, 2, 1], (200, 1))
        signs = np.sign(margins[:, pixel.EDGES[:, 0]] - margins[:, pixel.EDGES[:, 1]])
        masked = np.zeros((200, 2, 12, 2))
        masked[:, :, :, 0] = -signs[:, None] if passed else signs[:, None]
        raw = {"valid_edges": np.ones((200, 12), bool), "image_ids": ids, "labels": [r["label"] for r in selected],
               "oriented_sizes_wh": np.full((200, 2), 8), "area_pixels": np.full((200, 12, 2), 8),
               "formal_view_margins": margins, "masked_margins": masked,
               "mismatch_edge_indices": np.stack([pixel.mismatch_indices(k) for k in ids])}
        pixel.score_agreements(raw)
        np.savez_compressed(out / "raw.npz", **raw)
        summary = pixel.summarize(raw, "cub")
        assert summary["cub_gate_passed"] is passed
        write_json(out / "summary.json", {"dataset": "cub", "split": "val", **summary,
                   "raw_sha256": file_sha256(out / "raw.npz"), "selection_sha256": file_sha256(out / "selection.json")})


@pytest.fixture
def cub(tmp_path, monkeypatch):
    monkeypatch.setattr(students, "build_student", _student)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    runs = CubRuns(tmp_path / "区域")
    runs.prepare()
    return runs


def _generate(cub, monkeypatch, group):
    monkeypatch.setattr(sys, "argv", ["single_dev_jobs", str(cub.work), group])
    dev.main()
    return jobs.load_queue(cub.work / "configs" / (group + ".queue.json"))


def test_groups_copy_paired_configs_and_reject_conflicts(cub, monkeypatch):
    for group, methods, occupancy in (("step2_single", SINGLES, 3), ("step2_combo", COMBOS, 2)):
        queue = _generate(cub, monkeypatch, group)
        assert (queue.per_gpu, queue.gpus, queue.num_workers, queue.output_dir) == (occupancy, [0, 1, 2, 3], 4, cub.out)
        assert len(queue.jobs) == (20 if methods == SINGLES else 8)
        names = [f"cub_mnv3l_{m}_x{int(x*100)}_s{s}" for m in methods for x in MULTIPLIERS for s in SEEDS]
        assert [job["run_name"] for job in queue.jobs] == names
        for job in queue.jobs:
            cfg = train.validate_config(job["config_path"])
            m, s = cfg["method"], cfg["seed"]
            x = 0.25 if "_x25_" in job["run_name"] else 1.
            g = cub.gs[s]
            expected = {**g, "method": m, "run_name": job["run_name"], "output_dir": str(cub.out)}
            rank = m.removeprefix("replay_")
            if m in COMBOS:
                source = cub.runs / f"single_image_region_dev/cub_mnv3l_crop_replay_x25_s{s}/config.json"
                replay = json.loads(source.read_bytes())
                expected.update(coef_a=replay["coef_a"], coef_b=cub.ratios[rank]*x,
                                region_targets_path=replay["region_targets_path"], gradient_scale_path=replay["gradient_scale_path"],
                                edge_targets_path=str(cub.work / "targets/edges.npz"),
                                rank_gradient_scale_path=str(cub.work / "scales" / (rank + ".json")),
                                method_params={**replay["method_params"], "rank_scale_multiplier": x})
            else:
                kind = "edges" if m in SINGLES[:2] else "crop"
                expected.update(coef_a=cub.ratios[m]*x, method_params={"kd_weight": 0.5, "scale_multiplier": x},
                                region_targets_path=str(cub.work / "targets" / (kind + ".npz")),
                                gradient_scale_path=str(cub.work / "scales" / (m + ".json")))
            assert cfg == expected
            single_training.training_objective(cfg)
        mtimes = {f: f.stat().st_mtime_ns for f in (cub.work / "configs").glob("*.json")}
        _generate(cub, monkeypatch, group)
        assert all(f.stat().st_mtime_ns == time for f, time in mtimes.items())
    conflict = cub.work / "configs/cub_mnv3l_replay_edge_rank_x100_s29.json"
    conflict.write_text("{}")
    with pytest.raises(ValueError, match="differs from existing"):
        _generate(cub, monkeypatch, "step2_combo")
    assert conflict.read_text() == "{}"


@pytest.mark.parametrize("artifact,field", [("calibration", "initial_state_sha256"), ("calibration", "image_ids"),
                                          ("replay", "order_sha256"), ("replay", "coef_a")])
def test_generate_refuses_unpaired_inputs(cub, monkeypatch, artifact, field):
    if artifact == "calibration":
        path = cub.work / "scales/edge_rank.json"
    else:
        replay = cub.runs / "single_image_region_dev/cub_mnv3l_crop_replay_x25_s29"
        path = replay / ("history.json" if field == "order_sha256" else "config.json")
    evidence = json.loads(path.read_bytes())
    if field == "order_sha256":
        evidence[-1][field] = "different"
    elif field == "image_ids":
        evidence[field][0].reverse()
    elif field == "coef_a":
        evidence[field] = 2 * evidence[field]
    else:
        evidence[field] = "different"
    write_json(path, evidence)
    with pytest.raises(ValueError, match="differs|differ"):
        _generate(cub, monkeypatch, "step2_combo")
    assert not list((cub.work / "configs").glob("*step2*"))


def test_audit_real_artifact_checks_and_three_decisions(cub, monkeypatch, capsys):
    jobs = [job for group in ("step2_single", "step2_combo") for job in _generate(cub, monkeypatch, group).jobs]
    cub.precheck(passed=True)
    capsys.readouterr()
    cases = [
        ("single_forward", "edge_rank", "replay_region_rank", [(721, 721), (721, 731), (730, 730), (730, 740)]),
        ("replay_combo", "region_rank", "replay_edge_rank", [(720, 720), (719, 741), (718, 718), (723, 723)]),
        ("analysis_paper", "region_rank", "replay_region_rank", [(719, 719), (722, 723), (720, 720), (720, 730)]),
    ]
    for category, single, combo, scores in cases:
        hits = dict(zip((*SINGLES[:2], *COMBOS), scores))
        for job in jobs:
            cfg = train.validate_config(job["config_path"])
            m = cfg["method"]
            count = hits.get(m, (790, 790))[SEEDS.index(cfg["seed"])]
            x = cfg["method_params"].get("rank_scale_multiplier", cfg["method_params"]["scale_multiplier"])
            winner = 1. if m == "edge_rank" else 0.25
            cub.fit(cfg, count if x == winner or m == "region_dkd" else count-1)
        audit.main(["--root", str(cub.root), "--control-dir", str(cub.control), "--step2"])
        result = json.loads(capsys.readouterr().out)
        assert result["main_method"] == category and result["valid_runs"] == 28
        assert len(result["groups"]) == len(result["candidate_scores"]) == 14
        assert (result["single_forward_candidate"], result["replay_combo_candidate"]) == (single, combo)
        assert result["selected_method"] == {"single_forward": single, "replay_combo": combo, "analysis_paper": None}[category]
        for m in (*SINGLES, *COMBOS):
            record = result["methods"][m]
            selected = 1. if m == "edge_rank" else 0.25
            assert record["selected_candidate"] == f"{m}_x{int(100*selected)}"
            rank = m.removeprefix("replay_")
            if m in COMBOS:
                assert record["coef_a"] == cub.ratios["crop_replay"]*0.25
                assert record["coef_b"] == cub.ratios[rank]*selected
            else:
                assert record["coef_a"] == cub.ratios[m]*selected
            pair = hits.get(m, (790, 790))
            assert record["macro_recall_by_seed"] == [n/1000 for n in pair]
            assert record["mean_macro_recall"] == sum(pair)/2000
            for field, baseline in (("vs_G", (699, 701)), ("vs_replay", (718, 722))):
                delta = [a-b for a, b in zip(pair, baseline)]
                assert record[field] == {"by_seed_pp": [n/10 for n in delta], "mean_pp": sum(delta)/20}
    cub.precheck(passed=False)
    result = audit.step2(cub.root)
    assert result["single_forward_candidate"] == "region_uniform" and not result["pixel_precheck_passed"]
    bad = cub.out / "cub_mnv3l_replay_edge_rank_x100_s29/run_record.json"
    record = json.loads(bad.read_bytes())
    record["input_sha256"]["rank_gradient_scale_path"] = hashlib.sha256(b"another method").hexdigest()
    write_json(bad, record)
    with pytest.raises(ValueError, match="input hashes"):
        audit.step2(cub.root)
