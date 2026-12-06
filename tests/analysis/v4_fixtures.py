"""Local synthetic v4 inputs, generated training jobs and their selected validation artifacts."""
from pathlib import Path

import numpy as np
import torch

from analysis.ravd_step3.matrix import read_json
from experiments.ravd import evaluate, freeze, freeze_v4, single_v4_jobs, train
from experiments.ravd.data.dataset import file_sha256
from tests.ravd._support import make_job
from tests.ravd.test_single_v4_jobs import make_matrix
from .fixtures import TinyStudent


SEEDS = [613, 727, 839, 947, 1051]
MAIN, COMP, SDD = "replay_region_ret", "crop_replay", "region_sdd"
FIXED, DONOR = "replay_region_ret_vfixed", "replay_region_ret_donor"
METHODS = {"main": MAIN, "comparator": COMP, "strongest_aircraft": SDD,
           "fixed_mismatch": FIXED, "cross_image_donor": DONOR}


class Case:
    def __init__(self, root):
        self.root = root
        self.registration = root / "records" / "prereg.json"
        self.spec = root / "prereg_spec_v4.json"
        self.build_spec = root / "unlock_spec_v4.json"
        self.frozen, self.token = root / "frozen.json", root / "TEST_UNLOCK"
        self.out = root / "analysis" / "ravd_v4"
        self.common = ["--work", str(root), "--preregistration", str(self.registration)]
        self.manifests = []
        dev_paths, full_paths = {}, {}
        self.base = make_job(root, n_val=4)
        catalog = read_json(self.base["manifest_path"])
        for dataset in ("cub", "aircraft"):
            full, dev = root / f"{dataset}-full.json", root / f"{dataset}-dev.json"
            evaluate.write_json(full, {**catalog, "dataset": dataset})
            evaluate.write_json(dev, {**catalog, "dataset": dataset,
                                      "records": [r for r in catalog["records"] if r["split"] != "test"]})
            self.manifests.extend(["--test-manifest", f"{dataset}={full}"])
            full_paths[dataset], dev_paths[dataset] = full.name, dev

        self.source = make_matrix(root, dev_manifests=dev_paths, image_root=self.base["image_root"])
        assert single_v4_jobs.main(["configs", str(self.source.spec), str(self.source.prereg)]) == 0
        self.index = self.source.work / "step4_job_configs.json"
        self.cfg = {}
        for members in read_json(self.index).values():
            for path in members:
                cfg = read_json(path)
                self.cfg[cfg["dataset"], cfg["run_name"].split("_")[2], cfg["method"], cfg["seed"]] = cfg
        evaluate.write_json(root / "stop.json", {"kind": "stop-rule", "result": {"decision": "stop"}})
        (root / "diagnostics.md").write_text("合成验证诊断\n")
        evaluate.write_json(self.spec, {
            "label": "v4", "manifests": full_paths, "step3_spec": self.source.spec.name,
            "job_configs": str(self.index), "validation_gate": {"enabled": True},
            "origin": {"v3_preregistration": self.source.prereg.name, "v3_stop_report": "stop.json",
                       "exploratory_diagnostics": "diagnostics.md"}})

    def register(self, *, enabled=True):
        spec = read_json(self.spec)
        spec["validation_gate"] = {"enabled": enabled}
        evaluate.write_json(self.spec, spec)
        assert freeze_v4.main(["preregister", "--spec", str(self.spec), "--out", str(self.registration)]) == 0
        self.reg, _ = freeze_v4.load_preregistration(self.registration)

    def synthetic_runs(self):
        for (_, student, method, _), cfg in self.cfg.items():
            directory = self.directory(cfg)
            directory.mkdir(parents=True)
            evaluate.write_json(directory / "config.json", cfg)
            evaluate.write_json(directory / "run_record.json", {
                "status": "completed", "config_sha256": train.config_sha256(cfg),
                "code_sha256": self.reg["code"]["sha256"],
                "input_sha256": {"manifest_path": file_sha256(cfg["manifest_path"])}, "selected_epoch": 1})
            torch.save({"epoch": 1, "model_state_dict": TinyStudent().state_dict()}, directory / "selected.pt")
            self.predict(cfg, method == (MAIN if student == "mnv3l" else COMP))

    def save(self):
        self.registration.write_bytes(freeze.canonical_bytes(self.reg))

    @staticmethod
    def directory(cfg):
        return Path(cfg["output_dir"]) / cfg["run_name"]

    def predict(self, cfg, correct):
        rows = [r for r in read_json(cfg["manifest_path"])["records"] if r["split"] == "val"]
        y = np.asarray([r["label"] for r in rows])
        chosen = np.where(correct, y, (y + 1) % 3)
        directory = self.directory(cfg)
        evaluate.write_predictions(directory / "val_predictions_selected.npz", {
            "image_ids": np.array([r["image_id"] for r in rows]), "labels": y, "fused_probs": np.eye(3)[chosen] * .7 + .1})
        recall = np.mean([(chosen[y == c] == c).mean() for c in np.unique(y)])
        evaluate.write_json(directory / "history.json", [
            {"epoch": i + 1, "train_seconds": 1.0, "val_seconds": .5, "val_metrics": {"macro_recall": recall}}
            for i in range(cfg["epochs"])])

    def zero_gate(self):
        for seed in SEEDS:
            for method, winning_seed in ((MAIN, SEEDS[0]), (COMP, SEEDS[1])):
                self.predict(self.cfg["cub", "mnv3l", method, seed], seed == winning_seed)

    def unlock_spec(self, configs=None):
        configs = self.cfg.values() if configs is None else configs
        return {"label": "v4", "preregistration": str(self.registration), "work": str(self.root),
                "test_checkpoints": [{"config": str(self.directory(cfg) / "config.json"),
                                      "checkpoint": str(self.directory(cfg) / "selected.pt")} for cfg in configs]}

    def authorize(self, configs=None):
        evaluate.write_json(self.build_spec, self.unlock_spec(configs))
        assert freeze_v4.main(["build", "--spec", str(self.build_spec), "--out", str(self.frozen)]) == 0
        assert freeze_v4.main(["unlock", "--frozen", str(self.frozen), "--out", str(self.token)]) == 0
        return ["--frozen", str(self.frozen), "--unlock", str(self.token)]

    def result(self, stem):
        return read_json(self.out / f"{stem}.json")["result"]
