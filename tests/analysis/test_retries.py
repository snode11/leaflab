from __future__ import annotations

from pathlib import Path

import pytest

from analysis.ravd_step3 import retries
from analysis.ravd_step3.__main__ import main
from analysis.ravd_step3.matrix import read_json
from experiments.ravd import train
from experiments.ravd.evaluate import write_json
from .fixtures import Case


OOM = "torch.OutOfMemoryError: CUDA out of memory"
ALLOC = "RuntimeError: CUDA error: CUBLAS_STATUS_ALLOC_FAILED when calling cublasCreate"
STREAM = "RuntimeError: cuDNN error: CUDNN_STATUS_BAD_PARAM_STREAM_MISMATCH"


def attempt(index, status="crashed", **evidence):
    return {"start_utc": f"2026-12-05T00:00:{index:02d}Z", "status": status, **evidence}


def job(case, name, status, *attempts):
    cfg = case.configs[name]
    return {"run_name": name, "seed": cfg["seed"], "config_sha256": train.config_sha256(cfg),
            "status": status, "attempts": list(attempts)}


def queue(case, label, *rows):
    path = case.directory(rows[0]["run_name"]).parent / "_queue" / label / "jobs.json"
    path.parent.mkdir(parents=True)
    write_json(path, {"jobs": list(rows)})
    return path


def snapshot(directory):
    return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in directory.rglob("*") if p.is_file()}


def test_native_device_retries_and_nan_without_retry(tmp_path):
    case = Case(tmp_path)
    once, twice, nan, pending, missing = list(case.configs)[:5]
    log = tmp_path / "native.log"
    log.write_text("ValueError: earlier exception\n" + "x" * 100000 + "\n" + STREAM + "\ncleanup finished\n")
    queue(case, "native", job(case, once, "completed", attempt(1, log_path=str(log)), attempt(2, "completed")),
          job(case, twice, "running", attempt(1, reason=OOM), attempt(2, error=ALLOC), attempt(3, "running")),
          job(case, nan, "nan", attempt(1, "nan")), job(case, pending, "pending"))
    assert main(["retries", *case.common]) == 0
    result = read_json(case.out / "retries.json")["result"]
    rows, summary = result["jobs"], result["summary"]
    assert set(rows) == set(case.configs) and result["issues"] == []
    assert [(rows[n]["attempt_count"], rows[n]["failure_count"], rows[n]["retry_count"], rows[n]["final_status"])
            for n in (once, twice, nan, pending, missing)] == [
                (2, 1, 1, "completed"), (3, 2, 2, "running"), (1, 1, 0, "nan"), (0, 0, 0, "pending"),
                (0, 0, 0, "unknown")]
    failure = rows[once]["attempts"][0]
    assert (failure["reason"], failure["reason_source"], failure["classification"]) == (STREAM, str(log), "device")
    assert rows[nan]["attempts"][0]["classification"] == "other"
    for name in (once, twice, nan):
        for row in rows[name]["attempts"]:
            assert row["seed"] == case.configs[name]["seed"]
            assert row["config_sha256"] == train.config_sha256(case.configs[name])
    assert summary == {"by_classification": {"device": 3, "other": 1, "unknown": 0},
                       "by_group": {"main": {"jobs": 20, "retried_jobs": 2, "attempts": 6,
                                             "failures": 4, "retries": 3},
                                    "mechanism": {"jobs": 10, "retried_jobs": 0, "attempts": 0,
                                                  "failures": 0, "retries": 0}},
                       "retry_distribution": {"0": len(rows) - 2, "1": 1, "2": 1}}
    report = (case.out / "retries.md").read_text()
    assert "| main |" in report and "| device | 3 |" in report and "retries.json" in report


def test_ledgers_and_native_dispatch_merge_with_provenance(tmp_path):
    case = Case(tmp_path)
    name = next(iter(case.configs))
    directory = case.directory(name)
    archive = directory.with_name(name + ".crash1")
    archive.mkdir()
    write_json(archive / "config.json", case.configs[name])
    old_log = tmp_path / "source" / "attempt1.log"
    old_log.parent.mkdir()
    old_log.write_text("KeyError: stale fallback\n")
    old = [attempt(1, log_path=str(old_log), renamed_dir=str(archive)), attempt(2, reason="AssertionError: stale")]
    native = queue(case, "native", job(case, name, "failed", *old))
    dispatch = queue(case, "dispatch", job(case, name, "completed", *old, attempt(3, "completed")))
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    write_json(a, {name: {"previous_attempts": [{**old[0], "start_utc": None}, old[1]], "reasons": [OOM, STREAM]}})
    write_json(b, {name: {"previous_attempts": [attempt(1, start_utc="2026-12-05T08:00:01+08:00")],
                          "reasons": [OOM]}})
    before = snapshot(tmp_path)
    out = tmp_path / "products"
    assert main(["retries", *case.common, "--retry-ledger", str(b), "--retry-ledger", str(a), "--retry-ledger", str(b),
                 "--out-dir", str(out)]) == 0
    after = snapshot(tmp_path)
    extra = {out / "retries.json", out / "retries.md"}
    assert {p: v for p, v in after.items() if p not in extra} == before
    product = read_json(out / "retries.json")
    assert product["kind"] == "retries"
    assert set(product["sources"]["retry_ledgers"]) == {str(a), str(b)}
    row = product["result"]["jobs"][name]
    assert (row["attempt_count"], row["failure_count"], row["retry_count"], row["final_status"]) == (3, 2, 2, "completed")
    first, second, last = row["attempts"]
    assert [r["reason"] for r in (first, second, last)] == [OOM, STREAM, None]
    assert first["renamed_dir"] == [{"path": str(archive), "check": "present"}]
    assert {s["path"] for s in first["sources"]} == {str(a), str(b), str(native), str(dispatch)}
    assert {s["kind"] for s in second["sources"]} == {"ledger", "queue"}
    assert len(last["sources"]) == 1 and last["sources"][0]["path"] == str(dispatch)


def test_limit_ineligible_failures_and_identity_drift(tmp_path):
    case = Case(tmp_path)
    limit, python, no_reason, seed, config, terminal = list(case.configs)[:6]
    log = tmp_path / "python.log"
    log.write_text(OOM + "\nAssertionError: data mismatch | batch 2\nworker stopped\n")
    queue(case, "native",
          job(case, limit, "completed", *(attempt(i, reason=OOM) for i in (1, 2, 3)), attempt(4, "completed")),
          job(case, python, "running", attempt(1, log_path=str(log)), attempt(2, "running")),
          job(case, no_reason, "completed", attempt(1), attempt(2, "completed")),
          job(case, seed, "completed", attempt(1, reason=OOM), attempt(2, "completed", seed=999)),
          job(case, config, "completed", attempt(1, reason=OOM), attempt(2, "completed", config_sha256="a" * 64)),
          job(case, terminal, "failed", attempt(1, reason="ValueError: invalid shape")))
    assert main(["retries", *case.common]) == 1
    result = read_json(case.out / "retries.json")["result"]
    assert {(i["run_name"], i["attempt"], i["code"]) for i in result["issues"]} == {
        (limit, None, "retry_limit_exceeded"), (python, 1, "retry_after_other"),
        (no_reason, 1, "retry_after_unknown"), (seed, 2, "seed_mismatch"), (config, 2, "config_sha256_mismatch")}
    assert result["jobs"][limit]["retry_count"] == 3 and result["jobs"][limit]["final_status"] == "completed"
    assert result["jobs"][no_reason]["attempts"][0]["reason"] == "unknown"
    assert result["jobs"][python]["attempts"][0]["reason"] == "AssertionError: data mismatch | batch 2"
    report = (case.out / "retries.md").read_text()
    assert all(code in report for code in (limit, "retry_limit_exceeded", "retry_after_other", "seed_mismatch"))
    assert r"mismatch \| batch 2" in report


def test_missing_evidence_and_inaccessible_server_root(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    case = Case(work)
    local, foreign = list(case.configs)[:2]
    remote = tmp_path / "unmounted-volume" / "runs" / "step3_main"
    ledger = tmp_path / "oom_retries.json"
    write_json(ledger, {name: {"previous_attempts": [attempt(1, renamed_dir=str(root / (name + ".failed1")),
                     log_path=str(root / "_queue" / "native" / "logs" / "attempt1.log"))], "reasons": [ALLOC]}
                        for name, root in ((local, case.root / "runs" / "step3_main"), (foreign, remote))})
    assert main(["retries", *case.common, "--retry-ledger", str(ledger)]) == 1
    result = read_json(case.out / "retries.json")["result"]
    assert {(i["run_name"], i["code"]) for i in result["issues"]} == {
        (local, "missing_log_path"), (local, "missing_renamed_dir")}
    row = result["jobs"][foreign]
    assert row["final_status"] == "unknown" and row["retry_count"] == 0
    assert row["attempts"][0]["config_sha256"] is None and row["attempts"][0]["seed"] is None
    for field in ("renamed_dir", "log_path"):
        assert row["attempts"][0][field][0]["check"] == "not_checked"
        assert result["jobs"][local]["attempts"][0][field][0]["check"] == "missing"


def test_unmatched_records_preserved_without_assuming_an_order(tmp_path):
    case = Case(tmp_path)
    name, reused = list(case.configs)[:2]
    path = tmp_path / "reused.log"
    path.touch()
    queue(case, "source", job(case, name, "pending", {"status": "crashed"}),
          job(case, reused, "completed", attempt(2, "completed", log_path=str(path))))
    ledger = tmp_path / "ledger.json"
    write_json(ledger, {name: {"previous_attempts": [{"status": "crashed", "reason": "KeyError: x"}]},
                        reused: {"previous_attempts": [attempt(1, log_path=str(path))], "reasons": [OOM]}})
    assert main(["retries", *case.common, "--retry-ledger", str(ledger)]) == 0
    rows = read_json(case.out / "retries.json")["result"]["jobs"]
    assert rows[name]["attempt_count"] == rows[reused]["attempt_count"] == 2
    assert {r["sources"][0]["kind"] for r in rows[name]["attempts"]} == {"queue", "ledger"}
    assert all(not r["has_earlier_attempt"] and not r["has_later_attempt"] for r in rows[name]["attempts"])
    assert rows[reused]["attempts"][0]["has_later_attempt"]


def test_pending_dispatch_and_unpinned_file_are_not_launch_evidence(tmp_path):
    case = Case(tmp_path)
    name = next(iter(case.configs))
    archive = case.directory(name).with_name(name + ".failed1")
    archive.mkdir()
    old = {"status": "crashed", "renamed_dir": str(archive)}
    original = job(case, name, "failed", old)
    del original["config_sha256"]
    queue(case, "original", original)
    queue(case, "empty_dispatch", job(case, name, "pending"))
    ledger = tmp_path / "ledger.json"
    write_json(ledger, {name: {"previous_attempts": [old], "reasons": [OOM],
                              "config": str(tmp_path / "configs" / (name + ".json"))}})
    assert main(["retries", *case.common, "--retry-ledger", str(ledger)]) == 0
    row = read_json(case.out / "retries.json")["result"]["jobs"][name]
    assert (row["final_status"], row["retry_count"], row["attempt_count"]) == ("pending", 0, 1)
    failure, = row["attempts"]
    assert len(failure["sources"]) == 2 and failure["reason"] == OOM
    assert failure["config_sha256"] is None and failure["checks"]["config_sha256"] == "not_checked"
    assert [c["config_sha256"] for c in failure["unpinned_config_files"]] == [train.config_sha256(case.configs[name])]


def test_conflicting_ledgers_preserve_reasons_and_do_not_whitelist_retry(tmp_path):
    case = Case(tmp_path)
    name = next(iter(case.configs))
    queue(case, "dispatch", job(case, name, "running", attempt(2, "running")))
    args = []
    reasons = [OOM, "ValueError: incorrect input"]
    for i, reason in enumerate(reasons):
        ledger = tmp_path / f"{i}.json"
        write_json(ledger, {name: {"previous_attempts": [attempt(1)], "reasons": [reason]}})
        args.extend(["--retry-ledger", str(ledger)])
    assert main(["retries", *case.common, *args]) == 1
    result = read_json(case.out / "retries.json")["result"]
    assert [i["code"] for i in result["issues"]] == ["retry_after_unknown"]
    failure = result["jobs"][name]["attempts"][0]
    assert failure["classification"] == "unknown"
    assert {r["reason"] for r in failure["sources"]} == set(reasons)


def test_wall_clock_prelaunch_digest_uses_registered_fields(tmp_path):
    case = Case(tmp_path, wall=True)
    wall = [name for name, c in case.configs.items() if train.WALL_CLOCK_LIMIT in c]
    good, bad = wall[:2]
    cfg = {**case.configs[bad], "batch_size": case.configs[bad]["batch_size"] + 1}
    write_json(case.directory(bad) / "config.json", cfg)
    queue(case, "wall", job(case, good, "completed", attempt(1, reason=OOM), attempt(2, "completed")),
          job(case, bad, "completed", attempt(1, reason=OOM), attempt(2, "completed", config_sha256=train.config_sha256(cfg))))
    assert main(["retries", *case.common]) == 1
    result = read_json(case.out / "retries.json")["result"]
    assert [(i["run_name"], i["code"]) for i in result["issues"]] == [(bad, "config_sha256_mismatch")]
    assert result["jobs"][good]["group"] == "wall_clock"
    row = result["jobs"][good]["attempts"][-1]
    expected = train.config_sha256({k: v for k, v in case.configs[good].items() if k != train.WALL_CLOCK_LIMIT})
    assert row["config_sha256"] != expected
    assert {i["preregistration_config_sha256"] for i in row["identities"]} == {expected}


def test_output_cannot_replace_input_or_enter_run(tmp_path):
    case = Case(tmp_path)
    ledger = tmp_path / "retries.json"
    ledger.write_text("{}\n")
    assert main(["retries", *case.common, "--retry-ledger", str(ledger), "--out-dir", str(tmp_path)]) == 1
    assert ledger.read_text() == "{}\n" and not (tmp_path / "retries.md").exists()
    out = case.directory(next(iter(case.configs))) / "audit"
    assert main(["retries", *case.common, "--out-dir", str(out)]) == 1
    assert not out.exists()


@pytest.mark.parametrize(("reason", "expected"), [
    (OOM, "device"), ("RuntimeError: CUDA error: out of memory", "device"), (ALLOC, "device"), (STREAM, "device"),
    ("CUDNN_STATUS_ALLOC_FAILED", "device"), ("CUDNN_STATUS_INTERNAL_ERROR", "device"),
    ("RuntimeError: CUDA error: CUDA-capable device(s) is/are busy or unavailable", "device"),
    ("device busy or unavailable", "device"), ("CUDNN_STATUS_BAD_PARAM", "other"),
    ("RuntimeError: CUDA error: an illegal memory access was encountered", "other"), ("MemoryError", "other"),
    ("FloatingPointError: NaN", "other"), ("AssertionError", "other"),
    ("AssertionError: CUDA out of memory was expected", "other"),
    (OOM + "\nDuring handling of the above exception:\nValueError: bad input", "other"),
    ("CUDNN_STATUS_RESOURCE_EXHAUSTED", "device"), (None, "unknown")])
def test_classification(reason, expected):
    assert retries.classify(reason) == expected


def test_local_oom_snapshot_parses_when_available():
    path = (Path(__file__).resolve().parents[2] / "outputs/ravd/returns/20261205_第三步確認矩陣運行"
            / "补跑队列/capacity/oom_retries.json")
    if not path.is_file():
        pytest.skip("local retry snapshot unavailable")
    ledger = retries.read_ledger(path)
    categories = [retries.classify(r.reason) for info in ledger.values()
                  for r in retries._records("ledger", str(path), info, path.parent)]
    assert categories and set(categories) <= {"device", "other", "unknown"}
