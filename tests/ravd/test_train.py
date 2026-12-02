from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random

import numpy as np
import pytest
import torch
from torch import nn

from experiments.ravd import train
from experiments.ravd.data.dataset import RAVDDataset, epoch_order, make_loader
from experiments.ravd.objectives import build_objective
from tests.ravd.test_train_integration import make_job


class StubStudent(nn.Module):
    def __init__(self, num_classes, backbone, pretrained_state=None, *, trainable_stages=None):
        super().__init__()
        self.encoder = nn.Linear(3, 4)
        if pretrained_state is not None:
            self.encoder.load_state_dict(torch.load(pretrained_state, map_location="cpu", weights_only=True))
        self.encoder.bias.requires_grad_(False)
        self.overview_head = nn.Linear(4, num_classes)
        self.detail_features = nn.Sequential(nn.Linear(4, 5), nn.Tanh())
        self.detail_values = nn.Linear(5, num_classes)
        self.detail_scores = nn.Linear(5, num_classes)

    def forward(self, views):
        features = self.encoder(views[:, :, :, 0, 0])
        s_over = self.overview_head(features[:, 0])
        details = self.detail_features(features[:, 1:])
        values = self.detail_values(details)
        attention = self.detail_scores(details).softmax(1)
        return {"s_over": s_over, "s_det": values, "attention": attention,
                "pooled": (values * attention).sum(1)}


def _run(config):
    return train.run_training(config, device="cpu", num_workers=0, student_factory=StubStudent)


def _initial(config):
    torch.manual_seed(config["seed"])
    return StubStudent(3, config["student_backbone"], config["pretrained_state_path"])


def test_config_schema_and_canonical_digest(tmp_path):
    config = make_job(tmp_path)
    assert train.validate_config(config) == config
    for key in config:
        with pytest.raises(ValueError, match=key):
            train.validate_config({k: v for k, v in config.items() if k != key})
    with pytest.raises(ValueError, match="extra"):
        train.validate_config({**config, "extra": True})
    for updates, field in [({"trainable_stages": []}, "trainable_stages"),
                           ({"student_backbone": "resnet18"}, "trainable_stages"),
                           ({"student_backbone": "resnet18", "trainable_stages": ["conv1"]}, "trainable_stages"),
                           ({"method_params": []}, "method_params"),
                           ({"selection_metric": "nll"}, "selection_metric"), ({"drop_last": 1}, "drop_last"),
                           ({"run_name": "../outside"}, "run_name"), ({"method": "C_w"}, "weight_table_path"),
                           ({"weight_table_path": "unused.npz"}, "weight_table_path")]:
        with pytest.raises(ValueError, match=field):
            train.validate_config({**config, **updates})
    for stages in ([], ["layer3", "layer4"]):
        train.validate_config({**config, "student_backbone": "resnet18", "trainable_stages": stages})
    config["run_name"] = "测试"
    body = {k: v for k, v in config.items() if k != "output_dir"}
    expected = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert train.config_sha256(config) == expected
    assert train.config_sha256(dict(reversed(list(config.items())), output_dir="/other")) == expected
    assert train.config_sha256({**config, "seed": 29}) != expected


def test_determinism_flags_and_cuda_environment(monkeypatch):
    monkeypatch.delenv("CUBLAS_WORKSPACE_CONFIG", raising=False)
    with pytest.raises(RuntimeError, match="CUBLAS_WORKSPACE_CONFIG"):
        train.apply_determinism("cuda:0")
    monkeypatch.setenv("CUBLAS_WORKSPACE_CONFIG", ":16:8")
    with pytest.raises(RuntimeError, match="4096"):
        train.apply_determinism("cuda:1")
    train.apply_determinism("cpu")
    assert torch.are_deterministic_algorithms_enabled()
    assert torch.get_num_threads() == 2
    assert not torch.backends.cudnn.benchmark
    assert not torch.backends.cudnn.allow_tf32 and not torch.backends.cuda.matmul.allow_tf32


def test_view_target_logits_config_and_training_provenance(tmp_path):
    config = make_job(tmp_path)
    config.update(epochs=1, lr_head=0, lr_encoder=0)
    field = "view_target_logits_path"
    for bad in (None, "", "   ", 17, "a\0b"):
        with pytest.raises(ValueError, match=field):
            train.validate_config({**config, field: bad})
    path = tmp_path / "oof_view_logits.npz"
    for method in ("L", "A", "Vmean", "weighted", "C_w"):
        with pytest.raises(ValueError, match=field):
            train.validate_config({**config, field: str(path), "method": method,
                                   "weight_table_path": "w.npz" if method in ("weighted", "C_w") else None})
    normal_inputs = _run(config)["input_sha256"]
    assert set(normal_inputs) == {"manifest_path", "teacher_global_cache", "teacher_view_cache",
                                  "formal_head_path", "weight_table_path", "pretrained_state_path",
                                  "teacher_global_cache_sidecar", "teacher_view_cache_sidecar"}
    data = RAVDDataset(config, "train")
    np.savez(path, image_ids=data.image_ids, logits=-data.t_views.numpy(), tau_per_image=np.full(len(data), 2))
    oof = {**config, field: str(path), "run_name": "B_oof"}
    record = _run(oof)
    assert record["status"] == "completed" and record["config_sha256"] == train.config_sha256(oof)
    assert record["input_sha256"] == {**normal_inputs, field: hashlib.sha256(path.read_bytes()).hexdigest()}
    terms = []
    for job in (config, oof):
        history = json.loads((Path(job["output_dir"]) / job["run_name"] / "history.json").read_bytes())
        terms.append(history[0]["loss_components"])
    formal, cross_fitted = terms
    assert formal.keys() == cross_fitted.keys() == {"H", "K", "V", "total"}
    assert (formal["H"], formal["K"]) == (cross_fitted["H"], cross_fitted["K"])
    assert formal["V"] != cross_fitted["V"]


def test_paired_runs_initialization_batching_and_artifacts(tmp_path):
    template = make_job(tmp_path)
    ids = RAVDDataset(template, "train").image_ids
    table = tmp_path / "weights.npz"
    np.savez(table, image_ids=ids, weights=np.linspace(0.1, 1.9, len(ids) * 9).reshape(-1, 9))
    histories, hashes = [], []
    for method in ("A", "C_w"):
        config = {**template, "run_name": method, "method": method}
        if method == "C_w":
            config["weight_table_path"] = str(table)
        directory = Path(config["output_dir"]) / method
        record = _run(config)
        assert {p.name for p in directory.iterdir()} == {
            "config.json", "history.json", "run_record.json", "selected.pt", "last.pt", "val_predictions_selected.npz"}
        assert json.loads((directory / "config.json").read_text()) == config
        assert json.loads((directory / "run_record.json").read_text()) == record
        assert record["status"] == "completed" and record["config_sha256"] == train.config_sha256(config)
        initial = _initial(config)
        tensor_bytes = b"".join(t.numpy().tobytes() for _, t in sorted(initial.state_dict().items()))
        expected_hash = hashlib.sha256(tensor_bytes).hexdigest()
        assert record["initial_state_sha256"] == expected_hash
        hashes.append(record["initial_state_sha256"])
        assert (record["device"], record["torch_version"]) == ("cpu", str(torch.__version__))
        assert record["cuda_version"] == torch.version.cuda and record["cudnn_version"] == torch.backends.cudnn.version()
        assert record["gpu_name"] is record["gpu_uuid"] is None and record["peak_memory_bytes"] == 0
        root = Path(train.__file__).parent
        files = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*.py")}
        assert record["code_files_sha256"] == files
        assert record["code_sha256"] == hashlib.sha256(
            json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        for key in ("manifest_path", "teacher_global_cache", "teacher_view_cache", "formal_head_path",
                    "pretrained_state_path"):
            assert record["input_sha256"][key] == hashlib.sha256(Path(config[key]).read_bytes()).hexdigest()
        assert record["input_sha256"]["weight_table_path"] == (
            hashlib.sha256(table.read_bytes()).hexdigest() if method == "C_w" else None)
        for key in ("teacher_global_cache", "teacher_view_cache"):
            sidecar = Path(config[key]).with_suffix(".json")
            assert record["input_sha256"][key + "_sidecar"] == hashlib.sha256(sidecar.read_bytes()).hexdigest()

        history = json.loads((directory / "history.json").read_text())
        assert len(history) == 2
        for epoch, entry in enumerate(history, 1):
            assert (entry["epoch"], entry["steps"], entry["samples"]) == (epoch, 3, 5)
            order = np.random.Generator(np.random.PCG64(np.random.SeedSequence([config["seed"], epoch]))).permutation(5)
            assert entry["order_sha256"] == hashlib.sha256(order.astype("<i8").tobytes()).hexdigest()
            assert set(entry["val_metrics"]) == {"accuracy", "macro_recall", "nll"}
            assert set(entry["loss_components"]) == ({"total", "H", "K"} | ({"V", "R"} if method == "C_w" else set()))
            assert np.isfinite(list(entry["loss_components"].values())).all()
            assert 0 < entry["wall_seconds"] <= record["total_seconds"]
            assert 0 < entry["train_seconds"] and 0 < entry["val_seconds"]
            assert entry["train_seconds"] + entry["val_seconds"] <= entry["wall_seconds"]
        histories.append([row["order_sha256"] for row in history])
        best = max(history, key=lambda row: row["val_metrics"][config["selection_metric"]])
        selected = torch.load(directory / "selected.pt", weights_only=True)
        last = torch.load(directory / "last.pt", weights_only=True)
        assert selected["epoch"] == record["selected_epoch"] == best["epoch"]
        assert last["history"] == history and last["epoch"] == 2
        assert last["model_state_dict"].keys() == initial.state_dict().keys()
        assert torch.equal(last["model_state_dict"]["encoder.bias"], initial.encoder.bias)
        assert not torch.equal(last["model_state_dict"]["encoder.weight"], initial.encoder.weight)
        groups = last["optimizer_state_dict"]["param_groups"]
        assert [g["lr"] for g in groups] == [config["lr_head"], config["lr_encoder"]]
        assert [g["weight_decay"] for g in groups] == [config["weight_decay"]] * 2
        assert [len(g["params"]) for g in groups] == [8, 1]
        assert {int(s["step"]) for s in last["optimizer_state_dict"]["state"].values()} == {6}
        rng = last["rng_state"]
        torch.Generator().set_state(rng["torch"])
        np.random.RandomState(0).set_state(rng["numpy"])
        random.Random(0).setstate(rng["python"])
        assert rng["cuda"] is None
        initial.load_state_dict(selected["model_state_dict"])
        loader = make_loader(RAVDDataset(config, "val"), 2, num_workers=0)
        arrays, metrics = train.evaluate_model(initial, loader, "cpu")
        assert metrics == best["val_metrics"]
        with np.load(directory / "val_predictions_selected.npz") as saved:
            assert set(saved.files) == {"image_ids", "labels", "s_over", "pooled", "fused_probs"}
            for key, array in arrays.items():
                np.testing.assert_array_equal(saved[key], array)
    assert hashes[0] == hashes[1] and histories[0] == histories[1]


def test_metric_choice_with_tied_accuracy_and_improved_macro_recall(tmp_path):
    config = make_job(tmp_path, n_train=2, n_val=4)
    # Validation truth in manifest order is [0, 0, 1, 2].
    votes = torch.tensor([[0, 0, 2, 1], [1, 1, 1, 2]])

    class EpochStudent(StubStudent):
        def train(self, mode=True):
            if not mode:
                self.validation_epoch = getattr(self, "validation_epoch", -1) + 1
                self.position = 0
            return super().train(mode)

        def forward(self, views):
            if self.training:
                return super().forward(views)
            choice = votes[self.validation_epoch, self.position:self.position + len(views)]
            self.position += len(views)
            logits = torch.nn.functional.one_hot(choice, 3).float()
            details = logits[:, None].expand(-1, 9, -1)
            return {"s_over": logits, "s_det": details, "pooled": logits,
                    "attention": torch.full_like(details, 1 / 9)}

    for metric, selected in (("accuracy", 1), ("macro_recall", 2)):
        job = {**config, "run_name": metric, "selection_metric": metric}
        record = train.run_training(job, num_workers=0, device="cpu", student_factory=EpochStudent)
        assert record["selected_epoch"] == selected
        directory = Path(job["output_dir"]) / metric
        assert torch.load(directory / "selected.pt", weights_only=True)["epoch"] == selected
        history = json.loads((directory / "history.json").read_text())
        assert [r["val_metrics"]["accuracy"] for r in history] == [0.5, 0.5]
        assert [r["val_metrics"]["macro_recall"] for r in history] == [1 / 3, 2 / 3]
        with np.load(directory / "val_predictions_selected.npz") as selected_predictions:
            np.testing.assert_array_equal(selected_predictions["fused_probs"].argmax(1), votes[selected - 1].numpy())


def test_tie_selects_first_and_epoch_means_weight_each_photograph(tmp_path):
    config = make_job(tmp_path)
    params = {"score_type": "max", "score_T": 1.2, "lower": 0.2, "calib_upper": 0.6, "upper": 0.8,
              "apply_to": "all", "epsilon": 0.1, "denominator": "kept"}
    config.update(method="ferkd", method_params=params, lr_head=0.0, lr_encoder=0.0, selection_metric="accuracy")
    assert _run(config)["selected_epoch"] == 1
    directory = Path(config["output_dir"]) / config["run_name"]
    assert torch.load(directory / "selected.pt", weights_only=True)["epoch"] == 1
    last = torch.load(directory / "last.pt", weights_only=True)
    assert last["epoch"] == 2
    first, second = last["history"]
    assert first["val_metrics"] == second["val_metrics"]
    data, model = RAVDDataset(config, "train"), _initial(config)
    objective = build_objective("ferkd", params, config["coef_a"], config["coef_b"])
    for entry in last["history"]:
        epoch = entry["epoch"]
        order = epoch_order(len(data), config["seed"], epoch)
        expected = {key: 0.0 for key in ("H", "K", "ferkd", "total")}
        counts = {key: 0 for key in ("dropped", "calibrated", "kept")}
        for batch in make_loader(data, 2, order=order, num_workers=0):
            loss, terms = objective(model(batch["views"]), batch, epoch)
            terms["total"] = loss.item()
            for key in expected:
                expected[key] += len(batch["y"]) * terms[key]
            for key in counts:
                counts[key] += terms[key]
        assert entry["loss_components"] == {k: v / len(data) for k, v in expected.items()}
        assert entry["ferkd_counts"] == counts and sum(counts.values()) == 10 * len(data)


def test_completed_skips_and_conflicting_config_cannot_overwrite(tmp_path):
    config = make_job(tmp_path)
    record = _run(config)
    directory = Path(config["output_dir"]) / config["run_name"]
    original = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in directory.iterdir()}
    Path(config["pretrained_state_path"]).unlink()

    def forbidden(**kwargs):
        pytest.fail("a terminal job constructed a student")

    assert train.run_training(config, student_factory=forbidden, device="cpu", num_workers=0) == record
    with pytest.raises(ValueError, match="different config_sha256"):
        _run({**config, "lr_head": 0.7})
    assert {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in directory.iterdir()} == original


def test_nan_stops_before_backward_or_retry_and_writes_partial_history(tmp_path):
    config = make_job(tmp_path)
    calls = []

    class NanStudent(StubStudent):
        def forward(self, views):
            calls.append(self.training)
            out = super().forward(views)
            if len(calls) == 2:
                out["s_over"] = out["s_over"] * float("nan")
                out["s_over"].register_hook(lambda _: pytest.fail("backward on non-finite loss"))
            return out

    record = train.run_training(config, num_workers=0, device="cpu", student_factory=NanStudent)
    assert record["status"] == "nan" and record["selected_epoch"] is None
    directory = Path(config["output_dir"]) / config["run_name"]
    assert json.loads((directory / "run_record.json").read_text()) == record
    entry, = json.loads((directory / "history.json").read_text())
    assert (entry["epoch"], entry["steps"], entry["samples"], entry["failed_batch"]) == (1, 1, 2, 2)
    assert "total" in entry["nonfinite"] and entry["val_metrics"] is None
    assert not (directory / "last.pt").exists() and not (directory / "selected.pt").exists()
    assert train.run_training(config, num_workers=0, device="cpu", student_factory=NanStudent) == record
    assert calls == [True, True]


def test_cli_reads_json_and_runtime_options(tmp_path, monkeypatch, capsys):
    config = make_job(tmp_path)
    config.update(epochs=1, drop_last=True)
    path = tmp_path / "job.json"
    path.write_text(json.dumps(config))
    run = train.run_training

    def run_stub(path, *, device, num_workers):
        assert device == "cpu" and num_workers == 0
        return run(path, device=device, num_workers=num_workers, student_factory=StubStudent)

    monkeypatch.setattr(train, "run_training", run_stub)
    train.main(["--config", str(path), "--device", "cpu", "--num-workers", "0"])
    assert json.loads(capsys.readouterr().out)["status"] == "completed"
    entry, = json.loads((Path(config["output_dir"]) / config["run_name"] / "history.json").read_text())
    assert (entry["steps"], entry["samples"]) == (2, 4)
