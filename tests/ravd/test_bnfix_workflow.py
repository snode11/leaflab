from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest
import torch
from torch import nn

from analysis.ravd_replay import bnfix_checks as checks, bnfix_jobs as jobs, bnfix_schedule as scheduler
from analysis.ravd_replay import bnfix_smoke as smoke, bnfix_summary as summary, jobs_c
from analysis.ravd_replay.bn_diagnostic import read
from experiments.ravd import evaluate, train
from tests.ravd.test_ravd_replay_jobs_eval import d1_d3_env, diag_spec_fixture


@pytest.fixture
def matrix(tmp_path, d1_d3_env):
    spec = jobs_c.SpecC(d1_d3_env[2])
    jobs_c.write_jobs(spec, include_e3=False)
    output = tmp_path / "work"
    source = output / "e4"
    inventory = []
    for job in jobs_c.e4_jobs():
        config = read(spec.work / (job.run_name + ".json"))
        directory = source / job.run_name
        directory.mkdir(parents=True)
        evaluate.write_json(directory / "config.json", config)
        inventory.append({"run": job.run_name, "dataset": job.dataset, "arm": job.arm, "seed": job.seed,
                          "final_epoch": 60, "sizes": {"last.pt": 100}})
    path = tmp_path / "inventory.json"
    evaluate.write_json(path, {"directory": str(source), "runs": inventory})
    return jobs.generate(source, path, output / "configs")


def test_generator_only_changes_contract_keys(matrix):
    rows = jobs.load_jobs(matrix)
    assert len(rows) == 30 and sum(row["group"] == "val_recal" for row in rows) == 20
    for row in rows:
        cfg = read(matrix.parent / row["config"])
        old = read(Path(row["original_last"]).parent / "config.json")
        assert row["original_run"] == old["run_name"]
        assert row["run_name"] == f"bnfix_{row['group']}_{row['dataset']}_dinov2_mnv3l_{row['arm']}_s{row['seed']}"
        assert set(cfg) - old.keys() == {"crop_bn_mode", "val_bn_recal", "selection_source"}
        assert {k for k in old if cfg[k] != old[k]} == {"run_name"}
        expected = ("recal", "frozen") if row["group"] == "val_recal" else ("raw", "batch_stats")
        assert cfg["val_bn_recal"] and (cfg["selection_source"], cfg["crop_bn_mode"]) == expected
        assert row["group"] == "val_recal" or row["arm"] == "crop_replay"


@pytest.mark.parametrize("field", ["state", "loss_components", "val_metrics_raw"])
def test_smoke_detects_one_bit(tmp_path, field):
    old, new = (tmp_path / name for name in ("old", "new"))
    row = {"epoch": 1, "loss_components": {"total": 1.}, "val_metrics": {"macro_recall": 0.}}
    for d in (old, new):
        d.mkdir()
        evaluate.write_json(d / "history.json", [row if d == old else {**row, "val_metrics_raw": row["val_metrics"]}])
        torch.save({"epoch": 1, "model_state_dict": {"bn": torch.tensor([0.])}}, d / "last.pt")
    assert checks.compare_trajectory(old, new, 1, old / "last.pt")["state_tensors"] == 1
    if field == "state":
        torch.save({"epoch": 1, "model_state_dict": {"bn": torch.tensor([-0.])}}, new / "last.pt")
    else:
        history = read(new / "history.json")
        key, = history[0][field]
        history[0][field][key] = np.nextafter(history[0][field][key], np.inf)
        evaluate.write_json(new / "history.json", history)
    with pytest.raises(ValueError, match="differs"):
        checks.compare_trajectory(old, new, 1, old / "last.pt")


def test_crop_audit_checks_every_buffer_and_detects_writes():
    model = nn.Sequential(*(nn.BatchNorm1d(2) for _ in range(46))).train()
    audit = smoke.CropAudit()
    audit.attach(model, 9)
    for bn in model:
        bn.track_running_stats = False
    model(torch.randn(9, 2))
    assert audit.report()["buffer_comparisons"] == 46 * 3
    model[17].track_running_stats = True
    with pytest.raises(ValueError, match="crop BN buffers changed"):
        model(torch.randn(9, 2))
    assert [2, "17", "num_batches_tracked"] in audit.differences


@pytest.mark.parametrize("corrupt", [False, True])
def test_smoke_gates_segments_archived_e4_and_all_crop_steps(matrix, tmp_path, monkeypatch, corrupt):
    class Student(nn.Module):
        def __init__(self, num_classes, **kwargs):
            super().__init__()
            self.freeze_bn = False
            self.encoder = nn.Sequential(nn.Conv2d(3, 2, 1), *(nn.BatchNorm2d(2) for _ in range(46)))
            self.overview_head = nn.Linear(2, num_classes)

        def forward_with_features(self, views):
            features = self.encoder(views[:, 0])
            logits = self.overview_head(features.mean((-1, -2)))
            return {"s_over": logits, "pooled": logits}, features

        def forward(self, views):
            return self.forward_with_features(views)[0]

    class Images:
        num_classes = 3

        def __init__(self, cfg, split="train"):
            self.arm = cfg["method"]
            self.split = split
            self.image_ids = [str(i) for i in range(13 if split == "train" else 3)]

        def __len__(self):
            return len(self.image_ids)

        def __getitem__(self, i):
            view = torch.arange(48, dtype=torch.float32).reshape(1, 3, 4, 4) / 20 + i
            sample = {"views": view, "image_id": str(i), "y": i % 3}
            if self.split == "train":
                sample.update(t_glob=torch.zeros(3), region_targets=torch.full((9, 3), 1/3))
                if self.arm == "crop_replay":
                    sample["crop_views"] = view.repeat(9, 1, 1, 1) * 2
                else:
                    sample["region_boxes"] = torch.tensor([[0., 0., 1., 1.]]).repeat(9, 1)
            return sample

    monkeypatch.setattr(smoke.students, "build_student", Student)
    monkeypatch.setattr(smoke.bn_recal, "development_images", Images)
    monkeypatch.setattr(train, "RAVDDataset", Images)
    monkeypatch.setattr(train.single_training, "SingleImageTrainingData", Images)
    monkeypatch.setattr(train.single_training, "check_calibrations", lambda cfg: None)
    monkeypatch.setattr(train, "_provenance", lambda cfg, device: {"config_sha256": train.config_sha256(cfg)})

    for row in jobs.load_jobs(matrix):
        if (row["dataset"], row["seed"], row["group"]) != ("aircraft", 101, "val_recal"):
            continue
        archive = Path(row["original_last"]).parent
        cfg = read(archive / "config.json")
        train.run_training(cfg, run_root=tmp_path / "reference", stop_after=2, device="cpu", num_workers=0,
                           student_factory=Student)
        history = read(tmp_path / "reference" / "smoke_2" / cfg["run_name"] / "history.json")
        if corrupt and row["arm"] == "region_uniform":
            history[1]["val_metrics"]["nll"] += 1.
        evaluate.write_json(archive / "history.json", history)

    ends = []

    def launch(cmd, *, check):
        assert cmd[:4] == [smoke.sys.executable, "-m", "analysis.ravd_replay.bnfix_smoke", "--segment-worker"]
        config, root, end, device, workers = cmd[4:]
        assert check and (device, workers) == ("cpu", "0")
        cfg = read(config)
        assert (cfg["method"], cfg["selection_source"], cfg["crop_bn_mode"]) == ("crop_replay", "recal", "frozen")
        ends.append(int(end))
        assert smoke.main(cmd[3:]) == 0
        if corrupt and end == "2":
            (Path(root) / cfg["run_name"] / "selected.pt").write_bytes(b"changed")

    monkeypatch.setattr(smoke.subprocess, "run", launch)
    work = tmp_path / "smoke"
    assert smoke.main([str(matrix), str(work), "--device", "cpu", "--workers", "0"]) == int(corrupt)
    report = read(work / "smoke.json")
    assert report["passed"] == (not corrupt), report.get("error")
    pairs = report["pairs"]
    assert pairs.keys() == {"crop_replay", "region_uniform", "segmented", "archived_e4"}
    assert ends == [1, 2]
    assert pairs["segmented"]["passed"] == pairs["archived_e4"]["passed"] == (not corrupt)
    if corrupt:
        assert "selected.pt" in pairs["segmented"]["error"]
        assert "region_uniform epoch 2 val_metrics" in pairs["archived_e4"]["error"]
    else:
        assert pairs["archived_e4"]["arms"] == ["crop_replay", "region_uniform"]
        assert pairs["segmented"]["through_epoch"] == [1, 2]
    assert report["crop_bn_batch"]["buffer_comparisons"] == 2 * 46 * 3
    assert report["finite_loss_epochs"] == 2


def test_scheduler_refuses_failed_smoke_and_releases_locks(matrix, tmp_path, monkeypatch):
    released = []
    @contextmanager
    def locks(*args):
        try:
            yield {0: "gpu"}
        finally:
            released.append(True)

    class Failed:
        def poll(self):
            return 1
        def wait(self, **kwargs):
            return 1

    monkeypatch.setattr(scheduler, "card_locks", locks)
    monkeypatch.setattr(scheduler, "launch", lambda *args, **kwargs: Failed())
    monkeypatch.setattr(scheduler, "schedule", lambda *args: pytest.fail("gate opened"))
    work = tmp_path / "queue"
    with pytest.raises(RuntimeError, match="smoke gate failed"):
        scheduler.main([str(matrix), str(work), str(tmp_path)])
    assert released and (work / "STOP.json").is_file() and not (work / "runs").exists()


def test_scheduler_tunes_comparable_jobs_and_redistributes_on_oom(tmp_path, monkeypatch):
    rows = [{"run_name": f"job{i}", "group": "val_recal", "arm": "crop_replay", "dataset": "cub",
             "config": f"job{i}.json"} for i in range(10)]
    class Done:
        pid = 999
        def __init__(self, rc):
            self.returncode = rc
        def poll(self):
            return self.returncode
        def wait(self, **kwargs):
            return self.returncode

    journal = []
    class Log:
        def event(self, action, **info):
            journal.append({"action": action, **info})

    def launch(cmd, uuid, log):
        name = Path(cmd[2]).stem
        end, gpu = int(cmd[4]), int(cmd[6])
        if gpu == 1:
            return Done(75)
        directory = tmp_path / "runs" / name
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "history.json"
        history = read(path) if path.exists() else []
        # Four simultaneous streams saturate the card, so the measured optimum is three.
        concurrent = sum(e["action"] == "start" and e["gpu"] == gpu and e["concurrency"] >= 4 for e in journal)
        for epoch in range(len(history) + 1, end + 1):
            history.append({"epoch": epoch, "samples": 12, "wall_seconds": 10 if concurrent else 1})
        evaluate.write_json(path, history)
        evaluate.write_json(directory / "run_record.json", {"peak_memory_bytes": 1024**3})
        return Done(0)

    monkeypatch.setattr(scheduler, "launch", launch)
    monkeypatch.setattr(scheduler, "gpu_memory", lambda uuid: (44 * 1024**3, 0))
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    scheduler.schedule(rows, tmp_path, {0: "A", 1: "B"}, 0, Log())
    decisions = [(e["concurrency"], e["decision"]) for e in journal if e["action"] == "wave"]
    assert {(1, "increase"), (2, "increase"), (3, "increase"), (4, "rollback"), (1, "oom_rollback")} <= set(decisions)
    assert any(e["action"] == "rebalance" for e in journal)
    assert all(len(read(tmp_path / "runs" / r["run_name"] / "history.json")) == 60 for r in rows)


def test_scheduler_uses_full_stride_on_partial_wave_and_cleans_up_on_launch_error(tmp_path, monkeypatch):
    # Partial wave (len(names) < cap.limit) while probing must use stride=5 instead of getting stuck at stride=1.
    rows = [{"run_name": f"job{i}", "group": "val_recal", "arm": "crop_replay", "dataset": "cub",
             "config": f"job{i}.json"} for i in range(2)]
    strides = []

    class Delayed:
        pid = 100
        def __init__(self, ticks):
            self.ticks = ticks
            self.returncode = None
        def poll(self):
            if self.ticks > 0:
                self.ticks -= 1
                return None
            self.returncode = 0
            return 0
        def wait(self, **kwargs):
            self.returncode = 0
            return 0

    class Log:
        def event(self, action, **info):
            if action == "start":
                strides.append((info["gpu"], info["concurrency"], info["through_epoch"] - info["start_epoch"] + 1))

    def launch(cmd, uuid, log):
        name = Path(cmd[2]).stem
        end, gpu = int(cmd[4]), int(cmd[6])
        directory = tmp_path / "runs" / name
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "history.json"
        history = read(path) if path.exists() else []
        for epoch in range(len(history) + 1, end + 1):
            history.append({"epoch": epoch, "samples": 12, "wall_seconds": 1})
        evaluate.write_json(path, history)
        # Keep GPU 1 busy while GPU 0 finishes wave 1 so GPU 0 faces a partial wave (1 < limit 2).
        evaluate.write_json(directory / "run_record.json", {"peak_memory_bytes": 1024**3})
        return Delayed(4 if gpu == 1 else 0)

    monkeypatch.setattr(scheduler, "launch", launch)
    monkeypatch.setattr(scheduler, "gpu_memory", lambda uuid: (44 * 1024**3, 0))
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    scheduler.schedule(rows, tmp_path, {0: "A", 1: "B"}, 0, Log())
    assert any(gpu == 0 and conc == 1 and stride == 5 for gpu, conc, stride in strides)

    # A scheduler-level launch error must release the process it already owns.
    class Running:
        pid = 201
        returncode = None
        def poll(self):
            return None
        def wait(self, **kwargs):
            return 0

    def launch_with_error():
        yield Running()
        raise OSError("process limit reached")

    stopped = []
    monkeypatch.setattr(scheduler, "stop_owned", lambda procs: stopped.append(len(procs)))
    launched = launch_with_error()
    # Force concurrency 2 on GPU 0 directly by launching 2 rows with a patched Capacity starting at limit=2.
    class Two(scheduler.Capacity):
        def __init__(self):
            super().__init__(limit=2, best_rate=10., probing=False)
    monkeypatch.setattr(scheduler, "Capacity", Two)
    monkeypatch.setattr(scheduler, "launch", lambda *args: next(launched))
    with pytest.raises(RuntimeError, match="failed on GPU 0"):
        scheduler.schedule(rows, tmp_path / "ff", {0: "A"}, 0, Log())
    assert stopped == [1]


def test_is_cuda_oom_detects_allocator_and_cudnn_errors():
    assert scheduler._is_cuda_oom(torch.cuda.OutOfMemoryError("CUDA out of memory"))
    assert scheduler._is_cuda_oom(RuntimeError("cuDNN error: CUDNN_STATUS_ALLOC_FAILED"))
    assert not scheduler._is_cuda_oom(RuntimeError("shape mismatch"))


class Tiny(nn.Module):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.bn = nn.BatchNorm1d(3)

    def forward(self, views):
        logits = self.bn(views)
        return {"s_over": logits, "pooled": logits}


class Rows:
    num_classes = 3

    def __len__(self):
        return 3

    def __getitem__(self, i):
        return {"views": torch.eye(3)[i], "y": i, "image_id": str(i)}


def test_summary_cpu_replay_all_jobs_and_failed_report_first_line(matrix, monkeypatch):
    work = matrix.parent.parent
    rows = jobs.load_jobs(matrix)
    monkeypatch.setattr(checks.students, "build_student", Tiny)
    monkeypatch.setattr(checks.bn_recal, "development_images", lambda cfg, split: Rows())
    model = Tiny()
    pred, metrics = evaluate.evaluate_model(model, checks.make_loader(Rows(), 12, num_workers=0), "cpu")
    state = model.state_dict()
    history = [{"epoch": i, "loss_components": {"total": 1. / i}, "val_metrics": metrics} for i in range(1, 61)]
    for row in rows:
        ref = Path(row["original_last"]).parent
        directory = work / "runs" / row["run_name"]
        directory.mkdir(parents=True)
        cfg = read(matrix.parent / row["config"])
        evaluate.write_json(directory / "config.json", cfg)
        for d in (ref, directory):
            conf = read(d / "config.json")
            evaluate.write_json(d / "run_record.json", {"status": "completed", "selected_epoch": 1,
                                                        "config_sha256": train.config_sha256(conf)})
            torch.save({"epoch": 60, "model_state_dict": state}, d / "last.pt")
            evaluate.write_predictions(d / "val_predictions_selected.npz", pred)
        evaluate.write_json(ref / "history.json", history)
        evaluate.write_json(directory / "history.json", [{**h, "val_metrics_raw": metrics} for h in history])
        torch.save({"epoch": 1, "model_state_dict": state}, directory / "selected.pt")
        for mode in ("raw", "recal"):
            evaluate.write_predictions(directory / f"val_predictions_selected_{mode}.npz", pred)
        checks.save_reproduction(directory, cfg, "cpu", 0)
    assert summary.main([str(work), "--device", "cpu", "--workers", "0"]) == 0
    result = read(work / "contrasts.json")
    assert result["acceptance"] == {"selected": 30, "trajectory": 20}
    assert result["n_boot"] == 20_000 and result["interpretation"].startswith("(i)")
    assert all(len(c) == 4 for c in result["contrasts"].values())
    assert summary.main([str(work)]) == 0
    changed = {**pred, "s_over": pred["s_over"].copy()}
    changed["s_over"].view(np.uint32)[0, 0] ^= 1
    evaluate.write_predictions(directory / "val_predictions_selected.npz", changed)
    assert summary.main([str(work)]) == 1
    assert "验收失败" in (work / "REPORT.md").read_text().splitlines()[0]
    assert "不作正式判读" in (work / "REPORT.md").read_text()
    failed_result = read(work / "contrasts.json")
    assert failed_result["acceptance"]["selected"] == 29
    assert failed_result["interpretation"] is None
    assert summary.interpretation([-2, -.00001]).startswith("(ii)")
    assert summary.interpretation([.001, 2]).startswith("(iii)")


@pytest.fixture
def prepared_matrix(matrix):
    rows = jobs.load_jobs(matrix)
    for row in rows:
        ref = Path(row["original_last"]).parent
        for filename in scheduler.E4_FILES:
            if filename != "config.json":
                (ref / filename).write_bytes(b"fixture")
    return matrix, matrix.parent.parent, rows


def test_resume_validates_inputs_and_holds_all_locks(prepared_matrix, tmp_path, monkeypatch):
    manifest, work, rows = prepared_matrix
    stop = {"reason": "interrupted"}
    evaluate.write_json(work / "STOP.json", stop)
    locks = tmp_path / "locks"
    locks.mkdir()
    cards = [locks / f"gpu{i}.lock" for i in range(4)]
    for card in cards:
        card.touch()

    def query(command, **options):
        assert "--query-gpu=index,uuid,name" in command
        return "".join(f"{i}, uuid{i}, NVIDIA L40\n" for i in range(4))

    monkeypatch.setattr(scheduler.subprocess, "check_output", query)
    monkeypatch.setattr(scheduler, "prepare_inputs", lambda *a: pytest.fail("prepared twice"))
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    partial, replay, exhausted = [r["run_name"] for r in rows[:3]]
    evaluate.write_json(work / "failed.json", {"failed": [{"run": exhausted, "gpu": 2, "epoch": 17,
                                                           "returncode": 1, "log": f"logs/{exhausted}.log"}]})
    for row in rows:
        name = row["run_name"]
        directory = work / "runs" / name
        directory.mkdir(parents=True)
        end = {partial: 59, exhausted: 17}.get(name, 60)
        evaluate.write_json(directory / "history.json", [{"epoch": i, "samples": 10, "wall_seconds": 2}
                                                         for i in range(1, end + 1)])
        (directory / "last.pt").touch()
        if end == 60:
            evaluate.write_json(directory / "reproduction.json", {"epoch": end})
            if name != replay:
                (directory / "val_predictions_reproduced.npz").write_bytes(b"predictions")

    started = []
    def launch(cmd, uuid, log, *, lock_fds):
        import fcntl
        assert cmd[:2] == ["analysis.ravd_replay.bnfix_schedule", "worker"]
        assert len(lock_fds) == 4
        for path in [work / ".schedule.lock", *cards]:
            with path.open("rb") as contender, pytest.raises(BlockingIOError):
                fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
        name = Path(cmd[2]).stem
        started.append(name)
        assert cmd[4] == "60" and (("--replay-only" in cmd) == (name == replay))
        assert not (work / "complete.json").exists()
        directory = work / "runs" / name
        history = read(directory / "history.json")
        if name == partial:
            assert history[-1]["epoch"] == 59
            history.append({"epoch": 60, "samples": 10, "wall_seconds": 2})
            evaluate.write_json(directory / "history.json", history)
        for file in scheduler.REPRODUCTION_FILES:
            (directory / file).write_bytes(b"replayed")
        class Done:
            pid = 121
            returncode = 0
            def poll(self):
                return 0
        return Done()

    monkeypatch.setattr(scheduler, "launch", launch)
    args = list(map(str, (manifest, work, locks)))
    with pytest.raises(ValueError, match="fresh scheduling directory"):
        scheduler.main(args)
    assert scheduler.main([*args, "--resume"]) == 0
    assert set(started) == {partial, replay} and len(started) == 2
    archived, = work.glob("STOP.*.json")
    assert read(archived) == stop and not (work / "STOP.json").exists()
    counts = read(work / "complete.json")
    assert (counts["completed"], counts["failed"]) == (29, 1)
    assert scheduler.main([*args, "--resume"]) == 0 and len(started) == 2


@pytest.mark.parametrize("missing", ["manifest", "config", *scheduler.E4_FILES])
def test_resume_rejects_incomplete_prepared_inputs(prepared_matrix, missing):
    manifest, work, rows = prepared_matrix
    row = rows[-1]
    path = {"manifest": manifest, "config": manifest.parent / row["config"]}.get(
        missing, work / "e4" / row["original_run"] / missing)
    path.unlink()
    with pytest.raises((ValueError, FileNotFoundError), match=path.name):
        scheduler.verify_inputs(work, rows)
