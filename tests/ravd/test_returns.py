from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys

import numpy as np
import pytest
import torch

from experiments.ravd import jobs, returns
from tests.ravd.test_jobs import fake_command, make_queue


CARD = hashlib.sha256(b"synthetic handoff card").hexdigest()
CODE = hashlib.sha256(b"synthetic code tar").hexdigest()
COMMANDS = ["python -m experiments.ravd.jobs check --queue q.json",
            "python -m experiments.ravd.jobs run --queue q.json"]
ARGS = dict(card_name="handoff.md", card_sha256=CARD, code_tar_sha256=CODE, commands=COMMANDS)
CLEAN = {"ok": True, "missing": [], "mismatched": [], "extra": [], "forbidden": []}


def test_collect_env_parses_csv_and_reports_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    binary = tmp_path / "nvidia-smi"
    missing = returns.collect_env()
    assert missing["gpus"] is None and "nvidia-smi" in missing["nvidia_smi_error"]
    assert missing["hostname"] == socket.gethostname()
    assert missing["python_version"] == platform.python_version()
    assert missing["torch_version"] == str(torch.__version__)
    assert missing["cuda_version"] == torch.version.cuda
    assert missing["cudnn_version"] == torch.backends.cudnn.version()
    binary.write_text(f"#!{sys.executable}\n" + """
import sys
assert sys.argv[1:] == ["--query-gpu=index,name,uuid,driver_version", "--format=csv,noheader"]
print('0, "GPU, synthetic", GPU-uuid-a, 123.0')
print('2, Another GPU, GPU-uuid-b, 456.0')
""", encoding="utf-8")
    binary.chmod(0o755)
    parsed = returns.collect_env()
    assert parsed["gpus"] == [
        {"index": 0, "name": "GPU, synthetic", "uuid": "GPU-uuid-a", "driver_version": "123.0"},
        {"index": 2, "name": "Another GPU", "uuid": "GPU-uuid-b", "driver_version": "456.0"}]
    assert parsed["nvidia_smi_error"] is None
    for code, error in [("import sys\nsys.stderr.write('no driver')\nsys.exit(3)", "no driver"),
                        ("print('bad row')", "unpack")]:
        binary.write_text(f"#!{sys.executable}\n{code}\n", encoding="utf-8")
        failed = returns.collect_env()
        assert failed["gpus"] is None and error in failed["nvidia_smi_error"]


def test_build_cli_returns_only_validation_evidence(tmp_path, monkeypatch, capsys):
    q = make_queue(tmp_path, ["retry", "fail", "nan", "done"])
    state = jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    runs = tmp_path / "out"
    for name in ("selected.pt", "last.pt", "test_predictions_selected.npz", "test_metrics_selected.json"):
        (runs / "done" / name).write_bytes(b"excluded synthetic sentinel")
    (runs / "done" / "val_predictions_selected.npz").unlink()
    monkeypatch.setenv("PATH", str(tmp_path))
    out = tmp_path / "empty"
    out.mkdir()
    assert returns.main(["build", "--queue", str(q), "--out", str(out), "--card-name", "handoff.md",
                         "--card-sha256", CARD, "--code-tar-sha256", CODE,
                         "--command", COMMANDS[0], "--command", COMMANDS[1]]) == 0
    assert Path(capsys.readouterr().out.strip()) == out
    assert returns.verify_return(out) == CLEAN
    assert returns.main(["verify", "--dir", str(out)]) == 0
    assert json.loads(capsys.readouterr().out) == CLEAN
    assert (out / "jobs.json").read_bytes() == (runs / "_queue" / "card" / "jobs.json").read_bytes()
    assert json.loads((out / "env.json").read_bytes())["nvidia_smi_error"]
    assert list((out / "diffs").iterdir()) == []
    assert {p.name for p in (out / "metrics").iterdir()} == {"retry.json", "nan.json", "done.json"}
    for name in ("retry", "nan", "done"):
        metrics = json.loads((out / "metrics" / (name + ".json")).read_bytes())
        record = json.loads((runs / name / "run_record.json").read_bytes())
        history = json.loads((runs / name / "history.json").read_bytes())
        assert metrics["run_record"] == record
        assert metrics["history"] == [{k: row[k] for k in ("epoch", "val_metrics", "loss_components")}
                                      for row in history]
        assert metrics["selected_epoch"] == record["selected_epoch"]
        if name == "nan":
            assert metrics["selected_epoch"] is metrics["selected_val_metrics"] is None
        else:
            assert metrics["selected_val_metrics"] == history[0]["val_metrics"] != history[1]["val_metrics"]
    assert list((out / "predictions").iterdir()) == [out / "predictions" / "retry.npz"]
    copied = out / "predictions" / "retry.npz"
    assert copied.read_bytes() == (runs / "retry" / "val_predictions_selected.npz").read_bytes()
    with np.load(copied, allow_pickle=False) as predictions:
        np.testing.assert_array_equal(predictions["image_ids"], ["val-fixture"])
    expected_logs = set()
    for job in state["jobs"]:
        for attempt in job["attempts"]:
            original = Path(attempt["log_path"])
            expected_logs.add(original.name)
            raw = original.read_bytes().splitlines(keepends=True)
            assert len(raw) > 200
            expected = raw[-200:] if job["status"] == "completed" else raw
            assert (out / "logs" / original.name).read_bytes() == b"".join(expected)
    assert {p.name for p in (out / "logs").iterdir()} == expected_logs
    paths = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert all(not (p.endswith(".pt") or Path(p).name.startswith("test_")) for p in paths)
    assert (out / "SHA256SUMS").read_text().splitlines() == [
        f"{hashlib.sha256((out / p).read_bytes()).hexdigest()}  {p}" for p in paths if p != "SHA256SUMS"]
    report = (out / "REPORT.md").read_text()
    assert all(s in report for s in ("handoff.md", CARD, CODE, *COMMANDS, str(state["gpu_hours"])))
    assert all(f"| {s} | {n} |" in report for s, n in (("completed", 2), ("failed", 1), ("nan", 1)))
    for name in ("nan", "fail", "done"):
        assert f"predictions/{name}.npz" in report
    assert "predictions/retry.npz" not in report
    for heading in ("偏离卡片之处及理由", "代码修改清单", "未完成事项", "需要 Claude 或用户决定的问题"):
        assert report.split(f"## {heading}\n", 1)[1].split("##", 1)[0].strip() == "（待填写）"
    sums = (out / "SHA256SUMS").read_bytes()
    with pytest.raises(ValueError, match="empty directory"):
        returns.build_return(q, out, **ARGS)
    assert (out / "SHA256SUMS").read_bytes() == sums


def test_verify_reports_exact_paths_and_nonzero_cli_status(tmp_path):
    q = make_queue(tmp_path, ["ok"])
    jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    out = returns.build_return(q, tmp_path / "receipt", **ARGS)
    (out / "metrics" / "ok.json").write_bytes(b"{}")
    (out / "predictions" / "ok.npz").unlink()
    (out / "env.json").unlink()
    (out / "diffs").rmdir()
    for name in ("extra.txt", "last.pt", "test_metrics.json"):
        (out / name).write_text("fixture")
    result = {"ok": False, "missing": ["diffs", "env.json", "predictions/ok.npz"],
              "mismatched": ["metrics/ok.json"], "extra": ["extra.txt", "last.pt", "test_metrics.json"],
              "forbidden": ["last.pt", "test_metrics.json"]}
    assert returns.verify_return(out) == result
    verify = subprocess.run([sys.executable, "-m", "experiments.ravd.returns", "verify", "--dir", str(out)],
                            cwd=jobs.REPO_ROOT, capture_output=True, text=True, timeout=20)
    assert verify.returncode == 1 and json.loads(verify.stdout) == result
    with (out / "SHA256SUMS").open("a") as manifest:
        manifest.write(f"{hashlib.sha256(b'fixture').hexdigest()}  last.pt\n")
    result["extra"].remove("last.pt")
    assert returns.verify_return(out) == result


def test_verify_requires_manifest_and_refuses_unsafe_entries(tmp_path, monkeypatch):
    q = make_queue(tmp_path, ["unstarted"], gpu_hour_budget=0)
    jobs.run_queue(q, command=fake_command(tmp_path))
    out = returns.build_return(q, tmp_path / "receipt", **ARGS)
    assert returns.verify_return(out) == CLEAN
    manifest = out / "SHA256SUMS"
    original = manifest.read_bytes()
    for line in ("bad line", f"{CARD}  ../outside", f"{CARD}  /outside", f"{CARD}  SHA256SUMS",
                 f"{CARD}  REPORT.md"):
        manifest.write_bytes(original + line.encode() + b"\n")
        assert returns.verify_return(out) == {**CLEAN, "ok": False, "mismatched": ["SHA256SUMS"]}
    manifest.unlink()
    assert returns.verify_return(out)["missing"] == ["SHA256SUMS"]
    manifest.write_bytes(original)
    (out / "logs" / "linked").symlink_to(tmp_path)
    assert returns.verify_return(out) == {
        **CLEAN, "ok": False, "extra": ["logs/linked"], "forbidden": ["logs/linked"]}
    (out / "logs" / "linked").unlink()
    iterdir = Path.iterdir

    def unreadable(path):
        if path == out / "diffs":
            raise PermissionError(path)
        return iterdir(path)

    monkeypatch.setattr(Path, "iterdir", unreadable)
    assert returns.verify_return(out) == {**CLEAN, "ok": False, "mismatched": ["diffs"]}


def test_build_failure_leaves_destination_untouched(tmp_path):
    q = make_queue(tmp_path, ["ok"])
    jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    run = tmp_path / "out" / "ok"
    selected = run / "val_predictions_selected.npz"
    selected.unlink()
    selected.symlink_to(run / "test_predictions_selected.npz")
    out = tmp_path / "receipt"
    out.mkdir()
    with pytest.raises(ValueError, match="regular source file"):
        returns.build_return(q, out, **ARGS)
    assert list(out.iterdir()) == []
    selected.unlink()
    (run / "history.json").write_bytes(b"[]")
    with pytest.raises(ValueError, match="selected_epoch"):
        returns.build_return(q, out, **ARGS)
    assert list(out.iterdir()) == []


def test_bundle_checks_queue_snapshot_and_record_identity(tmp_path, monkeypatch):
    q = make_queue(tmp_path, ["ok"])
    jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    run = tmp_path / "out" / "ok"
    path = run / "run_record.json"
    record = path.read_bytes()
    path.write_text(json.dumps({**json.loads(record), "config_sha256": CODE}))
    out = tmp_path / "receipt"
    with pytest.raises(ValueError, match="run_record config_sha256"):
        returns.build_return(q, out, **ARGS)
    assert not out.exists()
    path.write_bytes(record)

    def change_state():
        ledger = tmp_path / "out" / "_queue" / "card" / "jobs.json"
        state = json.loads(ledger.read_bytes())
        state["jobs"][0]["status"] = "interrupted"
        jobs.write_json(ledger, state)
        return {}

    monkeypatch.setattr(returns, "collect_env", change_state)
    with pytest.raises(ValueError, match="attempts changed"):
        returns.build_return(q, out, **ARGS)
    assert not out.exists()


def test_build_refuses_forbidden_generated_filename(tmp_path):
    q = make_queue(tmp_path, ["test_job"])
    jobs.run_queue(q, command=fake_command(tmp_path), poll_seconds=0.01)
    out = tmp_path / "receipt"
    with pytest.raises(ValueError, match="forbidden test_"):
        returns.build_return(q, out, **ARGS)
    assert not out.exists()


@pytest.fixture
def return_bundle(tmp_path, monkeypatch):
    queue = make_queue(tmp_path, ["unstarted"], gpu_hour_budget=0)
    jobs.run_queue(queue, command=fake_command(tmp_path))
    monkeypatch.setattr(returns, "collect_env", lambda: {"hostname": "synthetic"})
    return returns.build_return(queue, tmp_path / "receipt", **ARGS)


@pytest.fixture
def filled_return(return_bundle):
    report = return_bundle / "REPORT.md"
    report.write_text(report.read_text(encoding="utf-8").replace("（待填写）", "无"), encoding="utf-8")
    return return_bundle


def _reseal_cli(out):
    return subprocess.run([sys.executable, "-m", "experiments.ravd.returns", "reseal", "--dir", str(out)],
                          cwd=jobs.REPO_ROOT, capture_output=True, text=True, timeout=20)


def test_reseal_edited_report_and_diff(filled_return):
    out = filled_return
    diff = out / "diffs" / "code change.review"
    diff.write_bytes(b"--- a/config.py\n+++ b/config.py\n@@ -1 +1 @@\n-old\n+new\n")
    assert returns.verify_return(out) == {
        **CLEAN, "ok": False, "mismatched": ["REPORT.md"], "extra": ["diffs/code change.review"]}

    manifest = out / "SHA256SUMS"
    before = manifest.read_bytes()
    with manifest.open("rb") as old_manifest:
        assert returns.reseal_return(out) == CLEAN
        assert old_manifest.read() == before
    assert returns.verify_return(out) == CLEAN
    sealed = manifest.read_bytes()
    for path in (out / "REPORT.md", diff):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert f"{digest}  {path.relative_to(out).as_posix()}" in sealed.decode("utf-8").splitlines()

    manifest.write_bytes(before)
    cli = _reseal_cli(out)
    assert cli.returncode == 0, cli.stderr
    assert json.loads(cli.stdout) == CLEAN
    assert manifest.read_bytes() == sealed

    diff.write_bytes(b"revised patch\n")
    assert returns.reseal_return(out) == CLEAN
    assert returns.verify_return(out) == CLEAN
    diff.unlink()
    assert returns.reseal_return(out) == CLEAN
    assert returns.verify_return(out) == CLEAN


@pytest.mark.parametrize(("name", "replacement"), [
    ("metrics/ok.json", b"{}"), ("predictions/ok.npz", None), ("logs/unlisted.log", b"extra log"),
])
def test_reseal_rejects_protected_file_changes(tmp_path, name, replacement):
    queue = make_queue(tmp_path, ["ok"])
    jobs.run_queue(queue, command=fake_command(tmp_path), poll_seconds=0.01)
    out = returns.build_return(queue, tmp_path / "receipt", **ARGS)
    (out / "REPORT.md").write_text("已填写\n", encoding="utf-8")
    manifest = out / "SHA256SUMS"
    before = manifest.read_bytes()
    path = out / name
    if replacement is None:
        path.unlink()
    else:
        path.write_bytes(replacement)

    with pytest.raises(ValueError) as error:
        returns.reseal_return(out)
    assert name in str(error.value)
    assert manifest.read_bytes() == before


def test_reseal_lists_all_protected_paths(filled_return):
    manifest = filled_return / "SHA256SUMS"
    before = manifest.read_bytes()
    (filled_return / "env.json").unlink()
    (filled_return / "jobs.json").write_bytes(b"{}")
    (filled_return / "diffs-backup.patch").touch()
    (filled_return / "logs" / "REPORT.md").touch()

    with pytest.raises(ValueError) as error:
        returns.reseal_return(filled_return)
    for name in ("env.json", "jobs.json", "diffs-backup.patch", "logs/REPORT.md"):
        assert name in str(error.value)
    assert manifest.read_bytes() == before


@pytest.mark.parametrize("line", [
    b"", b"bad digest  diffs/change.patch", CARD.encode() + b"  diffs/\xff",
    f"{CARD}  REPORT.md".encode(), f"{CARD}  diffs/../env.json".encode(),
    f"\\{CARD}  diffs/bad\\q".encode(),
])
def test_reseal_rejects_invalid_manifest_line(filled_return, line):
    manifest = filled_return / "SHA256SUMS"
    invalid = manifest.read_bytes() + line + b"\n"
    manifest.write_bytes(invalid)

    with pytest.raises(ValueError, match="SHA256SUMS"):
        returns.reseal_return(filled_return)
    assert manifest.read_bytes() == invalid


def test_reseal_lists_only_unfilled_sections_and_preserves_manifest(return_bundle):
    report = return_bundle / "REPORT.md"
    text = report.read_text(encoding="utf-8").replace("（待填写）", "无", 1)
    incomplete = "```sh\n## 脚本注释\n说明（待填写）\n```\n原因（待填写）"
    report.write_text(text.replace("（待填写）", incomplete, 1), encoding="utf-8")
    manifest = return_bundle / "SHA256SUMS"
    before = manifest.read_bytes()
    with pytest.raises(ValueError) as error:
        returns.reseal_return(return_bundle)
    message = str(error.value)
    assert "偏离卡片之处及理由" not in message and "脚本注释" not in message
    for heading in ("代码修改清单", "未完成事项", "需要 Claude 或用户决定的问题"):
        assert message.count(heading) == 1
    assert manifest.read_bytes() == before
    cli = _reseal_cli(return_bundle)
    assert cli.returncode == 1 and message in cli.stderr
    assert manifest.read_bytes() == before


def test_reseal_cli_requires_dir(capsys):
    with pytest.raises(SystemExit) as error:
        returns.main(["reseal"])
    assert error.value.code == 1
    assert "--dir" in capsys.readouterr().err


@pytest.mark.parametrize(("name", "kind"), [
    ("diffs/weights.pt", "file"), ("logs/test_output.txt", "file"), ("diffs/nested", "directory"),
    ("diffs/link.patch", "symlink"), ("metrics/pipe", "fifo"),
])
def test_reseal_rejects_forbidden_entries_without_writing(filled_return, name, kind):
    path = filled_return / name
    if kind == "directory":
        path.mkdir()
    elif kind == "symlink":
        path.symlink_to(filled_return / "REPORT.md")
    elif kind == "fifo":
        os.mkfifo(path)
    else:
        path.write_bytes(b"synthetic")
    manifest = filled_return / "SHA256SUMS"
    before = manifest.read_bytes()
    with pytest.raises(ValueError, match="forbidden") as error:
        returns.reseal_return(filled_return)
    assert name in str(error.value)
    assert manifest.read_bytes() == before


def test_reseal_requires_files_directories_and_existing_manifest(filled_return):
    manifest = filled_return / "SHA256SUMS"
    before = manifest.read_bytes()
    (filled_return / "env.json").unlink()
    (filled_return / "logs").rmdir()
    with pytest.raises(ValueError, match="missing") as error:
        returns.reseal_return(filled_return)
    assert "env.json" in str(error.value) and "logs" in str(error.value)
    assert manifest.read_bytes() == before
    manifest.unlink()
    with pytest.raises(ValueError, match="SHA256SUMS"):
        returns.reseal_return(filled_return)
    assert not manifest.exists()


def test_reseal_reports_failed_final_verification(filled_return, monkeypatch):
    verify = returns.verify_return

    def edit_before_verify(root):
        assert verify(root) == CLEAN
        (root / "diffs" / "late.patch").write_bytes(b"concurrent edit")
        return verify(root)

    monkeypatch.setattr(returns, "verify_return", edit_before_verify)
    with pytest.raises(ValueError, match=r"late\.patch"):
        returns.reseal_return(filled_return)


def test_reseal_keeps_protected_digest_if_file_changes_after_check(filled_return, monkeypatch):
    env = filled_return / "env.json"
    original = hashlib.sha256(env.read_bytes()).hexdigest()
    hash_file = returns.file_sha256

    def edit_after_hash(path):
        digest = hash_file(path)
        if path == env and digest == original:
            env.write_bytes(b'{"hostname":"changed"}')
        return digest

    monkeypatch.setattr(returns, "file_sha256", edit_after_hash)
    with pytest.raises(ValueError, match=r"env\.json"):
        returns.reseal_return(filled_return)
    assert f"{original}  env.json" in (filled_return / "SHA256SUMS").read_text().splitlines()
