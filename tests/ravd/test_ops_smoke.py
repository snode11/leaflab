"""Exercise queue generation, CPU dispatch, return packaging and v0 freezing."""
from pathlib import Path
import sys
import tarfile

import numpy as np

from experiments.ravd import calibration, cub_dev, freeze, jobs, returns, train
from tests.ravd.test_end_to_end_cpu import get_json, make_paths, make_teacher_bundle, put_json


def cpu_command(config_path, gpu, num_workers):
    program = (
        "import sys\n"
        "from experiments.ravd.train import run_training\n"
        "from tests.ravd.test_train import StubStudent\n"
        "result = run_training(sys.argv[1], device='cpu', num_workers=0, student_factory=StubStudent)\n"
        "raise SystemExit(0 if result['status'] == 'completed' else 1)\n"
    )
    return [sys.executable, "-B", "-c", program, str(config_path)]


def test_ops_accept_each_others_artifacts(tmp_path):
    manifest, teacher_dir, table_dir = make_teacher_bundle(tmp_path)
    paths_file = make_paths(tmp_path, manifest, teacher_dir, table_dir)
    paths = get_json(paths_file)
    cub = paths["datasets"]["cub"]
    state = cub["pretrained_state_path"]["mobilenet_v3_small"]
    cub["pretrained_state_path"].update({k: state for k in ("resnet18", "mobilenet_v3_large", "efficientnet_b0")})
    # The Flowers entries are used only to build configs. Only the CUB job is dispatched.
    paths["datasets"]["flowers"] = dict(cub)
    put_json(paths_file, paths)
    generated = tmp_path / "calibration"
    assert calibration.main(["generate", "--paths", str(paths_file), "--out", str(generated),
                             "--gpu", "0", "--num-workers", "0", "--gpu-hour-budget", "1"]) == 0
    assert get_json(generated / "workload.template.json")["segments"]
    assert jobs.main(["check", "--queue", str(generated / "smoke.json")]) == 0

    development = tmp_path / "development"
    assert cub_dev.main(["step1", "--paths", str(paths_file), "--out", str(development),
                         "--gpus", "0", "--per-gpu", "1", "--gpu-hour-budget", "0", "--num-workers", "0"]) == 0
    assert len(jobs.load_queue(development / "cub_step1.json").jobs) == 18

    queue_file = generated / "throughput_cub_k1.json"
    queue = jobs.load_queue(queue_file)
    ledger = jobs.run_queue(queue_file, command=cpu_command, poll_seconds=.05)
    assert jobs.main(["status", "--queue", str(queue_file)]) == 0
    assert get_json(queue.directory / "jobs.json") == ledger
    job, = ledger["jobs"]
    assert job["status"] == "completed" and job["attempts"][0]["exit_code"] == 0
    summary = tmp_path / "calibration_report"
    assert calibration.main(["summarize", "--runs", str(queue.output_dir), "--out", str(summary)]) == 0
    assert (summary / "calibration_summary.md").is_file()
    timing = get_json(summary / "calibration_summary.json")
    assert timing["schema"] == "ravd_calibration_summary_v1"
    assert any(row["queue_name"] == queue.queue_name for row in timing["throughput"])

    bundle = tmp_path / "return"
    card = tmp_path / "synthetic_card.md"
    card.write_text("合成 CPU 队列测试\n", encoding="utf-8")
    tar = tmp_path / "fixture_code.tar"
    with tarfile.open(tar, "w") as archive:
        archive.add(Path(train.__file__), arcname="train.py")
    package_digest = train.file_sha256(tar)
    assert returns.main(["build", "--queue", str(queue_file), "--out", str(bundle), "--card-name", card.name,
                         "--card-sha256", train.file_sha256(card), "--code-tar-sha256", package_digest,
                         "--command", "CPU synthetic student"]) == 0
    assert returns.main(["verify", "--dir", str(bundle)]) == 0
    assert get_json(bundle / "jobs.json")["queue_sha256"] == queue.queue_sha256
    assert get_json(bundle / "metrics" / (job["run_name"] + ".json"))["selected_epoch"] == 1
    with np.load(bundle / "predictions" / (job["run_name"] + ".npz"), allow_pickle=False) as pred:
        assert len(pred["image_ids"]) == 4

    spec = dict(label="v0", manifests={"cub": str(manifest)}, job_configs=[job["config_path"]],
                selection_rules={"metric": "macro_recall"}, primary_family=[], test_checkpoints=[],
                statistics=dict(n_boot=10000, rng_seed=20261210, alpha=.05, tost_margin_pp=.5,
                                mean_threshold_pp=.5, required_positive=4))
    frozen = tmp_path / "frozen.json"
    assert freeze.main(["build", "--spec", str(put_json(tmp_path / "freeze_spec.json", spec)),
                        "--out", str(frozen)]) == 0
    assert freeze.main(["verify", "--frozen", str(frozen)]) == 0
    loaded, digest = freeze.load_frozen(frozen)
    assert loaded["jobs"][0]["config_sha256"] == job["config_sha256"] and digest == train.file_sha256(frozen)
